#pragma once

#include "controls.h"
#include "instrument.h"
#include <cstdint>

namespace bow {
// Independent of the bow-noise generator. Random holds use eight values
// per cycle, so adding a route never changes the player's stroke sequence.
struct ModWave {
    float phase = 0, error = 0;
    uint32_t cycle = 0;

    float read(int shape, uint32_t seed) const {
        switch (shape) {
        case 0: {
            const float x = 2 * phase - (phase < .5f ? 0 : 2);
            const float y = 4 * x * (1 - skan::Abs(x));
            return .5f + .5f * y * (.775f + .225f * skan::Abs(y));
        }
        case 1: return 1 - skan::Abs(2 * phase - 1);
        case 2: return phase;
        case 3: return 1 - phase;
        case 4: return phase < .5f ? 1 : 0;
        default: {
            uint32_t n = seed + 8 * cycle + static_cast<uint32_t>(Clamp(8 * phase, 0, 7));
            n = (n ^ (n >> 16)) * 0x7feb352dU;
            n = (n ^ (n >> 15)) * 0x846ca68bU;
            return (n >> 8) * (1.f / 16777216);
        }
        }
    }
    void advance(float dt, float bpm, int sync, float hz, bool loop) {
        const float speed = sync ? bpm / (15 * cycles[sync].steps) : hz;
        // Retain the fractional part lost to rounding on 512-step cycles.
        const float delta = dt * speed - error;
        const float next = phase + delta;
        error = (next - phase) - delta;
        phase = next;
        if (phase >= 1) {
            if (loop) {
                phase -= 1;
                ++cycle;
            } else {
                phase = 1;
                error = 0;
            }
        }
    }
};

struct EnvelopeIds { Control wave, loop, attack, decay, sustain, release, duration, sync; };
struct LfoIds { Control retrig, wave, sync, hz, polarity; };
constexpr EnvelopeIds envelopes[] = {
    {Env1Wave, Env1Loop, Env1Attack, Env1Decay, Env1Sustain, Env1Release, Env1Time, Env1Rate},
    {Env2Wave, Env2Loop, Env2Attack, Env2Decay, Env2Sustain, Env2Release, Env2Time, Env2Rate}
};
constexpr LfoIds oscillators[] = {
    {Lfo1Retrig, Lfo1Wave, Lfo1Rate, Lfo1Hz, Lfo1Polarity},
    {Lfo2Retrig, Lfo2Wave, Lfo2Rate, Lfo2Hz, Lfo2Polarity}
};

struct ModEnvelope {
    enum Stage { Rise, Fall, Hold, Lift, Done } stage = Rise;
    float level = 0, progress = 0, lifted = 0;
    ModWave wave;

    void release() {
        if (stage == Lift || stage == Done) return;
        lifted = level;
        stage = Lift;
        progress = 0;
    }
    float tick(const float* p, const EnvelopeIds& ids, bool gate, float dt, float bpm, uint32_t seed) {
        const int shape = int(p[ids.wave] + .5f);
        const bool loop = p[ids.loop] >= .5f;
        if (!gate && (shape != 1 || loop)) release();
        if (stage == Done) return 0;
        if (stage == Lift) {
            progress = Clamp(progress + dt / p[ids.release], 0, 1);
            level = lifted * (1 - progress);
            if (progress >= 1) stage = loop && gate ? Rise : Done;
            return level;
        }
        if (shape >= 3) {
            level = wave.read(shape - 3, seed);
            wave.advance(dt, bpm, int(p[ids.sync] + .5f), 1 / p[ids.duration], loop);
            return level;
        }
        if (stage == Rise) {
            level = Clamp(level + dt / p[ids.attack], 0, 1);
            if (level == 1) stage = shape == 2 ? Hold : Fall;
        } else if (stage == Fall || shape == 1) {
            progress = Clamp(progress + dt / p[ids.decay], 0, 1);
            level = 1 - progress * (1 - (shape == 1 ? 0 : p[ids.sustain]));
            if (progress == 1) {
                stage = shape == 1 ? (loop && gate ? Rise : Done) : Hold;
                progress = 0;
            }
        } else {
            level = shape == 2 ? 1 : p[ids.sustain];
        }
        if (stage == Hold && loop) release();
        return level;
    }
};

struct Modulators {
    ModEnvelope env[2];
    ModWave lfo[2];
    float value[sources]{};

    void strike(const float* settings) {
        for (int i = 0; i < 2; ++i) {
            env[i] = {};
            if (settings[oscillators[i].retrig] >= .5f) lfo[i] = {};
        }
    }
    void tick(const float* settings, bool gate, int frames, float bpm, uint32_t seed) {
        const float dt = frames / rate;
        bpm = skan::IsFinite(bpm) && bpm > 0 ? Clamp(bpm, 1, 999) : 120;
        for (int i = 0; i < 2; ++i) {
            value[i] = env[i].tick(settings, envelopes[i], gate, dt, bpm, seed + 1777*i);
            const auto& ids = oscillators[i];
            const float v = lfo[i].read(int(settings[ids.wave] + .5f), seed + 1777*(i+2));
            value[i+2] = settings[ids.polarity] >= .5f ? 2*v - 1 : v;
            lfo[i].advance(dt, bpm, int(settings[ids.sync] + .5f), settings[ids.hz], true);
        }
    }
    // Accumulate signed depths before clamping once. The base is the host's
    // macro-adjusted value, never the output of the previous block.
    void apply(const float* base, float* current, float slew) const {
        for (int i = 0; i < destinationCount; ++i) {
            const int id = destinations[i];
            const auto& spec = controls[id];
            float delta = 0;
            for (int s = 0; s < sources; ++s) delta += value[s] * base[Matrix + i*sources + s];
            const float span = id == Pitch ? 12 : spec.max - spec.min;
            const float next = Clamp(base[id] + span * delta, spec.min, spec.max);
            current[id] += slew * (next - current[id]);
        }
    }
};
} // namespace bow
