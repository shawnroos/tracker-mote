// BOW: velocity-wave string, nonlinear bow junction and radiating body.
#pragma once

#include "contact.h"
#include "effects.h"
#include "motion.h"
#include "pluck.h"
#include "modulation.h"
#include "string_motion.h"
#include <array>
#include <cstdint>

namespace bow {
class Engine {
public:
    explicit Engine(unsigned index = 0) : seed(0xa171b7efU + 19937U * index) {
        for (int i = 0; i < Count; ++i) target[i] = controls[i].initial;
    }
    void set(int id, float value) {
        const auto& spec = controls[id];
        target[id] = skan::IsFinite(value) ? Clamp(value, spec.min, spec.max) : spec.initial;
    }
    bool active() const { return sounding; }
    bool gated() const { return down; }
    bool plucked() const { return style >= Pizzicato; }
    void reset() {
        sounding = down = false;
        lastL = lastR = carryL = carryR = 0;
        stroke = 0;
        mods = {};
    }
    void start(int key, float velocity, bool legato = false) {
        const float next = Clamp(key, 0, 127);
        if (!skan::IsFinite(velocity) || velocity <= 0) {
            stop();
            return;
        }
        requestedStrength = Clamp(velocity, 0, 1);
        const Stroke requested = static_cast<Stroke>(choice(Bowing));
        const Change change = transition(next, requested, legato);
        const Family nextFamily = change == Change::Slur ? family : familyFor(next, choice(Model));
        const bool sameBody = sounding && nextFamily == family;
        family = nextFamily;
        const auto& model = models[family];
        const int string = model.stringFor(next, choice(String));
        const bool sameString = sameBody && string == body.played;
        note = next;
        if (!sameBody) {
            body = {};
            effects.reset();
            motion.reset(target[Wear]);
        }
        body.select(model, string, note);
        const float stoppedLength = Clamp((note - model.roots[string]) / 19, 0, 1);
        // A high position on a thick string is darker than the same pitch
        // on a thinner open string. An open string has no finger vibrato.
        gauge = (1.5f - string) / 3 + .48f * stoppedLength;
        open = note == model.roots[string];
        const auto nextFeel = StrokeFeel::prepare(seed, stroke, static_cast<unsigned>(note));
        style = requested;
        if (change == Change::Slur) {
            slurTo(sameString, nextFeel.roll);
            return;
        }
        motion.beat = 0;
        feel = nextFeel;
        strength = requestedStrength;

        stopped = from = note;
        progress = 1;
        shift = slide = 0;
        // Keep free string motion for a repeated note, and body modes
        // across every new stroke on the same instrument.
        if (!sameBody) {
            carryL = lastL;
            carryR = lastR;
        }
        if (change != Change::Repeat || !sameString) {
            polar.reset();
            head = age = 0;
            dc = bridge1 = bridge2 = 0;
            if (change != Change::PluckBoundary || !sameBody) tone = 0;
        }
        for (int i = 0; i < Matrix; ++i) p[i] = target[i];
        mods.strike(target);
        mods.tick(target, true, 0, 120, seed);
        mods.apply(target, p, 1);
        down = sounding = true;
        ramp = vibratoFade = drift = loading = 0;
        tail = 1;
        contact = {};
        arm.begin(stroke & 1);
        previousMotion = arm.motion;
        rng = seed + static_cast<unsigned>(note) + 0x9e3779b9U * stroke++;
        hand = noise();
        finger = noise();
        gesture = 0;
        phase = .16f * noise();
        scoop = open ? 0 : (.05f + .09f * (1 - strength)) * (.8f + .2f * noise());
        if (style >= Pizzicato) {
            pluck.start(p[Position], p[Pressure], p[Speed], strength, p[Attack], gauge,
                        p[Variation] * feel.weight, p[Variation] * feel.placement, style == PizzMute);
            ramp = 1;
            scoop = -.065f * strength * strength;
        }
    }
    void stop() { down = false; }

