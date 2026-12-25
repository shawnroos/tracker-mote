#pragma once
#include "controls.h"

namespace rift {
struct Stereo {
    float l=0, r=0;
    Stereo operator+(Stereo b) const { return {l+b.l,r+b.r}; }
    Stereo operator*(float w) const { return {l*w,r*w}; }
};

// The large buffers live outside Voice so neither a reset nor a note-on
// needs to zero them. Comb::filled is the validity boundary for both taps.
struct CombMemory {
    static constexpr int size=1280;
    static_assert(size > rate/35+2);
    struct Frame { int16_t l,r; } samples[size];
};

struct Comb {
    int cursor=0, filled=0;
    float delay=0, step=0;
    Stereo damped;

    void tune(float hz) {
        const float target=rate/hz;
        if (!filled) delay=target;
        step=(target-delay)/quantum;
    }
    Stereo tap(const CombMemory& memory, int age) const {
        if (age>filled) return {};
        const auto& frame=memory.samples[cursor-age+(cursor<age ? CombMemory::size : 0)];
        return {frame.l/32768.f,frame.r/32768.f};
    }
    Stereo tick(Stereo x, CombMemory& memory, float feedback, float damping) {
        delay+=step;
        const int n=int(delay);
        const float fraction=delay-n;
        const Stereo past=tap(memory,n)*(1-fraction)+tap(memory,n+1)*fraction;
        damped=damped*damping+past*(1-damping);
        const Stereo loop=x+damped*feedback;
        memory.samples[cursor]={int16_t(skan::SoftLimit(loop.l)*32767),
                                int16_t(skan::SoftLimit(loop.r)*32767)};
        if (++cursor==CombMemory::size) cursor=0;
        if (filled<CombMemory::size) ++filled;
        return (x+past*(feedback<0 ? -.94f : .94f))*.65f;
    }
};

// Trapezoidal state-variable section. Only the state is duplicated for stereo.
struct Section {
    struct State { float band=0, low=0; };
    float g=0, k=0, norm=0;
    void tune(float hz, float loss) {
        g=skan::TanPi(hz/rate);
        k=loss;
        norm=1/(1+g*(g+k));
    }
    float process(float x, State& s, int type) const {
        const float high=(x-s.low-(k+g)*s.band)*norm;
        const float band=g*high+s.band;
        const float low=g*band+s.low;
        s.band=2*band-s.band;
        s.low=2*low-s.low;
        return type==1 ? low : type==2 ? band : type==3 ? high : high+low;
    }
};

struct Filter {
    struct Channel {
        Section::State state[3]{};
        float poles[8]{};
        float previous=0;
    } left, right;
    Comb comb;
    Section section[3];
    int type=0, stages=1;
    float drive=0, pole=0, feedback=0, scale=0;

    void vowels(float position, float resonance) {
        // First three formant centres of U, O, A, E, I. Position moves the
        // centres independently rather than transposing the whole bank.
        constexpr float centres[][3]={{320,790,2250},{480,900,2450},{780,1210,2580},
                                      {520,1920,2650},{290,2350,3050}};
        const float t=4*position;
        const int j=t>=4 ? 3 : int(t);
        const float loss=.42f-.35f*resonance;
        for (int i=0;i<=stages;++i) {
            const float start=centres[j][i];
            section[i].tune(start+(t-j)*(centres[j+1][i]-start),loss);
        }
        scale=1.55f*skan::Sqrt(loss);
    }
    void prepare(const Controls& p, int first, float cutoff, const float* modulated=nullptr) {
        const int nextType=int(p[first]);
        const int nextStages=int(p[first+4])+1;
        if (type!=nextType || stages!=nextStages) {
            left={}; right={}; comb={};
            type=nextType; stages=nextStages;
        }
        if (!type) return;
        const float position=Clamp(cutoff,0,1);
        const float* values=modulated ? modulated : p.v;
        const float res=values[first+2];
        drive=values[first+3]*4;
        if (type==Vowel) { vowels(position,res); return; }
        const float hz=35*skan::FastPow2(position*8.9f);
        if (type==CombPlus || type==CombMinus) {
            comb.tune(hz);
            feedback=(type==CombPlus ? 1.f : -1.f)*(.06f+.90f*res);
        } else if (type==Ladder || type==Phaser) {
            const float g=skan::TanPi(hz/rate);
            pole=g/(1+g);
            if (type==Phaser) { feedback=.87f*res; return; }
            feedback=3.82f*res;
            const float square=pole*pole;
            scale=1/(1+feedback*(stages==1 ? square : square*square));
        } else {
            section[0].tune(hz,1.85f-(stages==2 ? 1.44f : 1.62f)*res);
        }
    }
    float ladder(float x, Channel& c) const {
        // Solve the linear part of the two/four-pole feedback loop for
        // this sample before saturating the input to the cascade.
        float history=0;
        for (int i=0;i<2*stages;++i) history=history*pole+c.poles[i];
        float y=skan::SoftLimit((x*(1+drive)-feedback*(1-pole)*history)*scale);
        for (int i=0;i<2*stages;++i) {
            const float delta=(y-c.poles[i])*pole;
            y=c.poles[i]+delta;
            c.poles[i]=y+delta;
        }
        return y*(1+.56f*feedback);
    }
    float phase(float x, Channel& c) const {
        float y=x+feedback*skan::SoftLimit(c.previous);
        for (int i=0;i<4*stages;++i) {
            const float delta=(y-c.poles[i])*pole;
            const float low=c.poles[i]+delta;
            c.poles[i]=low+delta;
            y=2*low-y;
        }
        c.previous=y;
        return (x+y)*.57f;
    }
    float process(float x, Channel& c) const {
        if (type==Ladder) return ladder(x,c);
        if (type==Phaser) return phase(x,c);
        if (type==Vowel) {
            float y=section[0].process(x,c.state[0],2)+.82f*section[1].process(x,c.state[1],2);
            if (stages==2) y+=.55f*section[2].process(x,c.state[2],2);
            return y*scale;
        }
        for (int i=0;i<stages;++i) x=section[0].process(x,c.state[i],type);
        return x;
    }
    Stereo tick(Stereo x, CombMemory& memory) {
        if (!type) return x;
        if (drive>0 && type!=Ladder)
            x={skan::SoftLimit(x.l*(1+drive)),skan::SoftLimit(x.r*(1+drive))};
        if (type==CombPlus || type==CombMinus)
            return comb.tick(x,memory,feedback,stages==1 ? .06f : .62f);
        return {process(x.l,left),process(x.r,right)};
    }
};
} // namespace rift
