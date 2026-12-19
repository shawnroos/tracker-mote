#pragma once
#include "dsp/mote_reverb.h"

namespace fx {
struct Effect {
  Reverb tank;
  Space space;
  History<9000> early;
  int delay;
  float highpass, low = 0;
  void prepare(Controls& c) {
    c.vary(Decay, 26);
    c.vary(Tone, 45);
    c.vary(Diffuse, 40);
    c.vary(Shimmer, 54);
    c.vary(PreDly, 60);
    c.vary(Width, 50);
    c.vary(LowCut, 220);
    auto p = c.p;
    delay = frames(p[PreDly]);
    highpass = 6.2831853f * p[LowCut] / rate;
    space = {1, p[Decay] * .01f, p[Tone] * .01f,
             p[Diffuse] * .01f, p[Shimmer] * .01f, 0};
  }
  Frame tick(Frame in, bool tail, Controls& c) {
    // Drain predelay before closing the tank. Freeze at initialization
    // would hold silence, and a short hit would never reach the reverb.
    Frame y = delay ? early.read(delay) : in;
    early.push(in);
    if (tail && c.p[Freeze] >= .5f && drain++ >= delay + 2048) space.freeze = 1;
    low += highpass * ((y.l + y.r) * .5f - low);
    y.l -= low;
    y.r -= low;
    tank.Process(&y.l, &y.r, 1, space);
    return y.width(c.p[Width] * .01f);
  }
  int drain = 0;
};
}
