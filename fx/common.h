// MOTE FX — stereo sample editor processors. MIT, see ../LICENSE.
#pragma once
#include "tracker_plugin.h"
#include "dsp/util.h"
#include "settings.h"

namespace fx {
using namespace mote;
constexpr int rate = 44100;

struct Frame {
  float l, r;
  Frame operator+(Frame b) const { return {l + b.l, r + b.r}; }
  Frame operator-(Frame b) const { return {l - b.l, r - b.r}; }
  Frame operator*(float x) const { return {l * x, r * x}; }
  Frame width(float amount) const {
    float mid = (l + r) * .5f, side = (l - r) * (.5f * amount);
    return {mid + side, mid - side};
  }
};

inline int16_t pcm(float x) {
  return static_cast<int16_t>(Clamp(x * 32768, -32768, 32767));
}

inline int frames(float ms) { return static_cast<int>(ms * 44.1f + .5f); }

// Stereo Q15 history. head is the next write, so delay 1 is the newest frame.
// CE zeros scratch before every pass. Never keep pointers into a host block.
template<int N> struct History {
  int16_t data[N][2];
  int head = 0;
  void push(Frame x) {
    data[head][0] = pcm(x.l);
    data[head][1] = pcm(x.r);
    if (++head == N) head = 0;
  }
  Frame read(int delay) const {
    int i = head - delay;
    if (i < 0) i += N;
    return {data[i][0] / 32768.f, data[i][1] / 32768.f};
  }
  Frame tap(float delay) const {
    delay = Clamp(delay, 1, N - 1);
    int n = int(delay);
    Frame a = read(n);
    return a + (read(n + 1) - a) * (delay - n);
  }
};

struct Controls {
  float p[12];  // CE clears scratch and replays all twelve before processing.
  Rng variation;
  float amount = 0;
  void set(int i, float v) {
    p[i] = IsFinite(v) ? Clamp(v, limits[i].lo, limits[i].hi) : limits[i].initial;
  }
  void begin() {
    if constexpr (varyIndex < 12) {
      const unsigned seed = unsigned(p[Seed]);
      amount = seed ? p[varyIndex] * .01f : 0;
      variation = eventsAfter(0);
    }
  }
  // v1 used one stream for knob offsets followed by musical events. Fork
  // at the original event position, independent of future variation edits.
  Rng eventsAfter(int draws) const {
    Rng events;
    const unsigned seed = amount > 0 ? unsigned(p[Seed]) : 0u;
    events.Seed(0x9e3779b9u * (1u + seed));
    for (int i = 0; i < draws; ++i) events.GetWord();
    return events;
  }
  // Choose a patch-level offset once, never re-roll it at host block edges.
  void vary(Param id, float radius) {
    float offset = (variation.GetFloat() * 2 - 1) * amount * radius;
    set(id, p[id] + offset);
  }
};
} // namespace fx
