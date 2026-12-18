// Mote modulation sources: two LFOs and two ADSR envelopes per voice.
//
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Everything here runs at control rate (once per audio block), allocates
// nothing and calls no libc/libm function.
//
// Targets are the five parameters that have a CV input on the hardware the
// grain engine is adapted from: Position (TIME), Size (SIZE), Texture
// (SHAPE), Pitch (V/OCT) and Density (DENSITY).
//
// Combination rule (see Engine::Render): every source's contribution is
// added to the parameter's knob value in normalised parameter space, and the
// sum is clamped to the parameter's range.
//   Position, Texture   linear 0..1; a modulation of 1 is the whole range.
//   Size, Density       the knob's own exponential travel (the firmware's
//                       Curve::kExponential); a modulation of 1 is the whole
//                       knob travel.
//   Pitch               semitones; a modulation of 1 is kModPitchSemitones.

#ifndef MOTE_MOD_H_
#define MOTE_MOD_H_

#include <cstdint>

#include "dsp/util.h"

namespace mote {

enum ModTarget {
  MOD_TARGET_POSITION = 0,
  MOD_TARGET_SIZE,
  MOD_TARGET_TEXTURE,
  MOD_TARGET_PITCH,
  MOD_TARGET_DENSITY,
  kNumModTargets,
};

// LFO "Destination" values: 0 is Off, then one per target.
constexpr int kLfoDestinationOff = 0;
constexpr int kNumLfoDestinations = kNumModTargets + 1;

enum LfoShape {
  LFO_SHAPE_SINE = 0,
  LFO_SHAPE_TRIANGLE,
  LFO_SHAPE_SAW,
  LFO_SHAPE_SQUARE,
  LFO_SHAPE_SAMPLE_HOLD,
  LFO_SHAPE_SMOOTH_RANDOM,
  kNumLfoShapes,
};

constexpr int kNumLfos = 2;
constexpr int kNumModEnvelopes = 2;

// Pitch modulation at full depth from a source at full scale.
constexpr float kModPitchSemitones = 24.0f;

constexpr float kLfoMinHz = 0.02f;
constexpr float kLfoMaxHz = 40.0f;

// Tempo-synced LFO lengths in beats (quarter notes) per cycle, slowest
// first, so a higher Rate is always a faster LFO. The Rate knob picks one by
// its position: the default (1 Hz, the middle of the knob) is a quarter note.
constexpr int kNumLfoDivisions = 17;
constexpr float kLfoDivisionBeats[kNumLfoDivisions] = {
    32.0f, 16.0f, 8.0f, 4.0f, 3.0f, 2.0f, 1.5f, 4.0f / 3.0f, 1.0f,
    0.75f, 2.0f / 3.0f, 0.5f, 0.375f, 1.0f / 3.0f, 0.25f, 1.0f / 6.0f, 0.125f,
};
constexpr const char* kLfoDivisionNames[kNumLfoDivisions] = {
    "8 bars", "4 bars", "2 bars", "1 bar", "1/2.", "1/2", "1/4.", "1/2T", "1/4",
    "1/8.", "1/4T", "1/8", "1/16.", "1/8T", "1/16", "1/16T", "1/32",
};

struct LfoParams {
  float rate = 1.0f;         // Hz (free) or a position in the division table
  int shape = LFO_SHAPE_SINE;
  bool sync = false;         // false: free, in Hz. true: tempo divisions
  bool retrigger = true;     // true: phase restarts on note-on
  int destination = kLfoDestinationOff;
  float depth = 0.0f;        // -1..1
};

struct ModEnvParams {
  float attack = 0.01f;      // seconds
  float decay = 0.5f;        // seconds
  float sustain = 0.0f;      // 0..1
  float release = 0.5f;      // seconds
  float depth[kNumModTargets] = {0.0f, 0.0f, 0.0f, 0.0f, 0.0f};  // -1..1
};

// Which tempo division a Rate value selects when Sync is on.
inline int LfoDivisionIndex(float rate_hz) {
  const float rate = IsFinite(rate_hz) ? Clamp(rate_hz, kLfoMinHz, kLfoMaxHz) : 1.0f;
  // log2(kLfoMaxHz / kLfoMinHz) = log2(2000)
  const float norm = FastLog2(rate * (1.0f / kLfoMinHz)) * (1.0f / 10.965784f);
  const int index = static_cast<int>(norm * static_cast<float>(kNumLfoDivisions - 1) + 0.5f);
  return ClampInt(index, 0, kNumLfoDivisions - 1);
}

// LFO frequency in Hz for the given parameters and host tempo (BPM).
inline float LfoFrequency(const LfoParams& p, float tempo_bpm) {
  const float rate = IsFinite(p.rate) ? Clamp(p.rate, kLfoMinHz, kLfoMaxHz) : 1.0f;
  if (!p.sync) {
    return rate;
  }
  const float bpm = IsFinite(tempo_bpm) ? Clamp(tempo_bpm, 20.0f, 400.0f) : 120.0f;
  return bpm * (1.0f / 60.0f) / kLfoDivisionBeats[LfoDivisionIndex(rate)];
}

// sin(2 pi phase) for phase in [0, 1). Bhaskara's approximation, error
// below 0.002: plenty for a modulation source, and no table.
inline float LfoSine(float phase) {
  const bool second_half = phase >= 0.5f;
  const float x = (second_half ? phase - 0.5f : phase) * 2.0f;  // 0..1
  const float a = x * (1.0f - x);
  const float y = 16.0f * a / (5.0f - 4.0f * a);
  return second_half ? -y : y;
}

class Lfo {
 public:
  void Seed(uint32_t seed) {
    rng_.Seed(seed);
    held_ = NextRandom();
    next_ = NextRandom();
  }

