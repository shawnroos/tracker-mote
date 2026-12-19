// Copyright 2017 Emilie Gillet.
//
// Author: Emilie Gillet (emilie.o.gillet@gmail.com)
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
// 
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
// 
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
// THE SOFTWARE.
// 
// See http://creativecommons.org/licenses/MIT/ for more information.
//
// -----------------------------------------------------------------------------
//
// Granular player.
//
// SKAN: adapted from beads/dsp/granular_player.h and
// beads/dsp/delay_granular_player.h (pichenettes/eurorack f4cfa769).
//
// Kept from Beads: the grain pool with a priority list, the voice-stealing
// scheduler in SortGrainList() (rotate when grains arrive faster than 25 ms,
// partial sort by remaining time otherwise, graded fade-outs of the first
// four candidates), the 1/sqrt(active grains) amplitude normalization, and
// the three time constants below. They are all expressed in seconds and
// scaled by the sample rate given to Init(): Beads runs this code at 48, 32
// or 24 kHz depending on the quality setting; SKAN runs it at the Tracker's
// 44.1 kHz.
//
// Changed: grains are SampleGrain (read a loaded sample) instead of
// DelayGrain (read a live delay line); the pool is 12 grains per voice
// instead of one pool of 32, because a Tracker patch plays up to 4 voices;
// grain size is given in seconds instead of through Beads' SIZE knob law
// (ComputeGrainDuration), and its randomization blends in the log domain,
// which is what Beads' knob-domain blend amounts to; reverse playback is a
// separate direction setting instead of the left half of the SIZE knob;
// stereo spread is an explicit parameter instead of being derived from the
// total amount of randomization; the monophonic mode is not ported; random
// numbers come from a per-voice Rng; rendering is per block.

#ifndef SKAN_DSP_GRANULAR_PLAYER_H_
#define SKAN_DSP_GRANULAR_PLAYER_H_

#include <algorithm>

#include "randomized_parameter.h"
#include "sample_grain.h"
#include "sample_view.h"
#include "util.h"

namespace skan {

// These three constants can be adjusted, but the inequality:
// kInstantCrossfadeTime < kSimpleSchedulerThreshold < kPreemptiveCrossfadeTime
// must be preserved (the code relies on that inequality to avoid std::sort).
const float kInstantCrossfadeTime = 0.005f;
const float kSimpleSchedulerThreshold = 0.025f;
const float kPreemptiveCrossfadeTime = 0.1f;

// Beads' grain durations span 4 s * 2^-9 .. 4 s.
const float kMinGrainDuration = 0.0078125f;  // seconds
const float kMaxGrainDuration = 4.0f;        // seconds

enum GrainDirection {
  GRAIN_DIRECTION_FORWARD = 0,
  GRAIN_DIRECTION_REVERSE = 1,
  GRAIN_DIRECTION_BOTH = 2,
};

struct GrainParameters {
  RandomizedParameter position;  // 0..1 across the sample
  float size = 0.15f;            // seconds
  float size_random = 0.0f;      // 0..1
  float shape = 0.66f;           // 0..1, Beads' SHAPE
  float pitch_ratio = 1.0f;      // source frames per output sample
  float pitch_random = 0.0f;     // 0..1, +/- 24 semitones at 1
  float spread = 0.0f;           // 0..1
  int direction = GRAIN_DIRECTION_FORWARD;
};

template<int num_grains>
class GranularPlayer {
 public:
  GranularPlayer() { Init(44100.0f); }
  ~GranularPlayer() { }

  // The priority list holds pointers into this object.
  GranularPlayer(const GranularPlayer&) = delete;
  GranularPlayer& operator=(const GranularPlayer&) = delete;

  enum {
    NUM_GRAINS = num_grains
  };

  inline void Init(float sample_rate) {
    instant_crossfade_time_ = int(sample_rate * kInstantCrossfadeTime);
    preemptive_crossfade_time_ = int(sample_rate * kPreemptiveCrossfadeTime);
    simple_scheduler_threshold_ = int(sample_rate * kSimpleSchedulerThreshold);

    grain_interval_ = 1;

    sample_rate_ = sample_rate;
    Reset();
  }

  inline void Reset() {
    for (int i = 0; i < num_grains; ++i) {
      grain_[i].Init(sample_rate_);
      grain_priority_list_[i] = &grain_[i];
    }
  }

  inline int CountActiveGrains() const {
    int num_active_grains = 0;
    for (int i = 0; i < num_grains; ++i) {
      if (!grain_[i].done()) {
        ++num_active_grains;
      }
    }
    return num_active_grains;
  }

  inline float ComputeGrainDuration(const GrainParameters& p, Rng* rng) const {
    float seconds = Clamp(p.size, kMinGrainDuration, kMaxGrainDuration);
    if (p.size_random > 0.0f) {
      const float lo = FastLog2(kMinGrainDuration);
      const float hi = FastLog2(kMaxGrainDuration);
      float log_size = FastLog2(seconds);
      const float random_value = lo + (hi - lo) * rng->GetFloat() - log_size;
      log_size += random_value * Clamp(p.size_random, 0.0f, 1.0f);
      seconds = Clamp(FastPow2(log_size), kMinGrainDuration, kMaxGrainDuration);
    }
    return seconds * sample_rate_;
  }

