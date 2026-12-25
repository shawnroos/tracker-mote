#pragma once
#include "controls.h"

namespace rift {
inline float mix(float a, float b, float t) { return a + (b-a)*t; }
inline float wrap(float x) {
    const float f = x - float(int(x));
    return f < 0 ? f + 1 : f;
}
inline float sine(float phase) {
    // Odd parabolic approximation, followed by a small amplitude correction.
    const float x = phase * 2 - 1;
    const float y = 4 * x * (Abs(x)-1);
    return y + .225f * (y * Abs(y) - y);
}
struct UserTable {
    const int16_t* data = nullptr;
    unsigned words = 0;
};
struct Table {
    const int16_t* data;
    int length, spacing, last;
    int nextLength = 0;
    float darker = 0;

    static Table select(int id, UserTable user, int frameSize, float hz) {
        // Frame size is explicit; the host also guesses from numbers in folder names.
        if (id == userTableId) {
            const unsigned n = user.words / frameSize;
            if (user.data && n >= 2 && n <= 256 && user.words % frameSize == 0)
                return {user.data,frameSize,frameSize,int(n)-1};
            id = 0;
        }
        if (id > userTableId) --id; // User occupies a selector but has no ROM row.
        int k=0;
        while (levels[k].limit > 1 && hz * levels[k].limit >= 21000) ++k;
        const Level level = levels[k];
        Table view{bank[id]+level.offset, level.length, stride, frames-1};
        if (level.limit > 1 && hz * level.limit > 15750) {
            view.nextLength = levels[k+1].length;
            view.darker = (hz*level.limit-15750) / 5250;
        }
        return view;
    }

    static float sample(const int16_t* wave, int size, float phase) {
        const float x = phase * size;
        const int i = int(x);
        return mix(wave[i & (size-1)], wave[(i+1) & (size-1)], x-i);
    }
    float read(float phase, float position) const {
        // Reflect rather than clip audio-rate excursions at either end of the scan.
        const float x = (1 - Abs(1 - 2 * wrap(.5f*position))) * last;
        const int i = int(x) < last ? int(x) : last-1;
        const int16_t* a = data + i*spacing;
        const int16_t* b = a + spacing;
        float value = mix(sample(a,length,phase), sample(b,length,phase), x-i);
        if (nextLength) {
            const float upper = mix(sample(a+length,nextLength,phase),
                                    sample(b+length,nextLength,phase), x-i);
            value = mix(value,upper,darker);
        }
        return value * (1.f/32768);
    }
};

// Expand the upper travel before interpolation, once per control quantum.
// These are oscillator coordinates, never mixer or output gain.
inline float extend(float x, float knee, float extraSlope) {
    return x > knee ? x + extraSlope*(x-knee) : x;
}

inline float shapeRange(int fx, float x) {
    switch (fx) {
    case 1: return extend(x,.25f,4.f/3); // six cycles of phase deviation
    case 2:
        // Approach a narrow pulse without crossing the slave's divide by zero.
        return extend(x,.25f,1.1f*(1-x)+.092f);
    case 3: return extend(x,.25f,3); // phase reversal on the high end
    default: return x;
    }
}

inline float edgeRange(int fx, float x) {
    // FM's ratio calibration stays intact. Classic and Modern reach 2.
    return fx==2 || fx==3 ? extend(x,.2f,1.25f) : x;
}

struct Oscillator {
    float phase = 0, modPhase = 0, drift = 0;
    float step = 0, ratio = 1;
    Table table{};

    void prepare(const Controls& p, int first, UserTable user, float pitch, float edge, float tune) {
        const float hz = Clamp(440 * SemitonesToRatio(pitch+tune-69), 5, 18000);
        step = hz / (rate*oscFactor);
        ratio = skan::FastPow2(4*edge-2);
        table = Table::select(int(p[first]),user,128 << int(p[first+7]),hz);
    }
    bool crossed = false;
    float tick(int fx, float scan, float shape, float edge, float speed, float offset) {
        float x = wrap(phase+offset);
        // Bound the increment, not the sign: TZFM must be able to run backwards.
        const float next = phase + Clamp(step*speed,-.49f/oscFactor,.49f/oscFactor);
        crossed = next>=1 || next<0;
        phase = crossed ? wrap(next) : next;
        if (fx == 1) {
            // Sinusoidal FM via phase deviation. The hidden oscillator tracks this lane.
            x = wrap(x + 1.5f * shape * shape * sine(modPhase));
            modPhase = wrap(modPhase + step*ratio);
        } else if (fx == 2) {
            const float split = .5f - .46f*shape;
            x = x < split ? .5f*x/split : .5f + .5f*(x-split)/(1-split);
            // Master phase restarts the slave. Taper the reset for noninteger ratios.
            const float slave = wrap(x * (1+15*edge*edge));
            const float window = Clamp((1-x)*32,0,1);
            return table.read(slave,scan) * mix(1,window,Clamp(edge*12,0,1));
        } else if (fx == 3) {
            x += shape * .155f * sine(x);
            const float y = table.read(x,scan)*(1+9*edge*edge);
            return 1 - 4*Abs(wrap((y+1)*.25f)-.5f);
        }
        return table.read(x,scan);
    }
};
} // namespace rift
