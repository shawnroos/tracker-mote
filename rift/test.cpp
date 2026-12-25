#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>
#include <set>
#include <vector>
#include <string_view>
#include "engine.h"

using namespace rift;
using Audio = std::array<float,128>;

static Audio render(Engine& e, float bpm=120, float bend=0) {
    Audio l{}, r{};
    const UserTable users[2]{};
    e.render(l.data(),r.data(),128,users,bend,bpm);
    for (int i=0; i<128; ++i) {
        assert(std::isfinite(l[i]) && std::isfinite(r[i]));
        assert(std::abs(l[i])<1 && std::abs(r[i])<1);
    }
    return l;
}

static void tables() {
    for (int size=128; size<=2048; size*=2) {
        std::vector<int16_t> data(2*size);
        data[0]=8192; data[size]=-8192; data.back()=16384;
        const auto t=Table::select(userTableId,{data.data(),unsigned(data.size())},size,440);
        assert(t.read(0,0)==.25f && t.read(0,1)==-.25f && t.read(0,.5f)==0);
        assert(t.read(1,0)==.25f && t.read(0,1.5f)==0 && t.read(0,-1)==-.25f);
        assert(t.read(1-.5f/size,1)==.125f);
        for (unsigned n : {0u,unsigned(size),unsigned(2*size-1),unsigned(257*size)})
            assert(Table::select(userTableId,{data.data(),n},size,440).data==
                   Table::select(0,{},size,440).data);
    }
    // At each mip boundary both sides must converge to the same waveform.
    static_assert(userTableId==10 && factories==13);
    for (int id=0; id<=factories; ++id) {
        if (id==userTableId) continue;
        assert(Table::select(id,{},1024,65).data==bank[id-(id>userTableId)]);
        for (auto level : levels) {
            if (level.limit==1) continue;
            const float hz=21000.f/level.limit;
            auto a=Table::select(id,{},1024,hz-.01f);
            auto b=Table::select(id,{},1024,hz+.01f);
            assert(a.nextLength==b.length && a.length>b.length-1);
            for (int j=0; j<128; ++j)
                assert(Abs(a.read(j/128.f,.63f)-b.read(j/128.f,.63f))<.001f);
        }
        for (int i=0; i<=64; ++i) {
            auto t=Table::select(id,{},1024,65);
            float power=0;
            for (int j=0; j<256; ++j) {
                float x=t.read(j/256.f,i/64.f);
                power+=x*x;
            }
            assert(power/256>.006f);
        }
    }
    // A single table scan, before any effects or coupling, must move power
    // above the fifth harmonic even after a high note drops the top mip.
    for (int id=userTableId+1; id<=factories; ++id) {
        for (float hz : {220.f, 523.f}) {
            auto t=Table::select(id,{},1024,hz);
            auto upperShare=[&](float scan) {
                double total=0, upper=0;
                for (int h=1; h<=48; ++h) {
                    double x=0, y=0;
                    for (int j=0; j<256; ++j) {
                        const double angle=6.283185307179586*h*j/256;
                        const double sample=t.read(j/256.f,scan);
                        x+=sample*std::cos(angle); y+=sample*std::sin(angle);
                    }
                    total+=x*x+y*y;
                    if (h>5) upper+=x*x+y*y;
                }
                return upper/total;
            };
            assert(upperShare(0)<.2 && upperShare(1)>.45);
        }
    }
    puts("PASS 13 factory scans, 3 acoustic harmonic migrations, 5 user frame sizes and pitch boundaries");
}

static Audio probe(int id, float value, bool hidden=false) {
    Engine e;
    if (hidden) {
        e.p.set(Mix,0); e.p.set(Cross,0); e.p.set(Return,0); e.p.set(Wet,0); e.p.set(Motion,0);
    }
    e.p.set(id,value);
    e.start(47,.85f,false);
    for (int i=0; i<12; ++i) render(e);
    return render(e);
}

