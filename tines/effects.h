#pragma once
#include "engine.h"

namespace tines {
inline float tremHz(float x) { return 1.f + 7.f * x; }
inline float chorusHz(float x) { return .12f + 2.8f * x * x; }
inline float delayMs(float x) { return 10.f + 9.f * x; }
inline float attackMs(float x) { return 1.5f + 42.f * x * x; }
inline float releaseMs(float x) { return 60.f + 890.f * x * x; }

// The charge on each of 256 stages moves only on a clock edge. Vary
// the clock, not the read address. The slowest clock is ~11 kHz, so
// filter on both sides and reconstruct between edges instead of holding.
class BucketLine {
    std::array<float, 256> cells{};
    unsigned head = 0;
    float clock = 0, speed = .4f, smooth = 0, out = 0;
    float x1 = 0, x2 = 0, x3 = 0, previous = 0;

    // Cubic B-spline: continuous slope across ticks and no ringing on
    // hard attacks. Build the playback curve only when the clock ticks.
    struct Curve {
        float a, b, c, d;
        float at(float t) const { return ((a*t + b)*t + c)*t + d; }
    } playback{};
    static Curve curve(float w, float x, float y, float z) {
        return {((z - w) + 3.f * (x - y)) / 6.f, .5f * (w + y) - x,
                .5f * (y - w), (w + 4.f*x + y) / 6.f};
    }
public:
    float step(float input, float target, float cutoff) {
        speed += .003f * (target - speed);
        clock += speed;
        if (clock >= 1.f) {
            clock -= 1.f;
            // The next two charges are still in the line. Read before
            // overwriting so the curve stays centred on the 256th tap.
            playback = curve(previous, cells[head], cells[(head + 1) & 255],
                             cells[(head + 2) & 255]);
            previous = cells[head];
            // One host sample of lookahead for the fractional input edge.
            cells[head] = curve(x3, x2, x1, input).at(1.f - clock / speed);
            head = (head + 1) & 255;
        }
        x3 = x2;
        x2 = x1;
        x1 = input;
        smooth += cutoff * (playback.at(clock) - smooth);
        out += cutoff * (smooth - out);
        return out;
    }
};

struct TapeHead {
    float low = 0, high = 0, previous = 0;
    float step(float x, float amount, float wear) {
        // Head bump and loss of treble precede a soft magnetic knee.
        low += .019f * (x - low);
        high += (.91f - .62f * wear) * (x - high);
        float record = high + (.09f + .38f * wear) * low;
        float flux = record + .17f * wear * (previous - record);
        previous = record;
        float drive = 1.f + 6.f * amount;
        float hot = flux * drive;
        float playback = hot / (1.f + std::abs(hot)) * (1.25f - .58f * amount);
        return x + amount * (playback - x);
    }
};

// CE calls voice zero after summing. A note start or individual voice
// falling asleep must not restart the clock or the stereo envelope.
class Amplifier {
    BucketLine chorusL, chorusR;
    TapeHead tapeL, tapeR;
    float dc = 0, bass = 0, speaker = 0, cone = 0, cabinet = 0;
    float phase = 0, lamp = 0, depth = 0;
    float sweep = 0, drift = 0, in1 = 0, in2 = 0, mix = 0;
    float tape = 0, squeeze = 0, envelope = 0;
    int flush = 0;

    static float pulse(float t, float chop) {
        // A slightly uneven duty cycle followed by the lamp's finite rise
        // and slower fall. Chop turns the rounded wave into a soft square.
        float x = sine(t + .038f * sine(t + .22f));
        float k = 8.f * chop * chop;
        return x * (1.f + k) / (1.f + k * std::abs(x));
    }
    static void advance(float& t, float hz) {
        t += hz * block / rate;
        if (t >= 1.f) t -= 1.f;
    }
    static float lampStage(float input, float drive) {
        return input * (1.f + .46f * drive) / (1.f + drive * std::abs(input));
    }
    // At block boundaries discard only zero-target residue, well below the
    // audible bypass threshold. A nonzero target always keeps smoothing.
    static constexpr float bypass = .00001f;
    bool idle(const Voice& p) {
        constexpr float settled = 1.e-8f;
        if (flush || p.param(Tremolo) || p.param(Chorus) || p.param(Tape) || p.param(Compression))
            return false;
        if (depth > settled || mix > settled || tape > settled || squeeze > settled)
            return false;
        depth = mix = tape = squeeze = 0.f;
        return true;
    }

    static void follow(float& envelope, float peak, float attack, float release) {
        envelope += (peak > envelope ? attack : release) * (peak - envelope);
    }

    void chorus(float* left, float* right, const Voice& p) {
        const float target = .60f * p.param(Chorus);
        const float dirt = p.param(Dirt);
        const float cutoff = .56f - .31f * dirt;
        float motion = 3.15f * p.param(Depth) * sine(sweep);
        motion += .22f * dirt * sine(drift);
        const float delay = delayMs(p.param(Delay));
        const float clockL = (256000.f / rate) / (delay + motion);
        const float clockR = (256000.f / rate) / (delay - .91f * motion);
        for (int i = 0; i < block; ++i) {
            mix += .003f * (target - mix);
            const bool on = mix > bypass;
            // Keep clocking silence through the line after a bypass.
            if (on) flush = rate / 25;
            if (!flush) continue;
            --flush;
            const float signal = left[i];
            float hot = on ? signal * (1.f + .9f * dirt) : 0.f;
            float clipped = hot / (1.f + 1.8f * dirt * std::abs(hot));
            in1 += cutoff * (clipped - in1);
            in2 += cutoff * (in1 - in2);
            float wetL = chorusL.step(in2, clockL, cutoff);
            float wetR = chorusR.step(in2, clockR, cutoff);
            if (on) {
                left[i] += mix * (wetL - signal);
                right[i] += mix * (wetR - signal);
            }
        }
    }