    // The host calls this for 128 frames. No dynamic storage or libm.
    void render(float* left, float* right, int frames, float bend = 0, float bpm = 120) {
        if (!sounding) {
            for (int i = 0; i < frames; ++i) left[i] = right[i] = 0;
            return;
        }
        mods.tick(target, down, frames, bpm, seed);
        mods.apply(target, p, .14f);
        for (int i = 0; i < Lfo1Retrig; ++i)
            if (depthId(i) < 0) p[i] += .14f * (target[i] - p[i]);
        const auto& model = models[family];
        const bool plucked = style >= Pizzicato;
        const auto& strokeShape = styles[plucked ? Natural : style];
        const bool insert = p[Width] > 1.00001f || p[Chorus] > .00001f || p[Tape] > .00001f || p[Tremolo] > .00001f;
        if (!insert && wasWet) effects.reset();
        wasWet = insert;
        motion.prepare(bpm, choice(Division), p[Rotor], frames);
        const bool moving = p[Comp] > .00001f || p[Rotor] > .00001f ||
                            p[Pump] > .00001f || motion.transport.active(p[Wear]);
        if (!moving) motion.bypass(frames);
        const float pitch = fingerPitch(frames, p[Pitch] + (skan::IsFinite(bend) ? bend : 0));
        const float period = (rate / 440) * skan::SemitonesToRatio(69 - pitch);
        const float weight = p[Variation] * feel.weight;
        // Land a little closer to the bridge or fingerboard, then settle
        // back toward the chosen position as the string starts speaking.
        const float placement = p[Variation] * feel.placement * (1 - .4f * ramp);
        const float beta = plucked ? pluck.point :
            .045f + .34f * p[Position] + .003f * hand + .006f * gauge + .009f * placement;
        // The bridge's symmetric three-tap loss filter contributes one sample.
        const float shortLag = Clamp(beta * period, 2, period - 2);
        polar.tune(period, gauge, p[Stiffness], p[Flex], p[Tilt], frames);
        const FingerLoss touchLoss(period, p[Finger], p[Point]);
        const float longLag = period - shortLag - polar.delay;
        if (age == 0) { bridgeLag = shortLag; nutLag = longLag; }
        const float moveBridge = (shortLag - bridgeLag) / frames;
        const float moveNut = (longLag - nutLag) / frames;
        // A fresh stroke starts at its requested weight. On a slur the
        // wrist takes about 18 ms to follow, without retriggering the bite.
        strength += .15f * (requestedStrength - strength);
        const Touch touch = Touch::at(strength, style);
        // A firmer landing catches sooner. Pressure and hair noise vary most
        // at the catch; the held level still follows velocity and Swell.
        const float rise = touch.rise * (1 - .245f * weight);
        const float attack = 1 / (rate * target[Attack] * model.response * strokeShape.rise * rise);
        const float decay = 1 - 7 / (rate * target[Release] * strokeShape.release);
        const float speed = p[Speed] * touch.travel * (1 + .085f * hand + .038f * weight);
        if (down && !plucked) arm.move(speed, frames);
        const float turn = (arm.motion - previousMotion) / frames;
        // Extra normal load helps a stiff string catch on soft strokes
        // and near the bridge. At zero stiffness keep the original player.
        const float balance = .24f * Clamp(1 - strength/.70f, 0, 1)
                            - .06f * Clamp((strength - .82f)/.18f, 0, 1)
                            + .16f * Clamp((.27f - p[Position])/.15f, 0, 1.35f);
        const float load = touch.load + Clamp(p[Stiffness]/.65f, 0, 1) * balance;
        const float pressure = (.072f + .34f * p[Pressure] * p[Pressure]) * load *
            (1 + .041f * finger + .020f * weight);
        const float bite = strokeShape.bite + .085f * weight;
        const float hair = .29f * strokeShape.noise * touch.hair * (1 + .24f * weight - .15f * placement);
        const float loss = Clamp(.09f + .15f * p[Damping] + .036f * gauge, .05f, .245f);
        // Plucked notes decay even when held. Scale the loss by round-trip
        // time so a bass note doesn't sustain many times longer than a violin.
        const float reflection = plucked
            ? 1 / (1 + period * (.000049f + .00025f * p[Damping] * p[Damping]
                                 + (style == PizzMute ? .00018f : 0.f)))
            : .998f - .013f * p[Damping] - .002f * gauge;
        const float brilliance = Clamp(.85f * speed + .33f * p[Pressure] + .22f - .48f * p[Damping] - .25f * gauge, 0, 1);
        const float rub = 4 * progress * (1 - progress) * slide;
        // Keep some direct pluck even at full Body. The violin's sharp
        // resonances can otherwise mask the fundamental of a short note.
        const float bodyMix = plucked ? .77f * p[Body] : p[Body];
        body.tune(model, p[Size], brilliance);
        // A short change in normal force as the hair settles onto the string.
        // Slow attacks spread the load. A slur never lifts and reseats the bow.
        const float seat = 1 / (rate * model.response * (.002f + .045f * target[Attack] * rise * strokeShape.rise));
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        // Match the packed attack: round 6 * seat before the pickup's
        // factor of 48. Combining them into 288 * seat changes note-ons.
        const volatile float roundedSeat = 6.f * seat;
        const float seatingRate = roundedSeat;
        const volatile float brightness = .21f * brilliance;
        const float toneRate = __builtin_fmaf(-.30f, p[Damping], .52f + brightness);
#else
        const float toneRate = .52f + .21f * brilliance - .30f * p[Damping];
#endif
        auto* next = pending;
        int end = frames < chunk ? frames : chunk;
        for (int i = 0; i < frames; ++i) {
            bridgeLag += moveBridge;
            nutLag += moveNut;
            previousMotion += turn;
            const float out = bridge.read(head, age, Clamp(bridgeLag - 1, 1, BridgeLine::mask - 1));
            const float incident = bridge1 + loss * (out + bridge2 - 2 * bridge1);
            // A moving termination returns some velocity with the opposite
            // sign to a fixed-end reflection. No scrape or stereo mix here.
            const float incomingB = polar.reflect(incident, body.velocity, head, reflection,
                                                  loss, touchLoss, style == PizzMute);
            bridge2 = bridge1;
            bridge1 = out;
            const float incomingN = -.999f * polar.nutReturn(nut, touchLoss, head, age, nutLag,
                bridgeLag + nutLag + polar.delay, style == PizzMute);
            float impulse = 0, scrape = 0, seating = 0, pluckWave = 0;
            if (plucked) {
                if (pluck.exciting()) pluckWave = pluck.step(period, p[Rosin] * noise());
                if (down && --pluck.remaining == 0) down = false;
                if (!down) tail *= decay;
            } else if (down) {
                ramp = Clamp(ramp + attack, 0, 1);
                const float grain = noise();
                drift += .002f * (grain - drift);
                const float onset = 1 - ramp;
                const float speedNow = speed * previousMotion * (1 + strokeShape.accent * onset);
                const float travel = speedNow * (.54f + .46f * ramp) *
                    (1 + p[Rosin] * (drift + grain * (.057f + .34f * onset)));
                const float slip = beta * travel - incomingB - incomingN;
                const float threshold = pressure * skan::Abs(speedNow) *
                    (1 + bite * onset + touch.bite * onset * onset);
                const float grip = contact.grip(slip, threshold + .0001f);
                impulse = slip * grip;
                loading = Clamp(loading + seat, 0, 1);
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
                seating = seatingRate * loading * (1 - loading) * threshold * grip;
#else
                seating = 6 * loading * (1 - loading) * seat * threshold * grip;
#endif
                scrape = (grain - drift) * speed * p[Rosin] *
                    (.017f + .048f * (1 - grip) + hair * onset * onset +
                     .28f * rub + .105f * (1 - skan::Abs(previousMotion)));
            } else {
                tail *= decay;
            }
            bridge.wave[head & BridgeLine::mask] = Clamp(incomingN + impulse + pluckWave, -1.3f, 1.3f);
            nut.wave[head] = Clamp(incomingB + impulse, -1.3f, 1.3f);
            head = (head + 1) & Line::mask;
            if (age <= Line::mask) ++age;

            const float drive = ramp * (1.7f - .7f * ramp) * tail;
            const float pickup = polar.pickup * drive + 48 * seating;
            const float plates = body.load(model, pickup - .5f * body.velocity * drive);
            dc += .005f * (pickup - dc);
            tone += toneRate * (pickup - dc + scrape * drive - tone);
            next->input = tone;
            next->plates = plates;
            next->difference = tail; // Reused for radiation after the fade check.
            ++next;
            if (i + 1 < end && tail >= .0001f) continue;
            const int used = static_cast<int>(next - pending);
            const int offset = i + 1 - used;
            output(left + offset, right + offset, used, bodyMix, insert, moving);
            next = pending;
            end += frames - end < chunk ? frames - end : chunk;
            if (tail < .0001f) {
                sounding = false;
                lastL = lastR = carryL = carryR = 0;
                for (++i; i < frames; ++i) left[i] = right[i] = 0;
            }
        }
        previousMotion = arm.motion;
    }
private:
    // Keep output processing outside the string loop. Scratch belongs to
    // each voice rather than the audio stack; only written frames are read.
    static constexpr int chunk = 32;
    // Keep the string's per-sample state within short load/store offsets.
    // The large delay buffers and output scratch follow the scalar fields.
    float p[Matrix]{};
    bool wasWet = false;
    StrokeFeel feel;
    Contact contact;
    Pluck pluck;
    BowArm arm;
    Family family = Cello;
    Stroke style = Natural;
    bool down = false, sounding = false, open = false;
    unsigned head = 0, age = 0;
    uint32_t seed, rng = 0, stroke = 0;
    int gesture = 0;
    float hand = 0, handTarget = 0, finger = 0, fingerTarget = 0, scoop = 0;
    float stopped = 0, from = 0, progress = 0, shift = 0, slide = 0;
    float note = 0, strength = 0, requestedStrength = 0, ramp = 0, tail = 0, phase = 0, vibratoFade = 0;
    float gauge = 0, previousMotion = 1, loading = 0;
    float bridgeLag = 0, nutLag = 0, bridge1 = 0, bridge2 = 0;
    float dc = 0, tone = 0, drift = 0, lastL = 0, lastR = 0, carryL = 0, carryR = 0;
    Polar polar;
    BridgeLine bridge;
    Line nut;
    BodyFilter body;

