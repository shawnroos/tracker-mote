#pragma once
#include "controls.h"

namespace b3 {
struct Dice {
    uint32_t seed;
    float next() {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return float(seed >> 8) / 16777216.f;
    }
};

struct ModNote {
    float velocity = 0, note = 0, chord = 0, ageMs = 0;

    float envelope(const Controls& c) const {
        if (ageMs < c[ModAttack]) return ageMs / c[ModAttack];
        float decay = std::max(1.f,c[ModDecay]);
        return std::max(0.f,1.f - (ageMs - c[ModAttack]) / decay);
    }
    void advance(int samples) {
        ageMs = std::min(14000.f, ageMs + samples * (1000.f / rate));
    }
};

// Clocks advance only in the shared post callback. Every lane observes
// exactly the same phase, regardless of the order in which CE renders it.
struct Modulation {
    Dice notes{0x12f3102u}, chords{0xe4d8ac09u}, drift{0x8f02a31du};
    ModNote latest;
    uint32_t phase1 = 0, phase2 = 0, driftPhase = 0;
    float from = 0, to = .81f, peakPressure = 0;

    ModNote strike(float velocity, bool first) {
        if (first) latest.chord = chords.next();
        latest.note = notes.next();
        latest.velocity = velocity;
        latest.ageMs = 0;
        return latest;
    }

    static uint32_t step(int index, float bpm) {
        float hz = speeds[index].rate;
        if (hz < 0) hz = bpm / (-60.f * hz);
        return uint32_t(hz * (4294967296.f * block / rate));
    }
    void advance(const Controls& c, float bpm) {
        if (!(bpm > 0 && bpm <= 1000)) bpm = 120;
        phase1 += step(int(c[Rate1]),bpm);
        phase2 += step(int(c[Rate2]),bpm);
        uint32_t old = driftPhase;
        driftPhase += step(int(c[WanderRate]),bpm);
        if (driftPhase < old) {
            from = to;
            to = drift.next();
        }
        latest.advance(block);
        peakPressure = 0;
    }

    static float wave(uint32_t phase, int shape) {
        float t = phase * (1.f / 4294967296.f);
        switch (shape) {
        case 1: return t < .5f ? 4*t-1 : 3-4*t;
        case 2: return 2*t-1;
        case 3: return 1-2*t;
        case 4: return t < .5f ? 1.f : -1.f;
        default: return pickup(phase);
        }
    }
    float sample(int source, const Controls& c, const ModNote& key, float pressure) const {
        switch (source) {
        case LfoA: return wave(phase1,int(c[Shape1]));
        case LfoB: return wave(phase2,int(c[Shape2]));
        case NoteDice: return key.note;
        case ChordDice: return key.chord;
        case Wander: {
            float t = driftPhase * (1.f / 4294967296.f);
            return from + (to-from)*t*t*(3-2*t);
        }
        case Velocity: return key.velocity;
        case Pressure: return pressure;
        case Contour: return key.envelope(c);
        default: return 0;
        }
    }

    void apply(Controls& out, const Controls& base, const ModNote& key, float pressure) const {
        out = base;
        // Accumulate before clamping: two opposing routes cancel even at
        // a knob's end stop. Never write offsets back into the host patch.
        for (int slot = Source1; slot <= Source8; slot += 3) {
            int source = int(base[slot]);
            if (!source || !base[slot+2]) continue;
            float offset = base[slot+2] * sample(source,base,key,pressure);
            auto& target = destinations[int(base[slot+1])];
            for (int id = target.first; id <= target.last; ++id)
                out.value[id] += offset * specs[id].maximum;
        }
        for (int id = Click; id <= Touch; ++id) {
            if (out[id] == base[id]) continue;
            // Opposing depths can leave sub-ULP residue. At zero, even a
            // tiny positive Touch would consume an extra random number.
            float delta = out[id] - base[id];
            float tolerance = .000001f * specs[id].maximum;
            out.set(id,delta > -tolerance && delta < tolerance ? base[id] : out[id]);
        }
    }
};
} // namespace b3
