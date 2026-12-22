#include "../manual.h"
#include <cassert>
#include <complex>
#include <cstdio>
using namespace b3;
using Complex = std::complex<double>;
constexpr double tau = 6.283185307179586;

// Independent AC reference, solving backwards from unit terminal voltage.
// Compare all 19 impulse responses, including phase, against Kirchhoff's
// laws, not against the coefficients of the real-time implementation.
static void ladder(double hz, bool chorus) {
    double angle = tau*hz/rate;
    Complex s(0,2*rate*std::tan(angle/2));
    Complex tap[19]{}, v = 1, i = 1./15000.;
    double upper[] = {27,56,39,33,18,12};
    double lower[] = {68,150,150,180,180,180};
    for (int k=18; k>=0; --k) {
        tap[k] = v;
        if (k < 6) {
            i += v/(1000*(upper[k]+lower[k]));
            tap[k] *= lower[k]/(upper[k]+lower[k]);
        }
        if (k) {
            i += v*s*(k == 18 ? 1.e-9 : 4.e-9);
            v += i*(115. + .5*s);
        }
    }
    Complex common = chorus ? 22000.*i : Complex{};
    Complex measured[19]{};
    VibratoLine line;
    for (int n=0; n<8192; ++n) {
        float taps[19];
        line.solve(n==0,chorus,taps);
        Complex basis = std::polar(1.,-angle*n);
        for (int j=0; j<19; ++j) measured[j] += double(taps[j])*basis;
    }
    for (int j=0; j<19; ++j)
        assert(std::abs(measured[j]-(tap[j]+common)/(v+common)) < .0005);
}

static float sineAt(int n, float hz) {
    return std::sin(n*tau*hz/rate);
}

static double swell(float hz, float pedal) {
    Preamp amp;
    double power = 0;
    for (int i=0; i<rate/5; ++i) {
        float x = amp.process(sineAt(i,hz),pedal,0,1);
        if (i >= rate/10) power += x*x;
    }
    return power;
}

static double directivity(float hz, float face, float room) {
    Speaker horn;
    double power = 0;
    for (int i=0; i<rate/5; ++i) {
        horn.history[horn.cursor] = sineAt(i,hz);
        float x = horn.microphone(0,face,true,.7f,room);
        horn.cursor = (horn.cursor+1)&255;
        if (i >= rate/10) power += x*x;
    }
    return power;
}

static void amps() {
    double bass = swell(110,.25f)/swell(110,1);
    double top = swell(5500,.25f)/swell(5500,1);
    assert(bass > top*3 && bass < .063);
    double lowRatio = directivity(1000,1,0)/directivity(1000,-1,0);
    double highRatio = directivity(6500,1,0)/directivity(6500,-1,0);
    assert(highRatio > lowRatio*1.4);
    assert(directivity(2400,0,1) != directivity(2400,0,0));
    PowerAmp cold, hot;
    for (int i=0;i<rate/4;++i) hot.process(.9f*sineAt(i,220),1,1);
    for (int i=0;i<512;++i) hot.process(0,1,1);
    float reference = cold.process(.45f,1,1);
    float loaded = hot.process(.45f,1,1);
    assert(loaded < .86f*reference && loaded > 0);
    for (int i=0;i<rate;++i) hot.process(0,1,1);
    assert(std::abs(hot.process(.45f,1,1)-reference) < .001f);
    std::printf("Quarter swell: bass %.2f dB, treble %.2f dB; loaded amp %.1f%% of cold\n",
                10*std::log10(bass),10*std::log10(top),100*loaded/reference);
}

static void keys() {
    // Two equal pitches must retain their identity across registrations.
    for (int w=1; w<=91; ++w) {
        auto a = generator[0][w], b = generator[2][w];
        assert(a.loom != w && a.loom >= 1 && a.loom <= 91);
        assert(a.trim != b.trim && a.loomGain < b.loomGain);
        assert(a.shaft == partner(w) && a.shaftGain < b.shaftGain);
    }
    int slow = 0, fast = 0, minBounce = 5, maxBounce = 0;
    for (int r=0; r<9; ++r) {
        Contact a{},b{};
        a.prepare(60,r,.1f,1,consoles[1]);
        b.prepare(60,r,1,1,consoles[1]);
        slow += a.close;
        fast += b.close;
        minBounce = std::min(minBounce,b.bounces);
        maxBounce = std::max(maxBounce,b.bounces);
    }
    assert(slow > 2*fast && maxBounce > minBounce);
    Part p;
    Controls c;
    c.set(Scan,0);
    c.set(CabinetMode,0);
    float l[block]{}, r[block]{};
    p.press(1,true);
    p.connect(1,60,0,81);
    p.press(2,true);
    p.connect(2,64,2*block,15);
    p.lift(1);
    p.finish(c,l,r);
    assert(p.pending && p.charge==1 && p.envelope==0);
    p.lift(2);
    p.finish(c,l,r);
    for (auto n : p.wiring.loads) assert(!n);
    p.press(1,true);
    p.connect(1,60,0,64);
    std::fill_n(r,block,1.f);
    p.finish(c,l,r);
    assert(l[63]==0 && l[64]>.001f && p.charge==0);
    p.lift(1);
    p.finish(c,l,r);
    float first = p.charge;
    p.finish(c,l,r);
    assert(p.charge > first && p.charge < 2*first);
}

int main() {
    for (bool chorus : {false,true})
        for (double hz : {110.,1760.,5100.,6500.,9000.}) ladder(hz,chorus);
    amps();
    keys();
    puts("Character: LC magnitude/phase, swell, directivity, sag, springs and terminal K passed");
}
