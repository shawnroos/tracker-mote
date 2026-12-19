/**
 * SKAN - granular sample synth engine for Polyend Tracker CE (.psyn)
 *
 * Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
 *
 * Load a sample into the "Source" slot and play it as a granular texture:
 * each voice runs its own grain scheduler and grain pool reading the shared,
 * read-only sample. The grain engine (src/dsp/) is adapted from the granular
 * processor of a Eurorack texture synthesizer by Emilie Gillet (MIT License);
 * see REFERENCE.md "Attribution" and the header of each file in src/dsp/.
 *
 * Structure follows the SDK's sample-slot reference engine
 * (synth-plugin-sdk/engines/oxide.cpp): a CustomSynthVoice with one
 * SampleSlot that re-reads the slot at the start of every audio block.
 *
 * Audio-path rules kept here: no heap allocation, no file I/O, no libc/libm
 * calls in renderVoiceAudio(), onNoteOn(), onNoteOff() or the parameter
 * handlers.
 */

#include "psyn/psyn_cpp_bridge.h"
#include "PolySynth/sdk/SynthVoiceSDK.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

#include "skan_engine.h"
#ifdef SKAN_ROUTED
#include "dsp/skan_reverb.h"
#include <memory>
#endif

namespace polysynth
{

namespace
{

/// Parameter IDs.
///
/// THE RULE: IDS ARE APPEND-ONLY. A .patch file and a patch saved inside a
/// project store parameter values by position, with no names, and the
/// firmware loads them by index (PatchImpl::deserialize). So:
///   * never renumber, reorder or remove an existing id;
///   * never change what an existing id means, its unit or its range in a
///     way that makes an old value mean something else;
///   * at each version boundary the first new row must absorb both stored
///     Voice Sleep values (0 and 1) as its default; the next boundary is 52;
///   * add new parameters at the END only, each with a default that leaves
///     an old patch sounding as it did;
///   * which tile a parameter is shown on is free to change (the layouts
///     below refer to ids, patches do not store layouts).
/// `make verify` enforces this: tools/skan_params.py holds the golden
/// (id, name, min, max, default) table and tools/psyn_emu.py compares the
/// running plugin against it.
///
/// Ids 0-21 are Mote 0.1.0. The comments on them name the 0.1.0 pages, which
/// is why the order no longer matches the tiles.
///
/// The firmware appends its own "Voice Sleep" switch after the last id (22
/// in 0.1.0, 52 now). A 0.1.0 patch therefore carries a Voice Sleep value
/// (0 or 1) at index 22, which is now kLfo1Rate. That is why kLfo1Rate has
/// the range 0.02..40 with default 1.0: a stored 1 ("On", the default) is
/// exactly the default rate, and a stored 0 is out of range, which makes the
/// firmware restore the default. Either way a 0.1.0 patch loads with every
/// 0.2 parameter at its default; the only thing it loses is a Voice Sleep
/// "Off" setting, which comes back as "On". Do not change kLfo1Rate's range
/// or default without redoing that argument (REFERENCE.md "Patch compatibility").
using skan::SkanParamId;
using skan::kSkanParamCount;
using skan::kLfoParamCount;
using skan::kEnvParamCount;

/// A float from the host as an index 0..maxIndex. NaN and negatives give 0.
inline int toIndex(float value, int maxIndex)
{
    if (!(value > 0.0f))
    {
        return 0;
    }
    if (value >= static_cast<float>(maxIndex))
    {
        return maxIndex;
    }
    return static_cast<int>(value + 0.5f);
}

constexpr const char* kLfoShapeNames[skan::kNumLfoShapes] = {
    "Sine", "Triangle", "Saw", "Square", "S&H", "Smooth Rnd",
};
constexpr const char* kLfoDestinationNames[skan::kNumLfoDestinations] = {
    "Off", "Position", "Size", "Texture", "Pitch", "Density",
};

/// A modulation depth (-1..1) as the user reads it: semitones for Pitch,
/// percent of the knob's travel for everything else.
inline std::string formatDepth(float value, bool pitch)
{
    if (pitch)
    {
        return fmt::format("{:+.1f} st", value * skan::kModPitchSemitones);
    }
    return fmt::format("{:+.0f} %", value * 100.0f);
}

using Param = Patch::Metadata::Param;

Param definition(int id)
{
    using namespace polysynth::sdk;
    using F = skan::Format;
    const auto& row = skan::kSpecs[id];
    Param p{};
    p.displayName = row.name;
    const int lfo = *SkanParamId::kLfo1Rate;
    const int env = *SkanParamId::kEnv1Attack;
    if (id >= lfo && id < env)
        p.displayName = fmt::format("LFO {} {}", 1 + (id - lfo) / kLfoParamCount, row.name);
    if (id >= env && id < env + 2 * kEnvParamCount)
        p.displayName = fmt::format("Env {} {}", 1 + (id - env) / kEnvParamCount, row.name);
    p.defaultValue = row.initial;
    p.minValue = row.lo;
    p.maxValue = row.hi;
    p.editCurve = static_cast<Param::Curve>(row.curve);
    p.isEnum = row.choice != nullptr;
    if (row.cc >= 0) p.midiCC = row.cc;

    switch (row.format)
    {
        case F::Percent: p.valueFormatter = createPercentFormatter(); break;
        case F::Time: p.valueFormatter = createTimeFormatter(); break;
        case F::Cutoff: p.valueFormatter = createFrequencyFormatter(row.hi); break;
        case F::Pitch: p.valueFormatter = createSemitoneFormatter(); break;
        case F::Cents: p.valueFormatter = createCentsFormatter(); break;
        default:
            p.valueFormatter = [id](const Patch& patch, float value) -> std::string {
                switch (skan::kSpecs[id].format)
                {
                    case F::Position: return fmt::format("{:.1f} %", value * 100.0f);
                    case F::Size:
                        return value < 1 ? fmt::format("{:.0f} ms", value * 1000.0f)
                                         : fmt::format("{:.2f} s", value);
                    case F::Texture: {
                        const char* shape = value < 0.17f ? "Box" : value < 0.5f ? "Decay"
                                          : value < 0.84f ? "Bell" : "Swell";
                        return fmt::format("{} {:.0f}", shape, value * 100.0f);
                    }
                    case F::RandomPitch: return fmt::format("{:.1f} st", value * 24.0f);
                    case F::Scan:
                        if (value > -0.005f && value < 0.005f) return "Frozen";
                        return fmt::format("{:+.0f} %", value * 100.0f);
                    case F::Trigger: return value >= 0.5f ? "Retrig" : "Free";
                    case F::Direction:
                        return value < 0.5f ? "Forward" : value < 1.5f ? "Reverse" : "Both";
                    case F::Rate:
                        if (patch.getParamValue(id + 2).value_or(0.0f) >= 0.5f)
                            return skan::kLfoDivisionNames[skan::LfoDivisionIndex(value)];
                        [[fallthrough]];
                    case F::Hz:
                        return value < 10 ? fmt::format("{:.2f} Hz", value)
                                          : fmt::format("{:.1f} Hz", value);
                    case F::Shape: return kLfoShapeNames[toIndex(value, skan::kNumLfoShapes - 1)];
                    case F::Sync: return value >= 0.5f ? "Tempo" : "Free";
                    case F::Retrig: return value >= 0.5f ? "On note" : "Free run";
                    case F::Dest:
                        return kLfoDestinationNames[toIndex(value, skan::kNumLfoDestinations - 1)];
                    case F::Depth: {
                        const int destination = toIndex(patch.getParamValue(id - 1).value_or(0.0f),
                                                        skan::kNumLfoDestinations - 1);
                        return formatDepth(value, destination == skan::MOD_TARGET_PITCH + 1);
                    }
                    case F::EnvPitch: return formatDepth(value, true);
                    case F::EnvDepth: return formatDepth(value, false);
                    default: return {};
                }
            };
    }
    return p;
}

#ifdef SKAN_ROUTED
#ifdef SKAN_DIRECT
#include "skan_controls.h"
#else
#include "legacy_controls.h"
#endif
using HostId = routed::Id;
constexpr int kHostCount = routed::kCount;
constexpr int kAttackId = routed::kEnv;
constexpr const char* kSourceName = "Load WAV";
#ifdef SKAN_DIRECT
constexpr const char* kSourceSection = "Engine";
constexpr const char* kSourceShort = "Engine";
#else
constexpr const char* kSourceSection = "Samples";
constexpr const char* kSourceShort = "Samples";
#endif
constexpr const char* kFourthGroup = "Reverb";
constexpr const char* kFourthName = "Reverb";
constexpr const char* kFourthShort = "Reverb";
#else
using HostId = SkanParamId;
constexpr int kHostCount = kSkanParamCount;
constexpr int kAttackId = static_cast<int>(SkanParamId::kAttack);
constexpr const char* kSourceName = "Source";
constexpr const char* kSourceSection = "Grain Oscillator";
constexpr const char* kSourceShort = "Osc";
constexpr const char* kFourthGroup = "Amp";
constexpr const char* kFourthName = "Amp Envelope";
constexpr const char* kFourthShort = "Amp Env";
#endif

} // namespace

class SkanSynthVoice : public sdk::CustomSynthVoice<SkanSynthVoice, HostId>
{
  public:
    explicit SkanSynthVoice(int voiceIdx = 0)
      : engine(voiceIdx)
    {
#ifdef SKAN_ROUTED
        // CE calls only voice 0 after summing the part. Use the host arena
        // during construction; exhaustion degrades to dry audio.
#ifdef SKAN_DIRECT
        routing.owner = voiceIdx == 0;
#endif
        if (voiceIdx == 0) reverb.reset(new (std::nothrow) skan::Reverb);
#endif
    }

#ifdef SKAN_ROUTED
    void renderPostProcessAudio(const InstrumentVoiceContext&, AudioBufferStereoRef out) final
    {
        if (reverb) reverb->Process(out[0].data(), out[1].data(), out[0].size(), space);
    }
#endif

