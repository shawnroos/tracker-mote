#pragma once
namespace fx {
struct Effect {
  History<2 * rate> past;
  float duration, fraction = .5f;
  int step = 0, size = 0, pos = 0, previous[3]{};
  int lag, span, rolls, fade;
  bool active = false, previousActive, replaceNext = false, backward;
  float speed;
  Rng events;
  void prepare(Controls& c) {
    events = c.eventsAfter(5);  // v1: Rolls, Gate, Reverse, Chance, Fade
    c.vary(Rolls, 4);
    c.vary(Gate, 45);
    c.vary(Reverse, 60);
    c.vary(Chance, 42);
    c.vary(Fade, 8);
    constexpr int divisions[] = {2, 3, 4, 6, 8};
    duration = (60.f * rate) / (c.p[BPM] * divisions[int(c.p[Grid])]);
    speed = SemitonesToRatio(c.p[Pitch]);
    fade = frames(c.p[Fade]);
  }
  void next(Controls& c) {
    fraction += duration;
    size = int(fraction);
    fraction -= size;
    pos = 0;
    int pattern = int(c.p[Pattern]);
    int back = 1;
    if (pattern == 2) back = (step % 2) ? 1 : 3;
    if (pattern == 3) back = 1 + int(events.GetFloat() * 3);
    if (back > step) back = step;
    // Only completed slices are available. Repeat takes alternate steps;
    // stutter, rewind and shuffle can replace any step after the downbeat.
    previousActive = active;
    active = replaceNext;
    replaceNext = (pattern != 0 || (step + 1) % 2) && 100 * events.GetFloat() < c.p[Chance];
    backward = 100 * events.GetFloat() < c.p[Reverse];
    lag = 0;
    for (int i = 0; i < back; ++i) lag += previous[i];
    span = back ? previous[back - 1] : 0;
    rolls = int(c.p[Rolls] + .5f);
    previous[2] = previous[1];
    previous[1] = previous[0];
    previous[0] = size;
    ++step;
  }
  Frame tick(Frame in, bool, Controls& c) {
    if (pos == size) next(c);
    Frame y = in;
    if (active) {
      // Restart each roll on the original grid, including uneven divisions.
      int sub = ((pos * rolls) % size) / rolls;
      int gate = int(size * c.p[Gate] * .01f / rolls);
      float edge = Clamp(float(fade), 1, gate * .5f);
      float t = sub * speed;
      float left = Clamp((span - 1 - t) / speed, 0, gate - sub > 0 ? gate - sub : 0);
      float window = Clamp(sub / edge, 0, 1) * Clamp(left / edge, 0, 1);
      float offset = backward ? span - 1 - t : t;
      y = past.tap(lag + pos - offset) * window;
    } else {
      // Fade the adjacent dry edges too, but don't touch a continuous dry run.
      float edge = Clamp(float(fade), 1, size * .5f);
      if (previousActive) y = y * Clamp(pos / edge, 0, 1);
      if (replaceNext) y = y * Clamp((size - pos) / edge, 0, 1);
    }
    past.push(in);
    ++pos;
    return y;
  }
};
}
