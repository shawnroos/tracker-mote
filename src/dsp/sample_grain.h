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
// Grain reading from a loaded sample.
//
// SKAN: adapted from beads/dsp/delay_grain.h (pichenettes/eurorack f4cfa769).
// Beads' DelayGrain reads backwards from the write head of a live circular
// delay line. SampleGrain reads forwards (or backwards) through a fixed,
// read-only sample instead. What is kept from Beads: the start-time trimming
// that makes the grain fit in the available audio, the STOP policy when a
// grain reaches a limit, the fade ramp near the limits, 4-point Hermite
// interpolation (same polynomial as beads/dsp/delay_line.h), the roughly
// equal-power pan gain matrix, and the envelope / voice-stealing bookkeeping.
// What changed: the read position is an absolute frame index (int32 + 16-bit
// fraction) rather than a 22.10 delay; the 256-sample "head crossing safety
// zone" becomes an edge fade that shrinks for very short samples; the source
// sample rate is folded into the speed; rendering is per block (amplitude
// pass, then sample pass) instead of per sample; and every tap is
// bounds-checked against the view.

#ifndef SKAN_DSP_SAMPLE_GRAIN_H_
#define SKAN_DSP_SAMPLE_GRAIN_H_

#include <algorithm>
#include <cstdint>

#include "grain.h"
#include "sample_view.h"
#include "util.h"

namespace skan {

#define SKAN_NOINLINE __attribute__((noinline))

class SampleGrain : public Grain {
 public:
  SampleGrain() { }
  ~SampleGrain() { }

  enum {
    // Length of the fade applied next to the first and last frame.
    edge_fade_zone = 256
  };

  // |speed| is clamped to this many source frames per output sample.
  static constexpr float kMaxSpeed = 64.0f;

  // Largest block Render() handles in one call (the Tracker's is 128).
  static constexpr int kMaxRenderSize = 128;

  void Init(float sample_rate) {
    position_ = 0;
    fraction_ = 0;
    increment_ = 65536;
    gain_[0][0] = gain_[0][1] = 0.5f;
    gain_[1][0] = gain_[1][1] = 0.5f;

    envelope_.Init(sample_rate);
    voice_stealing_envelope_.Init();
    remaining_samples_ = 0;
  }

  // Hard stop, used when the source sample changes under the grain.
  void Kill() {
    envelope_.Stop();
    remaining_samples_ = 0;
  }

  // `position` is in source frames, `speed` in source frames per output
  // sample (negative plays backwards), `duration` in output samples.
  inline void Start(
      const SampleView& view,
      float position,
      float speed,
      float duration,
      float shape,
      float gain,
      float pan,
      float fractional_sample) {
    if (!view.valid()) {
      Kill();
      return;
    }
    const float last = static_cast<float>(view.frames - 1u);

    speed = Clamp(speed, -kMaxSpeed, kMaxSpeed);
    duration = Clamp(duration, 8.0f, 16777216.0f);
    position += fractional_sample * speed;

    // Trim duration so that there's enough audio for the grain.
    const float abs_speed = Abs(speed);
    if (abs_speed > 0.0f) {
      duration = std::min(duration, std::max(last / abs_speed, 8.0f));
    }

    const float travel = std::min(duration * abs_speed, last);
    if (speed > 0.0f) {
      // Trim the start so we don't run past the last frame.
      position = std::min(position, last - travel);
    } else if (speed < 0.0f) {
      // Trim the start so we don't run past the first frame.
      position = std::max(position, travel);
    }
    position = Clamp(position, 0.0f, last);

    position_ = static_cast<int32_t>(position);
    fraction_ = static_cast<int32_t>(
        (position - static_cast<float>(position_)) * 65536.0f);
    fraction_ = ClampInt(fraction_, 0, 65535);
    increment_ = static_cast<int32_t>(speed * 65536.0f);

    // Roughly equal power. Uses first order approximation of square root.
    pan = Clamp(pan, 0.0f, 1.0f);
    if (view.stereo) {
      if (pan < 0.5f) {
        // Destination Source
        pan *= 2.0f;
        gain_[0][0] = gain;
        gain_[1][0] = 0.0f;
        gain_[1][1] = pan * (2.0f - pan) * gain;
        gain_[0][1] = (1.0f - pan) * (1.0f + pan) * gain;
      } else {
        // Destination Source
        pan = 1.0f - pan;
        pan *= 2.0f;
        gain_[1][1] = gain;
        gain_[0][1] = 0.0f;
        gain_[0][0] = pan * (2.0f - pan) * gain;
        gain_[1][0] = (1.0f - pan) * (1.0f + pan) * gain;
      }
    } else {
      gain_[1][0] = pan * (2.0f - pan) * gain;
      gain_[0][0] = (1.0f - pan) * (1.0f + pan) * gain;
      gain_[0][1] = gain_[1][1] = 0.0f;
    }

    envelope_.Start(duration, shape, fractional_sample);
    remaining_samples_ = int(duration);

    voice_stealing_envelope_.ResetAndPause();
  }