  // Note-on with Retrigger on: start the cycle again.
  void Retrigger() {
    phase_ = 0.0f;
    held_ = next_;
    next_ = NextRandom();
  }

  // Value in [-1, 1] at the current phase.
  float Value(int shape) const {
    switch (shape) {
      case LFO_SHAPE_SINE:
        return LfoSine(phase_);
      case LFO_SHAPE_TRIANGLE:
        return phase_ < 0.25f ? 4.0f * phase_
            : (phase_ < 0.75f ? 2.0f - 4.0f * phase_ : 4.0f * phase_ - 4.0f);
      case LFO_SHAPE_SAW:
        return 2.0f * phase_ - 1.0f;
      case LFO_SHAPE_SQUARE:
        return phase_ < 0.5f ? 1.0f : -1.0f;
      case LFO_SHAPE_SAMPLE_HOLD:
        return held_;
      case LFO_SHAPE_SMOOTH_RANDOM:
        return held_ + (next_ - held_) * SmoothStep(phase_);
      default:
        return 0.0f;
    }
  }

  // Moves the phase forward by `samples` at `frequency_hz`.
  void Advance(float frequency_hz, int samples, float sample_rate) {
    // At most half a cycle per step, whatever the caller asks for.
    const float increment = Clamp(
        frequency_hz * static_cast<float>(samples) / sample_rate, 0.0f, 0.5f);
    phase_ += increment;
    if (phase_ >= 1.0f) {
      phase_ -= 1.0f;
      held_ = next_;
      next_ = NextRandom();
    }
    if (!(phase_ >= 0.0f && phase_ < 1.0f)) {
      phase_ = 0.0f;  // also catches NaN
    }
  }

  float phase() const { return phase_; }

 private:
  float NextRandom() { return 2.0f * rng_.GetFloat() - 1.0f; }

  // Its own generator: the LFOs must not disturb the grain engine's random
  // sequence, or a patch with modulation off would not render exactly as it
  // did before the LFOs existed.
  Rng rng_;
  float phase_ = 0.0f;
  float held_ = 0.0f;   // sample & hold value; start point of smooth random
  float next_ = 0.0f;   // end point of smooth random
};

// ADSR at control rate, with the same exponential segments as the amp
// envelope. Output 0..1.
class ModEnvelope {
 public:
  void Trigger() { stage_ = STAGE_ATTACK; }

  void Release() {
    if (stage_ != STAGE_IDLE) {
      stage_ = STAGE_RELEASE;
    }
  }

  void Reset() {
    stage_ = STAGE_IDLE;
    value_ = 0.0f;
  }

  // Advances by `samples` and returns the new value.
  float Process(const ModEnvParams& p, int samples, float sample_rate) {
    switch (stage_) {
      case STAGE_ATTACK:
        value_ += (1.02f - value_) * Coefficient(p.attack, samples, sample_rate);
        if (value_ >= 1.0f) {
          value_ = 1.0f;
          stage_ = STAGE_DECAY;
        }
        break;
      case STAGE_DECAY:
        // Decay and sustain: keeps following the Sustain knob.
        value_ += (Clamp(p.sustain, 0.0f, 1.0f) - value_) *
            Coefficient(p.decay, samples, sample_rate);
        break;
      case STAGE_RELEASE:
        value_ -= value_ * Coefficient(p.release, samples, sample_rate);
        if (value_ <= 0.0001f) {
          value_ = 0.0f;
          stage_ = STAGE_IDLE;
        }
        break;
      case STAGE_IDLE:
        break;
    }
    if (!IsFinite(value_)) {
      value_ = 0.0f;
    }
    return value_;
  }

  float value() const { return value_; }

 private:
  enum Stage {
    STAGE_IDLE = 0,
    STAGE_ATTACK,
    STAGE_DECAY,
    STAGE_RELEASE,
  };

  // One-pole coefficient for a step of `samples`, reaching ~99.3 % of the
  // target after `seconds`.
  static inline float Coefficient(float seconds, int samples, float sample_rate) {
    seconds = Clamp(seconds, 0.001f, 30.0f);
    return 1.0f - FastPow2(-1.4426950f * 5.0f * static_cast<float>(samples) /
                           (seconds * sample_rate));
  }

  Stage stage_ = STAGE_IDLE;
  float value_ = 0.0f;
};

// Adds `modulation` to `value` along the travel of a knob with the
// firmware's exponential edit curve (PatchImpl.cpp, Curve::kExponential:
// travel = log10(9 * linear + 1)), then clamps to [lo, hi].
inline float ModulateExponentialKnob(float value, float modulation, float lo, float hi) {
  const float linear = Clamp((value - lo) / (hi - lo), 0.0f, 1.0f);
  // log10(x) = log2(x) * log10(2); 10^t = 2^(t * log2(10))
  float travel = FastLog2(9.0f * linear + 1.0f) * 0.30103000f;
  travel = Clamp(travel + modulation, 0.0f, 1.0f);
  const float out = (FastPow2(travel * 3.32192809f) - 1.0f) * (1.0f / 9.0f);
  return Clamp(lo + out * (hi - lo), lo, hi);
}

}  // namespace mote

#endif  // MOTE_MOD_H_
