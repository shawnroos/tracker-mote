// Regression render: the same performance from two versions of the engine.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Usage: regress_render <output.f32>
//
// This file uses only what the Mote 0.1.0 engine offers (the 22 parameters,
// NoteOn / NoteOff / SetPitchBend / Reset / Render without a tempo), and
// includes "skan_engine.h" from the include path. `make test` compiles it
// twice, once against src/ and once against the 0.1.0 sources taken from git
// (commit e116b73), runs both and compares the outputs byte for byte: with
// no modulation routed, 0.2 must render exactly what 0.1.0 rendered.
//
// The performance: 24 patches with randomized in-range parameters, each
// played for 250 blocks with notes, legato steps, releases and pitch bend,
// on a noise sample, a short stereo sample and the built-in tone.

#include <cstdint>
#include <cstdio>
#include <vector>

#if __has_include("skan_engine.h")
#include "skan_engine.h"
#else
#include "mote_engine.h"
namespace skan = mote;
#endif

namespace {

struct Lcg {
  uint32_t s;
  uint32_t word() { s = s * 1664525u + 1013904223u; return s; }
  float unit() { return static_cast<float>(word() >> 8) * (1.0f / 16777216.0f); }
  float range(float lo, float hi) { return lo + (hi - lo) * unit(); }
};

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    std::fprintf(stderr, "usage: %s <output.f32>\n", argv[0]);
    return 2;
  }
  Lcg rng{0x2468ACE1u};
  std::vector<int16_t> mono(60000), stereo(9000);
  for (int16_t& v : mono) v = static_cast<int16_t>(rng.word() >> 17);
  for (int16_t& v : stereo) v = static_cast<int16_t>(rng.word() >> 17);
  const skan::SampleView views[3] = {
      skan::SampleView::Make(mono.data(), 60000, 1, 44100, 60, skan::kSampleRate),
      skan::SampleView::Make(stereo.data(), 9000, 2, 32000, 57, skan::kSampleRate),
      skan::SampleView(),
  };

  std::vector<float> out;
  float l[skan::kMaxBlockSize], r[skan::kMaxBlockSize];
  for (int patch = 0; patch < 24; ++patch) {
    skan::Engine e(patch % 4);
    skan::Params& p = e.params;
    if (patch > 0) {  // patch 0 is the default patch
      p.position = rng.range(0.0f, 1.0f);
      p.size = rng.range(0.008f, 1.5f);
      p.density = rng.range(0.25f, 120.0f);
      p.pitch = static_cast<float>(static_cast<int>(rng.range(-24.0f, 24.0f)));
      p.fine = rng.range(-100.0f, 100.0f);
      p.texture = rng.range(0.0f, 1.0f);
      p.position_random = rng.range(0.0f, 1.0f);
      p.size_random = rng.range(0.0f, 1.0f);
      p.pitch_random = rng.unit() < 0.5f ? 0.0f : rng.range(0.0f, 1.0f);
      p.jitter = rng.range(0.0f, 1.0f);
      p.spread = rng.range(0.0f, 1.0f);
      p.scan = rng.unit() < 0.4f ? 0.0f : rng.range(-2.0f, 2.0f);
      p.cutoff = rng.unit() < 0.4f ? 16000.0f : rng.range(40.0f, 16000.0f);
      p.resonance = rng.range(0.0f, 1.0f);
      p.key_track = rng.range(0.0f, 1.0f);
      p.attack = rng.range(0.002f, 0.3f);
      p.decay = rng.range(0.005f, 0.5f);
      p.sustain = rng.range(0.0f, 1.0f);
      p.release = rng.range(0.01f, 0.5f);
      p.trigger_mode = static_cast<int>(rng.word() % 2);
      p.direction = static_cast<int>(rng.word() % 3);
      p.volume = rng.range(0.0f, 2.0f);
    }
    const skan::SampleView& view = views[patch % 3];
    for (int block = 0; block < 250; ++block) {
      const float u = rng.unit();
      if (block == 0 || u < 0.04f) {
        e.NoteOn(rng.range(36.0f, 84.0f), rng.range(0.2f, 1.0f), rng.unit() < 0.3f);
      } else if (u < 0.06f) {
        e.NoteOff();
      } else if (u < 0.08f) {
        e.SetPitchBend(rng.range(-2.0f, 2.0f));
      } else if (u < 0.085f) {
        e.Reset();
      }
      e.Render(view, l, r, skan::kMaxBlockSize);
      out.insert(out.end(), l, l + skan::kMaxBlockSize);
      out.insert(out.end(), r, r + skan::kMaxBlockSize);
    }
  }
  double energy = 0.0;
  for (float v : out) energy += static_cast<double>(v) * v;
  if (!(energy > 1.0)) {
    std::fprintf(stderr, "regress_render: the performance is silent\n");
    return 1;
  }
  FILE* f = std::fopen(argv[1], "wb");
  if (!f) {
    return 2;
  }
  std::fwrite(out.data(), sizeof(float), out.size(), f);
  std::fclose(f);
  std::printf("regress_render: %zu samples, energy %.3f -> %s\n", out.size(), energy, argv[1]);
  return 0;
}
