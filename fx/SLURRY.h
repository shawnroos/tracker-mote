// SLURRY — causal stereo Sample Editor effect. MIT, see ../LICENSE.
#pragma once
#include "slurry_layout.h"
#include "slurry_space.h"

namespace fx::slurry {
inline float wrap(float phase) {
  return phase < 0 ? phase + 1 : (phase >= 1 ? phase - 1 : phase);
}

inline float hann(float phase) {
  return .5f - .5f * sine(wrap(phase + .25f));
}

struct Grain {
  int age;
  float delay, step, level;
};

struct Voice {
  float left, right, note, offset;
  float slow, fast, slowStep, fastStep, base, depth, flutter;
  float phase, step, span;
  int length;
  Grain grains[2];
};

struct Processor {
  // Q15 history instead of the listening prototype's floats leaves room
  // for diffusion, the widest interval and 15 independent grain pairs.
  static constexpr int capacity = 49152;
  History<capacity> history;
  Mist mist;
  Voice voices[15];
  Rng rng;
  Style style;
  int count;
  float amount, edge, drift, spread, width, pole;
  float centre, sides, fade = 0, fadeStep;
  Frame colour{}, smooth{}, bass{};

  bool ambient() const { return style == Shimmer || style == Haze || style == Cloud; }
  bool grains() const { return style >= Swarm && style <= Noise; }

  void prepare(Controls& c) {
    const auto p = c.p;
    style = Style(int(p[Model]));
    count = int(p[Voices]) - 1;
    rng.Seed(0x9e3779b9u * (1u + unsigned(p[Seed])));
    amount = p[Amount] * .01f;
    float over = Clamp((amount - .6f) / .35f, 0, 1.15f);
    edge = over * over;
    drift = p[Drift] * .01f;
    spread = p[Spread] * .01f;
    width = p[Width] * .01f;
    float tone = p[Tone] * .01f;
    float cutoff = style == Haze ? .47f - .235f * amount : style == Cloud ? .38f : .53f;
    pole = ambient() ? Clamp(cutoff * (tone + .5f), .07f, .98f) : .07f + .93f * tone;

    // Constant-power balance within the wet path. Mix stays in plugin.cpp.
    float blend = p[Blend] * .01f;
    centre = sine(.25f * (1 - blend));
    sides = sine(.25f * blend) / Sqrt(float(count));
    fadeStep = 1.f / (grains() ? 6100 : ambient() ? 2900 : 1450);
    for (int i = 0; i < count; ++i) {
      auto pos = place(i + 1, count + 1, style, c, rng.GetFloat());
      setup(voices[i], pos, i);
    }
  }

  float detune(float x) const {
    switch (style) {
      case Super: return x * (2 + 43 * amount * amount) + 174 * edge * x * x * x;
      case Analog: return x * (1 + 28 * amount);
      case Sync: return x * (12 + 670 * amount * amount);
      case Classic: return x * (1 + 48 * amount * amount);
      default: return x * (1 + 8 * amount);
    }
  }

  void setup(Voice& v, Position pos, int i) {
    v.offset = pos.offset;
    v.note = pos.note;
    v.left = Sqrt(1 - pos.pan);
    v.right = Sqrt(1 + pos.pan);
    v.phase = style == Sync ? 0 : rng.GetFloat();
    v.slow = (i + rng.GetFloat()) / count;
    v.fast = rng.GetFloat();
    v.slowStep = (.32f + .25f * rng.GetFloat()) / rate;
    v.fastStep = (4.1f + 1.7f * rng.GetFloat()) / rate;
    float r = rng.GetFloat();
    float spacing = spread * (4 + 32 * r);
    v.depth = drift * (1.5f + amount * 4);
    v.flutter = 0;
    v.base = 7 + spacing;
    if (style == Ensemble) {
      v.slowStep *= 1 + 2.1f * edge;
      v.fastStep *= 1 + .47f * edge;
      v.depth = .12f + amount * 3.4f + 8 * edge;
      v.flutter = (.025f + amount * amount * .62f + 2.7f * edge) * (drift * 2);
      v.base = 5 + spread * (4 + 24 * r) + 12 * edge;
    } else if (style == Hyper) {
      v.slowStep *= 3 + 5 * amount;
      v.depth = .09f + amount * amount * 2.95f;
      v.flutter = drift * .48f;
      v.base = 1 + spread * (1 + 8 * r);
    } else if (style == Dimension) {
      v.slowStep *= .35f;
      v.depth = amount * (.25f + drift);
      v.base = 3 + amount * (3 + 19 * Abs(pos.pan)) + spacing;
    } else if (style == Analog) {
      v.depth = drift * (.55f + 8 * amount);
      v.flutter = amount * drift * .65f;
    } else if (ambient()) {
      v.slowStep = (.09f + .037f * i + .035f * r) / rate;
      v.depth = (25 + 144 * amount) * (2 * drift) / 44.1f;
      v.base = 10 + spread * (58 * i / count + 6 * r);
    }
    v.base = 2 + 44.1f * Clamp(v.base, v.depth + v.flutter + .1f, 90);
    v.depth *= 44.1f;
    v.flutter *= 44.1f;

    // A shared reset clock produces sync sidebands. Ordinary shifted
    // heads run independently and crossfade at the wrap point.
    float delta = 1 - SemitonesToRatio(v.note + detune(v.offset) * .01f);
    if (style == Sync) {
      float period = 1800 - 1620 * amount;
      v.step = 1 / period;
      v.span = delta * period;
      if (v.span < 0) v.base -= v.span;
    } else {
      v.span = 2464;
      v.step = delta / v.span;
    }
    if (grains() || style == Shimmer) setupGrains(v, i);
  }

