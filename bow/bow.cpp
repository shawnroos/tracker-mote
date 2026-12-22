// Tracker CE bridge for BOW. All voice state lives in the host voice arena.
#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "engine.h"

namespace polysynth {
enum class BowId : int { First = 0, Last = bow::Count - 1 };

class BowVoice : public sdk::CustomSynthVoice<BowVoice, BowId> {
public:
    explicit BowVoice(int index = 0) : engine(index) { playMode = PlayMode::kLegato; }

    bool isActive() final { return engine.active(); }
    void reset() final {
        engine.reset();
        heldNotes.clear();
        lastNote = std::nullopt;
        pitchBendSemitones = 0;
        graph.fill(0);
    }
    void onNoteOn(const InstrumentVoiceContext&, note_t note, float velocity, bool legato) final {
        engine.start(note, velocity, legato);
    }
    void onNoteOff(const InstrumentVoiceContext&, note_t) final { engine.stop(); }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        static_assert(sdk::kSampleRate == bow::rate);
        engine.render(out[0].data(), out[1].data(), kAudioBufferSize, pitchBendSemitones, ctx.tempo);
        for (size_t i = 0; i < graph.size(); ++i) graph[i] = .5f * (out[0][i] + out[1][i]);
    }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        renderVoiceAudio(ctx, out);
    }
    void renderGraph(std::span<float> points) final {
        for (size_t i = 0; i < points.size(); ++i)
            points[i] = graph[(i * graph.size()) / points.size()];
    }

    static void createMetadata(const Patch&, Patch::Metadata& meta) {
        using namespace bow;
        using Element = sdk::EditorElement;
        static_assert(enumutil::EnumMax<BowId>::value + 1 == Count);
        if (paramHandlers.empty()) {
            paramHandlers.resize(Count);
            bind(std::make_index_sequence<Count>{});
        }
        meta.outputChannels = Patch::Metadata::OutputChannels::kStereo;
        meta.maxVoices = 4;
        meta.params.resize(Count);
        for (int i = 0; i < Count; ++i) {
            auto& p = meta.params[i];
            p.displayName = controls[i].name;
            p.defaultValue = controls[i].initial;
            p.minValue = controls[i].min;
            p.maxValue = controls[i].max;
            if (i < Model) p.midiCC = 20 + i;
            else if (i < Width) p.midiCC = 80 + i - Model;
            else if (i < Division) p.midiCC = 85 + i - Width;
            else if (i < Lfo1Retrig) p.midiCC = 14 + i - Division;
            else if (i >= Pitch && i < Matrix) p.midiCC = 90 + i - Pitch;
            if (i == Model || i == String || i == Bowing || i == Division ||
                (i >= Lfo1Retrig && i < Env1Wave && i != Lfo1Hz && i != Lfo2Hz) ||
                i == Env1Wave || i == Env2Wave || i == Env1Loop || i == Env2Loop ||
                i == Env1Rate || i == Env2Rate) {
                p.isEnum = true;
                p.valueFormatter = [i](const Patch&, float value) -> std::string {
                    const auto& spec = controls[i];
                    const float bounded = skan::IsFinite(value) ? Clamp(value, spec.min, spec.max) : spec.initial;
                    const int n = static_cast<int>(bounded + .5f);
                    if (i == Model) return instruments[n - 1];
                    if (i == String) return strings[n];
                    if (i == Division) {
                        constexpr const char* labels[] = {"1/4", "1/8", "1/16", "1/8.", "1/8T"};
                        return labels[n - 1];
                    }
                    if (i == Bowing) return strokes[n];
                    if (i == Env1Wave || i == Env2Wave) return waveNames[n];
                    if (i == Lfo1Wave || i == Lfo2Wave) return waveNames[n + 3];
                    if (i == Env1Loop || i == Env2Loop) return n ? "On" : "Off";
                    if (i == Lfo1Retrig || i == Lfo2Retrig) return n ? "Note" : "Free";
                    if (i == Lfo1Polarity || i == Lfo2Polarity) return n ? "Bi" : "Uni";
                    return cycles[n].label;
                };
            } else if (i == Pitch) {
                p.valueFormatter = [](const Patch&, float v) { return fmt::format("{:.2f} st", v); };
            } else if (i == Attack || i == Release || (i >= Env1Wave && i < Pitch &&
                       i != Env1Sustain && i != Env2Sustain)) {
                p.editCurve = sdk::Param::Curve::kExponential;
                p.valueFormatter = [](const Patch&, float v) {
                    return v < 1 ? fmt::format("{:.0f} ms", 1000 * v) : fmt::format("{:.2f} s", v);
                };
            } else if (i == Lfo1Hz || i == Lfo2Hz) {
                p.editCurve = sdk::Param::Curve::kExponential;
                p.valueFormatter = [](const Patch&, float v) { return fmt::format("{:.2f} Hz", v); };
            } else if (i == Rate) {
                p.valueFormatter = sdk::createFrequencyFormatter();
            } else {
                p.valueFormatter = sdk::createPercentFormatter();
            }
        }
        auto page = [&](const char* name, int first, int count = 4) {
            std::vector<Element> rows;
            auto add = [&](int i) {
                rows.push_back({.type = Element::Type::kParam, .id = i});
                const int depth = depthId(i);
                if (depth >= 0) for (int s = 0; s < sources; ++s)
                    rows.push_back({.type = Element::Type::kParam, .id = depth + s});
            };
            for (int i = first; i < first + count; ++i) add(i);
            if (first == Model) add(Variation);
            if (first == Attack) add(Pitch);
            // Avoid CE's numbered LFO icon, since this tile holds both sources.
            const char* shortName = first == Lfo1Retrig ? "LFOs" : name;
            meta.layoutFlat.sections.push_back({.name = name, .shortName = shortName, .elements = rows});
            meta.layout33.sections.push_back({.name = name, .shortName = shortName,
                .subsections = {{.name = name, .elements = rows}}});
        };
        page("Bow", Pressure);
        page("Stroke", Attack);
        page("Voice", Size);
        page("Player", Model);
        page("FX", Width);
        page("Motion", Division, 5);
        page("Strings", Stiffness, 5);
        page("ENVs", Env1Wave, 16);
        page("Low frequency", Lfo1Retrig, 10);
        meta.layout23 = meta.layoutFlat;
        meta.initDefaultMacros = [](auto& m) {
            // CE scales bipolar amounts by ±1/2 the destination range.
            m[0] = {.displayName = "Grip", .modifiers = {{Pressure, .32f}, {Rosin, .36f}, {Tape, .80f}}, .bipolar = true};
            m[1] = {.displayName = "Swell", .modifiers = {{Speed, .79f}, {Volume, .39f}, {Damping, -.24f}}, .bipolar = true};
            m[2] = {.displayName = "Bridge", .modifiers = {{Position, -.32f}, {Damping, -.34f}, {Rosin, .12f}}, .bipolar = true};
            m[3] = {.displayName = "Spread", .modifiers = {{Width, .82f}, {Chorus, .75f}}};
            m[4] = {.displayName = "Vibrato", .modifiers = {{Vibrato, .60f}, {Rate, .17f}, {Tremolo, .18f}}};
            m[5] = {.displayName = "Wood", .modifiers = {{Size, .26f}, {Body, .32f}, {Sympathy, .74f}}, .bipolar = true};
        };
    }
private:
    template<size_t... I> static void bind(std::index_sequence<I...>) {
        ((paramHandlers[I] = [](BowVoice& voice, Patch::optional_paramvalue_t value) {
            voice.engine.set(I, *value);
        }), ...);
    }
    bow::Engine engine;
    std::array<float, kAudioBufferSize> graph{};
};
} // namespace polysynth

PSYN_REGISTER_CPP_VOICE(polysynth::BowVoice)
