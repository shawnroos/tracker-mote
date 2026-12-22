#pragma once

#include "instrument.h"

namespace bow {
// A pulled string has two straight segments. At release their slopes pass
// the bridge once; from then on only the string and body supply energy.
struct Pluck {
    float point = 0, level = 0, softness = 0, force = 0, phase = 0;
    float brush = 0;
    int remaining = 0;

    void start(float position, float pressure, float speed, float touch, float attack,
               float gauge, float weight, float placement, bool muted) {
        point = Clamp(.075f + .425f * position + .019f * placement, .055f, .5f);
        // A firmer finger releases faster and excites more upper partials.
        const float hardness = Clamp(.50f * pressure + .52f * touch + .07f * weight, 0, 1);
        softness = (1 + 5 * attack + .65f * gauge) * (1 - .78f * hardness);
        level = (.17f + .62f * speed) * touch * (1 + .105f * weight) / (.58f + point);
        brush = .14f * hardness;
        phase = force = 0;
        // Backstop for an indefinitely held gate, after the physical decay.
        remaining = static_cast<int>(rate * (muted ? 1.2f : 5.f));
    }
    float step(float period, float grain) {
        const float end = Clamp((1 - phase) * period, 0, 1);
        const float corner = Clamp((point - phase) * period, 0, 1);
        phase += 1 / period;
        const float slope = corner - point * end;
        const float release = level * (slope + brush * grain * corner);
        force += (release - force) / (1 + softness * .026f * period);
        return force;
    }
    bool exciting() const { return phase < 1 || skan::Abs(force) > .000001f; }
};
} // namespace bow
