#pragma once
#include "common.h"

namespace fx::slurry {
enum Style {
  Classic, Super, Analog, Sync, Hyper, Ensemble, Shimmer, Dimension,
  Swarm, Cloud, Scatter, Noise, Haze
};

struct Chord {
  int count;
  int note[4];
};

// Voices visit the chord in order, then double its notes. Sub doubles
// the bass twice per root, unlike the even split of Oct Down.
static constexpr Chord chords[] = {
    {1, {0}}, {2, {0, 12}}, {2, {0, -12}}, {3, {0, 12, -12}},
    {2, {0, 7}}, {2, {0, 5}}, {3, {0, 7, 12}}, {3, {0, 4, 7}},
    {3, {0, 3, 7}}, {3, {0, 2, 7}}, {3, {0, 5, 7}}, {4, {0, 4, 7, 11}},
    {4, {0, 3, 7, 10}}, {3, {0, 7, 14}}, {3, {0, -12, -12}}, {2, {0, -24}},
};
static_assert(sizeof chords / sizeof *chords == int(limits[Stack].hi) + 1);
static_assert(Haze == int(limits[Model].hi));

inline float distribution(int shape, float x, float random) {
  switch (shape) {
    case 2: return x * x;
    case 3: return 1 - (1 - x) * (1 - x);
    case 4: return x * (.58f + .42f * x);
    case 5: return .04f + .96f * random;
    case 6: return x < .5f ? .21f + .1f * x : .85f + .15f * x;
    case 7: return .08f + .4f * x * x * x;
    default: return x;
  }
}

struct Position {
  float note, offset, pan;
};

inline Position place(int i, int total, Style model, const Controls& c, float random) {
  const auto& chord = chords[int(c.p[Stack])];
  const int group = i % chord.count;
  // Voice zero is the dry centre. Count only its companions here.
  const int ordinal = (i - 1) / chord.count;
  const int count = 1 + (total - 1 - i) / chord.count + ordinal;
  const int pairs = (count + 1) / 2;
  float x = float(1 + ordinal / 2) / pairs;
  int shape = int(c.p[Shape]);
  if (!shape) {
    if (model == Super) shape = 4;
    if (model == Analog || model == Noise) shape = 5;
    if (model == Dimension) shape = 6;
  }
  float magnitude = distribution(shape, x, random);
  // Preserve the three pairs of the seven-voice Super listening test.
  if (model == Super && !c.p[Shape] && count == 6)
    magnitude = ordinal < 2 ? .24f : ordinal < 4 ? .71f : 1;
  float sign = (ordinal + group) % 2 ? 1.f : -1.f;
  float pan = sign * (.23f + .74f * x);
  // For an odd number of companions, keep the unmatched outer copy
  // close to the group's pitch. Alternate single-note groups in stereo.
  if ((count & 1) && ordinal == count - 1 && count > 1) {
    magnitude *= .06f;
    pan = 0;
  }
  if (count == 1 && chord.count > 1) magnitude *= .09f;
  if (total == 2) pan = -.58f;
  return {float(chord.note[group]), sign * magnitude, pan};
}
} // namespace fx::slurry
