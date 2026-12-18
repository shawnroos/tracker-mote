// Mote voice engine: one grain scheduler + grain pool + filter + amp envelope.
//
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
// The grain DSP in src/dsp/ is adapted from Mutable Instruments' granular
// processor (Copyright 2017 Emilie Gillet, MIT License); see each file.
//
// This header has no dependency on the Polyend SDK, libc or libm. The plugin
// (src/mote.cpp) wraps it in a CustomSynthVoice; the host test harness
// (host/) drives it directly. It never allocates and performs no I/O.

#ifndef MOTE_ENGINE_H_
#define MOTE_ENGINE_H_

#include <cstdint>

#include "dsp/fallback_tone.h"
#include "dsp/granular_player.h"
#include "dsp/sample_view.h"
#include "dsp/trigger_generator.h"
#include "dsp/util.h"
#include "mote_mod.h"

namespace mote {

constexpr float kSampleRate = 44100.0f;
constexpr int kMaxBlockSize = 128;

// Grains per voice. Beads uses one pool of 32; a Mote patch can play 4 voices
// at once, so the pool is per voice and smaller. The scheduler always keeps
// the 4 grains closest to their end on a fade-out, so about 8 overlap freely.
// 12 keeps the worst case of 4 voices near the CPU cost of 8 voices of the
// SDK's reference engine (see REPORT.md).
constexpr int kNumGrains = 12;

enum TriggerMode {
  TRIGGER_MODE_FREE = 0,    // grain clock and scan keep running across notes
  TRIGGER_MODE_RETRIG = 1,  // note-on restarts the clock and the scan
};

// Patch parameters, in the units shown on the Tracker.
struct Params {
  // Grain
  float position = 0.25f;      // 0..1 across the sample
  float size = 0.15f;          // seconds
  float density = 16.0f;       // grains per second
  float pitch = 0.0f;          // semitones
  float fine = 0.0f;           // cents
  float texture = 0.66f;       // grain envelope shape, 0..1

  // Random / motion
  float position_random = 0.1f;  // 0..1
  float size_random = 0.0f;      // 0..1
  float pitch_random = 0.0f;     // 0..1 (1 = +/- 24 semitones)
  float jitter = 0.2f;           // 0..1 grain timing randomness
  float spread = 0.5f;           // 0..1 stereo spread
  float scan = 0.0f;             // -2..2, position travel in x real time

  // Filter
  float cutoff = 16000.0f;     // Hz, >= kFilterOffHz bypasses the filter
  float resonance = 0.1f;      // 0..1
  float key_track = 0.0f;      // 0..1

  // Amp envelope
  float attack = 0.02f;        // seconds
  float decay = 0.5f;          // seconds
  float sustain = 1.0f;        // 0..1
  float release = 0.6f;        // seconds

  // Voice
  int trigger_mode = TRIGGER_MODE_RETRIG;
  int direction = GRAIN_DIRECTION_FORWARD;
  float volume = 1.0f;         // 0..2

  // Modulation (added in 0.2). Everything defaults to "no modulation".
  LfoParams lfo[kNumLfos];
  ModEnvParams env[kNumModEnvelopes];
};

constexpr float kFilterOffHz = 16000.0f;

// Knob ranges of the modulation targets (the same numbers as the parameter
// metadata in src/mote.cpp): modulation is clamped to them.
constexpr float kSizeMin = 0.008f;
constexpr float kSizeMax = 4.0f;
constexpr float kDensityMin = 0.25f;
constexpr float kDensityMax = 120.0f;
constexpr float kPitchKnobRange = 24.0f;  // semitones, +/-
constexpr float kDefaultTempo = 120.0f;   // BPM, the firmware's default

inline SampleView FallbackView() {
  return SampleView::Make(
      kFallbackTone,
      static_cast<uint32_t>(kFallbackToneFrames),
      1,
      kFallbackToneSampleRate,
      kFallbackToneRootNote,
      kSampleRate);
}

class Engine {
 public:
  explicit Engine(int voice_index = 0) {
    rng_.Seed(0x51a7c3e1u ^ (static_cast<uint32_t>(voice_index + 1) * 0x9e3779b9u));
    for (int i = 0; i < kNumLfos; ++i) {
      lfo_[i].Seed(0x7f4a7c15u ^
                   (static_cast<uint32_t>(voice_index * kNumLfos + i + 1) * 0x85ebca6bu));
    }
    player_.Init(kSampleRate);
    trigger_.Init(kSampleRate);
    fallback_ = FallbackView();
  }

