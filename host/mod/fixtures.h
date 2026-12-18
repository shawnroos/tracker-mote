// fixtures — Mote modulation tests. MIT License (see LICENSE).
#pragma once

#include "../test_util.h"

namespace {

const char* kTargetNames[] = {"Position", "Size", "Texture", "Pitch", "Density"};

using mote::Engine;
using mote::kMaxBlockSize;
using mote::kSampleRate;

constexpr double kBlockSeconds = kMaxBlockSize / 44100.0;
constexpr double kPi = 3.14159265358979323846;

const mote::SampleView kNone;  // empty slot: the built-in tone

void Step(Engine* e, float tempo = mote::kDefaultTempo) {
  float l[kMaxBlockSize], r[kMaxBlockSize];
  e->Render(kNone, l, r, kMaxBlockSize, tempo);
}

double Frac(double x) { return x - std::floor(x); }

// Distance from a phase to the nearest cycle or half-cycle boundary.
double EdgeDistance(double phase) {
  const double half = Frac(phase * 2.0);
  return std::min(half, 1.0 - half) * 0.5;
}

void SetLfo(Engine* e, int index, float rate, int shape, int destination, float depth,
            bool retrigger = true, bool sync = false) {
  mote::LfoParams& p = e->params.lfo[index];
  p.rate = rate;
  p.shape = shape;
  p.destination = destination;
  p.depth = depth;
  p.retrigger = retrigger;
  p.sync = sync;
}

// The knob-travel law of the firmware's exponential edit curve.
double ExpectExponentialKnob(double value, double modulation, double lo, double hi) {
  const double linear = (value - lo) / (hi - lo);
  double travel = std::log10(9.0 * linear + 1.0) + modulation;
  travel = std::min(1.0, std::max(0.0, travel));
  return lo + (std::pow(10.0, travel) - 1.0) / 9.0 * (hi - lo);
}

}  // namespace
