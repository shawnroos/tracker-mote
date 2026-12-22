#ifndef B3_HOST
#include "psyn/psyn_cpp_bridge.h"
#endif
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "manual.h"

namespace polysynth {
using namespace b3;
static_assert(block == kAudioBufferSize && rate == sdk::kSampleRate);
static_assert(enumutil::EnumMax<Id>::value + 1 == count);

class Organ final : public sdk::CustomSynthVoice<Organ, Id, 1> {
    Binding binding;
    Controls controls, modulated;
    ModNote modNote;
    unsigned activeRoutes = 0;

    const Controls& effective(const Part& part, const ModNote& note, float pressure) {
        if (!activeRoutes) return controls;
        part.mod.apply(modulated,controls,note,pressure);
        return modulated;
    }
    Key key;
    std::array<float, block> trace{};

    template<size_t... I>
    static void handlers(std::index_sequence<I...>) {
        ((paramHandlers[I] = [](Organ& voice, Patch::optional_paramvalue_t value) {
            voice.controls.set(I, *value);
            if constexpr (I >= Source1 && I <= Source8 && (I-Source1)%3 == 0) {
                constexpr unsigned mask = 1u << ((I-Source1)/3);
                if (voice.controls[I]) voice.activeRoutes |= mask;
                else voice.activeRoutes &= ~mask;
            }
        }), ...);
    }

public:
    using sdk::CustomSynthVoice<Organ, Id, 1>::renderVoiceAudio;
    explicit Organ(int index) : binding(index) {}
    void bind(void* patch) {
        if (binding.bound(patch)) return;
        binding.bind(patch);
        reset();
    }
#ifdef B3_HOST
    void setPatch(std::shared_ptr<Patch> patch) final {
        bind(patch.get());
        InstrumentVoice::setPatch(std::move(patch));
    }
#endif
    bool isActive() final { return key.active(); }
    bool hasPostProcess() const final { return true; }
    void reset() final {
        if (auto* p = binding.part()) {
            if (binding.bit == 1) *p = {};
            else p->lift(binding.bit);
        }
        key = {};
        modNote = {};
        trace.fill(0);
        heldNotes.clear();
        lastNote = std::nullopt;
        pitchBendSemitones = 0;
    }
    void onNoteOn(const InstrumentVoiceContext&, note_t note, float velocity, bool) final {
        if (auto* p = binding.part()) {
            p->press(binding.bit, controls.borrowed() >= 0);
            modNote = p->mod.strike(velocity,p->hand.finger == 0);
            const auto& c = effective(*p,modNote,controls[PressureIn]);
            auto strike = p->hand.next(velocity,c);
            key.press(note,strike,c);
            p->connect(binding.bit,note,strike.delay,key.contacts[Eighth].close);
        }
    }
    void onNoteOff(const InstrumentVoiceContext&, note_t) final {
        if (auto* p = binding.part()) {
            p->lift(binding.bit);
            key.lift(effective(*p,modNote,controls[PressureIn])[Release]);
        } else key.lift(controls[Release]);
    }
    void renderVoiceAudio(const InstrumentVoiceContext&, AudioBufferStereoRef out) final {
        auto* p = binding.part();
        if (!p) {
            for (auto channel : out) std::fill(channel.begin(), channel.end(), 0.f);
            return;
        }
        int sounding = block - std::clamp(-key.age,0,block);
        float pressure = controls[PressureIn];
        if (key.down && sounding) p->mod.peakPressure = std::max(p->mod.peakPressure,pressure);
        key.render(effective(*p,modNote,pressure), *p, out[0].data(), out[1].data());
        modNote.advance(sounding);
        for (int i = 0; i < block; ++i) trace[i] = .1f * out[0][i];
    }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        renderVoiceAudio(ctx, out);
    }
    void renderPostProcessAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        if (auto* p = binding.part()) {
            p->finish(effective(*p,p->mod.latest,p->mod.peakPressure),out[0].data(),out[1].data());
            p->mod.advance(controls,ctx.tempo);
        }
        else for (auto channel : out) std::fill(channel.begin(), channel.end(), 0.f);
    }
    void renderGraph(std::span<float> points) final {
        for (size_t i = 0; i < points.size(); ++i) points[i] = trace[i * block / points.size()];
    }

    static void createMetadata(const Patch&, Patch::Metadata& meta) {
        if (paramHandlers.empty()) {
            paramHandlers.resize(count);
            handlers(std::make_index_sequence<count>{});
        }
        meta.params.resize(count);
        for (int i = 0; i < count; ++i) {
            auto& row = meta.params[i];
            row.displayName = specs[i].name;
            row.minValue = depthParam(i) ? -1.f : 0.f;
            row.maxValue = specs[i].maximum;
            row.defaultValue = specs[i].initial;
            row.isEnum = discrete(i);
            if (i < ranks) {
                row.valueFormatter = [](const Patch&, float v) { return fmt::format("{:.0f}", v); };
            } else if (depthParam(i)) {
                row.valueFormatter = [](const Patch&, float v) { return fmt::format("{:+.0f}%",100*v); };
            } else if (i == Bloom || i == Release || i == Spread || i == ModAttack || i == ModDecay) {
                row.valueFormatter = [i](const Patch&, float v) -> std::string {
                    if (i == ModAttack || i == ModDecay) {
                        if (v == 0) return "Instant";
                    } else if (v <= 1.f) return "Off";
                    if (i == Spread) v += extraSpreadMs(v);
                    return v < 1000 ? fmt::format("{:.0f} ms", v) : fmt::format("{:.2f} s", v * .001f);
                };
            } else if (row.isEnum) {
                row.valueFormatter = [i](const Patch&, float v) -> std::string {
                    int index = int(std::clamp(v,0.f,specs[i].maximum) + .5f);
                    if (i == Console) {
                        constexpr const char* names[] = {"Studio","Club","Church"};
                        return names[index];
                    }
                    if (i >= Source1) return (i-Source1)%3 == 0 ? sources[index] : destinations[index].name;
                    if (i == Shape1 || i == Shape2) return shapes[index];
                    if (i == Rate1 || i == Rate2 || i == WanderRate) return speeds[index].label;
                    if (i == BarPath) return routes[std::clamp(int(v + .5f), 0, routeCount-1)].name;
                    if (i == Scan) {
                        constexpr const char* names[] = {"Off","V1","V2","V3","C1","C2","C3"};
                        return names[std::clamp(int(v + .5f), 0, 6)];
                    }
                    if (i == CabinetMode) return v < .5f ? "Direct" : v < 1.5f ? "Stop" : "Run";
                    if (i == Speed) return v < .5f ? "Slow" : "Fast";
                    if (i == Percussion) return v < .5f ? "Off" : v < 1.5f ? "Second" : "Third";
                    if (i == Soft) return v < .5f ? "Normal" : "Soft";
                    return v < .5f ? "Slow" : "Fast";
                };
            } else row.valueFormatter = sdk::createPercentFormatter();
        }
        using Element = sdk::EditorElement;
        auto rows = [](int first, int last) {
            std::vector<Element> list;
            for (int i = first; i <= last; ++i) list.push_back({.type = Element::Type::kParam, .id = i});
            return list;
        };
        meta.layoutFlat.sections = {
            {.name = "Drawbars", .shortName = "Bars", .elements = rows(Sub, Eighth)},
            {.name = "Contacts", .shortName = "Keys", .elements = rows(Click, Leakage)},
            {.name = "Percussion", .shortName = "Perc", .elements = rows(Percussion, Fast)},
            {.name = "Voice", .shortName = "Voice", .elements = rows(Bloom, Release)},
            {.name = "Cabinet", .shortName = "Rotary", .elements = rows(CabinetMode, Inertia)},
            {.name = "Amplifier", .shortName = "Amp", .elements = rows(Expression, Volume)},
        };
        // CE has sixteen tiles including seven macros; keep nine sections.
        auto& voice = meta.layoutFlat.sections[3].elements;
        voice.insert(voice.begin(),Element{.type = Element::Type::kParam, .id = Console});
        for (int id : {Scan, Reflection})
            meta.layoutFlat.sections[4].elements.push_back({.type = Element::Type::kParam, .id = id});
        for (int id : {Drive, Tone})
            meta.layoutFlat.sections.back().elements.push_back({.type = Element::Type::kParam, .id = id});
        for (int id : {BarPath, BarDepth, BarMorph})
            meta.layoutFlat.sections[0].elements.push_back({.type = Element::Type::kParam, .id = id});
        meta.layoutFlat.sections.push_back({.name = "Tape", .shortName = "Tape",
                                            .elements = rows(Wow, Wear)});
        meta.layoutFlat.sections.push_back({.name = "Sources", .shortName = "Sources",
                                            .elements = rows(Rate1, PressureIn)});
        meta.layoutFlat.sections.push_back({.name = "Modulation", .shortName = "Mod",
                                            .elements = rows(Source1, Depth8)});
        auto& contacts = meta.layoutFlat.sections[1].elements;
        for (int id : {Spread, Touch})
            contacts.push_back({.type = Element::Type::kParam, .id = id});
        meta.initDefaultMacros = [](auto& macros) {
            using Macro = Patch::Metadata::Macro;
            macros[0] = Macro{.displayName = "Speed", .modifiers = {{Speed, 1.f}}};
            macros[1] = Macro{.displayName = "Swell", .modifiers = {{Expression, 1.9f}}, .bipolar = true};
            macros[2] = Macro{.displayName = "Drive", .modifiers = {{Drive, .85f}}};
            macros[3] = Macro{.displayName = "Drawbars", .modifiers = {{BarMorph, 1.f}}};
            macros[4] = Macro{.displayName = "Humanize", .modifiers = {{Spread, 1.f}, {Touch, 1.f}}};
            macros[5] = Macro{.displayName = "Leak", .modifiers = {{Leakage, .85f}}};
        };
        meta.layout23 = meta.layoutFlat;
        meta.layout33 = meta.layoutFlat;
        meta.maxVoices = 4;
        meta.outputChannels = Patch::Metadata::OutputChannels::kStereo;
    }
};
} // namespace polysynth

#ifndef B3_HOST
// The standard C++ bridge updates a private proxy per lane. Also forward
// the original handle at the same boundary so reassignments silence old keys.
using Adapter = psyn_bridge::PluginAdapter<polysynth::Organ>;
extern "C" const PsynPluginApi* psyn_plugin_entry(const PsynHostApi* host) {
    psyn_bridge::g_host = host;
    static PsynPluginApi api;
    api = *Adapter::getApi();
    api.voice_set_patch = [](void* v, void* patch) {
        Adapter::voiceSetPatch(v, patch);
        static_cast<psyn_bridge::VoiceHolder<polysynth::Organ>*>(v)->voice.bind(patch);
    };
    return &api;
}
#endif
