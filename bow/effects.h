#pragma once

#include "controls.h"

namespace bow {
// Per-voice insert, downstream of the physical model. Keep the direct
// signal centred: both widening effects contribute only to the sides.
struct Effects {
    float history[1024]; // tap() requires both samples to have been written.
    unsigned head = 0, age = 0;
    float bass = 0, phase = 0, pulse = 0, warmthL = 0, warmthR = 0;

    void reset() {
        head = age = 0; // the read guard masks old delay samples
        bass = phase = pulse = warmthL = warmthR = 0;
    }
    static float wave(float p) { return 4 * p * (1 - skan::Abs(p)); }
    float tap(float lag) const {
        const unsigned n = static_cast<unsigned>(lag);
        if (age <= n) return 0;
        const float a = history[(head - n) & 1023];
        return a + (lag - n) * (history[(head - n - 1) & 1023] - a);
    }
    static float tape(float x, float& warmth, float drive) {
        // Soften the hair noise, then round peaks with a little makeup gain.
        warmth += .26f * (x - warmth);
        x += .62f * drive * (warmth - x);
        return x * (1 + 1.35f * drive) / (1 + 9 * drive * skan::Abs(x));
    }
    // Insert controls are constant across the chunk. The per-frame fade
    // and both delay heads still advance in the original sample order.
    [[gnu::noinline]] void processBlock(float* __restrict left, float* __restrict right, int count,
                                        const float* p, const float* __restrict fades) __restrict__ {
        const float width = p[Width], chorus = p[Chorus], drive = p[Tape];
        const float tremolo = p[Tremolo], pulseRate = p[Rate];
        // Only chorus uses the fade table. With it off, the history guard
        // and bass reset are constant and the two warmth states stay local.
        if (chorus == 0) {
            for (int i = 0; i < count; ++i)
                process(left[i], right[i], width, 0, drive, tremolo, pulseRate, 1);
            return;
        }
        for (int i = 0; i < count; ++i) {
            float l = left[i], r = right[i];
            process(l, r, width, chorus, drive, tremolo, pulseRate, fades[i]);
            left[i] = l;
            right[i] = r;
        }
    }
    [[gnu::always_inline]] void process(float& l, float& r, float width, float chorus, float drive,
                 float tremolo, float pulseRate, float fade) {
        if (drive > 0) {
            l = tape(l, warmthL, drive);
            r = tape(r, warmthR, drive);
        }
        const float mid = .5f * (l + r);
        float side = .5f * (l - r) * width;
        if (chorus > 0) {
            // Opposite pitch excursions, different delays (8–18 ms).
            // Remove low fundamentals from the moving stereo image.
            bass += .024f * (mid - bass);
            // A macro can bring the delay in mid-stroke. Taper the start
            // of the recorded signal so neither read head hits a step.
            const float input = mid - bass;
            history[head] = age < 128 ? input * (age / 128.f) : input;
            const float motion = wave(phase);
            side += .63f * chorus * fade * (tap(417 + 61 * motion) - tap(707 - 74 * motion));
            head = (head + 1) & 1023;
            if (age < 1024) ++age;
            phase += 2 * .61f / rate;
            if (phase >= 1) phase -= 2;
        } else {
            age = 0;
            bass = 0;
        }
        // Bound the side, not the two channels separately: a mono sum
        // then recovers the treated centre even on the loudest attacks.
        const float room = .8f - skan::Abs(mid);
        side = Clamp(side, -room, room);
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        // Preserve the packed synth's rounding when depth and rate move
        // outside the loop. Fast math otherwise scales the wave first.
        const float offset = __builtin_fmaf(4 * pulse, 1 - skan::Abs(pulse), -1.f);
        const float amp = __builtin_fmaf(.46f * tremolo, offset, 1.f);
        pulse = __builtin_fmaf(2.f / rate, pulseRate, pulse);
#else
        const float amp = 1 - .46f * tremolo * (1 - wave(pulse));
        pulse += 2 * pulseRate / rate;
#endif
        if (pulse >= 1) pulse -= 2;
        l = amp * (mid + side);
        r = amp * (mid - side);
    }
};
} // namespace bow
