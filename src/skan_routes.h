// Mote 0.3 — two independent sends per modulation source. MIT, see LICENSE.
#pragma once
#include "skan_params.h"

namespace skan {

enum class Destination {
  Off, Position, Size, Texture, Pitch, Density, Fine, PosRandom, SizeRandom,
  PitchRandom, Jitter, Spread, Scan, Cutoff, Resonance, Amp, Count
};
constexpr int kDestinationCount = static_cast<int>(Destination::Count);
struct Route {
  Destination destination = Destination::Off;
  float depth = 0;
};

// Source order is also the order of the editor tiles: LFO 1/2 then Env 1/2.
struct Routing {
  Route sends[4][2] = {{}, {}, {{Destination::Amp, 1}, {}}, {}};
};

class Router {
 public:
  Routing routing;
  Params working;
  float gain = 0;
  bool tail = false;

  // Always start from the knobs; never feed a modulated value back into a knob.
  void Compute(Params& knobs, const float* sources, bool releasing) {
    working.key_track = knobs.key_track;
    working.volume = knobs.volume;
    working.direction = knobs.direction;
    float sums[kDestinationCount];
    // Fixed-size expansion keeps libgcc's memset out of the interrupt.
    Clear(sums, std::make_index_sequence<kDestinationCount>{});
    float envelopeGain = 1;
    tail = false;
    for (int i = 0; i < 4; ++i) {
      for (const Route& route : routing.sends[i]) {
        const int dest = static_cast<int>(route.destination);
        if (dest <= 0 || dest >= kDestinationCount || !IsFinite(route.depth)) continue;
        const float depth = Clamp(route.depth, -1, 1);
        if (dest == static_cast<int>(Destination::Amp) && i >= 2) {
          // Positive depth crossfades from gate to ADSR. Inverse depth ducks
          // the gate. Only a positive envelope may prolong the note on release.
          const float env = sources[i];
          if (depth > 0) {
            envelopeGain *= (1 - depth) * (releasing ? 0 : 1) + depth * env;
            tail |= env > 0;
          } else {
            envelopeGain *= 1 + depth * env;
          }
        } else {
          sums[dest] += sources[i] * depth;
        }
      }
    }
    gain = (releasing && !tail ? 0 : envelopeGain) *
           Clamp(1 + sums[static_cast<int>(Destination::Amp)], 0, 2);
    using Id = SkanParamId;
    static constexpr Id knobsByTarget[] = {
      Id::kPosition, Id::kSize, Id::kTexture, Id::kPitch, Id::kDensity, Id::kFine,
      Id::kPositionRandom, Id::kSizeRandom, Id::kPitchRandom, Id::kJitter,
      Id::kSpread, Id::kScan, Id::kCutoff, Id::kResonance
    };
    static_assert(std::size(knobsByTarget) + 2 == kDestinationCount);
    for (int i = 1; i < static_cast<int>(Destination::Amp); ++i) {
      const float depth = sums[i];
      const auto& spec = kSpecs[static_cast<int>(knobsByTarget[i - 1])];
      float& v = spec.field(working);
      v = spec.field(knobs);
      if (depth == 0) continue;
      // Bipolar controls travel one side of their range at full depth.
      if (spec.curve == Curve::Exponential) {
        v = ModulateExponentialKnob(v, depth, spec.lo, spec.hi);
      } else if (spec.curve == Curve::ExponentialSteep) {
        // Cutoff: CE uses a base of 10^3 for the steep edit curve.
        const float linear = Clamp((v - spec.lo) / (spec.hi - spec.lo), 0, 1);
        const float travel = FastLog2(999 * linear + 1) / 9.965784f;
        const float pos = Clamp(travel + depth, 0, 1);
        const float out = (FastPow2(pos * 9.965784f) - 1) / 999;
        v = Clamp(spec.lo + out * (spec.hi - spec.lo), spec.lo, spec.hi);
      } else {
        v = Clamp(v + depth * spec.hi, spec.lo, spec.hi);
      }
    }
  }

 private:
  template<size_t... I>
  static void Clear(float* sums, std::index_sequence<I...>) {
    ((sums[I] = 0), ...);
  }
};
}  // namespace skan
