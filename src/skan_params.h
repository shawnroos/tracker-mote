// SKAN parameter contract. MIT License (see LICENSE).
#pragma once

#include <array>
#include <utility>
#include "skan_mod.h"

namespace skan {

enum class SkanParamId : int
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
    // LFO 1 (kLfo1Rate must stay id 22, see skan.cpp)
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

constexpr int kSkanParamCount = 52;
constexpr int kSkanParamCountV010 = 22;
constexpr int kLfoParamCount = 6;
constexpr int kEnvParamCount = 9;

static_assert(static_cast<int>(SkanParamId::kVolume) == kSkanParamCountV010 - 1,
              "ids 0-21 are frozen (Mote 0.1.0)");
static_assert(static_cast<int>(SkanParamId::kLfo1Rate) == kSkanParamCountV010,
              "kLfo1Rate must be the id a 0.1.0 patch stores Voice Sleep at");
static_assert(static_cast<int>(SkanParamId::kLfo2Rate) ==
                static_cast<int>(SkanParamId::kLfo1Rate) + kLfoParamCount &&
              static_cast<int>(SkanParamId::kEnv2Attack) ==
                static_cast<int>(SkanParamId::kEnv1Attack) + kEnvParamCount,
              "the two LFOs and the two envelopes use the same parameter order");

enum TriggerMode {
  TRIGGER_MODE_FREE = 0,    // grain clock and scan keep running across notes
  TRIGGER_MODE_RETRIG = 1,  // note-on restarts the clock and the scan
};

// Patch parameters, in the units shown on the Tracker.
struct Params {
  Params();

  // Grain
  float position;  // 0..1 across the sample
  float size;  // seconds
  float density;  // grains per second
  float pitch;  // semitones
  float fine;  // cents
  float texture;  // grain envelope shape, 0..1

  // Random / motion
  float position_random;  // 0..1
  float size_random;  // 0..1
  float pitch_random;  // 0..1 (1 = +/- 24 semitones)
  float jitter;  // 0..1 grain timing randomness
  float spread;  // 0..1 stereo spread
  float scan;  // -2..2, position travel in x real time

  // Filter
  float cutoff;  // Hz, >= kFilterOffHz bypasses the filter
  float resonance;  // 0..1
  float key_track;  // 0..1

  // Amp envelope
  float attack;  // seconds
  float decay;  // seconds
  float sustain;  // 0..1
  float release;  // seconds

  // Voice
  int trigger_mode;
  int direction;
  float volume;  // 0..2