    /// True from note-on until the amp envelope has finished its release.
    /// SKAN.psyn is packaged with --supports-idle-sleep 1 on that basis.
    bool isActive() final { return engine.active(); }

    /// Called by the firmware for an idle voice when the patch's Voice Sleep
    /// is Off (SKAN.psyn is packaged with --has-voice-tick-idle 1): keeps
    /// free-running LFOs moving through silence. With Voice Sleep On the
    /// firmware calls nothing at all while the part is idle, so a
    /// free-running LFO pauses there and carries on from the same phase.
    void tickIdle(const InstrumentVoiceContext& ctx) final
    {
        engine.TickIdle(static_cast<int>(kAudioBufferSize), ctx.tempo);
    }

    void reset() final
    {
        engine.Reset();
#ifdef SKAN_ROUTED
        if (reverb) reverb->Reset();
#endif
        std::fill(lastGraphSamples.begin(), lastGraphSamples.end(), 0.0f);
    }

    void onNoteOn(const InstrumentVoiceContext& /*ctx*/,
                  note_t note,
                  float velocity,
                  bool isLegatoStep) final
    {
        engine.NoteOn(static_cast<float>(note), velocity, isLegatoStep);
    }

    void onNoteOff(const InstrumentVoiceContext& /*ctx*/, note_t /*note*/) final
    {
        engine.NoteOff();
    }

