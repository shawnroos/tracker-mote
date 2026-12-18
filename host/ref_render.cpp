// Native reference render for tools/psyn_emu.py.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Usage: ref_render <input.wav> <output.f32> [mod]
//
// Renders exactly the scene the emulator runs in its step [6]: voice 0,
// default parameters, the given sample with root C-4, note C-4 at MIDI
// velocity 100, 200 blocks of 128 samples. Output: interleaved stereo
// float32. The emulator compares the ARM binary's output against this file.
//
// With "mod", the scene of the emulator's step [7b]: the same note with both
// LFOs and both envelopes routed (MOD_REFERENCE_SCENE in tools/psyn_emu.py;
// keep the two in step).

#include <cstdio>
#include <cstring>
#include <vector>

#include "../src/mote_engine.h"
#include "wav.h"

int main(int argc, char** argv) {
  const bool modulated = argc == 4 && std::strcmp(argv[3], "mod") == 0;
  if (argc != 3 && !modulated) {
    std::fprintf(stderr, "usage: %s <input.wav> <output.f32> [mod]\n", argv[0]);
    return 2;
  }
  host::Wav input;
  if (!host::ReadWav(argv[1], &input)) {
    std::fprintf(stderr, "cannot read %s\n", argv[1]);
    return 2;
  }
  const mote::SampleView view = mote::SampleView::Make(
      input.data.data(), static_cast<uint32_t>(input.data.size()), input.channels,
      input.sample_rate, 60, mote::kSampleRate);
  mote::Engine engine(0);
  if (modulated) {
    mote::Params& p = engine.params;
    p.lfo[0].rate = 3.0f;
    p.lfo[0].destination = mote::MOD_TARGET_POSITION + 1;
    p.lfo[0].depth = 0.3f;
    p.lfo[1].rate = 5.0f;
    p.lfo[1].shape = mote::LFO_SHAPE_SMOOTH_RANDOM;
    p.lfo[1].sync = true;
    p.lfo[1].retrigger = false;
    p.lfo[1].destination = mote::MOD_TARGET_PITCH + 1;
    p.lfo[1].depth = 0.1f;
    p.env[0].attack = 0.05f;
    p.env[0].decay = 0.3f;
    p.env[0].sustain = 0.5f;
    p.env[0].depth[mote::MOD_TARGET_SIZE] = 0.2f;
    p.env[0].depth[mote::MOD_TARGET_DENSITY] = -0.2f;
    p.env[1].decay = 0.2f;
    p.env[1].depth[mote::MOD_TARGET_TEXTURE] = 0.3f;
  }
  engine.NoteOn(60.0f, 100.0f / 127.0f, false);
  std::vector<float> out;
  float l[mote::kMaxBlockSize], r[mote::kMaxBlockSize];
  for (int block = 0; block < 200; ++block) {
    engine.Render(view, l, r, mote::kMaxBlockSize);
    for (int i = 0; i < mote::kMaxBlockSize; ++i) {
      out.push_back(l[i]);
      out.push_back(r[i]);
    }
  }
  FILE* f = std::fopen(argv[2], "wb");
  if (!f) {
    return 2;
  }
  std::fwrite(out.data(), sizeof(float), out.size(), f);
  std::fclose(f);
  return 0;
}
