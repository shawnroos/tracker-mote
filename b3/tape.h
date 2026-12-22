#pragma once
#include "controls.h"

namespace b3 {
// One variable-speed clock per part, not a detune LFO per voice. Move
// the wheel read position instead of delaying stereo audio. The scanner,
// cabinet, contact timing and envelopes still run in real time.
struct Transport {
    uint64_t offset = 0; // signed displacement, modulo 2^32 frames, Q32.32
    int32_t speed = 0;   // departure from unity in Q0.32
    uint32_t slow = 0, drift = 0, eccentric = 0, fast = 0, flutter = 0, jitter = 0;

    static constexpr uint32_t step(double hz) {
        return uint32_t(hz * (4294967296.0 * block / rate) + .5);
    }
    void advance(const Controls& c) {
        offset += int64_t(speed) * block;
        slow += step(.39);
        drift += step(.134);
        eccentric += step(.617);
        fast += step(6.2);
        flutter += step(9.71);
        jitter += step(.89);
        if (!c[Wow] && !c[Flutter]) {
            speed = 0;
            return; // Keep accumulated displacement: bypass must not jump phase.
        }
        // Angular wander keeps the two rates from sounding like regular vibrato.
        constexpr float perRadian = 4294967296.f / 6.28318530718f;
        float wow = .70f * pickup(slow + int32_t(.76f * perRadian * pickup(drift)))
                  + .30f * pickup(eccentric + uint32_t(.97f * perRadian));
        float fluttering = .57f * pickup(fast + int32_t(1.9f * perRadian * pickup(jitter)))
                         + .43f * pickup(flutter);
        float cents = 20.f*c[Wow]*wow + 4.f*c[Flutter]*fluttering;
        // exp2(cents/1200) - 1, within 0.001 cent over the full range.
        float d = cents * .00057762265f;
        speed = int32_t(4294967296.f * d * (1.f + .5f*d + d*d/6.f));
    }
    uint32_t phase(int wheel, uint32_t frame) const {
        return phaseAt(wheel, frame + uint32_t(offset >> 32))
             + uint32_t((uint64_t(steps[wheel]) * uint32_t(offset)) >> 32);
    }
    uint32_t increment(int wheel) const {
        return steps[wheel] + uint32_t((int64_t(steps[wheel]) * speed) >> 32);
    }
};

struct TapeColour {
    float wear = 0, low = 0;
    float process(float x, float target) {
        if (!target && !wear) return x;
        wear += .004f * (target - wear);
        if (!target && wear < .00001f) {
            wear = low = 0;
            return x;
        }
        // Gently compress peaks and roll off the top as oxide wears.
        float driven = x * (1.f + 4.f * wear);
        float rounded = x / (1.f + .38f * (driven < 0 ? -driven : driven));
        float tone = x + wear * (rounded - x);
        low += (.91f - .74f * wear) * (tone - low);
        return tone + wear * (low - tone);
    }
};
} // namespace b3