    BodyFilter::Frame pending[chunk];
    float tailFades[chunk];

    // Tail can only decrease within a chunk. If the last sample is well
    // above the fade region, every gain would have clamped to one.
    const float* prepareFades(int count) {
        static constexpr auto unity = [] {
            std::array<float, chunk> values{};
            for (auto& value : values) value = 1;
            return values;
        }();
        if (tail >= .001f) return unity.data();
        for (int i = 0; i < count; ++i)
            tailFades[i] = Clamp((pending[i].difference - .0001f) * 2500, 0, 1);
        return tailFades;
    }

    // The stereo lanes are disjoint. Retain only the final pre-insert
    // sample for note replacement, but decay both carries every frame.
    template<bool fading>
    [[gnu::always_inline]] void mixStereo(float* __restrict left, float* __restrict right,
                                         int count, float mix, const float* fades) {
        float l = carryL, r = carryR;
        const float volume = p[Volume];

        for (int j = 0; j < count; ++j) {
            float mid, side;
            pending[j].mix(mix, mid, side);
            const float gain = fading ? volume * fades[j] : volume;
            l *= .974f;
            r *= .974f;
            left[j] = limit(l + gain * (mid + side));
            right[j] = limit(r + gain * (mid - side));
        }
        carryL = l;
        carryR = r;
        lastL = left[count - 1];
        lastR = right[count - 1];
    }