    static void advanceLamp(float& lamp, float light) {
        lamp += (light > lamp ? .008f : .003f) * (light - lamp);
    }

    void tremolo(float* left, float* right, const Voice& p, float light, float slope) {
        if (!depth && !p.param(Tremolo)) {
            // Keep lamp timing but leave the audio buffers untouched.
            for (int i = 0; i < block; ++i) {
                advanceLamp(lamp, light);
                light += slope;
            }
            return;
        }
        const float width = 1.f - 2.f * p.param(Spread);
        const float target = .82f * p.param(Tremolo);
        float brightness = lamp, amount = depth;
        const float drive = p.param(LampDrive);
        for (int i = 0; i < block; ++i) {
            advanceLamp(brightness, light);
            light += slope;
            amount += .003f * (target - amount);
            if (amount > bypass) {
                float grit = 2.7f * amount * drive;
                left[i] = lampStage(left[i] * (1.f + brightness * amount), grit);
                right[i] = lampStage(right[i] * (1.f + brightness * amount * width), grit);
            }
        }
        lamp = brightness;
        depth = amount;
    }

    void tapeDrive(float* left, float* right, const Voice& p) {
        const float target = p.param(Tape);
        const float wear = p.param(Wear);
        // Keep head history local across the in-place stereo pass.
        TapeHead l = tapeL, r = tapeR;
        for (int i = 0; i < block; ++i) {
            tape += .003f * (target - tape);
            if (tape > bypass) {
                left[i] = l.step(left[i], tape, wear);
                right[i] = r.step(right[i], tape, wear);
            } else {
                l = r = {};
            }
        }
        tapeL = l;
        tapeR = r;
    }

    static void limit(float& l, float& r, float peak) {
        if (peak > .82f) {
            float excess = peak - .82f;
            float scale = (.82f + excess / (1.f + 6.25f * excess)) / peak;
            l *= scale;
            r *= scale;
        }
    }

    void dynamics(float* left, float* right, float target, float attack, float release) {
        float amount = squeeze, peakLevel = envelope;
        for (int i = 0; i < block; ++i) {
            amount += .003f * (target - amount);
            // A single follower preserves the stereo image.
            float peak = std::max(std::abs(left[i]), std::abs(right[i]));
            follow(peakLevel, peak, attack, release);
            if (amount > bypass) {
                float threshold = .32f - .26f * amount;
                float excess = std::max(0.f, peakLevel - threshold);
                float level = (1.f + .65f * amount) / (1.f + 7.f * amount * excess);
                left[i] *= level;
                right[i] *= level;
                peak *= level;
            }
            limit(left[i], right[i], peak);
        }
        squeeze = amount;
        envelope = peakLevel;
    }

    template<bool pedals>
    void processBlock(float* left, float* right, const Voice& p) {
        float light = pulse(phase, p.param(Chop));
        advance(phase, tremHz(p.param(Speed)));
        const float slope = (pulse(phase, p.param(Chop)) - light) / block;
        const float gain = 1.f + 3.6f * p.param(Preamp);
        const float attack = 1000.f / (rate * attackMs(p.param(Attack)));
        const float release = 1000.f / (rate * releaseMs(p.param(Recovery)));
        // Keep the cabinet history local across writes to the stereo buffers.
        float brightness = lamp, peakLevel = envelope;
        const float target = p.param(Cabinet);
        float mixCab = cabinet, offset = dc, low = bass, driver = speaker, output = cone;
        for (int i = 0; i < block; ++i) {
            mixCab += .003f * (target - mixCab);
            float dry = .5f * (left[i] + right[i]);
            offset += .0056f * (dry - offset);
            low += .032f * (dry - offset - low);
            float input = (dry - offset + .38f * low) * gain;
            float pre = input / (1.f + .85f * std::abs(input));
            driver += .57f * (pre - driver);
            output += .42f * (driver - output);
            float signal = dry + mixCab * (.81f * output - dry);
            float l = signal, r = signal;
            if constexpr (!pedals) {
                advanceLamp(brightness, light);
                light += slope;
                float peak = std::abs(signal);
                follow(peakLevel, peak, attack, release);
                limit(l, r, peak);
            }
            left[i] = l;
            right[i] = r;
        }
        cabinet = mixCab;
        dc = offset;
        bass = low;
        speaker = driver;
        cone = output;

        // Process each pedal in place. Only skip a stage if both the target
        // and its history are idle. The lamp and follower always run.
        if constexpr (pedals) {
            if (flush || mix || p.param(Chorus)) chorus(left, right, p);
            tremolo(left, right, p, light, slope);
            if (tape || p.param(Tape)) tapeDrive(left, right, p);
            dynamics(left, right, p.param(Compression), attack, release);
        } else {
            lamp = brightness;
            envelope = peakLevel;
        }
        advance(sweep, chorusHz(p.param(ChorusSpeed)));
        advance(drift, .173f);
    }
public:
    void process(float* left, float* right, const Voice& p) {
        if (idle(p)) processBlock<false>(left, right, p);
        else processBlock<true>(left, right, p);
    }
};
} // namespace tines
