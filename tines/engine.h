#pragma once
#include "mechanics.h"
#include "modulation.h"
#include <type_traits>

namespace tines {
// Damped rotation in velocity and normalized displacement. Normalize the SDK
// interpolated sine/cosine pair so lookup error doesn't set the decay time.
struct Mode {
    float v = 0, x = 0, c = 0, s = 0;
    void tune(float hz, float seconds) {
        float phase = std::min(hz / rate, .45f);
        s = sine(phase);
        c = sine(phase + .25f);
        float radius = (1.f - 1.f / (rate * seconds)) * (.5f * (3.f - s*s - c*c));
        c *= radius;
        s *= radius;
    }
    void retain(float factor) {
        v *= factor;
        x *= factor;
    }
    float step(float force) {
        v += force;
        float next = c*v - s*x;
        x = s*v + c*x;
        return v = next;
    }
};

struct Voicing {
    int note;
    float offset, travel, exponent, softTime, hardTime;
};
#include "voicing.h"

inline Voicing keyAt(int note) {
    for (size_t i = 1; i < std::size(voicings); ++i) {
        const auto& a = voicings[i-1];
        const auto& b = voicings[i];
        if (note > b.note) continue;
        const float t = std::max(0.f, float(note - a.note) / (b.note - a.note));
        auto mix = [=](float lo, float hi) { return lo + t * (hi - lo); };
        return {note, mix(a.offset, b.offset), mix(a.travel, b.travel),
                mix(a.exponent, b.exponent), mix(a.softTime, b.softTime),
                mix(a.hardTime, b.hardTime)};
    }
    return voicings[std::size(voicings)-1];
}

// Short, repeatable key-bed vibration and felt friction. The damper lands
// after the key starts returning, not at the MIDI note-off sample.
struct Action {
    uint32_t rng = 1;
    Mode rail;
    float noise = 0, knock = 0, returnHit = 0, pressure = 0;
    int delay = -1;

    void down(int note, float velocity) {
        rng = 1u + 7919u * note + unsigned(97 * velocity);
        rail = {};
        rail.tune(115.f + note * .87f, .011f);
        noise = returnHit = pressure = 0;
        delay = -1;
        knock = .2f + .8f * velocity;
    }
    void up(float hz) {
        delay = int(rate * (.004f + .005f / (1.f + hz * .004f)));
    }
    // The rail and return noise have no further excitation after contact.
    // A new strike resets both, including the noise generator.
    bool returnSpent() const {
        return delay == 0 && knock == 0.f && returnHit < 1.e-10f &&
               rail.v*rail.v + rail.x*rail.x < 1.e-20f;
    }
    float attackStep(float downLevel) {
        rng = 1664525u * rng + 1013904223u;
        float white = float(rng >> 8) * (1.f / 8388608.f) - 1.f;
        noise += .23f * (white - noise);
        if (knock == 0.f) return 0;
        knock *= .992f;
        if (knock < .0001f) knock = 0;
        return downLevel * knock * noise * .43f;
    }

    float heldStep(float downLevel) {
        return knock == 0.f ? 0.f : attackStep(downLevel);
    }

    float step(float velocity, float upLevel, float downLevel) {
        if (delay < 0) return heldStep(downLevel);
        float attack = attackStep(downLevel);
        // The rail starts at rest and receives its only impulse on contact.
        // Keep clocking the shared noise while the damper travels.
        float hit = 0;
        if (delay > 0) {
            if (--delay > 0) return attack;
            // Contact near the fastest part of a cycle makes more noise.
            hit = returnHit = .32f + .68f * std::min(1.f, std::abs(velocity));
        }
        returnHit *= .996f;
        return attack + upLevel * (.27f * rail.step(hit) + .46f * returnHit * noise);
    }
};

// Bell and Tines can both be modulated. Cache the four pickup weights only
// when neither is moving; otherwise follow the original sample-rate ramps.
class Pickup {
    struct Weights { float ringV, clangV, ringX, clangX; };
    const Weights gains;
    Ramp bell;
    float balance;
    const float step;
    const bool moving;
    const Weights fixed;

    Weights weights(float level) const {
        float tip = level * (1.f + std::min(0.f, balance));
        float ring = tip + 1.65f * std::max(0.f, balance);
        return {ring * gains.ringV, tip * gains.clangV,
                ring * gains.ringX, tip * gains.clangX};
    }
public:
    Pickup(float ring, float clang, const Resonances& modes, Ramp level, float start, float end)
        : gains{ring, clang, ring / modes.ringRatio, clang / modes.clangRatio},
          bell(level), balance(start), step((end - start) / block),
          moving(step != 0.f || bell.step != 0.f), fixed(weights(bell.value)) {}

