// Mote host harness: renders the engine to WAV files and checks the output.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Usage: render <input.wav> <output-dir>
//
// Renders a set of scenes from the input sample with the same engine code
// that goes into MOTE.psyn (src/mote_engine.h), prints peak / RMS for each,
// and fails (non-zero exit) if a scene is silent, clips, contains a
// non-finite value, or does not differ measurably from the reference scene.

#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "../src/mote_engine.h"
#include "wav.h"

namespace {

struct NoteEvent {
  double time;      // seconds
  int note;         // MIDI note, or -1 for "all notes off"
  float velocity;
};

struct Scene {
  const char* name;
  const char* what;
  mote::Params params;
  std::vector<NoteEvent> events;
  double seconds;
};

struct Stats {
  double peak = 0.0;
  double rms = 0.0;
  bool finite = true;
};

constexpr int kVoices = 4;

std::vector<float> RenderScene(const Scene& scene, const mote::SampleView& sample) {
  std::vector<std::unique_ptr<mote::Engine>> owned;
  std::vector<mote::Engine*> engine_list;
  for (int v = 0; v < kVoices; ++v) {
    owned.push_back(std::make_unique<mote::Engine>(v));
    owned.back()->params = scene.params;
  }
  struct Voices {
    std::vector<std::unique_ptr<mote::Engine>>& list;
    mote::Engine& operator[](int i) { return *list[static_cast<size_t>(i)]; }
  } engines{owned};
  std::vector<int> voice_note(kVoices, -1);
  int next_voice = 0;

  const int total = static_cast<int>(scene.seconds * mote::kSampleRate);
  std::vector<float> out(static_cast<size_t>(total) * 2, 0.0f);
  size_t event = 0;
  float l[mote::kMaxBlockSize], r[mote::kMaxBlockSize];

  for (int start = 0; start < total; start += mote::kMaxBlockSize) {
    const int n = std::min(mote::kMaxBlockSize, total - start);
    const double now = start / static_cast<double>(mote::kSampleRate);
    while (event < scene.events.size() && scene.events[event].time <= now) {
      const NoteEvent& e = scene.events[event++];
      if (e.note < 0) {
        for (int v = 0; v < kVoices; ++v) {
          engines[v].NoteOff();
          voice_note[v] = -1;
        }
      } else {
        const int v = next_voice;
        next_voice = (next_voice + 1) % kVoices;
        voice_note[v] = e.note;
        engines[v].NoteOn(static_cast<float>(e.note), e.velocity, false);
      }
    }
    for (int v = 0; v < kVoices; ++v) {
      if (!engines[v].active()) {
        continue;
      }
      engines[v].Render(sample, l, r, n);
      for (int i = 0; i < n; ++i) {
        out[(start + i) * 2] += l[i];
        out[(start + i) * 2 + 1] += r[i];
      }
    }
  }
  return out;
}

Stats Measure(const std::vector<float>& x) {
  Stats s;
  double sum = 0.0;
  for (float v : x) {
    if (!std::isfinite(v)) {
      s.finite = false;
      continue;
    }
    s.peak = std::max(s.peak, static_cast<double>(std::fabs(v)));
    sum += static_cast<double>(v) * v;
  }
  s.rms = x.empty() ? 0.0 : std::sqrt(sum / x.size());
  return s;
}

// RMS of the difference between two renders, relative to the reference RMS.
double RelativeDifference(const std::vector<float>& a, const std::vector<float>& b) {
  const size_t n = std::min(a.size(), b.size());
  double diff = 0.0, ref = 0.0;
  for (size_t i = 0; i < n; ++i) {
    const double d = static_cast<double>(a[i]) - b[i];
    diff += d * d;
    ref += static_cast<double>(a[i]) * a[i];
  }
  return ref > 0.0 ? std::sqrt(diff / ref) : 0.0;
}

// Spectral centroid proxy: mean absolute first difference / mean absolute.
double Brightness(const std::vector<float>& x) {
  double d = 0.0, a = 0.0;
  for (size_t i = 2; i < x.size(); i += 2) {
    d += std::fabs(x[i] - x[i - 2]);
    a += std::fabs(x[i]);
  }
  return a > 0.0 ? d / a : 0.0;
}

bool WriteFloatStereo(const std::string& path, const std::vector<float>& x) {
  host::Wav wav;
  wav.channels = 2;
  wav.sample_rate = static_cast<int>(mote::kSampleRate);
  wav.data.resize(x.size());
  for (size_t i = 0; i < x.size(); ++i) {
    float v = x[i] * 32767.0f;
    v = v > 32767.0f ? 32767.0f : (v < -32768.0f ? -32768.0f : v);
    wav.data[i] = static_cast<int16_t>(std::lrintf(v));
  }
  return host::WriteWav(path, wav);
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 3) {
    std::fprintf(stderr, "usage: %s <input.wav> <output-dir>\n", argv[0]);
    return 2;
  }
  host::Wav input;
  if (!host::ReadWav(argv[1], &input)) {
    std::fprintf(stderr, "cannot read 16-bit PCM WAV: %s\n", argv[1]);
    return 2;
  }
  const std::string out_dir = argv[2];
  const mote::SampleView sample = mote::SampleView::Make(
      input.data.data(), static_cast<uint32_t>(input.data.size()),
      input.channels, input.sample_rate, 60, mote::kSampleRate);
  std::printf("input: %s  frames=%zu channels=%d rate=%d\n", argv[1],
              input.frames(), input.channels, input.sample_rate);

