#pragma once
#include "wheels.h"

namespace b3 {
// Werner, Dunkel & Germain, DAFx 2016, Fig. 1 / Table 1. Voltages are
// relative to the common capacitor return. The scanner reads against ground.
// This is a trapezoidal nodal solve, not a chain of independent delay filters.
struct VibratoLine {
    static constexpr float winding = 115.f; // estimated series loss, ohms per coil
    static constexpr float z = rate + winding; // 2 * Fs * 0.5 H + winding
    static constexpr float loss = winding / z;
    struct Node {
        float historyGain = 0, divider = 1, ratio = 0;
    };
    struct Circuit {
        Node node[19]{};
        float admittance = 0;
        constexpr Circuit() {
            constexpr float upper[] = {27,56,39,33,18,12};
            constexpr float lower[] = {68,150,150,180,180,180};
            // Fold the fixed admittances from the 15k termination back to
            // the input once, in units of 1/z. Only history currents vary.
            for (int i = 18; i >= 0; --i) {
                auto& p = node[i];
                if (i) {
                    const float cap = 2.f * rate * z * (i == 18 ? 1.e-9f : 4.e-9f);
                    admittance += cap;
                    p.historyGain = -2.f * cap;
                }
                if (i == 18) admittance += z/15000;
                if (i < 6) {
                    float sum = lower[i] + upper[i];
                    admittance += z/(1000*sum);
                    p.divider = lower[i]/sum;
                }
                if (i) {
                    p.ratio = 1.f/(1.f+admittance);
                    admittance = 1.f-p.ratio;
                }
            }
        }
    };
    float coil[19]{}, capacitor[19]{};

    static const Circuit& model() {
        static constexpr Circuit circuit{};
        return circuit;
    }

    // Every section has state, but the scanner only reads two voltages
    // at a time. Apply the divider and common return on read.
    struct Taps {
        float node[19], ground;
        float operator[](int i) const {
            return ground + model().node[i].divider * node[i];
        }
    };

    void solve(float x, bool chorus, Taps& taps) {
        const auto& circuit = model();
        float history = 0;
        for (int i=18; i>0; --i) {
            float offset = circuit.node[i].ratio * (coil[i] - capacitor[i] - history);
            taps.node[i] = offset;
            history = coil[i] - offset;
        }
        // Vibrato shorts the return to ground. Chorus opens that switch;
        // the 22k return resistor mixes the dry signal back at every tap.
        constexpr float rc = 22000.f / z;
        float v = chorus ? (x - rc*history)/(1 + rc*circuit.admittance) : x;
        taps.ground = x - v;
        taps.node[0] = v;
        for (int i=1; i<=18; ++i) {
            const auto& p = circuit.node[i];
            float next = p.ratio*v + taps.node[i];
            coil[i] = (1-2*loss)*coil[i] + (2-2*loss)*(v-next);
            capacitor[i] = p.historyGain*next - capacitor[i];
            taps.node[i] = next;
            v = next;
        }
    }

    // Full impulse response for circuit measurements.
    void solve(float x, bool chorus, float* output) {
        Taps taps;
        solve(x, chorus, taps);
        for (int i=0; i<=18; ++i) output[i] = taps[i];
    }
};
} // namespace b3
