#pragma once

#include "controls.h"

namespace bow {
// Tape transport, separate from the FX page's static saturation. Read one
// continuous stream (no dry comb), with both channels on the same capstan.
struct Transport {
    struct Frame { float l, r; };
    struct Cursor {
        unsigned head = 0;
        float lag = 0, wow = 0, flutter = 0, loss = 0, darkL = 0, darkR = 0;
    } cursor;
    unsigned age = 0;
    // Mirror the first three frames after the ring so a four-tap read
    // needs only one wrapped index, shared by both stereo channels.
    Frame history[128 + 3];

    void reset() {
        cursor = {};
        age = 0;
    }
    static float cubic(float a, float b, float c, float d, float x) {
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        // Keep the original ARM rounding order even when the tap loads move.
        const float quadratic = __builtin_fmaf(4.f, c, __builtin_fmaf(-5.f, b, 2*a)) - d;
        const float cubic = __builtin_fmaf(3.f, b - c, -a) + d;
        const float slope = __builtin_fmaf(x, __builtin_fmaf(x, cubic, quadratic), c - a);
        return __builtin_fmaf(.5f * x, slope, b);
#else
        return b + .5f * x * (c - a + x * (2*a - 5*b + 4*c - d + x * (3*(b - c) + d - a)));
#endif
    }
    void prime() {
        if (age) return;
        for (auto& sample : history) sample = {};
        age = 128;
    }
    void process(float& l, float& r, float amount, float fade) {
        prime();
        processPrimed(cursor, l, r, amount, fade);
    }
    template<bool delayed = false>
    [[gnu::always_inline]] void processPrimed(Cursor& state, float& l, float& r, float amount, float fade) {
        auto& [head, lag, wow, flutter, loss, darkL, darkR] = state;
        // Slew depth changes: an instantaneous delay change would splice the
        // waveform. At full depth the delay stays below 2.2 ms.
        const float target = amount * (48 + 42 * wave(wow) + 2.6f * wave(flutter));
        lag += Clamp(target - lag, -.015f, .015f);
        // The fixed wow increment was rounded before phase accumulation.
        wow += 2 * .79f / rate;
        if (wow >= 1) wow -= 2;
        advance(flutter, 6.4f + 1.2f * wave(wow));
        history[head] = {l, r};
        if (head < 3) [[unlikely]] history[128 + head] = history[head];
        const unsigned n = static_cast<unsigned>(lag);
        const Frame* taps = history + ((head - n - 2) & 127);
        const auto& d = taps[0];
        const auto& c = taps[1];
        const auto& b = taps[2];
        const auto& a = taps[(delayed || n) ? 3 : 2]; // Never read ahead of the write head.
        head = (head + 1) & 127;
        l = cubic(a.l, b.l, c.l, d.l, lag - n);
        r = cubic(a.r, b.r, c.r, d.r, lag - n);
        darkL += .29f * (l - darkL);
        darkR += .29f * (r - darkR);
        // Slew the head loss too, so switching Wear off cannot jump from
        // the filtered signal to the bright one within a single sample.
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        loss += .005f * __builtin_fmaf(.78f, amount, -loss);
#else
        loss += .005f * (.78f * amount - loss);
#endif
        l = fade * (l + loss * (darkL - l));
        r = fade * (r + loss * (darkR - r));
    }
    bool active(float wear) const { return wear > .00001f || cursor.lag > .001f || cursor.loss > .0001f; }

    // A fixed nonzero Wear setting stays active throughout the chunk.
    // Only a fade to bypass can end between two samples.
    [[gnu::noinline]] void processBlock(float* __restrict left, float* __restrict right,
                                        int count, float wear, const float* __restrict fades) __restrict__ {
        prime();
        // At most 32 * .015 samples of slew: the fourth tap stays
        // behind the write head for the whole chunk. Near zero, use
        // the guarded read and the usual fade-to-bypass checks below.
        if (wear > .00001f && count <= 32 && cursor.lag >= 1.5f) {
            Cursor state = cursor;
            for (int i = 0; i < count; ++i) processPrimed<true>(state, left[i], right[i], wear, fades[i]);
            cursor = state;
            return;
        }
        for (int i = 0; i < count; ++i) {
            if (!active(wear)) {
                reset();
                break;
            }
            processPrimed(cursor, left[i], right[i], wear, fades[i]);
        }
    }
    static float wave(float p) { return 4 * p * (1 - skan::Abs(p)); }
    static void advance(float& phase, float hz, bool wrap = true) {
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        phase = __builtin_fmaf(2.f / rate, hz, phase);
#else
        phase += 2 * hz / rate;
#endif
        if (wrap && phase >= 1) phase -= 2;
    }
};

struct Motion {
    // Keep all scalar state within the ARM floating-point load/store
    // offset range. The 1 KiB history belongs after it, not before it.
    float envelope = 0, bass = 0, drum = 0, horn = 0, speed = 0;
    float beat = 0, step = 0, duck = 0;
    Transport transport;