  std::vector<Scene> scenes;
  {
    Scene s{"01_default", "factory defaults, one held C-4", {}, {}, 4.0};
    s.events = {{0.0, 60, 0.8f}, {3.0, -1, 0.0f}};
    scenes.push_back(s);
  }
  {
    Scene s{"02_frozen_drone", "frozen position, long overlapping grains", {}, {}, 6.0};
    s.params.position = 0.42f;
    s.params.position_random = 0.0f;
    s.params.size = 0.45f;
    s.params.density = 12.0f;
    s.params.jitter = 0.0f;
    s.params.texture = 0.7f;
    s.params.spread = 0.2f;
    s.params.attack = 0.8f;
    s.params.release = 1.5f;
    s.events = {{0.0, 48, 0.8f}, {0.0, 55, 0.7f}, {4.0, -1, 0.0f}};
    scenes.push_back(s);
  }
  {
    Scene s{"03_scattered_cloud", "high density, scattered position and pitch", {}, {}, 6.0};
    s.params.position = 0.5f;
    s.params.position_random = 1.0f;
    s.params.size = 0.06f;
    s.params.size_random = 0.4f;
    s.params.density = 90.0f;
    s.params.jitter = 1.0f;
    s.params.pitch_random = 0.25f;
    s.params.spread = 1.0f;
    s.params.direction = mote::GRAIN_DIRECTION_BOTH;
    s.events = {{0.0, 60, 0.9f}, {0.5, 67, 0.8f}, {1.0, 72, 0.8f}, {4.5, -1, 0.0f}};
    scenes.push_back(s);
  }
  {
    Scene s{"04_sparse_pitched_up", "sparse short grains an octave up", {}, {}, 6.0};
    s.params.position = 0.1f;
    s.params.position_random = 0.3f;
    s.params.size = 0.09f;
    s.params.density = 3.0f;
    s.params.jitter = 0.6f;
    s.params.pitch = 12.0f;
    s.params.texture = 0.36f;
    s.params.spread = 0.8f;
    s.events = {{0.0, 60, 1.0f}, {5.0, -1, 0.0f}};
    scenes.push_back(s);
  }
  {
    Scene s{"05_scan_filter", "scanning through the sample, low-pass at 900 Hz", {}, {}, 6.0};
    s.params.position = 0.0f;
    s.params.scan = 0.5f;
    s.params.size = 0.12f;
    s.params.density = 30.0f;
    s.params.cutoff = 900.0f;
    s.params.resonance = 0.6f;
    s.events = {{0.0, 60, 0.8f}, {5.0, -1, 0.0f}};
    scenes.push_back(s);
  }
  {
    Scene s{"06_free_mode_stabs", "free trigger mode, short notes", {}, {}, 4.0};
    s.params.trigger_mode = mote::TRIGGER_MODE_FREE;
    s.params.density = 24.0f;
    s.params.release = 0.2f;
    s.events = {{0.0, 60, 0.9f}, {0.4, -1, 0.0f}, {1.0, 63, 0.9f}, {1.4, -1, 0.0f},
                {2.0, 67, 0.9f}, {2.4, -1, 0.0f}};
    scenes.push_back(s);
  }

  bool ok = true;
  std::vector<std::vector<float>> renders;
  std::printf("%-22s %8s %8s %10s %10s  %s\n", "scene", "peak", "rms", "peak dBFS",
              "bright", "description");
  for (const Scene& scene : scenes) {
    std::vector<float> out = RenderScene(scene, sample);
    const Stats st = Measure(out);
    const double db = st.peak > 0.0 ? 20.0 * std::log10(st.peak) : -200.0;
    std::printf("%-22s %8.4f %8.4f %10.2f %10.4f  %s\n", scene.name, st.peak, st.rms,
                db, Brightness(out), scene.what);
    if (!st.finite) {
      std::printf("  FAIL: non-finite sample\n");
      ok = false;
    }
    if (st.rms < 0.005) {
      std::printf("  FAIL: silent (rms < 0.005)\n");
      ok = false;
    }
    if (st.peak >= 0.999) {
      std::printf("  FAIL: clipping (peak >= 0.999)\n");
      ok = false;
    }
    if (!WriteFloatStereo(out_dir + "/" + scene.name + ".wav", out)) {
      std::printf("  FAIL: cannot write output\n");
      ok = false;
    }
    renders.push_back(std::move(out));
  }

