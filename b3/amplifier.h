#pragma once
#include "generator.h"

namespace b3 {
inline float valve(float x) {
    x = std::clamp(x,-3.f,3.f);
    return x*(27.f+x*x)/(27.f+9.f*x*x);
}

// Behavioural AO-28 model: two pickup bandwidth poles, asymmetric input
// stage, then a capacitive swell approximation. The pedal is deliberately
// independent of the Leslie supply and the final output volume.
struct Preamp {
    float body = 0, top = 0, last = 0, low = 0;
    float process(float x, float pedal, float drive, float push) {
        body += .64f*(x-body);
        top += .78f*(body-top);
        float clean = top*.103f;
        float gain = 1 + drive*(1.8f+3.1f*push*drive);
        float bias = .23f*drive;
        float hot = .5f*(valve(gain*.5f*(last+clean)+bias)+valve(gain*clean+bias))-valve(bias);
        last = clean;
        float tone = clean + drive*(2-drive)*(hot/(1+.57f*drive)-clean);
        // At partial travel the high band loses more than the bass.
        low += .103f*(tone-low);
        return pedal*(tone - .71f*(1-pedal)*(tone-low));
    }
};

// Shared push-pull output stage. A slow supply responds to total demand,
// not to each key. The transformer knee is stronger in the low band.
struct PowerAmp {
    float demand = 0, core = 0, last = 0;
    float process(float x, float drive, float push) {
        float energy = std::min(1.f, x*x*3.f);
        demand += (energy>demand ? .0022f : .00016f)*(energy-demand);
        float gain = 1 + drive*(1.6f+2.6f*push*drive);
        float rail = 1 - .39f*drive*demand;
        float y = x*gain/rail;
        float output = rail*.5f*(valve(.5f*(last+y))+valve(y));
        last = y;
        core += .018f*(output-core);
        output += .23f*(.5f*valve(2*core)-core);
        return x + drive*(2-drive)*(output/(1+.93f*drive)-x);
    }
};
} // namespace b3
