// stress — Mote modulation tests. MIT License (see LICENSE).
#pragma once

#include "fixtures.h"

namespace {

void TestModExtremes(const Buffer& noise) {
  std::printf("NaN, infinity and huge values in every modulation parameter\n");
  const mote::SampleView view = noise.View(1);
  const float bad[] = {std::numeric_limits<float>::quiet_NaN(),
                       std::numeric_limits<float>::infinity(),
                       -std::numeric_limits<float>::infinity(),
                       1.0e30f, -1.0e30f, std::numeric_limits<float>::max(),
                       -std::numeric_limits<float>::max(), 1.0e-30f, -0.0f, 2.0f, -2.0f};
  const float lo[mote::kNumModTargets] = {0.0f, 0.008f, 0.0f, -24.0f, 0.25f};
  const float hi[mote::kNumModTargets] = {1.0f, 4.0f, 1.0f, 24.0f, 120.0f};
  long checked = 0;
  // Each of the 30 parameters on its own, then all together.
  for (float x : bad) {
    for (int which = 0; which <= 30; ++which) {
      for (int index : {0, 5, 9999, -9999}) {
        Engine e(0);
        // Something routed everywhere, so every path is exercised.
        SetLfo(&e, 0, 9.0f, mote::LFO_SHAPE_SMOOTH_RANDOM, 1 + (which % 5), 0.8f, false, true);
        SetLfo(&e, 1, 2.0f, mote::LFO_SHAPE_SAMPLE_HOLD, 1 + ((which + 2) % 5), -0.8f);
        for (int i = 0; i < 2; ++i) {
          for (int t = 0; t < mote::kNumModTargets; ++t) {
            e.params.env[i].depth[t] = (t & 1) ? 0.5f : -0.5f;
          }
        }
        float* floats[] = {
            &e.params.lfo[0].rate, &e.params.lfo[0].depth, &e.params.lfo[1].rate,
            &e.params.lfo[1].depth,
            &e.params.env[0].attack, &e.params.env[0].decay, &e.params.env[0].sustain,
            &e.params.env[0].release, &e.params.env[0].depth[0], &e.params.env[0].depth[1],
            &e.params.env[0].depth[2], &e.params.env[0].depth[3], &e.params.env[0].depth[4],
            &e.params.env[1].attack, &e.params.env[1].decay, &e.params.env[1].sustain,
            &e.params.env[1].release, &e.params.env[1].depth[0], &e.params.env[1].depth[1],
            &e.params.env[1].depth[2], &e.params.env[1].depth[3], &e.params.env[1].depth[4],
        };
        int* ints[] = {&e.params.lfo[0].shape, &e.params.lfo[0].destination,
                       &e.params.lfo[1].shape, &e.params.lfo[1].destination};
        const int num_floats = static_cast<int>(sizeof(floats) / sizeof(floats[0]));
        if (which == 30) {
          for (float* f : floats) *f = x;
          for (int* i : ints) *i = index;
        } else if (which < num_floats) {
          *floats[which] = x;
        } else if (which < num_floats + 4) {
          *ints[which - num_floats] = index;
        } else {
          // The four switches.
          e.params.lfo[0].sync = e.params.lfo[1].sync = (which & 1) != 0;
          e.params.lfo[0].retrigger = e.params.lfo[1].retrigger = (which & 2) != 0;
        }
        e.NoteOn(60.0f, 1.0f, false);
        float l[kMaxBlockSize], r[kMaxBlockSize];
        BlockStats st;
        for (int k = 0; k < 24; ++k) {
          if (k == 16) e.NoteOff();
          e.Render(view, l, r, kMaxBlockSize, x);  // and a bad tempo
          st.Add(l, r, kMaxBlockSize);
          for (int t = 0; t < mote::kNumModTargets; ++t) {
            const float v = e.modulated(t);
            CHECK(std::isfinite(v) && v >= lo[t] && v <= hi[t] * 1.0001f,
                  "%s = %g is outside its range (bad value %g, parameter %d)",
                  kTargetNames[t], v, x, which);
          }
          for (int i = 0; i < 2; ++i) {
            CHECK(e.lfo_value(i) >= -1.0f && e.lfo_value(i) <= 1.0f, "LFO value %g",
                  e.lfo_value(i));
            CHECK(e.env_value(i) >= 0.0f && e.env_value(i) <= 1.0f, "envelope value %g",
                  e.env_value(i));
            CHECK(e.lfo_phase(i) >= 0.0f && e.lfo_phase(i) < 1.0f, "LFO phase %g", e.lfo_phase(i));
          }
        }
        e.TickIdle(kMaxBlockSize, x);
        e.TickIdle(-5, x);
        e.TickIdle(100000, x);
        CHECK(st.finite, "non-finite output (bad value %g, parameter %d)", x, which);
        CHECK(st.peak < 1.0, "output above 1.0 (bad value %g, parameter %d)", x, which);
        ++checked;
        if (which < num_floats || which > num_floats + 3) {
          break;  // `index` only matters for the integer parameters
        }
      }
    }
  }
  std::printf("  %ld renders: output finite and below 1.0, every target inside its range, LFO "
              "and envelope values in range\n", checked);

  // NaN in a float parameter is replaced by its default, so a patch with a
  // NaN there renders like the default patch.
  Engine reference(0);
  reference.NoteOn(60.0f, 1.0f, false);
  BlockStats expected = Run(&reference, view, 80);
  Engine e(0);
  const float nan = std::numeric_limits<float>::quiet_NaN();
  for (int i = 0; i < 2; ++i) {
    e.params.lfo[i].rate = e.params.lfo[i].depth = nan;
    e.params.lfo[i].destination = mote::MOD_TARGET_PITCH + 1;
    e.params.env[i].attack = e.params.env[i].decay = nan;
    e.params.env[i].sustain = e.params.env[i].release = nan;
    for (int t = 0; t < mote::kNumModTargets; ++t) {
      e.params.env[i].depth[t] = nan;
    }
  }
  e.NoteOn(60.0f, 1.0f, false);
  BlockStats st = Run(&e, view, 80);
  CHECK(st.rms() == expected.rms() && st.peak == expected.peak,
        "NaN depths must fall back to 0: rms %f, default %f", st.rms(), expected.rms());
}

// Control rate. Modulation is worked out once per 128-sample block. Grains
// latch Position, Size, Texture and Pitch when they start, so a grain never
// changes pitch or place while it sounds: there is nothing for a coarse
// control rate to "zipper". What the block rate does cost is timing: a grain
// gets the value from the start of its block, up to 2.9 ms old. This test
// measures both: roughness of the output (a stepped pitch would add
// high-frequency energy) and the worst timing error in the value a grain
// received, at a block of 128 against 16 and 1.
void TestControlRate() {
  std::printf("control rate: once per 128-sample block against finer steps\n");
  const mote::SampleView tone = mote::SampleView::Make(
      mote::kFallbackTone, mote::kFallbackToneFrames, 1, 44100, 60, kSampleRate);
  struct Case { const char* name; int target; float depth; };
  const Case cases[] = {{"Pitch, sine 6 Hz, +/-12 st", mote::MOD_TARGET_PITCH, 0.5f},
                        {"Position, sine 6 Hz, +/-25 %", mote::MOD_TARGET_POSITION, 0.25f}};
  for (const Case& c : cases) {
    double brightness[3] = {0, 0, 0};
    double peak_step[3] = {0, 0, 0};
    const int sizes[3] = {128, 16, 1};
    for (int s = 0; s < 3; ++s) {
      Engine e(0);
      e.params.position = 0.5f;
      e.params.position_random = 0.0f;
      e.params.size = 0.1f;
      e.params.density = 40.0f;
      e.params.jitter = 0.0f;
      e.params.spread = 0.0f;
      SetLfo(&e, 0, 6.0f, mote::LFO_SHAPE_SINE, c.target + 1, c.depth);
      e.NoteOn(60.0f, 1.0f, false);
      std::vector<float> out;
      float l[kMaxBlockSize], r[kMaxBlockSize];
      const int total = 3 * 44100;
      for (int done = 0; done < total; done += sizes[s]) {
        e.Render(tone, l, r, sizes[s]);
        out.insert(out.end(), l, l + sizes[s]);
      }
      out.erase(out.begin(), out.begin() + 4410);
      brightness[s] = Brightness(out);
      for (size_t i = 2; i < out.size(); ++i) {
        // Second difference: a discontinuity in the waveform or its slope.
        peak_step[s] = std::max(peak_step[s], std::fabs(static_cast<double>(out[i]) -
                                                        2.0 * out[i - 1] + out[i - 2]));
      }
    }
    std::printf("  %-30s high-frequency ratio %.5f / %.5f / %.5f, largest kink %.5f / %.5f / "
                "%.5f (control every 128 / 16 / 1 samples)\n", c.name, brightness[0],
                brightness[1], brightness[2], peak_step[0], peak_step[1], peak_step[2]);
    CHECK(brightness[0] < 1.15 * brightness[2],
          "%s: per-block control adds high-frequency energy (%f vs %f per sample)", c.name,
          brightness[0], brightness[2]);
    CHECK(peak_step[0] < 1.5 * peak_step[2],
          "%s: per-block control adds discontinuities (%f vs %f per sample)", c.name,
          peak_step[0], peak_step[2]);
  }
}

}  // namespace
