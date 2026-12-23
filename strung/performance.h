#pragma once

#include "modulation.h"

namespace strung {

// Each CE lane has its own clocks. A rolled note starts advancing on its
// actual strike, not during the humanizer's wait. Time is in seconds.
class Envelope {
    enum Stage { Attack, DecayStage, Sustain, ReleaseStage, Idle } stage = Idle;
    float phase = 0, level = 0, releaseFrom = 0;

    void enter(Stage next) {
        stage = next;
        phase = 0;
        if (next == ReleaseStage) releaseFrom = level;
    }
public:
    void start() { level = 0; enter(Attack); }
    bool done() const { return stage == Idle; }

    float tick(const float* shape, bool held, float dt) {
        int kind = int(shape[0] + .5f); // ADSR, AD, AR
        bool loop = shape[1] >= .5f;
        bool oneShot = kind == 1 && !loop;
        // A live shape change can strand an AD in sustain, where it
        // ignores note-off. Join its decay at the current amplitude.
        if (stage == Sustain && kind == 1) {
            enter(DecayStage);
            phase = 1.f - level;
        }
        if (stage == DecayStage && kind == 2) enter(loop ? ReleaseStage : Sustain);
        if (!held && !oneShot && stage != ReleaseStage && stage != Idle) enter(ReleaseStage);
        // Carry leftover time across boundaries so a short loop keeps time.
        // Every repeating path includes at least one 10 ms stage.
        while (dt > 0 && stage != Idle) {
            if (stage == Sustain) {
                level = kind == 2 ? 1 : shape[4];
                if (!loop) break;
                enter(ReleaseStage);
            }
            float duration = stage == Attack ? shape[2] : stage == DecayStage ? shape[3] : shape[5];
            float remaining = (1.f - phase) * duration;
            bool finished = dt >= remaining;
            phase = finished ? 1 : phase + dt / duration;
            dt -= std::min(dt, remaining);
            if (stage == Attack) {
                level = phase;
                if (finished) enter(kind == 2 ? (loop ? ReleaseStage : Sustain) : DecayStage);
            } else if (stage == DecayStage) {
                level = 1.f - phase * (kind == 1 ? 1.f : 1.f - shape[4]);
                if (finished) enter(kind == 1 ? (loop && held ? Attack : Idle) : (loop ? ReleaseStage : Sustain));
            } else {
                level = releaseFrom * (1.f - phase);
                if (finished) enter(loop && held ? Attack : Idle);
            }
        }
        return level;
    }
};

class Lfo {
    float phase = 0, error = 0;
    uint32_t cycle = 0;
    static float warp(float x, float amount) {
        return x * (9.f + amount) / (9.f - amount + 2.f * x * amount);
    }
    float sample(float x, int wave) const {
        switch (wave) {
            case 0: return .5f + .5f * controlSine(x);
            case 1: return 1.f - std::abs(2.f * x - 1.f);
            case 2: return x;
            case 3: return 1.f - x;
            case 4: return x < .5f ? 1.f : 0.f;
            default: {
                // Eight held values per cycle, independent of pick noise.
                uint32_t n = 8u * cycle + std::min(7u, unsigned(8 * x)) + 1;
                n *= 0x9e3779b9u;
                n ^= n >> 16;
                n *= 0x85ebca6bu;
                return float(n >> 8) / 16777216.f;
            }
        }
    }
public:
    float tick(const float* shape, float bpm, float dt) {
        float x = warp(phase, __builtin_roundf(shape[5]));
        float y = sample(x, int(shape[0] + .5f));
        float bend = __builtin_roundf(shape[6]);
        y = bend == -7 ? 1.f - y : warp(y, bend);
        float steps = divisions[int(shape[1] + .5f)].steps;
        float hz = steps ? bpm / (15.f * steps) : lfoHz(shape[2]);
        // Compensate float accumulation on long (up to 512-step) cycles.
        float increment = dt * hz - error;
        float next = phase + increment;
        error = (next - phase) - increment;
        phase = next;
        if (phase >= 1) { phase -= 1; ++cycle; }
        return shape[3] >= .5f ? 2.f * y - 1.f : y;
    }
};

struct Motion {
    std::array<float, std::size(destinations)> depth{};
    float gain = 1, opening = 1;
    bool trigger = false, repeating = false, gated = false, closed = false;
    float operator()(Destination dest) const { return depth[int(dest)]; }
};

class Performance {
    Envelope env1, env2;
    Lfo lfo1, lfo2;
    Modulator gesture;
    bool high = false, first = true;
    float gate = 1;

    static bool routed(const Parameters& p, Destination dest) {
        int i = depthId(dest, 0);
        return p[i] || p[i+1] || p[i+2] || p[i+3];
    }
public:
    void start(const Parameters& p, int note, uint32_t seed) {
        gesture.start(note, seed);
        env1.start(); env2.start();
        if (p[Lfo1Retrig] >= .5f) lfo1 = {};
        if (p[Lfo2Retrig] >= .5f) lfo2 = {};
        first = true;
        high = false;
        gate = 1;
    }

    Motion tick(const Parameters& p, bool held, float velocity, float bpm, int frames) {
        float dt = float(frames) / rate;
        float inputsNow[] = {env1.tick(&p[Env1Wave], held, dt), env2.tick(&p[Env2Wave], held, dt),
                             lfo1.tick(&p[Lfo1Wave], bpm, dt), lfo2.tick(&p[Lfo2Wave], bpm, dt)};
        Motion result;
        int index = Matrix;
        for (float& value : result.depth)
            for (float input : inputsNow) value += p[index++] * input;

        // Keep the old Level route as a relative gain, not a gate switch.
        float trim = 1;
        auto source = Source(int(p[ModSource] + .5f));
        auto target = Destination(int(p[ModDest] + .5f));
        if (source != Source::Off) {
            float amount = p[ModDepth] * gesture.step(source, velocity, modulationHz(p[ModRate]) * dt, controlSine);
            if (target == Destination::Level) trim += .8f * amount;
            else result.depth[int(target)] += amount;
        }
        for (float& value : result.depth) value = std::clamp(value, -1.f, 1.f);
        float pulse = result(Destination::Trigger);
        result.repeating = held && (routed(p, Destination::Trigger) ||
            (source != Source::Off && target == Destination::Trigger && p[ModDepth] != 0));
        result.trigger = result.repeating && !first && !high && pulse >= .5f;
        high = pulse >= .5f || (high && pulse > .25f);
        first = false;

        bool follow = p[AmpMode] >= .5f;
        bool patched = routed(p, Destination::Level);
        float level = result(Destination::Level);
        if (follow) gate = unit(inputsNow[0] + level);
        else if (held) gate = patched ? unit(level) : 1.f;
        result.gated = held && (follow || patched);
        result.closed = follow && !held && env1.done();
        result.gain = result.closed ? 0 : gate * trim;
        result.opening = unit(p[Brightness] + result(Destination::Brightness)) * (.35f + .65f * gate);
        return result;
    }
};

} // namespace strung
