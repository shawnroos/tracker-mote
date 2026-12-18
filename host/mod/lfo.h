// lfo — Mote modulation tests. MIT License (see LICENSE).
#pragma once

#include "fixtures.h"

namespace {

// ---------------------------------------------------------------------------
void TestLfoShapes() {
  std::printf("LFO shapes: each follows its waveform, in -1..1\n");
  const double rate = 2.0;
  const double increment = rate * kBlockSeconds;
  const char* names[] = {"Sine", "Triangle", "Saw", "Square", "S&H", "Smooth Random"};
  for (int shape = 0; shape < mote::kNumLfoShapes; ++shape) {
    Engine e(0);
    SetLfo(&e, 0, static_cast<float>(rate), shape, mote::MOD_TARGET_POSITION + 1, 1.0f);
    e.params.position = 0.0f;
    e.NoteOn(60.0f, 1.0f, false);
    double worst = 0.0, lo = 1.0, hi = -1.0, biggest_step = 0.0;
    int changes = 0, changes_off_boundary = 0;
    std::vector<float> seen;
    float previous = 0.0f;
    float previous_phase = 0.0f;
    const int blocks = static_cast<int>(3.0 / kBlockSeconds);  // 6 cycles
    for (int k = 0; k < blocks; ++k) {
      const float phase_before = e.lfo_phase(0);
      Step(&e);
      const double v = e.lfo_value(0);
      const double phase = Frac(k * increment);
      lo = std::min(lo, v);
      hi = std::max(hi, v);
      CHECK(v >= -1.0 && v <= 1.0, "%s: value %f outside -1..1", names[shape], v);
      CHECK(e.modulation(mote::MOD_TARGET_POSITION) == static_cast<float>(v),
            "%s: modulation must be value x depth", names[shape]);
      double expect = v;
      bool compare = EdgeDistance(phase) > 0.01;
      switch (shape) {
        case mote::LFO_SHAPE_SINE:
          expect = std::sin(2.0 * kPi * phase);
          compare = true;
          break;
        case mote::LFO_SHAPE_TRIANGLE:
          expect = phase < 0.25 ? 4.0 * phase : (phase < 0.75 ? 2.0 - 4.0 * phase : 4.0 * phase - 4.0);
          compare = true;
          break;
        case mote::LFO_SHAPE_SAW:
          expect = 2.0 * phase - 1.0;
          break;
        case mote::LFO_SHAPE_SQUARE:
          expect = phase < 0.5 ? 1.0 : -1.0;
          break;
        default:
          compare = false;
          break;
      }
      if (compare) {
        worst = std::max(worst, std::fabs(v - expect));
      }
      if (k > 0) {
        biggest_step = std::max(biggest_step, std::fabs(v - previous));
        if (v != previous) {
          ++changes;
          // The value shown for this block was taken at phase_before; a new
          // cycle shows as the phase having wrapped since the last block.
          if (!(phase_before < previous_phase)) {
            ++changes_off_boundary;
          }
        }
      }
      if (std::find(seen.begin(), seen.end(), static_cast<float>(v)) == seen.end()) {
        seen.push_back(static_cast<float>(v));
      }
      previous = static_cast<float>(v);
      previous_phase = phase_before;
    }
    std::printf("  %-14s range %+.3f..%+.3f, worst error against the waveform %.4f, "
                "largest step %.3f, %zu distinct values\n",
                names[shape], lo, hi, worst, biggest_step, seen.size());
    switch (shape) {
      case mote::LFO_SHAPE_SINE:
      case mote::LFO_SHAPE_TRIANGLE:
      case mote::LFO_SHAPE_SAW:
        CHECK(worst < 0.01, "%s is off its waveform by %f", names[shape], worst);
        CHECK(lo < -0.97 && hi > 0.97, "%s must swing the full range", names[shape]);
        break;
      case mote::LFO_SHAPE_SQUARE:
        CHECK(worst == 0.0, "Square must be exactly +1 / -1");
        CHECK(seen.size() == 2, "Square has two levels, saw %zu", seen.size());
        break;
      case mote::LFO_SHAPE_SAMPLE_HOLD:
        CHECK(changes >= 4 && changes <= 6, "S&H must step once per cycle (%d steps in 6 cycles)",
              changes);
        CHECK(changes_off_boundary == 0, "S&H changed %d times inside a cycle",
              changes_off_boundary);
        CHECK(hi - lo > 0.3, "S&H values must vary (%f..%f)", lo, hi);
        break;
      case mote::LFO_SHAPE_SMOOTH_RANDOM:
        CHECK(biggest_step < 0.02, "Smooth Random must not jump (step %f)", biggest_step);
        CHECK(seen.size() > 200, "Smooth Random must keep moving (%zu values)", seen.size());
        CHECK(hi - lo > 0.3, "Smooth Random values must vary (%f..%f)", lo, hi);
        break;
    }
  }
  // Voices are decorrelated: two voices' random LFOs differ.
  Engine a(0), b(1);
  SetLfo(&a, 0, 5.0f, mote::LFO_SHAPE_SAMPLE_HOLD, 1, 1.0f);
  SetLfo(&b, 0, 5.0f, mote::LFO_SHAPE_SAMPLE_HOLD, 1, 1.0f);
  a.NoteOn(60.0f, 1.0f, false);
  b.NoteOn(60.0f, 1.0f, false);
  Step(&a);
  Step(&b);
  CHECK(a.lfo_value(0) != b.lfo_value(0), "two voices must draw different random values");
}

// Cycles of a sine LFO over `seconds`, counted from its rising zero crossings.
int CountCycles(float rate, bool sync, float tempo, double seconds) {
  Engine e(0);
  SetLfo(&e, 0, rate, mote::LFO_SHAPE_SINE, mote::MOD_TARGET_TEXTURE + 1, 0.1f, true, sync);
  e.NoteOn(60.0f, 1.0f, false);
  int cycles = 0;
  float previous = 0.0f;
  const int blocks = static_cast<int>(seconds / kBlockSeconds);
  for (int k = 0; k < blocks; ++k) {
    Step(&e, tempo);
    const float v = e.lfo_value(0);
    if (k > 0 && previous < 0.0f && v >= 0.0f) {
      ++cycles;
    }
    previous = v;
  }
  return cycles;
}

void TestLfoRates() {
  std::printf("LFO rate in Hz (Sync off)\n");
  struct Case { float rate; double seconds; int expect; };
  const Case cases[] = {{0.5f, 8.2, 4}, {1.0f, 8.2, 8}, {5.0f, 4.1, 20}, {20.0f, 2.02, 40},
                        {40.0f, 2.01, 80}, {1000.0f, 2.01, 80}};
  for (const Case& c : cases) {
    const int cycles = CountCycles(c.rate, false, 120.0f, c.seconds);
    std::printf("  rate %7.2f Hz for %.2f s: %d cycles (expect %d)\n", c.rate, c.seconds, cycles,
                c.expect);
    CHECK(cycles == c.expect, "rate %g Hz gave %d cycles in %g s, expected %d", c.rate, cycles,
          c.seconds, c.expect);
  }
  // The slow end: 0.02 Hz is a quarter of a cycle after 12.5 s. Below the
  // range clamps to it.
  for (float rate : {0.02f, 0.0f, -3.0f}) {
    Engine e(0);
    SetLfo(&e, 0, rate, mote::LFO_SHAPE_SINE, 1, 0.1f);
    e.NoteOn(60.0f, 1.0f, false);
    const int blocks = static_cast<int>(12.5 / kBlockSeconds);
    for (int k = 0; k < blocks; ++k) {
      Step(&e);
    }
    CHECK(std::fabs(e.lfo_phase(0) - 0.25f) < 0.002f, "rate %g: phase %f after 12.5 s, expected 0.25",
          rate, e.lfo_phase(0));
  }
  // Tempo must not matter with Sync off.
  CHECK(CountCycles(5.0f, false, 60.0f, 4.1) == 20 && CountCycles(5.0f, false, 240.0f, 4.1) == 20,
        "with Sync off the tempo must not change the rate");
}

void TestLfoTempoSync() {
  std::printf("LFO tempo sync: note divisions at two tempos\n");
  struct Case { float rate; const char* division; double beats; };
  // The Rate knob runs 0.02..40 Hz on a logarithmic scale; the 17 divisions
  // are spread evenly along it. Rate 1 Hz (the default) is a quarter note.
  const auto knob = [](int division) {
    return 0.02f * std::pow(2000.0f, division / 16.0f);
  };
  const Case cases[] = {{1.0f, "1/4", 1.0}, {40.0f, "1/32", 0.125}, {knob(3), "1 bar", 4.0},
                        {knob(11), "1/8", 0.5}, {knob(10), "1/4T", 2.0 / 3.0}};
  for (const Case& c : cases) {
    CHECK(std::string_view(mote::kLfoDivisionNames[mote::LfoDivisionIndex(c.rate)]) == c.division,
          "rate %g should select %s, selects %s", c.rate, c.division,
          mote::kLfoDivisionNames[mote::LfoDivisionIndex(c.rate)]);
    for (float tempo : {120.0f, 90.0f}) {
      const double hz = tempo / 60.0 / c.beats;
      const double seconds = 12.0 / hz + 0.02;  // 12 cycles and a little
      const int cycles = CountCycles(c.rate, true, tempo, seconds);
      std::printf("  %-6s at %3.0f BPM: %.3f Hz expected, %d cycles in %.2f s (expect 12)\n",
                  c.division, tempo, hz, cycles, seconds);
      CHECK(cycles == 12, "%s at %g BPM gave %d cycles in %g s, expected 12", c.division, tempo,
            cycles, seconds);
    }
  }
  // The slowest division: 8 bars = 32 beats. At 120 BPM that is 16 s, at
  // 240 BPM 8 s.
  for (float tempo : {120.0f, 240.0f}) {
    Engine e(0);
    SetLfo(&e, 0, 0.02f, mote::LFO_SHAPE_SINE, 1, 0.1f, true, true);
    e.NoteOn(60.0f, 1.0f, false);
    const int blocks = static_cast<int>(4.0 / kBlockSeconds);
    for (int k = 0; k < blocks; ++k) {
      Step(&e, tempo);
    }
    const double expect = 4.0 / (32.0 * 60.0 / tempo);
    CHECK(std::fabs(e.lfo_phase(0) - expect) < 0.002, "8 bars at %g BPM: phase %f after 4 s, "
          "expected %f", tempo, e.lfo_phase(0), expect);
  }
  // Every division is reachable, in order, as the Rate knob travels.
  int last = -1;
  bool monotonic = true;
  std::vector<bool> reached(mote::kNumLfoDivisions, false);
  for (int i = 0; i <= 2000; ++i) {
    const float rate = 0.02f * std::pow(2000.0f, i / 2000.0f);
    const int index = mote::LfoDivisionIndex(rate);
    monotonic = monotonic && index >= last;
    last = index;
    reached[static_cast<size_t>(index)] = true;
  }
  CHECK(monotonic, "a higher Rate must never select a slower division");
  CHECK(std::count(reached.begin(), reached.end(), true) == mote::kNumLfoDivisions,
        "every division must be reachable");
  for (int i = 1; i < mote::kNumLfoDivisions; ++i) {
    CHECK(mote::kLfoDivisionBeats[i] < mote::kLfoDivisionBeats[i - 1],
          "the division table must run from slow to fast");
  }
  // A broken tempo falls back to something sane instead of stopping.
  for (float tempo : {std::numeric_limits<float>::quiet_NaN(),
                      std::numeric_limits<float>::infinity(), 0.0f, -120.0f, 1.0e9f}) {
    mote::LfoParams p;
    p.sync = true;
    const float hz = mote::LfoFrequency(p, tempo);
    CHECK(std::isfinite(hz) && hz >= 0.333f && hz <= 6.667f,
          "tempo %g gave %g Hz for a quarter note", tempo, hz);
  }
  mote::LfoParams p;
  p.sync = true;
  CHECK(mote::LfoFrequency(p, std::numeric_limits<float>::quiet_NaN()) == 2.0f,
        "a NaN tempo must fall back to 120 BPM");
}

void TestRetriggerAndFreeRun() {
  std::printf("Retrigger on note vs free-running, including through silence\n");
  const float rate = 1.0f;
  const float inc = static_cast<float>(rate * kBlockSeconds);

  // On note: every (non-legato) note-on restarts the cycle.
  {
    Engine e(0);
    SetLfo(&e, 0, rate, mote::LFO_SHAPE_SINE, 1, 0.5f, true);
    e.NoteOn(60.0f, 1.0f, false);
    for (int k = 0; k < 100; ++k) {
      Step(&e);
    }
    CHECK(std::fabs(e.lfo_phase(0) - 100 * inc) < 1e-4f, "phase after 100 blocks is %f",
          e.lfo_phase(0));
    e.NoteOn(64.0f, 1.0f, false);
    Step(&e);
    CHECK(e.lfo_value(0) == 0.0f, "Retrigger on: a new note starts at phase 0 (value %f)",
          e.lfo_value(0));
    CHECK(std::fabs(e.lfo_phase(0) - inc) < 1e-6f, "phase one block after the retrigger is %f",
          e.lfo_phase(0));
    // A legato step does not restart it.
    for (int k = 0; k < 50; ++k) {
      Step(&e);
    }
    const float before = e.lfo_phase(0);
    e.NoteOn(67.0f, 1.0f, true);
    Step(&e);
    CHECK(std::fabs(e.lfo_phase(0) - (before + inc)) < 1e-6f,
          "a legato note must not restart the LFO");
  }

  // Free-running: notes do not touch the phase.
  {
    Engine e(0);
    SetLfo(&e, 0, rate, mote::LFO_SHAPE_SINE, 1, 0.5f, false);
    e.NoteOn(60.0f, 1.0f, false);
    for (int k = 0; k < 100; ++k) {
      Step(&e);
    }
    const float before = e.lfo_phase(0);
    e.NoteOn(64.0f, 1.0f, false);
    Step(&e);
    CHECK(std::fabs(e.lfo_phase(0) - (before + inc)) < 1e-6f,
          "Free run: a new note must not restart the LFO (phase %f -> %f)", before,
          e.lfo_phase(0));
    CHECK(e.lfo_value(0) != 0.0f, "Free run: the first block of the note is mid-cycle");
    e.Reset();
    CHECK(e.lfo_phase(0) == before + inc || std::fabs(e.lfo_phase(0) - (before + inc)) < 1e-6f,
          "Reset() must keep a free-running LFO's phase");
  }

  // Free-running through silence: TickIdle() (the firmware's call for an
  // idle voice when Voice Sleep is off) advances the phase.
  {
    Engine e(0);
    SetLfo(&e, 0, rate, mote::LFO_SHAPE_SINE, mote::MOD_TARGET_POSITION + 1, 0.5f, false);
    e.params.position = 0.5f;
    CHECK(!e.active() && e.lfo_phase(0) == 0.0f, "fresh engine: idle, phase 0");
    for (int k = 0; k < 86; ++k) {  // 0.2496 s: a quarter cycle at 1 Hz
      e.TickIdle(kMaxBlockSize);
    }
    CHECK(std::fabs(e.lfo_phase(0) - 86 * inc) < 1e-4f,
          "TickIdle must advance a free-running LFO (phase %f, expected %f)", e.lfo_phase(0),
          86 * inc);
    e.NoteOn(60.0f, 1.0f, false);
    Step(&e);
    std::printf("  free-running LFO after 0.25 s of silence: phase %.4f, first block of the "
                "note sees value %+.4f, Position %.4f\n", 86 * inc, e.lfo_value(0),
                e.modulated(mote::MOD_TARGET_POSITION));
    CHECK(e.lfo_value(0) > 0.99f, "after a quarter cycle of silence the sine is at its peak (%f)",
          e.lfo_value(0));
    CHECK(std::fabs(e.modulated(mote::MOD_TARGET_POSITION) - 1.0f) < 0.01f,
          "the note starts at the modulated position (%f)",
          e.modulated(mote::MOD_TARGET_POSITION));

    // Render() on an idle engine does the same as TickIdle().
    Engine f(0);
    SetLfo(&f, 0, rate, mote::LFO_SHAPE_SINE, 1, 0.5f, false);
    for (int k = 0; k < 86; ++k) {
      Step(&f);
    }
    CHECK(std::fabs(f.lfo_phase(0) - 86 * inc) < 1e-4f,
          "rendering an idle voice must advance a free-running LFO too (phase %f)",
          f.lfo_phase(0));

    // Tempo-synced and idle: follows the tempo it is ticked with.
    Engine g(0);
    SetLfo(&g, 0, 1.0f, mote::LFO_SHAPE_SINE, 1, 0.5f, false, true);  // 1/4 note
    for (int k = 0; k < 86; ++k) {
      g.TickIdle(kMaxBlockSize, 60.0f);  // 1 Hz
    }
    CHECK(std::fabs(g.lfo_phase(0) - 86 * inc) < 1e-4f,
          "a synced free-running LFO ticks at the host tempo while idle (phase %f)",
          g.lfo_phase(0));

    // A retriggered LFO starts from 0 whatever happened during the silence.
    Engine h(0);
    SetLfo(&h, 0, rate, mote::LFO_SHAPE_SINE, 1, 0.5f, true);
    for (int k = 0; k < 86; ++k) {
      h.TickIdle(kMaxBlockSize);
    }
    h.NoteOn(60.0f, 1.0f, false);
    Step(&h);
    CHECK(h.lfo_value(0) == 0.0f, "Retrigger on: the note starts at phase 0 after silence");
  }
}

}  // namespace
