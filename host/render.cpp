// SKAN host harness: renders the engine to WAV files and checks the output.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Usage: render <input.wav> <output-dir>
//
// Renders a set of scenes from the input sample with the same engine code
// that goes into SKAN.psyn (src/skan_engine.h), prints peak / RMS for each,
// and fails (non-zero exit) if a scene is silent, clips, contains a
// non-finite value, or does not differ measurably from the reference scene.
// Scenes 07-12 show the modulation: for each, the range every target covered
// and the difference from the same scene with the modulation off.

#include <cmath>
#include <cstdio>
#include <fstream>
#include <iomanip>
#include <memory>
#include <string>
#include <vector>

#include "../src/skan_engine.h"
#include "wav.h"
#include "parity_controls.h"

namespace {

struct NoteEvent {
  double time;      // seconds
  int note;         // MIDI note, or -1 for "all notes off"
  float velocity;
};

struct Scene {
  const char* name;
  const char* what;
  skan::Params params;
  std::vector<NoteEvent> events;
  double seconds;
  float tempo = 120.0f;
  bool use_tone = false;  // play the built-in tone instead of the sample
};

// What the modulation did to the first voice during a scene: the lowest and
// highest value each target took while that voice was sounding.
struct ModTrace {
  float lo[skan::kNumModTargets];
  float hi[skan::kNumModTargets];
  bool any = false;
};

struct Stats {
  double peak = 0.0;
  double rms = 0.0;
  bool finite = true;
};

constexpr int kVoices = 4;

std::vector<float> RenderScene(const Scene& scene, const skan::SampleView& loaded,
                               ModTrace* trace = nullptr) {
  const skan::SampleView sample = scene.use_tone ? skan::SampleView() : loaded;
  std::vector<std::unique_ptr<skan::Engine>> owned;
  std::vector<skan::Engine*> engine_list;
  for (int v = 0; v < kVoices; ++v) {
    owned.push_back(std::make_unique<skan::Engine>(v));
    owned.back()->params = scene.params;
  }
  struct Voices {
    std::vector<std::unique_ptr<skan::Engine>>& list;
    skan::Engine& operator[](int i) { return *list[static_cast<size_t>(i)]; }
  } engines{owned};
  std::vector<int> voice_note(kVoices, -1);
  int next_voice = 0;

  const int total = static_cast<int>(scene.seconds * skan::kSampleRate);
  std::vector<float> out(static_cast<size_t>(total) * 2, 0.0f);
  size_t event = 0;
  float l[skan::kMaxBlockSize], r[skan::kMaxBlockSize];

  for (int start = 0; start < total; start += skan::kMaxBlockSize) {
    const int n = std::min(skan::kMaxBlockSize, total - start);
    const double now = start / static_cast<double>(skan::kSampleRate);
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
      engines[v].Render(sample, l, r, n, scene.tempo);
      if (v == 0 && trace) {
        for (int t = 0; t < skan::kNumModTargets; ++t) {
          const float value = engines[v].modulated(t);
          trace->lo[t] = trace->any ? std::min(trace->lo[t], value) : value;
          trace->hi[t] = trace->any ? std::max(trace->hi[t], value) : value;
        }
        trace->any = true;
      }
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
  wav.sample_rate = static_cast<int>(skan::kSampleRate);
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
  const skan::SampleView sample = skan::SampleView::Make(
      input.data.data(), static_cast<uint32_t>(input.data.size()),
      input.channels, input.sample_rate, 60, skan::kSampleRate);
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
    s.params.direction = skan::GRAIN_DIRECTION_BOTH;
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
    s.params.trigger_mode = skan::TRIGGER_MODE_FREE;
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
    void (*apply)(skan::Params*);
  };
  const Tweak tweaks[] = {
      {"position 0.25 -> 0.75", [](skan::Params* p) { p->position = 0.75f; }},
      {"size 0.15 -> 0.02", [](skan::Params* p) { p->size = 0.02f; }},
      {"density 16 -> 80", [](skan::Params* p) { p->density = 80.0f; }},
      {"pitch 0 -> +7", [](skan::Params* p) { p->pitch = 7.0f; }},
      {"fine 0 -> +50", [](skan::Params* p) { p->fine = 50.0f; }},
      {"texture 0.66 -> 0.0", [](skan::Params* p) { p->texture = 0.0f; }},
      {"pos random 0.1 -> 1", [](skan::Params* p) { p->position_random = 1.0f; }},
      {"size random 0 -> 1", [](skan::Params* p) { p->size_random = 1.0f; }},
      {"pitch random 0 -> 0.5", [](skan::Params* p) { p->pitch_random = 0.5f; }},
      {"jitter 0.2 -> 1", [](skan::Params* p) { p->jitter = 1.0f; }},
      {"spread 0.5 -> 0", [](skan::Params* p) { p->spread = 0.0f; }},
      {"scan 0 -> 1", [](skan::Params* p) { p->scan = 1.0f; }},
      {"cutoff off -> 500", [](skan::Params* p) { p->cutoff = 500.0f; }},
      {"resonance (at 500 Hz)", [](skan::Params* p) { p->cutoff = 500.0f; p->resonance = 0.95f; }},
      {"key track (at 500 Hz)", [](skan::Params* p) { p->cutoff = 500.0f; p->key_track = 1.0f; }},
      {"attack 0.02 -> 1.5", [](skan::Params* p) { p->attack = 1.5f; }},
      {"decay/sustain -> 0.2/0.1", [](skan::Params* p) { p->decay = 0.2f; p->sustain = 0.1f; }},
      {"release 0.6 -> 0.05", [](skan::Params* p) { p->release = 0.05f; }},
      {"trigger retrig -> free", [](skan::Params* p) { p->trigger_mode = skan::TRIGGER_MODE_FREE; }},
      {"direction fwd -> rev", [](skan::Params* p) { p->direction = skan::GRAIN_DIRECTION_REVERSE; }},
      {"volume 1 -> 0.5", [](skan::Params* p) { p->volume = 0.5f; }},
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

  // ---- Modulation scenes ------------------------------------------------
  // One scene per kind of routing. For each: level, the range every target
  // covered on the first voice, and the difference from the same scene with
  // the modulation switched off. A routed target must move, an unrouted one
  // must stay exactly on its knob, and the audio must change.
  std::vector<Scene> mod_scenes;
  const auto lfo = [](skan::Params* p, int index, float rate, int shape, int target,
                      float depth, bool sync = false, bool retrigger = true) {
    p->lfo[index].rate = rate;
    p->lfo[index].shape = shape;
    p->lfo[index].destination = target + 1;
    p->lfo[index].depth = depth;
    p->lfo[index].sync = sync;
    p->lfo[index].retrigger = retrigger;
  };
  {
    Scene s{"07_lfo1_sine_position", "LFO 1 sine 0.5 Hz -> Position +/-30 %", {}, {}, 6.0};
    s.params.position = 0.5f;
    s.params.position_random = 0.02f;
    lfo(&s.params, 0, 0.5f, skan::LFO_SHAPE_SINE, skan::MOD_TARGET_POSITION, 0.3f);
    s.events = {{0.0, 60, 0.8f}, {5.0, -1, 0.0f}};
    mod_scenes.push_back(s);
  }
  {
    Scene s{"08_lfo1_square_pitch_sync", "LFO 1 square, tempo 1/4 at 120 BPM -> Pitch +/-7 st (built-in tone)",
            {}, {}, 4.0};
    s.use_tone = true;
    s.params.position = 0.5f;
    s.params.position_random = 0.0f;
    s.params.jitter = 0.0f;
    s.params.size = 0.12f;
    s.params.density = 20.0f;
    s.params.texture = 0.0f;
    lfo(&s.params, 0, 1.0f, skan::LFO_SHAPE_SQUARE, skan::MOD_TARGET_PITCH, 7.0f / 24.0f, true);
    s.events = {{0.0, 60, 0.8f}, {3.5, -1, 0.0f}};
    mod_scenes.push_back(s);
  }
  {
    Scene s{"09_lfo2_sh_density_lfo1_texture", "LFO 2 S&H 4 Hz -> Density, LFO 1 smooth random -> Texture",
            {}, {}, 6.0};
    s.params.size = 0.05f;
    lfo(&s.params, 1, 4.0f, skan::LFO_SHAPE_SAMPLE_HOLD, skan::MOD_TARGET_DENSITY, 0.4f);
    lfo(&s.params, 0, 1.5f, skan::LFO_SHAPE_SMOOTH_RANDOM, skan::MOD_TARGET_TEXTURE, 0.6f, false, false);
    s.events = {{0.0, 60, 0.8f}, {5.0, -1, 0.0f}};
    mod_scenes.push_back(s);
  }
  {
    Scene s{"10_env1_pitch_density_size", "Env 1 (A 3 ms, D 400 ms) -> Pitch +12 st, Density, Size at once",
            {}, {}, 5.0};
    s.params.density = 8.0f;
    s.params.size = 0.12f;
    s.params.env[0].attack = 0.003f;
    s.params.env[0].decay = 0.4f;
    s.params.env[0].sustain = 0.0f;
    s.params.env[0].depth[skan::MOD_TARGET_PITCH] = 0.5f;
    s.params.env[0].depth[skan::MOD_TARGET_DENSITY] = 0.5f;
    s.params.env[0].depth[skan::MOD_TARGET_SIZE] = -0.08f;
    s.events = {{0.0, 60, 0.9f}, {1.0, -1, 0.0f}, {1.5, 55, 0.9f}, {2.5, -1, 0.0f},
                {3.0, 67, 0.9f}, {4.0, -1, 0.0f}};
    mod_scenes.push_back(s);
  }
  {
    Scene s{"11_env2_position_sweep", "Env 2 (A 2 s, S 100 %) -> Position +50 %", {}, {}, 6.0};
    s.params.position = 0.1f;
    s.params.position_random = 0.02f;
    s.params.env[1].attack = 2.0f;
    s.params.env[1].sustain = 1.0f;
    s.params.env[1].depth[skan::MOD_TARGET_POSITION] = 0.5f;
    s.events = {{0.0, 60, 0.8f}, {4.5, -1, 0.0f}};
    mod_scenes.push_back(s);
  }
  {
    Scene s{"12_all_sources", "both LFOs and both envelopes routed, 3 notes", {}, {}, 6.0};
    lfo(&s.params, 0, 0.3f, skan::LFO_SHAPE_TRIANGLE, skan::MOD_TARGET_POSITION, 0.25f, false, false);
    lfo(&s.params, 1, 2.6f, skan::LFO_SHAPE_SAW, skan::MOD_TARGET_SIZE, 0.15f, true);
    s.params.env[0].attack = 0.003f;
    s.params.env[0].decay = 0.3f;
    s.params.env[0].depth[skan::MOD_TARGET_PITCH] = 0.25f;
    s.params.env[0].depth[skan::MOD_TARGET_DENSITY] = 0.3f;
    s.params.env[1].attack = 1.0f;
    s.params.env[1].sustain = 1.0f;
    s.params.env[1].depth[skan::MOD_TARGET_TEXTURE] = -0.4f;
    s.events = {{0.0, 60, 0.9f}, {0.5, 67, 0.8f}, {1.0, 72, 0.8f}, {4.5, -1, 0.0f}};
    mod_scenes.push_back(s);
  }

  // Replay the native demo performances through either ARM image.
  std::ofstream script(out_dir + "/scenes.txt");
  script << std::setprecision(17);
  for (const auto* group : {&scenes, &mod_scenes}) {
    for (const auto& s : *group) {
      script << s.name << ' ' << s.seconds << ' ' << s.tempo << ' ' << s.use_tone;
      host::VisitControls(s.params, [&](float value) { script << ' ' << value; });
      for (const auto& ev : s.events) {
        script << ' ' << ev.time << ' ' << ev.note << ' ' << ev.velocity;
      }
      script << '\n';
    }
  }
  script.close();
  if (!script) return 2;

  const char* target_names[skan::kNumModTargets] = {"Position", "Size", "Texture", "Pitch",
                                                    "Density"};
  const char* target_format[skan::kNumModTargets] = {"%.3f..%.3f", "%.0f..%.0f ms",
                                                     "%.2f..%.2f", "%+.1f..%+.1f st",
                                                     "%.1f..%.1f Hz"};
  std::printf("\nmodulation scenes:\n%-32s %8s %8s %10s  %s\n", "scene", "peak", "rms",
              "vs no mod", "description");
  for (const Scene& scene : mod_scenes) {
    ModTrace trace;
    const std::vector<float> out = RenderScene(scene, sample, &trace);
    Scene plain = scene;
    for (int i = 0; i < skan::kNumLfos; ++i) {
      plain.params.lfo[i].destination = skan::kLfoDestinationOff;
    }
    for (int i = 0; i < skan::kNumModEnvelopes; ++i) {
      for (int t = 0; t < skan::kNumModTargets; ++t) {
        plain.params.env[i].depth[t] = 0.0f;
      }
    }
    ModTrace plain_trace;
    const std::vector<float> reference = RenderScene(plain, sample, &plain_trace);
    const Stats st = Measure(out);
    const double difference = RelativeDifference(reference, out);
    std::printf("%-32s %8.4f %8.4f %10.3f  %s\n", scene.name, st.peak, st.rms, difference,
                scene.what);
    if (!st.finite || st.rms < 0.005 || st.peak >= 0.999) {
      std::printf("  FAIL: silent, clipping or non-finite\n");
      ok = false;
    }
    if (difference < 0.05) {
      std::printf("  FAIL: the modulation does not change the audio\n");
      ok = false;
    }
    // Which targets this scene routes.
    bool routed[skan::kNumModTargets] = {false, false, false, false, false};
    for (int i = 0; i < skan::kNumLfos; ++i) {
      const skan::LfoParams& p = scene.params.lfo[i];
      if (p.destination > 0 && p.depth != 0.0f) {
        routed[p.destination - 1] = true;
      }
    }
    for (int i = 0; i < skan::kNumModEnvelopes; ++i) {
      for (int t = 0; t < skan::kNumModTargets; ++t) {
        routed[t] = routed[t] || scene.params.env[i].depth[t] != 0.0f;
      }
    }
    for (int t = 0; t < skan::kNumModTargets; ++t) {
      const float scale = t == skan::MOD_TARGET_SIZE ? 1000.0f : 1.0f;
      const bool moved = trace.hi[t] != trace.lo[t];
      if (routed[t]) {
        char range[64];
        std::snprintf(range, sizeof(range), target_format[t], trace.lo[t] * scale,
                      trace.hi[t] * scale);
        std::printf("    %-8s moved over %s (knob at ", target_names[t], range);
        std::printf(target_format[t], plain_trace.lo[t] * scale, plain_trace.hi[t] * scale);
        std::printf(")\n");
      }
      if (moved != routed[t]) {
        std::printf("  FAIL: %s %s\n", target_names[t],
                    routed[t] ? "is routed but did not move" : "moved without being routed");
        ok = false;
      }
      if (plain_trace.hi[t] != plain_trace.lo[t]) {
        std::printf("  FAIL: %s moved with the modulation off\n", target_names[t]);
        ok = false;
      }
    }
    if (!WriteFloatStereo(out_dir + "/" + scene.name + ".wav", out)) {
      std::printf("  FAIL: cannot write output\n");
      ok = false;
    }
  }

  // Heard, not just reported by the engine: in scene 08 the square LFO holds
  // Pitch at +7 st for a quarter of a second, then at -7 st. Measure both
  // on the built-in tone (C-4 = 261.63 Hz).
  {
    const std::vector<float> out = RenderScene(mod_scenes[1], sample);
    const auto pitch_at = [&out](double seconds, double expect) {
      std::vector<float> window;
      const size_t start = static_cast<size_t>(seconds * skan::kSampleRate);
      for (size_t i = start; i < start + 4096; ++i) {
        window.push_back(out[i * 2]);
      }
      const int lag_min = static_cast<int>(skan::kSampleRate / (expect * 1.7));
      const int lag_max = static_cast<int>(skan::kSampleRate / (expect * 0.6));
      double best = -1.0;
      int best_lag = lag_min;
      for (int lag = lag_min; lag <= lag_max; ++lag) {
        double acc = 0.0;
        for (size_t i = 0; i + lag < window.size(); ++i) {
          acc += static_cast<double>(window[i]) * window[i + lag];
        }
        acc /= static_cast<double>(window.size() - lag);
        if (acc > best) {
          best = acc;
          best_lag = lag;
        }
      }
      return skan::kSampleRate / best_lag;
    };
    const double up_expect = 261.63 * std::pow(2.0, 7.0 / 12.0);
    const double down_expect = 261.63 * std::pow(2.0, -7.0 / 12.0);
    // Cycle = 0.5 s. Windows sit late in each half, when the grains of the
    // other half (120 ms long) are gone.
    const double up = pitch_at(1.14, up_expect);
    const double down = pitch_at(1.39, down_expect);
    const double interval = 12.0 * std::log2(up / down);
    std::printf("    08 measured on the audio: %.1f Hz in the high half, %.1f Hz in the low half "
                "= %.2f semitones apart (expect 14)\n", up, down, interval);
    if (std::fabs(interval - 14.0) > 0.5) {
      std::printf("  FAIL: the pitch LFO is not +/-7 semitones\n");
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
