// SKAN DSP utilities.
//
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// SmoothStep() and the LCG constants in Rng come from stmlib
// (Copyright 2012 Emilie Gillet, MIT License, stmlib/dsp/dsp.h and
// stmlib/utils/random.h). FastPow2() uses the polynomial from the Polyend
// Tracker CE SDK (synth/include/PolySynth/sdk/SynthVoiceSDK.h, MIT License).
//
// Everything here is header-only, allocation-free and calls no libc/libm
// function, so the same code builds for the Cortex-M7 plugin and natively.

#ifndef SKAN_DSP_UTIL_H_
#define SKAN_DSP_UTIL_H_

#include <cstdint>

namespace skan {

inline float Clamp(float x, float lo, float hi) {
  return x < lo ? lo : (x > hi ? hi : x);
}

inline int32_t ClampInt(int32_t x, int32_t lo, int32_t hi) {
  return x < lo ? lo : (x > hi ? hi : x);
}

inline float Abs(float x) { return x < 0.0f ? -x : x; }

// True for anything but NaN and +/- infinity. Tests the exponent bits, so it
// keeps working under -ffast-math, where the compiler may assume that
// floating-point comparisons never see a NaN.
inline bool IsFinite(float x) {
  union {
    float value;
    uint32_t bits;
  } u = {x};
  return (u.bits & 0x7f800000u) != 0x7f800000u;
}

// stmlib::SmoothStep.
inline float SmoothStep(float value) {
  return value * value * (3.0f - 2.0f * value);
}

inline float Sqrt(float x) { return __builtin_sqrtf(x); }

// 2^x, accurate to about 1e-7 relative. x is clamped to [-126, 127].
inline float FastPow2(float x) {
  x = Clamp(x, -126.0f, 127.0f);
  int32_t whole = static_cast<int32_t>(x);
  if (static_cast<float>(whole) > x) {
    --whole;  // floor for negative non-integers
  }
  const float f = x - static_cast<float>(whole);
  const float mantissa =
      1.0f +
      f * (0.69315249f +
           f * (0.24015281f +
                f * (0.05583591f + f * (0.0089734f + f * 0.00188529f))));
  union {
    uint32_t bits;
    float value;
  } scale = {static_cast<uint32_t>(whole + 127) << 23};
  return mantissa * scale.value;
}

inline float SemitonesToRatio(float semitones) {
  return FastPow2(semitones * (1.0f / 12.0f));
}

// log2(x) for x > 0, accurate to about 1e-4. Used only at control rate.
inline float FastLog2(float x) {
  union {
    float value;
    uint32_t bits;
  } u = {x};
  const int32_t exponent = static_cast<int32_t>((u.bits >> 23) & 0xff) - 127;
  u.bits = (u.bits & 0x007fffffu) | 0x3f800000u;  // mantissa in [1, 2)
  const float m = u.value;
  // log2(m) on [1, 2): rational fit, error < 1e-4.
  const float y = (m - 1.0f) / (m + 1.0f);
  const float y2 = y * y;
  const float log2m =
      y * (2.8853901f + y2 * (0.9617967f + y2 * (0.5770780f + y2 * 0.4121985f)));
  return static_cast<float>(exponent) + log2m;
}

// tan(pi * x) for x in [0, 0.45], Pade [3/2]. Error < 1% over the range used
// by the filter (x <= 0.40).
inline float TanPi(float x) {
  x = Clamp(x, 0.0001f, 0.45f) * 3.14159265f;
  const float x2 = x * x;
  return x * (15.0f - x2) / (15.0f - 6.0f * x2);
}

// Soft limiter: odd, monotonic, y ~= x near 0, and |y| <= kSoftLimitCeiling
// (< 1) for any finite input. Cubic, so it costs no division per sample.
constexpr float kSoftLimitCeiling = 0.98f;
inline float SoftLimit(float x) {
  const float xc = Clamp(x, -1.5f, 1.5f);
  // xc - xc^3 * 4/27 reaches exactly +/- 1 with zero slope at |xc| = 1.5.
  return (xc - xc * xc * xc * 0.148148148f) * kSoftLimitCeiling;
}

// Per-instance linear congruential generator (stmlib::Random constants).
// stmlib keeps one global state; each SKAN voice owns its own so voices are
// decorrelated and the plugin needs no mutable global.
class Rng {
 public:
  void Seed(uint32_t seed) { state_ = seed; }

  uint32_t GetWord() {
    state_ = state_ * 1664525u + 1013904223u;
    return state_;
  }

  // Uniform in [0, 1). stmlib divides the full word by 2^32, which rounds to
  // exactly 1.0f for the top values; using 24 bits keeps the result < 1.
  float GetFloat() {
    return static_cast<float>(GetWord() >> 8) * (1.0f / 16777216.0f);
  }

 private:
  uint32_t state_ = 0x21u;
};

}  // namespace skan

#endif  // SKAN_DSP_UTIL_H_