    bool stationary() const { return !moving; }
    Weights initial() const { return fixed; }
    Weights next() {
        if (!moving) return fixed;
        auto w = weights(bell.next());
        balance += step;
        return w;
    }
};

class Voice {
    Parameters p{};
    Modulation matrix;
    float tempo = 120, lastBias = 0, lastTravel = 0, lastDrive = 0;
    float lastBell = 0, lastLevel = 0, lastTone = 0;
    int activeSends = 0;
    bool first = true, wasRouted = false;

    void sleep() {
        gate = filtered = lastOut = 0;
        held = false;
        lastKey = -1;
        // Free LFOs pause here. Only an explicit reset clears their phase.
    }
    Mode tine, bar, overtone, tip, key;
    float root = 0, strength = 0, hammer = 0, gate = 0;
    float offset = 0, travel = 0, lifetime = 0, dragScale = 0;
    Regulation regulation{};
    Resonances modes{};
    Hammer striker;
    Action action;
    int lastKey = -1;
    float filtered = 0, lastOut = 0, previous = 0, fade = 0;
    float colourEnv = 0, phase = 0, tineBalance = 0;
    bool held = false;

public:
    Voice() {
        for (int i = 0; i < count; ++i) p[i] = specs[i].initial;
    }
    void set(int i, float v) {
        const auto& s = specs[i];
        v = std::clamp(v, s.low, s.high);
        if (v != v) v = s.initial;
        if (i >= MatrixStart) activeSends += int(v != 0.f) - int(p[i] != 0.f);
        p[i] = s.choices ? float(int(v + .5f)) : v;
    }
    void setTempo(float bpm) { if (bpm > 0) tempo = std::clamp(bpm, 1.f, 999.f); }
    bool active() const { return gate > 0; }
    void reset() { sleep(); matrix = {}; }
    void release() {
        if (held) action.up(root);
        held = false;
    }
    float param(Id id) const { return p[id]; }
    void strike(int note, float velocity) {
        regulation = Regulation::at(note);
        modes = Resonances::at(note, regulation.spring);
        root = 440.f * octaves((note - 69.f + .01f * regulation.cents) / 12.f);
        float vel = std::clamp(velocity, 0.f, 1.f);
        // Preserve a bounded fraction of the moving tine only when CE
        // returns this pitch to this voice. Never carry a stolen note's pitch.
        float carry = note == lastKey ? .38f * gate * strength : 0.f;
        tine.retain(carry);
        bar.retain(carry);
        lastKey = note;
        previous = lastOut;
        fade = active() ? 1.f : 0.f;
        filtered = 0.f;
        action.down(note, vel);
        matrix.strike(p, note);
        first = true;
        colourEnv = 1.f;
        tineBalance = 2.f * p[Tines] - 1.f;
        phase = 0.f;
        strength = vel * (1.f - p[Dynamics] * .6f * (1.f - vel));
        const Voicing voice = keyAt(note);
        float touch = std::clamp((127.f * vel - 40.f) / 80.f, 0.f, 1.f);
        hammer = std::clamp(.56f*p[Felt] + .33f*vel + Hammer::grade(note)
                            + regulation.hardness, 0.f, 1.f);
        striker.launch((.34f - .31f * hammer) * rate / root);
        offset = voice.offset + regulation.pickup;
        // The middle register loses the most sustain when played hard.
        dragScale = .76f + .55f * std::max(0.f, 1.f - std::abs(note - 59.f) / 16.f);
        lifetime = voice.softTime + touch * (voice.hardTime - voice.softTime);
        // Fitted travel is measured near the middle of the 50–250 ms window.
        float speed = vel * (127.f / 120.f);
        // The replacement hammer and fork change hard-strike travel most
        // on short tines. Fit a bounded register tilt, not per-layer gains.
        float tilt = std::clamp((note - 47) * .009f, -.025f, .10f);
        travel = voice.travel * std::pow(speed, voice.exponent)
                 * (1.f + .15f / lifetime) * (1.f + strength * strength * tilt)
                 * (.76f + .5f * p[Felt]);
        overtone = tip = key = Mode{};
        gate = 1.f;
        held = true;
    }

