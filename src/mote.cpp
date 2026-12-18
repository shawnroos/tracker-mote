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

#include "mote_engine.h"

namespace polysynth
{

namespace
{

/// Parameter IDs, grouped as the five Tracker Patch Editor pages.
/// The count (22) is deliberately different from every factory engine's:
/// the firmware accepts a .patch whose parameter count matches the active
/// engine, so a unique count keeps other engines' patches from loading here.
enum class MoteParamId : int
{
    // Page 1: Grain Oscillator (Source slot + 6 knobs)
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
};

constexpr int kMoteParamCount = 22;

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

    void renderVoiceAudio(const InstrumentVoiceContext& /*ctx*/,
                          AudioBufferStereoRef outputBuffer) final
    {
        auto outLeft = outputBuffer[0];
        auto outRight = outputBuffer[1];

        if (!engine.active())
        {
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

        engine.Render(view, outLeft.data(), outRight.data(), static_cast<int>(outLeft.size()));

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
        // Page 5: Voice (+ host-injected Voice Sleep)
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
        // Editor Layouts (5 Tracker tiles + Polyend Synth 3x3 grid)
        // =====================================================================
        metadata.layoutFlat = Patch::Metadata::EditorLayout{
            .sections = {
              {
                .name = "Grain Oscillator",
                .shortName = "Grain",
                .elements = {
                  { .type = EditorElement::Type::kSampleSlot, .id = 0 },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPosition },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSize },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kDensity },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPitch },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kFine },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kTexture },
                },
              },
              {
                .name = "Modulation",
                .shortName = "Random",
                .elements = {
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPositionRandom },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSizeRandom },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPitchRandom },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kJitter },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSpread },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kScan },
                },
              },
              {
                .name = "Filter",
                .shortName = "Filter",
                .elements = {
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kCutoff },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kResonance },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kKeyTrack },
                },
              },
              {
                .name = "Amp Envelope",
                .shortName = "Amp Env",
                .elements = {
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kAttack },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kDecay },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSustain },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kRelease },
                },
              },
              {
                .name = "Voice",
                .shortName = "Voice",
                .elements = {
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kTrigger },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kDirection },
                  { .type = EditorElement::Type::kParam, .id = *MoteParamId::kVolume },
                },
              },
            },
        };

        metadata.layout33 = Patch::Metadata::EditorLayout{
            .sections = {
              {
                .name = "Grain Oscillator",
                .shortName = "Grain",
                .subsections = {
                  {
                    .name = "Grain",
                    .elements = {
                      { .type = EditorElement::Type::kSampleSlot, .id = 0 },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPosition },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSize },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kDensity },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPitch },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kFine },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kTexture },
                    },
                  },
                  {
                    .name = "Voice",
                    .elements = {
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kTrigger },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kDirection },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kVolume },
                    },
                  },
                },
              },
              {
                .name = "Modulation",
                .shortName = "Random",
                .subsections = {
                  {
                    .name = "Random",
                    .elements = {
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPositionRandom },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSizeRandom },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kPitchRandom },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kJitter },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSpread },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kScan },
                    },
                  },
                },
              },
              {
                .name = "Filter",
                .shortName = "Filter",
                .subsections = {
                  {
                    .name = "Low-Pass",
                    .elements = {
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kCutoff },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kResonance },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kKeyTrack },
                    },
                  },
                },
              },
              {
                .name = "Amp Envelope",
                .shortName = "Amp Env",
                .subsections = {
                  {
                    .name = "Amp",
                    .elements = {
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kAttack },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kDecay },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kSustain },
                      { .type = EditorElement::Type::kParam, .id = *MoteParamId::kRelease },
                    },
                  },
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