    void renderVoiceAudio(const InstrumentVoiceContext& ctx,
                          AudioBufferStereoRef outputBuffer) final
    {
        auto outLeft = outputBuffer[0];
        auto outRight = outputBuffer[1];

        if (!engine.active())
        {
            // A host that renders idle voices instead of calling tickIdle().
            engine.TickIdle(static_cast<int>(outLeft.size()), ctx.tempo);
            std::fill(outLeft.begin(), outLeft.end(), 0.0f);
            std::fill(outRight.begin(), outRight.end(), 0.0f);
            std::fill(lastGraphSamples.begin(), lastGraphSamples.end(), 0.0f);
            return;
        }

        engine.SetPitchBend(pitchBendSemitones);

        // Inspect SampleSlot 0 ("Source") once per audio block. Everything the
        // grains read this block is bounds-checked against this view.
        skan::SampleView view;
        const Sample* sample = getActiveSample();
        if (sample != nullptr)
        {
            view = skan::SampleView::Make(sample->data.data(),
                                          static_cast<uint32_t>(sample->data.size()),
                                          sample->format.channels,
                                          sample->format.sampleRate,
                                          static_cast<int>(sample->basePitch),
                                          sdk::kSampleRate);
        }

        engine.Render(view,
                      outLeft.data(),
                      outRight.data(),
                      static_cast<int>(outLeft.size()),
                      ctx.tempo);

        for (size_t i = 0; i < outLeft.size(); ++i)
        {
            lastGraphSamples[i] = 0.5f * (outLeft[i] + outRight[i]);
        }
    }