  // Changing parameters must change the output. Compare every scene with the
  // default scene over their common length.
  std::printf("\ndifference from 01_default (RMS of difference / RMS of default):\n");
  for (size_t i = 1; i < scenes.size(); ++i) {
    const double d = RelativeDifference(renders[0], renders[i]);
    std::printf("  %-22s %.3f\n", scenes[i].name, d);
    if (d < 0.2) {
      std::printf("  FAIL: output too close to the default scene\n");
      ok = false;
    }
  }

  // Single-parameter sensitivity: flip one parameter at a time from the
  // default scene and require a measurable change.
  struct Tweak {
    const char* name;
    void (*apply)(mote::Params*);
  };
  const Tweak tweaks[] = {
      {"position 0.25 -> 0.75", [](mote::Params* p) { p->position = 0.75f; }},
      {"size 0.15 -> 0.02", [](mote::Params* p) { p->size = 0.02f; }},
      {"density 16 -> 80", [](mote::Params* p) { p->density = 80.0f; }},
      {"pitch 0 -> +7", [](mote::Params* p) { p->pitch = 7.0f; }},
      {"fine 0 -> +50", [](mote::Params* p) { p->fine = 50.0f; }},
      {"texture 0.66 -> 0.0", [](mote::Params* p) { p->texture = 0.0f; }},
      {"pos random 0.1 -> 1", [](mote::Params* p) { p->position_random = 1.0f; }},
      {"size random 0 -> 1", [](mote::Params* p) { p->size_random = 1.0f; }},
      {"pitch random 0 -> 0.5", [](mote::Params* p) { p->pitch_random = 0.5f; }},
      {"jitter 0.2 -> 1", [](mote::Params* p) { p->jitter = 1.0f; }},
      {"spread 0.5 -> 0", [](mote::Params* p) { p->spread = 0.0f; }},
      {"scan 0 -> 1", [](mote::Params* p) { p->scan = 1.0f; }},
      {"cutoff off -> 500", [](mote::Params* p) { p->cutoff = 500.0f; }},
      {"resonance (at 500 Hz)", [](mote::Params* p) { p->cutoff = 500.0f; p->resonance = 0.95f; }},
      {"key track (at 500 Hz)", [](mote::Params* p) { p->cutoff = 500.0f; p->key_track = 1.0f; }},
      {"attack 0.02 -> 1.5", [](mote::Params* p) { p->attack = 1.5f; }},
      {"decay/sustain -> 0.2/0.1", [](mote::Params* p) { p->decay = 0.2f; p->sustain = 0.1f; }},
      {"release 0.6 -> 0.05", [](mote::Params* p) { p->release = 0.05f; }},
      {"trigger retrig -> free", [](mote::Params* p) { p->trigger_mode = mote::TRIGGER_MODE_FREE; }},
      {"direction fwd -> rev", [](mote::Params* p) { p->direction = mote::GRAIN_DIRECTION_REVERSE; }},
      {"volume 1 -> 0.5", [](mote::Params* p) { p->volume = 0.5f; }},
  };
  std::printf("\nsingle-parameter sensitivity (relative difference from default):\n");
  for (const Tweak& tweak : tweaks) {
    Scene s = scenes[0];
    // Key tracking only shows away from C-4.
    if (std::string(tweak.name).find("key track") != std::string::npos) {
      s.events = {{0.0, 84, 0.8f}, {3.0, -1, 0.0f}};
    }
    Scene base = s;
    if (std::string(tweak.name).find("resonance") != std::string::npos ||
        std::string(tweak.name).find("key track") != std::string::npos) {
      base.params.cutoff = 500.0f;
    }
    tweak.apply(&s.params);
    const std::vector<float> a = RenderScene(base, sample);
    const std::vector<float> b = RenderScene(s, sample);
    const double d = RelativeDifference(a, b);
    std::printf("  %-26s %.3f\n", tweak.name, d);
    if (d < 0.02) {
      std::printf("  FAIL: parameter has no measurable effect\n");
      ok = false;
    }
  }

  // Determinism: the same scene renders bit-identically twice.
  const std::vector<float> again = RenderScene(scenes[2], sample);
  if (again != renders[2]) {
    std::printf("FAIL: render is not deterministic\n");
    ok = false;
  }

  std::printf("\n%s\n", ok ? "RENDER CHECKS PASSED" : "RENDER CHECKS FAILED");
  return ok ? 0 : 1;
}
