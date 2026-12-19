// Exercise the same entry points as the firmware, under ASan and UBSan.
#include "plugin.cpp"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

static unsigned append;
static void extra(uint32_t pre, uint32_t post) {
  assert(pre == 0);
  append = post;
}

static PtfxHostApi host{};
alignas(8) static unsigned char scratch[scratchBytes];

static std::vector<int16_t> render(int mode, int block, int channels) {
  std::memset(scratch, 0, sizeof scratch);
  plugin_init(scratch, sizeof scratch, &host);
  for (int i = 0; i < 12; ++i) {
    float v = limits[i].initial;
    if (mode == 1) v = limits[i].hi;
    if (mode == 2) v = i == Mix ? 100 : limits[i].lo;
    if (mode == 3) v = NAN;
    if (mode == 4) v = i == Mix ? 0 : limits[i].hi;
    if (mode == 5 && (i == Seed || i == Vary)) v = i == Seed ? 317 : 71;
    plugin_set_param(i, v);
  }
  plugin_set_param(255, 0);
  assert(append <= 16 * rate);
  const unsigned frames = 123451;
  std::vector<int16_t> result;
  for (unsigned start = 0; start < frames + append;) {
    bool tail = start >= frames;
    unsigned n = (tail ? frames + append : frames) - start;
    if (n > unsigned(block)) n = block;
    std::vector<int16_t> input(n), right(n), a(n), b(n);
    for (unsigned i = 0; i < n; ++i) {
      input[i] = int16_t((i + start) * 157u);
      right[i] = int16_t((i + start) * 301u);
    }
    const int16_t* in[] = {tail ? nullptr : input.data(), tail || channels == 1 ? nullptr : right.data()};
    int16_t* out[] = {a.data(), channels == 1 ? nullptr : b.data()};
    assert(plugin_process_block(in, out, n, channels) == int(n));
    if (mode == 4) {
      assert(!tail && input == a && (channels == 1 || right == b));
    }
    for (unsigned i = 0; i < n; ++i) {
      result.push_back(a[i]);
      result.push_back(b[i]);
    }
    start += n;
  }
  if (append) assert(!result.back() && !result[result.size() - 2]);
  return result;
}

int main(int argc, char** argv) {
  assert(argc == 2);
  host.set_extra_samples = extra;
  plugin_init(scratch, 32, &host);
  assert(!state);
  for (int ch : {1, 2}) {
    auto manual = render(0, 8192, ch);
    assert(manual == render(3, 371, ch));
    auto seeded = render(5, 8192, ch);
    assert(seeded != manual && seeded == render(5, 257, ch));
    for (int mode : {1, 2, 4}) render(mode, 8192, ch);
  }
  std::printf("OK %s: 14 native passes, mono/stereo, min/max, NaN, bypass, seed, chunking\n", argv[1]);
}