static void isolation() {
    // B is muted in the mix. Without either cross path B's table cannot affect A.
    assert(probe(TableB,2,true)==probe(TableB,8,true));
    assert(probe(Cross,0,true)!=probe(Cross,.7f,true));
    assert(probe(Wet,0,true)!=probe(Wet,1,true));
    for (int id : {TableA,TableB,FxA,FxB,Route,Mode,TypeA,TypeB,CrossMode,Combine}) {
        std::set<Audio> outputs;
        for (int i=0; i<=specs[id].high; ++i) {
            if ((id==TableA || id==TableB) && i==userTableId) continue;
            assert(outputs.insert(probe(id,i)).second);
        }
    }
    Engine e;
    e.p.set(Legato,1); e.start(38,1,false);
    for (int i=0; i<30; ++i) render(e);
    e.start(62,1,true);
    assert(e.voice.motion.amp.stage!=Envelope::Rise);
    render(e);
    assert(e.voice.key>38 && e.voice.key<62);
    e.stop(); int done=0;
    while (e.active() && done<100) { render(e); ++done; }
    assert(done==32 && !e.active() && render(e)==Audio{});
    e.reset(); e.start(62,1,false);
    assert(render(e,80)!=Audio{});
    puts("PASS hidden modulator, distinct tables/FX/filters/routes/unison, legato and release to silence");
}

static void links() {
    Link link;
    for (int i=1; i<=130; ++i) link.store(float(i),0);
    assert(link.delayed(1)==130 && link.delayed(64)==67);
    link.restart();
    assert(link.delayed(1)==0 && link.delayed(64)==0);
    assert(Bend(Coupling::ThroughZero,-.125f).speed==0);
    assert(Bend(Coupling::ThroughZero,-.2f).speed<0);
    assert(Bend(Coupling::XFM,-1).speed>0);
    Oscillator a;
    a.phase=.125f;
    a.step=.25f/oscFactor;
    a.table=Table::select(0,{},1024,100);
    bool wrapped=false;
    for (int i=0;i<oscFactor;++i) {
        a.tick(0,0,0,0,-1,0);
        wrapped |= a.crossed;
    }
    assert(wrapped && a.phase==.875f);
    Interaction scene{Coupling::Off,Lock::Threshold,Operator::Mix,.7f,1};
    link.synchronize(a,scene,false,.2f);
    assert(a.phase==.875f);
    link.synchronize(a,scene,false,.5f);
    assert(a.phase==0);
    scene.sync=Lock::Reverse;
    link.synchronize(a,scene,true,.2f);
    assert(link.reverse);
    link.synchronize(a,scene,true,.2f);
    assert(!link.reverse);
    // Same initialization, but changing the return leg must affect A, even with B muted.
    for (int mode=1; mode<=4; ++mode) {
        Engine first, second;
        for (auto* e : {&first,&second}) {
            e->p.set(Mix,0); e->p.set(Wet,0); e->p.set(Feedback,0);
            e->p.set(CrossMode,mode); e->p.set(Return,0); e->start(47,1,false);
        }
        second.p.set(Return,.65f);
        assert(render(first)!=render(second));
    }
    puts("PASS bidirectional modulation, signed frequency, sync crossings and history isolation");
}

// Screen for a playable change of periodicity, not a loudness increase. Same note,
// static frames, no random source, no direct B output, drive, ring or filtering.
static float repetition(float depth) {
    Engine e;
    e.p.set(Motion,0); e.p.set(Sub,0); e.p.set(Mix,0); e.p.set(Wet,0);
    e.p.set(FxA,0); e.p.set(FxB,0); e.p.set(TypeA,0); e.p.set(TypeB,0);
    e.p.set(TableB,7); e.p.set(TuneB,13.7f); e.p.set(PosA,.58f);
    e.p.set(CrossMode,3); e.p.set(Cross,depth); e.p.set(Return,depth);
    e.p.set(Feedback,.45f*depth); e.p.set(Sustain,1);
    e.start(57,1,false);
    for (int i=0; i<20; ++i) render(e);
    std::vector<float> x;
    for (int i=0; i<32; ++i) {
        Audio frame=render(e);
        x.insert(x.end(),frame.begin(),frame.end());
    }
    float best=0;
    for (int lag=150; lag<=450; ++lag) {
        double xy=0, xx=0, yy=0;
        for (int i=0; i<3500; ++i) {
            xy+=x[i]*x[i+lag]; xx+=x[i]*x[i]; yy+=x[i+lag]*x[i+lag];
        }
        assert(xx>1 && yy>1);
        best=std::max(best,float(xy/std::sqrt(xx*yy)));
    }
    return best;
}

