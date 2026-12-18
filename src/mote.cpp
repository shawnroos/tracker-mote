/**
 * MOTE - granular sample synth engine for Polyend Tracker CE (.psyn)
 *
 * Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
 *
 * Load a sample into the "Source" slot and play it as a granular texture:
 * each voice runs its own grain scheduler and grain pool reading the shared,
 * read-only sample. The grain engine (src/dsp/) is adapted from the granular
 * processor of a Eurorack texture synthesizer by Emilie Gillet (MIT License);
 * see README.md "Attribution" and the header of each file in src/dsp/.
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

#include "mote_engine.h"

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
///   * add new parameters at the END only, each with a default that leaves
///     an old patch sounding as it did;
///   * which tile a parameter is shown on is free to change (the layouts
///     below refer to ids, patches do not store layouts).
/// `make verify` enforces this: tools/mote_params.py holds the golden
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
/// or default without redoing that argument (README "Patch compatibility").
enum class MoteParamId : int
{
    // 0.1.0 page 1: Grain Oscillator (Source slot + 6 knobs)
    kPosition = 0,
    kSize,
    kDensity,
    kPitch,
    kFine,
    kTexture,

    // Page 2: Modulation (6 knobs)
    kPositionRandom,
    kSizeRandom,
    kPitchRandom,
    kJitter,
    kSpread,
    kScan,

    // Page 3: Filter (3 knobs)
    kCutoff,
    kResonance,
    kKeyTrack,

    // Page 4: Amp Envelope (4 knobs)
    kAttack,
    kDecay,
    kSustain,
    kRelease,

    // Page 5: Voice (3 knobs + host-injected Voice Sleep)
    kTrigger,
    kDirection,
    kVolume,

    // ---- added in 0.2.0 (ids 22-51) ------------------------------------
    // LFO 1 (kLfo1Rate must stay id 22, see above)
    kLfo1Rate = 22,
    kLfo1Shape,
    kLfo1Sync,
    kLfo1Retrigger,
    kLfo1Destination,
    kLfo1Depth,

    // LFO 2
    kLfo2Rate,
    kLfo2Shape,
    kLfo2Sync,
    kLfo2Retrigger,
    kLfo2Destination,
    kLfo2Depth,

    // Mod Envelope 1: ADSR + one depth per target
    kEnv1Attack,
    kEnv1Decay,
    kEnv1Sustain,
    kEnv1Release,
    kEnv1ToPosition,
    kEnv1ToSize,
    kEnv1ToTexture,
    kEnv1ToPitch,
    kEnv1ToDensity,

    // Mod Envelope 2
    kEnv2Attack,
    kEnv2Decay,
    kEnv2Sustain,
    kEnv2Release,
    kEnv2ToPosition,
    kEnv2ToSize,
    kEnv2ToTexture,
    kEnv2ToPitch,
    kEnv2ToDensity,
};

constexpr int kMoteParamCount = 52;
constexpr int kMoteParamCountV010 = 22;
constexpr int kLfoParamCount = 6;
constexpr int kEnvParamCount = 9;

static_assert(static_cast<int>(MoteParamId::kVolume) == kMoteParamCountV010 - 1,
              "ids 0-21 are frozen (Mote 0.1.0)");
static_assert(static_cast<int>(MoteParamId::kLfo1Rate) == kMoteParamCountV010,
              "kLfo1Rate must be the id a 0.1.0 patch stores Voice Sleep at");
static_assert(static_cast<int>(MoteParamId::kLfo2Rate) ==
                static_cast<int>(MoteParamId::kLfo1Rate) + kLfoParamCount &&
              static_cast<int>(MoteParamId::kEnv2Attack) ==
                static_cast<int>(MoteParamId::kEnv1Attack) + kEnvParamCount,
              "the two LFOs and the two envelopes use the same parameter order");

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

constexpr const char* kLfoShapeNames[mote::kNumLfoShapes] = {
    "Sine", "Triangle", "Saw", "Square", "S&H", "Smooth Rnd",
};
constexpr const char* kLfoDestinationNames[mote::kNumLfoDestinations] = {
    "Off", "Position", "Size", "Texture", "Pitch", "Density",
};
constexpr const char* kModTargetNames[mote::kNumModTargets] = {
    "Position", "Size", "Texture", "Pitch", "Density",
};

/// A modulation depth (-1..1) as the user reads it: semitones for Pitch,
/// percent of the knob's travel for everything else.
inline std::string formatDepth(float value, bool pitch)
{
    if (pitch)
    {
        return fmt::format("{:+.1f} st", value * mote::kModPitchSemitones);
    }
    return fmt::format("{:+.0f} %", value * 100.0f);
}

} // namespace

class MoteSynthVoice : public sdk::CustomSynthVoice<MoteSynthVoice, MoteParamId>
{
  public:
    explicit MoteSynthVoice(int voiceIdx = 0)
      : engine(voiceIdx)
    {
    }

    /// True from note-on until the amp envelope has finished its release.
    /// MOTE.psyn is packaged with --supports-idle-sleep 1 on that basis.
    bool isActive() final { return engine.active(); }

    /// Called by the firmware for an idle voice when the patch's Voice Sleep
    /// is Off (MOTE.psyn is packaged with --has-voice-tick-idle 1): keeps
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
        mote::SampleView view;
        const Sample* sample = getActiveSample();
        if (sample != nullptr)
        {
            view = mote::SampleView::Make(sample->data.data(),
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
    /// engines). Mote renders no aux sends.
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
        auto set = [&](MoteParamId id, float val)
        { patch.setParamValue(*id, val, Patch::ParamChangeSource::kPatchAssign); };

        const bool cloud = rng.chance(0.5f);

        set(MoteParamId::kPosition, rng.range(0.0f, 0.9f));
        set(MoteParamId::kSize, cloud ? rng.expRange(0.02f, 0.25f) : rng.expRange(0.12f, 1.2f));
        set(MoteParamId::kDensity, cloud ? rng.expRange(20.0f, 110.0f) : rng.expRange(2.0f, 24.0f));
        set(MoteParamId::kTexture, rng.range(0.3f, 0.9f));

        set(MoteParamId::kPositionRandom, rng.chance(0.3f) ? 0.0f : rng.range(0.02f, 0.8f));
        set(MoteParamId::kSizeRandom, rng.chance(0.5f) ? 0.0f : rng.range(0.05f, 0.6f));
        set(MoteParamId::kPitchRandom, rng.chance(0.7f) ? 0.0f : rng.range(0.01f, 0.2f));
        set(MoteParamId::kJitter, rng.range(0.0f, 1.0f));
        set(MoteParamId::kSpread, rng.range(0.2f, 1.0f));
        set(MoteParamId::kScan, rng.chance(0.5f) ? 0.0f : rng.range(-1.0f, 1.0f));

        set(MoteParamId::kCutoff,
            rng.chance(0.4f) ? 16000.0f : rng.expRange(400.0f, 9000.0f));
        set(MoteParamId::kResonance, rng.range(0.0f, 0.6f));
        set(MoteParamId::kKeyTrack, rng.range(0.0f, 0.6f));

        set(MoteParamId::kAttack, cloud ? rng.expRange(0.005f, 0.4f) : rng.expRange(0.05f, 2.0f));
        set(MoteParamId::kDecay, rng.expRange(0.2f, 2.5f));
        set(MoteParamId::kSustain, rng.range(0.5f, 1.0f));
        set(MoteParamId::kRelease, rng.expRange(0.15f, 3.5f));

        set(MoteParamId::kDirection, static_cast<float>(rng.choice({ 0, 0, 0, 1, 2 })));
    }

    static void createMetadata(const Patch& /*patch*/, Patch::Metadata& metadata)
    {
        using namespace polysynth::sdk;

        static_assert(enumutil::EnumMax<MoteParamId>::value + 1 == kMoteParamCount,
                      "MoteParamId and kMoteParamCount are out of sync");

        metadata.params.resize(kMoteParamCount);
        metadata.params.shrink_to_fit();

        if (paramHandlers.empty())
        {
            paramHandlers.resize(kMoteParamCount);
        }

        // One SampleSlot ("Source") - requires --has-sample-slots 1 in psyn_builder.py.
        // No default sample path, exactly like the SDK's reference engine: the
        // built-in tone plays until the user picks a sample.
        metadata.sampleSlots.push_back({
          .displayName = "Source",
          .type = Patch::Metadata::SampleSlot::Type::kSample,
          .section = 0,
          .subsection = 0,
          .defaultSamplePath = "",
        });

        ParamHelper<MoteSynthVoice> helper(metadata, paramHandlers);

        // The comments below name the 0.1.0 pages, in id order. Where each
        // parameter is shown today is decided by the layouts further down.
        // =====================================================================
        // Page 1: Grain Oscillator
        // =====================================================================
        helper.addParam(
          *MoteParamId::kPosition,
          {
            .displayName = "Position",
            .defaultValue = 0.25f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kOscParam0,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            { return fmt::format("{:.1f} %", value * 100.0f); },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.position = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kSize,
          {
            .displayName = "Size",
            .defaultValue = 0.15f,
            .minValue = 0.008f,
            .maxValue = 4.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = *MidiCCs::kOscParam0 + 1,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            {
                return (value < 1.0f) ? fmt::format("{:.0f} ms", value * 1000.0f)
                                      : fmt::format("{:.2f} s", value);
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.size = std::clamp(*val, 0.008f, 4.0f); });

        helper.addParam(
          *MoteParamId::kDensity,
          {
            .displayName = "Density",
            .defaultValue = 16.0f,
            .minValue = 0.25f,
            .maxValue = 120.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = *MidiCCs::kOscParam0 + 2,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            {
                return (value < 10.0f) ? fmt::format("{:.2f} Hz", value)
                                       : fmt::format("{:.1f} Hz", value);
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.density = std::clamp(*val, 0.25f, 120.0f); });

        helper.addParam(
          *MoteParamId::kPitch,
          {
            .displayName = "Pitch",
            .defaultValue = 0.0f,
            .minValue = -24.0f,
            .maxValue = 24.0f,
            .midiCC = *MidiCCs::kOscParam0 + 3,
            .valueFormatter = createSemitoneFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          {
              const float v = std::clamp(*val, -24.0f, 24.0f);
              voice.engine.params.pitch =
                static_cast<float>(static_cast<int>(v + (v >= 0.0f ? 0.5f : -0.5f)));
          });

        helper.addParam(
          *MoteParamId::kFine,
          {
            .displayName = "Fine",
            .defaultValue = 0.0f,
            .minValue = -100.0f,
            .maxValue = 100.0f,
            .midiCC = *MidiCCs::kOscParam0 + 4,
            .valueFormatter = createCentsFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.fine = std::clamp(*val, -100.0f, 100.0f); });

        helper.addParam(
          *MoteParamId::kTexture,
          {
            .displayName = "Texture",
            .defaultValue = 0.66f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kOscParam0 + 5,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            {
                // Grain envelope shape: box -> decay -> bell -> swell.
                const char* shape = (value < 0.17f)   ? "Box"
                                    : (value < 0.5f)  ? "Decay"
                                    : (value < 0.84f) ? "Bell"
                                                      : "Swell";
                return fmt::format("{} {:.0f}", shape, value * 100.0f);
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.texture = std::clamp(*val, 0.0f, 1.0f); });

        // =====================================================================
        // Page 2: Modulation (randomization and motion)
        // =====================================================================
        helper.addParam(
          *MoteParamId::kPositionRandom,
          {
            .displayName = "Pos Random",
            .defaultValue = 0.1f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kOscParam0 + 6,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.position_random = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kSizeRandom,
          {
            .displayName = "Size Random",
            .defaultValue = 0.0f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kOscParam0 + 7,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.size_random = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kPitchRandom,
          {
            .displayName = "Pitch Random",
            .defaultValue = 0.0f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .editCurve = Patch::Metadata::Param::Curve::kPower,
            .midiCC = *MidiCCs::kOscParam0 + 8,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            { return fmt::format("{:.1f} st", value * 24.0f); },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.pitch_random = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kJitter,
          {
            .displayName = "Jitter",
            .defaultValue = 0.2f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kOscParam0 + 9,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.jitter = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kSpread,
          {
            .displayName = "Stereo Spread",
            .defaultValue = 0.5f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kOscParam0 + 10,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.spread = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kScan,
          {
            .displayName = "Scan",
            .defaultValue = 0.0f,
            .minValue = -2.0f,
            .maxValue = 2.0f,
            .midiCC = *MidiCCs::kOscParam0 + 11,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            {
                if (value > -0.005f && value < 0.005f) return std::string("Frozen");
                return fmt::format("{:+.0f} %", value * 100.0f);
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          {
              const float v = std::clamp(*val, -2.0f, 2.0f);
              voice.engine.params.scan = (v > -0.005f && v < 0.005f) ? 0.0f : v;
          });

        // =====================================================================
        // Page 3: Filter (12 dB/oct low-pass)
        // =====================================================================
        helper.addParam(
          *MoteParamId::kCutoff,
          {
            .displayName = "Cutoff",
            .defaultValue = 16000.0f,
            .minValue = 40.0f,
            .maxValue = 16000.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponentialSteep,
            .midiCC = *MidiCCs::kFilterCutoff,
            .valueFormatter = createFrequencyFormatter(16000.0f),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.cutoff = std::clamp(*val, 40.0f, 16000.0f); });

        helper.addParam(
          *MoteParamId::kResonance,
          {
            .displayName = "Resonance",
            .defaultValue = 0.1f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kFilterResonance,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.resonance = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kKeyTrack,
          {
            .displayName = "Key Track",
            .defaultValue = 0.0f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.key_track = std::clamp(*val, 0.0f, 1.0f); });

        // =====================================================================
        // Page 4: Amp Envelope (ADSR)
        // =====================================================================
        helper.addParam(
          *MoteParamId::kAttack,
          {
            .displayName = "Amp Attack",
            .defaultValue = 0.02f,
            .minValue = 0.002f,
            .maxValue = 6.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = *MidiCCs::kAmpEnvAttack,
            .valueFormatter = createTimeFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.attack = std::clamp(*val, 0.002f, 6.0f); });

        helper.addParam(
          *MoteParamId::kDecay,
          {
            .displayName = "Amp Decay",
            .defaultValue = 0.5f,
            .minValue = 0.005f,
            .maxValue = 6.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = *MidiCCs::kAmpEnvDecay,
            .valueFormatter = createTimeFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.decay = std::clamp(*val, 0.005f, 6.0f); });

        helper.addParam(
          *MoteParamId::kSustain,
          {
            .displayName = "Amp Sustain",
            .defaultValue = 1.0f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = *MidiCCs::kAmpEnvSustain,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.sustain = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          *MoteParamId::kRelease,
          {
            .displayName = "Amp Release",
            .defaultValue = 0.6f,
            .minValue = 0.01f,
            .maxValue = 8.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = *MidiCCs::kAmpEnvRelease,
            .valueFormatter = createTimeFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.release = std::clamp(*val, 0.01f, 8.0f); });

        // =====================================================================
        // Page 5: Voice
        // =====================================================================
        helper.addParam(
          *MoteParamId::kTrigger,
          {
            .displayName = "Trigger",
            .defaultValue = 1,
            .minValue = 0,
            .maxValue = 1,
            .isEnum = true,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            { return std::string(value >= 0.5f ? "Retrig" : "Free"); },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          {
              voice.engine.params.trigger_mode =
                (*val >= 0.5f) ? mote::TRIGGER_MODE_RETRIG : mote::TRIGGER_MODE_FREE;
          });

        helper.addParam(
          *MoteParamId::kDirection,
          {
            .displayName = "Direction",
            .defaultValue = 0,
            .minValue = 0,
            .maxValue = 2,
            .isEnum = true,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            {
                if (value < 0.5f) return std::string("Forward");
                if (value < 1.5f) return std::string("Reverse");
                return std::string("Both");
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          {
              voice.engine.params.direction = (*val < 0.5f)   ? mote::GRAIN_DIRECTION_FORWARD
                                              : (*val < 1.5f) ? mote::GRAIN_DIRECTION_REVERSE
                                                              : mote::GRAIN_DIRECTION_BOTH;
          });

        helper.addParam(
          *MoteParamId::kVolume,
          {
            .displayName = "Volume",
            .defaultValue = 1.0f,
            .minValue = 0.0f,
            .maxValue = 2.0f,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.volume = std::clamp(*val, 0.0f, 2.0f); });

        // =====================================================================
        // Added in 0.2.0: two LFOs and two modulation envelopes (ids 22-51)
        // =====================================================================
        addLfoParams<0>(helper, *MoteParamId::kLfo1Rate, *MidiCCs::kLfo1Frequency);
        addLfoParams<1>(helper, *MoteParamId::kLfo2Rate, *MidiCCs::kLfo2Frequency);
        addEnvParams<0>(helper, *MoteParamId::kEnv1Attack, *MidiCCs::kUserEnv1Attack);
        addEnvParams<1>(helper, *MoteParamId::kEnv2Attack, *MidiCCs::kUserEnv2Attack);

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
        const auto param = [](MoteParamId id)
        { return Element{ .type = Element::Type::kParam, .id = *id }; };
        const auto run = [](MoteParamId first, int count)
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
            param(MoteParamId::kPosition),
            param(MoteParamId::kPositionRandom),
            param(MoteParamId::kScan),
            param(MoteParamId::kDirection),
        };
        const std::vector<Element> grainElements = {
            param(MoteParamId::kSize),    param(MoteParamId::kSizeRandom),
            param(MoteParamId::kDensity), param(MoteParamId::kJitter),
            param(MoteParamId::kTexture), param(MoteParamId::kPitch),
            param(MoteParamId::kFine),    param(MoteParamId::kPitchRandom),
        };
        const std::vector<Element> filterElements = run(MoteParamId::kCutoff, 3);
        const std::vector<Element> ampElements = run(MoteParamId::kAttack, 4);
        const std::vector<Element> voiceElements = {
            param(MoteParamId::kTrigger),
            param(MoteParamId::kSpread),
            param(MoteParamId::kVolume),
        };
        const std::vector<Element> lfo1Elements = run(MoteParamId::kLfo1Rate, kLfoParamCount);
        const std::vector<Element> lfo2Elements = run(MoteParamId::kLfo2Rate, kLfoParamCount);
        const std::vector<Element> env1Elements = run(MoteParamId::kEnv1Attack, kEnvParamCount);
        const std::vector<Element> env2Elements = run(MoteParamId::kEnv2Attack, kEnvParamCount);

        metadata.layoutFlat = Patch::Metadata::EditorLayout{
            .sections = {
              { .name = "Grain Oscillator", .shortName = "Osc", .elements = sourceElements },
              { .name = "Grain", .shortName = "Grain", .elements = grainElements },
              { .name = "Filter", .shortName = "Filter", .elements = filterElements },
              { .name = "Amp Envelope", .shortName = "Amp Env", .elements = ampElements },
              { .name = "Voice", .shortName = "Voice", .elements = voiceElements },
              { .name = "LFO 1", .shortName = "LFO 1", .elements = lfo1Elements },
              { .name = "LFO 2", .shortName = "LFO 2", .elements = lfo2Elements },
              { .name = "Mod Envelope 1", .shortName = "Env 1", .elements = env1Elements },
              { .name = "Mod Envelope 2", .shortName = "Env 2", .elements = env2Elements },
            },
        };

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
                .name = "Amp Envelope",
                .shortName = "Amp Env",
                .subsections = {
                  { .name = "Amp", .elements = ampElements },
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
                  { *MoteParamId::kPosition, 1.0f },
                },
                .bipolar = false,
            };
            macros[1] = Patch::Metadata::Macro{
                .displayName = "Scatter",
                .modifiers = {
                  { *MoteParamId::kPositionRandom, 0.8f },
                  { *MoteParamId::kSizeRandom, 0.4f },
                  { *MoteParamId::kJitter, 0.6f },
                },
                .bipolar = false,
            };
            macros[2] = Patch::Metadata::Macro{
                .displayName = "Cloud",
                .modifiers = {
                  { *MoteParamId::kDensity, 0.5f },
                  { *MoteParamId::kSize, -0.3f },
                },
                .bipolar = true,
            };
            macros[3] = Patch::Metadata::Macro{
                .displayName = "Filter",
                .modifiers = {
                  { *MoteParamId::kCutoff, -0.7f },
                  { *MoteParamId::kResonance, 0.4f },
                },
                .bipolar = false,
            };
            macros[4] = Patch::Metadata::Macro{
                .displayName = "Shimmer",
                .modifiers = {
                  { *MoteParamId::kPitchRandom, 0.5f },
                  { *MoteParamId::kSpread, 0.5f },
                },
                .bipolar = false,
            };
            macros[5] = Patch::Metadata::Macro{
                .displayName = "Bloom",
                .modifiers = {
                  { *MoteParamId::kAttack, 0.5f },
                  { *MoteParamId::kRelease, 0.5f },
                },
                .bipolar = true,
            };
        };

        metadata.outputChannels = Patch::Metadata::OutputChannels::kStereo;
    }

  private:
    /// The six parameters of LFO `L` (0 or 1), ids firstId .. firstId + 5.
    /// A template so each handler is a stateless lambda that knows its LFO.
    template<int L>
    static void addLfoParams(sdk::ParamHelper<MoteSynthVoice>& helper, int firstId, int rateCC)
    {
        using namespace polysynth::sdk;
        const std::string prefix = fmt::format("LFO {} ", L + 1);
        const int syncId = firstId + 2;
        const int destinationId = firstId + 4;

        // Free: Hz. Sync on: the same knob position picks a note length.
        // Range and default are part of the 0.1.0 compatibility argument at
        // the top of this file when firstId is 22.
        helper.addParam(
          firstId,
          {
            .displayName = prefix + "Rate",
            .defaultValue = 1.0f,
            .minValue = mote::kLfoMinHz,
            .maxValue = mote::kLfoMaxHz,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = rateCC,
            .valueFormatter =
              [syncId](const Patch& patch, Patch::paramvalue_t value)
            {
                if (patch.getParamValue(syncId).value_or(0.0f) >= 0.5f)
                {
                    return std::string(mote::kLfoDivisionNames[mote::LfoDivisionIndex(value)]);
                }
                return (value < 10.0f) ? fmt::format("{:.2f} Hz", value)
                                       : fmt::format("{:.1f} Hz", value);
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          {
              voice.engine.params.lfo[L].rate =
                std::clamp(*val, mote::kLfoMinHz, mote::kLfoMaxHz);
          });

        helper.addParam(
          firstId + 1,
          {
            .displayName = prefix + "Shape",
            .defaultValue = 0,
            .minValue = 0,
            .maxValue = mote::kNumLfoShapes - 1,
            .isEnum = true,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            { return std::string(kLfoShapeNames[toIndex(value, mote::kNumLfoShapes - 1)]); },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.lfo[L].shape = toIndex(*val, mote::kNumLfoShapes - 1); });

        helper.addParam(
          syncId,
          {
            .displayName = prefix + "Sync",
            .defaultValue = 0,
            .minValue = 0,
            .maxValue = 1,
            .isEnum = true,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            { return std::string(value >= 0.5f ? "Tempo" : "Free"); },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.lfo[L].sync = (*val >= 0.5f); });

        helper.addParam(
          firstId + 3,
          {
            .displayName = prefix + "Retrig",
            .defaultValue = 1,
            .minValue = 0,
            .maxValue = 1,
            .isEnum = true,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            { return std::string(value >= 0.5f ? "On note" : "Free run"); },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.lfo[L].retrigger = (*val >= 0.5f); });

        helper.addParam(
          destinationId,
          {
            .displayName = prefix + "Dest",
            .defaultValue = 0,
            .minValue = 0,
            .maxValue = mote::kNumLfoDestinations - 1,
            .isEnum = true,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            {
                return std::string(
                  kLfoDestinationNames[toIndex(value, mote::kNumLfoDestinations - 1)]);
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          {
              voice.engine.params.lfo[L].destination =
                toIndex(*val, mote::kNumLfoDestinations - 1);
          });

        helper.addParam(
          firstId + 5,
          {
            .displayName = prefix + "Depth",
            .defaultValue = 0.0f,
            .minValue = -1.0f,
            .maxValue = 1.0f,
            .valueFormatter =
              [destinationId](const Patch& patch, Patch::paramvalue_t value)
            {
                const int destination = toIndex(patch.getParamValue(destinationId).value_or(0.0f),
                                                mote::kNumLfoDestinations - 1);
                return formatDepth(value, destination == mote::MOD_TARGET_PITCH + 1);
            },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.lfo[L].depth = std::clamp(*val, -1.0f, 1.0f); });
    }

    /// One depth knob of envelope `E` for target `T`.
    template<int E, int T>
    static void addEnvDepthParam(sdk::ParamHelper<MoteSynthVoice>& helper, int paramId)
    {
        helper.addParam(
          paramId,
          {
            .displayName = fmt::format("Env {} {}", E + 1, kModTargetNames[T]),
            .defaultValue = 0.0f,
            .minValue = -1.0f,
            .maxValue = 1.0f,
            .valueFormatter =
              [](const Patch& /*patch*/, Patch::paramvalue_t value)
            { return formatDepth(value, T == mote::MOD_TARGET_PITCH); },
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.env[E].depth[T] = std::clamp(*val, -1.0f, 1.0f); });
    }

    /// The nine parameters of modulation envelope `E` (0 or 1): ADSR, then a
    /// depth for each of the five targets. Ids firstId .. firstId + 8.
    template<int E>
    static void addEnvParams(sdk::ParamHelper<MoteSynthVoice>& helper, int firstId, int attackCC)
    {
        using namespace polysynth::sdk;
        const std::string prefix = fmt::format("Env {} ", E + 1);

        helper.addParam(
          firstId,
          {
            .displayName = prefix + "Attack",
            .defaultValue = 0.01f,
            .minValue = 0.002f,
            .maxValue = 6.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = attackCC,
            .valueFormatter = createTimeFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.env[E].attack = std::clamp(*val, 0.002f, 6.0f); });

        helper.addParam(
          firstId + 1,
          {
            .displayName = prefix + "Decay",
            .defaultValue = 0.5f,
            .minValue = 0.005f,
            .maxValue = 6.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = attackCC + 1,
            .valueFormatter = createTimeFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.env[E].decay = std::clamp(*val, 0.005f, 6.0f); });

        helper.addParam(
          firstId + 2,
          {
            .displayName = prefix + "Sustain",
            .defaultValue = 0.0f,
            .minValue = 0.0f,
            .maxValue = 1.0f,
            .midiCC = attackCC + 2,
            .valueFormatter = createPercentFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.env[E].sustain = std::clamp(*val, 0.0f, 1.0f); });

        helper.addParam(
          firstId + 3,
          {
            .displayName = prefix + "Release",
            .defaultValue = 0.5f,
            .minValue = 0.01f,
            .maxValue = 8.0f,
            .editCurve = Patch::Metadata::Param::Curve::kExponential,
            .midiCC = attackCC + 3,
            .valueFormatter = createTimeFormatter(),
          },
          [](auto& voice, Patch::optional_paramvalue_t val)
          { voice.engine.params.env[E].release = std::clamp(*val, 0.01f, 8.0f); });

        addEnvDepthParam<E, mote::MOD_TARGET_POSITION>(helper, firstId + 4);
        addEnvDepthParam<E, mote::MOD_TARGET_SIZE>(helper, firstId + 5);
        addEnvDepthParam<E, mote::MOD_TARGET_TEXTURE>(helper, firstId + 6);
        addEnvDepthParam<E, mote::MOD_TARGET_PITCH>(helper, firstId + 7);
        addEnvDepthParam<E, mote::MOD_TARGET_DENSITY>(helper, firstId + 8);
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

    mote::Engine engine;
    std::array<float, kAudioBufferSize> lastGraphSamples{};
};

} // namespace polysynth

PSYN_REGISTER_CPP_VOICE(polysynth::MoteSynthVoice)