  Params params;

  bool active() const { return stage_ != STAGE_IDLE; }

  void NoteOn(float note, float velocity, bool legato) {
    note_ = IsFinite(note) ? Clamp(note, 0.0f, 127.0f) : 60.0f;
    velocity_ = IsFinite(velocity) ? Clamp(velocity, 0.0f, 1.0f) : 1.0f;
    const bool was_idle = stage_ == STAGE_IDLE;
    if (!legato || was_idle || stage_ == STAGE_RELEASE) {
      stage_ = STAGE_ATTACK;
      source_chosen_ = false;
      if (was_idle) {
        amp_ = 0.0f;
        ResetFilter();
        cutoff_smoothed_ = -1.0f;
      }
      if (params.trigger_mode == TRIGGER_MODE_RETRIG) {
        trigger_.Reset();
        scan_offset_ = 0.0f;
      }
      // Modulation: the envelopes always restart with the note, an LFO only
      // when its Retrigger is on.
      for (int i = 0; i < kNumModEnvelopes; ++i) {
        env_[i].Trigger();
      }
      for (int i = 0; i < kNumLfos; ++i) {
        if (params.lfo[i].retrigger) {
          lfo_[i].Retrigger();
        }
      }
    }
  }

  void NoteOff() {
    if (stage_ != STAGE_IDLE) {
      stage_ = STAGE_RELEASE;
    }
    for (int i = 0; i < kNumModEnvelopes; ++i) {
      env_[i].Release();
    }
  }

  void SetPitchBend(float semitones) {
    pitch_bend_ = IsFinite(semitones) ? Clamp(semitones, -48.0f, 48.0f) : 0.0f;
  }

  // Immediate silence. The LFO phases are kept: a free-running LFO does not
  // restart because a voice was stolen or reset.
  void Reset() {
    stage_ = STAGE_IDLE;
    amp_ = 0.0f;
    player_.KillAll();
    ResetFilter();
    scan_offset_ = 0.0f;
    ResetModulation();
  }

  // Called instead of Render() for a block in which the voice is idle: keeps
  // the free-running LFOs moving so they are where a listener expects them
  // when the next note starts. Costs a few dozen instructions.
  void TickIdle(int size, float tempo_bpm = kDefaultTempo) {
    if (size <= 0) {
      return;
    }
    if (size > kMaxBlockSize) {
      size = kMaxBlockSize;
    }
    for (int i = 0; i < kNumLfos; ++i) {
      if (!params.lfo[i].retrigger) {
        lfo_[i].Advance(LfoFrequency(params.lfo[i], tempo_bpm), size, kSampleRate);
      }
    }
  }