    [[gnu::noinline]] void output(float* left, float* right, int count, float mix,
                                  bool insert, bool moving) {
        const float* fades = prepareFades(count);
        body.exciteBlock(pending, count, p[Sympathy]);
        constexpr int group = 8;
        int i = 0;
        for (; i + group <= count; i += group) body.radiate<group>(pending + i);
        // A short block or the end of a tail: never advance extra samples.
        for (; i < count; ++i) body.radiate<1>(pending + i);

        if (fades == tailFades) mixStereo<true>(left, right, count, mix, fades);
        else mixStereo<false>(left, right, count, mix, fades);
        if (insert) effects.processBlock(left, right, count, p, fades);
        if (moving) motion.processBlock(left, right, count, p, fades);
    }

    enum class Change { Attack, Repeat, Slur, PluckBoundary };

    Change transition(float next, Stroke requested, bool legato) const {
        if (requested >= Pizzicato || plucked()) return Change::PluckBoundary;
        if (sounding && note == next) return Change::Repeat;
        // A detached stroke cannot slur into or out of a connected phrase.
        if (legato && down && requested != Detache && style != Detache) return Change::Slur;
        return Change::Attack;
    }

    void slurTo(bool sameString, float roll) {
        // A new finger changes the vibrato, not the bow already moving.
        feel.roll = roll;
        const float interval = Clamp(skan::Abs(note - stopped), 0, 9);
        shift = 1 / (rate * (sameString ? .012f + .002f * interval : .008f));
        slide = (.14f + .047f * interval) * (sameString ? 1.f : .45f);
        from = stopped;
        progress = 0;
        vibratoFade *= .36f;
    }

    int choice(Control id) const { return static_cast<int>(target[id] + .5f); }
    float fingerPitch(int frames, float bend) {
        gesture -= frames;
        if (gesture <= 0) {
            handTarget = noise();
            fingerTarget = noise();
            gesture = 6000 + static_cast<int>(2900 * noise());
        }
        hand += .035f * (handTarget - hand);
        finger += .049f * (fingerTarget - finger);
        progress = Clamp(progress + frames * shift, 0, 1);
        stopped = from + (note - from) * skan::SmoothStep(progress);
        const float wave = 4 * phase * (1 - skan::Abs(phase));
        // Unequal excursions reflect the finger rolling back and returning.
        const float roll = p[Variation] * feel.roll;
        const float vibrato = wave * (1 - .19f * wave) * p[Vibrato] * vibratoFade * (1 + .15f * roll);
        phase += 2 * frames * p[Rate] * models[family].vibratoRate * (1 + .055f * finger + .055f * roll) / rate;
        if (phase >= 1) phase -= 2;
        vibratoFade += down ? .014f * (1 + .38f * roll) * (ramp - vibratoFade) : -.045f * vibratoFade;
        scoop *= .933f;
        const float motion = open ? 0 : (.50f + .10f * hand) * vibrato + .018f * finger * p[Vibrato];
        return Clamp(stopped + bend + motion - scoop, 18, 100);
    }
    float noise() {
        rng = 1664525U * rng + 1013904223U;
        return (rng >> 8) * (1.0f / 8388608) - 1;
    }
    static float limit(float x) { return x / (1 + 1.25f * skan::Abs(x)); }
    float target[Count]{};
    Modulators mods;
    Effects effects;
    Motion motion;
};
} // namespace bow