  // Starts one grain (Beads: the `if (trigger.trigger)` block of
  // DelayGranularPlayer::Render).
  SKAN_NOINLINE void StartGrain(
      const SampleView& view,
      const GrainParameters& p,
      Rng* rng,
      float fractional_sample) {
    if (!view.valid()) {
      return;
    }

    const float num_active_grains = float(CountActiveGrains() + 1);
    const float amplitude = 1.0f / Sqrt(num_active_grains);
    const float pan = BoundedRandomFloat(rng, 4.0f * Clamp(p.spread, 0.0f, 1.0f));

    bool reverse = p.direction == GRAIN_DIRECTION_REVERSE;
    if (p.direction == GRAIN_DIRECTION_BOTH) {
      reverse = rng->GetFloat() < 0.5f;
    }

    RandomizedParameter pitch;
    pitch.base = 0.0f;
    pitch.amount = Clamp(p.pitch_random, 0.0f, 1.0f);
    const float speed = (reverse ? -1.0f : 1.0f) * p.pitch_ratio *
        pitch.pitch_value(rng) * view.rate_ratio;

    const float position =
        p.position.value(rng) * static_cast<float>(view.frames - 1u);

    new_grain()->Start(
        view,
        position,
        speed,
        ComputeGrainDuration(p, rng),
        Clamp(p.shape, 0.0f, 1.0f),
        amplitude, pan,
        fractional_sample);
    SortGrainList();
  }

  // Adds `size` samples of every active grain to out_l / out_r.
  SKAN_NOINLINE void Render(
      const SampleView& view, float* out_l, float* out_r, int size) {
    for (int i = 0; i < num_grains; ++i) {
      grain_[i].Render(view, out_l, out_r, size, scratch_);
    }
    // Required to estimate the timing between grains (Beads: Tick()).
    grain_interval_ += size;
    if (grain_interval_ > 0x10000000) {
      grain_interval_ = 0x10000000;
    }
  }

  // Stops every grain at once (the source sample changed or went away).
  inline void KillAll() {
    for (int i = 0; i < num_grains; ++i) {
      grain_[i].Kill();
    }
  }

 private:
  inline SampleGrain* new_grain() { return grain_priority_list_[0]; }

  inline void SortGrainList() {
    // Whenever a new grain is started, we subject the first N grains to various
    // crossfades, so they terminate quickly in case a new grain is started
    // afterwards.
    const int num_safety_grains = 4;
    int fade_time[num_safety_grains];

    if (grain_interval_ < simple_scheduler_threshold_) {
      // When the grains are arriving very fast, we simply assume that the
      // first grain will be done or close to completion, and we steal it.
      //
      // The newly created grain is moved back at the end of the list.
      // (Beads: std::rotate by one. Written out so the audio path makes
      // no libc call: the library version lowers to memmove.)
      SampleGrain* const first = grain_priority_list_[0];
      for (int i = 0; i + 1 < num_grains; ++i) {
        grain_priority_list_[i] = grain_priority_list_[i + 1];
      }
      grain_priority_list_[num_grains - 1] = first;

      fade_time[0] = grain_interval_ + 1;
      fade_time[1] = instant_crossfade_time_;
      fade_time[2] = instant_crossfade_time_;
      fade_time[3] = preemptive_crossfade_time_;

      if (grain_interval_ > instant_crossfade_time_) {
        std::swap(fade_time[0], fade_time[2]);
      }
    } else {
      // The grains are generated at a rate not too high to allow the grain
      // list to be resorted. The sorting criterion is how much time
      // is left for a grain to play. Thus, the grains at the beginning of the
      // list will be the best candidates to "steal" without causing a drastic
      // change in texture. If the overlap is not too high, they are very
      // likely to have already completed their course anyway.
      std::partial_sort(
          &grain_priority_list_[0],
          &grain_priority_list_[num_safety_grains],
          &grain_priority_list_[num_grains],
          SampleGrain::Compare);

      fade_time[0] = instant_crossfade_time_;
      fade_time[1] = instant_crossfade_time_;
      fade_time[2] = grain_interval_;
      fade_time[3] = preemptive_crossfade_time_;

      if (grain_interval_ > preemptive_crossfade_time_) {
        std::swap(fade_time[2], fade_time[3]);
      }
    }

    // We make sure the grains at the beginning of the list will terminate
    // quickly and that not much damage will happen when they are stolen.
    for (int i = 0; i < num_safety_grains; ++i) {
      grain_priority_list_[i]->FadeOut(fade_time[i]);
    }
    grain_interval_ = 0;
  }

  SampleGrain grain_[num_grains];
  SampleGrain* grain_priority_list_[num_grains];

  // Per-block amplitude buffer shared by the grains of this player.
  float scratch_[SampleGrain::kMaxRenderSize];

  int preemptive_crossfade_time_ = 4410;
  int instant_crossfade_time_ = 220;
  int simple_scheduler_threshold_ = 1102;

  float sample_rate_ = 44100.0f;

  int grain_interval_ = 1;
};

}  // namespace skan

#endif  // SKAN_DSP_GRANULAR_PLAYER_H_
