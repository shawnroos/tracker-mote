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
// Randomized grain parameters.
//
// SKAN: adapted from beads/dsp/randomized_parameter.h (pichenettes/eurorack
// f4cfa769). Beads' RandomizedParameter merges a knob, an attenurandomizer
// and a CV input. A Tracker voice has no CV, so only the "attenuverter > 0,
// no CV" branch is kept: the value is blended towards a uniform random value
// by `amount`. The random source is a per-voice Rng instead of the global
// stmlib::Random. RandomWalkModulation, PseudoGaussian and the CV branches
// are not ported.

#ifndef SKAN_DSP_RANDOMIZED_PARAMETER_H_
#define SKAN_DSP_RANDOMIZED_PARAMETER_H_

#include <algorithm>

#include "util.h"

namespace skan {

inline float CenteredUniform(Rng* rng) {
  return 2.0f * rng->GetFloat() - 1.0f;
}

// Beads' BoundedRandomFloat: a random value around 0.5 whose width is itself
// random, bounded by `spread`.
inline float BoundedRandomFloat(Rng* rng, float spread) {
  const float u = rng->GetFloat();
  const float v = rng->GetFloat();
  return 0.5f + (u - 0.5f) * std::min(spread * v, 1.0f);
}

struct RandomizedParameter {
  float base = 0.0f;
  float amount = 0.0f;  // 0..1, Beads' positive attenurandomizer setting

  inline float randomness_amount() const {
    return Abs(amount);
  }

  // Unipolar parameter in [0, 1]: blend from `base` towards a uniform random
  // value in [0, range]. (Beads: value(NULL, 0, range, true).)
  inline float value(Rng* rng, float range = 1.0f) const {
    float result = base;
    if (amount > 0.0f) {
      const float random_value = rng->GetFloat() * range - result;
      result += random_value * amount;
    }
    return Clamp(result, 0.0f, 1.0f);
  }

  // Bipolar offset: base plus a centered random value of +/- range * amount.
  // (Beads: value(NULL, 0, range, false).)
  inline float bipolar_value(Rng* rng, float range) const {
    float result = base;
    if (amount > 0.0f) {
      result += CenteredUniform(rng) * range * amount;
    }
    return result;
  }

  // Beads randomizes pitch over +/- 24 semitones at full amount.
  inline float pitch_value(Rng* rng) const {
    return SemitonesToRatio(bipolar_value(rng, 24.0f));
  }
};

}  // namespace skan

#endif  // SKAN_DSP_RANDOMIZED_PARAMETER_H_