static void ranges() {
    for (int fx=0; fx<=3; ++fx) {
        float lastShape=0, lastEdge=0;
        for (int i=0; i<=1000; ++i) {
            const float x=i*.001f, shape=shapeRange(fx,x), edge=edgeRange(fx,x);
            assert(shape>=lastShape && edge>=lastEdge);
            assert(x>.25f || shape==x);
            assert((x>.2f && fx>=2) || edge==x);
            if (fx==2) assert(.5f-.46f*shape>.008f);
            lastShape=shape; lastEdge=edge;
        }
    }
    assert(shapeRange(1,1)==2 && shapeRange(3,1)>3);
    assert(edgeRange(2,1)==2 && edgeRange(3,1)==2);
    assert(feedbackRange(.06f)==.06f && feedbackRange(-.2f)<-.55f);
    for (auto mode : {Coupling::XFM,Coupling::ThroughZero,Coupling::Phase,Coupling::Scan}) {
        assert(couplingRange(mode,.2f)==.2f);
        assert(couplingRange(mode,-1)==-couplingRange(mode,1));
        assert(couplingRange(mode,1)==(mode==Coupling::XFM ? 2 : 3));
    }
    puts("PASS extended ranges, original low settings, signed coupling, pulse bounds and FM ratios");
}

static void expressionSources() {
    Engine e(2);
    for (int i=Matrix;i<count;++i) e.p.set(i,0);
    e.p.set(Motion,1); e.p.set(Velocity,0); e.p.set(Legato,1);
    e.p.set(PosA,.5f); e.p.set(PosB,.5f); e.p.set(Wet,.5f);
    e.p.set(sendId(targetIndex(PosA),4),.4f);
    e.p.set(sendId(targetIndex(PosB),5),-.4f);
    e.p.set(sendId(targetIndex(Wet),6),.3f);
    auto& m = e.voice.motion;
    auto check = [&](float velocity) {
        render(e);
        assert(Abs(m.value[PosA]-(.5f+.4f*velocity*m.env1.level))<1e-6f);
        assert(Abs(m.value[PosB]-(.5f-.4f*velocity*m.env2.level))<1e-6f);
        assert(Abs(m.value[Wet]-(.5f+.3f*m.randomNote))<1e-6f);
    };
    e.start(51,.25f,false);
    const float first=m.randomNote;
    for (int i=0;i<23;++i) check(.25f);
    assert(first==m.randomNote && first!=0);
    e.start(46,.93f,true); // Gate retains the draw, but tracks new velocity.
    check(.93f);
    assert(first==m.randomNote && m.env1.stage!=Envelope::Rise);
    e.p.set(RandomTrigger,1);
    e.start(49,.5f,true);
    check(.5f);
    const float second=m.randomNote;
    assert(first!=second && m.env1.stage!=Envelope::Rise);
    e.stop(); check(.5f);
    assert(second==m.randomNote);
    e.reset(); e.start(51,.25f,false);
    assert(first==m.randomNote);
    Engine other(3);
    other.start(51,.25f,false);
    assert(first!=other.voice.motion.randomNote);
    std::set<float> draws;
    for (int i=0;i<64;++i) {
        e.start(51,1,false);
        draws.insert(m.randomNote);
    }
    assert(draws.size()==64 && *draws.begin()>=-1 && *draws.begin()<0 &&
           *draws.rbegin()>0 && *draws.rbegin()<=1);
    puts("PASS signed velocity envelopes, per-note random, gate/legato, release and voice seeds");
}

// Check the actual transfer functions, not just that mode labels differ.
static float response(int model, int slope, float position, float hz) {
    Controls p;
    p.set(TypeA,model); p.set(SlopeA,slope); p.set(DriveA,0);
    p.set(ResA,model==Phaser ? 0 : .82f);
    Filter f;
    CombMemory memory;
    double power=0;
    for (int i=0;i<8192;++i) {
        if (i%quantum==0) f.prepare(p,TypeA,position);
        const float x=.04f*std::sin(6.283185307179586*hz*i/rate);
        const auto y=f.tick({x,0},memory);
        assert(y.r==0 && std::isfinite(y.l));
        if (i>=4096) power+=y.l*y.l;
    }
    return std::sqrt(power/4096);
}

