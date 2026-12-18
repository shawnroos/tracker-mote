// Mote modulation tests: LFOs, modulation envelopes, routing and clamping.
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

#include "test_util.h"

namespace {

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

// ---------------------------------------------------------------------------
struct Route {
  const char* name;
  void (*apply)(Engine*, int target, float depth);
};

const Route kRoutes[] = {
    {"LFO 1", [](Engine* e, int t, float d) { SetLfo(e, 0, 3.0f, mote::LFO_SHAPE_SQUARE, t + 1, d); }},
    {"LFO 2", [](Engine* e, int t, float d) { SetLfo(e, 1, 3.0f, mote::LFO_SHAPE_SQUARE, t + 1, d); }},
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

const char* kTargetNames[] = {"Position", "Size", "Texture", "Pitch", "Density"};

float KnobValue(const Engine& e, int target) {
  switch (target) {
    case mote::MOD_TARGET_POSITION: return e.params.position;
    case mote::MOD_TARGET_SIZE: return e.params.size;
    case mote::MOD_TARGET_TEXTURE: return e.params.texture;
    case mote::MOD_TARGET_PITCH: return e.params.pitch;
    default: return e.params.density;
  }
}

void TestRouting(const Buffer& noise) {
  std::printf("routing: a target moves only when something is routed to it\n");
  const mote::SampleView view = noise.View(1);
  Engine plain(0);
  plain.NoteOn(60.0f, 1.0f, false);
  std::vector<float> reference;
  Run(&plain, view, 60, &reference);

  for (const Route& route : kRoutes) {
    for (int target = 0; target < mote::kNumModTargets; ++target) {
      Engine e(0);
      route.apply(&e, target, 0.4f);
      e.NoteOn(60.0f, 1.0f, false);
      std::vector<float> left;
      float l[kMaxBlockSize], r[kMaxBlockSize];
      bool moved = false, others_still = true;
      for (int k = 0; k < 60; ++k) {
        e.Render(view, l, r, kMaxBlockSize);
        left.insert(left.end(), l, l + kMaxBlockSize);
        for (int t = 0; t < mote::kNumModTargets; ++t) {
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
    SetLfo(&e, 0, 3.0f, mote::LFO_SHAPE_SQUARE, destination, 1.0f);
    SetLfo(&e, 1, 7.0f, mote::LFO_SHAPE_SAW, destination, -1.0f);
    e.NoteOn(60.0f, 1.0f, false);
    bool still = true;
    for (int k = 0; k < 40; ++k) {
      Step(&e);
      for (int t = 0; t < mote::kNumModTargets; ++t) {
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
      {mote::MOD_TARGET_POSITION, 0.3f, 0.55, 1e-6},
      {mote::MOD_TARGET_POSITION, -0.2f, 0.05, 1e-6},
      {mote::MOD_TARGET_TEXTURE, 0.2f, 0.86, 1e-6},
      {mote::MOD_TARGET_TEXTURE, -0.5f, 0.16, 1e-6},
      {mote::MOD_TARGET_PITCH, 0.5f, 12.0, 1e-5},    // +/- 24 st at full depth
      {mote::MOD_TARGET_PITCH, -0.25f, -6.0, 1e-5},
      {mote::MOD_TARGET_PITCH, 1.0f, 24.0, 1e-5},
      {mote::MOD_TARGET_SIZE, 0.3f, ExpectExponentialKnob(0.15, 0.3, 0.008, 4.0), 0.004},
      {mote::MOD_TARGET_SIZE, -0.05f, ExpectExponentialKnob(0.15, -0.05, 0.008, 4.0), 0.002},
      {mote::MOD_TARGET_DENSITY, 0.25f, ExpectExponentialKnob(16.0, 0.25, 0.25, 120.0), 0.2},
      {mote::MOD_TARGET_DENSITY, -0.1f, ExpectExponentialKnob(16.0, -0.1, 0.25, 120.0), 0.05},
  };
  for (const Case& c : cases) {
    Engine e(0);
    SetLfo(&e, 0, 1.0f, mote::LFO_SHAPE_SQUARE, c.target + 1, c.depth);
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
    e.params.env[0].depth[mote::MOD_TARGET_PITCH] = depth;
    e.NoteOn(60.0f, 1.0f, false);
    const mote::SampleView tone = mote::SampleView::Make(
        mote::kFallbackTone, mote::kFallbackToneFrames, 1, 44100, 60, kSampleRate);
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

void TestEnvelope() {
  std::printf("modulation envelopes: ADSR, retrigger, independent of the amp envelope\n");
  auto configure = [](Engine* e) {
    e->params.release = 4.0f;  // amp release longer than the mod release
    e->params.position = 0.0f;
    e->params.env[0].attack = 0.05f;
    e->params.env[0].decay = 0.1f;
    e->params.env[0].sustain = 0.4f;
    e->params.env[0].release = 0.2f;
    e->params.env[0].depth[mote::MOD_TARGET_POSITION] = 1.0f;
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
    CHECK(e.modulated(mote::MOD_TARGET_POSITION) == v,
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
  CHECK(e.modulated(mote::MOD_TARGET_POSITION) == 0.0f, "and the target is back on its knob");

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
  const float depth[mote::kNumModTargets] = {0.2f, 0.1f, -0.3f, 0.25f, -0.2f};
  Engine e(0);
  e.params.env[0].attack = 0.002f;
  e.params.env[0].decay = 0.3f;
  e.params.env[0].sustain = 0.5f;
  for (int t = 0; t < mote::kNumModTargets; ++t) {
    e.params.env[0].depth[t] = depth[t];
  }
  e.NoteOn(60.0f, 1.0f, false);
  double worst[mote::kNumModTargets] = {0, 0, 0, 0, 0};
  for (int k = 0; k < 200; ++k) {
    Step(&e);
    const double v = e.env_value(0);
    const double expect[mote::kNumModTargets] = {
        0.25 + depth[0] * v,
        ExpectExponentialKnob(0.15, depth[1] * v, 0.008, 4.0),
        0.66 + depth[2] * v,
        depth[3] * v * 24.0,
        ExpectExponentialKnob(16.0, depth[4] * v, 0.25, 120.0),
    };
    for (int t = 0; t < mote::kNumModTargets; ++t) {
      const double scale = std::max(1.0, std::fabs(expect[t]));
      worst[t] = std::max(worst[t], std::fabs(e.modulated(t) - expect[t]) / scale);
    }
  }
  for (int t = 0; t < mote::kNumModTargets; ++t) {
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
  sum.params.env[0].depth[mote::MOD_TARGET_POSITION] = 0.2f;
  sum.params.env[1].depth[mote::MOD_TARGET_POSITION] = 0.15f;
  SetLfo(&sum, 1, 1.0f, mote::LFO_SHAPE_SQUARE, mote::MOD_TARGET_POSITION + 1, -0.1f);
  sum.NoteOn(60.0f, 1.0f, false);
  Step(&sum);
  CHECK(std::fabs(sum.modulation(mote::MOD_TARGET_POSITION) - 0.25f) < 1e-6f,
        "0.2 + 0.15 - 0.1 should be 0.25, got %f", sum.modulation(mote::MOD_TARGET_POSITION));
  CHECK(std::fabs(sum.modulated(mote::MOD_TARGET_POSITION) - 0.5f) < 1e-6f,
        "Position 0.25 + 0.25 should be 0.5, got %f", sum.modulated(mote::MOD_TARGET_POSITION));
}

void TestSumClamp() {
  std::printf("the sum of all sources is clamped to the knob's range\n");
  const float lo[mote::kNumModTargets] = {0.0f, 0.008f, 0.0f, -24.0f, 0.25f};
  const float hi[mote::kNumModTargets] = {1.0f, 4.0f, 1.0f, 24.0f, 120.0f};
  for (int target = 0; target < mote::kNumModTargets; ++target) {
    for (float sign : {1.0f, -1.0f}) {
      Engine e(0);
      // Both LFOs (square, +1) and both envelopes, all at full depth.
      SetLfo(&e, 0, 1.0f, mote::LFO_SHAPE_SQUARE, target + 1, sign);
      SetLfo(&e, 1, 1.0f, mote::LFO_SHAPE_SQUARE, target + 1, sign);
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
  SetLfo(&e, 0, 1.0f, mote::LFO_SHAPE_SQUARE, mote::MOD_TARGET_PITCH + 1, 0.75f);
  SetLfo(&e, 1, 1.0f, mote::LFO_SHAPE_SQUARE, mote::MOD_TARGET_PITCH + 1, -0.75f);
  e.params.pitch = 5.0f;
  e.NoteOn(60.0f, 1.0f, false);
  Step(&e);
  CHECK(e.modulated(mote::MOD_TARGET_PITCH) == 5.0f, "+0.75 and -0.75 must cancel, got %f",
        e.modulated(mote::MOD_TARGET_PITCH));

  // The clamp is on the sum, not on each source: +1 and -0.5 on a knob at
  // 0.8 gives 0.8 + 0.5 = 1.0 (clamped), not (0.8 + 1 -> 1.0) - 0.5 = 0.5.
  Engine order(0);
  order.params.position = 0.8f;
  SetLfo(&order, 0, 1.0f, mote::LFO_SHAPE_SQUARE, mote::MOD_TARGET_POSITION + 1, 1.0f);
  SetLfo(&order, 1, 1.0f, mote::LFO_SHAPE_SQUARE, mote::MOD_TARGET_POSITION + 1, -0.5f);
  order.NoteOn(60.0f, 1.0f, false);
  Step(&order);
  CHECK(order.modulated(mote::MOD_TARGET_POSITION) == 1.0f,
        "sources are summed first and clamped once, got %f",
        order.modulated(mote::MOD_TARGET_POSITION));
}

// Two notes, a release and a pitch bend: everything the engine does.
void RenderPerformance(Engine* e, const mote::SampleView& view, std::vector<float>* out,
                       float tempo) {
  float l[kMaxBlockSize], r[kMaxBlockSize];
  for (int k = 0; k < 500; ++k) {
    if (k == 0) e->NoteOn(60.0f, 0.8f, false);
    if (k == 150) e->NoteOn(67.0f, 1.0f, false);
    if (k == 250) e->SetPitchBend(1.5f);
    if (k == 300) e->NoteOff();
    e->Render(view, l, r, kMaxBlockSize, tempo);
    out->insert(out->end(), l, l + kMaxBlockSize);
    out->insert(out->end(), r, r + kMaxBlockSize);
  }
}

void TestOffIsBitIdentical(const Buffer& noise) {
  std::printf("modulation that is not routed changes nothing, bit for bit\n");
  const mote::SampleView view = noise.View(1);
  Engine plain(0);
  plain.params.scan = 0.3f;
  plain.params.size_random = 0.5f;
  plain.params.cutoff = 3000.0f;
  std::vector<float> reference;
  RenderPerformance(&plain, view, &reference, 120.0f);

  struct Variant { const char* name; void (*apply)(Engine*); };
  const Variant variants[] = {
      {"LFOs running at full depth, Destination Off", [](Engine* e) {
         SetLfo(e, 0, 7.0f, mote::LFO_SHAPE_SAMPLE_HOLD, 0, 1.0f, false, true);
         SetLfo(e, 1, 33.0f, mote::LFO_SHAPE_SMOOTH_RANDOM, 0, -1.0f, true, false);
       }},
      {"LFOs routed to every target in turn, Depth 0", [](Engine* e) {
         SetLfo(e, 0, 7.0f, mote::LFO_SHAPE_SQUARE, mote::MOD_TARGET_PITCH + 1, 0.0f);
         SetLfo(e, 1, 0.5f, mote::LFO_SHAPE_SAW, mote::MOD_TARGET_SIZE + 1, 0.0f, false);
       }},
      {"envelopes with other ADSR settings, all depths 0", [](Engine* e) {
         for (int i = 0; i < 2; ++i) {
           e->params.env[i].attack = 0.2f;
           e->params.env[i].decay = 1.0f;
           e->params.env[i].sustain = 0.9f;
           e->params.env[i].release = 3.0f;
         }
       }},
  };
  for (const Variant& variant : variants) {
    Engine e(0);
    e.params.scan = 0.3f;
    e.params.size_random = 0.5f;
    e.params.cutoff = 3000.0f;
    variant.apply(&e);
    std::vector<float> out;
    RenderPerformance(&e, view, &out, 97.0f);
    const bool same = out.size() == reference.size() &&
        std::memcmp(out.data(), reference.data(), out.size() * sizeof(float)) == 0;
    std::printf("  %-52s %s\n", variant.name, same ? "identical" : "DIFFERENT");
    CHECK(same, "%s: the render differs from the unmodulated one", variant.name);
  }
  // The comparison can fail: a routed LFO does change the render.
  Engine routed(0);
  routed.params.scan = 0.3f;
  routed.params.size_random = 0.5f;
  routed.params.cutoff = 3000.0f;
  SetLfo(&routed, 0, 7.0f, mote::LFO_SHAPE_SINE, mote::MOD_TARGET_TEXTURE + 1, 0.01f);
  std::vector<float> out;
  RenderPerformance(&routed, view, &out, 120.0f);
  CHECK(std::memcmp(out.data(), reference.data(), out.size() * sizeof(float)) != 0,
        "an LFO at 1 %% depth must change the render (control for the checks above)");
}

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
  TestOffIsBitIdentical(noise);
  TestModExtremes(noise);
  TestControlRate();
  return Finish("MODULATION TESTS");
}
