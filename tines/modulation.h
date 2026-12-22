#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iterator>

namespace tines {
constexpr int block = 128, rate = 44100;
enum Id : int {
    Felt, Dynamics, Knock, Bell, Bar, Split, Decay, Release,
    Distance, Offset, Drive, Tone, Tremolo, Speed, Spread, Volume,
    FeltGrip, Return, Cabinet, Preamp,
    Chop, LampDrive, Chorus, ChorusSpeed, Depth, Delay, Dirt,
    Tape, Wear, Compression, Attack, Recovery, Human,
    EnvTone, EnvTime, LfoRate, LfoPitch, LfoTone, Tines,
    Env1Shape, Env1Loop, Env1Attack, Env1Decay, Env1Sustain, Env1Release,
    Env2Shape, Env2Loop, Env2Attack, Env2Decay, Env2Sustain, Env2Release,
    Lfo1Wave, Lfo1Rate, Lfo1Sync, Lfo1Polarity, Lfo1Retrig,
    Lfo2Wave, Lfo2Rate, Lfo2Sync, Lfo2Polarity, Lfo2Retrig,
    PitchRange, MatrixStart, MatrixEnd = MatrixStart + 4 * 9 - 1
};
enum class Target { Tines, Bell, Decay, Proximity, Offset, Drive, Treble, Pitch, Level, Count };
constexpr int sourceCount = 4;
constexpr int targets = static_cast<int>(Target::Count);
constexpr int routeId(Target t, int source) {
    return MatrixStart + sourceCount * static_cast<int>(t) + source;
}

struct Spec {
    const char* name;
    float initial, low = 0, high = 1;
    const char* const* choices = nullptr;
};
template<size_t N>
constexpr Spec choice(const char* name, const char* const (&labels)[N], int initial = 0) {
    return {name, float(initial), 0.f, float(N-1), labels};
}
constexpr const char* shapes[] = {"ADSR", "AD", "AR"};
constexpr const char* toggles[] = {"Off", "On"};
constexpr const char* waves[] = {"Sine", "Triangle", "Saw up", "Saw down", "Square", "S&H"};
constexpr const char* syncLabels[] = {"Free", "32 steps", "16 steps", "8 steps", "6 steps",
                                    "4 steps", "3 steps", "2 steps", "1 step", "1/2 step"};
constexpr float steps[] = {0, 32, 16, 8, 6, 4, 3, 2, 1, .5f};
constexpr const char* polarities[] = {"Bipolar", "Unipolar"};
constexpr const char* resets[] = {"Note", "Free"};
constexpr const char* spans[] = {"25 ct", "2 st", "12 st", "24 st"};
constexpr float pitchRanges[] = {.25f, 2.f, 12.f, 24.f};
static_assert(std::size(steps) == std::size(syncLabels) && std::size(spans) == std::size(pitchRanges));

constexpr Spec specs[] = {
    {"Hardness", .48f}, {"Dynamics", .79f}, {"Key knock", .07f}, {"Bell", .54f},
    {"Tone bar", .42f}, {"Beat", .28f}, {"Decay", .56f}, {"Release", .33f},
    {"Proximity", .48f}, {"Offset", .47f}, {"Drive", .21f}, {"Treble", .63f},
    {"Tremolo", 0.f}, {"Speed", .42f}, {"Stereo", .87f}, {"Volume", .72f},
    {"Damper grip", .56f}, {"Key return", .08f}, {"Suitcase", 0.f}, {"Preamp", .35f},
    {"Chop", .63f}, {"Lamp grit", .51f}, {"Chorus", 0.f}, {"Rate", .43f},
    {"Depth", .55f}, {"Delay", .39f}, {"Dirt", .6f},
    {"Tape drive", 0.f}, {"Wear", .45f}, {"Squeeze", 0.f},
    {"Attack", .28f}, {"Recovery", .38f}, {"Human", 0.f},
    {"Env > tone", .5f}, {"Env decay", .32f}, {"LFO rate", .29f},
    {"LFO > pitch", 0.f}, {"LFO > tone", 0.f}, {"Tines", .5f},
    choice("Env 1 Shape", shapes, 1), choice("Env 1 Loop", toggles),
    {"Env 1 Attack", 0.f}, {"Env 1 Decay", .22f}, {"Env 1 Sustain", .45f}, {"Env 1 Release", .17f},
    choice("Env 2 Shape", shapes), choice("Env 2 Loop", toggles),
    {"Env 2 Attack", .27f}, {"Env 2 Decay", .42f}, {"Env 2 Sustain", .6f}, {"Env 2 Release", .22f},
    choice("LFO 1 Wave", waves), {"LFO 1 Rate", .35f}, choice("LFO 1 Sync", syncLabels),
    choice("LFO 1 Polarity", polarities), choice("LFO 1 Retrig", resets),
    choice("LFO 2 Wave", waves, 1), {"LFO 2 Rate", .18f}, choice("LFO 2 Sync", syncLabels),
    choice("LFO 2 Polarity", polarities), choice("LFO 2 Retrig", resets),
    choice("Pitch range", spans),
#define TINES_SENDS(dest) \
    {"Env 1 > " dest, 0, -1, 1}, {"Env 2 > " dest, 0, -1, 1}, \
    {"LFO 1 > " dest, 0, -1, 1}, {"LFO 2 > " dest, 0, -1, 1}
    TINES_SENDS("Tines"), TINES_SENDS("Bell"), TINES_SENDS("Decay"),
    TINES_SENDS("Proximity"), TINES_SENDS("Offset"), TINES_SENDS("Drive"),
    TINES_SENDS("Treble"), TINES_SENDS("Pitch"), TINES_SENDS("Level")
#undef TINES_SENDS
};
constexpr int count = sizeof(specs) / sizeof(specs[0]);

inline float envMs(float x) { return 25.f + 1975.f*x*x; }
inline float lfoHz(float x) { return .1f + 7.9f*x*x; }
inline float cents(float x) { return 20.f*x; }

inline float sine(float phase) {
#ifdef TINES_CE
    return polysynth::sdk::fastSine(phase);
#else
    return std::sin(6.28318530718f * phase);
#endif
}
inline float octaves(float x) {
#ifdef TINES_CE
    return polysynth::sdk::fastPow2(x);
#else
    return std::exp2(x);
#endif
}

static_assert(count == MatrixEnd + 1 && count == MatrixStart + targets * sourceCount && count < 128);
using Parameters = std::array<float, count>;
constexpr float frameSeconds = float(block) / rate;
inline float contourTime(float knob) { return .003f + 4.f * knob * knob; }
inline float freeHz(float knob) { return .05f + 12.f * knob * knob; }

// Each contour runs at CE block rate. On key-up take the current value into
// release, except for an unlooped AD, which always completes its stroke.
struct Contour {
    enum Stage { Rise, Fall, Hold, Tail, Done } stage = Rise;
    float value = 0, start = 0, fraction = 0;

