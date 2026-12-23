#pragma once

#include "score.h"

namespace cuts {

constexpr float rate = 44100;
// Same slow-to-fast order as CE's envelope and pattern LFO Speed menus.
// The short divisions are fractions of a Tracker step, NOT of a whole note.
struct Division { const char* name; float steps; };
constexpr Division clocks[] = {
    {"Free", 0}, {"128 steps", 128}, {"96 steps", 96}, {"64 steps", 64}, {"48 steps", 48},
    {"32 steps", 32}, {"24 steps", 24}, {"16 steps", 16}, {"12 steps", 12},
    {"8 steps", 8}, {"6 steps", 6}, {"4 steps", 4}, {"3 steps", 3}, {"2 steps", 2},
    {"3/2 step", 1.5f}, {"1 step", 1}, {"3/4 step", .75f}, {"1/2 step", .5f},
    {"3/8 step", .375f}, {"1/3 step", 1.f/3}, {"1/4 step", .25f}, {"3/16 step", .1875f},
    {"1/6 step", 1.f/6}, {"1/8 step", .125f}, {"1/12 step", 1.f/12}, {"1/16 step", 1.f/16},
    {"1/24 step", 1.f/24}, {"1/32 step", 1.f/32}, {"1/48 step", 1.f/48}, {"1/64 step", 1.f/64}
};
constexpr int lastClock = sizeof(clocks) / sizeof(Division) - 1;
// Append Auto after the fixed divisions to keep saved Repeat values stable.
constexpr int autoRepeat = lastClock + 2;
enum Control { Speed, Travel, Mark, Push, Space, Passes, Fade, Reverse, Clock, Volume,
               SyncM1, Exit, Feel, Start, Fine, Repeat, Vinyl, Needle, Preamp, Count };
struct Knob { const char* name; float lo, hi, initial; };
constexpr Knob knobs[Count] = {
    {"Speed", -2, 2, 0}, {"Travel", -3, 3, 0}, {"Mark", 0, 1, 0},
    {"Push", .25f, .75f, .5f}, {"Space", 0, 1, .5f}, {"Passes", 1, 4, 1},
    {"Fade", 0, 1, .32f}, {"Reverse", 0, 1, 0}, {"Clock", 0, lastClock, 0}, {"Volume", 0, 1, .8f},
    {"Sync M1", 0, 1, 0}, {"Exit", 0, 2, 0}, {"Feel", 0, 1, 0},
    {"Start", 0, 1, 0}, {"Fine", -100, 100, 0}, {"Repeat", 0, autoRepeat, autoRepeat},
    {"Vinyl", 0, 1, 0}, {"Needle", 0, 1, 0}, {"Preamp", 0, 1, 0}
};
inline float travelSeconds(float v) { return defaultTravel * skan::FastPow2(v); }

// Snap by speed ratio, not by menu index. The geometric midpoint makes
// equal percentage changes equally easy on both sides of a division.
inline int speedDivision(int base, float speed) {
    const float target = clocks[base].steps / skan::FastPow2(speed);
    for (int i = 1; i < lastClock; ++i) {
        if (target * target >= clocks[i].steps * clocks[i + 1].steps) return i;
    }
    return lastClock;
}

class Controls {
public:
    Controls() {
        for (int i = 0; i < Count; ++i) values[i] = knobs[i].initial;
    }
    void set(int i, float v) {
        const auto& p = knobs[i];
        values[i] = skan::IsFinite(v) ? skan::Clamp(v, p.lo, p.hi) : p.initial;
    }
    float operator[](int i) const { return values[i]; }
    int choice(int i) const { return int(values[i] + .5f); }

private:
    float values[Count]{};
};

} // namespace cuts
