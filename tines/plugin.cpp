#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"
#define TINES_CE
#include "effects.h"
#include "human.h"

namespace polysynth {
using namespace tines;
static_assert(kAudioBufferSize == block && sdk::kSampleRate == rate);
static_assert(enumutil::EnumMax<Id>::value + 1 == count);

class TinesVoice final : public sdk::CustomSynthVoice<TinesVoice, Id> {
    tines::Player player;
    tines::Amplifier amplifier;
    std::array<float, block> trace{};

    template<size_t... I>
    static void install(std::index_sequence<I...>) {
        ((paramHandlers[I] = [](TinesVoice& voice, Patch::optional_paramvalue_t value) {
            voice.player.tone.set(I, *value);
        }), ...);
    }

public:
    bool isActive() final { return player.active(); }
    void reset() final {
        player.reset();
        new (&amplifier) tines::Amplifier{};
        trace.fill(0);
        heldNotes.clear();
        lastNote = std::nullopt;
        pitchBendSemitones = 0;
    }
    void onNoteOn(const InstrumentVoiceContext&, note_t note, float velocity, bool) final {
        auto* proxy = static_cast<psyn_bridge::PsynPatchProxy*>(getPatch());
        player.press(proxy ? proxy->getHostPatch() : nullptr, note, velocity);
    }
    void onNoteOff(const InstrumentVoiceContext&, note_t) final { player.lift(); }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, AudioBufferStereoRef out) final {
        player.tone.setTempo(ctx.tempo);
        player.render(out[0].data(), out[1].data(), pitchBendSemitones);
        // Each tine is mono. Stereo effects only run after the voices are summed.
        for (int i = 0; i < block; ++i) trace[i] = out[0][i];
    }
    void renderVoiceAudio(const InstrumentVoiceContext& ctx, std::optional<AudioBufferStereoRef>,
                          AudioBufferStereoRef out, std::span<AudioBufferRef>) final {
        renderVoiceAudio(ctx, out);
    }
    void renderPostProcessAudio(const InstrumentVoiceContext&, AudioBufferStereoRef out) final {
        amplifier.process(out[0].data(), out[1].data(), player.tone);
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
            row.minValue = static_cast<short>(specs[i].low);
            row.maxValue = static_cast<short>(specs[i].high);
            row.isEnum = specs[i].choices != nullptr;
            row.defaultValue = specs[i].initial;
            row.valueFormatter = sdk::createPercentFormatter();
            if (specs[i].choices) {
                row.valueFormatter = [i](const Patch&, float v) {
                    int index = int(std::clamp(v, 0.f, specs[i].high) + .5f);
                    return std::string(specs[i].choices[index]);
                };
            } else if (i >= MatrixStart) {
                row.valueFormatter = [](const Patch&, float v) {
                    if (v == 0.f) return std::string("Off");
                    return fmt::format("{:+.0f}%", 100.f * v);
                };
            } else if (i == Lfo1Rate || i == Lfo2Rate) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:.2f} Hz", freeHz(v));
                };
            } else if (i >= Env1Attack && i <= Env2Release && i != Env1Sustain && i != Env2Sustain) {
                row.valueFormatter = [](const Patch&, float v) {
                    return fmt::format("{:.0f} ms", 1000.f * contourTime(v));
                };
            } else if (i >= EnvTone && i <= LfoTone) {
                row.valueFormatter = [i](const Patch&, float v) {
                    if (i == EnvTime) return fmt::format("{:.0f} ms", envMs(v));
                    if (i == LfoRate) return fmt::format("{:.2f} Hz", lfoHz(v));
                    if (i == LfoPitch) return fmt::format("{:.1f} ct", cents(v));
                    return fmt::format("{:.0f}%", 100.f * (i == EnvTone ? 2.f*v-1.f : v));
                };
            } else if (i == Speed || i == ChorusSpeed || i == Delay || i == Attack || i == Recovery) {
                row.valueFormatter = [i](const Patch&, float v) {
                    if (i == Speed || i == ChorusSpeed)
                        return fmt::format("{:.2f} Hz", i == Speed ? tremHz(v) : chorusHz(v));
                    return fmt::format("{:.1f} ms", i == Delay ? delayMs(v) :
                                                    i == Attack ? attackMs(v) : releaseMs(v));
                };
            }
        }
        using Element = sdk::EditorElement;
        auto rows = [](int start, int end) {
            std::vector<Element> list;
            for (int i = start; i <= end; ++i) list.push_back({.type = Element::Type::kParam, .id = i});
            return list;
        };
        // Keep every send directly under its destination, including at zero.
        // Nine tiles leave room for all six macros and the velocity tile.
        using Rows = std::vector<Element>;
        auto add = [](Rows& list, int id) {
            list.push_back({.type = Element::Type::kParam, .id = id});
        };
        auto destination = [&](Rows& list, Id base, Target target) {
            add(list, base);
            for (int s = 0; s < sourceCount; ++s) add(list, routeId(target, s));
        };
        auto hammer = rows(Felt, Knock);
        add(hammer, Human);
        destination(hammer, Bell, Target::Bell);
        Rows resonator, pickup;
        destination(resonator, Tines, Target::Tines);
        add(resonator, Bar);
        add(resonator, Split);
        destination(resonator, Decay, Target::Decay);
        add(resonator, Release);
        add(resonator, FeltGrip);
        add(resonator, Return);
        destination(pickup, Distance, Target::Proximity);
        destination(pickup, Offset, Target::Offset);
        destination(pickup, Drive, Target::Drive);
        destination(pickup, Tone, Target::Treble);
        auto amp = rows(Cabinet, Preamp);
        destination(amp, Volume, Target::Level);
        destination(amp, PitchRange, Target::Pitch);
        auto trem = rows(Tremolo, Spread);
        add(trem, Chop);
        add(trem, LampDrive);
        auto envs = rows(Env1Shape, Env2Release);
        add(envs, EnvTone);
        add(envs, EnvTime);
        auto lfos = rows(Lfo1Wave, Lfo2Retrig);
        for (int id = LfoRate; id <= LfoTone; ++id) add(lfos, id);
        meta.layoutFlat.sections = {
            {.name = "Hammer", .shortName = "Hit", .elements = hammer},
            {.name = "Resonator", .shortName = "Tne", .elements = resonator},
            {.name = "Pickup", .shortName = "PU", .elements = pickup},
            {.name = "Amplifier", .shortName = "Amp", .elements = amp},
            {.name = "Env 1 / Env 2", .shortName = "Env", .elements = envs},
            {.name = "Lfo 1 / Lfo 2", .shortName = "Lfo", .elements = lfos},
            {.name = "Tremolo", .shortName = "Trem", .elements = trem},
            {.name = "Chorus", .shortName = "Chor", .elements = rows(Chorus, Dirt)},
            {.name = "Dynamics", .shortName = "Tape", .elements = rows(Tape, Recovery)},
        };
        meta.layout23 = meta.layoutFlat;
        meta.layout33 = meta.layoutFlat;
        // The 3x3 layout has nine knobs per page. Keep each base control
        // with all four of its sends, and each source with its settings.
        for (auto& section : meta.layout33.sections) {
            auto& list = section.elements;
            if (list.size() <= 9) continue;
            for (size_t i = 0; i < list.size(); ++i) {
                bool group = i + 1 < list.size() && list[i].id < MatrixStart &&
                             list[i+1].id >= MatrixStart;
                auto& pages = section.subsections;
                if (pages.empty() || list[i].id == Env2Shape || list[i].id == Lfo2Wave ||
                    pages.back().elements.size() + (group ? 5 : 1) > 9)
                    pages.emplace_back();
                pages.back().elements.push_back(list[i]);
            }
            list.clear();
        }
        meta.maxVoices = 4;
        meta.outputChannels = Patch::Metadata::OutputChannels::kStereo;
        meta.initDefaultMacros = [](auto& macros) {
            // CE applies half the destination range on each side of bipolar knobs.
            using Macro = Patch::Metadata::Macro;
#ifdef TINES_HUMAN_M1
            macros[0] = Macro{.displayName = "Human", .modifiers = {{Human, 1.f}}};
            macros[1] = Macro{.displayName = "Touch", .modifiers = {{Felt, .84f}, {Bell, .60f}, {Tone, .36f}}, .bipolar = true};
            macros[2] = Macro{.displayName = "Bark", .modifiers = {{Distance, .36f}, {Drive, .40f}, {Offset, .16f}}};
            macros[3] = Macro{.displayName = "Hold", .modifiers = {{Release, .53f}, {Decay, .27f}, {FeltGrip, -.24f}}};
            macros[4] = Macro{.displayName = "Float", .modifiers = {{Chorus, .40f}, {Tremolo, .48f}, {Spread, .26f}}};
            macros[5] = Macro{.displayName = "Age", .modifiers = {{Tape, .44f}, {Wear, .32f}, {LfoPitch, .26f}, {Tone, -.14f}}};
#else
            macros[0] = Macro{.displayName = "Hammer", .modifiers = {{Felt, 1.f}, {Knock, .45f}}, .bipolar = true};
            macros[1] = Macro{.displayName = "Chime", .modifiers = {{Bell, 1.f}, {Tone, .6f}}, .bipolar = true};
            macros[2] = Macro{.displayName = "Bloom", .modifiers = {{Bar, .54f}, {Split, .65f}, {Decay, .32f}}};
            macros[3] = Macro{.displayName = "Bark", .modifiers = {{Distance, .52f}, {Drive, .64f}, {Offset, .28f}}};
            macros[4] = Macro{.displayName = "Float", .modifiers = {{Tremolo, .75f}, {Speed, .28f}}};
            macros[5] = Macro{.displayName = "Hold", .modifiers = {{Release, .66f}, {Decay, .38f}}};
#endif
        };
    }
};
} // namespace polysynth
PSYN_REGISTER_CPP_VOICE(polysynth::TinesVoice)