  // Adds `size` samples of this grain to out_l / out_r. `scratch` must hold
  // kMaxRenderSize floats; it is owned by the caller so that the render path
  // keeps a small stack frame (the audio interrupt's stack is not ours).
  inline void Render(
      const SampleView& view,
      float* out_l,
      float* out_r,
      int size,
      float* scratch) {
    if (done()) {
      return;
    }
    if (!view.valid()) {
      Kill();
      return;
    }
    // The frame layout is a compile-time constant in the two common cases
    // (the Tracker's sample store delivers mono), so the tap addressing
    // needs no multiply.
    if (view.stride == 1u) {
      RenderInternal<1>(view, out_l, out_r, size, scratch);
    } else if (view.stride == 2u) {
      RenderInternal<2>(view, out_l, out_r, size, scratch);
    } else {
      RenderInternal<0>(view, out_l, out_r, size, scratch);
    }
  }

 private:
  // Two passes per block. First the amplitude (grain envelope x voice
  // stealing fade) goes into the caller's scratch buffer; then one loop reads the
  // sample. Away from the ends of the sample that loop has no bounds work to
  // do: a single unsigned compare proves all four interpolation taps are
  // inside the view. Near the ends it falls back to clamped taps plus the
  // edge fade. Sample for sample the result is what Beads' per-sample
  // Render() computes.
  // kStride: 1 = mono, 2 = stereo, 0 = any other frame width (the first two
  // words of each frame are used). Not inlined on purpose: each layout keeps
  // its own compact stack frame instead of bloating the caller's.
  template<int kStride>
  SKAN_NOINLINE void RenderInternal(
      const SampleView& view,
      float* __restrict__ out_l,
      float* __restrict__ out_r,
      int size,
      float* __restrict__ amplitude) {
    if (size > kMaxRenderSize) {
      size = kMaxRenderSize;
    }

    int count = envelope_.Render(amplitude, size);
    count = voice_stealing_envelope_.Apply(amplitude, count);

    const int16_t* const data = view.data;
    const int32_t last = static_cast<int32_t>(view.frames - 1u);
    const int32_t stride =
        kStride != 0 ? kStride : static_cast<int32_t>(view.stride);
    const bool stereo = stride >= 2;
    const int32_t fade_zone = std::max<int32_t>(
        1, std::min<int32_t>(edge_fade_zone, last / 4));
    const float fade_scale = 1.0f / static_cast<float>(fade_zone);
    const float kScale = 1.0f / 32768.0f;
    const float g00 = gain_[0][0] * kScale;
    const float g01 = gain_[0][1] * kScale;
    const float g10 = gain_[1][0] * kScale;
    const float g11 = gain_[1][1] * kScale;

    // Positions in [interior_low, interior_low + interior_span] are at least
    // 2 frames and one fade zone away from both ends.
    const int32_t interior_low = std::max<int32_t>(fade_zone, 2);
    const bool has_interior = last >= 2 * interior_low;
    const uint32_t interior_span =
        has_interior ? static_cast<uint32_t>(last - 2 * interior_low) : 0u;

    int32_t position = position_;
    int32_t fraction = fraction_;
    const int32_t increment = increment_;
    bool stopped = false;

    int n = 0;
#ifdef SKAN_DIRECT
    // A grain moves monotonically, including in reverse. If both endpoints
    // are interior, all four taps stay in bounds and no edge fade applies.
    // Keep phase relative to the first frame: 128 steps at up to 64 frames
    // each fit in signed 16.16 even when the source is much longer.
    if constexpr (kStride == 1) {
      if (count > 0 && has_interior &&
          static_cast<uint32_t>(position - interior_low) <= interior_span) {
        const int32_t end = position + ((fraction + (count - 1) * increment) >> 16);
        if (static_cast<uint32_t>(end - interior_low) <= interior_span) {
          const int16_t* const start = data + position;
          int32_t phase = fraction;
          for (; n < count; ++n) {
            const int16_t* p = start + (phase >> 16);
            const float t = FrameFraction(phase);
            const float s = Hermite(p[-1], p[0], p[1], p[2], t) * amplitude[n];
            out_l[n] += s * g00;
            out_r[n] += s * g10;
            phase += increment;
          }
          position += phase >> 16;
          fraction = phase & 0xffff;
        }
      }
    }
#endif
    for (; n < count; ++n) {
      const float t = FrameFraction(fraction);
      float a = amplitude[n];
      const int16_t* p0;
      const int16_t* p1;
      const int16_t* p2;
      const int16_t* p3;

      if (has_interior &&
          static_cast<uint32_t>(position - interior_low) <= interior_span) {
        p1 = data + position * stride;
        p0 = p1 - stride;
        p2 = p1 + stride;
        p3 = p2 + stride;
      } else {
        // Policy at the limits of the sample: stop (Beads'
        // HEAD_CROSSING_POLICY_STOP).
        if (position < 0 || position > last) {
          stopped = true;
          break;
        }
        const int32_t i1 = position;
#ifdef SKAN_DIRECT
        // A fade can cover 256 frames, but clamping is needed only at
        // the first frame and the final two. Keep the fade in both cases.
        if (kStride == 1 && i1 > 0 && i1 + 2 <= last) {
          p1 = data + i1;
          p0 = p1 - 1;
          p2 = p1 + 1;
          p3 = p1 + 2;
        } else
#endif
        {
          const int32_t i0 = i1 > 0 ? i1 - 1 : 0;
          const int32_t i2 = i1 < last ? i1 + 1 : last;
          const int32_t i3 = i1 + 2 <= last ? i1 + 2 : last;
          p0 = data + i0 * stride;
          p1 = data + i1 * stride;
          p2 = data + i2 * stride;
          p3 = data + i3 * stride;
        }
        // Fade near the first and last frame, so a grain that reaches a
        // limit does not click.
        if (i1 < fade_zone || i1 > last - fade_zone) {
          const float p = static_cast<float>(i1) + t;
          const float d = std::min(p, static_cast<float>(last) - p);
          a *= SmoothStep(Clamp(d * fade_scale, 0.0f, 1.0f));
        }
      }

      if (stereo) {
        const float l = Hermite(p0[0], p1[0], p2[0], p3[0], t) * a;
        const float r = Hermite(p0[1], p1[1], p2[1], p3[1], t) * a;
        out_l[n] += l * g00 + r * g01;
        out_r[n] += l * g10 + r * g11;
      } else {
        const float s = Hermite(p0[0], p1[0], p2[0], p3[0], t) * a;
        out_l[n] += s * g00;
        out_r[n] += s * g10;
      }

      const int32_t f = fraction + increment;
      position += f >> 16;
      fraction = f & 0xffff;
    }

    if (stopped) {
      position_ = 0;
      fraction_ = 0;
      envelope_.Stop();
      remaining_samples_ = 0;
      return;
    }
    position_ = position;
    fraction_ = fraction;
    remaining_samples_ -= count;
    if (done()) {
      remaining_samples_ = 0;
    }
  }