static void filterModels() {
    const float pos=skan::FastLog2(441.f/35)/8.9f;
    assert(response(Ladder,1,pos,100)>10*response(Ladder,1,pos,1800));
    assert(response(Ladder,0,pos,1800)>3*response(Ladder,1,pos,1800));
    assert(response(CombPlus,0,pos,441)>5*response(CombMinus,0,pos,441));
    assert(response(CombMinus,0,pos,220.5f)>5*response(CombPlus,0,pos,220.5f));
    // Isolate F2: U's third band (2250 Hz) is close to I's second (2350).
    assert(response(Vowel,0,1,2350)>3*response(Vowel,0,0,2350));
    assert(response(Vowel,0,0,790)>3*response(Vowel,0,1,790));
    assert(response(Vowel,1,0,2250)>3*response(Vowel,0,0,2250));
    assert(response(Phaser,0,pos,441)>10*response(Phaser,0,pos,182.7f));
    Controls p;
    CombMemory memory;
    for (int model=Ladder;model<=Phaser;++model) {
        Filter f;
        p.set(TypeB,model); p.set(DriveB,1); p.set(ResB,1);
        for (int j=0;j<500;++j) {
            p.set(SlopeB,(j/250)%2);
            f.prepare(p,TypeB,j%2);
            for (int i=0;i<quantum;++i) {
                const auto y=f.tick({i==0 ? 1.f : -.3f,0},memory);
                assert(std::isfinite(y.l) && Abs(y.l)<25 && y.r==0);
            }
        }
        // A model change and then a new cold filter both invalidate all
        // previous delay taps, including when the delay lengthens mid-note.
        for (int restart=0;restart<2;++restart) {
            if (restart) f={};
            p.set(TypeB,0); f.prepare(p,TypeB,0);
            p.set(TypeB,CombPlus); f.prepare(p,TypeB,1);
            for (int j=0;j<1500;++j) {
                if (j==quantum) f.prepare(p,TypeB,0);
                if (j==2*quantum) f.prepare(p,TypeB,0);
                auto y=f.tick({},memory);
                assert(y.l==0 && y.r==0);
            }
            f.tick({1,1},memory);
        }
    }
    puts("PASS ladder slopes, comb polarity, vowel bands, phaser notch, extremes, stereo and stale taps");
}

static void routeTests() {
    auto assign=[](Controls& p,int row,int source,int dest,float depth) {
        p.set(slotId(row),source); p.set(slotId(row)+1,dest); p.set(slotId(row)+2,depth);
    };
    auto audio=[&](const char* name,float depth) {
        Engine e;
        for (int i=Matrix;i<SmoothTrigger;++i) e.p.set(i,0);
        e.p.set(TypeA,1); e.p.set(TypeB,1); e.p.set(Route,0);
        e.p.set(Feedback,.19f); e.p.set(Delay,9); e.p.set(Volume,.35f);
        for (int i=0;i<destinationCount;++i)
            if (std::string_view(destinationName(i))==name) assign(e.p,7,9,i,depth);
        assert(e.p.activeRoutes==128);
        e.start(50,.8f,false);
        for (int i=0;i<7;++i) render(e);
        return render(e);
    };
    for (const char* name:{"A Tune","B Tune","Feedback","Delay","A Res","B Res","A Drive","B Drive","Amp"})
        assert(audio(name,0)!=audio(name,-.25f));
    Engine e;
    e.p.set(Motion,1); e.p.set(Legato,1); e.p.set(SmoothTrigger,0);
    e.p.set(L1Clock,0); e.p.set(L1Rate,2); e.p.set(L2Clock,5);
    assign(e.p,0,9,rateDest,.5f);          // 2 Hz * 2^3 → 16 Hz
    assign(e.p,1,9,depthDest,-.25f);       // subsequent blocks: 2 Hz * 2^1.5
    assign(e.p,2,9,levelDest,-1);
    assign(e.p,3,9,rateDest+1,.5f);
    assign(e.p,4,8,targetIndex(PosA),.5f);
    e.start(50,1,false);
    auto& m=e.voice.motion;
    auto tick=[&]{m.advance(e.p,120,e.voice.rng,1);};
    tick();
    assert(Abs(m.routes.speed(0,2)-16)<.02f);
    assert(m.routes.level(0,1)==0 && m.routes.level(1,1)==1);
    assert(Abs(m.lfo2.phase-6*quantum/rate)<.00001f);
    tick();
    assert(Abs(m.lfo2.phase-54*quantum/rate)<.0001f);
    assert(Abs(m.routes.speed(0,2)-5.65685f)<.02f);
    float phase=m.routes.smooth.phase;
    e.start(51,1,true); assert(m.routes.smooth.phase==phase);
    e.p.set(SmoothTrigger,1); e.start(52,1,true); assert(m.routes.smooth.phase==0);
    e.p.set(SmoothRate,40);
    float prev=m.routes.smooth.from;
    for(int i=0;i<512;++i) {
        tick();
        const float x=2*m.routes.sum[targetIndex(PosA)];
        assert(Abs(x-prev)<.09f && Abs(x)<=1); prev=x;
    }
    e.p.set(Motion,0); tick();
    for (float x:m.routes.sum) assert(x==0);
    e.p.set(Motion,1);
    assign(e.p,0,4,rateDest,1); assign(e.p,1,3,rateDest+1,-1);
    assign(e.p,2,3,depthDest+3,1); assign(e.p,3,4,depthDest+2,-1);
    for(int i=0;i<500;++i) {
        tick();
        for(int l=0;l<2;++l) {
            const float hz=m.routes.speed(l,20);
            assert(hz>=.05f && hz<=80);
        }
    }
    for(int i=0;i<slots;++i) e.p.set(slotId(i),0);
    tick(); assert(!e.p.activeRoutes && !m.routes.running);
    for (float x:m.routes.sum) assert(x==0);
    puts("PASS new audio destinations, rate/level and slot modulation, clock, smooth retrigger, cycle bounds and bypass");
}

