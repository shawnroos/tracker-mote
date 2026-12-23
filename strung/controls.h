#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace strung {

enum class Source { Off, Velocity, Key, Pluck, Lfo, Drift, Random };
constexpr const char* sources[] = {"Off", "Velocity", "Key", "Pluck env", "Sine LFO", "Drift", "Random"};

// The first seven choices are saved by the original performance route.
// Each destination also owns four consecutive signed depth parameters.
enum class Destination {
    Sawari, Press, Decay, Yuri, Level, Vibration, Damping, BeatRate,
    MutePoint, Brightness, Trigger, Tail, Position, Hardness, StringSize, PickNoise, Count
};
constexpr const char* destinations[] = {
    "Sawari", "Press", "Decay", "Yuri", "Level", "Vibration", "Damping", "Beat rate",
    "Mute point", "Brightness", "Trigger", "Tail", "Position", "Hardness", "String size", "Pick noise"
};
static_assert(std::size(destinations) == int(Destination::Count));
constexpr const char* inputs[] = {"Env 1", "Env 2", "LFO 1", "LFO 2"};
constexpr const char* waves[] = {"Sine", "Triangle", "Saw up", "Saw down", "Square", "Sample & hold"};
constexpr const char* envelopes[] = {"ADSR", "AD", "AR"};
constexpr const char* switches[] = {"Off", "On"};
constexpr const char* polarity[] = {"Uni", "Bi"};
constexpr const char* retrigger[] = {"Free", "Note"};

struct Division { const char* name; float steps; };
// A block is 2.9 ms. Stop at a quarter step to keep even the short
// divisions usable for a physical re-strike at normal Tracker tempos.
constexpr Division divisions[] = {
    {"Free", 0}, {"512 steps", 512}, {"384 steps", 384}, {"256 steps", 256}, {"192 steps", 192},
    {"128 steps", 128}, {"96 steps", 96}, {"64 steps", 64}, {"48 steps", 48},
    {"32 steps", 32}, {"24 steps", 24}, {"16 steps", 16}, {"12 steps", 12},
    {"8 steps", 8}, {"6 steps", 6}, {"4 steps", 4}, {"3 steps", 3},
    {"2 steps", 2}, {"3/2 step", 1.5f}, {"1 step", 1}, {"3/4 step", .75f},
    {"1/2 step", .5f}, {"3/8 step", .375f}, {"1/3 step", 1.f/3}, {"1/4 step", .25f}
};

constexpr int rate = 44100;
constexpr int block = 128;

