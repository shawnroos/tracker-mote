#pragma once
namespace fx {
struct Effect {
  History<2 * rate> line;
  Frame filtered{};
  float delay, pitchStep, phase = 0, motion = 0, lp;
  void prepare(Controls& c) {
    c.vary(Regen, 22);
    c.vary(Tone, 40);
    c.vary(Bounce, 66);
    c.vary(Drift, 50);
    c.vary(Drive, 41);
    c.vary(Width, 50);
    delay = frames(c.p[Time]);
    lp = .035f + .965f * c.p[Tone] * c.p[Tone] * .0001f;
    pitchStep = (1 - SemitonesToRatio(c.p[Pitch])) / 2048;
  }
  Frame echo(float time) {
    if (pitchStep == 0) return line.tap(time);
    // Two moving heads, crossfaded to zero at each wrap.
    float other = phase < .5f ? phase + .5f : phase - .5f;
    float a = SmoothStep(1 - Abs(2 * phase - 1));
    Frame y = line.tap(time + phase * 2048) * a +
              line.tap(time + other * 2048) * (1 - a);
    phase += pitchStep;
    if (phase >= 1) --phase;
    if (phase < 0) ++phase;
    return y;
  }
  Frame tick(Frame x, bool, Controls& c) {
    auto p = c.p;
    motion += .43f / rate;
    if (motion >= 1) --motion;
    float wobble = SmoothStep(Abs(2 * motion - 1)) - .5f;
    Frame tap = echo(delay + wobble * p[Drift] * 2);
    filtered = filtered + (tap - filtered) * lp;
    // Bias the first echo left, then cross-feed successive repeats.
    float cross = p[Bounce] * .01f;
    Frame feed{filtered.r, filtered.l};
    feed = filtered + (feed - filtered) * cross;
    x.l += (x.r - x.l) * (.5f * cross);
    x.r *= 1 - cross;
    Frame v = x + feed * (.01f * p[Regen]);
    float drive = 1 + .03f * p[Drive];
    line.push({SoftLimit(v.l * drive) / drive, SoftLimit(v.r * drive) / drive});
    return filtered.width(.01f * p[Width]);
  }
};
}
