// One-shot region on a note-relative beat grid. No live-input delay.
#pragma once
#include "sample_view.h"
#include "util.h"

namespace skan {
struct BeatSlice {
  static int Index(float pos) {
    return int(Clamp(pos, 0.0f, 0.99999f) * 16.0f);
  }
  static int Division(float density) {
    return density < 2 ? 2 : density < 8 ? 4 : density < 24 ? 8 :
           density < 60 ? 16 : 32;
  }
  // Preserve seconds in the patch, even when the row reads as a gate.
  static float Gate(float size) { return size / (size + 0.10f); }

  void Reset() { until = 0; flip = false; }

  void Render(const SampleView& v, float pitch, float pos, float size,
              float density, int direction, float tempo, float* l, float* r, int n) {
    const float bpm = IsFinite(tempo) ? Clamp(tempo, 20.0f, 400.0f) : 120.0f;
    const float step = pitch * v.rate_ratio;
    const float period = (44100.f * 240.f) / (bpm * Division(density));
    for (int i = 0; i < n; ++i) {
      if (until <= 0) {
        until += period;  // carry fractional samples across repeats
        const uint32_t cut = Index(pos);
        // A very short source is one region rather than 16 empty ones.
        begin = v.frames < 32 ? 0 : (v.frames / 16) * cut;
        length = v.frames < 32 ? v.frames : v.frames / 16;
        backwards = direction == 1 || (direction == 2 && flip);
        flip = !flip;
        age = cursor = 0;
        end = period * Gate(size);
      }
      // Latch the region at a beat boundary. Never interpolate across a cut.
      if (age < end && cursor < float(length - 1)) {
        uint32_t frame = static_cast<uint32_t>(cursor);
        if (frame + 1 < length) {
          const uint32_t first = backwards ? begin + length - 1 - frame : begin + frame;
          const uint32_t next = backwards ? first - 1 : first + 1;
          float fade = Clamp(age / 64.f, 0, 1) * Clamp((end - age) / 96.f, 0, 1)
                     * Clamp((float(length - 1) - cursor) / (step * 96.f), 0, 1);
          auto read = [&](int channel) {
            float a = v.data[first * v.stride + channel];
            float b = v.data[next * v.stride + channel];
            return (a + (b - a) * (cursor - float(frame))) * (fade / 32768.f);
          };
          l[i] = read(0);
          r[i] = v.stereo ? read(1) : l[i];
        }
      }
      cursor += step;
      age += 1;
      until -= 1;
    }
  }
  float until = 0, age = 0, cursor = 0, end = 0;
  uint32_t begin = 0, length = 0;
  bool backwards = false, flip = false;
};
} // namespace skan
