#pragma once
#include "part.h"
#include <climits>

namespace b3 {
struct Contact {
    int pitch = 0, close = 0, liftAt = 0, rebound = 0;
    int breaks[4]{}, ends[4]{}, bounces = 0, cursor = 0;
    float level, gain, tap, previous, ring, tail, resonance, loading = 1;
    bool silentLift = false;

    void prepare(int note, int rank, float velocity, uint32_t strike, const Voicing& model) {
        pitch = wheel(note, rank);
        unsigned spring = 9u*note + rank;
        // All nine contacts follow one stroke. Each spring has a permanent
        // height and stiffness. A slower press takes longer to traverse them.
        float height = .5f + .46f*variation(spring,11);
        float stiffness = variation(spring,12);
        float travel = 51 + 142*(1-velocity);
        float skew = variation(note + strike*313u,20);
        float jitter = variation(spring + strike*697u,21);
        float depth = height + skew*.035f*(rank-4)*.25f + .026f*jitter;
        close = int(travel*std::clamp(depth,0.f,1.f));
        liftAt = int((1-height)*53);
        rebound = int(5 + 3*stiffness + model.wear*6);
        resonance = 1.39f + .042f*stiffness;
        int t = close;
        bounces = std::clamp(int(1.25f+1.25f*velocity+model.wear+stiffness+.75f*jitter),0,4);
        for (int i=0; i<bounces; ++i) {
            float scatter = variation(spring + 673u*strike,30+i);
            t += int(22 + 11*scatter + 7*stiffness + i*8);
            breaks[i] = t;
            t += std::max(2,int((14 + 6*model.wear + 7*jitter - 4*scatter)/(i+1)));
            ends[i] = t;
        }
        cursor = 0;
        silentLift = false;
        loading = 1;
        level = previous = ring = tail = 0;
    }

    // The spring is either open or closed up to (but not including) until.
    // Seek by age: a silent drawbar can skip several bounces between renders.
    struct Span { float contact; int until; };
    Span span(int t, bool down) {
        if (!down) {
            if (silentLift) return {0, INT_MAX};
            if (t < liftAt) return {1, liftAt};
            int bounce = liftAt + rebound;
            if (t < bounce) return {0, bounce};
            if (t < bounce + rebound/2) return {1, bounce + rebound/2};
            return {0, INT_MAX};
        }
        if (t < close) return {0, close};
        while (cursor < bounces && t >= ends[cursor]) ++cursor;
        if (cursor == bounces) return {1, INT_MAX};
        if (t < breaks[cursor]) return {1, breaks[cursor]};
        return {0, ends[cursor]};
    }

    float switched(float x, float contact, bool down, float click) {
        float speed = down ? .035f + click * click * .94f : .045f + click * .26f;
        level += (contact - level) * speed;
        // Short, damped presence-band response to each make/break. The
        // impulse depends on wheel phase and is quieter on key-up.
        float edge = (contact - previous) * x;
        previous = contact;
        float next = edge + resonance * ring - .70f * tail;
        float transient = next - tail;
        tail = ring;
        ring = next;
        return x * level + transient * click * click * (down ? 1.85f : 1.05f);
    }
};

struct Key {
    Contact contacts[ranks]{};
    int age = 384; // Negative while this finger is waiting to land.
    float touch = 1;
    bool down = false;
    uint32_t strikes = 0;
    float last = 0, lastTap = 0, residual = 0, residualTap = 0;

    // An optional amplitude contour wraps the contacts, never the whole part.
    int rise = 0, remaining = 0, duration = 0;
    float level = 1, start = 1, ratePerSample = 0;

    bool active() const { return down || remaining || age < 384; }
    void press(int note, Strike strike, const Controls& c) {
        residual = last;
        residualTap = lastTap;
        down = true;
        rise = int(c[Bloom] * (.001f * rate));
        level = rise ? 0.f : 1.f;
        ratePerSample = rise ? 1.f / rise : 0.f;
        remaining = duration = 0;
        age = -strike.delay;
        touch = strike.gain;
        ++strikes;
        for (int i = 0; i < ranks; ++i) {
            contacts[i].prepare(note, i, strike.velocity, strikes, consoles[int(c[Console])]);
            contacts[i].gain = target(c, i);
            contacts[i].tap = float(i == c.borrowed());
        }
    }
    void lift(float releaseMs) {
        if (!down) return;
        down = false;
        rise = 0;
        if (age <= 0) {
            // Short gate or stolen lane: a cancelled key has no release tail.
            age = 384;
            last = lastTap = residual = residualTap = 0;
            return;
        }
        if (releaseMs > 0) {
            start = level;
            remaining = duration = std::max(1, int(releaseMs * (.001f * rate)));
            ratePerSample = 1.f / duration;
            // The borrowed bus must not join a future percussion strike.
            for (auto& k : contacts) k.tap = 0;
        } else {
            // A glancing strike can miss the higher springs entirely.
            for (auto& k : contacts) k.silentLift = k.previous == 0;
            age = 0;
        }
    }