static void stress() {
    Engine e;
    skan::Rng rng;
    for (int i=0; i<count; ++i) {
        const float before=e.p[i];
        e.p.set(i,std::numeric_limits<float>::quiet_NaN());
        assert(e.p[i]==before);
    }
    for (int k=0; k<192; ++k) {
        e.start(k%128,.97f,false);
        for (int i=0; i<count; ++i) {
            const float x= k%4==0 ? 1 : rng.GetFloat();
            if (i>=SmoothTrigger) {
                const auto spec=routeSpec(i);
                e.p.set(i,mix(spec.low,spec.high,x));
            } else e.p.set(i,i<Matrix ? mix(specs[i].low,specs[i].high,x) : 2*x-1);
        }
        for (int i=0; i<20; ++i) render(e,40+k*2,i-10.f);
        e.stop(); render(e);
    }
    puts("PASS 192 live control changes, extreme pitch / resonance, bends and tempos");
}

static void rateChecks() {
    Link link;
    for (int i=0;i<161*oscFactor;++i) {
        assert(link.returnSignal()==float(i<oscFactor ? 0 : i-oscFactor+1));
        assert(link.delayed(64*oscFactor)==float(i<64*oscFactor ? 0 : i-64*oscFactor+1));
        link.store(i+1,0);
    }
    link.restart();
    assert(link.returnSignal()==0 && link.delayed(64*oscFactor)==0);
    using Converter=Downsample<oscFactor>;
    auto response=[](double hz) {
        Converter converter{};
        double sum=0;
        for (int i=0;i<4608;++i) {
            Buses x[oscFactor]{};
            for(int s=0;s<oscFactor;++s)
                x[s].b.r=float(std::cos(6.283185307179586*hz*(i*oscFactor+s)/(rate*oscFactor)));
            const Buses y=converter.process(x);
            assert(y.a.l==0 && y.a.r==0 && y.b.l==0);
            const float aligned=converter.align(i==0 ? 1.f : 0.f);
            assert(aligned==float(unsigned(i)==Converter::delay));
            if(i>=512) {
                const double expected=std::cos(6.283185307179586*hz*(i-int(Converter::delay))/rate);
                if (hz<=18000) assert(std::abs(y.b.r-expected)<.001);
                sum+=y.b.r*y.b.r;
            }
        }
        return std::sqrt(sum/4096);
    };
    assert(response(0)>.999 && response(18000)>.7);
    if constexpr (oscFactor>1) {
        for (int hz=25500;hz<22050*oscFactor;hz+=500) assert(response(hz)<.001);
    }
    std::printf("PASS %dx: delay %u frames, stereo isolation, passband, stopband and loop timing\n",oscFactor,Converter::delay);
}

int main() {
    rateChecks(); tables(); isolation(); links(); ranges(); expressionSources(); filterModels(); routeTests(); stress();
    const float dry=repetition(0), driven=repetition(.85f);
    std::printf("A3 peak correlation, 150-450 frames: dry %.3f, coupled %.3f\n",dry,driven);
    assert(dry>.95f && driven<.5f && driven==repetition(.85f));
}
