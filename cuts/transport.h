#pragma once

#include "controls.h"

namespace cuts {

// Keep the opening rate for the pull. A live Repeat edit belongs to the
// next complete middle, not to the remainder of the previous one.
struct Timing {
    float steps = 0;
    bool shape = false;

    static Timing strike(const Controls& p) {
        const int base = p.choice(Clock);
        const bool shape = base && p.choice(SyncM1);
        return {clocks[base && !shape ? speedDivision(base, p[Speed]) : base].steps, shape};
    }

    static Timing loop(const Controls& p, const Score& score) {
        const int repeat = p.choice(Repeat);
        if (!repeat || (repeat == autoRepeat && !score.repeatSteps)) return strike(p);
        const float steps = repeat == autoRepeat ? score.repeatSteps : clocks[repeat - 1].steps;
        return {steps, steps && p.choice(SyncM1)};
    }
};

struct PhaseRate {
    float frames, edge, slew;
    uint32_t tick, fine;
    explicit PhaseRate(float step)
        : frames(1.f / step), edge(std::max(8.f, frames / 32)),
          slew(std::max(1.f / 22, 64 * step)) {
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

// One fixed-point phase accumulator drives passes, inserted loops and preview.
// No source pointers or gesture-specific motion here.
class Transport {
public:
    enum class Event { None, Enter, Loop, Resume, Pass, End };

    void trigger(float velocity) {
        gain = skan::Clamp(velocity, 0, 1);
        held = gain > 0;
    }
    void release() { held = false; }
    void stop() { held = middle = false; remaining = 0; }
    bool active() const { return remaining > 0; }

    void begin(const Controls& p, float join, bool audition) {
        preview = audition;
        middle = false;
        fade = p[Fade];
        // A fully faded echo must never steal the sustain or the runout.
        remaining = preview || fade == 1 ? 1 : p.choice(Passes);
        turn = uint32_t(join * 4294967296.f);
        phase = residue = 0;
        original = timing = preview ? Timing{} : Timing::strike(p);
    }

    void block(float bpm, float speed, float frames) {
        if (!skan::IsFinite(bpm) || bpm < 20 || bpm > 999) bpm = 120;
        tempo = bpm;
        speedRatio = speed;
        clock = PhaseRate(step(frames));
    }

    float position() const { return float(phase) * (1.f / 4294967296.f); }
    bool inLoop() const { return middle; }
    bool shaped() const { return timing.shape; }
    float level() const { return gain; }
    const PhaseRate& rateNow() const { return clock; }

    // Free has zero steps both before and after a window resize. Compare
    // actual periods, and carry the fraction of a frame past the boundary.
    void retime(Timing next, float frames) {
        timing = next;
        const PhaseRate updated(step(frames));
        if (clock.frames != updated.frames)
            phase = uint32_t(float(phase) * clock.frames / updated.frames);
        clock = updated;
    }

    Event advance(float frames) {
        const uint32_t before = phase;
        phase += clock.advance(residue);
        if (middle) {
            if (phase >= before) return Event::None;
            if (held) return Event::Loop;
            middle = false;
            retime(original, frames);
            phase += turn;
            return Event::Resume;
        }
        if (!preview && held && remaining == 1 && before < turn && phase >= turn) {
            phase -= turn;
            middle = true;
            return Event::Enter;
        }
        if (phase >= before) return Event::None;
        if (preview && held) return Event::Pass;
        if (!--remaining) return Event::End;
        gain *= 1 - fade;
        return Event::Pass;
    }

private:
    float step(float frames) const {
        return timing.steps ? tempo / (15 * rate * timing.steps) : speedRatio / frames;
    }
    PhaseRate clock{1.f/32};
    Timing original{}, timing{};
    uint32_t phase = 0, residue = 0, turn = 0;
    int remaining = 0;
    bool held = false, middle = false, preview = false;
    float gain = 0, fade = 0, tempo = 120, speedRatio = 1;
};

} // namespace cuts