    void shape(float* out, float* perc, int first) {
        if (!rise && !duration && level == 1.f && touch == 1.f) return;
        for (int n = first; n < block; ++n) {
            if (rise) {
                level = 1.f - float(--rise) * ratePerSample;
            } else if (remaining) {
                float u = float(--remaining) * ratePerSample;
                level = start * u * u;
            }
            out[n] *= level * touch;
            perc[n] *= level * touch;
        }
        if (duration && !remaining) age = 384;
    }

    static float target(const Controls& c, int i) {
        // The selected percussion rank returns to its drawbar through
        // the auxiliary winding and R50. Model a small insertion loss.
        float returned = i == c.borrowed() ? .94f : 1.f;
        return c.gain(i) * returned * (c.borrowed() >= 0 && !c[Soft] ? .71f : 1.f);
    }

    void render(const Controls& c, const Part& part, float* out, float* perc) {
        std::fill_n(out, block, 0.f);
        std::fill_n(perc, block, 0.f);
        if (!active()) return;
        int first = std::clamp(-age, 0, block);
        for (int i = 0; i < ranks && first < block; ++i) {
            auto& k = contacts[i];
            float end = target(c, i), endTap = float(!duration && i == c.borrowed());
            float gain = k.gain, tap = k.tap;
            float dg = (end - gain) / block, dt = (endTap - tap) / block;
            k.gain = end;
            k.tap = endTap;
            int w = k.pitch;
            float load = k.loading;
            k.loading = part.wiring.transfer(w);
            if (!gain && !end && !tap && !endTap) continue;
            float dl = (k.loading-load)/block;
            const auto& pickupModel = generator[int(c[Console])][w];
            int other = pickupModel.shaft, near = pickupModel.loom;
            const auto& clock = part.transport;
            uint32_t phase = clock.phase(w, part.frame), bleed = clock.phase(other, part.frame);
            uint32_t step = clock.increment(w), bleedStep = clock.increment(other);
            uint32_t nearStep = clock.increment(near);
            uint32_t nearby = clock.phase(near,part.frame) + first*nearStep;
            float shaft = c[Leakage] * pickupModel.shaftGain;
            float loom = c[Leakage] * pickupModel.loomGain;
            load += first * dl;
            // The wheels continued turning while this lane waited.
            phase += first * step;
            bleed += first * bleedStep;
            gain += first * dg;
            tap += first * dt;
            Contact::Span span{};
            for (int n = first; n < block; ++n) {
                // The two faint spill paths share the generator clock.
                // At these levels the 1024-point table needs no interpolation.
                float x = pickupModel.voltage(pickup(phase))
                        + shaft*sine[bleed >> 22] + loom*sine[nearby >> 22];
                phase += step;
                bleed += bleedStep;
                nearby += nearStep;
                load += dl;
                x *= load;
                if (age < 384) {
                    if (age + n >= span.until) span = k.span(age + n, down || duration);
                    x = k.switched(x, span.contact, down || duration, c[Click]);
                }
                gain += dg;
                tap += dt;
                out[n] += x * gain;
                perc[n] += x * tap;
            }
        }
        shape(out, perc, first);
        if (residual || residualTap) {
            for (int n = 0; n < 48; ++n) {
                out[n] += residual * (1.f - n / 48.f);
                perc[n] += residualTap * (1.f - n / 48.f);
            }
            residual = residualTap = 0;
        }
        // A drawbar can open after the corresponding silent contact settled.
        if (down && age < 384 && age + block >= 384)
            for (auto& k : contacts) {
                k.previous = k.level = 1;
                k.ring = k.tail = 0;
            }
        age = std::min(age + block, 384);
        last = out[block - 1];
        lastTap = perc[block - 1];
    }
};

} // namespace b3