  // Modulation (added in 0.2). Everything defaults to "no modulation".
  LfoParams lfo[kNumLfos];
  ModEnvParams env[kNumModEnvelopes];
};

enum class Curve { Linear, Exponential, ExponentialSteep, Power };
enum class Format {
  Position, Size, Hz, Pitch, Cents, Texture, Percent, RandomPitch, Scan, Cutoff,
  Time, Trigger, Direction, Rate, Shape, Sync, Retrig, Dest, Depth, EnvDepth, EnvPitch
};

// A continuous control exposes its storage for both writes and NaN repair.
// A discrete control instead receives a bounded integer; it cannot hold NaN.
struct ParamSpec {
  const char* name;
  float lo, hi, initial;
  int cc;  // Tracker MIDI CC, -1 for unassigned
  Curve curve;
  Format format;
  float& (*field)(Params&);
  void (*choice)(Params&, int) = nullptr;
  constexpr bool continuous() const { return field != nullptr; }
};

template<float Params::*Member>
constexpr float& Field(Params& p) { return p.*Member; }

using Specs = std::array<ParamSpec, kSkanParamCount>;

template<int I>
constexpr void AddLfo(Specs& rows, SkanParamId first, int cc) {
  auto* r = &rows[static_cast<int>(first)];
  r[0] = {"Rate", kLfoMinHz, kLfoMaxHz, LfoParams{}.rate, cc, Curve::Exponential, Format::Rate,
          [](Params& p) -> float& { return p.lfo[I].rate; }};
  r[1] = {"Shape", 0, kNumLfoShapes - 1, 0, -1, Curve::Linear, Format::Shape, nullptr,
          [](Params& p, int v) { p.lfo[I].shape = v; }};
  r[2] = {"Sync", 0, 1, 0, -1, Curve::Linear, Format::Sync, nullptr,
          [](Params& p, int v) { p.lfo[I].sync = v; }};
  r[3] = {"Retrig", 0, 1, static_cast<float>(LfoParams{}.retrigger), -1, Curve::Linear, Format::Retrig, nullptr,
          [](Params& p, int v) { p.lfo[I].retrigger = v; }};
  r[4] = {"Dest", 0, kNumLfoDestinations - 1, 0, -1, Curve::Linear, Format::Dest, nullptr,
          [](Params& p, int v) { p.lfo[I].destination = v; }};
  r[5] = {"Depth", -1, 1, 0, -1, Curve::Linear, Format::Depth,
          [](Params& p) -> float& { return p.lfo[I].depth; }};
}

template<int I, int T>
constexpr ParamSpec EnvDepth(const char* name) {
  return {name, -1, 1, 0, -1, Curve::Linear,
          T == MOD_TARGET_PITCH ? Format::EnvPitch : Format::EnvDepth,
          [](Params& p) -> float& { return p.env[I].depth[T]; }};
}

template<int I>
constexpr void AddEnv(Specs& rows, SkanParamId first, int cc) {
  auto* r = &rows[static_cast<int>(first)];
  r[0] = {"Attack", 0.002f, 6, ModEnvParams{}.attack, cc, Curve::Exponential, Format::Time,
          [](Params& p) -> float& { return p.env[I].attack; }};
  r[1] = {"Decay", 0.005f, 6, ModEnvParams{}.decay, cc + 1, Curve::Exponential, Format::Time,
          [](Params& p) -> float& { return p.env[I].decay; }};
  r[2] = {"Sustain", 0, 1, 0, cc + 2, Curve::Linear, Format::Percent,
          [](Params& p) -> float& { return p.env[I].sustain; }};
  r[3] = {"Release", 0.01f, 8, ModEnvParams{}.release, cc + 3, Curve::Exponential, Format::Time,
          [](Params& p) -> float& { return p.env[I].release; }};
  r[4] = EnvDepth<I, MOD_TARGET_POSITION>("Position");
  r[5] = EnvDepth<I, MOD_TARGET_SIZE>("Size");
  r[6] = EnvDepth<I, MOD_TARGET_TEXTURE>("Texture");
  r[7] = EnvDepth<I, MOD_TARGET_PITCH>("Pitch");
  r[8] = EnvDepth<I, MOD_TARGET_DENSITY>("Density");
}

constexpr Specs MakeSpecs() {
  using Id = SkanParamId;
  Specs rows{};
  auto put = [&](Id id, ParamSpec row) { rows[static_cast<int>(id)] = row; };
  put(Id::kPosition, {"Position", 0.0f, 1.0f, 0.25f, 20,
      Curve::Linear, Format::Position, Field<&Params::position>});
  put(Id::kSize, {"Size", 0.008f, 4.0f, 0.15f, 21,
      Curve::Exponential, Format::Size, Field<&Params::size>});
  put(Id::kDensity, {"Density", 0.25f, 120.0f, 16.0f, 22,
      Curve::Exponential, Format::Hz, Field<&Params::density>});
  put(Id::kPitch, {"Pitch", -24.0f, 24.0f, 0.0f, 23,
      Curve::Linear, Format::Pitch, Field<&Params::pitch>});
  put(Id::kFine, {"Fine", -100.0f, 100.0f, 0.0f, 24,
      Curve::Linear, Format::Cents, Field<&Params::fine>});
  put(Id::kTexture, {"Texture", 0.0f, 1.0f, 0.66f, 25,
      Curve::Linear, Format::Texture, Field<&Params::texture>});
  put(Id::kPositionRandom, {"Pos Random", 0.0f, 1.0f, 0.1f, 26,
      Curve::Linear, Format::Percent, Field<&Params::position_random>});
  put(Id::kSizeRandom, {"Size Random", 0.0f, 1.0f, 0.0f, 27,
      Curve::Linear, Format::Percent, Field<&Params::size_random>});
  put(Id::kPitchRandom, {"Pitch Random", 0.0f, 1.0f, 0.0f, 28,
      Curve::Power, Format::RandomPitch, Field<&Params::pitch_random>});
  put(Id::kJitter, {"Jitter", 0.0f, 1.0f, 0.2f, 29,
      Curve::Linear, Format::Percent, Field<&Params::jitter>});
  put(Id::kSpread, {"Stereo Spread", 0.0f, 1.0f, 0.5f, 30,
      Curve::Linear, Format::Percent, Field<&Params::spread>});
  put(Id::kScan, {"Scan", -2.0f, 2.0f, 0.0f, 31,
      Curve::Linear, Format::Scan, Field<&Params::scan>});
  put(Id::kCutoff, {"Cutoff", 40.0f, 16000.0f, 16000.0f, 74,
      Curve::ExponentialSteep, Format::Cutoff, Field<&Params::cutoff>});
  put(Id::kResonance, {"Resonance", 0.0f, 1.0f, 0.1f, 71,
      Curve::Linear, Format::Percent, Field<&Params::resonance>});
  put(Id::kKeyTrack, {"Key Track", 0.0f, 1.0f, 0.0f, -1,
      Curve::Linear, Format::Percent, Field<&Params::key_track>});
  put(Id::kAttack, {"Amp Attack", 0.002f, 6.0f, 0.02f, 75,
      Curve::Exponential, Format::Time, Field<&Params::attack>});
  put(Id::kDecay, {"Amp Decay", 0.005f, 6.0f, 0.5f, 72,
      Curve::Exponential, Format::Time, Field<&Params::decay>});
  put(Id::kSustain, {"Amp Sustain", 0.0f, 1.0f, 1.0f, 76,
      Curve::Linear, Format::Percent, Field<&Params::sustain>});
  put(Id::kRelease, {"Amp Release", 0.01f, 8.0f, 0.6f, 73,
      Curve::Exponential, Format::Time, Field<&Params::release>});
  put(Id::kTrigger, {"Trigger", 0, 1, 1, -1,
      Curve::Linear, Format::Trigger, nullptr, [](Params& p, int v) { p.trigger_mode = v; }});
  put(Id::kDirection, {"Direction", 0, 2, 0, -1,
      Curve::Linear, Format::Direction, nullptr, [](Params& p, int v) { p.direction = v; }});
  put(Id::kVolume, {"Volume", 0.0f, 2.0f, 1.0f, -1,
      Curve::Linear, Format::Percent, Field<&Params::volume>});
  AddLfo<0>(rows, Id::kLfo1Rate, 54);
  AddLfo<1>(rows, Id::kLfo2Rate, 55);
  AddEnv<0>(rows, Id::kEnv1Attack, 46);
  AddEnv<1>(rows, Id::kEnv2Attack, 50);
  return rows;
}

inline constexpr Specs kSpecs = MakeSpecs();
constexpr auto kParamIndices = std::make_index_sequence<kSpecs.size()>{};

inline void ApplyParam(Params& p, const ParamSpec& row, float value) {
  // ARM fast-math can fold a comparison with NaN into a min/max instruction.
  // Test the representation before clamping; infinities still hit the ends.
  union { float f; uint32_t bits; } raw = {value};
  if ((raw.bits & 0x7fffffffU) > 0x7f800000U) {
    value = row.choice ? (row.format == Format::Direction ? row.hi : row.lo) : row.initial;
  }
  if (row.choice) {
    // Switches and Direction use exact thresholds. Only the two LFO lists
    // used round-to-nearest in the original SDK handlers.
    const bool list = row.format == Format::Shape || row.format == Format::Dest;
    const int index = list ? static_cast<int>(Clamp(value, row.lo, row.hi) + 0.5f)
                           : value < 0.5f ? 0 : (row.hi > 1 && value >= 1.5f ? 2 : 1);
    row.choice(p, index);
    return;
  }
  float v = Clamp(value, row.lo, row.hi);
  if (row.format == Format::Pitch) {
    v = static_cast<int>(v + (v >= 0 ? 0.5f : -0.5f));
  } else if (row.format == Format::Scan && v > -0.005f && v < 0.005f) {
    v = 0.0f;
  }
  row.field(p) = v;
}

inline Params::Params() {
  for (const auto& row : kSpecs) {
    if (row.choice) row.choice(*this, static_cast<int>(row.initial));
    else row.field(*this) = row.initial;
  }
}

}  // namespace skan