// Serialized Tracker IDs. Append new controls, and new model choices, at the end.
enum Id : int {
    Model, Position, Hardness, Strike, Press, Scoop, Settle, Sawari,
    Sympathy, Drift, Body, Decay, Release, Volume, Stroke, Yuri, Touch,
    StringSize, BodySize, Balance, BodyDecay, ChoirDecay, Humanize, RoomMix,
    ModSource, ModDest, ModDepth, ModRate,
    Vibration, BeatRate, Damping, MutePoint,
    AmpMode, Tail, Brightness,
    Env1Wave, Env1Loop, Env1Attack, Env1Decay, Env1Sustain, Env1Release,
    Env2Wave, Env2Loop, Env2Attack, Env2Decay, Env2Sustain, Env2Release,
    Lfo1Wave, Lfo1Rate, Lfo1Hz, Lfo1Polarity, Lfo1Retrig, Lfo1WarpX, Lfo1WarpY,
    Lfo2Wave, Lfo2Rate, Lfo2Hz, Lfo2Polarity, Lfo2Retrig, Lfo2WarpX, Lfo2WarpY,
    Matrix, Last = Matrix + std::size(destinations) * std::size(inputs) - 1
};
enum class Display {
    Percent, Depth, Semitones, Time, Sustain, Ratio, Balance, Humanize, Speed, Beat, Point, Lfo,
    Model, Stroke, Source, Destination, Amp, Env, Switch, Wave, Division, Polarity, Retrig, Warp
};
struct Spec {
    const char* name;
    float initial, lo = 0, hi = 1;
    Display display = Display::Percent;
};
constexpr Spec baseSpecs[] = {
    {"Instrument", 0, 0, 1, Display::Model}, {"Pluck position", .25f}, {"Hardness", .57f}, {"Pick noise", .33f},
    {"Finger press", 0, -4, 4, Display::Semitones}, {"Start bend", .14f, -7, 7, Display::Semitones}, {"Settle", .045f, .01f, .8f, Display::Time},
    {"Sawari", .32f}, {"Other strings", .34f}, {"Detune", .16f}, {"Body", .45f},
    {"Decay", .5f}, {"Release", .47f}, {"Volume", .78f},
    {"Stroke", 0, 0, 4, Display::Stroke}, {"Yuri", 0}, {"Touch", .72f},
    {"String size", .5f}, {"Body size", .5f, 0, 1, Display::Ratio}, {"String/body", .5f, 0, 1, Display::Balance},
    {"Body decay", .5f, 0, 1, Display::Ratio}, {"Choir decay", .5f, 0, 1, Display::Ratio},
    {"Humanize", 0, -1, 1, Display::Humanize}, {"Room", 0},
    {"Source", 0, 0, std::size(sources) - 1, Display::Source}, {"Destination", 0, 0, std::size(destinations) - 1, Display::Destination},
    {"Mod depth", .35f, -1, 1, Display::Depth}, {"Mod rate", .5f, 0, 1, Display::Speed},
    {"Vibration", .08f}, {"Beat rate", .5f, 0, 1, Display::Beat}, {"Damping", 0}, {"Mute point", .4f, 0, 1, Display::Point},
    {"Amp mode", 0, 0, 1, Display::Amp}, {"Tail", 1}, {"Brightness", 1},
    {"Env 1 Wave", 0, 0, 2, Display::Env}, {"Env 1 Loop", 0, 0, 1, Display::Switch},
    {"Env 1 Attack", .005f, 0, 5, Display::Time}, {"Env 1 Decay", .3f, .01f, 5, Display::Time},
    {"Env 1 Sustain", .8f, 0, 1, Display::Sustain}, {"Env 1 Release", .3f, .01f, 5, Display::Time},
    {"Env 2 Wave", 1, 0, 2, Display::Env}, {"Env 2 Loop", 0, 0, 1, Display::Switch},
    {"Env 2 Attack", 0, 0, 5, Display::Time}, {"Env 2 Decay", .24f, .01f, 5, Display::Time},
    {"Env 2 Sustain", .5f, 0, 1, Display::Sustain}, {"Env 2 Release", .2f, .01f, 5, Display::Time},
    {"LFO 1 Wave", 0, 0, std::size(waves)-1, Display::Wave}, {"LFO 1 Rate", 13, 0, std::size(divisions)-1, Display::Division},
    {"LFO 1 Speed", .5f, 0, 1, Display::Lfo}, {"LFO 1 Polarity", 1, 0, 1, Display::Polarity}, {"LFO 1 Retrig", 1, 0, 1, Display::Retrig},
    {"LFO 1 Warp X", 0, -7, 7, Display::Warp}, {"LFO 1 Warp Y", 0, -7, 7, Display::Warp},
    {"LFO 2 Wave", 1, 0, std::size(waves)-1, Display::Wave}, {"LFO 2 Rate", 15, 0, std::size(divisions)-1, Display::Division},
    {"LFO 2 Speed", .625f, 0, 1, Display::Lfo}, {"LFO 2 Polarity", 1, 0, 1, Display::Polarity}, {"LFO 2 Retrig", 1, 0, 1, Display::Retrig},
    {"LFO 2 Warp X", 0, -7, 7, Display::Warp}, {"LFO 2 Warp Y", 0, -7, 7, Display::Warp}
};
constexpr int count = Last + 1;
static_assert(std::size(baseSpecs) == Matrix && count < 128);
constexpr auto specs = [] {
    std::array<Spec, count> result{};
    for (int i = 0; i < Matrix; ++i) result[i] = baseSpecs[i];
    for (int i = Matrix; i < count; ++i) result[i] = {"Depth", 0, -1, 1, Display::Depth};
    return result;
}();
constexpr int depthId(Destination dest, int source) {
    return Matrix + int(dest) * int(std::size(inputs)) + source;
}
using Parameters = std::array<float, count>;

// -ffast-math can fold isfinite() away. Reject non-finite host input
// before an enum value reaches a table index or a delay length.
inline bool finiteValue(float value) {
    uint32_t bits;
    __builtin_memcpy(&bits, &value, sizeof(bits));
    return (bits & 0x7f800000u) != 0x7f800000u;
}

inline float sine(float turns) {
#ifdef STRUNG_CE
    return polysynth::sdk::fastSine(turns);
#else
    return std::sin(6.28318530718f * turns);
#endif
}
// Preserve the V10 float32 rounding boundary. Under CE fast-math a
// fully inlined polynomial can absorb the caller's gain into its result.
#ifdef STRUNG_CE
[[gnu::noinline, gnu::noclone]]
#endif
inline float controlSine(float phase) {
    return sine(phase);
}

inline float pitchRatio(float x) {
#ifdef STRUNG_CE
    return polysynth::sdk::fastPow2(x);
#else
    return std::exp2(x);
#endif
}

#ifdef STRUNG_CE
[[gnu::noinline, gnu::noclone]]
#endif
inline float octaves(float x) {
    return pitchRatio(x);
}

// Log scales put the original instrument at the centre of each dial.
inline float sizeRatio(float value) { return octaves(4.f * value - 2.f); }
inline float decayRatio(float value) { return octaves(4.f * value - 2.f); }

inline float modulationHz(float value) { return octaves(6.f * value - 2.f); }
inline float beatHz(float value) { return octaves(4.f * value - 1.f); }
inline float contactPoint(float value) { return .05f + .45f * value; }

inline float lfoHz(float value) { return octaves(8.f * value - 4.f); }
inline float unit(float v) { return std::clamp(v, 0.f, 1.f); }

} // namespace strung
