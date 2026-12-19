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
// Grain trigger generator.
//
// SKAN: adapted from TriggerGenerator::RenderPulseTrain in
// beads/dsp/trigger_generator.cc (pichenettes/eurorack f4cfa769). Kept: the
// phase accumulator with sub-sample trigger timing (fractional_sample), the
// reset-on-gate-rising behaviour and the exponentially distributed interval
// ratio of Beads' "random" density half (-1 / log(1 - x)). Changed: Beads
// selects "regular" or "random" with the two halves of the DENSITY knob and
// derives the rate from knob position; SKAN takes the rate directly in Hz and
// a continuous `jitter` amount that blends the interval ratio from 1 (regular)
// to Beads' random ratio. The clock divider, the tap mode, the external gate
// input and the audio-rate tracker are not ported. Instead of one Output per
// sample, Next() reports how many samples remain until the next trigger, so
// the caller can render whole segments.

#ifndef SKAN_DSP_TRIGGER_GENERATOR_H_
#define SKAN_DSP_TRIGGER_GENERATOR_H_

#include "util.h"

namespace skan {

// Beads caps the regular grain rate at C3 (130.81 Hz).
const float kMaxGrainFrequency = 130.81278f;  // Hz

class TriggerGenerator {
 public:
  TriggerGenerator() { }
  ~TriggerGenerator() { }

  void Init(float sample_rate) {
    one_hertz_ = 1.0f / sample_rate;
    phase_ = 0.0f;
    ratio_ = 1.0f;
    pending_reset_ = false;
  }

  // Equivalent of a rising gate in Beads: the next sample fires a trigger and
  // restarts the phase.
  void Reset() { pending_reset_ = true; }

  // Sets the grain rate in Hz and the jitter amount in [0, 1].
  void Configure(float rate_hz, float jitter) {
    frequency_ = Clamp(rate_hz, 0.01f, kMaxGrainFrequency) * one_hertz_;
    jitter_ = Clamp(jitter, 0.0f, 1.0f);
  }

  // Advances the clock by up to `size` samples. Returns the offset in
  // [0, size) of the next trigger, or `size` if there is none; in the first
  // case the clock stands just after that sample and *fractional_sample
  // holds the sub-sample time elapsed since the exact trigger instant.
  int Next(int size, Rng* rng, float* fractional_sample) {
    for (int i = 0; i < size; ++i) {
      // Beads constrains f to [0.000001, 0.25]; the tighter upper bound caps
      // the burst rate (and so the per-block event count) at 0.04 * 44100 =
      // 1764 Hz.
      const float f = Clamp(frequency_ * ratio_, 0.000001f, 0.04f);
      phase_ += f;

      float t = 0.0f;
      bool reset = false;
      if (pending_reset_) {
        pending_reset_ = false;
        phase_ = 0.0f;
        reset = true;
      } else if (phase_ >= 1.0f) {
        phase_ -= 1.0f;
        if (phase_ >= 1.0f) {
          phase_ = 0.0f;
        }
        t = phase_ / f;
        reset = true;
      }

      if (reset) {
        if (jitter_ > 0.0f) {
          const float random_ratio =
              -1.0f / LogOneMinusX(0.1f + 0.9f * rng->GetFloat());
          ratio_ = 1.0f + (random_ratio - 1.0f) * jitter_;
        } else {
          ratio_ = 1.0f;
        }
        *fractional_sample = t;
        return i;
      }
    }
    return size;
  }

  // 1 when grains are perfectly periodic, 0 when fully randomized.
  float regularity() const { return 1.0f - jitter_; }

 private:
  static inline float LogOneMinusX(float x) {
    return -x * (1.0f + x * (0.5f + x * (0.3333f + x * 0.25f)));
  }

  float phase_ = 0.0f;
  float frequency_ = 0.0005f;
  float ratio_ = 1.0f;
  float jitter_ = 0.0f;
  float one_hertz_ = 1.0f / 44100.0f;
  bool pending_reset_ = false;
};

}  // namespace skan

#endif  // SKAN_DSP_TRIGGER_GENERATOR_H_
