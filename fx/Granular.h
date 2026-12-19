#pragma once
namespace fx {
struct Effect {
  struct Grain {
    int age, length;
    float lag, step, left, right;
  };
  History<2 * rate> history;
  Grain grains[32];
  float countdown = 0;
  int elapsed = 0, tailAge = 0, length;
  float gain, edge;
  Rng events;
  void prepare(Controls& c) {
    events = c.eventsAfter(7);  // v1: seven knob offsets before the first grain
    c.vary(Size, 140);
    c.vary(Density, 25);
    c.vary(Scatter, 62);
    c.vary(Detune, 40);
    c.vary(Reverse, 60);
    c.vary(Shape, 55);
    c.vary(Width, 55);
    length = frames(c.p[Size]);
    gain = 1.8f / Clamp(length * c.p[Density] / rate, 1.8f, 32);
    edge = 1 / (length * (.03f + .0047f * c.p[Shape]));
  }
  void trigger(Controls& c) {
    auto p = c.p;
    auto& r = events;
    for (auto& g : grains) {
      if (g.age < g.length) continue;
      float speed = SemitonesToRatio(p[Pitch] + (2 * r.GetFloat() - 1) * p[Detune] * .01f);
      if (100 * r.GetFloat() < p[Reverse]) speed = -speed;
      // Allow room to outrun the write head. While draining, revisit
      // the last available sound instead of scattering into silence.
      float lead = speed > 1 ? (speed - 1) * length : 0;
      float scatter = r.GetFloat() * p[Scatter] * 350;
      float lag = lead + Clamp(scatter, 0, elapsed - 1);
      if (tailAge) {
        // Centre short transients under the grain window rather than
        // throwing the attack away on a zero-amplitude edge.
        float reach = length * Abs(speed);
        float centre = elapsed < reach ? elapsed * .5f :
                       Clamp(scatter + reach * .5f, 0, elapsed - reach * .5f);
        lag = centre + length * speed * .5f;
      }
      float pan = (2 * r.GetFloat() - 1) * p[Width] * .01f;
      g = {0, length, 1 + lag, 1 - speed, 1 - pan, 1 + pan};
      break;
    }
  }
  Frame tick(Frame in, bool tail, Controls& c) {
    if (tail) {
      // Stop writing: the last second stays available for the whole extension.
      ++tailAge;
    } else {
      history.push(in);
      if (elapsed < rate) ++elapsed;
    }
    if (countdown <= 0 && elapsed) {
      trigger(c);
      countdown += rate / c.p[Density];
    }
    --countdown;
    Frame y{};
    for (auto& g : grains) {
      if (g.age >= g.length) continue;
      float env = SmoothStep(Clamp(g.age * edge, 0, 1)) *
                  SmoothStep(Clamp((g.length - g.age) * edge, 0, 1));
      Frame sample = g.lag >= 1 && g.lag <= 2 * rate - 1 ? history.tap(g.lag) * env : Frame{};
      y.l += sample.l * g.left;
      y.r += sample.r * g.right;
      g.lag += g.step - (tail ? 1 : 0);
      ++g.age;
    }
    float level = gain;
    if (tail && c.p[Tail] > 0) level *= 1 - SmoothStep(Clamp(tailAge / (rate * c.p[Tail]), 0, 1));
    Frame wet{SoftLimit(y.l * level), SoftLimit(y.r * level)};
    // With neither a dry path nor a tail, an upward or reverse grain may
    // never reach the input. Preserve the attack under the first fade-in
    // without changing the pitch or direction of any grain.
    if (!tail && c.p[Mix] == 100 && c.p[Tail] == 0 && elapsed <= length) {
      float fade = SmoothStep(Clamp((elapsed - 1) * edge, 0, 1));
      wet = in * (1 - fade) + wet * fade;
    }
    return wet;
  }
};
}
