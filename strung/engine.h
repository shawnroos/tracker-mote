#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include "waveguide.h"
#include "chord.h"
#include "room.h"
#include "performance.h"

namespace strung {

// A damped complex pole pair. Rotating both coordinates allows retuning while
// the note rings without the energy jumps of a displacement-only recurrence.
struct Mode {
    float x = 0, y = 0, c = 0, s = 0;
    void tune(float hz, float loss) {
        float phase = hz / rate;
        float gain = 1 - loss;
        c = gain * sine(phase + .25f);
        s = gain * sine(phase);
    }
    float step(float drive = 0) {
        float next = c * x - s * y + drive;
        y = s * x + c * y;
        return x = next;
    }
};

// Bridge force drives a single radiating shell, not one box per finger.
// Losses are per sample. The signed weights describe flexure seen from
// one listening position; neighbouring lobes needn't move in phase.
struct Resonance { float hz, loss, level; };
class Soundbox {
    // Koto air and board: 84/99 Hz (Coaldrake). The other frequencies,
    // decay rates and radiation weights are voicing choices, not IR data.
    static constexpr Resonance wood[] = {
        {84, .00035f, .81f}, {99, .00029f, .86f}, {164, .00052f, -.59f},
        {228, .00067f, .50f}, {316, .00079f, -.46f}, {389, .0011f, .42f},
        {485, .0013f, .37f}, {568, .0015f, -.34f}, {735, .0017f, .32f}
    };
    static constexpr Resonance skin[] = {
        {211, .00078f, .45f}, {298, .00060f, .55f}, {376, .0012f, -.43f},
        {516, .0014f, .73f}, {631, .0018f, .63f}, {747, .0021f, -.49f},
        {898, .0024f, .56f}, {1075, .0029f, .50f}, {1390, .0038f, -.39f}
    };
    static_assert(std::size(wood) == std::size(skin));
    std::array<Mode, std::size(wood)> modes{};
    std::array<float, std::size(wood)> weights{};
public:
    void tune(bool sham, float size, float decay) {
        // Move the whole family of modes together. Keep the modal state
        // through knob changes and temper the drive on long, narrow peaks.
        float scale = 1.f / sizeRatio(size);
        float loss = 1.f / decayRatio(decay);
        // Smaller, higher modes get less energy from the bridge pulse.
        // Make up part of that loss without changing the decay time.
        float drive = __builtin_sqrtf(std::min(1.f, loss)) * octaves(.5f - size);
        for (size_t i = 0; i < modes.size(); ++i) {
            const auto& m = sham ? skin[i] : wood[i];
            modes[i].tune(m.hz * scale, m.loss * loss);
            weights[i] = m.loss * m.level * drive;
        }
    }
    float step(float force) {
        float pressure = 0;
        for (size_t i = 0; i < modes.size(); ++i)
            pressure += modes[i].step(weights[i] * force);
        return pressure;
    }
};

// Instrument-wide body and sympathetic response. CE calls this once on
// voice zero after summing all lanes, even during the final tail.
class StringBed {
    // D hira-joshi: the first and sixth strings share D4. A small difference
    // in their tuning makes them beat. Honchoshi uses D3, G3 and D4.
    static constexpr float koto[] = {293.66f, 146.83f, 196.f, 220.f, 233.08f, 293.66f,
                                     311.13f, 392.f, 440.f, 466.16f, 587.33f, 622.25f, 784.f};
    // Three open shamisen strings plus one upper mode each. For the bass
    // use the third: the second already coincides with the open treble.
    static constexpr float shamisen[] = {146.83f, 196.f, 293.66f, 440.49f, 392.f, 587.32f};
    Soundbox box;
    Room room;
    std::array<Mode, 13> strings{};
    bool skin = false;
    float detune = -1, size = -1, bodyDecay = -1, choirDecay = -1;
    float directGain = -1, shellGain = -1, choirDrive = 1;
public:
    void reset() {
        room.reset();
        box = {};
        strings = {};
        size = detune = directGain = -1;
    }
    void process(float* left, float* right, const Parameters& p) {
        bool sham = p[Model] >= .5f;
        if (sham != skin) reset();
        skin = sham;
        int n = skin ? 6 : 13;
        if (size != p[BodySize] || bodyDecay != p[BodyDecay]) {
            size = p[BodySize];
            bodyDecay = p[BodyDecay];
            box.tune(skin, size, bodyDecay);
        }
        if (detune != p[Drift] || choirDecay != p[ChoirDecay]) {
            detune = p[Drift];
            choirDecay = p[ChoirDecay];
            float loss = 1.f / decayRatio(choirDecay);
            choirDrive = __builtin_sqrtf(std::min(1.f, loss));
            float spread = .00045f + .013f * detune * detune;
            for (int i = 0; i < n; ++i) {
                float hz = skin ? shamisen[i] : koto[i];
                strings[i].tune(hz * (1 + (i % 2 ? spread : -spread)),
                                ((skin ? .000155f : .000057f) + hz * .00000004f) * loss);
            }
        }
        // The default shell averaged 11 dB (wood) / 10 dB (skin) below
        // the direct path. Trim before soft limiting, then crossfade at
        // constant power. A 50/50 knob now gives both paths equal weight.
        float ratio = p[Balance];
        float direct = ratio == 1 ? 0 : sine(.25f * (1.f - ratio));
        float wet = ratio == 0 ? 0 : sine(.25f * ratio);
        if (directGain < 0) { directGain = direct; shellGain = wet; }
        float directStep = (direct - directGain) / block;
        float shellStep = (wet - shellGain) / block;
        for (int t = 0; t < block; ++t) {
            // CE sums the two buses channel by channel without panning:
            // L = direct radiation, R = bridge force. Decode to stereo here.
            directGain += directStep;
            shellGain += shellStep;
            float shell = (skin ? 22.f : 32.f) * p[Body] * box.step(right[t]);
            float sound = directGain * left[t] + shellGain * (shell / (1.f + std::abs(shell)));
            float drive = sound * (skin ? .00020f : .000128f) * choirDrive;
            float a = 0, b = 0;
            for (int i = 0; i < n; ++i) {
                float value = strings[i].step(drive);
                if (i % 2) a += value;
                else b += value;
            }
            left[t] = sound + p[Sympathy] * (a + .49f * b);
            right[t] = sound + p[Sympathy] * (b + .49f * a);
        }
        directGain = direct;
        shellGain = wet;
        room.process(left, right, block, p[RoomMix]);
        // Four coincident attacks can overload the sum even though each
        // string is bounded. Round only the peaks, preserving stereo width.
        for (int t = 0; t < block; ++t) {
            float peak = std::max(std::abs(left[t]), std::abs(right[t]));
            if (peak > .8f) {
                float excess = peak - .8f;
                float gain = (.8f + excess / (1.f + 5.f * excess)) / peak;
                left[t] *= gain;
                right[t] *= gain;
            }
        }
    }
};

struct Instrument {
    float stiffness, damping, pick, snap;
    std::array<Resonance, 5> bridge;
};
// Short, local bridge colour stays in the direct path.
constexpr Instrument models[] = {
    {.43f, 1.f, .39f, .035f,
     {{{621, .006f, 1.68f},
       {970, .008f, 1.53f}, {1240, .008f, 1.85f}, {1460, .012f, 1.64f},
       {2110, .013f, 1.83f}}}},
    {.23f, 2.45f, 1.f, .26f,
     {{{644, .009f, 1.31f},
       {774, .009f, 1.99f}, {1151, .013f, 1.85f}, {1340, .016f, 1.42f},
       {2410, .022f, 1.28f}}}}
};

class Voice {
    Parameters p{};
    Performance performance;
    float level = 1, tone = 0, forceTone = 0;
    int key = 0;
    float handOffset = 0, pickNoise = 0;
    String string;
    std::array<Mode, 5> bridgeModes{};
    float load = 0, impulseLevel = 0, thickness = 0;
    Mode bassString, bassOvertone, transverse, partner, edge, crossMode, wood;
    float projectionMix = 0, damping = 0;
    float feel = 0, drag = 0, shade = 0, stop = 0, damper = 0;
    float harmonic = 0, split = 0, wear = 0;
    int catchTime = 0, wait = 0;
    const Instrument* model = &models[0];
    float root = 0, bend = 0, push = 0, hit = 0, velocity = 0;
    float touch = 0, pressure = 0, scrape = 0, slap = 0, dc = 0, l = 0, r = 0;
    float bass = 0, lowerMid = 0, presence = 0, skinTone = 0;
    float collision = 0, gauge = 0, depth = 0;
    float slapLevel = 0, strokeGain = 1, tremble = 0, trembleRate = 0;
    uint32_t rng = 0, stroke = 0;
    const uint32_t lane;
    int age = 0, quiet = 0, impact = 0;
    bool held = false, running = false, shamisen = false;

