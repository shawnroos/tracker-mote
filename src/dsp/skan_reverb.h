// Copyright 2014 Emilie Gillet.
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
// Adapted for Polyverb by Wojciech Jakóbczyk (jakobczyk.woj@gmail.com)
//
// -----------------------------------------------------------------------------
//

// Adapted for SKAN from Tracker CE's ReverbModelMutable (24e7d401).
// Fixed 44.1 kHz stereo tank. One set of lines per part, not per voice.
#pragma once
#include "util.h"

namespace skan {
struct Space {
  float mix = 0, decay = 0.55f, tone = 0.55f, diffusion = 0.6f;
  float shimmer = 0, freeze = 0;
};

class Reverb {
  template<int N>
  struct Line {
    float data[N];
#ifdef SKAN_DIRECT
    // During the first lap, head + offset is negative for a tap that
    // still points into the previous tail. Reset needs no buffer clear.
    int head = -N;
    void Reset() { head = -N; }
    float ReadHead() const { return head < 0 ? 0.0f : data[head]; }
    float Read(int offset) const {
      const int i = head + offset;
      if (i < 0) return 0.0f;
      return data[i >= N ? i - N : i];
    }
    void Push(float x) {
      data[head < 0 ? head + N : head] = x;
      if (++head == N) head = 0;
    }
#else
    int head = 0, valid = 0;
    float ReadHead() const { return Read(0); }
    float Read(int offset) const {
      if (offset < N - valid) return 0;
      int i = head + offset;
      return data[i >= N ? i - N : i];
    }
    void Push(float x) {
      if (valid < N) ++valid;
      data[head] = x;
      if (++head == N) head = 0;
    }
    float Allpass(float x, float k) {
      float y = ReadHead();
      float v = x + k * y;
      Push(v);
      return y - k * v;
    }
#endif
    float Tap(float offset) const {
      const int whole = static_cast<int>(offset);
#ifdef SKAN_DIRECT
      // Only the fill boundary and ring seam need two separate reads.
      const int i = head + whole;
      if (static_cast<unsigned>(i) < N - 1u) {
        const float a = data[i];
        return a + (data[i + 1] - a) * (offset - whole);
      }
#endif
      const float a = Read(whole);
      return a + (Read(whole + 1) - a) * (offset - whole);
    }
    // Relative tap advances one sample faster than the head: 2x playback.
    // Two 93 ms windows overlap at 50%, with complementary smoothstep gains.
    float Octave(int phase, float w) const {
      static_assert(N > 4096 + 64);
      return Read(phase + 64) * w + Read((phase ^ 2048) + 64) * (1 - w);
    }
  };
#ifdef SKAN_DIRECT
  // Allpasses only read the oldest sample. A negative cursor marks the
  // first trip through the ring, before any of the old data is readable.
  template<int N>
  struct Diffuser {
    float data[N];
    int head = -N;
    void Reset() { head = -N; }
    float Allpass(float x, float k) {
      const int i = head < 0 ? head + N : head;
      const float y = head < 0 ? 0.0f : data[i];
      const float v = x + k * y;
      data[i] = v;
      if (++head == N) head = 0;
      return y - k * v;
    }
  };
#else
  template<int N> using Diffuser = Line<N>;
#endif
  Diffuser<207> ap1_;
  Diffuser<295> ap2_;
  Diffuser<440> ap3_;
  Diffuser<726> ap4_;
  Diffuser<3007> left1_;
  Diffuser<3707> left2_;
  Diffuser<3480> right1_;
  Diffuser<3028> right2_;
  Line<6203> left_;
  Line<8699> right_;
  float lpIn_ = 0, lpL_ = 0, lpR_ = 0;
  float phase_ = 0, mix_ = 0, hold_ = 0, shimmer_ = 0;
  int pitchPhase_ = 0;
  bool clean_ = true;

 public:
  // Invalidate history rather than clearing 120 KB on the audio thread.
  void Reset() {
#ifdef SKAN_DIRECT
    ap1_.Reset(); ap2_.Reset(); ap3_.Reset(); ap4_.Reset();
    left1_.Reset(); left2_.Reset(); right1_.Reset(); right2_.Reset();
    left_.Reset(); right_.Reset();
#else
    ap1_.valid = ap2_.valid = ap3_.valid = ap4_.valid = 0;
    left1_.valid = left2_.valid = left_.valid = 0;
    right1_.valid = right2_.valid = right_.valid = 0;
#endif
    lpIn_ = lpL_ = lpR_ = phase_ = mix_ = shimmer_ = hold_ = 0;
    pitchPhase_ = 0;
    clean_ = true;
  }

  void Process(float* left, float* right, int count, const Space& space) {
    if (count <= 0 || (space.mix == 0 && mix_ == 0 && clean_)) return;
    if (clean_) {
      hold_ = space.freeze;
      shimmer_ = space.shimmer;
    }
    clean_ = false;
    const float k = 0.35f + 0.4f * space.diffusion;
    const float lp = 0.05f + 0.9f * space.tone * space.tone;
    const float feedback = 0.16f + 0.81f * space.decay;
    const float step = (space.mix - mix_) / count;
    const float shimmerStep = (space.shimmer - shimmer_) / count;
    for (int i = 0; i < count; ++i) {
      mix_ += step;
      hold_ += Clamp(space.freeze - hold_, -1.0f / 1024, 1.0f / 1024);
      shimmer_ += shimmerStep;
      const float input = space.freeze == 0 && space.mix > 0
                              ? (left[i] + right[i]) * 0.25f : 0;
      lpIn_ += lp * (input - lpIn_);
      float x = ap2_.Allpass(ap1_.Allpass(lpIn_, -k), -k);
      x = ap4_.Allpass(ap3_.Allpass(x, -k), -k);
      phase_ += 0.37f / 44100;
      if (phase_ >= 1) phase_ -= 1;
      float motion = 2 * Abs(phase_ - 0.5f);
      motion = 32 * motion * motion * (3 - 2 * motion);
      float a = right_.Tap(2 + motion);
      float b = left_.Tap(34 - motion);
      if (shimmer_ > 0 && hold_ < 1) {
        const float t = Abs(pitchPhase_ - 2048.0f) / 2048;
        const float w = 1 - t * t * (3 - 2 * t);
        const float amount = 0.48f * shimmer_;
        a += amount * (right_.Octave(pitchPhase_, w) - a);
        b += amount * (left_.Octave(pitchPhase_, w) - b);
      }
      pitchPhase_ = (pitchPhase_ + 1) & 4095;
      // Fade to a lossless loop of pure delays and allpasses. No damping,
      // interpolation, new input or repeated pitch gain at full hold.
      const float normalL = lpL_ + lp * (x + feedback * a - lpL_);
      const float normalR = lpR_ + lp * (x + feedback * b - lpR_);
      lpL_ = (1 - hold_) * normalL + hold_ * right_.ReadHead();
      lpR_ = (1 - hold_) * normalR + hold_ * left_.ReadHead();
      const float l = left2_.Allpass(left1_.Allpass(lpL_, k), -k);
      const float r = right2_.Allpass(right1_.Allpass(lpR_, -k), k);
      left_.Push(l);
      right_.Push(r);
      left[i] += mix_ * (SoftLimit(l * 2) - left[i]);
      right[i] += mix_ * (SoftLimit(r * 2) - right[i]);
    }
    mix_ = space.mix;
    shimmer_ = space.shimmer;
    if (mix_ == 0 && !space.freeze) Reset();
  }
};
}  // namespace skan
