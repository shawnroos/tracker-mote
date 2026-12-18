// Native reference render for tools/psyn_emu.py.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Usage: ref_render <input.wav> <output.f32>
//
// Renders exactly the scene the emulator runs in its step [6]: voice 0,
// default parameters, the given sample with root C-4, note C-4 at MIDI
// velocity 100, 200 blocks of 128 samples. Output: interleaved stereo
// float32. The emulator compares the ARM binary's output against this file.

#include <cstdio>
#include <vector>

#include "../src/mote_engine.h"
#include "wav.h"

int main(int argc, char** argv) {
  if (argc != 3) {
    std::fprintf(stderr, "usage: %s <input.wav> <output.f32>\n", argv[0]);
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
