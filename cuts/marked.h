#pragma once

#include "score.h"

namespace cuts {

// A signed distance from the musician's mark, in units of Travel. At
// note-on we're moving through zero, not starting from rest behind it.
inline bool hasMarkedStroke(Cut cut) {
    return cut == Baby || cut == Chirp || cut == Crab;
}

inline float markedTurn(Cut cut, float push) {
    if (cut == Baby) return .55f * push;
    if (cut == Chirp) return .82f * push;
    return .6f + .4f * push; // leave time for a closed-fader reset
}

// The next fingers land slightly closer together. Open the first finger
// right on the mark, even with Space fully clockwise.
inline Move fingerRoll(float u, const Spacing& gap) {
    const float tap = 4 * u * (.87f + .13f*u);
    return {.41f*u, u < 1 && fraction(tap) < gap.range(.96f, .5f, .105f)};
}

inline Move markedMove(Cut cut, float t, float push, float space, bool middle, float feel) {
    const Spacing gap{space};
    const float turn = markedTurn(cut, push);
    const float split = push + .038f * feel;
    if (cut == Crab) {
        if (!middle) {
            if (t < turn) return fingerRoll(t / turn, gap);
            return {.41f * (1 - stroke((t-turn)/(1-turn))), false};
        }
        // Wind back past the mark in silence. Cross it on the first tap.
        const float reset = .4f * (1 - split);
        if (t < reset) return {.41f - .5f * stroke(t/reset), false};
        const float u = (t-reset)/(1-reset);
        if (u < .18f) return {.5f*u - .09f, false};
        return fingerRoll((u-.18f)/.82f, gap);
    }

    const bool baby = cut == Baby;
    const float far = baby ? .375f : 2.f/3;
    if (!middle && t < turn) {
        // Only the portion of the push AFTER the crossing is performed.
        const float u = t / turn;
        const float x = far * u * (2 - u);
        const float width = baby ? gap.range(1, 1, .21f) : gap.range(.67f, .31f, .07f);
        return {x, x < width};
    }
    // One pull to finish, or round trips from the far turn while held.
    float u;
    if (middle) {
        const float cycle = baby ? t : fraction(2*t);
        u = cycle < 1-split ? cycle / (1-split) : (1-cycle) / split;
    } else {
        u = (t-turn) / (1-turn);
    }
    if (baby) {
        const float depth = middle ? .64f + .06f*feel : 1.f;
        const float x = far - depth * stroke(u);
        return {x, skan::Abs(x) < gap.range(1, 1, .11f)};
    }
    const float x = far - u*u;
    return {x, skan::Abs(x) < gap.range(.67f, .31f, .07f)};
}

} // namespace cuts
