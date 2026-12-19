// routing — SKAN modulation tests. MIT License (see LICENSE).
#pragma once

#include "fixtures.h"

namespace {

// ---------------------------------------------------------------------------
struct Route {
  const char* name;
  void (*apply)(Engine*, int target, float depth);
};

const Route kRoutes[] = {
    {"LFO 1", [](Engine* e, int t, float d) { SetLfo(e, 0, 3.0f, skan::LFO_SHAPE_SQUARE, t + 1, d); }},
    {"LFO 2", [](Engine* e, int t, float d) { SetLfo(e, 1, 3.0f, skan::LFO_SHAPE_SQUARE, t + 1, d); }},
    {"Env 1", [](Engine* e, int t, float d) {
       e->params.env[0].attack = 0.002f;
       e->params.env[0].sustain = 1.0f;
       e->params.env[0].depth[t] = d;
     }},
    {"Env 2", [](Engine* e, int t, float d) {
       e->params.env[1].attack = 0.002f;
       e->params.env[1].sustain = 1.0f;
       e->params.env[1].depth[t] = d;
     }},
};


float KnobValue(const Engine& e, int target) {
  switch (target) {
    case skan::MOD_TARGET_POSITION: return e.params.position;
    case skan::MOD_TARGET_SIZE: return e.params.size;
    case skan::MOD_TARGET_TEXTURE: return e.params.texture;
    case skan::MOD_TARGET_PITCH: return e.params.pitch;
    default: return e.params.density;
  }
}

void TestRouting(const Buffer& noise) {
  std::printf("routing: a target moves only when something is routed to it\n");
  const skan::SampleView view = noise.View(1);
  Engine plain(0);
  plain.NoteOn(60.0f, 1.0f, false);
  std::vector<float> reference;
  Run(&plain, view, 60, &reference);

  for (const Route& route : kRoutes) {
    for (int target = 0; target < skan::kNumModTargets; ++target) {
      Engine e(0);
      route.apply(&e, target, 0.4f);
      e.NoteOn(60.0f, 1.0f, false);
      std::vector<float> left;
      float l[kMaxBlockSize], r[kMaxBlockSize];
      bool moved = false, others_still = true;
      for (int k = 0; k < 60; ++k) {
        e.Render(view, l, r, kMaxBlockSize);
        left.insert(left.end(), l, l + kMaxBlockSize);
        for (int t = 0; t < skan::kNumModTargets; ++t) {
          if (t == target) {
            moved = moved || (e.modulation(t) != 0.0f && e.modulated(t) != KnobValue(e, t));
          } else if (e.modulation(t) != 0.0f || e.modulated(t) != KnobValue(e, t)) {
            others_still = false;
          }
        }
      }
      double diff = 0.0;
      for (size_t i = 0; i < left.size(); ++i) {
        diff += std::fabs(static_cast<double>(left[i]) - reference[i]);
      }
      CHECK(moved, "%s -> %s: the target did not move", route.name, kTargetNames[target]);
      CHECK(others_still, "%s -> %s: another target moved", route.name, kTargetNames[target]);
      CHECK(diff > 0.01, "%s -> %s: the audio did not change", route.name, kTargetNames[target]);
    }
  }
  std::printf("  4 sources x 5 targets: the routed target moves, the other four keep their "
              "knob value exactly, the audio changes\n");

  // Destination Off, and destinations that do not exist.
  for (int destination : {0, 6, 9999, -1, -9999}) {
    Engine e(0);
    SetLfo(&e, 0, 3.0f, skan::LFO_SHAPE_SQUARE, destination, 1.0f);
    SetLfo(&e, 1, 7.0f, skan::LFO_SHAPE_SAW, destination, -1.0f);
    e.NoteOn(60.0f, 1.0f, false);
    bool still = true;
    for (int k = 0; k < 40; ++k) {
      Step(&e);
      for (int t = 0; t < skan::kNumModTargets; ++t) {
        still = still && e.modulation(t) == 0.0f && e.modulated(t) == KnobValue(e, t);
      }
    }
    CHECK(still, "destination %d must modulate nothing", destination);
  }
}

void TestDepthSign() {
  std::printf("depth: sign and size, per target\n");
  // A square LFO is +1 for the first half cycle.
  struct Case { int target; float depth; double expect; double tolerance; };
  const Case cases[] = {
      {skan::MOD_TARGET_POSITION, 0.3f, 0.55, 1e-6},
      {skan::MOD_TARGET_POSITION, -0.2f, 0.05, 1e-6},
      {skan::MOD_TARGET_TEXTURE, 0.2f, 0.86, 1e-6},
      {skan::MOD_TARGET_TEXTURE, -0.5f, 0.16, 1e-6},
      {skan::MOD_TARGET_PITCH, 0.5f, 12.0, 1e-5},    // +/- 24 st at full depth
      {skan::MOD_TARGET_PITCH, -0.25f, -6.0, 1e-5},
      {skan::MOD_TARGET_PITCH, 1.0f, 24.0, 1e-5},
      {skan::MOD_TARGET_SIZE, 0.3f, ExpectExponentialKnob(0.15, 0.3, 0.008, 4.0), 0.004},
      {skan::MOD_TARGET_SIZE, -0.05f, ExpectExponentialKnob(0.15, -0.05, 0.008, 4.0), 0.002},
      {skan::MOD_TARGET_DENSITY, 0.25f, ExpectExponentialKnob(16.0, 0.25, 0.25, 120.0), 0.2},
      {skan::MOD_TARGET_DENSITY, -0.1f, ExpectExponentialKnob(16.0, -0.1, 0.25, 120.0), 0.05},
  };
  for (const Case& c : cases) {
    Engine e(0);
    SetLfo(&e, 0, 1.0f, skan::LFO_SHAPE_SQUARE, c.target + 1, c.depth);
    e.NoteOn(60.0f, 1.0f, false);
    Step(&e);
    const double got = e.modulated(c.target);
    std::printf("  %-8s knob %-6g depth %+5.2f -> %.5g (expect %.5g)\n", kTargetNames[c.target],
                KnobValue(e, c.target), c.depth, got, c.expect);
    CHECK(std::fabs(got - c.expect) <= c.tolerance, "%s depth %+g: got %g, expected %g",
          kTargetNames[c.target], c.depth, got, c.expect);
    const bool up = got > KnobValue(e, c.target);
    CHECK(up == (c.depth > 0.0f), "%s depth %+g moved the wrong way", kTargetNames[c.target],
          c.depth);
  }

  // The same thing heard: an envelope holding Pitch up or down an octave.
  for (float depth : {0.5f, -0.5f}) {
    Engine e(0);
    e.params.position = 0.5f;
    e.params.position_random = 0.0f;
    e.params.jitter = 0.0f;
    e.params.size = 0.08f;
    e.params.density = 10.0f;
    e.params.texture = 0.0f;
    e.params.attack = 0.001f;
    e.params.env[0].attack = 0.002f;
    e.params.env[0].sustain = 1.0f;
    e.params.env[0].depth[skan::MOD_TARGET_PITCH] = depth;
    e.NoteOn(60.0f, 1.0f, false);
    const skan::SampleView tone = skan::SampleView::Make(
        skan::kFallbackTone, skan::kFallbackToneFrames, 1, 44100, 60, kSampleRate);
    std::vector<float> left;
    Run(&e, tone, 16, &left);
    left.erase(left.begin(), left.begin() + 256);
    const double expect = 261.63 * std::pow(2.0, depth * 24.0 / 12.0);
    const double f = EstimateFrequency(left, expect * 0.6, expect * 1.7);
    const double cents = 1200.0 * std::log2(f / expect);
    std::printf("  Env 1 -> Pitch %+.1f st: measured %.1f Hz (expect %.1f, %+.0f cents)\n",
                depth * 24.0, f, expect, cents);
    CHECK(std::fabs(cents) < 35.0, "pitch envelope depth %+g is off by %.0f cents", depth, cents);
  }
}

void TestSumClamp() {
  std::printf("the sum of all sources is clamped to the knob's range\n");
  const float lo[skan::kNumModTargets] = {0.0f, 0.008f, 0.0f, -24.0f, 0.25f};
  const float hi[skan::kNumModTargets] = {1.0f, 4.0f, 1.0f, 24.0f, 120.0f};
  for (int target = 0; target < skan::kNumModTargets; ++target) {
    for (float sign : {1.0f, -1.0f}) {
      Engine e(0);
      // Both LFOs (square, +1) and both envelopes, all at full depth.
      SetLfo(&e, 0, 1.0f, skan::LFO_SHAPE_SQUARE, target + 1, sign);
      SetLfo(&e, 1, 1.0f, skan::LFO_SHAPE_SQUARE, target + 1, sign);
      for (int i = 0; i < 2; ++i) {
        e.params.env[i].attack = 0.002f;
        e.params.env[i].sustain = 1.0f;
        e.params.env[i].depth[target] = sign;
      }
      e.NoteOn(60.0f, 1.0f, false);
      Step(&e);
      const float want = sign > 0.0f ? hi[target] : lo[target];
      CHECK(e.modulation(target) == 4.0f * sign, "%s: the sum should be %+g, got %g",
            kTargetNames[target], 4.0f * sign, e.modulation(target));
      CHECK(std::fabs(e.modulated(target) - want) <= 1e-4f * std::fabs(want),
            "%s with a sum of %+g must clamp to %g, got %g", kTargetNames[target], 4.0f * sign,
            want, e.modulated(target));
      BlockStats st = Run(&e, kNone, 60);
      CHECK(st.finite && st.peak < 1.0, "%s clamped: output not finite or above 1",
            kTargetNames[target]);
    }
  }
  std::printf("  5 targets x 2 directions with a sum of +/-4: each stops exactly at the end of "
              "its range\n");

  // Opposite sources cancel: the target sits on its knob value.
  Engine e(0);
  SetLfo(&e, 0, 1.0f, skan::LFO_SHAPE_SQUARE, skan::MOD_TARGET_PITCH + 1, 0.75f);
  SetLfo(&e, 1, 1.0f, skan::LFO_SHAPE_SQUARE, skan::MOD_TARGET_PITCH + 1, -0.75f);
  e.params.pitch = 5.0f;
  e.NoteOn(60.0f, 1.0f, false);
  Step(&e);
  CHECK(e.modulated(skan::MOD_TARGET_PITCH) == 5.0f, "+0.75 and -0.75 must cancel, got %f",
        e.modulated(skan::MOD_TARGET_PITCH));

  // The clamp is on the sum, not on each source: +1 and -0.5 on a knob at
  // 0.8 gives 0.8 + 0.5 = 1.0 (clamped), not (0.8 + 1 -> 1.0) - 0.5 = 0.5.
  Engine order(0);
  order.params.position = 0.8f;
  SetLfo(&order, 0, 1.0f, skan::LFO_SHAPE_SQUARE, skan::MOD_TARGET_POSITION + 1, 1.0f);
  SetLfo(&order, 1, 1.0f, skan::LFO_SHAPE_SQUARE, skan::MOD_TARGET_POSITION + 1, -0.5f);
  order.NoteOn(60.0f, 1.0f, false);
  Step(&order);
  CHECK(order.modulated(skan::MOD_TARGET_POSITION) == 1.0f,
        "sources are summed first and clamped once, got %f",
        order.modulated(skan::MOD_TARGET_POSITION));
}

// Adding 0.5 rounds the float immediately below the switch threshold to 1.
void TestParamBoundaries() {
  Engine e(0);
  auto set = [&](skan::SkanParamId id, float value) {
    skan::ApplyParam(e.params, skan::kSpecs[static_cast<int>(id)], value);
  };
  using Id = skan::SkanParamId;
  for (float value : {std::nextafter(0.5f, 0.0f), 0.5f}) {
    set(Id::kTrigger, value);
    set(Id::kDirection, value);
    set(Id::kLfo1Sync, value);
    set(Id::kLfo2Retrigger, value);
    const int expected = value >= 0.5f;
    CHECK(e.params.trigger_mode == expected && e.params.direction == expected &&
          e.params.lfo[0].sync == expected && e.params.lfo[1].retrigger == expected,
          "switch threshold changed at %.9g", value);
  }
  for (float value : {-48.0f, 48.0f}) {
    set(Id::kPitch, value);
    CHECK(e.params.pitch == value / 2, "host pitch must stop at +/-24 semitones");
  }
}

}  // namespace
