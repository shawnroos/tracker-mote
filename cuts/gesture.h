#pragma once

#include "controls.h"
#include "marked.h"

namespace cuts {

// Resolve the family and splice once, before the first sample. Moving
// joins need a blend; this is not how the audio path chooses a curve.
class Gesture {
public:
    void begin(Cut technique, bool useMark, const Controls& p) {
        cut = technique;
        marked = useMark;
        split = p[Push];
        strike = hand(p[Feel]);
        family = scores[cut].family;
        if (marked && (cut == Baby || cut == Chirp || cut == Crab))
            family = Family::MarkTurn;
        if (marked && (family == Family::Rub || family == Family::Flare)) rub.begin(cut);
        turn = insertion();
    }
    void nextPass(const Controls& p) { strike = hand(p[Feel]); }
    void nextLoop(const Controls& p) {
        middlePush = p[Push];
        loop = hand(p[Feel]);
    }
    float join() const { return turn; }
    bool blendJoin() const { return family == Family::Pass; }

    Move at(float t, bool middle, float space) const {
        const auto& touch = middle ? loop : strike;
        // The bend pins both endpoints and the turn. Resume the original
        // strike's hand for the last pull, not the latest loop's hand.
        const float pivot = middle ? .5f : turn;
        // Preserve the original ARM rounding order under SDK fast-math.
        const float curve = __builtin_fmaf(touch.bend * t, 1-t, 0.f);
        t = __builtin_fmaf(curve, t-pivot, t);
        const float gap = skan::Clamp(space + touch.gap, 0, 1);
        if (marked) return markedMove(rub, cut, family, t, middle ? middlePush : split,
                                      gap, middle, middle ? loop.pressure : 0);
        if (middle) return middleMove(cut, t, middlePush, gap, loop.pressure);
        return move(cut, t, split, gap);
    }

private:
    Cut cut = Baby;
    Family family = Family::Rub;
    bool marked = false;
    float split = .5f, middlePush = .5f, turn = .5f;

    float insertion() const {
        switch (family) {
            case Family::MarkTurn: return markedTurn(cut, split);
            case Family::Pass: return .5f;
            case Family::Flare: return (1 + 2 * split) / 3;
            case Family::Rub: {
                // Join on the last outward turn of the first half.
                const int n = scores[cut].cycles;
                return n == 1 ? split : (n/2 - 1 + split) / n;
            }
        }
        __builtin_unreachable();
    }

    // The record hand carries momentum across strokes. The
    // fader follows, with some independent error from the fingers.
    struct Touch { float bend = 0, gap = 0, pressure = 0; };
    Touch strike, loop;
    Rub rub;
    uint32_t rng = 0x5ac127u;
    float momentum = 0;
    float draw() {
        rng = rng * 1664525u + 1013904223u;
        return float(rng >> 8) * (1.f/8388608.f) - 1.f;
    }
    Touch hand(float amount) {
        if (!amount || cut == Play) return {};
        momentum = .42f * momentum + .58f * draw();
        const float hand = momentum * amount;
        const float fingers = .25f * hand + .75f * amount * draw();
        switch (cut) {
            case Crab: case Twiddle: case Transform:
                return {.135f*hand, .086f*fingers, fingers};
            case Scribble: case Drill:
                return {.087f*hand, .022f*fingers, .54f*hand};
            case Baby: case Drag: case Tear: case FrontTear:
                return {.32f*hand, .024f*fingers, hand};
            default: return {.19f*hand, .055f*fingers, hand};
        }
    }
};

} // namespace cuts
