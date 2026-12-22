#pragma once
#include "engine.h"

namespace tines {

// CE dispatches note-ons separately, then renders each active voice.
// Gather only unrendered strikes from the same host patch. The first
// render resolves the whole chord; no lookahead or extra buffer of audio.
class Player {
    static inline std::array<Player*, 16> waiting{};
    const void* patch = nullptr;
    unsigned sequence = 0;
    int note = 0;
    float velocity = 0, amount = 0;
    int strikeIn = -1, liftIn = -1, liftLag = 0;

    void withdraw() {
        if (patch) {
            for (auto& p : waiting) if (p == this) p = nullptr;
            patch = nullptr;
        }
    }

    void resolve() {
        std::array<Player*, 4> chord{};
        int n = 0;
        const void* group = patch;
        for (auto& p : waiting) {
            if (!p || p->patch != group) continue;
            int i = n++;
            while (i && chord[i-1]->note > p->note) {
                chord[i] = chord[i-1];
                --i;
            }
            chord[i] = p;
            p->patch = nullptr;
            p = nullptr;
        }
        if (n < 2) return;  // preserve single notes, including hand-played rolls

        // Repeatable gestures, independent of allocation and MIDI arrival order.
        uint32_t seed = 0x7145u;
        for (int i = 0; i < n; ++i)
            seed = seed * 131u + chord[i]->note + 379u * chord[i]->sequence;
        auto random = [&] {
            seed = seed * 1664525u + 1013904223u;
            return float(seed >> 8) / 16777216.f;
        };
        bool topFirst = random() < .36f;
        float span = .78f + .22f * random();
        float emphasis = .68f + .22f * random();
        for (int i = 0; i < n; ++i) {
            auto& key = *chord[i];
            float h = key.amount;
            float position = float(i) / (n - 1);
            if (topFirst) position = 1.f - position;
            bool inside = i > 0 && i < n - 1;
            // Morph from a compact chord to a lead-in, two hands, then
            // a full roll. The two outside fingers anchor the total span.
            float lead = std::max(0.f, 1.f - std::abs(4.f*h - 2.f));
            float hands = std::max(0.f, 1.f - std::abs(4.f*h - 3.f));
            bool secondHand = position >= .5f;
            if (inside) {
                float reply = .53f + .47f * position;
                float pair = secondHand ? .84f : .16f;
                position += lead * (reply - position) + hands * (pair - position);
                position += .10f * (random() - .5f);
            }
            float width = 20.f * h * (1.f + h*h) * span;
            key.strikeIn = int(.5f + position * width);
            if (key.strikeIn > 0) key.tone.release();  // let a stolen note decay until then
            key.liftLag = int(.5f + h * (4.f + 10.f*h) * (.45f * position + .55f * random()));

            // Accent the lead finger, then let the answering hand speak.
            float weight = inside ? -emphasis : (i == 0 ? .28f : emphasis);
            if (position == 0) weight += .52f * lead;
            if (inside && secondHand) weight += 1.13f * hands;
            weight = std::clamp(weight + .5f * (random() - .5f), -1.f, 1.f);
            float delta = weight * h * 28.f / 127.f;
            float room = delta < 0 ? key.velocity : std::min(key.velocity, 1.f - key.velocity);
            key.velocity += delta * std::min(1.f, 5.f * room);
        }
    }

public:
    Voice tone;
    Player() = default;
    Player(const Player&) = delete;
    Player& operator=(const Player&) = delete;
    ~Player() { withdraw(); }

    bool pending() const { return strikeIn >= 0; }
    bool active() const { return pending() || tone.active(); }
    void reset() {
        withdraw();
        sequence = liftLag = 0;
        strikeIn = liftIn = -1;
        tone.reset();
    }

    void press(const void* owner, int key, float strength) {
        withdraw();
        strikeIn = liftIn = -1;
        liftLag = 0;
        amount = tone.param(Human);
        if (amount > 0 && owner) {
            Player** free = nullptr;
            int count = 0;
            for (auto& p : waiting) {
                if (!p && !free) free = &p;
                if (p && p->patch == owner) ++count;
            }
            if (free && count < 4) {
                *free = this;
                patch = owner;
                note = key;
                velocity = strength;
                ++sequence;
                strikeIn = 0;
                return;
            }
        }
        tone.strike(key, strength);
    }

    void lift() {
        // A note cut or steal must not leave a delayed ghost strike.
        if (strikeIn >= 0) {
            withdraw();
            strikeIn = -1;
            liftLag = 0;
        }
        if (liftLag) liftIn = liftLag;
        else tone.release();
    }

    void render(float* l, float* r, float bend = 0) {
        if (patch) resolve();
        if (strikeIn == 0) tone.strike(note, velocity);
        if (strikeIn >= 0) --strikeIn;
        if (liftIn == 0) tone.release();
        if (liftIn >= 0) --liftIn;
        tone.render(l, r, bend);
    }
};
} // namespace tines
