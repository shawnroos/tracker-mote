#pragma once
#include "common.h"

namespace fx::slurry {
// Phase in cycles, [0,1). Parabolic sine with peak correction, no libm calls.
inline float sine(float phase) {
  float x = 2 * phase - 1;
  float y = -4 * x * (1 - Abs(x));
  return y * (.775f + .225f * Abs(y));
}

// Internal linkage keeps the tables PC-relative. Function-local statics
// inside inline methods generate GOT entries that CE cannot relocate.
static constexpr int lengths[] = {1301, 1543, 1699, 1889, 2111, 2311, 2557, 2791};
static constexpr int left[] = {1, -1, 1, 1, -1, 1, -1, -1};
static constexpr int right[] = {1, 1, -1, 1, 1, -1, -1, -1};
static constexpr int diffuser[] = {157, 353, 641, 971};

// Four allpasses feed eight moving delays. Pitch shifting stays outside
// the feedback loop. CE clears the long lines before each plugin_init.
struct Mist {
  static constexpr int capacity = 2880;
  float line[8][capacity];
  float damp[8], phase[8]{0, .38f, .76f, .14f, .52f, .90f, .28f, .66f};
  Frame smear[4][971];
  int index[4], head = 0;

  Frame scatter(Frame in) {
    for (int i = 0; i < 4; ++i) {
      Frame& d = smear[i][index[i]];
      float k = i % 2 ? .63f : -.67f;
      Frame out = d - in * k;
      d = in + out * k;
      in = out;
      if (++index[i] == diffuser[i]) index[i] = 0;
    }
    return in;
  }

  static void hadamard(float (&a)[8]) {
    for (int step = 1; step <= 4; step *= 2) {
      for (int i = 0; i < 8; i += 2 * step) {
        for (int j = i; j < i + step; ++j) {
          float x = a[j];
          a[j] = x + a[j + step];
          a[j + step] = x - a[j + step];
        }
      }
    }
  }

  Frame run(Frame input, float feedback, float tone, float movement) {
    constexpr float norm = .35355339f;  // 1 / sqrt(8) for the feedback matrix
    Frame source = scatter(input);
    float a[8];
    Frame late{};
    for (int i = 0; i < 8; ++i) {
      float delay = lengths[i] + movement * sine(phase[i]);
      phase[i] += (.13f + i * .041f) / rate;
      if (phase[i] >= 1) phase[i] -= 1;
      int at = head - int(delay);
      if (at < 0) at += capacity;
      float x = line[i][at], y = line[i][at ? at - 1 : capacity - 1];
      float sample = x + (delay - int(delay)) * (y - x);
      damp[i] += tone * (sample - damp[i]);
      a[i] = damp[i];
      late.l += left[i] * a[i];
      late.r += right[i] * a[i];
    }
    hadamard(a);
    for (int i = 0; i < 8; ++i) {
      float send = (i % 2 ? source.r : source.l) * (i & 2 ? -1.f : 1.f);
      line[i][head] = .5f * send + feedback * norm * a[i];
    }
    if (++head == capacity) head = 0;
    return source * .36f + late * (norm * 1.75f);
  }
};
} // namespace fx::slurry
