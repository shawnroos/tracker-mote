#pragma once
#include "modulation.h"
#include "decimator.h"
#include "interaction.h"

namespace rift {
struct Lane {
    Oscillator a, b;
    Link link;
    Stereo panA, panB;
    float dicePitch=0, diceScan=0, scanOffset=0;
    static Stereo pan(float x) {
        x = Clamp(x,-1,1);
        return {skan::Sqrt(.5f-.5f*x),skan::Sqrt(.5f+.5f*x)};
    }
    void trigger(int mode, skan::Rng& rng, bool cold) {
        if (cold) link.restart();
        dicePitch = 2*rng.GetFloat()-1;
        diceScan = 2*rng.GetFloat()-1;
        if (cold || mode==4) {
            a.phase = b.phase = a.modPhase = b.modPhase = 0;
            if (mode && mode!=4) {
                a.phase = rng.GetFloat(); b.phase = rng.GetFloat();
            }
        }
    }
    void prepare(const Controls& p, const float* v, const UserTable* users, float key,
                 float side, int n, skan::Rng& rng, unsigned tick) {
        const int mode=int(p[Mode]);
        const float amount = p[Spread];
        float detune = .48f * side;
        scanOffset = 0;
        if (mode==2 || mode==3) {
            const bool fast = mode==3;
            if (fast || (tick%23)==0) {
                a.drift = 2*rng.GetFloat()-1;
                b.drift = 2*rng.GetFloat()-1;
            }
            detune = a.drift*(fast ? 4.f : .33f);
            scanOffset = b.drift*.09f*amount;
        } else if (mode==5) {
            detune = .09f*side;
            scanOffset = .5f*side*amount;
        } else if (mode==6) {
            detune = dicePitch*.72f;
            scanOffset = diceScan*.5f*amount;
        }
        const float width = side * p[Width];
        panA = pan(p[PanA]+width)*(1.f/n);
        panB = pan(p[PanB]+width)*(1.f/n);
        a.prepare(p,TableA,users[0],key+amount*detune,v[EdgeA],v[TuneA]);
        b.prepare(p,TableB,users[1],key+amount*detune,v[EdgeB],v[TuneB]);
    }
};

template<int Factor=1> struct Ramp {
    float x=0, delta=0;
    void set(float end, bool first=false) {
        if (first) x=end;
        delta=(end-x)/(quantum*Factor);
    }
    float next() { return x+=delta; }
};

struct Voice {
    Lane lanes[3]{};
    MotionState motion;
    Filter filterA, filterB;
    skan::Rng rng;
    float note=60, key=60, velocity=0, subPhase=0;
    float dcL=0, dcR=0;
    unsigned ticks=0;
    Ramp<> gain, blend, sub;
    Ramp<oscFactor> posA, posB, shapeA, shapeB, edgeA, edgeB;
    Ramp<oscFactor> cross, back, wet, feedback;
    [[no_unique_address]] Downsample<oscFactor> decimator;
    int previousCopies=0, previousDelay=0;
    Lock previousSync=Lock::Off;
    int previousFxA=0, previousFxB=0;
    bool active() const { return motion.amp.stage!=Envelope::Idle; }

    void start(const Controls& p, int midi, float vel, bool overlap) {
        const bool cold = !active();
        const bool connected = !cold && overlap && p[Legato];
        note = float(midi);
        velocity = Clamp(vel,0,1);
        if (!connected) {
            key=note;
            for (auto& lane : lanes) lane.trigger(int(p[Mode]),rng,cold);
        }
        if (cold) {
            ticks=0;
            decimator={};
            filterA={}; filterB={};
            dcL=dcR=subPhase=gain.x=0;
        }
        motion.trigger(p,rng,connected);
    }
    static float output(float x, float& dc) {
        dc += .0018f*(x-dc);
        return skan::SoftLimit(x-dc);
    }

