// envelopes — SKAN modulation tests. MIT License (see LICENSE).
#pragma once

#include "fixtures.h"

namespace {

void TestEnvelope() {
  std::printf("modulation envelopes: ADSR, retrigger, independent of the amp envelope\n");
  auto configure = [](Engine* e) {
    e->params.release = 4.0f;  // amp release longer than the mod release
    e->params.position = 0.0f;
    e->params.env[0].attack = 0.05f;
    e->params.env[0].decay = 0.1f;
    e->params.env[0].sustain = 0.4f;
    e->params.env[0].release = 0.2f;
    e->params.env[0].depth[skan::MOD_TARGET_POSITION] = 1.0f;
  };
  Engine e(0);
  configure(&e);
  e.NoteOn(60.0f, 1.0f, false);
  std::vector<float> trace;
  bool rising = true;
  int peak_block = -1;
  const int hold_blocks = static_cast<int>(0.6 / kBlockSeconds);
  for (int k = 0; k < hold_blocks; ++k) {
    Step(&e);
    const float v = e.env_value(0);
    CHECK(v >= 0.0f && v <= 1.0f, "envelope value %f outside 0..1", v);
    CHECK(e.modulated(skan::MOD_TARGET_POSITION) == v,
          "Position (knob 0, depth 1) must equal the envelope");
    if (peak_block < 0) {
      rising = rising && (trace.empty() || v > trace.back());
      if (v >= 1.0f) {
        peak_block = k;
      }
    }
    trace.push_back(v);
  }
  const double peak_time = (peak_block + 1) * kBlockSeconds;
  const float sustain_level = trace.back();
  const float after_decay = trace[static_cast<size_t>((0.05 + 0.1 + 0.02) / kBlockSeconds)];
  std::printf("  A 50 ms, D 100 ms, S 40 %%, R 200 ms: peak after %.0f ms, %.3f after the decay, "
              "holds at %.3f\n", peak_time * 1000.0, after_decay, sustain_level);
  CHECK(peak_block >= 0 && rising, "the attack must rise steadily to 1");
  CHECK(peak_time > 0.03 && peak_time < 0.06, "the attack took %.0f ms, expected about 50",
        peak_time * 1000.0);
  CHECK(std::fabs(after_decay - 0.4f) < 0.02f, "after the decay time the level is %f, expected "
        "0.4", after_decay);
  CHECK(std::fabs(sustain_level - 0.4f) < 0.001f, "the sustain level is %f, expected 0.4",
        sustain_level);
  // Half-way through the decay it is still well above the sustain level.
  // A quarter of the way through the decay it is still well above the
  // sustain level (0.4 + 0.6 * e^-1.25 = 0.57).
  const float early_decay = trace[static_cast<size_t>(peak_block + 0.025 / kBlockSeconds)];
  CHECK(early_decay > 0.5f && early_decay < 0.7f, "the decay must take time (%f)", early_decay);

  e.NoteOff();
  CHECK(e.active(), "the voice is still sounding (amp release 4 s)");
  const int release_blocks = static_cast<int>(0.2 / kBlockSeconds);
  float mid_release = 0.0f;
  for (int k = 0; k < release_blocks; ++k) {
    Step(&e);
    if (k == release_blocks / 4) {
      mid_release = e.env_value(0);
    }
  }
  std::printf("  after note-off: %.3f a quarter of the way through the release, %.4f at its end\n",
              mid_release, e.env_value(0));
  CHECK(mid_release > 0.05f && mid_release < 0.3f, "the release must take time (%f)", mid_release);
  CHECK(e.env_value(0) < 0.4f * 0.02f, "after the release time the level is %f", e.env_value(0));
  for (int k = 0; k < 200; ++k) {
    Step(&e);
  }
  CHECK(e.env_value(0) == 0.0f, "the release must end at exactly 0, got %g", e.env_value(0));
  CHECK(e.modulated(skan::MOD_TARGET_POSITION) == 0.0f, "and the target is back on its knob");

  // A new note starts the envelope again.
  e.NoteOn(62.0f, 1.0f, false);
  float retriggered_peak = 0.0f;
  for (int k = 0; k < static_cast<int>(0.06 / kBlockSeconds); ++k) {
    Step(&e);
    retriggered_peak = std::max(retriggered_peak, e.env_value(0));
  }
  CHECK(retriggered_peak == 1.0f, "a new note must retrigger the envelope (peak %f)",
        retriggered_peak);

  // A legato step does not.
  for (int k = 0; k < hold_blocks; ++k) {
    Step(&e);
  }
  e.NoteOn(65.0f, 1.0f, true);
  Step(&e);
  CHECK(std::fabs(e.env_value(0) - 0.4f) < 0.001f, "a legato note must not retrigger it (%f)",
        e.env_value(0));

  // Independent of the amp envelope: the same trace with a different one.
  Engine other(0);
  configure(&other);
  other.params.attack = 2.0f;
  other.params.decay = 0.01f;
  other.params.sustain = 0.3f;
  other.NoteOn(60.0f, 1.0f, false);
  bool same = true;
  for (int k = 0; k < hold_blocks; ++k) {
    Step(&other);
    same = same && other.env_value(0) == trace[static_cast<size_t>(k)];
  }
  CHECK(same, "the amp envelope's settings must not change a modulation envelope");

  // A short attack is at its peak for the first grain of the note.
  Engine fast(0);
  fast.params.env[1].attack = 0.002f;
  fast.params.env[1].sustain = 1.0f;
  fast.NoteOn(60.0f, 1.0f, false);
  Step(&fast);
  CHECK(fast.env_value(1) == 1.0f, "a 2 ms attack must be complete in the first block (%f)",
        fast.env_value(1));

  // When the voice stops, so does the envelope.
  Engine stopped(0);
  configure(&stopped);
  stopped.params.release = 0.01f;
  stopped.NoteOn(60.0f, 1.0f, false);
  for (int k = 0; k < 40; ++k) {
    Step(&stopped);
  }
  stopped.NoteOff();
  for (int k = 0; k < 40 && stopped.active(); ++k) {
    Step(&stopped);
  }
  CHECK(!stopped.active() && stopped.env_value(0) == 0.0f,
        "an idle voice has its envelopes at 0 (%f)", stopped.env_value(0));
}

void TestEnvelopeMultiTarget() {
  std::printf("one envelope drives several targets at once, each with its own depth\n");
  const float depth[skan::kNumModTargets] = {0.2f, 0.1f, -0.3f, 0.25f, -0.2f};
  Engine e(0);
  e.params.env[0].attack = 0.002f;
  e.params.env[0].decay = 0.3f;
  e.params.env[0].sustain = 0.5f;
  for (int t = 0; t < skan::kNumModTargets; ++t) {
    e.params.env[0].depth[t] = depth[t];
  }
  e.NoteOn(60.0f, 1.0f, false);
  double worst[skan::kNumModTargets] = {0, 0, 0, 0, 0};
  for (int k = 0; k < 200; ++k) {
    Step(&e);
    const double v = e.env_value(0);
    const double expect[skan::kNumModTargets] = {
        0.25 + depth[0] * v,
        ExpectExponentialKnob(0.15, depth[1] * v, 0.008, 4.0),
        0.66 + depth[2] * v,
        depth[3] * v * 24.0,
        ExpectExponentialKnob(16.0, depth[4] * v, 0.25, 120.0),
    };
    for (int t = 0; t < skan::kNumModTargets; ++t) {
      const double scale = std::max(1.0, std::fabs(expect[t]));
      worst[t] = std::max(worst[t], std::fabs(e.modulated(t) - expect[t]) / scale);
    }
  }
  for (int t = 0; t < skan::kNumModTargets; ++t) {
    CHECK(worst[t] < 0.004, "%s is off its expected value by %f", kTargetNames[t], worst[t]);
  }
  std::printf("  five depths (%+.2f %+.2f %+.2f %+.2f %+.2f) from one envelope: every target "
              "tracks its own depth over 200 blocks\n", depth[0], depth[1], depth[2], depth[3],
              depth[4]);

  // The two envelopes and an LFO add up on one target.
  Engine sum(0);
  for (int i = 0; i < 2; ++i) {
    sum.params.env[i].attack = 0.002f;
    sum.params.env[i].sustain = 1.0f;
  }
  sum.params.env[0].depth[skan::MOD_TARGET_POSITION] = 0.2f;
  sum.params.env[1].depth[skan::MOD_TARGET_POSITION] = 0.15f;
  SetLfo(&sum, 1, 1.0f, skan::LFO_SHAPE_SQUARE, skan::MOD_TARGET_POSITION + 1, -0.1f);
  sum.NoteOn(60.0f, 1.0f, false);
  Step(&sum);
  CHECK(std::fabs(sum.modulation(skan::MOD_TARGET_POSITION) - 0.25f) < 1e-6f,
        "0.2 + 0.15 - 0.1 should be 0.25, got %f", sum.modulation(skan::MOD_TARGET_POSITION));
  CHECK(std::fabs(sum.modulated(skan::MOD_TARGET_POSITION) - 0.5f) < 1e-6f,
        "Position 0.25 + 0.25 should be 0.5, got %f", sum.modulated(skan::MOD_TARGET_POSITION));
}

}  // namespace
