#pragma once
#include "filter.h"

namespace rift {
// Keep the two stereo buses separate: the Split route filters them independently.
struct Buses {
    Stereo a, b;
    Buses operator+(Buses x) const { return {a+x.a,b+x.b}; }
    Buses operator*(float x) const { return {a*x,b*x}; }
};

struct HalfBand {
    // 65 taps, Kaiser beta 6.5. Odd offsets d=1,3,...,31 from the centre:
    // sinc(d/2) * I0(beta*sqrt(1-(d/32)^2))/I0(beta), scaled to sum to .25.
    // Even offsets are zero except the centre (.5). Group delay: 16 output frames.
    static constexpr float taps[] = {
        .3174344532f, -.1033644141f, .05916831629f, -.03935786018f,
        .02780395439f, -.02012890857f, .01465843387f, -.01061167762f,
        .007569201001f, -.00527778224f, .003567874615f, -.002315372607f,
        .001422952876f, -.000810792617f, .0004119927397f, -.0001703710586f
    };
    // Mirror the odd history. Both symmetric taps are then constant offsets
    // from one base pointer, without masking two indices in each MAC.
    Buses even[16]{}, odd[64]{};
    unsigned cursor=0;
    Buses process(Buses first, Buses second) {
        Buses out=even[cursor & 15]*.5f;
        Buses* window=odd+(cursor&31);
        #pragma GCC unroll 16
        for (unsigned i=0;i<16;++i)
            out=out+(window[15-i]+window[16+i])*taps[i];
        even[cursor&15]=first;
        window[0]=window[32]=second;
        ++cursor;
        return out;
    }
};

template<int Factor> struct Downsample {
    static constexpr unsigned delay = Factor==2 ? 16 : 24;
    HalfBand stages[Factor==2 ? 1 : 2];
    float bass[delay]{};
    unsigned pos=0;
    float align(float sample) {
        const float value=bass[pos];
        bass[pos]=sample;
        if (++pos==delay) pos=0;
        return value;
    }
    Buses process(const Buses (&x)[Factor]) {
        if constexpr (Factor==2) return stages[0].process(x[0],x[1]);
        else {
            // Process in time order; argument evaluation order is unspecified.
            const Buses first=stages[0].process(x[0],x[1]);
            const Buses second=stages[0].process(x[2],x[3]);
            return stages[1].process(first,second);
        }
    }
};

template<> struct Downsample<1> {
    static constexpr unsigned delay=0;
    float align(float sample) { return sample; }
    Buses process(const Buses (&x)[1]) { return x[0]; }
};
} // namespace rift