    void reset(float wear) {
        transport.reset();
        transport.cursor.lag = 48 * wear;
        envelope = bass = drum = horn = speed = beat = duck = 0;
    }
    void prepare(float bpm, int division, float rotor, int frames) {
        // CE supplies tempo but not song position. Start each fresh stroke
        // on the dip, then keep phase across slurs and tempo changes.
        constexpr float cycles[] = {1, 2, 4, 4.f/3, 3};
        if (!skan::IsFinite(bpm) || bpm <= 0) bpm = 120;
        step = Clamp(bpm, 20, 999) * cycles[division - 1] / (60 * rate);
        speed += (rotor * rotor - speed) * Clamp(frames / (.24f * rate), 0, 1);
    }
    void bypass(int frames) {
        // Keep the grid running so a mid-note Pump move lands on time.
        beat += step * frames;
        if (beat >= 1) beat -= 1;
        duck = envelope = bass = 0;
        if (transport.age) transport.reset();
    }
    // Independent state lets each stage traverse the same stereo chunk
    // before the next stage starts. The buffers never overlap voice state.
    [[gnu::noinline]] void processBlock(float* left, float* right, int count,
                                        const float* p, const float* fades) __restrict__ {
        const float comp = p[Comp], wear = p[Wear], rotor = p[Rotor], pump = p[Pump];
        if (comp > .00001f) {
            for (int i = 0; i < count; ++i) compress(left[i], right[i], comp);
        } else envelope = 0;
        if (count > 0) {
            if (transport.active(wear)) transport.processBlock(left, right, count, wear, fades);
            else if (transport.age) transport.reset();
        }
        if (rotor > .00001f) {
            rotateBlock(left, right, count, rotor, pump);
        } else {
            for (int i = 0; i < count; ++i) finish(left[i], right[i], 0, pump, false);
        }
    }
    // Keep the rotor states in registers while both stereo lanes advance.
    [[gnu::noinline]] void rotateBlock(float* __restrict left, float* __restrict right,
                                       int count, float rotor, float pump) __restrict__ {
        // At normal rotor speeds both phases advance by < .011 in
        // 32 frames. The beat can advance by at most .052 here. Keep
        // the per-sample rounding and fall back near any wrap.
        if (count <= 32 && speed <= 1.01f && drum < .98f && horn < .98f &&
            step <= .0016f && beat < .94f) {
            for (int i = 0; i < count; ++i) finish(left[i], right[i], rotor, pump, true, false);
        } else {
            for (int i = 0; i < count; ++i) finish(left[i], right[i], rotor, pump, true);
        }
    }
    void process(float& l, float& r, float comp, float wear, float rotor, float pump, float fade) {
        compress(l, r, comp);
        if (transport.active(wear)) transport.process(l, r, wear, fade);
        else if (transport.age) transport.reset();
        finish(l, r, rotor, pump, rotor > .00001f);
    }
    void compress(float& l, float& r, float comp) {
        if (comp > .00001f) {
            // Linked peak detector. Let the initial scrape through, then
            // bring up the body and tail without moving the stereo image.
            const float a = skan::Abs(l), b = skan::Abs(r);
            const float peak = a > b ? a : b;
            envelope += (peak - envelope) * (peak > envelope ? .0038f : .00024f);
            const float gain = (1 + 2.4f * comp) / (1 + 14 * comp * envelope);
            l *= gain;
            r *= gain;
        } else envelope = 0;
    }
    void finish(float& l, float& r, float rotor, float pump, bool rotating, bool wrap = true) {
        if (rotating) {
            // Two counter-rotating bands, with less travel on the low end.
            const float mid = .5f * (l + r);
            bass += .089f * (mid - bass);
            const float high = mid - bass;
            const float pan = rotor * (.34f * bass * Transport::wave(drum) - .83f * high * Transport::wave(horn));
            const float shade = .23f * rotor * high * Transport::wave(horn >= .5f ? horn - 1.5f : horn + .5f);
            l += shade + pan;
            r += shade - pan;
            Transport::advance(drum, .62f + 4.2f * speed, wrap);
            Transport::advance(horn, .86f + 5.9f * speed, wrap);
        } else bass = 0;
        // Smooth the downbeat edge; recover over most of the subdivision.
        const float recovery = Clamp(1 - 1.24f * beat, 0, 1);
        duck += .012f * (pump * recovery * recovery - duck);
        beat += step;
        if (wrap && beat >= 1) beat -= 1;
        const float gain = 1 - .985f * duck;
        l = Clamp(l * gain, -.8f, .8f);
        r = Clamp(r * gain, -.8f, .8f);
    }
};
} // namespace bow