    float noise() {
        rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5;
        return float(rng >> 8) * (1.f / 8388608.f) - 1.f;
    }
    static float limit(float v) { return v / (1.f + std::abs(v)); }
    void sleep() { held = running = false; l = r = 0; wait = 0; }

    float strike(int t) {
        // A short scrape of the nail/plectrum followed by its landing.
        // The second impulse mostly goes into the head, not the dry string.
        float grain = noise();
        scrape += .52f * (grain - scrape);
        float friction = hit * (grain - scrape);
        // A moving nail loads the bridge before the string slips free.
        // The softer, longer contact puts more energy into the wood.
        if (t < catchTime) {
            drag += .14f * (scrape - drag);
            friction += feel * hit * (2.6f * drag + .38f);
        }
        hit *= .989f;
        if (t == impact) slap = slapLevel;
        float knock = slap * (grain + .35f);
        slap *= .978f;
        return friction + knock;
    }

public:
    explicit Voice(uint32_t index = 0) : lane(index) {
        for (int i = 0; i < count; ++i) p[i] = specs[i].initial;
    }
    void set(int i, float v) { p[i] = std::clamp(v, specs[i].lo, specs[i].hi); }
    void resonate(StringBed& bed, float* left, float* right) const {
        bed.process(left, right, p);
    }
    bool active() const { return running; }
    bool humanized() const { return p[Humanize] != 0; }
    void reset() { sleep(); stroke = 0; performance = {}; }
    void release() {
        if (!held) return;
        if (wait || !age) { sleep(); return; } // don't fire after a short gate or cut
        held = false;
        // A light brush as the hand returns. Derive its level from what
        // is still vibrating, so lifting a spent note cannot revive it.
        float radius = __builtin_sqrtf(transverse.x * transverse.x + transverse.y * transverse.y);
        stop = feel * pickNoise * radius * (.16f + .34f * (1 - p[Release]));
    }

