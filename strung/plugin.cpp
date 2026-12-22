#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#define STRUNG_CE
#include "engine.h"

namespace polysynth {
using namespace strung;
static_assert(kAudioBufferSize == block && sdk::kSampleRate == rate);
static_assert(enumutil::EnumMax<Id>::value + 1 == count);

class Strung final : public sdk::CustomSynthVoice<Strung, Id> {
    strung::Voice engine;
    StringBed bed;
    static inline ChordBatch chords;
    ChordBatch::Ticket pending;
    unsigned lane;
    int pendingNote = 0;
    float pendingVelocity = 0;
    std::array<float, block> trace{};

    template<size_t... I>
    static void install(std::index_sequence<I...>) {
        ((paramHandlers[I] = [](Strung& voice, Patch::optional_paramvalue_t value) {
            voice.engine.set(I, *value);
        }), ...);
    }

public:
    explicit Strung(int index) : engine(index), lane(index) {}
    ~Strung() { pending.cancel(); }
    bool isActive() final { return pending.group || engine.active(); }
    void reset() final {
        pending.cancel();
        engine.reset();
        bed.reset();
        trace.fill(0);
        heldNotes.clear();
        lastNote = std::nullopt;
        pitchBendSemitones = 0;
    }
    void onNoteOn(const InstrumentVoiceContext&, note_t note, float velocity, bool) final {
        pending.cancel();
        if (engine.humanized() && getPatch()) {
            // The SDK gives each voice its own proxy for the same host patch.
            auto* proxy = static_cast<psyn_bridge::PsynPatchProxy*>(getPatch());
            pending = chords.join(proxy->getHostPatch(), lane, note);
            pendingNote = note;
            pendingVelocity = velocity;
        }
        if (!pending.group) engine.pluck(note, velocity);
    }
    void onNoteOff(const InstrumentVoiceContext&, note_t) final {
        pending.cancel();
        engine.release();
    }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        if (pending.group) engine.pluck(pendingNote, pendingVelocity, pending.take());
        engine.render(out[0].data(), out[1].data(), pitchBendSemitones, ctx.tempo);
        // The second bus is mechanical drive until post-processing.
        std::copy_n(out[0].data(), block, trace.data());
    }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        renderVoiceAudio(ctx, out);
    }
    void renderPostProcessAudio(const InstrumentVoiceContext&, AudioBufferStereoRef out) final {
        engine.resonate(bed, out[0].data(), out[1].data());
    }
    void renderGraph(std::span<float> points) final {
        for (size_t i = 0; i < points.size(); ++i) points[i] = trace[i * block / points.size()];
    }

    static void createMetadata(const Patch&, Patch::Metadata& meta) {
        if (paramHandlers.empty()) {
            paramHandlers.resize(count);
            install(std::make_index_sequence<count>{});
        }
        meta.params.resize(count);
        for (int i = 0; i < count; ++i) {
            auto& row = meta.params[i];
            row.displayName = specs[i].name;
            row.minValue = specs[i].lo;
            row.maxValue = specs[i].hi;
            row.defaultValue = specs[i].initial;
            auto choices = [&](const char* const* labels) {
                row.isEnum = true;
                row.valueFormatter = [labels, i](const Patch&, float v) -> std::string {
                    return labels[int(std::clamp(v, 0.f, specs[i].hi) + .5f)];
                };
            };
            if (i >= Matrix) {
                row.displayName = std::string(inputs[(i - Matrix) % 4]) + " > " + destinations[(i - Matrix) / 4];
                row.valueFormatter = [](const Patch&, float v) { return fmt::format("{:+.0f}%", 100.f * v); };
            } else if (i == AmpMode) {
                row.isEnum = true;
                row.valueFormatter = [](const Patch& patch, float v) -> std::string {
                    if (v >= .5f) return "Follow Env 1";
                    for (int source = 0; source < 4; ++source)
                        if (patch.getParamValue(depthId(Destination::Level, source)).value_or(0) != 0)
                            return "Pluck via Level";
                    return "Pluck";
                };
            } else if (i == Env1Wave || i == Env2Wave) {
                choices(envelopes);
            } else if (i == Env1Loop || i == Env2Loop) {
                choices(switches);
            } else if (i == Lfo1Wave || i == Lfo2Wave) {
                choices(waves);
            } else if (i == Lfo1Rate || i == Lfo2Rate) {
                row.isEnum = true;
                row.valueFormatter = [](const Patch&, float v) -> std::string {
                    return divisions[std::clamp(int(v + .5f), 0, int(std::size(divisions)) - 1)].name;
                };
            } else if (i == Lfo1Polarity || i == Lfo2Polarity) {
                choices(polarity);
            } else if (i == Lfo1Retrig || i == Lfo2Retrig) {
                choices(retrigger);
            } else if (i == Lfo1Hz || i == Lfo2Hz) {
                row.valueFormatter = [i](const Patch& patch, float v) {
                    auto text = fmt::format("{:.2f} Hz", lfoHz(v));
                    int clock = i == Lfo1Hz ? Lfo1Rate : Lfo2Rate;
                    return patch.getParamValue(clock).value_or(specs[clock].initial) >= .5f ? "(" + text + ")" : text;
                };
            } else if (i == Lfo1WarpX || i == Lfo1WarpY || i == Lfo2WarpX || i == Lfo2WarpY) {
                row.isEnum = true;
                row.valueFormatter = [](const Patch&, float v) { return fmt::format("{:+.0f}", v); };
            } else if (i == Model) {
                row.isEnum = true;
                row.valueFormatter = [](const Patch&, float v) -> std::string {
                    return v < .5f ? "Koto" : "Shamisen";
                };
            } else if (i == Stroke) {
                row.isEnum = true;
                row.valueFormatter = [](const Patch&, float v) -> std::string {
                    constexpr const char* names[] = {"Normal", "Alternate", "Upstroke", "Hammer", "Pull off"};
                    return names[std::clamp(int(v + .5f), 0, 4)];
                };
            } else if (i == BodySize || i == BodyDecay || i == ChoirDecay) {
                row.valueFormatter = [i](const Patch&, float v) {
                    return fmt::format("{:.2f}x", i == BodySize ? sizeRatio(v) : decayRatio(v));
                };
            } else if (i == Balance) {
                row.valueFormatter = [](const Patch&, float v) -> std::string {
                    if (v == 0) return "String";
                    if (v == 1) return "Body";
                    return fmt::format("{:.0f}/{:.0f}", 100 * (1 - v), 100 * v);
                };
            } else if (i == ModSource || i == ModDest) {
                choices(i == ModSource ? sources : destinations);
            } else if (i == ModDepth) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:+.0f}%", 100.f * v);
                };
            } else if (i == ModRate) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:.2f} Hz", modulationHz(v));
                };
            } else if (i == BeatRate) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:.2f} Hz", beatHz(v));
                };
            } else if (i == MutePoint) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:.0f}%", 100.f * contactPoint(v));
                };
            } else if (i == Humanize) {
                row.valueFormatter = [](const Patch&, float v) -> std::string {
                    if (v == 0) return "Tight";
                    return fmt::format("{} {:.0f}%", v > 0 ? "Up" : "Down", 100.f * std::abs(v));
                };
            } else if (i == Press || i == Scoop) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:+.2f} st", v);
                };
            } else if ((i >= Env1Attack && i <= Env1Release) || (i >= Env2Attack && i <= Env2Release)) {
                row.valueFormatter = [i](const Patch& patch, float v) {
                    int wave = i < Env2Wave ? Env1Wave : Env2Wave;
                    int shape = int(patch.getParamValue(wave).value_or(specs[wave].initial) + .5f);
                    bool loop = patch.getParamValue(wave + 1).value_or(0) >= .5f;
                    bool sustain = i == Env1Sustain || i == Env2Sustain;
                    bool inactive = (sustain && shape != 0) ||
                        ((i == Env1Decay || i == Env2Decay) && shape == 2) ||
                        ((i == Env1Release || i == Env2Release) && shape == 1 && !loop);
                    auto text = sustain ? fmt::format("{:.0f}%", 100.f * v) : fmt::format("{:.0f} ms", 1000.f * v);
                    return inactive ? "(" + text + ")" : text;
                };
            } else if (i == Settle) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:.0f} ms", v * 1000.f);
                };
            } else {
                row.valueFormatter = sdk::createPercentFormatter();
            }
        }
        using Element = sdk::EditorElement;
        using D = Destination;
        // Layout order is independent of the serialized parameter order.
        // Put the four depth rows immediately after the control they move.
        struct Control { int id; D dest = D::Count; };
        auto rows = [](std::initializer_list<Control> controls) {
            std::vector<Element> list;
            auto add = [&](int id) { list.push_back({.type = Element::Type::kParam, .id = id}); };
            for (auto [id, dest] : controls) {
                if (id >= 0) add(id);
                if (dest != D::Count)
                    for (int i = 0; i < 4; ++i) add(depthId(dest, i));
            }
            return list;
        };
        meta.layoutFlat.sections = {
            {.name = "Pluck", .shortName = "Pluck", .elements = rows({
                {Model}, {Position, D::Position}, {Hardness, D::Hardness}, {Strike, D::PickNoise}, {Stroke}, {Touch}})},
            {.name = "Pitch", .shortName = "Pitch", .elements = rows({
                {Press, D::Press}, {Scoop}, {Settle}, {Yuri, D::Yuri}})},
            {.name = "Resonance", .shortName = "Ring", .elements = rows({
                {Sawari, D::Sawari}, {Sympathy}, {Drift}, {Body}})},
            {.name = "Size", .shortName = "Size", .elements = rows({
                {StringSize, D::StringSize}, {BodySize}, {Balance}})},
            {.name = "Amplifier", .shortName = "Amp", .elements = rows({
                {AmpMode}, {Tail, D::Tail}, {Brightness, D::Brightness}, {Volume, D::Level}, {-1, D::Trigger},
                {Decay, D::Decay}, {Release}, {BodyDecay}, {ChoirDecay}})},
            // Nine pages leave all seven CE macro tiles, including M7 Velocity.
            {.name = "Performance", .shortName = "Play", .elements = rows({
                {Humanize}, {RoomMix}, {ModSource}, {ModDest}, {ModDepth}, {ModRate}})},
            {.name = "String", .shortName = "String", .elements = rows({
                {Vibration, D::Vibration}, {BeatRate, D::BeatRate}, {Damping, D::Damping}, {MutePoint, D::MutePoint}})},
            {.name = "ENVs", .shortName = "ENVs", .elements = rows({
                {Env1Wave}, {Env1Loop}, {Env1Attack}, {Env1Decay}, {Env1Sustain}, {Env1Release},
                {Env2Wave}, {Env2Loop}, {Env2Attack}, {Env2Decay}, {Env2Sustain}, {Env2Release}})},
            {.name = "Low frequency", .shortName = "LFOs", .elements = rows({
                {Lfo1Wave}, {Lfo1Rate}, {Lfo1Hz}, {Lfo1Polarity}, {Lfo1Retrig}, {Lfo1WarpX}, {Lfo1WarpY},
                {Lfo2Wave}, {Lfo2Rate}, {Lfo2Hz}, {Lfo2Polarity}, {Lfo2Retrig}, {Lfo2WarpX}, {Lfo2WarpY}})},
        };
        meta.layout23 = meta.layoutFlat;
        meta.layout33 = meta.layoutFlat;
        meta.maxVoices = 4;
        meta.outputChannels = Patch::Metadata::OutputChannels::kStereo;
        meta.initDefaultMacros = [](auto& macros) {
            // CE applies half the destination range on each side of bipolar knobs.
            using Macro = Patch::Metadata::Macro;
            macros[0] = Macro{.displayName = "Hand", .modifiers = {{Position, 1.5f}, {Hardness, -.35f}}, .bipolar = true};
            macros[1] = Macro{.displayName = "Bachi", .modifiers = {{Strike, .67f}, {Hardness, .43f}, {Body, .25f}}};
            macros[2] = Macro{.displayName = "Press", .modifiers = {{Press, .5f}}, .bipolar = true};
            macros[3] = Macro{.displayName = "Sawari", .modifiers = {{Sawari, .68f}}};
            macros[4] = Macro{.displayName = "Humanize", .modifiers = {{Humanize, 1.f}}, .bipolar = true};
            macros[5] = Macro{.displayName = "Sustain", .modifiers = {{Decay, 1.f}, {Release, .9f}}, .bipolar = true};
            macros[static_cast<int>(Patch::SystemMacroId::kPressure)] =
                Macro{.displayName = "Pressure", .modifiers = {{Yuri, .42f}}};
        };
    }
};
} // namespace polysynth
PSYN_REGISTER_CPP_VOICE(polysynth::Strung)
