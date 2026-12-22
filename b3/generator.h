#pragma once
#include "wheels.h"
#include <algorithm>

namespace b3 {
// Virtual calibrations, not measured serial numbers. Keep the mechanical
// ratios and tooth phase locked. Tolerances belong to a pickup, never a key.
struct Voicing {
    float scatter, spill, wear, push;
};
constexpr Voicing consoles[] = {
    {.32f,.44f,.12f,.74f}, // Studio
    {.74f,1.f,.52f,1.f},   // Club
    {1.f,1.63f,.95f,1.29f} // Church
};

// Deterministic manufacturing tolerances in [-1,1]. Different namespaces
// keep spring height, magnet gap and stray coupling independent.
constexpr float variation(unsigned id, unsigned channel) {
    unsigned h = id * 0x85ebca6bu + channel * 0x9e3779b9u;
    h = (h ^ (h >> 16)) * 0x7feb352du;
    h = (h ^ (h >> 15)) * 0x846ca68bu;
    return float((h ^ (h >> 16)) >> 16) / 32767.5f - 1.f;
}

struct Pickup {
    float trim, second, third, shaftGain, loomGain;
    int shaft, loom;
    float voltage(float x) const {
        return trim*(x + second*(1-2*x*x) + third*x*(3-4*x*x));
    }
};

inline constexpr auto generator = [] {
    std::array<std::array<Pickup,92>,3> bank{};
    for (int model=0; model<3; ++model) {
        const auto& c = consoles[model];
        for (int w=1; w<=91; ++w) {
            // A smaller gap raises both output and waveform asymmetry.
            // Tuned pickups are more sensitive to filter mistuning.
            float gap = c.scatter*variation(w,1);
            float tuning = c.scatter*variation(w,2);
            float filter = w >= 49 ? 1.f - .18f*tuning*tuning + .04f*tuning : 1.f;
            float level = colour[w].trim*(1 + .145f*gap)*filter;
            float even = colour[w].second*(1 + .34f*gap + .20f*c.scatter*variation(w,3));
            float odd = colour[w].third*(1 + .42f*gap + .33f*c.scatter*variation(w,4));
            int neighbour = w + (w == 91 || (w > 1 && variation(w,5)<0) ? -1 : 1);
            bank[model][w] = {
                level,even,odd,
                c.spill*(.026f + .014f*variation(w,6)),
                c.spill*(.013f + .009f*variation(w,7)),partner(w),neighbour
            };
        }
    }
    return bank;
}();

// Finite generator impedance: parallel resistance wires reduce voltage
// slightly when several contacts draw from the same output. Track only
// physically held keys, not Bloom/Release tails or cancelled delayed notes.
struct Wiring {
    struct Lane { int note = 0, wait = 0, terminal = 0; bool connected = false; };
    Lane lanes[8]{};
    unsigned char loads[92]{};

    void connect(Lane& lane, bool down) {
        lane.connected = down;
        for (int rank=0; rank<ranks; ++rank)
            loads[wheel(lane.note,rank)] += down ? 1 : -1;
    }
    void lift(unsigned bit) {
        if (!bit) return;
        auto& lane = lanes[__builtin_ctz(bit)];
        if (lane.connected) connect(lane,false);
        lane = {};
    }
    void press(unsigned bit, int note, int delay, int close) {
        if (!bit) return;
        lift(bit);
        auto& lane = lanes[__builtin_ctz(bit)];
        lane.note = note;
        lane.wait = delay;
        lane.terminal = delay + close;
        if (delay < block) connect(lane,true);
    }
    void advance() {
        for (auto& lane : lanes) {
            lane.terminal = std::max(0,lane.terminal-block);
            if (lane.wait >= block && (lane.wait -= block) < block) connect(lane,true);
        }
    }
    int firstContact() const {
        int first = block;
        for (const auto& lane : lanes)
            if (lane.connected) first = std::min(first,lane.terminal);
        return first;
    }
    float transfer(int w) const {
        return loads[w] <= 1 ? 1.f : 1.f/(1.f+.048f*(loads[w]-1));
    }
};
} // namespace b3