  // Renders `size` (<= kMaxBlockSize) samples, overwriting out_l / out_r.
  // `sample` is the user's sample as reported by the host for this block.
  // A note that starts while no sample is loaded plays the built-in tone. A
  // note that started on a sample and then loses it (the user is loading
  // another one, which empties the slot for a moment) goes quiet until a
  // sample is back, instead of blurting out the tone.
  // `tempo_bpm` is the host tempo, used by tempo-synced LFOs.
  void Render(const SampleView& sample, float* out_l, float* out_r, int size,
              float tempo_bpm = kDefaultTempo) {
    if (size <= 0) {
      return;
    }
    if (size > kMaxBlockSize) {
      size = kMaxBlockSize;
    }
    for (int i = 0; i < size; ++i) {
      out_l[i] = 0.0f;
      out_r[i] = 0.0f;
    }
    if (stage_ == STAGE_IDLE) {
      TickIdle(size, tempo_bpm);
      return;
    }
    SanitizeParams();
    ComputeModulation(size, tempo_bpm);

    const bool have_sample = sample.valid();
    if (!source_chosen_ || have_sample) {
      source_chosen_ = true;
      on_sample_ = have_sample;
    }
    const bool source_missing = on_sample_ && !have_sample;

    // Working state lives in the voice object, not on the stack: the audio
    // interrupt's stack belongs to the firmware.
    const SampleView& view = have_sample ? sample : fallback_;
    if (source_missing) {
      player_.KillAll();
      view_ = SampleView();
    } else if (!view.SameSource(view_)) {
      // The grains' positions refer to another buffer: drop them.
      player_.KillAll();
      view_ = view;
    }

    // ---- Per-block grain parameters ------------------------------------
    GrainParameters& gp = grain_parameters_;
    float position = modulated_[MOD_TARGET_POSITION] + scan_offset_;
    position -= static_cast<float>(static_cast<int32_t>(position));
    if (position < 0.0f) {
      position += 1.0f;
    }
    gp.position.base = position;
    gp.position.amount = Clamp(params.position_random, 0.0f, 1.0f);
    gp.size = modulated_[MOD_TARGET_SIZE];
    gp.size_random = params.size_random;
    gp.shape = modulated_[MOD_TARGET_TEXTURE];
    const float semitones = note_ - view.root_note +
        modulated_[MOD_TARGET_PITCH] +
        Clamp(params.fine, -100.0f, 100.0f) * 0.01f + pitch_bend_;
    gp.pitch_ratio = SemitonesToRatio(Clamp(semitones, -72.0f, 72.0f));
    gp.pitch_random = params.pitch_random;
    gp.spread = params.spread;
    gp.direction = params.direction;

    trigger_.Configure(modulated_[MOD_TARGET_DENSITY], params.jitter);

    // Position scan: `scan` times real time through the sample.
    const float frames_per_block =
        Clamp(params.scan, -4.0f, 4.0f) * view.rate_ratio *
        static_cast<float>(size);
    scan_offset_ += frames_per_block / static_cast<float>(view.frames);
    scan_offset_ -= static_cast<float>(static_cast<int32_t>(scan_offset_));

    // ---- Grains --------------------------------------------------------
    int pos = source_missing ? size : 0;
    int carry = 0;  // samples already clocked but not rendered yet
    while (pos < size) {
      const int want = size - pos - carry;
      float fractional_sample = 0.0f;
      const int i = want > 0 ? trigger_.Next(want, &rng_, &fractional_sample) : 0;
      const bool fired = i < want;
      const int n = carry + i;
      if (n > 0) {
        player_.Render(view, out_l + pos, out_r + pos, n);
        pos += n;
      }
      if (fired) {
        player_.StartGrain(view, gp, &rng_, fractional_sample);
        carry = 1;
      } else {
        carry = 0;
      }
    }

    // ---- Filter (stereo 12 dB/oct state-variable low-pass) -------------
    const float key_octaves =
        Clamp(params.key_track, 0.0f, 1.0f) * (note_ - 60.0f) * (1.0f / 12.0f);
    const float cutoff_target = Clamp(
        Clamp(params.cutoff, 20.0f, kFilterOffHz) * FastPow2(key_octaves),
        20.0f,
        17000.0f);
    if (cutoff_smoothed_ < 0.0f) {
      cutoff_smoothed_ = cutoff_target;
    } else {
      cutoff_smoothed_ += (cutoff_target - cutoff_smoothed_) * 0.35f;
    }
    const bool filter_on = params.cutoff < kFilterOffHz - 1.0f;
    if (filter_on) {
      const float g = TanPi(cutoff_smoothed_ / kSampleRate);
      // k from 2 (no resonance) down to 0.08 (just short of self-oscillation).
      const float k = 2.0f - 1.92f * Clamp(params.resonance, 0.0f, 1.0f);
      const float a1 = 1.0f / (1.0f + g * (g + k));
      const float a2 = g * a1;
      const float a3 = g * a2;
      for (int i = 0; i < size; ++i) {
        out_l[i] = FilterTick(out_l[i], a1, a2, a3, &ic1_[0], &ic2_[0]);
        out_r[i] = FilterTick(out_r[i], a1, a2, a3, &ic1_[1], &ic2_[1]);
      }
    } else {
      ResetFilter();
    }

    // ---- Amp envelope, gain and safety limiter -------------------------
    const float attack_coefficient = TimeToCoefficient(params.attack);
    const float decay_coefficient = TimeToCoefficient(params.decay);
    const float release_coefficient = TimeToCoefficient(params.release);
    const float sustain = Clamp(params.sustain, 0.0f, 1.0f);
    const float gain = (0.3f + 0.7f * velocity_) *
        Clamp(params.volume, 0.0f, 2.0f) * kOutputGain;

    for (int i = 0; i < size; ++i) {
      switch (stage_) {
        case STAGE_ATTACK:
          amp_ += (1.02f - amp_) * attack_coefficient;
          if (amp_ >= 1.0f) {
            amp_ = 1.0f;
            stage_ = STAGE_DECAY;
          }
          break;
        case STAGE_DECAY:
          amp_ += (sustain - amp_) * decay_coefficient;
          if (Abs(amp_ - sustain) <= 0.0005f) {
            amp_ = sustain;
            stage_ = sustain <= 0.0003f ? STAGE_IDLE : STAGE_SUSTAIN;
          }
          break;
        case STAGE_SUSTAIN:
          amp_ += (sustain - amp_) * 0.02f;
          if (sustain <= 0.0003f && amp_ <= 0.00025f) {
            amp_ = 0.0f;
            stage_ = STAGE_IDLE;
          }
          break;
        case STAGE_RELEASE:
          amp_ -= amp_ * release_coefficient;
          if (amp_ <= 0.00025f) {
            amp_ = 0.0f;
            stage_ = STAGE_IDLE;
          }
          break;
        case STAGE_IDLE:
          break;
      }
      if (stage_ == STAGE_IDLE) {
        for (int j = i; j < size; ++j) {
          out_l[j] = 0.0f;
          out_r[j] = 0.0f;
        }
        player_.KillAll();
        ResetFilter();
        ResetModulation();
        break;
      }
      const float a = amp_ * gain;
      out_l[i] = SoftLimit(out_l[i] * a);
      out_r[i] = SoftLimit(out_r[i] * a);
    }
  }

