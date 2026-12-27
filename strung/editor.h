#pragma once

#include "controls.h"
#include "psyn/psyn_plugin.h"
#include <initializer_list>

namespace strung {

// CE copies names and rows during each call. Build the layout once at
// compile time, not as three nested vectors every time a patch is selected.
struct Page {
    struct Field { int id; Destination dest = Destination::Count; };
    const char* name;
    const char* tile;
    PsynLayoutElement rows[30]{};
    int size = 0;

    constexpr Page(const char* title, const char* label, std::initializer_list<Field> fields)
        : name(title), tile(label) {
        auto add = [&](int id) { rows[size++] = {1, 0, static_cast<int16_t>(id)}; };
        for (auto [id, dest] : fields) {
            if (id >= 0) add(id);
            if (dest != Destination::Count)
                for (int i = 0; i < int(std::size(inputs)); ++i) add(depthId(dest, i));
        }
    }
};

using D = Destination;
constexpr Page pages[] = {
    {"Pluck", "Plk", {{Model}, {Position, D::Position}, {Hardness, D::Hardness},
                        {Strike, D::PickNoise}, {Stroke}, {Touch}}},
    {"Pitch", "Pit", {{Press, D::Press}, {Scoop}, {Settle}, {Yuri, D::Yuri}}},
    {"Resonance", "Rng", {{Sawari, D::Sawari}, {Sympathy}, {Drift}, {Body}}},
    {"Size", "Sz", {{StringSize, D::StringSize}, {BodySize}, {Balance}}},
    {"Amplifier", "Amp", {{AmpMode}, {Tail, D::Tail}, {Brightness, D::Brightness},
                          {Volume, D::Level}, {-1, D::Trigger}, {Decay, D::Decay},
                          {Release}, {BodyDecay}, {ChoirDecay}}},
    {"Performance", "Play", {{Humanize}, {RoomMix}, {ModSource}, {ModDest}, {ModDepth}, {ModRate}}},
    {"String", "Str", {{Vibration, D::Vibration}, {BeatRate, D::BeatRate},
                          {Damping, D::Damping}, {MutePoint, D::MutePoint}}},
    {"Env 1 / Env 2", "Env", {{Env1Wave}, {Env1Loop}, {Env1Attack}, {Env1Decay}, {Env1Sustain}, {Env1Release},
                      {Env2Wave}, {Env2Loop}, {Env2Attack}, {Env2Decay}, {Env2Sustain}, {Env2Release}}},
    {"Lfo 1 / Lfo 2", "Lfo", {{Lfo1Wave}, {Lfo1Rate}, {Lfo1Hz}, {Lfo1Polarity}, {Lfo1Retrig},
                               {Lfo1WarpX}, {Lfo1WarpY}, {Lfo2Wave}, {Lfo2Rate}, {Lfo2Hz},
                               {Lfo2Polarity}, {Lfo2Retrig}, {Lfo2WarpX}, {Lfo2WarpY}}}
};
static_assert(std::size(pages) + 7 <= 16); // Leave M7 Velocity visible.

constexpr PsynMacroDesc macros[] = {
    {"Hand",     true,  2, 0, {{Position,0,1.5f}, {Hardness,0,-.35f}}},
    {"Bachi",    false, 3, 0, {{Strike,0,.67f}, {Hardness,0,.43f}, {Body,0,.25f}}},
    {"Press",    true,  1, 0, {{Press,0,.5f}}},
    {"Sawari",   false, 1, 0, {{Sawari,0,.68f}}},
    {"Humanize", true,  1, 0, {{Humanize,0,1.f}}},
    {"Sustain",  true,  2, 0, {{Decay,0,1.f}, {Release,0,.9f}}},
    {}, // CE supplies Velocity.
    {"Pressure", false, 1, 0, {{Yuri,0,.42f}}}
};

// Bounded writer for both the 24-byte editor names and CE's value buffer.
struct Text {
    char* out;
    int capacity, length = 0;
    void put(char c) {
        if (length < capacity - 1) out[length++] = c;
    }
    void append(const char* s) { while (*s) put(*s++); }
    void number(float v, bool decimals = false, bool sign = false) {
        if (v < 0) put('-');
        else if (sign) put('+');
        // The SDK rounds the scaled magnitude in double precision.
        unsigned n = unsigned(double(std::abs(v)) * (decimals ? 100 : 1) + .5);
        char digits[12];
        int i = 0;
        do {
            digits[i++] = char('0' + n % 10);
            n /= 10;
        } while (n || (decimals && i < 3));
        while (i) {
            if (decimals && i == 2) put('.');
            put(digits[--i]);
        }
    }
    int finish() { out[length] = 0; return length; }
};

inline void describe(const PsynHostApi& host, void* builder) {
    if (!builder) return;
    host.meta_set_info(builder, 2, false, false, 4);
    host.meta_set_param_count(builder, count);
    for (int i = 0; i < count; ++i) {
        const auto& p = specs[i];
        char label[24];
        if (i >= Matrix) {
            Text name{label, sizeof(label)};
            constexpr const char* marks[] = {"^1", "^2", "~1", "~2"};
            const auto source = (i - Matrix) % std::size(inputs);
            const auto dest = (i - Matrix) / std::size(inputs);
            name.append(marks[source]);
            name.append(dest == int(D::BeatRate) ? "Beat Hz" : destinations[dest]);
            name.append(" < ");
            name.append(inputs[source]);
            name.finish();
        }
        // Preserve the old SDK's half-precision bounds, not rounded defaults.
        const __fp16 lo = p.lo, hi = p.hi;
        const PsynParamDesc row{i >= Matrix ? label : p.name, p.initial, lo, hi,
                                1, 0, 0, p.display >= Display::Model, 0xff, 0, 0};
        host.meta_set_param(builder, i, &row);
    }
    for (const auto& p : pages) {
        host.meta_add_flat_section(builder, p.name, p.tile, p.rows, p.size);
        host.meta_add_33_section(builder, p.name, p.tile, p.rows, p.size);
    }
    for (int i = 0; i < int(std::size(macros)); ++i)
        if (macros[i].display_name) host.meta_set_default_macro(builder, i, &macros[i]);
}

inline int format(const PsynHostApi& host, const void* patch, int id, float v, char* out, int capacity) {
    if (!out || capacity <= 0) return 0;
    Text text{out, capacity};
    if (id < 0 || id >= count) return text.finish();
    const auto& p = specs[id];
    v = finiteValue(v) ? std::clamp(v, p.lo, p.hi) : p.initial;
    const int choice = int(v + .5f);
    auto stored = [&](int param) {
        float value;
        return patch && host.patch_get_param_value(patch, param, &value) && finiteValue(value)
            ? value : specs[param].initial;
    };
    bool inactive = false;
    if (id == Lfo1Hz || id == Lfo2Hz) inactive = stored(id - 1) >= .5f;
    if ((id >= Env1Attack && id <= Env1Release) || (id >= Env2Attack && id <= Env2Release)) {
        int wave = id < Env2Wave ? Env1Wave : Env2Wave;
        int shape = int(stored(wave) + .5f);
        inactive = (id == wave + 4 && shape != 0) || (id == wave + 3 && shape == 2) ||
                   (id == wave + 5 && shape == 1 && stored(wave + 1) < .5f);
    }
    if (inactive) text.put('(');
    switch (p.display) {
    case Display::Model: text.append(choice ? "Shamisen" : "Koto"); break;
    case Display::Stroke: {
        constexpr const char* names[] = {"Normal", "Alternate", "Upstroke", "Hammer", "Pull off"};
        text.append(names[choice]);
        break;
    }
    case Display::Source: text.append(sources[choice]); break;
    case Display::Destination: text.append(destinations[choice]); break;
    case Display::Amp:
        text.append(choice ? "Env 1" : "Pluck");
        if (!choice) {
            for (int i = 0; i < int(std::size(inputs)); ++i)
                if (stored(depthId(D::Level, i)) != 0) { text.append(" via Level"); break; }
        }
        break;
    case Display::Env: text.append(envelopes[choice]); break;
    case Display::Switch: text.append(switches[choice]); break;
    case Display::Wave: text.append(waves[choice]); break;
    case Display::Division: text.append(divisions[choice].name); break;
    case Display::Polarity: text.append(polarity[choice]); break;
    case Display::Retrig: text.append(retrigger[choice]); break;
    case Display::Warp: text.number(v, false, true); break;
    case Display::Semitones: text.number(v, true, true); text.append(" st"); break;
    case Display::Time: text.number(v * 1000); text.append(" ms"); break;
    case Display::Depth: text.number(v * 100, false, true); text.put('%'); break;
    case Display::Percent: text.number(v * 100); text.append(" %"); break;
    case Display::Sustain: text.number(v * 100); text.put('%'); break;
    case Display::Point: text.number(contactPoint(v) * 100); text.put('%'); break;
    case Display::Ratio: text.number(id == BodySize ? sizeRatio(v) : decayRatio(v), true); text.put('x'); break;
    case Display::Speed: text.number(modulationHz(v), true); text.append(" Hz"); break;
    case Display::Beat: text.number(beatHz(v), true); text.append(" Hz"); break;
    case Display::Lfo: text.number(lfoHz(v), true); text.append(" Hz"); break;
    case Display::Balance:
        if (v == 0 || v == 1) text.append(v == 0 ? "String" : "Body");
        else { text.number(100 * (1 - v)); text.put('/'); text.number(100 * v); }
        break;
    case Display::Humanize:
        if (v == 0) text.append("Tight");
        else {
            text.append(v > 0 ? "Up " : "Down ");
            text.number(100 * std::abs(v));
            text.put('%');
        }
        break;
    }
    if (inactive) text.put(')');
    return text.finish();
}
} // namespace strung
