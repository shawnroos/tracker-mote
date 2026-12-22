#pragma once

#include "controls.h"

namespace strung {

// Per-strike state. Never advance the plectrum's random sequence from a
// modulation source: changing the rate must not change the pick noise.
class Modulator {
    uint32_t seed = 0;
    float key = 0, held = 0, phase = 0, env = 1, from = 0, to = 0;
    float random() {
        seed = seed * 1664525u + 1013904223u;
        return float(seed >> 8) / 8388608.f - 1.f;
    }
public:
    void start(int note, uint32_t strike) {
        seed = strike;
        key = std::clamp((note - 60.f) / 24.f, -1.f, 1.f);
        phase = 0;
        env = 1;
        held = from = random();
        to = random();
    }

    template<class Sine>
    float step(Source source, float velocity, float cycles, Sine sine) {
        float t = phase;
        float envelope = env;
        float drift = from + (to - from) * t * t * (3 - 2 * t);
        phase += cycles;
        if (phase >= 1) {
            phase -= 1;
            from = to;
            to = random();
        }
        // One time constant per cycle; cycles is below 0.05 per block.
        env *= 1.f - cycles + .5f * cycles * cycles;
        switch (source) {
            case Source::Velocity: return velocity;
            case Source::Key: return key;
            case Source::Pluck: return envelope;
            case Source::Lfo: return sine(t);
            case Source::Drift: return drift;
            case Source::Random: return held;
            default: return 0;
        }
    }
};
} // namespace strung