  int active_grains() const { return player_.CountActiveGrains(); }

  // For tests and measurements: the state of the modulation after the last
  // rendered block.
  float lfo_phase(int index) const { return lfo_[index].phase(); }
  float lfo_value(int index) const { return lfo_value_[index]; }
  float env_value(int index) const { return env_[index].value(); }
  // Summed modulation of a target, before clamping (0 when nothing is routed).
  float modulation(int target) const { return mod_[target]; }
  // Value the grain engine used: Position 0..1, Size in seconds, Texture
  // 0..1, Pitch in semitones (the Pitch knob plus modulation), Density in Hz.
  float modulated(int target) const { return modulated_[target]; }

 private:
  enum Stage {
    STAGE_IDLE = 0,
    STAGE_ATTACK,
    STAGE_DECAY,
    STAGE_SUSTAIN,
    STAGE_RELEASE,
  };

  // Headroom before the limiter: overlapping grains are normalized by
  // 1/sqrt(n), so fully coherent grains can still sum above 1.
  static constexpr float kOutputGain = 0.7f;

  // A NaN or infinity in a parameter (a corrupt .patch can deliver one: the
  // firmware's range check lets NaN through) would otherwise stick in the
  // voice's running state. Replace it with the default, once per block.
  void SanitizeParams() {
    // Field by field (no tables): nothing here may land on the stack or be
    // copied with memcpy, this runs on the audio path.
    static constexpr Params kDefaults{};
    Fix(&params.position, kDefaults.position);
    Fix(&params.size, kDefaults.size);
    Fix(&params.density, kDefaults.density);
    Fix(&params.pitch, kDefaults.pitch);
    Fix(&params.fine, kDefaults.fine);
    Fix(&params.texture, kDefaults.texture);
    Fix(&params.position_random, kDefaults.position_random);
    Fix(&params.size_random, kDefaults.size_random);
    Fix(&params.pitch_random, kDefaults.pitch_random);
    Fix(&params.jitter, kDefaults.jitter);
    Fix(&params.spread, kDefaults.spread);
    Fix(&params.scan, kDefaults.scan);
    Fix(&params.cutoff, kDefaults.cutoff);
    Fix(&params.resonance, kDefaults.resonance);
    Fix(&params.key_track, kDefaults.key_track);
    Fix(&params.attack, kDefaults.attack);
    Fix(&params.decay, kDefaults.decay);
    Fix(&params.sustain, kDefaults.sustain);
    Fix(&params.release, kDefaults.release);
    Fix(&params.volume, kDefaults.volume);
    Fix(&scan_offset_, 0.0f);
    for (int i = 0; i < kNumLfos; ++i) {
      Fix(&params.lfo[i].rate, kDefaults.lfo[i].rate);
      Fix(&params.lfo[i].depth, kDefaults.lfo[i].depth);
    }
    for (int i = 0; i < kNumModEnvelopes; ++i) {
      Fix(&params.env[i].attack, kDefaults.env[i].attack);
      Fix(&params.env[i].decay, kDefaults.env[i].decay);
      Fix(&params.env[i].sustain, kDefaults.env[i].sustain);
      Fix(&params.env[i].release, kDefaults.env[i].release);
      for (int t = 0; t < kNumModTargets; ++t) {
        Fix(&params.env[i].depth[t], kDefaults.env[i].depth[t]);
      }
    }
  }

