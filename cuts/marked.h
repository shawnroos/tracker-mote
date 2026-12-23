#pragma once

#include "middle.h"

namespace cuts {

// A signed distance from the musician's mark, in units of Travel. At
// note-on we're moving through zero, not starting from rest behind it.
inline float markedTurn(Cut cut, float push) {
    if (cut == Baby) return .55f * push;
    if (cut == Chirp) return .82f * push;
    return .6f + .4f * push; // Crab: leave time for a closed-fader reset
}

// The next fingers land slightly closer together. Open the first finger
// right on the mark, even with Space fully clockwise.
inline Move fingerRoll(float u, const Spacing& gap) {
    const float tap = 4 * u * (.87f + .13f*u);
    return {.41f*u, u < 1 && fraction(tap) < gap.range(.96f, .5f, .105f)};
}

inline Move markedTurnMove(Cut cut, float t, float push, float space, bool middle, float feel) {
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
        const float cycle = baby ? t : fraction(scores[cut].loopCycles*t);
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

// Slip a one-way stroke back to the mark during a muted return. Join at
// halfway and leave at the same point. The lower Play key still traverses
// the full remainder on a tap; its held figure loops the first half.
inline Move passAt(Cut cut, float t, float space, bool middle) {
    const Spacing gap{space};
    switch (cut) {
        case Backward: return {-t, t < gap.range(1, 1, .22f)};
        case Backspin: return {t * (t - 2), t < gap.range(1, 1, .22f)};
        case Twiddle: {
            const float finger = 2 * t * (.87f + .13f * t);
            return {t, fraction(finger) < gap.range(.96f, .5f, .105f)};
        }
        case Hydroplane: {
            // Enter halfway through a catch, at speed rather than at rest.
            const float count = middle ? 7 : 10;
            const float u = fraction(count*t + .5f);
            return {t + (skan::SmoothStep(u) - u)/count, gap.strokeOpen(u)};
        }
        case Play: return {t, !middle || t < .51f};
        default: return move(cut, t, .5f, space);
    }
}

inline Move markedPass(Cut cut, float t, float push, float space, bool middle, float feel) {
    if (!middle) return passAt(cut, t, space, false);
    const int cycles = scores[cut].loopCycles;
    const float u = fraction(cycles * t);
    const float bias = (1.5f*(push-.5f) + .16f*feel) * u * (1-u);
    const float phase = fraction(.5f + u + bias);
    Move m = passAt(cut, phase, space, true);
    // Fade before the reset without jumping the needle during the fade.
    if (phase > .92f) m.open = false;
    return m;
}

// An open, moving point on each push. Orbit clicks must miss the mark
// even at maximum Space. Transform lands in the first of its three gates.
inline float crossing(Cut cut) {
    switch (cut) {
        case Orbit1: case Orbit2: case LateOrbit: case ChirpFlare: return .08f;
        case TearFlare: return .045f;
        case Transform: return 1.f/6;
        case Tear: case FrontTear: return .25f;
        case Drill: return .09f;
        default: return .43f;
    }
}

// The record's crossing and stroke origin depend on the key, not on
// phase, hand pressure, or automation. Resolve them once per strike.
struct Rub {
    Cut score = Baby;
    float at = 0, origin = 0;

    void begin(Cut cut) {
        score = cut == ChirpFlare ? Orbit1 : scores[cut].cycles > 1 ? Baby : cut;
        at = crossing(cut);
        origin = cut == FrontTear || cut == TearFlare ? splitStroke(at) : stroke(at);
    }
};

inline Move markedRub(const Rub& rub, Cut cut, float t, float split, float space, bool first, float depth) {
    const bool push = t < split;
    const float u = push ? t/split : (1-t)/(1-split);
    const float at = rub.at;
    // Skip only the initial approach. Every pull and subsequent push
    // keeps the lead-in on the other side of the mark.
    const float x = (first && push) || cut == ChirpFlare ? at + (1-at)*u : u;
    Move m = roundTrip(rub.score, push ? .5f*x : 1-.5f*x, .5f, space);
    // Preserve both the mark and the far turn when varying held depth.
    m.position = (m.position - rub.origin) * (depth + (1-depth)*m.position);
    const Spacing gap{space};
    if (cut == Drill) m.open = x < gap.range(.98f, .675f, .12f);
    if (cut == Tear || cut == FrontTear) {
        // Keep the marked syllable, then the second half of the split.
        const bool splitLeg = (cut == FrontTear) == push;
        m.open = space <= .5f || skan::Abs(m.position) < gap.range(1, 1, .13f)
                 || (splitLeg && gap.strokeOpen(fraction(2*x)));
    }
    return m;
}

inline Move markedMove(const Rub& rub, Cut cut, Family family, float t, float push, float space, bool middle, float feel) {
    if (family == Family::MarkTurn)
        return markedTurnMove(cut, t, push, space, middle, feel);
    if (family == Family::Pass) return markedPass(cut, t, push, space, middle, feel);

    const float split = push + .038f*feel;
    if (family == Family::Flare) {
        // Start on the chirp, join the orbit at its far turn. The held
        // figure runs pull → chirp → push, without restarting the attack.
        if (middle) t = fraction(eased(t, (1 + 2*split)/3, feel));
        if (t < 1.f/3) {
            const float u = 3*t;
            const float x = u < split ? u/split : (1-u)/(1-split);
            const float pos = x*(2-x);
            return {pos, pos < Spacing{space}.range(.92f, .4f, .075f)};
        }
        return markedRub(rub, cut, (3*t-1)*.5f, split, space, true, 1);
    }
    const int cycles = scores[cut].cycles;
    const float phase = t * cycles;
    if (!middle) return markedRub(rub, cut, fraction(phase), split, space, phase < 1, 1);
    // Tighten the hand on held figures without moving the crossing.
    const float depth = (cut == Drag ? .92f : .78f) + .06f*feel;
    return markedRub(rub, cut, fraction(eased(fraction(phase), split, feel)), split, space, false, depth);
}

} // namespace cuts
