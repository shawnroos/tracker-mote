#pragma once

#include "score.h"

namespace cuts {

// Insert a whole cycle at an existing turn. Straight passes instead slip
// into a loop halfway through the source and rejoin at the same point.
struct Join { float phase; bool moving; };
inline Join insertion(Cut cut, float push) {
    switch (cut) {
        case Scribble: return {(1 + push) / 4, false};
        case Drill: return {(2 + push) / 6, false};
        case ChirpFlare: return {(1 + 2 * push) / 3, false};
        case Forward: case Backward: case Stab: case Crab: case Hydroplane:
        case Play: case Backspin: case Chop: case Syncopate: case Twiddle: case Brake:
            return {.5f, true};
        default: return {push, false};
    }
}

// Keep the same rounding as the original turn scores. A few low bits of
// phase error can be audible because velocity is a difference of positions.
inline float eased(float t, float offset, float feel) {
    const float delta = __builtin_fmaf(t*t, 3.f - 2.f*t, -t);
    return __builtin_fmaf(skan::Abs(feel) * .24f, delta, t + offset);
}

// Keep the reset inaudible for one-way cuts. The last sliver of silence
// also lets the gate ramp down before the stylus crosses back to the anchor.
inline Move slip(Cut cut, float t, float split, float space) {
    const Spacing gap{space};
    const float duty = gap.range(.96f, .5f, .105f);
    const bool outbound = t < split;
    const float u = outbound ? t / split : (1 - t) / (1 - split);
    const float x = stroke(u);
    switch (cut) {
        case Forward: return {.5f + .5f*x, outbound && u < gap.range(.99f, .96f, .21f)};
        case Backward: return {.5f - .5f*x, outbound && u < gap.range(.99f, .96f, .21f)};
        case Stab: return {.75f - .65f*x, !outbound && u > gap.range(.02f, .39f, .85f)};
        case Chop: return {.5f + .5f*x, outbound && u < gap.range(.98f, .62f, .13f)};
        case Backspin: return {.25f + .72f*x, !outbound && u > gap.range(.01f, .04f, .78f)};
        case Brake: return {.75f - .74f*x, !outbound && u > gap.range(.01f, .04f, .78f)};
        case Crab: case Twiddle: {
            // Roll across the second half of the word on the way out.
            const float fingers = cut == Crab ? 4.f : 2.f;
            const float tap = fingers * u * (.87f + .13f*u);
            return {.5f + .5f*u, outbound && skan::Abs(fraction(tap) - .5f) < duty * .5f};
        }
        case Hydroplane: {
            const float bounce = fraction(7*u);
            return {.5f + .5f*(u + (skan::SmoothStep(bounce) - bounce)/7),
                    outbound && gap.strokeOpen(bounce)};
        }
        case Syncopate: {
            const float beat = 8*t;
            const float since = beat < 3 ? beat : beat < 6 ? beat - 3 : beat - 6;
            return {.5f - .5f*x, since < 2*duty};
        }
        default: return {.5f, false};
    }
}

inline Move middleMove(Cut cut, float phase, float push, float space, float feel) {
    int cycles = 1;
    if (cut == Chirp || cut == Stab || cut == Twiddle) cycles = 2;
    if (cut == Scribble) cycles = 4;
    if (cut == Drill) cycles = 6;
    float t = cycles == 1 ? phase : fraction(phase * cycles);
    const float split = __builtin_fmaf(.038f, feel, push);
    float depth;
    switch (cut) {
        case Baby: depth = .64f; break;
        case Drag: depth = .92f; break;
        case Tear: depth = .82f; break;
        case FrontTear: depth = .77f; break;
        case Scribble: depth = .73f; break;
        case Chirp: depth = 1; break;
        case Transform: depth = .9f; break;
        case Orbit1: depth = .79f; break;
        case Orbit2: depth = .84f; break;
        case LateOrbit: depth = .68f; break;
        case TearFlare: depth = .88f; break;
        case Drill: depth = .8f; break;
        case ChirpFlare:
            // One chirp followed by one orbit, joined at the far turn.
            if (t < 1.f/3) { cut = Chirp; t *= 3; }
            else { cut = Orbit1; t = (3*t - 1)*.5f; }
            depth = .86f;
            break;
        case Play: {
            // Loop the middle half forward; hide the wrap, never reverse it.
            const float v = fraction(eased(t, .5f, feel));
            return {.25f + .5f*v, v > .025f && v < .975f};
        }
        default: return slip(cut, eased(t, 0, feel), split, space);
    }

    // Start and finish at the far turn. Depth is relative to this cut's
    // travel. Scribble and Drill already have their multiple strokes above.
    const float v = fraction(eased(t, split, feel));
    const Cut strokeCut = cut == Scribble || cut == Drill ? Baby : cut;
    Move m = move(strokeCut, v, split, space);
    if (cut == Chirp) return m;
    if (cut == Drill) {
        const float x = v < split ? v / split : (1 - v) / (1 - split);
        m.open = x < Spacing{space}.range(.98f, .675f, .12f);
    }
    depth = __builtin_fmaf(.06f, feel, depth);
    m.position = __builtin_fmaf(m.position - 1, depth, 1.f);
    return m;
}

} // namespace cuts
