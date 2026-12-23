#pragma once

#include <algorithm>
#include "../src/dsp/sample_view.h"
#include "performance.h"
#include "marked.h"
#include "wear.h"

namespace cuts {

constexpr float rate = 44100;
// Same slow-to-fast order as CE's envelope and pattern LFO Speed menus.
// The short divisions are fractions of a Tracker step, NOT of a whole note.
struct Division { const char* name; float steps; };
constexpr Division clocks[] = {
    {"Free", 0}, {"128 steps", 128}, {"96 steps", 96}, {"64 steps", 64}, {"48 steps", 48},
    {"32 steps", 32}, {"24 steps", 24}, {"16 steps", 16}, {"12 steps", 12},
    {"8 steps", 8}, {"6 steps", 6}, {"4 steps", 4}, {"3 steps", 3}, {"2 steps", 2},
    {"3/2 step", 1.5f}, {"1 step", 1}, {"3/4 step", .75f}, {"1/2 step", .5f},
    {"3/8 step", .375f}, {"1/3 step", 1.f/3}, {"1/4 step", .25f}, {"3/16 step", .1875f},
    {"1/6 step", 1.f/6}, {"1/8 step", .125f}, {"1/12 step", 1.f/12}, {"1/16 step", 1.f/16},
    {"1/24 step", 1.f/24}, {"1/32 step", 1.f/32}, {"1/48 step", 1.f/48}, {"1/64 step", 1.f/64}
};
constexpr int lastClock = sizeof(clocks) / sizeof(Division) - 1;
// Append Auto after the fixed divisions to keep saved Repeat values stable.
constexpr int autoRepeat = lastClock + 2;
enum Control { Speed, Travel, Mark, Push, Space, Passes, Fade, Reverse, Clock, Volume,
               SyncM1, Exit, Feel, Start, Fine, Repeat, Vinyl, Needle, Preamp, Count };
struct Knob { const char* name; float lo, hi, initial; };
constexpr Knob knobs[Count] = {
    {"Speed", -2, 2, 0}, {"Travel", -3, 3, 0}, {"Mark", 0, 1, 0},
    {"Push", .25f, .75f, .5f}, {"Space", 0, 1, .5f}, {"Passes", 1, 4, 1},
    {"Fade", 0, 1, .32f}, {"Reverse", 0, 1, 0}, {"Clock", 0, lastClock, 0}, {"Volume", 0, 1, .8f},
    {"Sync M1", 0, 1, 0}, {"Exit", 0, 2, 0}, {"Feel", 0, 1, 0},
    {"Start", 0, 1, 0}, {"Fine", -100, 100, 0}, {"Repeat", 0, autoRepeat, autoRepeat},
    {"Vinyl", 0, 1, 0}, {"Needle", 0, 1, 0}, {"Preamp", 0, 1, 0}
};
inline float travelSeconds(float v) { return defaultTravel * skan::FastPow2(v); }

// Snap by speed ratio, not by menu index. The geometric midpoint makes
// equal percentage changes equally easy on both sides of a division.
inline int speedDivision(int base, float speed) {
    const float target = clocks[base].steps / skan::FastPow2(speed);
    for (int i = 1; i < lastClock; ++i) {
        if (target * target >= clocks[i].steps * clocks[i + 1].steps) return i;
    }
    return lastClock;
}

using skan::SampleView;

// The editor and the voice use the same source time, including Fine.
inline float markFrame(const SampleView& s, float coarse, float fineMs) {
    const float hz = rate * s.rate_ratio;
    const float last = std::max(0.f, float(s.frames - 1) - hz * .015f);
    return skan::Clamp(coarse * last + .001f * fineMs * hz, 0, last);
}

class Deck {
public:
    Deck() {
        for (int i = 0; i < Count; ++i) value[i] = knobs[i].initial;
    }
    void set(int i, float v) {
        const auto& p = knobs[i];
        value[i] = skan::IsFinite(v) ? skan::Clamp(v, p.lo, p.hi) : p.initial;
    }
    bool active() const { return pending || remaining > 0 || tail.playing; }
    void release() { held = false; }
    void stop() {
        pending = false;
        remaining = 0;
        held = middle = tail.playing = false;
        lastL = lastR = 0;
        source = {};
    }
    void trigger(int note, float velocity) {
        cut = Cut((note + 12) % CutCount); // MIDI 60 starts the classic row
        audition = note == 59;
        held = true;
        playThrough = note >= 84 && note < 84 + CutCount;
        gain = skan::Clamp(velocity, 0, 1);
        pending = true;
    }
    void render(const SampleView& sample, float tempo, float* l, float* r, int count) {
        const bool newStrike = pending && sample.valid();
        if (newStrike) begin(sample);
        if (!sample.valid() || !sample.SameSource(source) || sample.rate_ratio != source.rate_ratio) {
            stop();
        }
        if (!active()) {
            std::fill_n(l, count, 0.f);
            std::fill_n(r, count, 0.f);
            lastL = lastR = 0;
            return;
        }
        // Advance by musical time, not a duration frozen at note-on. Keep
        // fractional ticks across blocks and passes even on 128-step moves.
        if (!skan::IsFinite(tempo) || tempo < 20 || tempo > 999) tempo = 120;
        const float speed = audition ? 1.f : skan::FastPow2(value[Speed]);
        auto phaseStep = [&] { return steps ? tempo / (15 * rate * steps) : speed / frames; };
        PhaseRate clock(phaseStep(), steps);
        const Wear targetWear = audition ? Wear{} : Wear{value[Vinyl], value[Needle], value[Preamp]};
        if (newStrike) wear = targetWear;
        const bool changing = wear.vinyl != targetWear.vinyl || wear.needle != targetWear.needle ||
                              wear.preamp != targetWear.preamp;
        const float warpDelta = (speed - warp) / count;
        for (int i = 0; i < count; ++i) {
            float left = 0, right = 0;
            bool blendJoin = false;
            if (changing) wear.approach(targetWear);
            if (tail.playing) {
                const float end = (sample.frames - tail.frame) / (32.f * sample.rate_ratio);
                const float amp = gain * value[Volume] * std::min(tail.attack, end) * tail.speed;
                interpolate(sample, tail.frame, tail.fraction, amp, left, right);
                tail.advance(sample);
            } else if (remaining) {
                const float t = float(phase) * (1.f / 4294967296.f);
                Move m = motionAt(t);
                warp += warpDelta;
                if (shape) {
                    // For a marked stroke zero is inside the travel. Warp
                    // either side independently so the crossing cannot move.
                    m.position *= warp / (1 + (warp - 1) * skan::Abs(m.position));
                }
                const float distance = skan::Abs(m.position - previous);
                previous = m.position;
                // A stationary stylus is silent, not a held DC sample.
                float motion = std::min(1.f, 3 * distance * clock.frames);
                float target = m.open ? 1.f : 0.f;
                gate += skan::Clamp(target - gate, -clock.slew, clock.slew);
                float amp = gain * value[Volume] * gate * motion;
                if (!middle) amp *= std::min(1.f, (1 - t) * clock.edge);
                const float offset = span * m.position;
                const float pos = start + (reverse ? endOffset - offset : offset);
                // A pull past the start of a trimmed WAV is silence, not a
                // frozen first sample. Never shift the mark to make room.
                if (!marked || (pos >= 0 && pos <= float(sample.frames - 1)))
                    read(sample, pos, amp, left, right);
                bool resumePull = false;
                const uint32_t before = phase;
                phase += clock.advance(residue);
                if (middle && phase < before) {
                    if (held) blendJoin = startMiddle(sample);
                    else {
                        blendJoin = movingJoin;
                        middle = false;
                        steps = originalSteps;
                        shape = originalShape;
                        resumePull = true;
                    }
                } else if (!middle && !audition && held && remaining == 1 && before < turn && phase >= turn && gain > 0) {
                    phase -= turn;
                    blendJoin = startMiddle(sample) || movingJoin;
                } else if (phase < before) {
                    finishPass(sample, pos);
                }
                if (clock.steps != steps) {
                    const float oldFrames = clock.frames;
                    clock = PhaseRate(phaseStep(), steps);
                    phase = uint32_t(float(phase) * oldFrames / clock.frames);
                }
                if (resumePull) phase += turn;
            }
            // Carry only the old output across a choke, never an old WAV pointer.
            if (choke > 0) {
                left += (oldL - left) * choke;
                right += (oldR - right) * choke;
                choke -= 1.f / 32;
            }
            l[i] = lastL = left;
            r[i] = lastR = right;
            // A straight stroke can be at full level when it meets a
            // stationary hand. Ease the join just like a new strike.
            if (blendJoin) blendFromLast();
        }
    }

private:
    struct PhaseRate {
        float frames, edge, slew, steps;
        uint32_t tick, fine;
        PhaseRate(float step, float division)
            : frames(1.f / step), edge(std::max(8.f, frames / 32)),
              slew(std::max(1.f / 22, 64 * step)), steps(division) {
            const float ticks = step * 4294967296.f;
            tick = uint32_t(ticks);
            fine = uint32_t((ticks - float(tick)) * 65536);
        }
        uint32_t advance(uint32_t& residue) const {
            residue += fine;
            const uint32_t result = tick + (residue >> 16);
            residue &= 65535;
            return result;
        }
    };
    // The record hand carries momentum across strokes. The
    // fader follows, with some independent error from the fingers.
    struct Touch { float bend = 0, gap = 0, pressure = 0; };
    Touch strike, loop;
    uint32_t rng = 0x5ac127u;
    float momentum = 0;
    float draw() {
        rng = rng * 1664525u + 1013904223u;
        return float(rng >> 8) * (1.f/8388608.f) - 1.f;
    }
    Touch hand() {
        const float amount = value[Feel];
        if (!amount || cut == Play || audition) return {};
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
    Move motionAt(float t) const {
        const Touch& touch = middle ? loop : strike;
        // Vary the internal acceleration, not the timeline. Pin both
        // ends and the insertion point so the final pull rejoins exactly.
        const float pivot = middle ? .5f : float(turn) * (1.f / 4294967296.f);
        t += touch.bend * t * (1-t) * (t-pivot);
        const float gap = skan::Clamp(value[Space] + touch.gap, 0, 1);
        if (marked) return markedMove(cut, t, middle ? middlePush : split,
                                      gap, middle, middle ? feel : 0);
        if (middle) return middleMove(cut, t, middlePush, gap, feel);
        return move(cut, t, split, gap);
    }
    void resetStroke() {
        gate = 0;
        // The first frame crosses the mark at speed. Don't suppress it
        // with the normal rest-at-the-turn amplitude envelope.
        previous = marked || audition ? -1.f : move(cut, 0, split, value[Space]).position;
    }
    void finishPass(const SampleView& s, float position) {
        if (audition && held) {
            window(s);
            resetStroke();
            return;
        }
        --remaining;
        if (remaining) strike = hand();
        if (!remaining && playThrough) {
            if (marked || exitMode == ExitMode::Drop) position = start;
            if (exitMode == ExitMode::Transient) position = nextAttack(s, start, rate * s.rate_ratio);
            tail.start(skan::Clamp(position, 0, float(s.frames - 1)), exitMode);
            tail.frame = std::min(tail.frame, s.frames - 1);
        } else {
            gain *= 1 - fade;
        }
        resetStroke();
    }
    int choice(int i) const { return int(value[i] + .5f); }
    void window(const SampleView& s) {
        const auto& score = scores[cut];
        const float hz = rate * s.rate_ratio;
        start = markFrame(s, value[Mark], markMode ? value[Fine] : 0);
        const float available = float(s.frames - 1) - start;
        if (audition) {
            span = std::min(available + 1, .20f * hz);
            endOffset = 0;
            frames = std::max(32.f, rate * (span / hz));
        } else if (cut == Play) {
            // Lower C# plays the file once. The upper version slips a short
            // section first, leaving a remainder for the release at 1x.
            const float length = (marked && reverse ? start : available) + 1;
            span = playThrough ? std::min(length, hz * travelSeconds(value[Travel])) : length;
            endOffset = marked ? 0 : span - 1;
            const float seconds = span / hz;
            frames = std::max(32.f, rate * seconds);
        } else {
            const float room = marked ? std::max(start, available) : available;
            span = std::min(room, hz * score.travel * skan::FastPow2(value[Travel]));
            endOffset = marked ? 0 : span;
            frames = rate * score.seconds;
        }
    }
    void timing() {
        // Hold the division for a stroke; a held loop can pick up changes.
        // Only sample Repeat at a middle boundary. Explicit divisions
        // bypass M1 Steps; Free restores the gesture's unsynced speed.
        int repeat = middle ? choice(Repeat) : 0;
        if (repeat == autoRepeat && !scores[cut].repeatSteps) repeat = 0;
        if (repeat) {
            steps = repeat == autoRepeat ? scores[cut].repeatSteps : clocks[repeat - 1].steps;
            shape = steps && choice(SyncM1);
            return;
        }
        const int base = audition ? 0 : choice(Clock);
        shape = base && choice(SyncM1);
        steps = clocks[base && !shape ? speedDivision(base, value[Speed]) : base].steps;
    }
    void blendFromLast() {
        oldL = lastL;
        oldR = lastR;
        choke = (oldL != 0 || oldR != 0) ? 1.f : 0.f;
    }
    bool startMiddle(const SampleView& s) {
        const float oldStart = start, oldSpan = span;
        middle = true;
        middlePush = value[Push];
        loop = hand();
        feel = loop.pressure;
        window(s);
        timing();
        return start != oldStart || span != oldSpan;
    }
    void begin(const SampleView& s) {
        pending = false;
        middle = tail.playing = false;
        source = s;
        markMode = choice(Start);
        audition = markMode && audition;
        marked = markMode && !audition;
        if (audition) cut = Play;
        strike = hand();
        remaining = audition ? 1 : choice(Passes);
        split = value[Push];
        const bool specialTurn = marked && (cut == Baby || cut == Chirp || cut == Crab);
        const auto join = specialTurn ? Join{markedTurn(cut, split), false} : insertion(cut, split);
        turn = uint32_t(join.phase * 4294967296.f);
        movingJoin = join.moving;
        reverse = !audition && choice(Reverse);
        fade = value[Fade];
        exitMode = ExitMode(choice(Exit));
        window(s);
        timing();
        warp = skan::FastPow2(value[Speed]);
        originalSteps = steps;
        originalShape = shape;
        blendFromLast();
        // Include the new attack on frame zero even when stealing a note.
        if (marked && choke > 0) choke -= 1.f / 32;
        phase = residue = 0;
        resetStroke();
    }
    void read(const SampleView& s, float pos, float amp, float& left, float& right) {
        pos = skan::Clamp(pos, 0, float(s.frames - 1));
        uint32_t a = std::min(uint32_t(pos), s.frames - 1);
        interpolate(s, a, pos - float(a), amp, left, right);
    }
    void interpolate(const SampleView& s, uint32_t a, float mix, float amp,
                     float& left, float& right) {
        uint32_t b = std::min(a + 1, s.frames - 1);
        if (wear.active()) return wear.read(s, a, b, mix, amp, left, right);
        auto channel = [&](unsigned ch) {
            float x = s.data[a * s.stride + ch];
            float y = s.data[b * s.stride + ch];
            return (x + (y - x) * mix) * (amp / 32768.f);
        };
        left = channel(0);
        right = s.stereo ? channel(1) : left;
    }
    float value[Count]{};
    SampleView source{}; // identity only, all PCM reads use the current block's view
    Cut cut = Baby;
    Runout tail;
    Wear wear;
    ExitMode exitMode = ExitMode::Release;
    bool held = false, middle = false, playThrough = false;
    uint32_t turn = 0;
    bool movingJoin = false;
    bool markMode = false, marked = false, audition = false;
    float middlePush = .5f, feel = 0;
    bool pending = false, reverse = false, shape = false;
    int remaining = 0;
    uint32_t phase = 0, residue = 0;
    bool originalShape = false;
    float originalSteps = 0, steps = 0, warp = 1;
    float start = 0, span = 0, endOffset = 0, frames = 32, split = .5f, fade = 0;
    float gain = 0, gate = 0, previous = 0;
    float choke = 0, oldL = 0, oldR = 0, lastL = 0, lastR = 0;
};

} // namespace cuts
