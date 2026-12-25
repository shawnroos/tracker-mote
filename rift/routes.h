#pragma once
#include "oscillator.h"

namespace rift {
struct SmoothRandom {
    skan::Rng rng;
    float from=0, to=0, phase=0;
    void next() {
        from=to;
        to=2*rng.GetFloat()-1;
    }
    void trigger() {
        phase=0;
        next(); next();
    }
    float advance(float hz) {
        phase+=hz*(quantum/rate);
        if (phase>=1) { phase-=1; next(); }
        return mix(from,to,phase*phase*(3-2*phase));
    }
};

struct RouteState {
    SmoothRandom smooth;
    float sum[destinationCount]{};
    bool running=false;

    void clear() {
        if (running) for (float& x:sum) x=0;
        running=false;
    }
    // Rate, level and slot depth read the *previous* control quantum. This
    // gives cycles a defined delay without recursion or slot-order dependence.
    float speed(int index, float hz) const {
        const float delta=sum[rateDest+index];
        if (delta==0) return hz;
        return Clamp(hz*skan::FastPow2(6*Clamp(delta,-1,1)),.05f,80);
    }
    float level(int index, float wave) const {
        return wave*Clamp(1+sum[levelDest+index],0,2);
    }
    void advance(const Controls& p, float e1, float e2, float l1, float l2, float randomNote, float vel) {
        const float sources[]={0,e1,e2,l1,l2,vel*e1,vel*e2,randomNote,smooth.advance(p[SmoothRate]),vel};
        static_assert(sizeof(sources)/sizeof(float)==sizeof(routeSources)/sizeof(*routeSources));
        float depth[slots];
        for (int i=0;i<slots;++i) depth[i]=Clamp(p[slotId(i)+2]+sum[depthDest+i],-1,1);
        for (float& x:sum) x=0;
        running=true;
        for (int i=0;i<slots;++i) {
            const int first=slotId(i);
            const int source=int(p[first]);
            if (!source || depth[i]==0) continue;
            const int dest=int(p[first+1]);
            float x=sources[source];
            const float amount=depth[i]*p[Motion];
            if (dest==ampDest) {
                // Tremolo can close the gate but never boost the patch. Positive
                // depth follows the source; negative depth inverts that contour.
                if (source==3 || source==4 || source==7 || source==8) x=.5f*(1+Clamp(x,-1,1));
                sum[dest]+=amount>0 ? amount*(x-1) : amount*x;
            } else sum[dest]+=amount*x;
        }
    }
};
} // namespace rift
