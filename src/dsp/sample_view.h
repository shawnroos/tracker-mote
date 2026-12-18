// Read-only view of the sample a Mote voice granulates.
//
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// The view never owns memory. It is rebuilt at the start of every audio block
// from whatever the host currently reports for the sample slot, so a sample
// that is swapped, shortened or unloaded between blocks can never be read out
// of bounds: every read goes through frame indices that are checked against
// `frames` of the view passed to that render call.

#ifndef MOTE_DSP_SAMPLE_VIEW_H_
#define MOTE_DSP_SAMPLE_VIEW_H_

#include <cstdint>

namespace mote {

struct SampleView {
  const int16_t* data = nullptr;  // interleaved 16-bit PCM
  uint32_t frames = 0;            // number of frames (samples per channel)
  uint32_t stride = 1;            // int16 words per frame (= channel count)
  bool stereo = false;            // true: use words 0 and 1 of each frame
  float rate_ratio = 1.0f;        // sample's own rate / engine rate
  float root_note = 60.0f;        // MIDI note that plays the sample at unity

  static constexpr uint32_t kMaxFrames = 0x20000000u;

  // Builds a view from raw host data. Returns an invalid view (data == null)
  // for anything that cannot be read safely.
  static SampleView Make(const int16_t* data,
                         uint32_t total_words,
                         int channels,
                         int sample_rate,
                         int root_note,
                         float engine_rate) {
    SampleView v;
    if (data == nullptr || channels < 1 || channels > 8) {
      return v;
    }
    const uint32_t stride = static_cast<uint32_t>(channels);
    uint32_t frames = total_words / stride;
    if (frames < 2u) {
      return v;
    }
    if (frames > kMaxFrames) {
      frames = kMaxFrames;
    }
    v.data = data;
    v.frames = frames;
    v.stride = stride;
    v.stereo = channels >= 2;
    const float rate = (sample_rate >= 1000 && sample_rate <= 384000)
        ? static_cast<float>(sample_rate)
        : engine_rate;
    v.rate_ratio = rate / engine_rate;
    v.root_note = (root_note >= 1 && root_note <= 127)
        ? static_cast<float>(root_note)
        : 60.0f;
    return v;
  }

  bool valid() const { return data != nullptr && frames >= 2u; }

  bool SameSource(const SampleView& other) const {
    return data == other.data && frames == other.frames &&
        stride == other.stride;
  }
};

}  // namespace mote

#endif  // MOTE_DSP_SAMPLE_VIEW_H_