    void block(const Controls& p, const UserTable* users, float* left, float* right,
               float bend, float bpm, CombMemory* history) {
        const float amp = motion.advance(p,bpm,rng,velocity);
        const float* v = motion.value;
        key += (note-key)*Clamp(quantum/(rate*p[Glide]),0,1);
        const float pitch = key + bend + v[Pitch];
        const int n = p[Mode] ? 2+int(p[Copies]) : 1;
        for (int i=0; i<n; ++i) {
            if (i>=previousCopies) lanes[i].link.restart();
            const float side = n==1 ? 0 : (2.f*i/(n-1) - 1);
            lanes[i].prepare(p,v,users,pitch,side,n,rng,ticks);
        }
        previousCopies=n;
        const Interaction settings{Coupling(int(p[CrossMode])),Lock(int(p[Sync])),
            Operator(int(p[Combine])),p[SyncSet],int(v[Delay]+.5f)};
        // Blend old and new taps when a delay step changes on a held note.
        const int oldDelay=ticks ? previousDelay : settings.delay;
        previousDelay=settings.delay;
        if (settings.sync!=previousSync) {
            for (auto& lane : lanes) lane.link.reverse=false;
            previousSync=settings.sync;
        }
        const float track = (key-60)*p[KeyTrack]/106.8f;
        filterA.prepare(p,TypeA,v[CutA]+track,v);
        filterB.prepare(p,TypeB,v[CutB]+track,v);
        gain.set(amp*p[Volume]*mix(1,velocity,p[Velocity]));
        const bool first = ticks++ == 0;
        posA.set(v[PosA],first); posB.set(v[PosB],first);
        const int fxA=int(p[FxA]), fxB=int(p[FxB]), route=int(p[Route]);
        // A mode change switches units: never ramp a warp depth into a pulse width.
        const bool newA=first || previousFxA!=fxA, newB=first || previousFxB!=fxB;
        shapeA.set(shapeRange(fxA,v[ShapeA]),newA);
        shapeB.set(shapeRange(fxB,v[ShapeB]),newB);
        edgeA.set(edgeRange(fxA,v[EdgeA]),newA);
        edgeB.set(edgeRange(fxB,v[EdgeB]),newB);
        previousFxA=fxA; previousFxB=fxB;
        cross.set(couplingRange(settings.mode,v[Cross]),first);
        back.set(couplingRange(settings.mode,v[Return]),first);
        wet.set(v[Wet],first); feedback.set(feedbackRange(v[Feedback]),first);
        blend.set(v[Mix],first); sub.set(p[Sub],first);
        const float subStep = Clamp(440*SemitonesToRatio(pitch-81-12*p[Octave]),1,16000)/rate;
        for (int j=0; j<quantum; ++j) {
            Buses samples[oscFactor];
            for (int s=0;s<oscFactor;++s) {
                const float pa=posA.next(), pb=posB.next(), sa=shapeA.next(), sb=shapeB.next();
                const float ea=edgeA.next(), eb=edgeB.next(), depth=cross.next(), send=back.next();
                const float amount=wet.next(), fb=feedback.next();
                Stereo a{}, b{};
                for (int i=0; i<n; ++i) {
                    auto& lane=lanes[i];
                    // Keep one output frame of reciprocal delay at every internal rate.
                    // Both taps are post oscillator FX but before the mixer and filters.
                    auto& link=lane.link;
                    const Bend toB(settings.mode,send*link.returnSignal());
                    const float y=lane.b.tick(fxB,pb-lane.scanOffset+toB.scan,sb,eb,toB.speed,toB.phase);
                    link.synchronize(lane.a,settings,lane.b.crossed,y);
                    Bend toA(settings.mode,depth*y);
                    if (link.reverse) toA.speed*=1-2*settings.syncSet;
                    float tap=link.delayed(settings.delay*oscFactor);
                    if (settings.delay!=oldDelay && motion.routes.running) {
                        const float t=float(j*oscFactor+s+1)/(quantum*oscFactor);
                        tap=mix(link.delayed(oldDelay*oscFactor),tap,t);
                    }
                    // The 0.6 ARM loop rounded the product before adding phase.
                    // A fused multiply-add here changes chaotic feedback within a few cycles.
                    float offset=fb*tap;
#if defined(__arm__) && defined(__GNUC__)
                    asm("" : "+t"(offset)); // Keep that rounding without a stack spill.
#endif
                    toA.phase+=offset;
                    const float x=lane.a.tick(fxA,pa+lane.scanOffset+toA.scan,sa,ea,toA.speed,toA.phase);
                    link.store(x,y);
                    a = a + lane.panA*mix(x,combine(settings.op,x,y),amount);
                    b = b + lane.panB*y;
                }
                samples[s]={a,b};
            }
            auto [a,b]=decimator.process(samples);
            const float balance=blend.next();
            a = a*(1-balance);
            b = b*balance;
            const float fundamental = sine(subPhase);
            const float low = sub.next()*.58f*mix(fundamental,
                skan::SoftLimit(3*fundamental),p[Tone]);
            subPhase += subStep;
            if (subPhase>=1) subPhase-=1;
            const float aligned=decimator.align(low);
            const Stereo bass{aligned,aligned};
            Stereo out;
            if (route==0) out = filterA.tick(a+bass*.5f,history[0]) + filterB.tick(b+bass*.5f,history[1]);
            else if (route==1) out = filterB.tick(filterA.tick(a+b+bass,history[0]),history[1]);
            else out = (filterA.tick(a+b+bass,history[0])+filterB.tick(a+b+bass,history[1]))*.5f;
            const float level=gain.next();
            left[j] = output(out.l,dcL)*level;
            right[j] = output(out.r,dcR)*level;
        }
    }
};

struct Engine {
    Controls p;
    Voice voice;
    CombMemory history[2];
    uint32_t seed;
    explicit Engine(int index=0) : seed(0x86e31u + unsigned(index)*2654435761u) { seedVoice(); }
    void seedVoice() {
        voice.rng.Seed(seed);
        voice.motion.noteRng.Seed(seed ^ 0xaba54d93u);
        voice.motion.routes.smooth.rng.Seed(seed ^ 0x7193bda5u);
    }
    void reset() { voice = {}; seedVoice(); }
    void start(int note, float velocity, bool legato) { voice.start(p,note,velocity,legato); }
    void stop() { voice.motion.stop(); }
    bool active() const { return voice.active(); }
    void render(float* left, float* right, int n, const UserTable* users, float bend, float bpm) {
        if (!skan::IsFinite(bpm) || bpm<=0) bpm=120;
        if (!skan::IsFinite(bend)) bend=0;
        for (int j=0; j<n; j+=quantum) {
            if (!active()) {
                for (; j<n; ++j) left[j]=right[j]=0;
                return;
            }
            voice.block(p,users,left+j,right+j,Clamp(bend,-48,48),Clamp(bpm,20,400),history);
        }
    }
};
} // namespace rift