  // The low half of a signed 16.16 cursor is an unsigned fraction, even
  // in reverse. FPv5 can extract and scale it in a single conversion.
  static inline float FrameFraction(int32_t phase) {
#if defined(SKAN_DIRECT) && defined(__ARM_ARCH_7EM__) && defined(__ARM_FP)
    float fraction;
    asm("vmov %0, %1\n\t"
        "vcvt.f32.u16 %0, %0, #16"
        : "=t"(fraction) : "r"(phase));
    return fraction;
#elif defined(SKAN_DIRECT)
    return static_cast<float>(phase & 0xffff) * (1.0f / 65536.0f);
#else
    return static_cast<float>(phase) * (1.0f / 65536.0f);
#endif
  }

  // Same polynomial as DelayLine::Read<INTERPOLATION_HERMITE> in Beads.
  static inline float Hermite(
      int16_t s0, int16_t s1, int16_t s2, int16_t s3, float t) {
    const float x0 = static_cast<float>(s0);
    const float x1 = static_cast<float>(s1);
    const float x2 = static_cast<float>(s2);
    const float x3 = static_cast<float>(s3);
    const float c = (x2 - x0) * 0.5f;
    const float v = x1 - x2;
    const float w = c + v;
    const float a = w + v + (x3 - x1) * 0.5f;
    const float b_neg = w + a;
    return (((a * t) - b_neg) * t + c) * t + x1;
  }

  float gain_[2][2] = {{0.5f, 0.5f}, {0.5f, 0.5f}};

  int32_t position_ = 0;   // integer frame index
  int32_t fraction_ = 0;   // 16-bit fraction of a frame
  int32_t increment_ = 65536;  // 16.16 frames per output sample
};

}  // namespace skan

#endif  // SKAN_DSP_SAMPLE_GRAIN_H_