    void render(float* left, float* right, float bend = 0) {
        if (!active()) {
            std::fill_n(left, block, 0.f);
            std::fill_n(right, block, 0.f);
            return;
        }
        // Note-local motion starts at the actual (possibly delayed) strike.
        // With no routes, retain RC3's exact timing for live base-control
        // changes. Smooth the transition when the final route is removed.
        bool direct = first || (!activeSends && !wasRouted);
        wasRouted = activeSends != 0;
        const auto cv = matrix.tick(p, tempo, held, wasRouted);
        auto mod = [&](Target dest) { return cv[static_cast<int>(dest)]; };
        auto knob = [&](Id id, Target dest) { return std::clamp(p[id] + mod(dest), 0.f, 1.f); };
        float pitch = pitchRanges[int(p[PitchRange])] * std::clamp(mod(Target::Pitch), -1.f, 1.f);
        float wave = sine(phase);
        phase += block * lfoHz(p[LfoRate]) / rate;
        if (phase >= 1.f) phase -= 1.f;
        float f = root * octaves((bend + pitch + .01f * cents(p[LfoPitch]) * wave) / 12.f);
        float life = lifetime * octaves(4.f * (knob(Decay, Target::Decay) - .56f));
        // Evaluate amplitude-dependent losses once per 128-sample block.
        // Stored velocity and displacement are normalised by strike strength.
        float energy = strength * strength * (tine.v*tine.v + tine.x*tine.x);
        float loading = 1.f + dragScale * energy;
        tine.tune(f, life / loading);
        bar.tune(f * (1.f + .003f * p[Split] * p[Split]), life * 1.32f * regulation.mounting);
        Coupling exchange(.34f * p[Bar] * regulation.mounting / rate);
        float balance = 2.f * knob(Tines, Target::Tines) - 1.f;
        if (first) tineBalance = balance;
        float ring = 1.f + .65f * std::min(0.f, balance) + 4.f * std::max(0.f, balance);
        overtone.tune(modes.ringRatio * f, modes.ringTime * ring);
        tip.tune(modes.clangRatio * f, modes.clangTime * (1.f + .4f * balance));
        // The key knock decays in 9 ms. Once the hammer has separated and
        // the mode is below -140 dB, nothing can excite it until the next strike.
        const bool keyRinging = striker.remaining || key.v*key.v + key.x*key.x > 1.e-14f;
        if (keyRinging) key.tune(320.f + f * .24f, .009f);
        // Leave bandwidth for sidebands at the nonlinear pickup.
        auto rolloff = [](float hz) { return std::clamp((14500.f - hz) / 5500.f, 0.f, 1.f); };
        float ringGain = hammer * modes.ringLevel * (.42f + .65f * strength) * rolloff(modes.ringRatio * f);
        float clangGain = hammer * modes.clangLevel * (1.35f * strength * strength) * rolloff(modes.clangRatio * f);
        Pickup pickup(ringGain, clangGain, modes, Ramp(lastBell, knob(Bell, Target::Bell), direct),
                      tineBalance, balance);
        float position = offset + 1.3f * (knob(Offset, Target::Offset) - .47f);
        float distance = travel * octaves(2.3f * (knob(Distance, Target::Proximity) - .48f));
        Ramp bias(lastBias, std::clamp(position, .06f, 1.7f), direct);
        Ramp excursion(lastTravel, std::min(distance, 3400.f / f), direct);
        Ramp level(lastLevel, knob(Volume, Target::Level), direct);
        float drive = knob(Drive, Target::Drive);
        Ramp amp(lastDrive, 1.f + 3.f * drive * drive, direct);
        auto brightness = [&](float lfo, float extra) {
            float amount = p[Tone] + (p[EnvTone] - .5f) * colourEnv + .4f * p[LfoTone] * lfo + extra;
            float t = std::clamp(amount, 0.f, 1.f);
            return .055f + .83f * t * t;
        };
        float cutoff = brightness(wave, first ? mod(Target::Treble) : lastTone);
        lastTone = mod(Target::Treble);
        first = false;
        colourEnv *= octaves(-1000.f * block / (rate * envMs(p[EnvTime])));
        float cutoffStep = (brightness(sine(phase), lastTone) - cutoff) / block;
        float bass = 1.f / (1.f + .005f * root);
        float grip = p[FeltGrip];
        float loss = regulation.damper * (.78f + grip) / (rate * (.012f + .41f * p[Release] * p[Release])
                                     * (.83f + .57f * bass));
        // The action evolves independently of the stereo buffer writes.
        Action keys = action;
        struct Fork { Mode tine, bar, overtone, tip; };
        Fork fork{tine, bar, overtone, tip};
        const bool quietReturn = keys.returnSpent();
        const float upLevel = p[Return], downLevel = p[Knock];
        // Select once per block. Any moving control takes the full ramp path.
        auto renderSamples = [&](auto fixed, auto transient, auto keyDown) {
            auto sample = [fixed](Ramp& ramp) { return fixed ? ramp.value : ramp.next(); };
            for (int i = 0; i < block; ++i) {
                float force = transient ? striker.hit(fork.tine.v) : 0.f;
                float mechanical = keyDown ? keys.heldStep(downLevel) :
                    quietReturn ? 0.f : keys.step(gate * fork.tine.v, upLevel, downLevel);
                if (!keyDown && keys.delay == 0) {
                    // The damper keeps moving even after the return sound dies.
                    keys.pressure += (.002f + .013f * grip) * (1.f - keys.pressure);
                    // As the felt seats it removes high modes first. A little
                    // extra energy bleeds out each time the tine crosses it.
                    float drag = keys.pressure * loss;
                    gate *= 1.f - drag * (1.f + grip * std::abs(fork.tine.v));
                    fork.overtone.retain(1.f - 6.f * drag);
                    fork.tip.retain(1.f - 10.f * drag);
                }
                // Only the tine is struck. Exchange the two quadratures with
                // the bar, whose returning motion can drive the tine again.
                fork.tine.step(force);
                fork.bar.step(0.f);
                exchange.rotate(fork.tine.v, fork.bar.x);
                exchange.rotate(fork.bar.v, fork.tine.x);
                fork.overtone.step(force);
                fork.tip.step(force);

                // The pickup sees a single moving tip, not a sum of independently
                // amplified signals. Convert modal velocity to displacement by
                // dividing by the frequency ratio before evaluating the field.
                const auto weights = fixed ? pickup.initial() : pickup.next();
                float u = fork.tine.v + weights.ringV * fork.overtone.v + weights.clangV * fork.tip.v;
                float x = fork.tine.x + weights.ringX * fork.overtone.x + weights.clangX * fork.tip.x;
                // Derivative of the pole's flux profile 1/(1+z²). A hard
                // strike can cross the centre and reverse the induced voltage.
                float reach = sample(excursion);
                float pickupGain = 3.45f + .74f * reach;
                float z = sample(bias) + reach * gate * x;
                float r = 1.f + z*z;
                float voltage = pickupGain * u * z / (r*r);
                float knock = transient && keyRinging ? .37f * p[Knock] * key.step(force) : 0.f;
                // Follow the strike even on release: a fixed mechanical floor
                // can make the return louder than a pianissimo note.
                float input = (strength * gate * (voltage + knock)
                               + mechanical * strength) * sample(amp);
                filtered += cutoff * (input - filtered);
                cutoff += cutoffStep;
                float out = .30f * sample(level) * filtered / (1.f + .20f * std::abs(filtered));
                if (transient && fade > 0.f) {
                    out = fade * previous + (1.f - fade) * out;
                    fade = std::max(0.f, fade - 1.f / 48);
                }
                left[i] = right[i] = out;
            }
        };
        // Once the hammer, key and retrigger fade are finished they cannot
        // restart during this block. Keep the return mechanics independent.
        auto renderPhase = [&](auto fixed) {
            if (!keyRinging && fade <= 0.f)
                renderSamples(fixed, std::false_type{}, std::false_type{});
            else if (keys.delay < 0)
                // No MIDI event can lift the key inside this render call.
                renderSamples(fixed, std::true_type{}, std::true_type{});
            else
                renderSamples(fixed, std::true_type{}, std::false_type{});
        };
        if (pickup.stationary() && bias.step == 0.f && excursion.step == 0.f &&
            amp.step == 0.f && level.step == 0.f)
            renderPhase(std::true_type{});
        else
            renderPhase(std::false_type{});
        action = keys;
        tine = fork.tine;
        bar = fork.bar;
        overtone = fork.overtone;
        tip = fork.tip;
        lastOut = left[block - 1];
        tineBalance = balance;
        if (gate < .00003f || tine.v*tine.v + tine.x*tine.x + bar.v*bar.v + bar.x*bar.x < 1.e-9f)
            sleep();
    }
};
} // namespace tines