    /// Overload the .psyn bridge calls (same forwarding as the SDK reference
    /// engines). SKAN renders no aux sends.
    void renderVoiceAudio(const InstrumentVoiceContext& ctx,
                          [[maybe_unused]] std::optional<AudioBufferStereoRef> inputBuffer,
                          AudioBufferStereoRef outputBuffer,
                          std::span<AudioBufferRef> /*auxOutBuffer*/) final
    {
        renderVoiceAudio(ctx, outputBuffer);
    }

    void renderGraph(std::span<float> points) override
    {
        for (size_t i = 0; i < points.size(); ++i)
        {
            const size_t srcIdx =
              (i * lastGraphSamples.size()) / std::max<size_t>(1, points.size());
            points[i] = std::clamp(lastGraphSamples[srcIdx], -1.0f, 1.0f);
        }
    }

    /// Shift + Randomize Patch. Keeps tuning (Pitch / Fine), Volume and the
    /// Trigger mode untouched so a randomized patch stays playable in key.
    /// The LFOs and mod envelopes are left as the user set them.
    static void randomizePatch(Patch& patch, uint32_t seed)
    {
        psyn::Rng rng(seed);
        auto set = [&](SkanParamId id, float val)
        {
            const int host = *id >= *SkanParamId::kAttack && *id <= *SkanParamId::kRelease
                ? kAttackId + *id - *SkanParamId::kAttack : *id;
            patch.setParamValue(host, val, Patch::ParamChangeSource::kPatchAssign);
        };

        const bool cloud = rng.chance(0.5f);

        set(SkanParamId::kPosition, rng.range(0.0f, 0.9f));
        set(SkanParamId::kSize, cloud ? rng.expRange(0.02f, 0.25f) : rng.expRange(0.12f, 1.2f));
        set(SkanParamId::kDensity, cloud ? rng.expRange(20.0f, 110.0f) : rng.expRange(2.0f, 24.0f));
        set(SkanParamId::kTexture, rng.range(0.3f, 0.9f));

        set(SkanParamId::kPositionRandom, rng.chance(0.3f) ? 0.0f : rng.range(0.02f, 0.8f));
        set(SkanParamId::kSizeRandom, rng.chance(0.5f) ? 0.0f : rng.range(0.05f, 0.6f));
        set(SkanParamId::kPitchRandom, rng.chance(0.7f) ? 0.0f : rng.range(0.01f, 0.2f));
        set(SkanParamId::kJitter, rng.range(0.0f, 1.0f));
        set(SkanParamId::kSpread, rng.range(0.2f, 1.0f));
        set(SkanParamId::kScan, rng.chance(0.5f) ? 0.0f : rng.range(-1.0f, 1.0f));

        set(SkanParamId::kCutoff,
            rng.chance(0.4f) ? 16000.0f : rng.expRange(400.0f, 9000.0f));
        set(SkanParamId::kResonance, rng.range(0.0f, 0.6f));
        set(SkanParamId::kKeyTrack, rng.range(0.0f, 0.6f));

        set(SkanParamId::kAttack, cloud ? rng.expRange(0.005f, 0.4f) : rng.expRange(0.05f, 2.0f));
        set(SkanParamId::kDecay, rng.expRange(0.2f, 2.5f));
        set(SkanParamId::kSustain, rng.range(0.5f, 1.0f));
        set(SkanParamId::kRelease, rng.expRange(0.15f, 3.5f));

        set(SkanParamId::kDirection, static_cast<float>(rng.choice({ 0, 0, 0, 1, 2 })));
    }

