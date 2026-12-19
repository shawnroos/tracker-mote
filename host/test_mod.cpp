// SKAN modulation tests: LFOs, modulation envelopes, routing and clamping.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
//
// Build with -fsanitize=address,undefined (see `make test`).
//
// The engine works out modulation once per block. After Render() these
// accessors describe that block:
//   lfo_value(i)    LFO output at the start of the block, -1..1
//   env_value(i)    envelope output, 0..1
//   modulation(t)   summed modulation of target t before clamping
//   modulated(t)    the value the grain engine used
// Expected values below are computed here with <cmath>, independently of the
// engine's own approximations.

#include "mod/lfo.h"
#include "mod/envelopes.h"
#include "mod/routing.h"
#include "mod/compatibility.h"
#include "mod/stress.h"

int main() {
  Buffer noise = Buffer::Noise(48000, 11);
  TestLfoShapes();
  TestLfoRates();
  TestLfoTempoSync();
  TestRetriggerAndFreeRun();
  TestRouting(noise);
  TestDepthSign();
  TestEnvelope();
  TestEnvelopeMultiTarget();
  TestSumClamp();
  TestParamBoundaries();
  TestOffIsBitIdentical(noise);
  TestModExtremes(noise);
  TestControlRate();
  return Finish("MODULATION TESTS");
}
