#ifndef B3_HOST
#include "psyn/psyn_cpp_bridge.h"
#endif
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "manual.h"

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
        auto* t = binding.triad();
        if (!t) return binding.finger.key.down ? &binding.finger : nullptr;
        Finger* latest = nullptr;
        for (auto* f : t->keys()) {
            if (!f->key.down || f->owner != binding.bit) continue;
            if (!latest || t->serial - f->strike < t->serial - latest->strike) latest = f;
        }
        return latest;
    }

    Finger* down(int pitch) {
        if (auto* t = binding.triad()) return t->down(pitch);
        auto& f = binding.finger;
        return f.key.down && f.pitch == pitch ? &f : nullptr;
    }

    void press(Part& p, int note, float velocity) {
        auto* t = binding.triad();
        auto& f = t ? t->select(note) : binding.finger;
        if (t) {
            t->transferTo(3u ^ binding.bit);
            t->third.bit = 4;
            f.strike = ++t->serial;
        }
        last = f.pitch = note;
        f.owner = binding.bit;
        p.press(f.bit, controls.borrowed() >= 0);
        f.mod = p.mod.strike(velocity,p.hand.finger == 0);
        if (!t) f.pressure = controls[PressureIn];
        const auto& c = effective(p,f.mod,f.pressure);
        auto strike = p.hand.next(velocity,c);
        f.key.press(note,strike,c);
        p.connect(f.bit,note,strike.delay,f.key.contacts[Eighth].close);
    }

    void lift(Finger& f) {
        auto& p = *binding.part();
        p.lift(f.bit);
        f.key.lift(effective(p,f.mod,f.pressure)[Release]);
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
    bool isActive() final {
        auto* t = binding.triad();
        // CE recycles silent lanes before consulting handlesAnyNote. Reserve
        // a pressure subscriber even when its keys render in another slot.
        if (binding.finger.key.active()) return true;
        if (!t) return false;
        return (binding.bit == 1 && t->third.key.active()) || held();
    }
    bool hasPostProcess() const final { return true; }
    bool handlesNote(note_t note) final {
        auto* f = down(note);
        auto* t = binding.triad();
        return f && (!t || t->releaseLane(*f) == binding.bit);
    }
    bool handlesAnyNote() final { return held() != nullptr; }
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
        // CC123 in CE follows this call with just one note-off per slot.
        if (auto* t = binding.triad()) {
            auto* keep = held();
            for (auto* f : t->keys())
                if (f != keep && f->key.down && f->owner == binding.bit) lift(*f);
        }
    }
    void reset() final {
        if (auto* p = binding.part()) {
            if (auto* t = binding.triad()) t->disconnect(*p);
            if (binding.bit == 1) *p = {};
            else p->lift(binding.bit);
        }
        binding.finger = {};
        binding.finger.bit = binding.bit;
        last = -1;
        trace.fill(0);
    }
    void onMidiEvent(const InstrumentVoiceContext&, const MidiEvent& event) final {
        if (!binding.part()) return;
        if (event.type == MidiEvent::Type::kNoteOn) {
            const auto& n = event.data.note;
            press(*binding.part(), n.note, std::clamp(float(n.velocity) /
                  float(MidiEvent::Data::Note::kMaxVelocity), 0.f, 1.f));
        } else if (event.type == MidiEvent::Type::kNoteOff) {
            if (auto* f = down(event.data.note.note)) {
                lift(*f);
                if (auto* t = binding.triad()) t->transferTo(3u ^ binding.bit);
            }
        }
    }
    void onParamChange(int id, Patch::optional_paramvalue_t value) final {
        if (id < 0 || id >= count || !value.has_value()) return;
        controls.set(id, *value);
        if (id == PressureIn) {
            if (auto* t = binding.triad()) {
                // Tracker sends source 0 to every held lane, but CE filters
                // repeated values per slot. Either callback updates every held
                // key. Keep the other keys' last values for tails and re-use.
                const bool base = !binding.part()->held;
                for (auto* f : t->keys())
                    if (base || f->key.down) f->pressure = controls[id];
            } else binding.finger.pressure = controls[id];
        }
        if (id >= Source1 && id <= Source8 && (id-Source1)%3 == 0) {
            const unsigned mask = 1u << ((id-Source1)/3);
            if (controls[id]) activeRoutes |= mask;
            else activeRoutes &= ~mask;
        }
    }
    void renderVoiceAudio(const InstrumentVoiceContext&, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        auto* p = binding.part();
        if (!p) {
            for (auto channel : out) std::fill(channel.begin(), channel.end(), 0.f);
            return;
        }
        render(binding.finger,*p,out[0].data(),out[1].data());
        for (int i = 0; i < block; ++i) trace[i] = .1f * out[0][i];
    }
    void renderPostProcessAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        if (auto* p = binding.part()) {
            // CE has summed keys 1 and 2 in float32. Add key 3 last to match
            // the native three-slot sum, including the borrowed percussion.
            if (auto* t = binding.triad(); t && t->third.key.active()) {
                render(t->third, *p, t->manual, t->percussion);
                for (int i = 0; i < block; ++i) {
                    out[0][i] += t->manual[i];
                    out[1][i] += t->percussion[i];
                }
            }
            p->finish(effective(*p,p->mod.latest,p->mod.peakPressure),out[0].data(),out[1].data());
            p->mod.advance(controls,ctx.tempo);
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
