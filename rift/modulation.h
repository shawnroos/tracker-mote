#pragma once
#include "routes.h"

namespace rift {
struct Envelope {
    enum Stage { Idle, Rise, Fall, Hold, Tail } stage = Idle;
    float level = 0, start = 0, elapsed = 0;

    void enter(Stage next) { stage = next; start = level; elapsed = 0; }
    void release() { if (stage!=Idle && stage!=Tail) enter(Tail); }
    float advance(const Controls& p, int first, bool loop) {
        if (stage == Idle) return 0;
        if (stage == Hold) return level = p[first+2];
        const bool rising = stage == Rise;
        const bool falling = stage == Fall;
        const float seconds = p[first + (rising ? 0 : falling ? 1 : 3)];
        elapsed += (quantum/rate) / seconds;
        const float t = Clamp(elapsed,0,1);
        const float goal = rising ? 1 : falling ? p[first+2] : 0;
        level = mix(start,goal,rising ? t : 1-(1-t)*(1-t));
        if (t >= 1) {
            level = goal;
            enter(rising ? Fall : falling ? (loop ? Tail : Hold) : (loop ? Rise : Idle));
        }
        return level;
    }
};

struct Lfo {
    float phase = 0, held = 0;
    void start(skan::Rng& rng) { phase = 0; held = 2*rng.GetFloat()-1; }
    float advance(const Controls& p, int first, float bpm, skan::Rng& rng, const RouteState& routes) {
        const int clock = int(p[first+2]);
        const float hz = routes.speed(first==L1Wave ? 0 : 1, clock ? bpm * ratios[clock]/60 : p[first+1]);
        phase += (quantum/rate) * hz;
        if (phase >= 1) {
            phase = wrap(phase);
            held = 2*rng.GetFloat()-1;
        }
        switch (int(p[first])) {
        case 0: return sine(phase);
        case 1: return 1-4*Abs(phase-.5f);
        case 2: return 2*phase-1;
        case 3: return phase<.5f ? 1 : -1;
        default: return held;
        }
    }
};

struct MotionState {
    Envelope amp, env1, env2;
    Lfo lfo1, lfo2;
    RouteState routes;
    skan::Rng noteRng; // Never advance unison or Hold LFO randomness.
    float randomNote = 0;
    bool gate = false;
    float value[Matrix]{};

    void trigger(const Controls& p, skan::Rng& rng, bool connected) {
        gate = true;
        if (!connected || p[RandomTrigger]) randomNote = 2*noteRng.GetFloat()-1;
        if (!connected || p[SmoothTrigger]) routes.smooth.trigger();
        if (connected) return;
        routes.clear();
        amp.enter(Envelope::Rise);
        env1.enter(Envelope::Rise);
        env2.enter(Envelope::Rise);
        if (p[L1Retrig]) lfo1.start(rng);
        if (p[L2Retrig]) lfo2.start(rng);
    }
    void stop() {
        gate = false;
        amp.release(); env1.release(); env2.release();
    }
    float advance(const Controls& p, float tempo, skan::Rng& rng, float velocity) {
        const float e1 = env1.advance(p,E1Attack,gate && p[E1Loop]);
        const float e2 = env2.advance(p,E2Attack,gate && p[E2Loop]);
        const bool active=p.activeRoutes && p[Motion]>0;
        if (!active) routes.clear();
        const float l1 = routes.level(0,lfo1.advance(p,L1Wave,tempo,rng,routes));
        const float l2 = routes.level(1,lfo2.advance(p,L2Wave,tempo,rng,routes));
        if (active) routes.advance(p,e1,e2,l1,l2,randomNote,velocity);
        const float sources[] = {e1, e2, l1, l2};
        const float ve1 = velocity*e1, ve2 = velocity*e2;
        for (int i=0; i<targetCount; ++i) {
            const auto& dest = targets[i];
            // Preserve 0.2 accumulation order, including FP contraction.
            float delta = 0;
            for (int s=0; s<4; ++s) delta += sources[s]*p[sendId(i,s)];
            delta += ve1*p[sendId(i,4)];
            delta += ve2*p[sendId(i,5)];
            delta += randomNote*p[sendId(i,6)];
            const auto& spec = specs[dest.id];
            float position=p[dest.id]+delta*dest.range*p[Motion];
            if (active) position+=routes.sum[i]*dest.range;
            value[dest.id]=Clamp(position,spec.low,spec.high);
        }
        for (int i=0;i<extraCount;++i) {
            const auto knob=extraKnobs[i];
            const auto& spec=specs[knob.id];
            value[knob.id]=Clamp(p[knob.id]+routes.sum[targetCount+i]*knob.span,spec.low,spec.high);
        }
        return amp.advance(p,Attack,false)*Clamp(1+routes.sum[ampDest],0,1);
    }
};
} // namespace rift