  // Runs the LFOs and envelopes for one block and works out the five target
  // values the grain engine will use. Control rate: grains latch Position,
  // Size, Texture and Pitch when they start, and the grain clock takes
  // Density once per block, so there is nothing to interpolate.
  void ComputeModulation(int size, float tempo_bpm) {
    for (int t = 0; t < kNumModTargets; ++t) {
      mod_[t] = 0.0f;
    }
    for (int i = 0; i < kNumLfos; ++i) {
      const LfoParams& p = params.lfo[i];
      // The value at the start of the block, then move on.
      lfo_value_[i] = lfo_[i].Value(p.shape);
      lfo_[i].Advance(LfoFrequency(p, tempo_bpm), size, kSampleRate);
      const float depth = Clamp(p.depth, -1.0f, 1.0f);
      if (p.destination > kLfoDestinationOff && p.destination < kNumLfoDestinations &&
          depth != 0.0f) {
        mod_[p.destination - 1] += lfo_value_[i] * depth;
      }
    }
    for (int i = 0; i < kNumModEnvelopes; ++i) {
      const ModEnvParams& p = params.env[i];
      // Advance first: an envelope with a short attack is already at its
      // peak for the first grain of the note.
      const float value = env_[i].Process(p, size, kSampleRate);
      for (int t = 0; t < kNumModTargets; ++t) {
        const float depth = Clamp(p.depth[t], -1.0f, 1.0f);
        if (depth != 0.0f) {
          mod_[t] += value * depth;
        }
      }
    }

    // Knob value + modulation, clamped to the knob's range. A target with
    // no modulation keeps its knob value bit for bit.
    float m = mod_[MOD_TARGET_POSITION];
    const float position = Clamp(params.position, 0.0f, 1.0f);
    modulated_[MOD_TARGET_POSITION] =
        m != 0.0f ? Clamp(position + m, 0.0f, 1.0f) : position;

    m = mod_[MOD_TARGET_SIZE];
    modulated_[MOD_TARGET_SIZE] = m != 0.0f
        ? ModulateExponentialKnob(params.size, m, kSizeMin, kSizeMax)
        : params.size;

    m = mod_[MOD_TARGET_TEXTURE];
    modulated_[MOD_TARGET_TEXTURE] =
        m != 0.0f ? Clamp(params.texture + m, 0.0f, 1.0f) : params.texture;

    m = mod_[MOD_TARGET_PITCH];
    const float pitch = Clamp(params.pitch, -48.0f, 48.0f);
    modulated_[MOD_TARGET_PITCH] = m != 0.0f
        ? Clamp(pitch + m * kModPitchSemitones, -kPitchKnobRange, kPitchKnobRange)
        : pitch;

    m = mod_[MOD_TARGET_DENSITY];
    modulated_[MOD_TARGET_DENSITY] = m != 0.0f
        ? ModulateExponentialKnob(params.density, m, kDensityMin, kDensityMax)
        : params.density;
  }

