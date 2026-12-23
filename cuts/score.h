#pragma once

#include "../src/dsp/util.h"

namespace cuts {

enum Cut {
    Baby, Forward, Backward, Stab, Tear, Scribble, Chirp, Transform,
    Orbit1, Orbit2, Crab, Hydroplane,
    Drag, Play, Backspin, Chop, FrontTear, Drill, ChirpFlare, Syncopate,
    LateOrbit, TearFlare, Twiddle, Brake, CutCount
};

// One natural phrase at speed 1. Depth scales the travel knob: a scribble
// crosses a fraction of the word, while a transform needs a long stroke.
constexpr float defaultTravel = .120f;
struct Score {
    const char* name;
    float seconds, travel;
    int repeatSteps; // Auto: Tracker steps per held cycle, zero follows the strike.
    // Round travel in seconds before converting to frames, so moving the
    // window code cannot change the pitch of existing Cue patches.
    constexpr Score(const char* label, float duration, float depth, int steps)
        : name(label), seconds(duration), travel(defaultTravel * depth), repeatSteps(steps) {}
};
constexpr Score scores[CutCount] = {
    {"Baby", .260f, 1, 2}, {"Forward", .120f, 1, 1}, {"Backward", .120f, 1, 1},
    {"Stab", .095f, 1, 2}, {"Tear 1+2", .345f, 1.35f, 4}, {"Scribble", .275f, .29f, 2},
    {"Chirp", .160f, .85f, 2}, {"Transform", .480f, 1.8f, 4},
    {"1-click Orbit", .340f, 1.4f, 4}, {"2-click Orbit", .420f, 1.75f, 4},
    {"Crab", .215f, 1.6f, 2}, {"Hydroplane", .340f, 2.2f, 2},
    {"Drag", .530f, 1.15f, 4}, {"Play", 0, 1, 0}, {"Backspin", .440f, 3.5f, 4},
    {"Chop", .155f, 1, 1}, {"Tear 2+1", .345f, 1.35f, 4}, {"Drill", .310f, .21f, 4},
    {"Chirp Flare", .480f, 1.4f, 4}, {"3-3-2", .520f, 2, 2},
    {"Late Orbit", .360f, 1.4f, 4}, {"Tear Flare", .460f, 1.85f, 4},
    {"Twiddle", .155f, 1.2f, 2}, {"Brake", .405f, 1.7f, 2}
};

struct Move { float position; bool open; };

inline float fraction(float x) { return x - static_cast<int>(x); }

// A push peaks early and a pull late. Both reach zero speed at the turn.
inline float stroke(float x, float skew = .24f) {
    return skan::SmoothStep(x + skew * x * (1 - x));
}

inline float splitStroke(float x) {
    return x < .5f ? .5f * stroke(2 * x) : .5f + .5f * stroke(2 * x - 1);
}

// Keep the original score at centre. At the sparse end, leave enough of
// each burst to hear it, even on two-click and tightly clustered figures.
struct Spacing {
    float amount;
    float range(float tight, float centre, float wide) const {
        const float delta = 2 * amount - 1;
        return centre + delta * (delta < 0 ? centre - tight : wide - centre);
    }
    // An open-fader gesture develops gaps at its own changes of direction,
    // not on a second clock. Keep the fast portion of each stroke audible.
    bool strokeOpen(float phase) const {
        return amount <= .5f || skan::Abs(phase - .5f) < range(.5f, .5f, .105f);
    }
};

// The record and fader are independent. A shut fader never stops the head.
// Phase is [0,1), split is the fraction devoted to pushing on a round trip.
inline Move move(Cut cut, float t, float split, float space) {
    const Spacing gap{space};
    const float duty = gap.range(.96f, .5f, .105f);
    switch (cut) {
        case Play: return {t, true};
        case Forward: return {t, t < gap.range(1, 1, .22f)};
        case Backward: return {1 - t, t < gap.range(1, 1, .22f)};
        case Backspin: return {(1 - t) * (1 - t), t < gap.range(1, 1, .22f)};
        case Syncopate: {
            const float beat = t * 8;
            float since = beat < 3 ? beat : beat < 6 ? beat - 3 : beat - 6;
            return {t, since < 2 * duty};
        }
        case Drill: t = fraction(6 * t); break;
        case ChirpFlare:
            // A short chirp followed by a full one-click orbit.
            if (t < 1.f/3) { cut = Chirp; t *= 3; }
            else { cut = Orbit1; t = (3*t - 1) * .5f; }
            break;
        case Stab: return {1 - (1 - t) * (1 - t), t < gap.range(.98f, .66f, .12f)};
        case Chop: return {t, t < gap.range(.98f, .66f, .12f)};
        case Brake: return {1 - (1 - t) * (1 - t), t < gap.range(1, 1, .22f)};
        case Twiddle: case Crab: {
            // Closed-fader finger rolls. Cluster the last fingers closer.
            float tap = (cut == Crab ? 4 : 2) * t * (.87f + .13f * t);
            return {t, skan::Abs(fraction(tap) - .5f) < duty * .5f};
        }
        case Hydroplane: {
            // Ten slip/catch cycles along ONE stroke, not ten reversals.
            float slip = fraction(10 * t);
            return {t + .1f * (skan::SmoothStep(slip) - slip), gap.strokeOpen(slip)};
        }
        case Scribble: t = fraction(4 * t); break;
        default: break;
    }
    const bool push = t < split;
    const float u = push ? t / split : (t - split) / (1 - split);
    const float x = push ? u : 1 - u;
    if ((cut == Tear && !push) || (cut == FrontTear && push)) return {splitStroke(x), gap.strokeOpen(fraction(2*u))};
    if (cut == Chirp) {
        // Already moving over the cue; hide the slow turn, not the attack.
        // Preserve the original float threshold, including a sample exactly
        // on the boundary at 1.2x (the old Width control at centre).
        constexpr float original = .16f + .48f * .5f;
        return {x * (2 - x), x < gap.range(.92f, original, .075f)};
    }
    if (cut == TearFlare)
        return {splitStroke(x), skan::Abs(fraction(2*u) - .5f) > gap.range(.008f, .075f, .37f)};
    bool open = gap.strokeOpen(u);
    if (cut == Drill) open = x < gap.range(.98f, .675f, .12f);
    else if (cut == LateOrbit) open = skan::Abs(u - .72f) > gap.range(.008f, .075f, .26f);
    else if (cut == Transform) open = skan::Abs(fraction(3 * u) - .5f) < duty * .5f;
    else if (cut == Orbit1) open = skan::Abs(u - .5f) > gap.range(.008f, .075f, .385f);
    else if (cut == Orbit2)
        open = skan::Abs(skan::Abs(u - .5f) - 1.f / 6) > gap.range(.008f, .075f, .154f);
    return {stroke(x), open};
}

} // namespace cuts
