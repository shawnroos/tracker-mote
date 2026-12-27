#pragma once
#include "controls.h"
#include "psyn/psyn_plugin.h"
#include <initializer_list>

namespace bow {
// Write directly to CE's builder. No temporary Patch, layout copies, handler
// table or formatter closures. This also works during null-patch re-priming.
struct Page {
    const char* name;
    const char* shortName;
    PsynLayoutElement rows[30]{};
    int count = 0;

    constexpr Page(const char* label, std::initializer_list<Control> fields, const char* tile = nullptr)
        : name(label), shortName(tile ? tile : label) {
        for (Control field : fields) {
            rows[count++] = {1, 0, static_cast<int16_t>(field)};
            const int depth = depthId(field);
            if (depth >= 0) for (int i = 0; i < sources; ++i)
                rows[count++] = {1, 0, static_cast<int16_t>(depth+i)};
        }
    }
};

constexpr Page pages[] = {
    {"Bow", {Pressure, Speed, Position, Rosin}},
    {"Stroke", {Attack, Release, Vibrato, Rate, Pitch}, "Strk"},
    {"Voice", {Size, Body, Damping, Volume}, "V"},
    {"Player", {Model, String, Bowing, Sympathy, Variation}, "Plr"},
    {"FX", {Width, Chorus, Tape, Tremolo}},
    {"Motion", {Division, Pump, Comp, Wear, Rotor}},
    {"Strings", {Stiffness, Flex, Tilt, Finger, Point}, "Str"},
    {"Env 1 / Env 2", {Env1Wave, Env1Loop, Env1Attack, Env1Decay, Env1Sustain, Env1Release, Env1Time, Env1Rate,
              Env2Wave, Env2Loop, Env2Attack, Env2Decay, Env2Sustain, Env2Release, Env2Time, Env2Rate}, "Env"},
    {"Lfo 1 / Lfo 2", {Lfo1Retrig, Lfo1Wave, Lfo1Rate, Lfo1Hz, Lfo1Polarity,
                       Lfo2Retrig, Lfo2Wave, Lfo2Rate, Lfo2Hz, Lfo2Polarity}, "Lfo"}
};

constexpr PsynMacroDesc macros[] = {
    {"Grip",    true,  3, 0, {{Pressure,0,.32f}, {Rosin,0,.36f}, {Tape,0,.80f}}},
    {"Swell",   true,  3, 0, {{Speed,0,.79f}, {Volume,0,.39f}, {Damping,0,-.24f}}},
    {"Bridge",  true,  3, 0, {{Position,0,-.32f}, {Damping,0,-.34f}, {Rosin,0,.12f}}},
    {"Spread",  false, 2, 0, {{Width,0,.82f}, {Chorus,0,.75f}}},
    {"Vibrato", false, 3, 0, {{Vibrato,0,.60f}, {Rate,0,.17f}, {Tremolo,0,.18f}}},
    {"Wood",    true,  3, 0, {{Size,0,.26f}, {Body,0,.32f}, {Sympathy,0,.74f}}}
};

// Patch::Metadata::Param stores bounds in half precision on ARM. Preserve
// the published limits (notably Release and Point) for boundary-value saves.
// Defaults and DSP values stay float32.
inline float patchBound(float value) {
    const __fp16 stored = value;
    return stored;
}

inline void describe(const PsynHostApi& host, void* builder) {
    host.meta_set_info(builder, 2, false, false, 4);
    host.meta_set_param_count(builder, Count);
    for (int i = 0; i < Count; ++i) {
        const auto& p = controls[i];
        const bool exponential = p.format == Format::Time || p.format == Format::Hz;
        const PsynParamDesc desc{p.name, p.initial, patchBound(p.min), patchBound(p.max), 1, exponential, 0,
                                 p.format >= Format::Instrument, p.cc, 0, 0};
        host.meta_set_param(builder, i, &desc);
    }
    for (const auto& page : pages)
        host.meta_add_flat_section(builder, page.name, page.shortName, page.rows, page.count);
    for (const auto& page : pages) {
        int id = host.meta_add_33_section(builder, page.name, page.shortName, nullptr, 0);
        host.meta_add_33_subsection(builder, id, page.name, page.rows, page.count);
    }
    int index = 0;
    for (const auto& macro : macros) host.meta_set_default_macro(builder, index++, &macro);
}

// Match the SDK's decimal rounding without allocating a std::string or
// pulling printf into the image. Inputs are bounded by the patch schema.
inline const char* decimal(char (&buf)[24], float value, int places, const char* unit) {
    char* out = buf + sizeof(buf);
    *--out = 0;
    const char* end = unit;
    while (*end) ++end;
    while (end != unit) *--out = *--end;
    const int scale = places == 2 ? 100 : places == 1 ? 10 : 1;
    int n = static_cast<int>(static_cast<double>(skan::Abs(value)) * scale + .5);
    for (int i = 0; i < places; ++i, n /= 10) *--out = '0' + n % 10;
    if (places) *--out = '.';
    do { *--out = '0' + n % 10; } while ((n /= 10));
    if (value < 0) *--out = '-';
    return out;
}

inline const char* label(const Spec& spec, float v, char (&buf)[24]) {
    constexpr const char* divisions[] = {"1/4", "1/8", "1/16", "1/8.", "1/8T"};
    v = skan::IsFinite(v) ? Clamp(v, spec.min, spec.max) : spec.initial;
    const int n = static_cast<int>(v + .5f);
    switch (spec.format) {
    case Format::Instrument: return instruments[n-1];
    case Format::String: return strings[n];
    case Format::Bowing: return strokes[n];
    case Format::Division: return divisions[n-1];
    case Format::EnvWave: return waveNames[n];
    case Format::LfoWave: return waveNames[n+3];
    case Format::Loop: return n ? "On" : "Off";
    case Format::Retrig: return n ? "Note" : "Free";
    case Format::Polarity: return n ? "Bi" : "Uni";
    case Format::Cycle: return cycles[n].label;
    case Format::Pitch: return decimal(buf, v, 2, " st");
    case Format::Time: return v < 1 ? decimal(buf, v*1000, 0, " ms") : decimal(buf, v, 2, " s");
    case Format::VibratoHz: return decimal(buf, v, v < 10 ? 2 : 1, " Hz");
    case Format::Hz: return decimal(buf, v, 2, " Hz");
    case Format::Percent: return decimal(buf, v*100, 0, " %");
    }
    return "";
}

inline int format(const void*, int id, float value, char* out, int capacity) {
    if (!out || capacity <= 0) return 0;
    char buf[24];
    const char* text = id >= 0 && id < Count ? label(controls[id], value, buf) : "";
    int n = 0;
    while (n < capacity-1 && text[n]) { out[n] = text[n]; ++n; }
    out[n] = 0;
    return n;
}
} // namespace bow