    static void createMetadata(const Patch& patch, Patch::Metadata& metadata)
    {
        using namespace polysynth::sdk;

        static_assert(enumutil::EnumMax<HostId>::value + 1 == kHostCount);
        metadata.params.resize(kHostCount);
        metadata.params.shrink_to_fit();

        if (paramHandlers.empty())
        {
            paramHandlers.resize(kHostCount);
            installHandlers(std::make_index_sequence<kHostCount>{});
        }

        // One SampleSlot ("Source") - requires --has-sample-slots 1 in psyn_builder.py.
        // No default sample path, exactly like the SDK's reference engine: the
        // built-in tone plays until the user picks a sample.
        metadata.sampleSlots.push_back({
          .displayName = kSourceName,
          .type = Patch::Metadata::SampleSlot::Type::kSample,
          .section = 0,
          .subsection = 0,
          .defaultSamplePath = "",
        });

        for (int id = 0; id < kHostCount; ++id)
        {
#ifdef SKAN_ROUTED
            metadata.params[id] = routed::describe(id);
#else
            metadata.params[id] = definition(id);
#endif
        }

        // =====================================================================
        // Editor Layouts
        //
        // Tracker Patch Editor: a 4x4 grid of tiles, sections first, then the
        // 7 macro tiles (6 user macros + Velocity). 9 sections + 7 = 16, so
        // this is the most sections that keep every macro tile. The tile's
        // icon and label come from substrings of the section name
        // (SynthPatchEditor.cpp): "Grain Oscillator" -> Osc, "Grain" -> gear
        // + shortName, "Filter", "Amp Envelope" -> Amp Env, "Voice" -> gear,
        // "LFO n" -> LFO 1 / LFO 2, "Mod Envelope n" -> Env 1 / Env 2. The
        // firmware adds its Voice Sleep switch to the section named "Voice".
        // =====================================================================
        using Element = EditorElement;
        const auto param = [](SkanParamId id)
        { return Element{ .type = Element::Type::kParam, .id = *id }; };
        const auto run = [](SkanParamId first, int count)
        {
            std::vector<Element> elements;
            for (int i = 0; i < count; ++i)
            {
                elements.push_back(Element{ .type = Element::Type::kParam, .id = *first + i });
            }
            return elements;
        };

        const std::vector<Element> sourceElements = {
            { .type = Element::Type::kSampleSlot, .id = 0 },
            param(SkanParamId::kPosition),
            param(SkanParamId::kPositionRandom),
            param(SkanParamId::kScan),
            param(SkanParamId::kDirection),
        };
        const std::vector<Element> grainElements = {
            param(SkanParamId::kSize),    param(SkanParamId::kSizeRandom),
            param(SkanParamId::kDensity), param(SkanParamId::kJitter),
            param(SkanParamId::kTexture), param(SkanParamId::kPitch),
            param(SkanParamId::kFine),    param(SkanParamId::kPitchRandom),
        };
        const std::vector<Element> filterElements = run(SkanParamId::kCutoff, 3);

#ifndef SKAN_ROUTED
        const std::vector<Element> fourthElements = run(SkanParamId::kAttack, 4);
#endif
        const std::vector<Element> voiceElements = {
            param(SkanParamId::kTrigger),
            param(SkanParamId::kSpread),
            param(SkanParamId::kVolume),
        };
#ifdef SKAN_ROUTED
        const auto controls = [](int first, int count) {
            std::vector<Element> result;
            for (int id = first; id < first + count; ++id)
                result.push_back({.type = Element::Type::kParam, .id = id});
            return result;
        };
        auto fourthElements = controls(routed::kReverb, 4);
        fourthElements.push_back({.type = Element::Type::kParam, .id = routed::kShimmer});
        fourthElements.push_back({.type = Element::Type::kParam, .id = routed::kFreeze});
        const auto lfo1Elements = controls(routed::kLfo, 8);
        const auto lfo2Elements = controls(routed::kLfo + 8, 8);
        const auto env1Elements = controls(routed::kEnv, 8);
        const auto env2Elements = controls(routed::kEnv + 8, 8);
#else
        const std::vector<Element> lfo1Elements = run(SkanParamId::kLfo1Rate, kLfoParamCount);
        const std::vector<Element> lfo2Elements = run(SkanParamId::kLfo2Rate, kLfoParamCount);
        const std::vector<Element> env1Elements = run(SkanParamId::kEnv1Attack, kEnvParamCount);
        const std::vector<Element> env2Elements = run(SkanParamId::kEnv2Attack, kEnvParamCount);
#endif

#ifdef SKAN_DIRECT
        // The selected tile is cached until the player changes tiles.
        // Keep Mode and Load WAV at fixed indices. Re-enter Engine after
        // changing Mode to refresh the grain-only rows below them.
        const bool slicing = routed::isSlice(patch);
        auto& params = metadata.params;
        const auto byMode = [&](SkanParamId id, const char* label, auto format) {
            auto& p = params[*id];
            if (slicing) p.displayName = label;
            // Bridge formatters are shared. Select on the actual patch, never
            // on whichever part most recently rebuilt its metadata.
            auto grain = p.valueFormatter;
            p.valueFormatter = [grain, format](const Patch& part, float v) -> std::string {
                return routed::isSlice(part) ? format(v) : grain(part, v);
            };
        };
        byMode(SkanParamId::kPosition, "Slice", [](float v) {
            return fmt::format("{} / 16", skan::BeatSlice::Index(v) + 1);
        });
        byMode(SkanParamId::kDensity, "Repeat", [](float v) {
            return fmt::format("1/{}", skan::BeatSlice::Division(v));
        });
        byMode(SkanParamId::kSize, "Gate", [](float v) {
            return fmt::format("{:.0f} %", skan::BeatSlice::Gate(v) * 100);
        });
        using Id = SkanParamId;
        using Rows = std::vector<Element>;
        auto append = [&](Rows& rows, Id id, skan::Destination dest) {
            rows.push_back(param(id));
            // Env 1/2 then LFO 1/2, including on the Amp row after Volume.
            for (int group : {2,3,0,1}) {
                const int target = static_cast<int>(dest);
                const int slot = routed::depthId(patch,group,target);
                if (slot < routed::kDirect)
                    params[routed::directId(group,target)].displayName = "Reserved";
                params[slot].displayName = routed::depthLabel(group,target,slicing);
                rows.push_back({.type = Element::Type::kParam, .id = slot});
            }
        };
        using D = skan::Destination;
        Rows engineTile{param(Id::kTrigger), sourceElements[0]}, play, tuning, filter, mixer;
        if (!slicing) {
            append(engineTile,Id::kPositionRandom,D::PosRandom);
            append(engineTile,Id::kSizeRandom,D::SizeRandom);
            append(engineTile,Id::kJitter,D::Jitter);
        }
        append(play,Id::kPosition,D::Position);
        if (slicing) {
            append(play,Id::kDensity,D::Density);
            append(play,Id::kSize,D::Size);
            play.push_back(param(Id::kDirection));
        } else {
            append(play,Id::kScan,D::Scan);
            play.push_back(param(Id::kDirection));
            append(play,Id::kSize,D::Size);
            append(play,Id::kDensity,D::Density);
            append(play,Id::kTexture,D::Texture);
        }
        append(tuning,Id::kPitch,D::Pitch);
        append(tuning,Id::kFine,D::Fine);
        if (!slicing) append(tuning,Id::kPitchRandom,D::PitchRandom);
        append(filter,Id::kCutoff,D::Cutoff);
        append(filter,Id::kResonance,D::Resonance);
        filter.push_back(param(Id::kKeyTrack));
        append(mixer,Id::kVolume,D::Amp);
        if (!slicing) append(mixer,Id::kSpread,D::Spread);
        auto shapes = [&](int start) {
            auto pair = controls(start,4);
            for (int id = start+8; id < start+12; ++id)
                pair.push_back({.type = Element::Type::kParam,.id = id});
            return pair;
        };
        metadata.layoutFlat = Patch::Metadata::EditorLayout{
            .sections = {
              { .name = kSourceSection, .shortName = kSourceShort, .elements = engineTile },
              { .name = "Play Shaper", .shortName = "Play", .elements = play },
              { .name = "Oscillator", .shortName = "Pitch", .elements = tuning },
              { .name = "Filter", .shortName = "Filter", .elements = filter },
              { .name = "Reverb FX", .shortName = "Reverb", .elements = fourthElements },
              { .name = "Amp Mixer", .shortName = "Amp", .elements = mixer },
              { .name = "Envelopes", .shortName = "ENVs", .elements = shapes(routed::kEnv) },
              { .name = "LFOs", .shortName = "LFOs", .elements = shapes(routed::kLfo) },
            },
        };

#else
        metadata.layoutFlat = Patch::Metadata::EditorLayout{
            .sections = {
              { .name = kSourceSection, .shortName = kSourceShort, .elements = sourceElements },
              { .name = "Grain", .shortName = "Grain", .elements = grainElements },
              { .name = "Filter", .shortName = "Filter", .elements = filterElements },
              { .name = kFourthName, .shortName = kFourthShort, .elements = fourthElements },
              { .name = "Voice", .shortName = "Voice", .elements = voiceElements },
              { .name = "LFO 1", .shortName = "LFO 1", .elements = lfo1Elements },
              { .name = "LFO 2", .shortName = "LFO 2", .elements = lfo2Elements },
              { .name = "Mod Envelope 1", .shortName = "Env 1", .elements = env1Elements },
              { .name = "Mod Envelope 2", .shortName = "Env 2", .elements = env2Elements },
            },
        };

#endif
        // Polyend Synth: sections of 3x3 pages (at most 9 knobs per page).
        metadata.layout33 = Patch::Metadata::EditorLayout{
            .sections = {
              {
                .name = "Grain Oscillator",
                .shortName = "Grain",
                .subsections = {
                  { .name = "Source", .elements = sourceElements },
                  { .name = "Grain", .elements = grainElements },
                  { .name = "Voice", .elements = voiceElements },
                },
              },
              {
                .name = "Filter",
                .shortName = "Filter",
                .subsections = {
                  { .name = "Low-Pass", .elements = filterElements },
                },
              },
              {
                .name = kFourthName,
                .shortName = kFourthShort,
                .subsections = {
                  { .name = kFourthGroup, .elements = fourthElements },
                },
              },
              {
                .name = "LFO",
                .shortName = "LFO",
                .subsections = {
                  { .name = "LFO 1", .elements = lfo1Elements },
                  { .name = "LFO 2", .elements = lfo2Elements },
                },
              },
              {
                .name = "Mod Envelope",
                .shortName = "Mod Env",
                .subsections = {
                  { .name = "Env 1", .elements = env1Elements },
                  { .name = "Env 2", .elements = env2Elements },
                },
              },
            },
        };

        metadata.layout23 = metadata.layoutFlat;

        // =====================================================================
        // Default Performance Macros (6 user macros)
        // =====================================================================
        metadata.initDefaultMacros = [](auto& macros)
        {
            macros[0] = Patch::Metadata::Macro{
                .displayName = "Position",
                .modifiers = {
                  { *SkanParamId::kPosition, 1.0f },
                },
                .bipolar = false,
            };
            macros[1] = Patch::Metadata::Macro{
                .displayName = "Scatter",
                .modifiers = {
                  { *SkanParamId::kPositionRandom, 0.8f },
                  { *SkanParamId::kSizeRandom, 0.4f },
                  { *SkanParamId::kJitter, 0.6f },
                },
                .bipolar = false,
            };
            macros[2] = Patch::Metadata::Macro{
                .displayName = "Cloud",
                .modifiers = {
                  { *SkanParamId::kDensity, 0.5f },
                  { *SkanParamId::kSize, -0.3f },
                },
                .bipolar = true,
            };
            macros[3] = Patch::Metadata::Macro{
                .displayName = "Filter",
                .modifiers = {
                  { *SkanParamId::kCutoff, -0.7f },
                  { *SkanParamId::kResonance, 0.4f },
                },
                .bipolar = false,
            };
            macros[4] = Patch::Metadata::Macro{
                .displayName = "Shimmer",
                .modifiers = {
                  { *SkanParamId::kPitchRandom, 0.5f },
                  { *SkanParamId::kSpread, 0.5f },
                },
                .bipolar = false,
            };
            macros[5] = Patch::Metadata::Macro{
                .displayName = "Bloom",
                .modifiers = {
                  { kAttackId, 0.5f },
                  { kAttackId + 3, 0.5f },
                },
                .bipolar = true,
            };
        };

        metadata.outputChannels = Patch::Metadata::OutputChannels::kStereo;
    }

