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
// Envelope for granular synthesis.
//
// Mote: adapted from beads/dsp/grain_envelope.h (pichenettes/eurorack
// f4cfa769). Changes: namespace beads -> mote, stmlib::SmoothStep replaced by
// the copy in util.h, DISALLOW_COPY_AND_ASSIGN dropped, members given default
// values so a default-constructed envelope is "done", and a block version of
// Render() added. The envelope maths is unchanged; all time constants are
// derived from the sample rate passed to Init() (Mote passes 44100 Hz, Beads
// passed 48/32/24 kHz).

#ifndef MOTE_DSP_GRAIN_ENVELOPE_H_
#define MOTE_DSP_GRAIN_ENVELOPE_H_

#include <algorithm>

#include "util.h"

namespace mote {

class GrainEnvelope {
 public:
  GrainEnvelope() { }
  ~GrainEnvelope() { }
  
  inline void Init(float sample_rate) {
    stage_ = STAGE_DONE;
    phase_ = 0.0f;
    phase_increment_[STAGE_ATTACK] = 0.5f;
    phase_increment_[STAGE_SUSTAIN] = 0.5f;
    phase_increment_[STAGE_RELEASE] = 0.5f;
    phase_increment_[STAGE_DONE] = 0.0f;
    smoothness_ = 0.0f;
    
    min_attack_ = 0.0005f * sample_rate;
    min_release_ = 0.010f * sample_rate;
  }

  inline void Start(float duration, float shape) {
    stage_ = STAGE_ATTACK;
    phase_ = 0.0f;
    
    const float sustain = std::max(1.0f - 3.0f * shape, 0.0f);
    shape = (shape - 0.33333333f) * 1.5f;
    if (shape < 0.0f) {
      shape = 0.0f;
    } else if (shape < 0.5f) {
      shape = shape * shape * shape * 4.0f;
    }
    const float attack = shape;
    const float release = (1.0f - attack) * (1.0f - sustain);
    
    //          attack     sustain     release     smoothness
    // ------------------------------------------------------
    // Square        0           1           0              0
    //               0         0.5           0              0
    // Decay         0           0           1              0
    //            0.25           0        0.75            0.5
    // Bell        0.5           0         0.5              1
    //            0.75           0        0.25            0.5
    // Reverse       1           0           0              0
    
    const float attack_duration = std::max(
        duration * attack,
        min_attack_ * (1.0f + 3.0f * sustain));
    const float sustain_duration = std::max(duration * sustain, 2.0f);
    const float release_duration = std::max(duration * release, min_release_);
    
    phase_increment_[STAGE_ATTACK] = 1.0f / attack_duration;
    phase_increment_[STAGE_SUSTAIN] = 1.0f / sustain_duration;
    phase_increment_[STAGE_RELEASE] = 1.0f / release_duration;
    smoothness_ = attack < 0.5f ? 2.0f * attack : 2.0f - 2.0f * attack;
  }

  inline void Start(float duration, float shape, float fractional_sample) {
    Start(duration, shape);
    phase_ += phase_increment_[stage_] * fractional_sample;
    WrapPhase();
  }
  
  inline void Stop() {
    stage_ = STAGE_DONE;
  }

  inline void WrapPhase() {
    if (phase_ >= 1.0f) {
      const float t = (phase_ - 1.0f) / phase_increment_[stage_];
      stage_ = Stage(int(stage_) + 1);
      phase_ = t * phase_increment_[stage_];
    }
  }

  inline float Render() {
    if (stage_ == STAGE_DONE) {
      return 0.0f;
    }

    float value;
    if (stage_ == STAGE_SUSTAIN) {
      value = 1.0f;
    } else {
      const bool attack = stage_ == STAGE_ATTACK;
      const float t = attack ? phase_ : 1.0f - phase_;
      const float base = attack ? t : (t * t) * (t * t);
      value = base + (SmoothStep(t) - base) * smoothness_;
    }

    phase_ += phase_increment_[stage_];
    WrapPhase();
    
    return value;
  }

  // Mote: renders up to `size` samples into `out` and returns how many were
  // written before the envelope completed. Sample for sample this produces
  // the same values as calling Render() `size` times; the stage test is
  // hoisted out of the per-sample loop.
  inline int Render(float* out, int size) {
    int n = 0;
    while (n < size && stage_ != STAGE_DONE) {
      const float increment = phase_increment_[stage_];
      float phase = phase_;
      if (stage_ == STAGE_SUSTAIN) {
        while (n < size && phase < 1.0f) {
          out[n++] = 1.0f;
          phase += increment;
        }
      } else if (stage_ == STAGE_ATTACK) {
        const float smoothness = smoothness_;
        while (n < size && phase < 1.0f) {
          const float t = phase;
          out[n++] = t + (SmoothStep(t) - t) * smoothness;
          phase += increment;
        }
      } else {
        const float smoothness = smoothness_;
        while (n < size && phase < 1.0f) {
          const float t = 1.0f - phase;
          const float base = (t * t) * (t * t);
          out[n++] = base + (SmoothStep(t) - base) * smoothness;
          phase += increment;
        }
      }
      phase_ = phase;
      WrapPhase();
    }
    return n;
  }

  inline bool done() const {
    return stage_ >= STAGE_DONE;
  }

 private:
  enum Stage {
    STAGE_ATTACK,
    STAGE_SUSTAIN,
    STAGE_RELEASE,
    STAGE_DONE,
    STAGE_LAST
  };
  
  Stage stage_ = STAGE_DONE;
  float phase_ = 0.0f;
  float phase_increment_[STAGE_LAST] = {0.5f, 0.5f, 0.5f, 0.0f};
  float smoothness_ = 0.0f;
  
  float min_attack_ = 22.05f;
  float min_release_ = 441.0f;
};

}  // namespace mote

#endif  // MOTE_DSP_GRAIN_ENVELOPE_H_
