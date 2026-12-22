#pragma once
#include "cabinet.h"
#include "scanner.h"
#include "modulation.h"
#include "tape.h"

namespace b3 {
struct Strike {
    float velocity, gain;
    int delay;
};

// Notes delivered before the same post callback form one chord. Keep the
// first attack on the grid. At high settings the other fingers can cross.
struct Hand {
    uint32_t seed = 0x73d48e91u;
    float position = 0;
    unsigned finger = 0, rotation = 0;

    void beginChord() {
        finger = 0;
        position = 0;
    }

    float randomUnit() {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return float(seed >> 8) / 16777216.f;
    }

    Strike next(float velocity, const Controls& c) {
        float random = randomUnit();
        float ms = position * c[Spread];
        if (!finger) {
            rotation = seed % 3;
        } else {
            // Give each of the three remaining fingers a different time
            // window. Rotate them per chord instead of always rolling up.
            unsigned window = (finger - 1 + rotation) % 3;
            ms += extraSpreadMs(c[Spread]) * (window + random) / 3.f;
        }
        ++finger;
        int delay = int(ms * (.001f * rate));
        position = std::min(1.f, position + (.55f + .45f * random) / 3.f);
        // Choose inside the MIDI range rather than clipping loud hits to
        // the same maximum. Keep the player's original accent as the centre.
        if (!c[Touch]) return {velocity, 1.f, delay};
        float loose = looseAmount(c[Touch]);
        float range = (24.f * c[Touch] + 36.f * loose) / 127.f;
        float lo = std::max(1.f / 127.f, velocity - range);
        float hi = std::min(1.f, velocity + range);
        float varied = lo + (hi - lo) * randomUnit();
        float gain = 1.f + .45f * c[Touch] * (velocity - .75f)
                   + (1.15f + .26f * loose) * (varied - velocity);
        return {varied, gain, delay};
    }
};

// One shared percussion capacitor. Releasing a key and reusing its voice are
// different events: only an actual gap with no held keys restores charge.
struct Part {
    uint32_t frame = 0;
    unsigned held = 0;
    Hand hand;
    Modulation mod;
    Wiring wiring;
    Preamp preamp;
    float charge = 1, envelope = 0, gain = 0;
    bool pending = false;
    bool started = false;
    float volume = 0;
    Scanner scanner;
    Cabinet cabinet;
    Transport transport;
    TapeColour colourStage;

    static float limit(float y) {
        float excess = (y < 0 ? -y : y) - .70f;
        if (excess <= 0) return y;
        float limited = .70f + excess / (1.f + 3.5f * excess);
        return y < 0 ? -limited : limited;
    }

    void press(unsigned bit, bool percussion) {
        if (!held) {
            hand.beginChord();
            envelope = 0;
            pending = percussion;
        }
        held |= bit;
    }
    void connect(unsigned bit, int note, int delay, int eighthClose) {
        wiring.press(bit,note,delay,eighthClose);
    }
    void lift(unsigned bit) {
        held &= ~bit;
        wiring.lift(bit);
        if (!held) pending = false;
    }

    void finish(const Controls& c, float* manual, float* borrowed) {
        const bool enabled = c.borrowed() >= 0;
        if (!enabled) {
            envelope = 0;
            pending = false;
        }
        // Terminal K follows the first physically closed 1-foot contact.
        // A cancelled key neither fires nor drains the shared capacitor.
        int trigger = pending ? wiring.firstContact() : 0;
        if (pending && trigger < block) {
            envelope = charge;
            charge = 0;
            pending = false;
        }
        // C31 discharges through R58 (plus R57 in fast mode). Opening
        // R59 increases fast-mode output by about 50% (manual, p. 2-38).
        const float decay = c[Fast] ? .999702f : .9999305f; // ~420 / 1800 ms to cutoff
        const float accent = (c[Soft] ? .69f : 1.18f)*(c[Fast] ? 1.5f : 1.f);
        scanner.process(int(c[Scan]), manual);
        cabinet.command(c);
        const float target = c[Expression];
        const float push = consoles[int(c[Console])].push;
        if (!started) {
            gain = target;
            volume = c[Volume];
        }
        const float dv = (c[Volume] - volume) / block;
        started = true;
        const float delta = (target - gain) / block;
        for (int n = 0; n < block; ++n) {
            float x = manual[n];
            if (trigger) --trigger;
            else {
                // Control tube conduction falls to cutoff before the RC
                // reaches zero. All held keys share this one voltage.
                x += borrowed[n] * std::max(0.f,(envelope-.004f)*1.004f) * accent;
                envelope *= decay;
            }
            gain += delta;
            float input = preamp.process(x,gain,cabinet.drive,push);
            auto stereo = cabinet.process(colourStage.process(input, c[Wear]), c);
            volume += dv;
            manual[n] = limit(stereo.left * volume);
            borrowed[n] = limit(stereo.right * volume);
        }
        volume = c[Volume];
        gain = target;
        if (!held || pending) {
            charge += .1351f*(1-charge); // R55/R56 recharge, ~20ms time constant
            if (charge > .99f) charge = 1; // settle before CE sleeps after 32 silent blocks
        }
        wiring.advance();
        if (envelope < .00001f) envelope = 0;
        hand.beginChord();
        transport.advance(c);
        frame += block;
    }
};

// CE's voice_set_patch hands each sibling the same opaque host pointer.
// This is per loaded engine, not a registry of addresses of temporary proxies.
struct Group {
    void* patch = nullptr;
    unsigned members = 0;
    Part part;
};
inline Group groups[8]{};

class Binding {
    Group* group = nullptr;
public:
    const unsigned bit;
    explicit Binding(int index) : bit(index >= 0 && index < 8 ? 1u << index : 0) {}
    Binding(const Binding&) = delete;
    ~Binding() { detach(); }

    Part* part() const { return group ? &group->part : nullptr; }
    bool bound(void* patch) const { return group && group->patch == patch; }
    void detach() {
        if (!group) return;
        group->part.lift(bit);
        group->members &= ~bit;
        if (!group->members) *group = {};
        group = nullptr;
    }
    void bind(void* patch) {
        if (bound(patch)) return;
        detach();
        if (!patch || !bit) return;
        Group* slot = nullptr;
        for (auto& g : groups) {
            if (g.patch == patch) {
                if (g.members & bit) return;
                slot = &g;
                break;
            }
            if (!g.patch) slot = &g;
        }
        if (!slot) return;
        group = slot;
        group->patch = patch;
        group->members |= bit;
    }
};
} // namespace b3
