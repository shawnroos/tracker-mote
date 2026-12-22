#pragma once
#include "instrument.h"
#include <cstdint>

namespace bow {
// The hair releases at a higher mismatch than the one that recaptures it.
// Two compliant branches replace an instantaneous friction curve. Each
// corrects at most the difference between free string and bow velocities.
struct Contact {
    bool stuck = true;
    float grip(float mismatch, float threshold) {
        const float speed = skan::Abs(mismatch);
        if (stuck) {
            if (speed > threshold) stuck = false;
        } else if (speed < .72f * threshold) {
            stuck = true;
        }
        const float u = speed * (stuck ? .85f : 1.17f) / threshold;
        return 1 / (1 + u*u*u*u);
    }
};

// Distance is integrated from bow speed. Near the tip and frog the bow
// slows, reverses and catches again. The string itself keeps vibrating.
struct BowArm {
    float distance = 0, direction = 1, motion = 1;
    int reversals = 0;
    void begin(bool up) {
        distance = 0;
        motion = direction = up ? -1.f : 1.f;
        reversals = 0;
    }
    void move(float speed, int frames) {
        distance += speed * frames / (rate * 1.51f);
        if (distance >= 1) {
            distance -= 1;
            direction = -direction;
            ++reversals;
        }
        const float edge = distance > .5f ? 1 - distance : distance;
        motion = direction * (reversals == 0 && distance < .5f ? 1.f :
            skan::SmoothStep(Clamp(edge * 87, 0, 1)));
    }
};

// Velocity changes the friction threshold as well as the bow speed. A
// separate pressure impulse on firm attacks fades as the string catches.
// Keep the normal playing range close to the original stroke at v = .8.
struct Touch {
    float travel, load, rise, bite, hair;

    static Touch at(float velocity, Stroke style) {
        const float v = velocity;
        const float strong = skan::SmoothStep(Clamp((v - .62f) / .38f, 0, 1));
        const float accent = strong * (style == Dolce ? .32f : 1.f);
        return {
            .085f + v * (.87f + .125f * v * v),
            .84f + .21f * v + .04f * v * v * v,
            1.52f - .61f * v - .19f * accent,
            .24f * accent - .075f * (1 - v),
            .56f + .52f * v + .26f * accent,
        };
    }
};

// A player's preparation for the next stroke. Separate phase walks keep
// repeats distinct without consuming the sample-rate rosin noise stream.
// Unsigned wrap is deliberate: no short table cycles or timer dependence.
struct StrokeFeel {
    float weight = 0, placement = 0, roll = 0;

    static float signedPhase(uint32_t x) {
        return (x >> 8) * (1.f / 8388608) - 1;
    }
    static StrokeFeel prepare(uint32_t player, uint32_t stroke, uint32_t key) {
        // Different hands start at different points. Adjacent pitches must
        // not receive near-identical seeds even when assigned to fresh voices.
        const uint32_t start = player * 2654435769U + key * 1289257181U;
        return {signedPhase(start + stroke * 1640531527U),
                signedPhase(start * 31U + stroke * 1186328327U),
                signedPhase(start * 71U + stroke * 1779033703U)};
    }
};

struct Articulation {
    float rise, accent, bite, release, noise;
};
constexpr Articulation styles[] = {
    {1.f, .06f, .04f, 1.f, 1.f},       // Natural
    {1.65f, 0, -.06f, 1.14f, .52f},    // Dolce
    {.26f, .38f, .24f, .75f, 1.68f},   // Martele
    {.42f, .14f, .08f, .38f, 1.15f}    // Detache
};
} // namespace bow
