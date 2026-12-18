// Shared helpers for the Mote host tests.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Each test program includes this once. Build with
// -fsanitize=address,undefined (see `make test`). Every sample buffer handed
// to the engine is an exactly-sized heap allocation, so a read one word
// before or after it trips AddressSanitizer.

#ifndef MOTE_HOST_TEST_UTIL_H_
#define MOTE_HOST_TEST_UTIL_H_

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <vector>

#include "../src/mote_engine.h"

namespace {

int g_failures = 0;

#define CHECK(cond, ...)                              \
  do {                                                \
    if (!(cond)) {                                    \
      ++g_failures;                                   \
      std::printf("  FAIL %s:%d: ", __FILE__, __LINE__); \
      std::printf(__VA_ARGS__);                       \
      std::printf("\n");                              \
    }                                                 \
  } while (0)

struct Lcg {
  uint32_t s;
  explicit Lcg(uint32_t seed) : s(seed) {}
  uint32_t word() { s = s * 1664525u + 1013904223u; return s; }
  float unit() { return static_cast<float>(word() >> 8) * (1.0f / 16777216.0f); }
  float range(float lo, float hi) { return lo + (hi - lo) * unit(); }
};

// Exactly-sized heap copy so ASan guards both ends.
struct Buffer {
  std::unique_ptr<int16_t[]> data;
  uint32_t words = 0;
  static Buffer Noise(uint32_t words, uint32_t seed) {
    Buffer b;
    b.words = words;
    if (words > 0) {
      b.data.reset(new int16_t[words]);
      Lcg rng(seed);
      for (uint32_t i = 0; i < words; ++i) {
        b.data[i] = static_cast<int16_t>(rng.word() >> 16);
      }
    }
    return b;
  }
  // A straight line from -24000 to +24000: the value read tells where in
  // the sample a grain is, and its slope tells the playback direction.
  static Buffer Ramp(uint32_t words) {
    Buffer b;
    b.words = words;
    b.data.reset(new int16_t[words]);
    for (uint32_t i = 0; i < words; ++i) {
      b.data[i] = static_cast<int16_t>(-24000.0 + 48000.0 * i / (words - 1));
    }
    return b;
  }
  mote::SampleView View(int channels, int rate = 44100, int root = 60) const {
    return mote::SampleView::Make(data.get(), words, channels, rate, root,
                                  mote::kSampleRate);
  }
};

struct BlockStats {
  double peak = 0.0;
  double energy = 0.0;
  bool finite = true;
  long samples = 0;
  void Add(const float* l, const float* r, int n) {
    for (int i = 0; i < n; ++i) {
      for (float v : {l[i], r[i]}) {
        if (!std::isfinite(v)) {
          finite = false;
          continue;
        }
        peak = std::max(peak, static_cast<double>(std::fabs(v)));
        energy += static_cast<double>(v) * v;
      }
    }
    samples += n;
  }
  double rms() const { return samples ? std::sqrt(energy / (2.0 * samples)) : 0.0; }
};

[[maybe_unused]] BlockStats Run(mote::Engine* e, const mote::SampleView& view, int blocks,
               std::vector<float>* capture_left = nullptr,
               std::vector<float>* capture_right = nullptr,
               float tempo = mote::kDefaultTempo) {
  BlockStats st;
  // Guarded output buffers too.
  std::unique_ptr<float[]> l(new float[mote::kMaxBlockSize]);
  std::unique_ptr<float[]> r(new float[mote::kMaxBlockSize]);
  for (int b = 0; b < blocks; ++b) {
    e->Render(view, l.get(), r.get(), mote::kMaxBlockSize, tempo);
    st.Add(l.get(), r.get(), mote::kMaxBlockSize);
    if (capture_left) {
      capture_left->insert(capture_left->end(), l.get(), l.get() + mote::kMaxBlockSize);
    }
    if (capture_right) {
      capture_right->insert(capture_right->end(), r.get(), r.get() + mote::kMaxBlockSize);
    }
  }
  return st;
}

// Fundamental estimate by autocorrelation peak search.
[[maybe_unused]] double EstimateFrequency(const std::vector<float>& x, double lo_hz, double hi_hz) {
  const int n = static_cast<int>(x.size());
  const int lag_min = static_cast<int>(mote::kSampleRate / hi_hz);
  const int lag_max = static_cast<int>(mote::kSampleRate / lo_hz);
  double best = -1.0;
  int best_lag = lag_min;
  for (int lag = lag_min; lag <= lag_max && lag < n / 2; ++lag) {
    double acc = 0.0;
    for (int i = 0; i + lag < n; ++i) {
      acc += static_cast<double>(x[i]) * x[i + lag];
    }
    acc /= (n - lag);
    if (acc > best) {
      best = acc;
      best_lag = lag;
    }
  }
  return mote::kSampleRate / best_lag;
}

// High-frequency content: energy of the first difference over the energy
// of the signal. Rises with brightness; 0 for DC, 4 at the Nyquist frequency.
[[maybe_unused]] double Brightness(const std::vector<float>& x) {
  double d = 0.0, e = 0.0;
  for (size_t i = 1; i < x.size(); ++i) {
    const double step = static_cast<double>(x[i]) - x[i - 1];
    d += step * step;
    e += static_cast<double>(x[i]) * x[i];
  }
  return e > 0.0 ? d / e : 0.0;
}

[[maybe_unused]] double Rms(const std::vector<float>& x, size_t from = 0, size_t to = ~size_t{0}) {
  to = std::min(to, x.size());
  double e = 0.0;
  for (size_t i = from; i < to; ++i) {
    e += static_cast<double>(x[i]) * x[i];
  }
  return to > from ? std::sqrt(e / static_cast<double>(to - from)) : 0.0;
}

[[maybe_unused]] int Finish(const char* what) {
  std::printf("\n%s %s (%d failure%s)\n", what, g_failures ? "FAILED" : "PASSED",
              g_failures, g_failures == 1 ? "" : "s");
  return g_failures ? 1 : 0;
}

}  // namespace

#endif  // MOTE_HOST_TEST_UTIL_H_
