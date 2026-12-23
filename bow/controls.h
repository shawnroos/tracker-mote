#pragma once
#include "instrument.h"
#include <array>

namespace bow {
enum Control {
#define PARAM(id, key, ...) key = id,
#define ROUTE PARAM
#include "controls.def"
#undef ROUTE
#undef PARAM
    Matrix = 58
};

constexpr int destinationCount = 17;
constexpr int sources = 4;
constexpr int Count = Matrix + sources * destinationCount;
static_assert(Count < 127); // Reserve the final slot for CE Voice Sleep.

constexpr const char* waveNames[] = {
    "ADSR", "AD", "AR", "Sine", "Triangle", "Saw Up", "Saw Down", "Square", "Sample & Hold"
};
struct Cycle { const char* label; float steps; };
constexpr Cycle cycles[] = {
    {"Free", 0}, {"512 steps",512}, {"384 steps",384}, {"256 steps",256}, {"192 steps",192},
    {"128 steps",128}, {"96 steps",96}, {"64 steps",64}, {"48 steps",48}, {"32 steps",32},
    {"24 steps",24}, {"16 steps",16}, {"12 steps",12}, {"8 steps",8}, {"6 steps",6},
    {"4 steps",4}, {"3 steps",3}, {"2 steps",2}, {"3/2 step",1.5f}, {"1 step",1},
    {"3/4 step",.75f}, {"1/2 step",.5f}
};
constexpr float lastRate = sizeof(cycles)/sizeof(Cycle) - 1;

enum class Format { Percent, Time, Pitch, Hz, VibratoHz, Instrument, String, Bowing,
                    Division, EnvWave, LfoWave, Loop, Retrig, Polarity, Cycle };

struct Spec {
    const char* name;
    float initial, min, max;
    Format format;
    unsigned char cc;
    int route = -1;
};

constexpr auto controls = [] {
    std::array<Spec, Count> table{};
#define PARAM(id, key, label, value, lo, hi, fmt, cc) \
    table[id] = {label, value, lo, hi, Format::fmt, cc};
#define ROUTE(id, key, label, value, lo, hi, fmt, cc, slot) \
    PARAM(id, key, label, value, lo, hi, fmt, cc) \
    table[id].route = slot; \
    table[Matrix + sources * slot + 0] = {"Env 1 > " label, 0, -1, 1, Format::Percent, 255}; \
    table[Matrix + sources * slot + 1] = {"Env 2 > " label, 0, -1, 1, Format::Percent, 255}; \
    table[Matrix + sources * slot + 2] = {"LFO 1 > " label, 0, -1, 1, Format::Percent, 255}; \
    table[Matrix + sources * slot + 3] = {"LFO 2 > " label, 0, -1, 1, Format::Percent, 255};
#include "controls.def"
#undef ROUTE
#undef PARAM
    return table;
}();

static_assert([] {
    for (auto& spec : controls)
        if (!spec.name || spec.initial < spec.min || spec.initial > spec.max) return false;
    return true;
}(), "Missing or duplicate patch ID / matrix slot");

constexpr auto destinations = [] {
    std::array<Control, destinationCount> ids{};
    for (int i = 0; i < Matrix; ++i)
        if (controls[i].route >= 0) ids[controls[i].route] = static_cast<Control>(i);
    return ids;
}();

constexpr int depthId(int id) {
    const int slot = controls[id].route;
    return slot < 0 ? -1 : Matrix + sources * slot;
}
} // namespace bow
