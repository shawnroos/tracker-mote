// Mote engine tests: memory safety and basic musical correctness.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Build with -fsanitize=address,undefined (see `make test`). Every sample
// buffer handed to the engine is an exactly-sized heap allocation, so a read
// one word before or after it trips AddressSanitizer.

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

BlockStats Run(mote::Engine* e, const mote::SampleView& view, int blocks,
               std::vector<float>* capture_left = nullptr) {
  BlockStats st;
  // Guarded output buffers too.
  std::unique_ptr<float[]> l(new float[mote::kMaxBlockSize]);
  std::unique_ptr<float[]> r(new float[mote::kMaxBlockSize]);
  for (int b = 0; b < blocks; ++b) {
    e->Render(view, l.get(), r.get(), mote::kMaxBlockSize);
    st.Add(l.get(), r.get(), mote::kMaxBlockSize);
    if (capture_left) {
      capture_left->insert(capture_left->end(), l.get(), l.get() + mote::kMaxBlockSize);
    }
  }
  return st;
}

// Fundamental estimate by autocorrelation peak search.
double EstimateFrequency(const std::vector<float>& x, double lo_hz, double hi_hz) {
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

void TestNoSample() {
  std::printf("no sample loaded -> built-in tone, no out-of-bounds read\n");
  mote::Engine e(0);
  const mote::SampleView none;  // data == nullptr
  CHECK(!none.valid(), "default view must be invalid");
  // Idle engine renders silence.
  BlockStats idle = Run(&e, none, 4);
  CHECK(idle.peak == 0.0, "idle engine must be silent, peak=%f", idle.peak);
  CHECK(!e.active(), "engine must be idle before a note");
  e.NoteOn(60.0f, 1.0f, false);
  BlockStats st = Run(&e, none, 400);
  CHECK(st.finite, "non-finite output");
  CHECK(st.rms() > 0.01, "built-in tone should be audible, rms=%f", st.rms());
  CHECK(st.peak < 0.999, "clipping, peak=%f", st.peak);
  std::printf("  rms=%.4f peak=%.4f\n", st.rms(), st.peak);

  // Views that must be rejected.
  int16_t one[1] = {123};
  CHECK(!mote::SampleView::Make(nullptr, 1000, 1, 44100, 60, 44100.0f).valid(), "null data");
  CHECK(!mote::SampleView::Make(one, 0, 1, 44100, 60, 44100.0f).valid(), "zero length");
  CHECK(!mote::SampleView::Make(one, 1, 1, 44100, 60, 44100.0f).valid(), "one frame");
  CHECK(!mote::SampleView::Make(one, 1, 0, 44100, 60, 44100.0f).valid(), "zero channels");
  CHECK(!mote::SampleView::Make(one, 1, -3, 44100, 60, 44100.0f).valid(), "negative channels");
  CHECK(!mote::SampleView::Make(one, 1, 2, 44100, 60, 44100.0f).valid(), "half a stereo frame");
}

void TestPitch() {
  std::printf("note -> pitch (built-in tone is C-4 = 261.63 Hz)\n");
  struct Case { float note; float pitch; float fine; int rate; int root; double expect; };
  // The same tone data presented with different sample rates / root notes.
  const Case cases[] = {
      {60, 0, 0, 44100, 60, 261.63},
      {72, 0, 0, 44100, 60, 523.25},
      {48, 0, 0, 44100, 60, 130.81},
      {60, 7, 0, 44100, 60, 392.00},
      {60, 0, 100, 44100, 60, 277.18},
      {60, 0, 0, 22050, 60, 130.81},   // half-rate file plays an octave down
      {60, 0, 0, 44100, 72, 130.81},   // root C-5: C-4 is an octave below unity
      {69, 0, 0, 44100, 69, 261.63},   // root A-4 played at A-4 -> unity
  };
  for (const Case& c : cases) {
    mote::Engine e(0);
    e.params.position = 0.5f;
    e.params.position_random = 0.0f;
    e.params.jitter = 0.0f;
    e.params.size = 0.08f;
    e.params.density = 10.0f;  // no overlap, so no comb filtering
    e.params.texture = 0.0f;   // rectangular grains
    e.params.pitch = c.pitch;
    e.params.fine = c.fine;
    e.params.attack = 0.001f;
    const mote::SampleView view = mote::SampleView::Make(
        mote::kFallbackTone, mote::kFallbackToneFrames, 1, c.rate, c.root, mote::kSampleRate);
    e.NoteOn(c.note, 1.0f, false);
    std::vector<float> left;
    Run(&e, view, 16, &left);  // 2048 samples: 46 ms, inside the first grain
    left.erase(left.begin(), left.begin() + 256);
    const double f = EstimateFrequency(left, c.expect * 0.6, c.expect * 1.7);
    const double cents = 1200.0 * std::log2(f / c.expect);
    std::printf("  note=%g pitch=%+g fine=%+g rate=%d root=%d: %.1f Hz (expect %.1f, %+.0f cents)\n",
                c.note, c.pitch, c.fine, c.rate, c.root, f, c.expect, cents);
    CHECK(std::fabs(cents) < 35.0, "pitch off by %.0f cents", cents);
  }
}

void TestEnvelopeAndIdle() {
  std::printf("amp envelope reaches idle after release (isActive contract)\n");
  mote::Engine e(1);
  e.params.release = 0.05f;
  const mote::SampleView none;
  e.NoteOn(64.0f, 0.9f, false);
  Run(&e, none, 100);
  CHECK(e.active(), "must be active while the note is held");
  e.NoteOff();
  int blocks = 0;
  while (e.active() && blocks < 2000) {
    Run(&e, none, 1);
    ++blocks;
  }
  std::printf("  idle %d blocks (%.0f ms) after note-off with release=50 ms\n", blocks,
              blocks * 128 * 1000.0 / mote::kSampleRate);
  CHECK(!e.active(), "engine never became idle");
  CHECK(blocks < 60, "release took too long: %d blocks", blocks);
  CHECK(e.active_grains() == 0, "grains must be cleared when idle");
  BlockStats st = Run(&e, none, 4);
  CHECK(st.peak == 0.0, "idle engine must output exact silence");

  // Sustain 0: the voice must also go idle on its own while the key is held.
  mote::Engine z(2);
  z.params.sustain = 0.0f;
  z.params.decay = 0.05f;
  z.NoteOn(60.0f, 1.0f, false);
  blocks = 0;
  while (z.active() && blocks < 2000) {
    Run(&z, none, 1);
    ++blocks;
  }
  CHECK(!z.active(), "sustain=0 voice never became idle");

  // Reset() silences immediately.
  mote::Engine q(3);
  q.NoteOn(60.0f, 1.0f, false);
  Run(&q, none, 10);
  q.Reset();
  CHECK(!q.active(), "Reset() must idle the engine");
}

void TestOutOfRangeParams(const Buffer& mono, const Buffer& stereo) {
  std::printf("out-of-range Position / Size / everything else\n");
  const float extremes[] = {-1.0e9f, -5.0f, -1.0f, -0.0f, 0.0f, 1.0f, 1.0001f, 2.0f,
                            7.5f, 1.0e9f, std::numeric_limits<float>::max(),
                            -std::numeric_limits<float>::max(),
                            std::numeric_limits<float>::min(),
                            std::numeric_limits<float>::quiet_NaN(),
                            std::numeric_limits<float>::infinity(),
                            -std::numeric_limits<float>::infinity()};
  long renders = 0;
  for (const Buffer* buf : {&mono, &stereo}) {
    const mote::SampleView view = buf->View(buf == &stereo ? 2 : 1);
    for (float position : extremes) {
      for (float size : extremes) {
        mote::Engine e(0);
        e.params.position = position;
        e.params.size = size;
        e.params.density = 130.0f;
        e.params.position_random = 1.0f;
        e.params.size_random = 1.0f;
        e.params.direction = mote::GRAIN_DIRECTION_BOTH;
        e.NoteOn(60.0f, 1.0f, false);
        BlockStats st = Run(&e, view, 40);
        CHECK(st.finite, "non-finite output at position=%g size=%g", position, size);
        CHECK(st.peak < 1.0, "output above 1.0 at position=%g size=%g", position, size);
        ++renders;
      }
    }
    // Every other parameter at its extremes, one at a time and all together.
    for (float x : extremes) {
      mote::Engine e(0);
      e.params.position = x; e.params.size = x; e.params.density = x;
      e.params.pitch = x; e.params.fine = x; e.params.texture = x;
      e.params.position_random = x; e.params.size_random = x;
      e.params.pitch_random = x; e.params.jitter = x; e.params.spread = x;
      e.params.scan = x; e.params.cutoff = x; e.params.resonance = x;
      e.params.key_track = x; e.params.attack = x; e.params.decay = x;
      e.params.sustain = x; e.params.release = x; e.params.volume = x;
      e.params.trigger_mode = x > 0 ? 9999 : -9999;
      e.params.direction = x > 0 ? 9999 : -9999;
      e.NoteOn(x, x, false);
      e.SetPitchBend(x);
      BlockStats st = Run(&e, view, 40);
      CHECK(st.finite, "non-finite output with all params = %g", x);
      CHECK(st.peak < 1.0, "output above 1.0 with all params = %g", x);
      e.NoteOff();
      Run(&e, view, 40);
      ++renders;
    }
  }
  std::printf("  %ld extreme-parameter renders, all finite and bounded\n", renders);
}

void TestTinyAndOddSamples() {
  std::printf("tiny, odd-length and multi-channel samples\n");
  long renders = 0;
  const uint32_t word_counts[] = {2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 63, 255, 256, 257,
                                  511, 512, 513, 1023, 1025, 4097};
  for (uint32_t words : word_counts) {
    for (int channels = 1; channels <= 8; ++channels) {
      Buffer b = Buffer::Noise(words, words * 31u + channels);
      const mote::SampleView view = b.View(channels);
      for (int direction = 0; direction < 3; ++direction) {
        for (float pitch : {-48.0f, 0.0f, 48.0f}) {
          mote::Engine e(0);
          e.params.direction = direction;
          e.params.pitch = pitch;
          e.params.density = 130.0f;
          e.params.position_random = 1.0f;
          e.params.size_random = 1.0f;
          e.params.scan = 2.0f;
          e.NoteOn(60.0f, 1.0f, false);
          BlockStats st = Run(&e, view, 30);
          CHECK(st.finite, "non-finite output words=%u channels=%d", words, channels);
          CHECK(st.peak < 1.0, "output above 1.0 words=%u channels=%d", words, channels);
          ++renders;
        }
      }
    }
  }
  std::printf("  %ld renders over %zu sizes x 8 channel counts\n", renders,
              sizeof(word_counts) / sizeof(word_counts[0]));
}

void TestSampleSwap() {
  std::printf("sample swapped, shortened and unloaded while grains are playing\n");
  Buffer big = Buffer::Noise(200000, 1);
  Buffer small = Buffer::Noise(300, 2);
  Buffer stereo = Buffer::Noise(50000, 3);
  mote::Engine e(0);
  e.params.position = 0.99f;
  e.params.size = 2.0f;
  e.params.density = 60.0f;
  e.NoteOn(60.0f, 1.0f, false);
  BlockStats total;
  std::unique_ptr<float[]> l(new float[mote::kMaxBlockSize]);
  std::unique_ptr<float[]> r(new float[mote::kMaxBlockSize]);
  Lcg rng(99);
  for (int block = 0; block < 3000; ++block) {
    mote::SampleView view;
    switch (rng.word() % 5) {
      case 0: view = big.View(1); break;
      case 1: view = small.View(1); break;       // much shorter
      case 2: view = stereo.View(2); break;
      case 3: view = mote::SampleView(); break;  // unloaded -> built-in tone
      case 4: view = big.View(2, 96000, 36); break;  // same data, new layout
    }
    e.Render(view, l.get(), r.get(), mote::kMaxBlockSize);
    total.Add(l.get(), r.get(), mote::kMaxBlockSize);
  }
  CHECK(total.finite, "non-finite output");
  CHECK(total.peak < 1.0, "output above 1.0");
  CHECK(total.rms() > 0.001, "expected sound, rms=%f", total.rms());
  std::printf("  3000 blocks with a different source every block: rms=%.4f peak=%.4f\n",
              total.rms(), total.peak);
}

void TestSourceLoss() {
  std::printf("a note keeps its source: no built-in tone while a sample is being swapped\n");
  // A DC sample makes the two sources easy to tell apart: grains of DC have
  // a mean well away from zero, the built-in tone averages to zero.
  Buffer dc;
  dc.words = 20000;
  dc.data.reset(new int16_t[dc.words]);
  for (uint32_t i = 0; i < dc.words; ++i) {
    dc.data[i] = 12000;
  }
  const mote::SampleView sample = dc.View(1);
  const mote::SampleView none;

  mote::Engine e(0);
  e.NoteOn(60.0f, 1.0f, false);
  BlockStats on_sample = Run(&e, sample, 60);
  CHECK(on_sample.rms() > 0.02, "expected sound from the sample, rms=%f", on_sample.rms());
  // The slot empties while the note is held (the host is loading another file).
  Run(&e, none, 1);  // grains are dropped during this block
  BlockStats gap = Run(&e, none, 60);
  CHECK(gap.peak == 0.0, "a note that lost its sample must be silent, peak=%f", gap.peak);
  CHECK(e.active(), "the note itself is still held");
  // The sample comes back: the same note resumes.
  BlockStats back = Run(&e, sample, 60);
  CHECK(back.rms() > 0.02, "expected sound again once the sample is back, rms=%f", back.rms());
  std::printf("  on sample rms=%.4f, slot empty rms=%.4f, sample back rms=%.4f\n",
              on_sample.rms(), gap.rms(), back.rms());

  // A note that starts with the slot empty plays the tone, and moves to the
  // sample as soon as one is loaded.
  mote::Engine f(1);
  f.NoteOn(60.0f, 1.0f, false);
  BlockStats tone = Run(&f, none, 60);
  CHECK(tone.rms() > 0.02, "expected the built-in tone, rms=%f", tone.rms());
  BlockStats moved = Run(&f, sample, 60);
  CHECK(moved.rms() > 0.02, "expected the sample after it was loaded, rms=%f", moved.rms());
  // A new note with the slot empty again plays the tone again.
  f.NoteOff();
  f.NoteOn(62.0f, 1.0f, false);
  BlockStats tone_again = Run(&f, none, 60);
  CHECK(tone_again.rms() > 0.02, "a new note on an empty slot plays the tone, rms=%f",
        tone_again.rms());
}

void TestNonFiniteParams(const Buffer& mono) {
  std::printf("NaN / infinity in every parameter is replaced by the default\n");
  const mote::SampleView view = mono.View(1);
  mote::Engine reference(0);
  reference.NoteOn(60.0f, 1.0f, false);
  BlockStats expected = Run(&reference, view, 100);
  for (float bad : {std::numeric_limits<float>::quiet_NaN(),
                    std::numeric_limits<float>::infinity(),
                    -std::numeric_limits<float>::infinity()}) {
    mote::Engine e(0);
    mote::Params& p = e.params;
    p.position = p.size = p.density = p.pitch = p.fine = p.texture = bad;
    p.position_random = p.size_random = p.pitch_random = p.jitter = bad;
    p.spread = p.scan = p.cutoff = p.resonance = p.key_track = bad;
    p.attack = p.decay = p.sustain = p.release = p.volume = bad;
    e.SetPitchBend(bad);
    e.NoteOn(bad, bad, false);
    BlockStats st = Run(&e, view, 100);
    CHECK(st.finite, "non-finite output");
    // Note and velocity fall back to 60 and 1.0, parameters to defaults:
    // the render is exactly the reference render.
    CHECK(st.rms() == expected.rms() && st.peak == expected.peak,
          "expected the default render, got rms=%f (default %f)", st.rms(), expected.rms());
    CHECK(e.params.volume == 1.0f && e.params.size == 0.15f,
          "parameters must be restored to their defaults");
  }
  std::printf("  3 non-finite values x 20 parameters: output identical to the default patch\n");
}

void TestFuzz(const Buffer& mono, const Buffer& stereo) {
  std::printf("randomized parameter / note / block-size fuzz\n");
  Lcg rng(0xC0FFEEu);
  std::unique_ptr<float[]> l(new float[mote::kMaxBlockSize]);
  std::unique_ptr<float[]> r(new float[mote::kMaxBlockSize]);
  BlockStats total;
  long blocks = 0;
  int max_grains = 0;
  for (int trial = 0; trial < 300; ++trial) {
    mote::Engine e(trial);
    const mote::SampleView view =
        (trial % 3 == 0) ? mono.View(1, 8000 + (rng.word() % 90000), rng.word() % 128)
        : (trial % 3 == 1) ? stereo.View(2, 44100, 60)
                           : mote::SampleView();
    for (int step = 0; step < 200; ++step) {
      mote::Params& p = e.params;
      if (rng.unit() < 0.2f) {
        p.position = rng.range(-0.5f, 1.5f);
        p.size = rng.range(-0.1f, 5.0f);
        p.density = rng.range(-1.0f, 200.0f);
        p.pitch = rng.range(-30.0f, 30.0f);
        p.fine = rng.range(-120.0f, 120.0f);
        p.texture = rng.range(-0.2f, 1.2f);
        p.position_random = rng.range(-0.2f, 1.2f);
        p.size_random = rng.range(-0.2f, 1.2f);
        p.pitch_random = rng.range(-0.2f, 1.2f);
        p.jitter = rng.range(-0.2f, 1.2f);
        p.spread = rng.range(-0.2f, 1.2f);
        p.scan = rng.range(-3.0f, 3.0f);
        p.cutoff = rng.range(0.0f, 20000.0f);
        p.resonance = rng.range(-0.2f, 1.2f);
        p.key_track = rng.range(-0.2f, 1.2f);
        p.attack = rng.range(0.0f, 0.2f);
        p.decay = rng.range(0.0f, 0.2f);
        p.sustain = rng.range(-0.2f, 1.2f);
        p.release = rng.range(0.0f, 0.2f);
        p.trigger_mode = static_cast<int>(rng.word() % 3) - 1;
        p.direction = static_cast<int>(rng.word() % 5) - 1;
        p.volume = rng.range(-0.5f, 2.5f);
      }
      const float u = rng.unit();
      if (u < 0.15f) {
        e.NoteOn(rng.range(-10.0f, 140.0f), rng.unit(), rng.unit() < 0.3f);
      } else if (u < 0.22f) {
        e.NoteOff();
      } else if (u < 0.24f) {
        e.Reset();
      } else if (u < 0.3f) {
        e.SetPitchBend(rng.range(-3.0f, 3.0f));
      }
      const int n = (rng.unit() < 0.1f) ? 1 + static_cast<int>(rng.word() % mote::kMaxBlockSize)
                                         : mote::kMaxBlockSize;
      e.Render(view, l.get(), r.get(), n);
      total.Add(l.get(), r.get(), n);
      max_grains = std::max(max_grains, e.active_grains());
      ++blocks;
    }
  }
  CHECK(total.finite, "non-finite output");
  CHECK(total.peak < 1.0, "output above 1.0, peak=%f", total.peak);
  CHECK(max_grains <= mote::kNumGrains, "grain count exceeded the pool");
  std::printf("  %ld blocks, rms=%.4f peak=%.4f, max simultaneous grains=%d (pool %d)\n",
              blocks, total.rms(), total.peak, max_grains, mote::kNumGrains);
}

void TestBlockSizeClamp() {
  std::printf("oversized / zero / negative block sizes\n");
  mote::Engine e(0);
  e.NoteOn(60.0f, 1.0f, false);
  std::unique_ptr<float[]> l(new float[mote::kMaxBlockSize]);
  std::unique_ptr<float[]> r(new float[mote::kMaxBlockSize]);
  e.Render(mote::SampleView(), l.get(), r.get(), 100000);  // must clamp to 128
  e.Render(mote::SampleView(), l.get(), r.get(), 0);
  e.Render(mote::SampleView(), l.get(), r.get(), -5);
}

}  // namespace

int main() {
  Buffer mono = Buffer::Noise(48000, 11);
  Buffer stereo = Buffer::Noise(48000 * 2, 12);
  TestNoSample();
  TestPitch();
  TestEnvelopeAndIdle();
  TestOutOfRangeParams(mono, stereo);
  TestTinyAndOddSamples();
  TestSampleSwap();
  TestSourceLoss();
  TestNonFiniteParams(mono);
  TestFuzz(mono, stereo);
  TestBlockSizeClamp();
  std::printf("\n%s (%d failure%s)\n", g_failures ? "ENGINE TESTS FAILED" : "ENGINE TESTS PASSED",
              g_failures, g_failures == 1 ? "" : "s");
  return g_failures ? 1 : 0;
}