  void ResetModulation() {
    for (int i = 0; i < kNumModEnvelopes; ++i) {
      env_[i].Reset();
    }
  }

  static inline void Fix(float* value, float fallback) {
    if (!IsFinite(*value)) {
      *value = fallback;
    }
  }

  // One-pole coefficient reaching ~99.3 % of the target in `seconds`.
  static inline float TimeToCoefficient(float seconds) {
    seconds = Clamp(seconds, 0.001f, 30.0f);
    return 1.0f - FastPow2(-1.4426950f * 5.0f / (seconds * kSampleRate));
  }

  // Trapezoidal state-variable filter, low-pass output.
  static inline float FilterTick(
      float in, float a1, float a2, float a3, float* ic1, float* ic2) {
    const float v3 = in - *ic2;
    const float v1 = a1 * *ic1 + a2 * v3;
    const float v2 = *ic2 + a2 * *ic1 + a3 * v3;
    *ic1 = 2.0f * v1 - *ic1;
    *ic2 = 2.0f * v2 - *ic2;
    return v2;
  }

  void ResetFilter() {
    ic1_[0] = ic1_[1] = 0.0f;
    ic2_[0] = ic2_[1] = 0.0f;
  }

  GranularPlayer<kNumGrains> player_;
  TriggerGenerator trigger_;
  Rng rng_;
  SampleView view_;       // source of the grains currently playing
  SampleView fallback_;   // the built-in tone
  GrainParameters grain_parameters_;

  Lfo lfo_[kNumLfos];
  ModEnvelope env_[kNumModEnvelopes];
  float lfo_value_[kNumLfos] = {0.0f, 0.0f};
  float mod_[kNumModTargets] = {0.0f, 0.0f, 0.0f, 0.0f, 0.0f};
  float modulated_[kNumModTargets] = {0.25f, 0.15f, 0.66f, 0.0f, 16.0f};

  Stage stage_ = STAGE_IDLE;
  float amp_ = 0.0f;
  float note_ = 60.0f;
  float velocity_ = 1.0f;
  float pitch_bend_ = 0.0f;
  float scan_offset_ = 0.0f;
  float cutoff_smoothed_ = -1.0f;
  bool source_chosen_ = false;  // has this note picked sample or tone yet
  bool on_sample_ = false;      // this note plays the user's sample
  float ic1_[2] = {0.0f, 0.0f};
  float ic2_[2] = {0.0f, 0.0f};
};

}  // namespace mote

#endif  // MOTE_ENGINE_H_
