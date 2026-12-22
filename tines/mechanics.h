#pragma once
#include <algorithm>
#include <cstdint>
#include <iterator>

namespace tines {

// Each key keeps its regulation across voices, resets and repeated strikes.
// Independent salts avoid making every sharp note also the brightest one.
struct Regulation {
    float cents, pickup, hardness, mounting, spring, damper;

    static Regulation at(int note) {
        auto tolerance = [note](uint32_t salt) {
            uint32_t bits = uint32_t(note) ^ salt;
            bits ^= bits >> 16;
            bits *= 0x7feb352du;
            bits ^= bits >> 15;
            bits *= 0x846ca68bu;
            bits ^= bits >> 16;
            return float(bits >> 8) / 8388608.f - 1.f;
        };
        return {note == 69 ? 0.f : 2.4f * tolerance(13),
                .006f * tolerance(43), .024f * tolerance(79),
                1.f + .075f * tolerance(101), 1.f + .002f * tolerance(151),
                1.f + .065f * tolerance(191)};
    }
};

// Two audible families at the pickup: a short clang and a longer ring. Ratios follow persistent peak clusters, not every sideband.
// These are effective modes; the recordings cannot identify a unique fork.
struct Resonances {
    int note;
    float clangRatio, clangLevel, clangTime;
    float ringRatio, ringLevel, ringTime;

    static Resonances at(int note, float spring) {
        static constexpr Resonances regions[] = {
            {29, 20.70f, .36f, .080f, 7.20f, .78f, .116f},
            {35, 20.46f, .32f, .086f, 7.54f, .65f, .094f},
            {40, 20.80f, .26f, .057f, 7.37f, .76f, .075f},
            {43, 20.80f, 0.f,  .045f, 7.36f, .78f, .070f},
            {44,  2.73f, 0.f,  .044f, 7.35f, .78f, .066f},
            {50,  2.62f, .77f, .077f, 7.27f, .62f, .08f},
            {55,  2.53f, .80f, .036f, 7.26f, .35f, .095f},
            {59,  2.51f, .63f, .053f, 7.36f, .32f, .120f},
            {62,  2.52f, .58f, .045f, 7.34f, .33f, .126f},
            {65,  2.49f, .45f, .038f, 7.42f, .35f, .140f},
            {71,  2.38f, .25f, .032f, 7.15f, .58f, .097f},
            {76,  2.39f, .15f, .028f, 7.38f, .29f, .060f},
            {81,  2.22f, .07f, .022f, 6.98f, .15f, .041f},
            {86,  2.30f, .05f, .020f, 6.52f, .30f, .027f},
            {91,  2.31f, .04f, .019f, 6.31f, .14f, .018f},
            {96,  2.19f, .03f, .018f, 6.28f, .09f, .017f}
        };
        for (unsigned i = 1; i < std::size(regions); ++i) {
            const auto& a = regions[i - 1];
            const auto& b = regions[i];
            if (note <= b.note || i == std::size(regions) - 1) {
                float t = std::clamp(float(note - a.note) / (b.note - a.note), 0.f, 1.f);
                auto mix = [t](float lo, float hi) { return lo + t * (hi - lo); };
                return {note, mix(a.clangRatio, b.clangRatio) * spring,
                        mix(a.clangLevel, b.clangLevel), mix(a.clangTime, b.clangTime),
                        mix(a.ringRatio, b.ringRatio) * spring,
                        mix(a.ringLevel, b.ringLevel), mix(a.ringTime, b.ringTime)};
            }
        }
        return regions[0];
    }
};

// One-sided, damped quadratic contact. Velocities use the incoming strike as
// the unit; time is scaled by the nominal contact duration. The hammer can
// push, never pull, and separates on rebound. Integrate short strikes in
// substeps so even the highest keys have at least 12 contact steps.
struct Hammer {
    float speed = 0, crush = 0, dt = 0;
    int steps = 0, remaining = 0;

    static float grade(int note) {
        // Five tip regions, not a continuous low-to-high brightness ramp.
        return note < 41 ? .00f : note < 53 ? .05f : note < 65 ? .10f :
               note < 80 ? .15f : .20f;
    }

    void launch(float samples) {
        speed = 1.f;
        crush = 0.f;
        samples = std::clamp(samples, 3.f, 125.f);
        steps = samples < 6.f ? 4 : samples < 12.f ? 2 : 1;
        dt = 1.f / (steps * samples);
        remaining = int(2.f * samples);
    }

    float hit(float tineSpeed) {
        if (!remaining) return 0.f;
        --remaining;
        float impulse = 0.f;
        for (int i = 0; i < steps; ++i) {
            float relative = speed - (tineSpeed + impulse);
            crush += dt * relative;
            if (crush <= 0.f) {
                remaining = 0;
                break;
            }
            float push = dt * 18.f * crush * crush * std::max(0.f, 1.f + .24f * relative);
            speed -= .8f * push; // inverse hammer mass relative to the tine
            impulse += push;
        }
        return impulse;
    }
};

// Lossless exchange in normalized phase space. Three shears implement a
// rotation without trig or the energy growth of explicit Euler coupling.
struct Coupling {
    float half, step;
    explicit Coupling(float radiansPerSample) : half(.5f * radiansPerSample),
                                               step(2.f * half / (1.f + half * half)) {}
    void rotate(float& a, float& b) const {
        a -= half * b;
        b += step * a;
        a -= half * b;
    }
};

} // namespace tines
