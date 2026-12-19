// One self-contained PIC module per processor. CE invokes the three C exports.
#include <new>
#include "common.h"
#include EFFECT_HEADER

namespace {
using namespace fx;
struct Instance {
  Effect effect;
  Controls params;
  bool started = false;
  unsigned remaining = 0;
};
static_assert(sizeof(Instance) <= scratchBytes);
Instance* state;
const PtfxHostApi* api;
}

extern "C" void plugin_init(void* mem, uint32_t bytes, const PtfxHostApi* host) {
  api = host;
  state = mem && bytes >= sizeof(Instance) ? new(mem) Instance : nullptr;
}

extern "C" void plugin_set_param(uint8_t i, float v) {
  if (!state || i >= 12) return;
  state->params.set(i, v);
  // CE checks the length before it initializes and replays the render.
  if (i == tailIndex || i == Mix) {
    unsigned extra = tailIndex < 12 && state->params.p[Mix] > 0
        ? unsigned(state->params.p[tailIndex] * rate) : 0;
    state->remaining = extra;
    if (api && api->set_extra_samples) api->set_extra_samples(0, extra);
  }
}

extern "C" int32_t plugin_process_block(const int16_t** in, int16_t** out,
                                        uint32_t count, uint8_t channels) {
  if (!state || !out || !out[0] || channels < 1 || channels > 2 ||
      (channels == 2 && !out[1])) return 0;
  auto& s = *state;
  if (!s.started) {
    s.params.begin();
    s.effect.prepare(s.params);
    s.started = true;
  }
  const float mix = s.params.p[Mix] * .01f;
  bool tail = !in || !in[0];
  for (unsigned i = 0; i < count; ++i) {
    Frame x{};
    if (!tail) {
      x.l = in[0][i] / 32768.f;
      x.r = channels == 2 && in[1] ? in[1][i] / 32768.f : x.l;
    }
    Frame y = x;
    if (mix > 0) {
      Frame wet = s.effect.tick(x, tail, s.params);
      y = x * (1 - mix) + wet * mix;
    }
    if (tail) {
      // Render a short exit ramp even for a frozen or high-feedback tail.
      if (s.remaining) --s.remaining;
      y = y * Clamp(float(s.remaining) / 882, 0, 1);
    }
    out[0][i] = pcm(y.l);
    if (channels == 2) out[1][i] = pcm(y.r);
  }
  return count;
}