    void begin(Stage next) {
        stage = next;
        start = value;
        fraction = 0;
    }
    float tick(const float* settings, bool held) {
        auto [shape, loop, attack, decay, sustain, release] =
            std::array<float, 6>{settings[0], settings[1], settings[2], settings[3], settings[4], settings[5]};
        if (!held && (loop || shape != 1) && stage != Tail && stage != Done) begin(Tail);
        if (stage == Done) return 0;
        if (stage == Hold) {
            if (loop || shape == 1) begin(Tail);
            else return value = shape == 2 ? 1.f : sustain;
        }
        float target = stage == Rise ? 1.f : stage == Fall && shape == 0 ? sustain : 0.f;
        float time = stage == Rise ? attack : stage == Fall ? decay : release;
        fraction = std::min(1.f, fraction + frameSeconds / contourTime(time));
        value = start + fraction * (target - start);
        if (fraction >= 1.f) {
            value = target;
            bool cycle = loop && held;
            if (stage == Rise) begin(shape != 2 ? Fall : cycle ? Tail : Hold);
            else if (stage == Fall && shape == 0) begin(cycle ? Tail : Hold);
            else begin(cycle ? Rise : Done);
        }
        return value;
    }
};

struct Oscillator {
    float position = 0;
    uint32_t random = 1;

    float tick(const float* settings, float bpm) {
        int sync = int(settings[2]);
        float hz = sync ? bpm / (15.f * steps[sync]) : freeHz(settings[1]);
        float wave;
        switch (int(settings[0])) {
            case 1: wave = 1.f - 4.f * std::abs(position - .5f); break;
            case 2: wave = 2.f * position - 1.f; break;
            case 3: wave = 1.f - 2.f * position; break;
            case 4: wave = position < .5f ? 1.f : -1.f; break;
            case 5: wave = float(random >> 8) / 8388608.f - 1.f; break;
            default: wave = sine(position);
        }
        position += hz * frameSeconds;
        if (position >= 1.f) {
            position -= 1.f;
            random = 1664525u * random + 1013904223u;
        }
        return settings[3] ? .5f * (1.f + wave) : wave;
    }
};

struct Modulation {
    Contour env[2];
    Oscillator lfo[2];

    void strike(const Parameters& p, int note) {
        env[0] = env[1] = {};
        for (int i = 0; i < 2; ++i) {
            if (p[i ? Lfo2Retrig : Lfo1Retrig] == 0)
                lfo[i] = {0.f, 2654435761u * uint32_t(note + 1 + 131*i)};
        }
    }

    using Frame = std::array<float, targets>;
    Frame tick(const Parameters& p, float bpm, bool held, bool routed) {
        const float source[] = {env[0].tick(&p[Env1Shape], held), env[1].tick(&p[Env2Shape], held),
                                lfo[0].tick(&p[Lfo1Wave], bpm), lfo[1].tick(&p[Lfo2Wave], bpm)};
        // Keep sources moving for mid-note sends, but skip the idle matrix.
        Frame sum{};
        if (!routed) return sum;
        for (int d = 0; d < targets; ++d)
            for (int s = 0; s < sourceCount; ++s)
                sum[d] += p[MatrixStart + d * sourceCount + s] * source[s];
        return sum;
    }
};

// Discontinuous shapes and live route edits move the pickup over a block,
// never teleport it between successive samples.
struct Ramp {
    float value, step;
    Ramp(float& last, float target, bool first)
        : value(first ? target : last), step((target - value) / block) { last = target; }
    float next() {
        float out = value;
        value += step;
        return out;
    }
};
} // namespace tines
