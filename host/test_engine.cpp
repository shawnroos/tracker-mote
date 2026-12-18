// Mote engine tests: memory safety and basic musical correctness.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Build with -fsanitize=address,undefined (see `make test`). The helpers are
// in test_util.h; the modulation tests are in test_mod.cpp.

#include "test_util.h"

namespace {

// Every modulation parameter at once: floats to `x`, the integer-valued ones
// to `index`.
void SetAllModParams(mote::Params* p, float x, int index) {
  for (int i = 0; i < mote::kNumLfos; ++i) {
    p->lfo[i].rate = x;
    p->lfo[i].depth = x;
    p->lfo[i].shape = index;
    p->lfo[i].destination = index;
    p->lfo[i].sync = index > 0;
    p->lfo[i].retrigger = index <= 0;
  }
  for (int i = 0; i < mote::kNumModEnvelopes; ++i) {
    p->env[i].attack = p->env[i].decay = p->env[i].sustain = p->env[i].release = x;
    for (int t = 0; t < mote::kNumModTargets; ++t) {
      p->env[i].depth[t] = x;
    }
  }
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
      SetAllModParams(&e.params, x, x > 0 ? 9999 : -9999);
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
    // Every float of the modulation section too; shape, sync, retrigger and
    // destination stay at their defaults (they are not floats).
    SetAllModParams(&p, bad, 0);
    p.lfo[0].shape = p.lfo[1].shape = mote::LFO_SHAPE_SINE;
    p.lfo[0].retrigger = p.lfo[1].retrigger = true;
    p.lfo[0].sync = p.lfo[1].sync = false;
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
    CHECK(e.params.lfo[1].rate == 1.0f && e.params.lfo[0].depth == 0.0f &&
          e.params.env[1].decay == 0.5f && e.params.env[0].depth[mote::MOD_TARGET_PITCH] == 0.0f,
          "modulation parameters must be restored to their defaults");
  }
  std::printf("  3 non-finite values x 42 float parameters: output identical to the default patch\n");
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
        for (int i = 0; i < mote::kNumLfos; ++i) {
          p.lfo[i].rate = rng.range(-1.0f, 60.0f);
          p.lfo[i].shape = static_cast<int>(rng.word() % 9) - 1;
          p.lfo[i].sync = rng.unit() < 0.5f;
          p.lfo[i].retrigger = rng.unit() < 0.5f;
          p.lfo[i].destination = static_cast<int>(rng.word() % 9) - 1;
          p.lfo[i].depth = rng.range(-1.5f, 1.5f);
        }
        for (int i = 0; i < mote::kNumModEnvelopes; ++i) {
          p.env[i].attack = rng.range(-0.1f, 0.3f);
          p.env[i].decay = rng.range(-0.1f, 0.3f);
          p.env[i].sustain = rng.range(-0.2f, 1.2f);
          p.env[i].release = rng.range(-0.1f, 0.3f);
          for (int t = 0; t < mote::kNumModTargets; ++t) {
            p.env[i].depth[t] = rng.unit() < 0.5f ? 0.0f : rng.range(-1.5f, 1.5f);
          }
        }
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
      if (rng.unit() < 0.05f) {
        e.TickIdle(n, rng.range(-50.0f, 900.0f));
      }
      e.Render(view, l.get(), r.get(), n, rng.range(-50.0f, 900.0f));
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


// ---- Playing response: velocity, bend, legato, pan, direction, scan, filter.
// These pin the direction and size of an effect, not just "something changed".

// One held note on white noise with settings that keep the level steady.
std::vector<float> RenderNoise(const Buffer& noise, void (*setup)(mote::Engine*),
                               float note = 60.0f, float velocity = 1.0f,
                               std::vector<float>* right = nullptr) {
  mote::Engine e(0);
  e.params.attack = 0.002f;
  e.params.volume = 0.25f;  // far below the limiter, so levels scale linearly
  if (setup) {
    setup(&e);
  }
  e.NoteOn(note, velocity, false);
  std::vector<float> left;
  Run(&e, noise.View(1), 200, &left, right);
  left.erase(left.begin(), left.begin() + 8 * mote::kMaxBlockSize);
  if (right) {
    right->erase(right->begin(), right->begin() + 8 * mote::kMaxBlockSize);
  }
  return left;
}

void TestVelocityAndVolume(const Buffer& noise) {
  std::printf("velocity and Volume scale the level\n");
  const double full = Rms(RenderNoise(noise, nullptr, 60.0f, 1.0f));
  const double half = Rms(RenderNoise(noise, nullptr, 60.0f, 0.5f));
  const double zero = Rms(RenderNoise(noise, nullptr, 60.0f, 0.0f));
  // gain = 0.3 + 0.7 * velocity
  std::printf("  velocity 1.0 / 0.5 / 0.0: rms %.5f / %.5f / %.5f (ratios %.3f, %.3f; expect 0.650, 0.300)\n",
              full, half, zero, half / full, zero / full);
  CHECK(full > 0.005, "expected sound, rms=%f", full);
  CHECK(std::fabs(half / full - 0.65) < 0.01, "velocity 0.5 should give 0.65 x, got %.4f", half / full);
  CHECK(std::fabs(zero / full - 0.30) < 0.01, "velocity 0 should give 0.30 x, got %.4f", zero / full);
  const double quiet = Rms(RenderNoise(noise, [](mote::Engine* e) { e->params.volume = 0.125f; }));
  CHECK(std::fabs(quiet / full - 0.5) < 0.01, "half the Volume should give 0.5 x, got %.4f", quiet / full);
}

double TonePitch(mote::Engine* e, double expect) {
  const mote::SampleView view = mote::SampleView::Make(
      mote::kFallbackTone, mote::kFallbackToneFrames, 1, 44100, 60, mote::kSampleRate);
  std::vector<float> left;
  Run(e, view, 16, &left);
  left.erase(left.begin(), left.begin() + 256);
  return EstimateFrequency(left, expect * 0.6, expect * 1.7);
}

void SetupPitchTest(mote::Engine* e) {
  e->params.position = 0.5f;
  e->params.position_random = 0.0f;
  e->params.jitter = 0.0f;
  e->params.size = 0.08f;
  e->params.density = 10.0f;
  e->params.texture = 0.0f;
  e->params.attack = 0.001f;
}

void TestPitchBend() {
  std::printf("pitch bend transposes by the given semitones\n");
  for (float bend : {-12.0f, -2.0f, 0.0f, 2.0f, 7.0f}) {
    mote::Engine e(0);
    SetupPitchTest(&e);
    e.SetPitchBend(bend);
    e.NoteOn(60.0f, 1.0f, false);
    const double expect = 261.63 * std::pow(2.0, bend / 12.0);
    const double f = TonePitch(&e, expect);
    const double cents = 1200.0 * std::log2(f / expect);
    std::printf("  bend %+5.1f st: %.1f Hz (expect %.1f, %+.0f cents)\n", bend, f, expect, cents);
    CHECK(std::fabs(cents) < 35.0, "bend %+.1f st is off by %.0f cents", bend, cents);
  }
}

void TestLegato(const Buffer& noise) {
  std::printf("legato: a tied note changes pitch without restarting the envelope\n");
  // Decay to a low sustain, so a restarted envelope shows as a jump in level.
  auto prepare = [](mote::Engine* e) {
    e->params.attack = 0.002f;
    e->params.decay = 0.05f;
    e->params.sustain = 0.2f;
    e->params.volume = 0.25f;
  };
  double level[2] = {0.0, 0.0};
  for (int legato = 0; legato < 2; ++legato) {
    mote::Engine e(0);
    prepare(&e);
    e.NoteOn(60.0f, 1.0f, false);
    Run(&e, noise.View(1), 150);  // 435 ms: settled on the sustain level
    e.NoteOn(67.0f, 1.0f, legato == 1);
    std::vector<float> after;
    Run(&e, noise.View(1), 6, &after);  // the 17 ms right after the second note
    level[legato] = Rms(after);
  }
  std::printf("  level right after the second note: retriggered %.5f, legato %.5f\n",
              level[0], level[1]);
  CHECK(level[0] > 2.0 * level[1],
        "a new note must restart the attack and a legato note must not (%.5f vs %.5f)",
        level[0], level[1]);

  // The tied note still takes the new pitch.
  mote::Engine e(0);
  SetupPitchTest(&e);
  e.NoteOn(48.0f, 1.0f, false);
  const mote::SampleView tone = mote::SampleView::Make(
      mote::kFallbackTone, mote::kFallbackToneFrames, 1, 44100, 60, mote::kSampleRate);
  Run(&e, tone, 40);
  e.NoteOn(60.0f, 1.0f, true);
  Run(&e, tone, 40);  // let the grains of the old note finish
  const double f = TonePitch(&e, 261.63);
  CHECK(std::fabs(1200.0 * std::log2(f / 261.63)) < 35.0,
        "after a legato step to C-4 the pitch is %.1f Hz", f);

  // A legato note-on while the voice is idle or releasing starts normally.
  mote::Engine idle(0);
  idle.NoteOn(60.0f, 1.0f, true);
  CHECK(idle.active(), "legato note-on on an idle voice must start it");
}

void TestSpread(const Buffer& noise) {
  std::printf("Stereo Spread pans grains; at 0 the two channels are identical\n");
  double side[3] = {0.0, 0.0, 0.0};
  const float spreads[3] = {0.0f, 0.1f, 1.0f};
  for (int k = 0; k < 3; ++k) {
    mote::Engine e(0);
    e.params.spread = spreads[k];
    e.params.volume = 0.25f;
    e.params.density = 40.0f;
    e.NoteOn(60.0f, 1.0f, false);
    std::vector<float> l, r;
    Run(&e, noise.View(1), 300, &l, &r);
    double diff = 0.0, sum = 0.0;
    for (size_t i = 0; i < l.size(); ++i) {
      diff += (static_cast<double>(l[i]) - r[i]) * (static_cast<double>(l[i]) - r[i]);
      sum += (static_cast<double>(l[i]) + r[i]) * (static_cast<double>(l[i]) + r[i]);
    }
    side[k] = std::sqrt(diff / sum);  // side / mid
  }
  std::printf("  side/mid level at spread 0 / 0.1 / 1: %.4f / %.4f / %.4f\n",
              side[0], side[1], side[2]);
  CHECK(side[0] == 0.0, "spread 0 on a mono sample must give identical channels, side/mid=%g", side[0]);
  CHECK(side[1] > 0.02, "spread 0.1 must pan grains apart, side/mid=%g", side[1]);
  CHECK(side[2] > 2.0 * side[1], "more spread must be wider (%.4f vs %.4f)", side[2], side[1]);
}

// Mean slope of the output while one rectangular grain reads a ramp.
double GrainSlope(const Buffer& ramp, int direction) {
  mote::Engine e(0);
  e.params.position = 0.5f;
  e.params.position_random = 0.0f;
  e.params.jitter = 0.0f;
  e.params.size = 0.2f;
  e.params.density = 1.0f;   // one grain in the window
  e.params.texture = 0.0f;   // rectangular
  e.params.attack = 0.002f;
  e.params.spread = 0.0f;
  e.params.direction = direction;
  e.NoteOn(60.0f, 1.0f, false);
  std::vector<float> left;
  Run(&e, ramp.View(1), 40, &left);
  const size_t a = 1024, b = 4096;
  return (left[b] - left[a]) / static_cast<double>(b - a);
}

void TestDirection(const Buffer& ramp) {
  std::printf("Direction: Reverse plays grains backwards\n");
  const double forward = GrainSlope(ramp, mote::GRAIN_DIRECTION_FORWARD);
  const double reverse = GrainSlope(ramp, mote::GRAIN_DIRECTION_REVERSE);
  std::printf("  slope of a grain reading a rising ramp: forward %+.3e, reverse %+.3e\n",
              forward, reverse);
  CHECK(forward > 1e-7, "a forward grain must read the ramp upwards (%g)", forward);
  CHECK(reverse < -1e-7, "a reverse grain must read the ramp downwards (%g)", reverse);
  CHECK(std::fabs(forward + reverse) < 0.05 * std::fabs(forward),
        "forward and reverse run at the same speed (%g vs %g)", forward, reverse);

  // Both: some grains each way.
  mote::Engine e(0);
  e.params.direction = mote::GRAIN_DIRECTION_BOTH;
  e.params.position = 0.5f;
  e.params.position_random = 0.0f;
  e.params.size = 0.02f;
  e.params.density = 20.0f;
  e.params.jitter = 0.0f;
  e.params.texture = 0.0f;
  e.params.spread = 0.0f;
  e.NoteOn(60.0f, 1.0f, false);
  std::vector<float> left;
  Run(&e, ramp.View(1), 400, &left);
  int up = 0, down = 0;
  // Grains every 2205 samples, 882 long: sample the slope inside each.
  for (size_t start = 2205 * 2; start + 700 < left.size(); start += 2205) {
    const double slope = left[start + 600] - left[start + 200];
    up += slope > 0.0;
    down += slope < 0.0;
  }
  std::printf("  Both: %d grains forward, %d backward\n", up, down);
  CHECK(up >= 3 && down >= 3, "Both must mix directions (%d up, %d down)", up, down);
}

// Where in the ramp the grains are reading, late in a 1-second note:
// the mean output value. The ramp rises with position.
double ScanLevel(const Buffer& ramp, float scan, int blocks) {
  mote::Engine e(0);
  e.params.position = 0.5f;
  e.params.position_random = 0.0f;
  e.params.jitter = 0.0f;
  e.params.size = 0.03f;
  e.params.density = 30.0f;
  e.params.attack = 0.002f;
  e.params.spread = 0.0f;
  e.params.scan = scan;
  e.NoteOn(60.0f, 1.0f, false);
  Run(&e, ramp.View(1), blocks);
  std::vector<float> left;
  Run(&e, ramp.View(1), 20, &left);
  double sum = 0.0;
  for (float v : left) {
    sum += v;
  }
  return sum / left.size();
}

void TestScan(const Buffer& ramp) {
  std::printf("Scan moves the read position through the sample, in the given direction\n");
  // The ramp is 4 s long; +1 scan covers 12.5 % of it in half a second.
  const double frozen_early = ScanLevel(ramp, 0.0f, 20);
  const double frozen_late = ScanLevel(ramp, 0.0f, 172);
  const double forward_early = ScanLevel(ramp, 1.0f, 20);
  const double forward_late = ScanLevel(ramp, 1.0f, 172);
  const double backward_late = ScanLevel(ramp, -1.0f, 172);
  const double fast_late = ScanLevel(ramp, 2.0f, 172);
  std::printf("  mean level (rises with position) after 0.5 s: frozen %+.4f, scan +1 %+.4f, "
              "scan +2 %+.4f, scan -1 %+.4f\n",
              frozen_late, forward_late, fast_late, backward_late);
  CHECK(std::fabs(frozen_late - frozen_early) < 0.1 * std::fabs(forward_late - frozen_late),
        "Scan 0 must stay put (%g -> %g)", frozen_early, frozen_late);
  CHECK(forward_late > forward_early + 0.005 && forward_late > frozen_late + 0.005,
        "Scan +1 must move forward (%g -> %g)", forward_early, forward_late);
  CHECK(backward_late < frozen_late - 0.005, "Scan -1 must move backward (%g vs %g)",
        backward_late, frozen_late);
  const double step1 = forward_late - frozen_late;
  const double step2 = fast_late - frozen_late;
  CHECK(step2 > 1.6 * step1 && step2 < 2.4 * step1,
        "Scan +2 must travel twice as far as +1 (%g vs %g)", step2, step1);
  CHECK(std::fabs(step1 + (backward_late - frozen_late)) < 0.2 * step1,
        "Scan -1 must travel as far as +1, the other way");
}

void TestFilterDirection(const Buffer& noise) {
  std::printf("Cutoff, Resonance and Key Track act in the right direction\n");
  const double open = Brightness(RenderNoise(noise, nullptr));
  const double at4k = Brightness(RenderNoise(noise, [](mote::Engine* e) { e->params.cutoff = 4000.0f; }));
  const double at1k = Brightness(RenderNoise(noise, [](mote::Engine* e) { e->params.cutoff = 1000.0f; }));
  const double at250 = Brightness(RenderNoise(noise, [](mote::Engine* e) { e->params.cutoff = 250.0f; }));
  std::printf("  brightness: filter off %.4f, 4 kHz %.4f, 1 kHz %.4f, 250 Hz %.4f\n",
              open, at4k, at1k, at250);
  CHECK(open > 1.5 * at4k && at4k > 1.5 * at1k && at1k > 1.5 * at250,
        "a lower Cutoff must be darker (%g, %g, %g, %g)", open, at4k, at1k, at250);

  // Resonance adds a peak at the cutoff: more level through the same filter.
  const double flat = Rms(RenderNoise(noise, [](mote::Engine* e) {
    e->params.cutoff = 1000.0f; e->params.resonance = 0.0f; }));
  const double peaky = Rms(RenderNoise(noise, [](mote::Engine* e) {
    e->params.cutoff = 1000.0f; e->params.resonance = 0.95f; }));
  std::printf("  level through a 1 kHz filter: resonance 0 %.5f, 0.95 %.5f\n", flat, peaky);
  CHECK(peaky > 1.5 * flat, "Resonance must add a peak (%g vs %g)", peaky, flat);

  // Key Track: the same note, with and without tracking. Two octaves above
  // C-4 the cutoff rises two octaves; two octaves below it falls.
  const auto tracked = [](mote::Engine* e) { e->params.cutoff = 1000.0f; e->params.key_track = 1.0f; };
  const auto half = [](mote::Engine* e) { e->params.cutoff = 1000.0f; e->params.key_track = 0.5f; };
  const auto fixed = [](mote::Engine* e) { e->params.cutoff = 1000.0f; };
  const double high_fixed = Brightness(RenderNoise(noise, fixed, 84.0f));
  const double high_half = Brightness(RenderNoise(noise, half, 84.0f));
  const double high_tracked = Brightness(RenderNoise(noise, tracked, 84.0f));
  const double low_fixed = Brightness(RenderNoise(noise, fixed, 36.0f));
  const double low_tracked = Brightness(RenderNoise(noise, tracked, 36.0f));
  const double mid_fixed = Brightness(RenderNoise(noise, fixed, 60.0f));
  const double mid_tracked = Brightness(RenderNoise(noise, tracked, 60.0f));
  std::printf("  brightness at C-6: key track 0 %.4f, 0.5 %.4f, 1 %.4f; at C-2: 0 %.4f, 1 %.4f\n",
              high_fixed, high_half, high_tracked, low_fixed, low_tracked);
  CHECK(high_tracked > 1.5 * high_half && high_half > 1.5 * high_fixed,
        "Key Track must open the filter above C-4 (%g, %g, %g)", high_fixed, high_half, high_tracked);
  CHECK(low_tracked < low_fixed / 1.5, "Key Track must close the filter below C-4 (%g vs %g)",
        low_tracked, low_fixed);
  CHECK(mid_tracked == mid_fixed, "Key Track must do nothing at C-4 (%g vs %g)", mid_tracked, mid_fixed);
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
  Buffer ramp = Buffer::Ramp(4 * 44100);
  TestVelocityAndVolume(mono);
  TestPitchBend();
  TestLegato(mono);
  TestSpread(mono);
  TestDirection(ramp);
  TestScan(ramp);
  TestFilterDirection(mono);
  return Finish("ENGINE TESTS");
}
