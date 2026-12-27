// CUTS: a single virtual deck for Tracker CE. See ../LICENSE.
#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#include "deck.h"
#include "vowel.h"

namespace polysynth {
namespace {
using namespace cuts;
enum class Id : int { First = 0, Last = Count - 1 };

SampleView sourceView(const Patch* patch) {
    const Sample* s = patch ? patch->getSample(0) : nullptr;
    if (s && s->ready) {
        const auto view = SampleView::Make(s->data.data(), s->data.size(), s->format.channels,
                                           s->format.sampleRate, 60, rate);
        if (view.valid()) return view;
    }
    return SampleView::Make(vowel, std::size(vowel), 1, vowelRate, 60, rate);
}

std::string display(const Patch& patch, int i, float v) {
    const auto spec = knobs[i];
    v = skan::IsFinite(v) ? skan::Clamp(v, spec.lo, spec.hi) : spec.initial;
    const int n = int(v + .5f);
    switch (i) {
        case Speed: {
            const float base = patch.getParamValue(Clock).value_or(0);
            if (skan::IsFinite(base) && base >= .5f && base <= lastClock &&
                patch.getParamValue(SyncM1).value_or(0) < .5f)
                return clocks[speedDivision(int(base + .5f), v)].name;
            return fmt::format("{:.2f}x", skan::FastPow2(v));
        }
        case Mark: {
            if (patch.getParamValue(Start).value_or(0) < .5f)
                return fmt::format("{:.1f} %", 100 * v);
            const auto s = sourceView(&patch);
            const float fine = patch.getParamValue(Fine).value_or(0);
            const float frame = markFrame(s, v, skan::IsFinite(fine) ? fine : 0);
            return fmt::format("{:.3f} s", frame / (rate * s.rate_ratio));
        }
        case Start: return n ? "Mark" : "Cue";
        case Fine: return fmt::format("{:.1f} ms", v);
        case SyncM1: return n ? "Shape" : "Steps";
        case Exit: return n == 0 ? "Release" : n == 1 ? "Drop" : "Transient";
        case Travel: return fmt::format("{:.0f} ms", 1000 * travelSeconds(v));
        case Passes: return fmt::format("{}x", n);
        case Reverse: return n ? "On" : "Off";
        case Clock: return clocks[n].picker;
        case Repeat:
            if (n == autoRepeat) return "Auto";
            return n ? clocks[n - 1].picker : "Follow";
        default: return fmt::format("{:.1f} %", 100 * v);
    }
}
} // namespace

class CutsVoice : public sdk::CustomSynthVoice<CutsVoice, Id> {
public:
    explicit CutsVoice(int = 0) {}
    bool isActive() final { return deck.active(); }
    void reset() final {
        heldNotes.clear();
        lastNote = std::nullopt;
        graph.fill(0);
        deck.stop();
    }
    void onNoteOn(const InstrumentVoiceContext&, note_t note, float velocity, bool) final {
        // Superseded pads must not re-fire when the newer pad lifts.
        clearPreviousNotes();
        deck.trigger(note, velocity);
    }
    void onNoteOff(const InstrumentVoiceContext&, note_t) final { deck.release(); }

    void renderVoiceAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        static_assert(sdk::kSampleRate == cuts::rate);
        deck.render(sourceView(getPatch()), ctx.tempo, out[0].data(), out[1].data(), out[0].size());
        for (size_t i = 0; i < graph.size(); ++i) graph[i] = .5f * (out[0][i] + out[1][i]);
    }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        renderVoiceAudio(ctx, out);
    }
    void renderGraph(std::span<float> points) final {
        for (size_t i = 0; i < points.size(); ++i) points[i] = graph[i * graph.size() / points.size()];
    }

    static void createMetadata(const Patch&, Patch::Metadata& meta) {
        using E = sdk::EditorElement;
        static_assert(enumutil::EnumMax<Id>::value + 1 == Count);
        meta.maxVoices = 1;
        meta.outputChannels = Patch::Metadata::OutputChannels::kStereo;
        meta.sampleSlots.push_back({.displayName = "Load WAV", .type = Patch::Metadata::SampleSlot::Type::kSample,
                                    .section = 0, .subsection = 0, .defaultSamplePath = ""});
        meta.params.resize(Count);
        if (paramHandlers.empty()) {
            paramHandlers.resize(Count);
            bind(std::make_index_sequence<Count>{});
        }
        for (int i = 0; i < Count; ++i) {
            const auto spec = knobs[i];
            auto& p = meta.params[i];
            p.displayName = spec.name;
            p.minValue = spec.lo;
            p.maxValue = spec.hi;
            p.defaultValue = spec.initial;
            p.isEnum = i == Reverse || i == Clock || i == Repeat || i == Passes ||
                       i == SyncM1 || i == Exit || i == Start;
            p.valueFormatter = [i](const Patch& patch, float v) { return display(patch, i, v); };
        }
        auto page = [&](const char* name, std::initializer_list<int> ids, const char* prefix = nullptr) {
            if (!prefix) prefix = name;
            std::vector<E> rows;
            if (meta.layoutFlat.sections.empty()) rows.push_back({.type = E::Type::kSampleSlot, .id = 0});
            for (int id : ids) rows.push_back({.type = E::Type::kParam, .id = id});
            meta.layoutFlat.sections.push_back({.name = name, .shortName = prefix, .elements = rows});
            meta.layout33.sections.push_back({.name = name, .shortName = prefix,
                .subsections = {{.name = name, .elements = rows}}});
        };
        page("Deck", {Start, Mark, Fine, Reverse, Exit, Volume});
        page("Hands", {Speed, Travel, Push, Space, Feel}, "Hand");
        page("Time", {Clock, Repeat, SyncM1, Passes, Fade});
        page("Wear", {Vinyl, Needle, Preamp});
        meta.layout23 = meta.layoutFlat;
        meta.initDefaultMacros = [](auto& macros) {
            for (int i = 0; i < 6; ++i) {
                const int id = i == 5 ? Clock : i;
                macros[i] = Patch::Metadata::Macro{.displayName = knobs[id].name,
                    .modifiers = {{id, 1.f}}, .bipolar = id != Mark && id != Clock};
            }
        };
    }
private:
    template<size_t... I> static void bind(std::index_sequence<I...>) {
        ((paramHandlers[I] = [](CutsVoice& v, Patch::optional_paramvalue_t x) {
            if (x) v.deck.set(I, *x);
        }), ...);
    }
    Deck deck;
    std::array<float, kAudioBufferSize> graph{};
};
} // namespace polysynth

PSYN_REGISTER_CPP_VOICE(polysynth::CutsVoice)
