#ifndef B3_HOST
#include "psyn/psyn_cpp_bridge.h"
#endif
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "keyboard.h"

namespace polysynth {
using namespace b3;
static_assert(block == kAudioBufferSize && rate == sdk::kSampleRate);
static_assert(enumutil::EnumMax<Id>::value + 1 == count);

class Organ final : public InstrumentVoice {
    Binding binding;
    Controls controls, modulated;
    unsigned activeRoutes = 0;
    int last = -1;
    std::array<float, block> trace{};

    const Controls& effective(const Part& part, const ModNote& note, float pressure) {
        if (!activeRoutes) return controls;
        part.mod.apply(modulated,controls,note,pressure);
        return modulated;
    }

    Finger* held() {
        auto* g = binding.group;
        if (!g) return nullptr;
        int key = g->routes.latest(g->bank, binding.bit);
        return key < 0 ? nullptr : &g->bank.keys[key];
    }

    void press(Group& g, int note, float velocity) {
        int key = g.allocate(binding.slot, note);
        auto& f = g.bank.keys[key];
        auto& p = g.part;
        last = note;
        p.press(1u << key, controls.borrowed() >= 0);
        f.mod = p.mod.strike(velocity, p.hand.finger == 0);
        const auto& c = effective(p, f.mod, f.pressure);
        auto strike = p.hand.next(velocity, c);
        f.key.press(note, strike, c);
        p.connect(1u << key, note, strike.delay, f.key.contacts[Eighth].close);
    }

    void lift(Group& g, int key) {
        auto& f = g.bank.keys[key];
        g.lift(key, effective(g.part, f.mod, f.pressure)[Release]);
    }

    void render(Finger& f, Part& p, float* manual, float* borrowed) {
        int sounding = block - std::clamp(-f.key.age,0,block);
        float pressure = f.pressure;
        if (f.key.down && sounding) p.mod.peakPressure = std::max(p.mod.peakPressure,pressure);
        f.key.render(effective(p,f.mod,pressure), p, manual, borrowed);
        f.mod.advance(sounding);
    }

public:
    explicit Organ(int index) : binding(index) {}
    void bind(void* patch) {
        if (binding.group && binding.group->patch == patch) return;
        binding.bind(patch);
        last = -1;
        trace.fill(0);
    }
#ifdef B3_HOST
    void setPatch(std::shared_ptr<Patch> patch) final {
        bind(patch.get());
        InstrumentVoice::setPatch(std::move(patch));
    }
#endif
    bool isActive() final {
        auto* g = binding.group;
        if (!g) return false;
        // CE recycles silent slots before consulting handlesAnyNote.
        return g->bank.keys[binding.slot].key.active() || handlesAnyNote()
            || (binding.slot == 0 && g->extraActive());
    }
    bool hasPostProcess() const final { return true; }
    bool handlesNote(note_t note) final {
        return binding.group && binding.group->handles(binding.slot, note);
    }
    bool handlesAnyNote() final {
        return binding.group && (binding.group->routes.subscribers() & binding.bit);
    }
    tiny_optional<note_t> getLastNote() final {
        if (auto* f = held()) return f->pitch;
        if (last >= 0) return last;
        return std::nullopt;
    }
    tiny_optional<float> getCurrentNoteVelocity() final {
        if (auto* f = held()) return f->mod.velocity;
        return std::nullopt;
    }
    void clearPreviousNotes() final {
        // CC123 follows this call with just one note-off per slot.
        auto* g = binding.group;
        if (!g) return;
        int keep = g->routes.latest(g->bank, binding.bit);
        for (int i = 0; i < Keyboard::limit; ++i)
            if (i != keep && g->routes.owner[i] == binding.bit) lift(*g, i);
    }
    void reset() final {
        if (binding.group && binding.slot == 0) binding.group->reset();
        last = -1;
        trace.fill(0);
    }
    void onMidiEvent(const InstrumentVoiceContext&, const MidiEvent& event) final {
        auto* g = binding.group;
        if (!g) return;
        g->replay = 0;
        if (event.type == MidiEvent::Type::kNoteOn) {
            const auto& n = event.data.note;
            press(*g, n.note, std::clamp(float(n.velocity) /
                  float(MidiEvent::Data::Note::kMaxVelocity), 0.f, 1.f));
        } else if (event.type == MidiEvent::Type::kNoteOff) {
            int key = g->down(binding.slot, event.data.note.note);
            if (key < 0) return;
            lift(*g, key);
            g->routes.vacate(binding.bit);
        }
    }
    void onParamChange(int id, Patch::optional_paramvalue_t value) final {
        if (id < 0 || id >= count || !value.has_value()) return;
        controls.set(id, *value);
        if (id == PressureIn && binding.group) {
            // CE passes the final value but not its source through the ABI.
            float base = getPatch()->getParamValue(id).value_or(0.f);
            binding.group->pressure(binding.slot, base, controls[id]);
        }
        if (id >= Source1 && id <= Source8 && (id-Source1)%3 == 0) {
            const unsigned mask = 1u << ((id-Source1)/3);
            if (controls[id]) activeRoutes |= mask;
            else activeRoutes &= ~mask;
        }
    }
    void renderVoiceAudio(const InstrumentVoiceContext&, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        auto* g = binding.group;
        if (!g) {
            for (auto channel : out) std::fill(channel.begin(), channel.end(), 0.f);
            return;
        }
        render(g->bank.keys[binding.slot], g->part, out[0].data(), out[1].data());
        for (int i = 0; i < block; ++i) trace[i] = .1f * out[0][i];
    }
    void renderPostProcessAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        if (auto* g = binding.group) {
            // CE sums the two physical render slots first. Keep the same
            // float32 summation order as a native three-slot organ.
            if (g->extraActive()) {
                render(g->bank.keys[2], g->part, g->manual, g->percussion);
                for (int i = 0; i < block; ++i) {
                    out[0][i] += g->manual[i];
                    out[1][i] += g->percussion[i];
                }
            }
            auto& p = g->part;
            p.finish(effective(p,p.mod.latest,p.mod.peakPressure),out[0].data(),out[1].data());
            p.mod.advance(controls,ctx.tempo);
        }
        else for (auto channel : out) std::fill(channel.begin(), channel.end(), 0.f);
    }
    void renderGraph(std::span<float> points) final {
        for (size_t i = 0; i < points.size(); ++i) points[i] = trace[i * block / points.size()];
    }

    static void createMetadata(const Patch&, Patch::Metadata& meta) {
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
            {.name = "Voice", .shortName = "V", .elements = rows(Bloom, Release)},
            {.name = "Cabinet", .shortName = "Rot", .elements = rows(CabinetMode, Inertia)},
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
        meta.layoutFlat.sections.push_back({.name = "Lfo 1 / Lfo 2 / More", .shortName = "Src",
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
