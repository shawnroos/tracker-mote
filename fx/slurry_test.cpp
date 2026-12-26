// The CE lifecycle, with the real control and PCM boundary under ASan/UBSan.
#include "plugin.cpp"
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

using Patch = std::array<float, 12>;
using Audio = std::vector<int16_t>;
alignas(8) static unsigned char memory[scratchBytes];
static PtfxHostApi host{};
static bool lengthChecked;

static void extra(uint32_t pre, uint32_t post) {
  assert(!pre && !post);
  lengthChecked = true;
}

static Audio render(Patch p, int n, int block = 8192, int channels = 2) {
  std::memset(memory, 0, sizeof memory);
  plugin_init(memory, sizeof memory, &host);
  lengthChecked = false;
  for (int i = 0; i < 12; ++i) plugin_set_param(i, p[i]);
  plugin_set_param(255, 500);
  assert(lengthChecked);
  Audio out;
  for (int start = 0; start < n; start += block) {
    int count = std::min(block, n - start);
    Audio l(count), r(count), a(count), b(count);
    for (int j = 0; j < count; ++j) {
      l[j] = int16_t((start + j) * 137u + 15000);
      r[j] = int16_t((start + j) * 307u - 13000);
    }
    const int16_t* src[] = {l.data(), channels == 2 ? r.data() : nullptr};
    int16_t* dst[] = {a.data(), channels == 2 ? b.data() : nullptr};
    assert(plugin_process_block(src, dst, count, channels) == count);
    if (p[Mix] == 0) assert(a == l && (channels == 1 || b == r));
    for (int i = 0; i < count; ++i) {
      out.push_back(a[i]);
      out.push_back(b[i]);
    }
  }
  return out;
}

int main() {
  host.set_extra_samples = extra;
  plugin_init(memory, 64, &host);
  assert(!state);
  Patch p{}, bad{};
  for (int i = 0; i < 12; ++i) p[i] = limits[i].initial;
  bad.fill(NAN);
  assert(render(p, 14000) == render(bad, 14000, 257));
  const auto baseline = render(p, 26000);
  for (int knob = 0; knob < 12; ++knob) {
    Patch changed = p;
    changed[knob] = limits[knob].hi;
    assert(render(changed, 26000) != baseline);
  }
  for (int m = 0; m <= limits[Model].hi; ++m) {
    p = {float(m), 16, 100, 100, 5, 100, 200, 13, 100, 100, 100, 9999};
    auto a = render(p, 62001);
    assert(a == render(p, 62001, 257));
    assert(a[0] == 15000 && a[1] == -13000);
    assert(std::any_of(a.begin() + 80000, a.end(), [](int x){ return std::abs(x) > 100; }));
    p[Mix] = 0;
    render(p, 8300, 113);
    p[Mix] = 100;
    p[Voices] = 2;
    p[Stack] = 0;
    assert(render(p, 1, 1, 1)[0] == 15000);
    assert(render(p, 26000, 8192, 1) == render(p, 26000, 311, 1));
    for (int k = 0; k < 16; ++k) {
      p[Voices] = 2 + k % 15;
      p[Shape] = k % 8;
      p[Stack] = k;
      p[Amount] = k % 2 ? 100 : 0;
      render(p, 12000);
    }
  }
  std::printf("OK native: %zu bytes, 13 models, 2–16 voices, 16 stacks, mono/stereo, bypass, controls, reset and split blocks\n", sizeof(Instance));
}