    void pluck(int note, float strength, ChordBatch::Order order = {}) {
        shamisen = p[Model] >= .5f;
        model = &models[shamisen];
        root = 440.f * octaves((note - 69.f) / 12.f);
        velocity = std::clamp(strength, 0.f, 1.f);
        rng = 0x152dd4u + note * 71u + ++stroke * 0x9e3779b9u + lane * 0x85ebca6bu;
        performance.start(p, note, rng ^ (rng >> 16));
        key = note;
        age = 0;
        held = running = true;
        // The leading finger stays on the grid. Rank comes from pitch,
        // not CE voice allocation. The outside notes frame a softer middle.
        handOffset = 0;
        wait = 0;
        if (humanized()) {
            float amount = std::abs(p[Humanize]);
            int last = order.count - 1;
            int rank = p[Humanize] > 0 ? order.rank : last - order.rank;
            float gap = amount * (.009f + .043f * amount);
            if (rank) wait = int(rate * gap * (rank + .14f * noise()));
            float accent = !rank ? .10f : rank == last ? -.06f : -.35f;
            float weight = amount * (accent + .14f * noise());
            velocity = std::clamp(velocity * (1.f + weight), 0.f, 1.f);
            handOffset = -.35f * weight + .09f * amount * noise();
        }
    }

private:
    // Re-plucking reads the new finger settings without resetting the
    // envelopes, LFO clocks, or the humanizer's original lane order.
    void excite(const Motion& motion) {
        int note = key;
        float hand = unit(p[Position] + handOffset + motion(Destination::Position));
        pickNoise = unit(p[Strike] + motion(Destination::PickNoise));
        push = p[Press];
        bend = p[Scoop] * (.42f + .66f * velocity + .08f * noise());
        // Register stands in for string choice on the chromatic Tracker
        // keyboard. Thick bass strings flex and die away differently.
        gauge = shamisen ? (note < 55 ? 1.f : note < 62 ? .55f : .12f)
                         : std::clamp((78.f - note) / 33.f, 0.f, 1.f);
        // The dial offsets the register's natural gauge. A fat string is
        // stiffer and rounds the attack; the guide compensates its delay.
        thickness = 2.f * unit(p[StringSize] + motion(Destination::StringSize)) - 1.f;
        gauge += thickness * (thickness < 0 ? gauge : 1.f - gauge);
        int style = int(p[Stroke] + .5f);
        bool up = style == 2 || (style == 1 && ((stroke + lane) & 1) == 0);
        bool hammer = style == 3, pull = style == 4;
        strokeGain = hammer ? .61f : pull ? .75f : up ? .83f : 1.f;
        if (up) hand += .10f * (1 - hand);
        if (hammer || pull) hand += (hammer ? .48f : .29f) * (1 - hand);
        // The shorter bachi stroke stays closer to the bridge. Both models
        // can still reach exactly half the string at the end of the dial.
        hand *= shamisen ? .54f + .46f * hand : .48f + .52f * hand;
        float position = .045f + .455f * hand;
        // Hand motion tapers to zero at the midpoint for even-harmonic cancellation.
        feel = p[Touch];
        float angle = noise();
        position += .027f * (.5f - position) * angle;
        // A grazing stroke moves inwards, releases more slowly, and
        // sheds the top of the note sooner. Keep these gestures linked.
        float graze = feel * (.64f - velocity + .42f * angle);
        position += .115f * (.5f - position) * graze;
        float hardness = unit(p[Hardness] + motion(Destination::Hardness)) * (.44f + .52f * velocity + .04f * noise());
        hardness = std::clamp(hardness * (1.f - .74f * graze), 0.f, 1.f);
        wear = 1.f + .48f * graze;
        strokeGain *= 1.f - .16f * graze;
        catchTime = int(feel * (hammer ? 0 : pull ? 38 : shamisen ? 115 : 85) * (1.44f - velocity));
        if (hammer) hardness *= .22f;
        if (pull || up) hardness *= .72f;
        if (hammer) bend -= .47f;
        if (pull) bend += .39f;
        hardness = std::clamp(hardness * (1.f - .58f * thickness), 0.f, 1.f);
        float stiffness = model->stiffness * (.83f + .29f * gauge) * (1.f + .28f * thickness);
        string.pluck(position, hardness, stiffness, thickness);
        transverse = {};
        float projection = .38f * sine(position * .5f) / (.22f + position);
        transverse.x = projection * sine(.25f + position * .5f);
        transverse.y = -projection * sine(position * .5f);
        // The same release excites two polarizations. Their bridge
        // projections diverge as they ring, not on a free-running LFO.
        partner = transverse;
        // The other plane of motion also carries a weak upper partial.
        // Let it drift through the main string as that partial dies away.
        harmonic = std::clamp(float(int(840.f / root + .5f)), 2.f, 6.f);
        split = .0019f + .0013f * angle;
        crossMode = {};
        crossMode.x = feel * .27f * sine(harmonic * position * .5f) / harmonic;
        wood = {};
        wood.tune(shamisen ? 324.f : 181.f, shamisen ? .0045f : .0023f);
        stop = damper = shade = drag = 0;
        load = 0;
        impulseLevel = (.34f + .46f * velocity) * (.9f + .1f * gauge)
            * (hammer ? .12f : pull ? .24f : up ? .44f : 1.f);
        for (size_t i = 0; i < bridgeModes.size(); ++i) {
            bridgeModes[i] = {};
            auto mode = model->bridge[i];
            bridgeModes[i].tune(mode.hz, mode.loss);
        }
        bassString = bassOvertone = {};
        bassString.tune(146.83f, .00016f);
        bassOvertone.tune(440.49f, .00019f);
        edge = {};
        edge.tune(3270.f + 125.f * noise(), .048f);
        impact = catchTime + int((shamisen ? 119 : 54) + (23.f + 22.f * feel) * noise());
        hit = pickNoise * model->pick * (.39f + velocity * velocity)
            * (hammer ? .05f : pull ? .17f : up ? .51f : 1.f);
        slapLevel = (hammer || pull || up) ? 0 : pickNoise * model->snap * (.4f + velocity);
        touch = pressure = scrape = slap = dc = bass = lowerMid = collision = 0;
        depth = tremble = presence = skinTone = 0;
        trembleRate = (4.95f + .41f * noise()) * block / rate;
        age = quiet = 0;
        tone = forceTone = 0;
    }

public:
    // Internal buses only. Sum all voices, then call resonate() once
    // before reading them as left and right audio.
    void render(float* directBus, float* forceBus, float midiBend = 0, float bpm = 120) {
        if (!running) {
            std::fill_n(directBus, block, 0.f);
            std::fill_n(forceBus, block, 0.f);
            return;
        }
        // A stolen lane fades out before its new finger reaches the string.
        int start = std::min(block, wait);
        if (start) {
            for (int t = 0; t < start; ++t) {
                float fade = 1.f - float(t + 1) / std::min(start, 24);
                directBus[t] = l * std::max(0.f, fade);
                forceBus[t] = r * std::max(0.f, fade);
            }
            l = r = 0;
            wait -= start;
            if (start == block) return;
        }
        const Motion offset = performance.tick(p, held, velocity, std::clamp(bpm, 1.f, 512.f), block - start);
        if (offset.trigger) ++stroke;
        if (!age || offset.trigger) excite(offset);
        float vibrato = unit(p[Yuri] + offset(Destination::Yuri));
        float decay = unit(p[Decay] + offset(Destination::Decay));
        float nextLevel = offset.gain;
        if (age == 0) level = p[AmpMode] >= .5f && p[Env1Attack] > 0 ? 0 : nextLevel;
        float levelStep = (nextLevel - level) / (block - start);
        push += .26f * (p[Press] + 2.f * offset(Destination::Press) + midiBend - push);
        // Delayed left-hand oscillation, not an always-on pitch LFO.
        depth += .045f * ((held && age > rate / 9 ? vibrato : 0.f) - depth);
        tremble += trembleRate;
        if (tremble >= 1.f) tremble -= 1.f;
        float yuri = .60f * depth * sine(tremble);
        float hz = std::clamp(root * octaves((push + bend + yuri) / 12.f), 6.f, 20000.f);
        // Above six samples per period the short loop would stop tracking
        // pitch. Hand off to the transverse fundamental before that point.
        float loopMix = std::clamp((7350.f - hz) / 2400.f, 0.f, 1.f);
        bend *= octaves(-1.442695f * block / (rate * p[Settle]));
        float loss = model->damping * (.00040f * octaves(-6.f * decay)) * (1.14f - .26f * gauge);
        loss *= wear;
        if (!held) damper += .32f * (feel - damper);
        // In Follow mode Env 1 owns the release. Otherwise retain the
        // physical release. Tail adds per-strike loss before either gate.
        float mute = held || p[AmpMode] >= .5f ? 0 : .005f * octaves(-7.f * p[Release]) * (1 + .52f * damper);
        float shortness = 1.f - unit(p[Tail] + offset(Destination::Tail));
        mute += .0025f * shortness * shortness * shortness;
        float pressureTarget = unit(p[Damping] + offset(Destination::Damping));
        float mixTarget = .57f * unit(p[Vibration] + offset(Destination::Vibration));
        if (age == 0) { damping = pressureTarget; projectionMix = mixTarget; }
        damping += .42f * (pressureTarget - damping);
        float mixStep = (mixTarget - projectionMix) / (block - start);
        float point = contactPoint(unit(p[MutePoint] + offset(Destination::MutePoint)));
        float d2 = damping * damping;
        // Light contact selects harmonics by position. A firm palm has
        // width, so even harmonics with a node at the finger die away.
        float finger = .00125f * (.18f * damping + .82f * d2);
        mute += .00005f * damping + .00155f * d2 * d2;
        float period = rate / hz;
        string.tune(period, octaves(-1.442695f * period * (loss + mute)), block - start, finger, point);
        float fundamentalLoss = mute + finger * (1.f - sine(.25f + point));
        float base = hz * .99945f;
        float separation = std::min(.03f * hz, beatHz(unit(p[BeatRate] + offset(Destination::BeatRate))));
        transverse.tune(base, .72f * loss + fundamentalLoss);
        partner.tune(base + separation, (shamisen ? .58f : .48f) * loss + fundamentalLoss);
        float upperHz = hz * harmonic * (1.f - split);
        float nodeLoss = finger * (1.f - sine(.25f + point * harmonic));
        crossMode.tune(std::min(upperHz, 18000.f), 1.2f * loss + 2.2f * mute + nodeLoss);
        float upperMix = std::clamp((16000.f - upperHz) / 4000.f, 0.f, 1.f);
        float x = unit(p[Sawari] + offset(Destination::Sawari));
        float saw = (shamisen ? 1.86f * x * (1.7f - .7f * x) : .78f * x * x * x) * loopMix;
        // On a shamisen the first string touches the lip directly; upper
        // notes also excite that open string through the bridge.
        float direct = shamisen && root > 202.f ? .55f : 1.f;
        float gap = .009f * (1.f - x) + .001f;
        float radius = __builtin_sqrtf(transverse.x * transverse.x + transverse.y * transverse.y);
        float lip = radius * velocity * .78f;
        // A thick string spreads the release force over more time.
        // Keep the pitch-setting delay independent from this contact.
        float transfer = (shamisen ? .35f : 1.f) * (1.f - .88f * thickness);
        transfer = std::min(1.f, transfer);
        float peak = 0;
        float prevL = l, prevR = r;
        float opening = offset.opening;
        float cutoff = .015f + .985f * opening * opening;
        for (int t = 0; t < block - start; ++t) {
            bool free = age + t >= catchTime;
            float wave = free ? string.step(collision) : 0;
            dc += .003f * (wave - dc);
            float bridge = loopMix * (wave - dc);
            projectionMix += mixStep;
            float side = free ? transverse.step() : 0;
            if (free) {
                float motion = projectionMix * (partner.step() - side);
                side += motion;
                bridge += .42f * motion;
                if (feel > 0) bridge += upperMix * crossMode.step();
            }
            float pick = age < 1024 ? strike(age + t) : 0;
            if (stop > .00001f) {
                drag += .19f * (noise() - drag);
                pick += stop * drag;
                stop *= .994f;
            }
            float knock = wood.step(.033f * feel * pick);
            float soundboard = bridge + 1.75f * pick + knock;
            float local = 0;
            for (size_t i = 0; i < bridgeModes.size(); ++i) {
                auto mode = model->bridge[i];
                local += bridgeModes[i].step(mode.loss * mode.level * soundboard);
            }
            float sympathetic = .00021f * soundboard;
            float drone = shamisen ? .36f * bassString.step(sympathetic)
                                   + .18f * bassOvertone.step(sympathetic) : 0;

            // Only a closing contact launches a new tick. The open string
            // and transverse motion perturb its timing as the strike decays.
            float motion = velocity * (direct * (.68f * side + .22f * bridge) + drone);
            float contact = std::clamp(18.f * (motion - gap), 0.f, lip);
            float impulse = std::max(0.f, contact - touch);
            touch = contact;
            collision = shamisen ? .05f * direct * x * impulse : 0.f;
            pressure += .15f * (contact - pressure);
            float rasp = saw * (.9f * (contact - pressure) + 1.18f * edge.step(impulse));
            // The small stretched skin radiates less bass than the long
            // wooden box. Keep some floor under the fundamental in both.
            float directSound = .53f * bridge + (.65f - .34f * loopMix) * side
                              + .91f * p[Body] * local;
            float corner = shamisen ? .094f : .091f;
            bass += corner * (directSound - bass);
            float radiated = directSound - bass;
            lowerMid += corner * (radiated - lowerMid);
            radiated -= .92f * lowerMid;
            presence += (shamisen ? .079f : .16f) * (radiated - presence);
            radiated -= (shamisen ? 1.f : .57f) * presence;
            float dry = radiated + (shamisen ? .041f : .097f) * directSound + .46f * pick + rasp;
            skinTone += transfer * (dry - skinTone);
            if (transfer < 1.f) dry = skinTone;
            dry += (shamisen ? .63f : .89f) * knock;
            // The returning hand takes the edge off before the last
            // vibration disappears. Let the shared open strings ring on.
            shade += .083f * (dry - shade);
            dry += .88f * damper * (shade - dry);
            level += levelStep;
            float gain = velocity * strokeGain * p[Volume] * (shamisen ? 2.04f : 1.70f) * level;
            // Send the original force, before the radiation high-pass.
            // Unloading the string and landing the bachi are separate taps.
            if (age + t == catchTime) load = impulseLevel;
            if (age + t == impact) load += 2.f * slapLevel;
            float force = .19f * soundboard + load;
            if (opening < 1) {
                tone += cutoff * (dry - tone);
                forceTone += cutoff * (force - forceTone);
            } else {
                tone = dry;
                forceTone = force;
            }
            l = limit(gain * tone);
            r = limit(gain * forceTone);
            load *= shamisen ? .955f : .977f;
            if (age == 0 && t < 24) {
                float f = float(t + 1) / 24;
                l = prevL + (l - prevL) * f;
                r = prevR + (r - prevR) * f;
            }
            directBus[start + t] = l;
            forceBus[start + t] = r;
            peak = std::max(peak, std::max(std::abs(l), std::abs(r)));
        }
        level = nextLevel;
        projectionMix = mixTarget;
        age += block - start;
        quiet = peak < .00003f ? std::min(rate, quiet + block - start) : 0;
        age = std::min(age, 46 * rate);
        // A closed gate is not necessarily a spent string. Keep time
        // through silent LFO troughs, slow attacks and repeat strikes.
        if (offset.closed || (!offset.repeating && (age > 45 * rate || (!offset.gated && quiet >= rate / 10))))
            sleep();
    }
};
} // namespace strung
