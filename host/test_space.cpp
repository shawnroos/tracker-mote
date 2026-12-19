// Exercise the actual shared effect and routes, independently of the SDK.
#include "skan_engine.h"
#include "dsp/skan_reverb.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>

namespace {
using namespace skan;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); std::exit(1); } } while (0)
constexpr int N = 128;
using Block = std::array<float, N>;
constexpr double omega = 2 * 3.141592653589793 * 10 / 2048;

struct Measure {
  double energy = 0, stereo = 0, real = 0, imag = 0;
  int count = 0;
  void Add(const Block& l, const Block& r) {
    for (int i = 0; i < N; ++i, ++count) {
      CHECK(std::isfinite(l[i]) && std::isfinite(r[i]));
      CHECK(std::abs(l[i]) <= 1.00001f && std::abs(r[i]) <= 1.00001f);
      energy += l[i]*l[i] + r[i]*r[i];
      stereo += (l[i] - r[i]) * (l[i] - r[i]);
      real += l[i] * std::cos(2 * omega * count);
      imag += l[i] * std::sin(2 * omega * count);
    }
  }
  double Octave() const { return std::hypot(real, imag) / count; }
  double Rms() const { return std::sqrt(energy / (2 * count)); }
};

Measure Tone(float shimmer) {
  Reverb tank;
  Space controls{1, .85f, .7f, .7f, shimmer, 0};
  Measure result;
  for (int n = 0; n < 1024; ++n) {
    Block l, r;
    for (int i = 0; i < N; ++i) l[i] = r[i] = .05f * std::sin(omega * (n*N+i));
    tank.Process(l.data(), r.data(), N, controls);
    if (n >= 512) result.Add(l, r);
  }
  return result;
}

void TestTank() {
  Reverb tank;
  Space controls;
  Block l{}, r{};
  l[0] = .23f;
  r[0] = -.91f;
  const auto before = l, other = r;
  tank.Process(l.data(), r.data(), N, controls);
  CHECK(l == before && r == other);
  controls = {1, .86f, .8f, .8f, .7f, 0};
  Measure tail, early, late, silent;
  for (int n = 0; n < 700; ++n) {
    l.fill(0); r.fill(0);
    if (n == 2) l[0] = r[0] = 1;
    tank.Process(l.data(), r.data(), N, controls);
    if (n >= 100) tail.Add(l, r);
  }
  CHECK(tail.Rms() > .0001 && tail.stereo > tail.energy * .2);
  controls.freeze = 1;
  Reverb copy = tank;
  for (int n = 0; n < 8200; ++n) {
    l.fill(.73f); r.fill(.4f);
    Block a{}, b{};
    tank.Process(l.data(), r.data(), N, controls);
    copy.Process(a.data(), b.data(), N, controls);
    for (int i = 0; i < N; ++i) {
      CHECK(std::abs(a[i]-l[i]) < 1.e-6 && std::abs(b[i]-r[i]) < 1.e-6);
    }
    if (n >= 100 && n < 900) early.Add(l, r);
    if (n >= 7400) late.Add(l, r);
  }
  CHECK(early.Rms() > 1.e-6 && late.Rms() / early.Rms() > .95 && late.Rms() / early.Rms() < 1.05);
  controls.freeze = 0; controls.decay = 0;
  for (int n = 0; n < 2500; ++n) {
    l.fill(0); r.fill(0);
    tank.Process(l.data(), r.data(), N, controls);
    if (n >= 2300) silent.Add(l, r);
  }
  CHECK(silent.Rms() < late.Rms() * .001);
  copy.Reset();
  for (int n = 0; n < 160; ++n) {
    l.fill(0); r.fill(0);
    copy.Process(l.data(), r.data(), N, controls);
    CHECK(l == Block{} && r == Block{});
  }
  auto plain = Tone(0), shimmer = Tone(1);
  CHECK(shimmer.Octave() > .0001 && shimmer.Octave() > plain.Octave() * 8);
  std::printf("ok stereo impulse, dry bypass, reset; %zu bytes/part; octave amplitude %.7f -> %.7f; freeze RMS %.8f -> %.8f, thaw %.10f\n",
              sizeof(tank), plain.Octave(), shimmer.Octave(), early.Rms(), late.Rms(), silent.Rms());
}

void TestRoutes() {
  Router router;
  Params p;
  p.cutoff = 5400;
  p.position_random = p.size_random = p.pitch_random = .5f;
  const float sources[] = {.6f, -.3f, .8f, .2f};
  router.Compute(p, sources, false);
  CHECK(router.gain == .8f);
  router.routing.sends[2][0] = {};
  for (int group = 0; group < 4; ++group) {
    for (int slot = 0; slot < 2; ++slot) {
      for (int dest = 1; dest <= 15; ++dest) {
        router.routing.sends[group][slot] = {static_cast<Destination>(dest), -.5f};
        router.Compute(p, sources, false);
        if (dest == 15) CHECK(std::abs(router.gain - (1 - .5f*sources[group])) < .0001f);
        else {
          const int ids[] = {0,1,5,3,2,4,6,7,8,9,10,11,12,13};
          const auto& spec = kSpecs[ids[dest-1]];
          float v = spec.field(router.working);
          CHECK(v >= spec.lo && v <= spec.hi);
          if (spec.field(p) > spec.lo && spec.field(p) < spec.hi)
            CHECK((v - spec.field(p)) * sources[group] < 0);
        }
        router.routing.sends[group][slot] = {};
      }
    }
  }
  Engine e;
  e.router.routing.sends[2][0] = {};
  Block l{}, r{};
  e.NoteOn(60, 1, false);
  e.Render({}, l.data(), r.data(), N);
  CHECK(e.active() && e.router.gain == 1);
  e.NoteOff(); e.Render({}, l.data(), r.data(), N);
  CHECK(!e.active() && std::abs(l.back()) < 1.e-6 && std::abs(r.back()) < 1.e-6);
  std::puts("ok Env 1 amplitude, both slots of all sources, gate fade");
}
} // namespace
int main() { TestTank(); TestRoutes(); }