  private:
    // The SDK requires stateless callbacks: specialize just the row index.
    template<size_t... I>
    static void installHandlers(std::index_sequence<I...>)
    {
        ((paramHandlers[I] = [](SkanSynthVoice& voice, Patch::optional_paramvalue_t value)
            {
#ifdef SKAN_ROUTED
#ifdef SKAN_DIRECT
                if constexpr (I >= routed::kSavedSleep ||
                              (I >= routed::kLfo && I < routed::kShimmer &&
                               (I - routed::kLfo) % routed::kStride >= 4)) {
                    voice.routing.apply(voice.engine, voice.getPatch(), I, *value);
                } else {
                    routed::set(voice.engine, voice.space, I, *value);
                }
#else
                routed::set(voice.engine, voice.space, I, *value);
#endif
#else
                skan::ApplyParam(voice.engine.params, skan::kSpecs[I], *value);
#endif
            }), ...);
    }

    /// Safely fetch SampleSlot 0 if loaded and ready.
    const Sample* getActiveSample() const
    {
        const Patch* p = getPatch();
        if (p == nullptr)
        {
            return nullptr;
        }
        const Sample* s = p->getSample(0);
        if (s == nullptr || !s->ready || s->data.empty() || s->format.channels < 1)
        {
            return nullptr;
        }
        return s;
    }

    skan::Engine engine;
#ifdef SKAN_ROUTED
#ifdef SKAN_DIRECT
    routed::DirectRouting routing;
#endif
    skan::Space space;
    std::unique_ptr<skan::Reverb> reverb;
#endif
    std::array<float, kAudioBufferSize> lastGraphSamples{};
};

} // namespace polysynth

PSYN_REGISTER_CPP_VOICE(polysynth::SkanSynthVoice)
