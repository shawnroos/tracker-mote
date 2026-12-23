#pragma once
#include "controls.h"
#include "line.h"

namespace b3 {
struct Scanner {
    VibratoLine line;
    uint32_t phase = 0;
    int prior = -1;

    static float read(int mode, float dry, const VibratoLine::Taps& taps, unsigned position, float weight) {
        if (!mode) return dry;
        // Automatic storage makes GCC 10 copy all 108 bytes on every sample.
        static constexpr int map[3][9] = {
            {0,1,2,3,4,5,6,7,8}, {0,1,2,4,6,8,10,11,12}, {0,1,3,6,9,12,15,17,18}
        };
        const int* row = map[(mode - 1) % 3];
        int i = position < 8 ? int(position) : 16 - int(position);
        int j = position < 8 ? i + 1 : i - 1;
        float a = taps[row[i]], b = taps[row[j]];
        return (a + weight * (b - a)) * (mode <= 3 ? 1.29f : 1.16f);
    }

    void process(int mode, float* samples) {
        if (prior < 0) prior = mode;
        constexpr uint32_t step = uint32_t(4294967296.0 * 412 / (60 * rate) + .5);
        // Preserve the outgoing return circuit during a one-block dezipper.
        VibratoLine old;
        bool switched = prior && mode && (prior > 3) != (mode > 3);
        if (switched) old = line;
        if (!mode && !prior) {
            phase += step * block;
            return;
        }
        for (int n=0; n<block; ++n) {
            VibratoLine::Taps taps;
            float dry = samples[n];
            line.solve(dry,(mode ? mode : prior) > 3,taps);
            unsigned pos = phase >> 28;
            float t = float(phase & 0x0fffffffu) / 268435456.f;
            float y = read(mode,dry,taps,pos,t);
            if (mode != prior) {
                if (switched) old.solve(dry,prior > 3,taps);
                float prev = read(prior,dry,taps,pos,t);
                y = prev + float(n+1)/block*(y-prev);
            }
            samples[n] = y;
            phase += step;
        }
        if (!mode) line = {};
        prior = mode;
    }
};
} // namespace b3