  void setupGrains(Voice& v, int i) {
    float r = rng.GetFloat();
    float seconds = (.062f + .082f * r) * (1 - .64f * edge);
    if (style == Shimmer) {
      seconds = .098f + .098f * r;
      if (i >= count / 3) {
        v.note += 12;
        float level = .4f + .85f * amount;
        v.left *= level;
        v.right *= level;
      }
    } else if (style == Cloud) {
      seconds = .162f + .104f * r;
      if (i >= 2 * count / 3 && count > 1) {
        v.note -= 12;
        float level = .28f + .48f * amount;
        v.left *= level;
        v.right *= level;
      }
    } else if (style == Scatter) {
      seconds = .026f + (.14f - .11f * amount) * r;
    } else if (style == Noise) {
      seconds = .002f + (.016f - .014f * amount) * r;
    }
    v.length = 2 * int(rate * seconds * .5f);
    for (int j = 0; j < 2; ++j) {
      Grain& g = v.grains[j];
      reset(v, g);
      g.age = (int(v.phase * v.length) + j * (v.length / 2)) % v.length;
      g.delay += g.age * g.step;
    }
  }

  void reset(const Voice& v, Grain& g) {
    float cents = v.offset * (3 + 27 * amount);
    float reach = (250 + amount * amount * 11400 + edge * 4500) * spread * 2;
    float reverse = .43f * edge;
    float jitter = 4 + amount * amount * 188 + edge * 1850;
    float start = 55;
    if (ambient()) {
      cents = v.offset * (3 + 10 * amount);
      jitter = (style == Cloud ? 26 : 6) * amount;
      reverse = 0;
      reach = rate * spread * (style == Cloud ? .15f + .828f * amount : .044f + .092f * amount);
      start = .017f * rate;
    } else if (style == Scatter) {
      reverse = .75f * amount;
      reach = rate * spread * (.12f + .78f * amount);
      jitter = 35 + 640 * amount;
    } else if (style == Noise) {
      reverse = .5f;
      reach = 80 + spread * 5700;
      jitter = 450 + 3200 * amount;
    }
    cents += (rng.GetFloat() - .5f) * jitter * (drift * 2);
    float speed = SemitonesToRatio(v.note + cents * .01f);
    if (rng.GetFloat() < reverse) speed = -speed;
    // Bound total travel, not just the start. In particular, reversed
    // stacked grains need room behind them and fast ones need a lead.
    float maxStep = (capacity - 128 - start) / v.length;
    g.step = Clamp(1 - speed, -maxStep, maxStep);
    float travel = g.step * v.length;
    float room = capacity - 128 - start - Abs(travel);
    g.delay = start + Clamp(-travel, 0, capacity) + rng.GetFloat() * Clamp(reach, 0, room);
    g.level = style == Noise ? rng.GetFloat() * 3.4f - 1.7f : 1;
    g.age = 0;
  }

  Frame granular(Voice& v) {
    Frame y{};
    for (auto& g : v.grains) {
      y = y + history.tap(g.delay) * (g.level * hann(float(g.age) / v.length));
      g.delay += g.step;
      if (++g.age == v.length) reset(v, g);
    }
    return y;
  }

  Frame shifted(Voice& v) {
    float lag = v.base + sine(v.slow) * v.depth + sine(v.fast) * v.flutter;
    v.slow = wrap(v.slow + v.slowStep);
    v.fast = wrap(v.fast + v.fastStep);
    if (v.step == 0) return history.tap(lag);
    float p = v.phase;
    v.phase = wrap(p + v.step);
    float w = hann(p);
    return history.tap(lag + v.span * p) * w +
           history.tap(lag + v.span * wrap(p + .5f)) * (1 - w);
  }

  Frame diffuse(Frame sum) {
    float feedback = style == Haze ? .34f + .40f * amount : .48f + .405f * amount;
    float tone = style == Shimmer ? .76f : style == Cloud ? .52f : .38f;
    Frame late = mist.run(sum, feedback, tone, 6 + amount * 17);
    float smear = style == Haze ? .58f : style == Shimmer ? .86f : .68f;
    return (sum * (1 - .74f * smear) + late * smear) * (1 + .35f * amount);
  }

  Frame tick(Frame in, bool, Controls&) {
    colour = colour + (in - colour) * pole;
    Frame source = colour;
    if (ambient()) {
      smooth = smooth + (colour - smooth) * pole;
      bass = bass + (smooth - bass) * .014f;
      source = smooth - bass * (style == Shimmer ? .77f : .38f);
    }
    history.push(source);
    Frame sum{};
    for (int i = 0; i < count; ++i) {
      auto& v = voices[i];
      Frame y = grains() || (style == Shimmer && i >= count / 3) ? granular(v) : shifted(v);
      sum.l += v.left * y.l;
      sum.r += v.right * y.r;
    }
    if (ambient()) sum = diffuse(sum);
    Frame wet = (in * centre + sum * sides).width(width);
    // Preserve the first transient even at Blend 100. Crossfade rather
    // than mute a short selection while the delay lines fill.
    float t = SmoothStep(fade);
    fade = Clamp(fade + fadeStep, 0, 1);
    Frame limited{SoftLimit(wet.l), SoftLimit(wet.r)};
    Frame attack = width < 1 ? in.width(width) : in;
    return attack * (1 - t) + limited * t;
  }
};
} // namespace fx::slurry

namespace fx {
using Effect = slurry::Processor;
}
