#pragma once
#include "wheels.h"
#include <algorithm>

namespace b3 {
// CE reflects the full signed-byte range, including unnamed values.
enum Id : int { Sub, Fifth, Fundamental, Second, Third, Fourth, MajorThird, Sixth, Eighth,
          Click, Leakage, Percussion, Soft, Fast, Expression, Volume,
          Scan, Drive, CabinetMode, Speed, Width, Distance, Balance, Inertia, Tone, Reflection,
          Bloom, Release, Wow, Flutter, Wear, BarPath, BarDepth, BarMorph, Spread, Touch,
          Rate1, Shape1, Rate2, Shape2, WanderRate, ModAttack, ModDecay, PressureIn,
          Source1, Target1, Depth1,
          Source2, Target2, Depth2,
          Source3, Target3, Depth3,
          Source4, Target4, Depth4,
          Source5, Target5, Depth5,
          Source6, Target6, Depth6,
          Source7, Target7, Depth7,
          Source8, Target8, Depth8, Console };
constexpr int count = Console + 1;

enum Source { Off, LfoA, LfoB, NoteDice, ChordDice, Wander, Velocity, Pressure, Contour };
constexpr const char* sources[] = {"Off","LFO 1","LFO 2","Note Random","Chord Random",
                                   "Smooth Random","Velocity","Pressure","Envelope"};
// Negative rates are periods in quarter notes. Positive rates are Hz.
struct SpeedSpec { const char* label; float rate; };
constexpr SpeedSpec speeds[] = {
    {"0.05 Hz",.05f},{"0.1 Hz",.1f},{"0.25 Hz",.25f},{"0.5 Hz",.5f},{"1 Hz",1},
    {"2 Hz",2},{"4 Hz",4},{"6 Hz",6},{"8 Hz",8},{"12 Hz",12},
    {"4 bars",-16},{"2 bars",-8},{"1 bar",-4},{"1/2",-2},{"1/4 dot",-1.5f},
    {"1/4",-1},{"1/8 dot",-.75f},{"1/8",-.5f},{"1/8 trip", -1.f/3},{"1/16",-.25f}
};
constexpr const char* shapes[] = {"Sine","Triangle","Rise","Fall","Square"};
// A compound target adds the same normalized offset to each member.
struct Destination { const char* name; Id first, last; };
constexpr Destination destinations[] = {
    {"Drawbars",BarMorph,BarMorph},{"Humanize",Spread,Touch},{"Tape Age",Wow,Wear},
    {"Key Click",Click,Click},{"Leakage",Leakage,Leakage},{"Expression",Expression,Expression},
    {"Drive",Drive,Drive},{"Tone",Tone,Tone},{"Width",Width,Width},{"Balance",Balance,Balance},
    {"Wow",Wow,Wow},{"Flutter",Flutter,Flutter},{"Wear",Wear,Wear},{"Spread",Spread,Spread},
    {"Touch",Touch,Touch},{"Bloom",Bloom,Bloom},{"Release",Release,Release},
    {"Distance",Distance,Distance},{"Reflections",Reflection,Reflection},{"Speed",Speed,Speed}
};
constexpr bool depthParam(int id) { return id >= Source1 && id <= Depth8 && (id-Source1)%3 == 2; }

// The first stop is always the live manual. The other four are written
// in console order. Route indices are stored in native patches.
struct Route { char name[12]; char stops[4][ranks+1]; };
constexpr Route routes[] = {
    {"Soul",    {"838000000", "808600000", "888600006", "888888888"}},
    {"Classic", {"808000000", "888000000", "888800008", "888888888"}},
    {"Air",     {"008004000", "008600006", "608040307", "808808008"}},
    {"Dub",     {"808000000", "008500000", "638060000", "888640004"}},
    {"Rock",    {"888860006", "888000008", "808400000", "008000000"}},
    {"Bass",    {"800000000", "806000000", "818600000", "888500000"}},
};
constexpr int routeCount = sizeof(routes) / sizeof(routes[0]);
static_assert([] {
    for (const auto& route : routes)
        for (const auto& stop : route.stops)
            for (int i = 0; i < ranks; ++i)
                if (stop[i] < '0' || stop[i] > '8') return false;
    return true;
}());

constexpr bool discrete(int id) {
    return id < ranks || (id >= Percussion && id <= Fast) ||
           id == Scan || id == CabinetMode || id == Speed || id == BarPath ||
           (id >= Rate1 && id <= WanderRate) || (id >= Source1 && !depthParam(id));
}
struct Spec { const char* name; float maximum, initial; };
constexpr Spec specs[count] = {
    {"16'",8,8}, {"5 1/3'",8,8}, {"8'",8,8}, {"4'",8,0}, {"2 2/3'",8,0},
    {"2'",8,0}, {"1 3/5'",8,0}, {"1 1/3'",8,0}, {"1'",8,0},
    {"Key Click",1,.46f}, {"Leakage",1,.25f}, {"Harmonic",2,2},
    {"Level",1,1}, {"Decay",1,1}, {"Expression",1,1}, {"Volume",1,.84f},
    {"Scanner Mode",6,6}, {"Drive",1,.14f}, {"Cabinet Mode",2,2}, {"Speed",1,0},
    {"Stereo Width",1,.68f}, {"Mic Distance",1,.38f}, {"Horn Balance",1,.5f},
    {"Inertia",1,.5f}, {"Tone",1,.5f}, {"Reflections",1,.5f},
    // Slot 26 used to hold the host's Voice Sleep (0/1). Both mean no bloom.
    {"Bloom",3000,0}, {"Release",5000,0}, {"Wow",1,0}, {"Flutter",1,0}, {"Wear",1,0},
    {"Bar Path",routeCount-1,0}, {"Bar Depth",1,1}, {"Bar Morph",1,0},
    // Older patches have the host Voice Sleep (0/1) in slot 34.
    {"Chord Spread",48,0}, {"Touch",1,0},
    // Old slot 36 was Voice Sleep. Neither rate enables a route.
    {"LFO 1 Rate",std::size(speeds)-1,2}, {"LFO 1 Shape",std::size(shapes)-1,0},
    {"LFO 2 Rate",std::size(speeds)-1,17}, {"LFO 2 Shape",std::size(shapes)-1,1},
    {"Drift Rate",std::size(speeds)-1,3}, {"Mod Attack",5000,0},
    {"Mod Decay",8000,650}, {"Pressure In",1,0},
    {"1 Source",Contour,Off}, {"1 Target",std::size(destinations)-1,0}, {"1 Depth",1,0},
    {"2 Source",Contour,Off}, {"2 Target",std::size(destinations)-1,0}, {"2 Depth",1,0},
    {"3 Source",Contour,Off}, {"3 Target",std::size(destinations)-1,0}, {"3 Depth",1,0},
    {"4 Source",Contour,Off}, {"4 Target",std::size(destinations)-1,0}, {"4 Depth",1,0},
    {"5 Source",Contour,Off}, {"5 Target",std::size(destinations)-1,0}, {"5 Depth",1,0},
    {"6 Source",Contour,Off}, {"6 Target",std::size(destinations)-1,0}, {"6 Depth",1,0},
    {"7 Source",Contour,Off}, {"7 Target",std::size(destinations)-1,0}, {"7 Depth",1,0},
    {"8 Source",Contour,Off}, {"8 Target",std::size(destinations)-1,0}, {"8 Depth",1,0},
    {"Console",2,1}, // Older banks have a trailing 1 (Voice Sleep): Club.
};

// Preserve the first quarter of the original control travel, then
// progressively add a much wider, disordered roll.
constexpr float looseAmount(float amount) {
    float above = std::max(0.f, (amount - .25f) / .75f);
    return above * above;
}
constexpr float extraSpreadMs(float spread) {
    return 152.f * looseAmount(spread / specs[Spread].maximum);
}

struct Controls {
    float value[count]{};
    Controls() {
        for (int i = 0; i < count; ++i) value[i] = specs[i].initial;
    }
    void set(int id, float v) {
        v = std::clamp(v, depthParam(id) ? -1.f : 0.f, specs[id].maximum);
        if ((id == Bloom || id == Release || id == Spread) && v <= 1.f) v = 0;
        value[id] = discrete(id) ? int(v + .5f) : v;
    }
    float operator[](int id) const { return value[id]; }
    int borrowed() const {
        return value[Percussion] == 0 ? -1 : value[Percussion] == 1 ? Second : Third;
    }
    float gain(int rank) const {
        constexpr float levels[] = {0,.0884f,.125f,.1768f,.25f,.35355f,.5f,.7071f,1};
        if (rank == Eighth && borrowed() >= 0) return 0;
        float home = levels[int(value[rank])];
        if (!value[BarMorph] || !value[BarDepth]) return home;
        const auto& stops = routes[int(value[BarPath])].stops;
        float position = 4.f * value[BarMorph];
        int i = std::min(3, int(position));
        // Crossfade actual tap voltages, not rounded drawbar numbers.
        float a = i ? levels[stops[i-1][rank]-'0'] : home;
        float b = levels[stops[i][rank]-'0'];
        float swept = a + (position-i) * (b-a);
        return home + value[BarDepth] * (swept-home);
    }
};
} // namespace b3
