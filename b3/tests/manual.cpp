#include "../manual.h"
#include <cmath>
#include <cassert>
#include <cstdio>

using namespace b3;

struct Rig {
    Controls c;
    Rig() {
        c.set(Scan,0);
        c.set(Drive,0);
        c.set(CabinetMode,0);
    }
    Part p;
    Key keys[4];
    float l[block], r[block];
    void bars(const char* digits) {
        for (int i = 0; i < ranks; ++i) c.set(i, digits[i] - '0');
    }
    void on(int i, int note, float velocity = .8f) {
        p.press(1u << i, c.borrowed() >= 0);
        auto strike = p.hand.next(velocity,c);
        keys[i].press(note,strike,c);
        p.connect(1u<<i,note,strike.delay,keys[i].contacts[Eighth].close);
    }
    void off(int i) { p.lift(1u << i); keys[i].lift(c[Release]); }
    float run(int blocks) {
        float sum = 0;
        while (blocks--) {
            std::fill_n(l, block, 0);
            std::fill_n(r, block, 0);
            for (auto& k : keys) if (k.active()) {
                float a[block], b[block];
                k.render(c, p, a, b);
                for (int i = 0; i < block; ++i) { l[i] += a[i]; r[i] += b[i]; }
            }
            p.finish(c,l,r);
            for (int i = 0; i < block; ++i) {
                assert(l[i] == r[i] && std::isfinite(l[i]) && std::abs(l[i]) < 1);
                sum += l[i] * l[i];
            }
        }
        return sum;
    }
};

// A short, bright contact transient followed by a clean sustain. Use the
// second difference to reject low-frequency wheel energy without an FFT.
static float edgeEnergy(Rig& r, int blocks) {
    float sum = 0, previous = 0, older = 0;
    for (int b = 0; b < blocks; ++b) {
        r.run(1);
        for (int i = 0; i < block; ++i) {
            float x = r.l[i], d = x - 2 * previous + older;
            if (b || i >= 2) sum += d * d;
            older = previous;
            previous = x;
        }
    }
    return sum;
}

static void contactTest() {
    float attack[3]{}, release[3]{}, sustain[3]{}, late[3]{};
    for (int n = 0; n < 3; ++n) {
        for (int note = 48; note <= 72; ++note) {
            Rig r;
            r.bars("008000000");
            r.c.set(Percussion, 0);
            r.c.set(Leakage, 0);
            if (n != 1) r.c.set(Click, n == 0 ? 0 : 1);
            r.on(0,note);
            attack[n] += edgeEnergy(r,1);
            late[n] += edgeEnergy(r,1);
            r.run(3);
            sustain[n] += r.run(8);
            r.off(0);
            release[n] += edgeEnergy(r,2);
            r.run(2);
            assert(!r.keys[0].active() && r.run(2) < 1.e-15f);
        }
        std::printf("Click %d: onset %.7f, 3-6ms %.7f, lift %.7f, body %.3f\n",
                    n,attack[n],late[n],release[n],sustain[n]);
    }
    std::fflush(stdout);
    assert(attack[1] > 10 * attack[0] && attack[2] > 1.5f * attack[1]);
    assert(late[1] > .06f * attack[1]);
    assert(release[1] > 3 * release[0] && release[1] < attack[1]);
    assert(sustain[0] == sustain[1] && sustain[1] == sustain[2]);
}

static void sweepTest() {
    Rig rig;
    rig.bars("008000000");
    rig.c.set(Percussion,0);
    rig.c.set(BarPath,1); // Classic
    rig.on(0,60);
    rig.run(5);
    const char* expected[] = {"008000000","808000000","888000000","888800008","888888888"};
    for (int i = 0; i <= 4; ++i) {
        rig.c.set(BarMorph,i*.25f);
        rig.run(1);
        Rig manual;
        manual.c.set(Percussion,0);
        manual.bars(expected[i]);
        for (int rank = 0; rank < ranks; ++rank)
            assert(std::abs(rig.keys[0].contacts[rank].gain - manual.c.gain(rank)) < 1.e-6f);
    }
    assert(rig.keys[0].strikes == 1 && rig.keys[0].down);
    rig.c.set(BarMorph,.125f);
    assert(rig.c.gain(Sub) == .5f && rig.c.gain(Fundamental) == 1.f);
    rig.c.set(BarDepth,.5f);
    assert(rig.c.gain(Sub) == .25f);
    rig.c.set(BarDepth,1);
    rig.c.set(Percussion,2);
    for (int path = 0; path < routeCount; ++path) {
        rig.c.set(BarPath,path);
        for (int n = 100; n >= 0; --n) {
            rig.c.set(BarMorph,n/100.f);
            assert(rig.c.gain(Eighth) == 0);
            for (int rank = 0; rank < ranks; ++rank) {
                float gain = rig.c.gain(rank);
                assert(gain >= 0 && gain <= 1);
            }
        }
    }
    rig.c.set(Percussion,0);
    rig.c.set(Sub,5);
    rig.c.set(BarMorph,1);
    rig.c.set(BarMorph,0);
    assert(rig.c[Sub] == 5 && rig.c.gain(Sub) == .35355f);
    puts("Drawbars: six paths, stop gains, interpolation, depth, borrowed 1-foot and return passed");
}

static void modulationTest() {
    Controls c, out;
    Modulation mod;
    auto first = mod.strike(.4f,true);
    auto next = mod.strike(.7f,false);
    assert(first.note != next.note && first.chord == next.chord);
    assert(mod.strike(.4f,true).chord != first.chord);
    c.set(ModAttack,100);
    c.set(ModDecay,300);
    assert(first.envelope(c) == 0);
    first.advance(4410);
    assert(std::abs(first.envelope(c)-1) < .00001f);
    first.advance(6615);
    assert(std::abs(first.envelope(c)-.5f) < .00001f);
    first.advance(6615);
    assert(first.envelope(c) < .00001f && next.envelope(c) == 0);
    assert(Modulation::step(17,120) == Modulation::step(6,90));
    assert(Modulation::step(15,120) == Modulation::step(17,60));
    assert(Modulation::step(2,60) == Modulation::step(2,150));
    c.set(WanderRate,9);
    float last = 0, peak = 0;
    for (int i=0;i<600;++i) {
        mod.advance(c,120);
        float x = mod.sample(Wander,c,first,0);
        assert(x >= 0 && x <= 1 && std::abs(x-last) < .06f);
        peak = std::max(peak,x);
        last = x;
    }
    assert(peak > .8f);
    for (int i=Source1; i<=Source8; i+=3) {
        c.set(i,Velocity);
        c.set(i+1,1); // Humanize
        c.set(i+2,i < Source5 ? 1.f : -1.f);
    }
    mod.apply(out,c,first,0);
    assert(out[Touch] == 0 && out[Spread] == 0);
    c.set(Depth8,0);
    mod.apply(out,c,first,0);
    assert(std::abs(out[Touch]-.4f) < .00001f && std::abs(out[Spread]-19.2f) < .0001f);
    assert(c[Touch] == 0 && c[Spread] == 0);
    puts("Modulation: chord vs finger, AD, sync, smooth random, eight signed routes passed");
}

static void humanizeTest() {
    Controls c;
    Hand hand;
    auto clean = hand.next(.8f,c);
    assert(clean.delay == 0 && clean.velocity == .8f && clean.gain == 1);
    c.set(Spread,48);
    c.set(Touch,1);
    float minVel = 1, maxVel = 0;
    int crossed = 0, widest = 0;
    for (int chord = 0; chord < 100; ++chord) {
        hand.beginChord();
        int previous = -1;
        for (int i = 0; i < 4; ++i) {
            auto hit = hand.next(.75f,c);
            assert(hit.delay <= int(rate * .2f));
            assert(i ? hit.delay > 0 : hit.delay == 0);
            crossed += hit.delay < previous;
            widest = std::max(widest,hit.delay);
            previous = hit.delay;
            assert(std::abs(hit.velocity-.75f) <= 60.f/127);
            assert(hit.gain > .2f && hit.gain < 1.75f);
            minVel = std::min(minVel,hit.velocity);
            maxVel = std::max(maxVel,hit.velocity);
        }
        for (int v = 1; v <= 127; ++v) {
            auto hit = hand.next(v / 127.f,c);
            assert(hit.velocity >= 1.f/127.f && hit.velocity <= 1.f);
            assert(hit.gain > .2f && hit.gain < 1.75f);
        }
    }
    assert(minVel < .32f && maxVel > .96f);
    assert(crossed > 30 && widest > int(rate * .175f));

    // A delayed onset inside a block must still read the live wheel, not
    // restart it or delay the shared transport. Only the waiting key blooms.
    Rig rig;
    rig.bars("008000000");
    rig.c.set(Percussion,0);
    rig.c.set(Spread,48);
    rig.on(0,60);
    rig.on(1,60);
    int wait = -rig.keys[1].age;
    assert(wait > block && wait % block != 0);
    rig.run(1);
    assert(!rig.keys[1].last && rig.keys[1].active());
    rig.run(75);
    assert(rig.keys[0].last == rig.keys[1].last);
    rig.on(2,64);
    assert(rig.keys[2].age == 0); // new block, even with two keys held
    rig.on(3,67);
    rig.c.set(Release,3000);
    rig.off(3);
    assert(!rig.keys[3].active());
    puts("Humanize: anchored chords, MIDI bounds, shared phase and early cancellation passed");
}

int main(int argc, char** argv) {
    modulationTest();
    humanizeTest();
    contactTest();
    sweepTest();
    assert(argc == 2);
    auto* chart = std::fopen(argv[1], "r");
    assert(chart);
    for (int midi = 36; midi <= 96; ++midi) {
        int value;
        assert(std::fscanf(chart, "%d", &value) == 1 && value == midi);
        for (int i = 0; i < ranks; ++i) {
            assert(std::fscanf(chart, ",%d", &value) == 1 && value == wheel(midi,i));
        }
    }
    std::fclose(chart);
    for (int w = 1; w <= 91; ++w) {
        assert(!partner(w) || partner(partner(w)) == w);
        assert(std::abs(steps[w] * double(rate) / 4294967296.0 - frequency(w)) < .000006);
    }
    assert(frequency(46) == 440 && std::abs(frequency(85) - 4189.091) < .001);
    assert(std::abs(frequency(91) - 5924.571) < .001);
    assert(wheel(24,2) == 13 && wheel(108,2) == 73);

    Rig one;
    one.c.set(Percussion, 0);
    one.c.set(Leakage, 0);
    one.bars("008000000");
    one.on(0, 69, .1f);
    Rig hard = one;
    hard.on(0, 69, 1);
    assert(one.run(2) != hard.run(2));
    one.run(6); hard.run(6);
    assert(one.run(8) == hard.run(8));
    Rig quiet = one;
    quiet.c.set(Expression, 0);
    quiet.run(1);
    assert(quiet.run(4) == 0);
    Rig pair = one;
    pair.c.set(Fundamental,0);
    pair.c.set(Sub,8);
    pair.on(1,81);
    pair.run(5);
    one.run(5);
    // The upper key's 16' shares the original 8' wheel. Remove the lower
    // key, then compare with an uninterrupted reference sample by sample.
    pair.off(0);
    pair.run(4); one.run(4);
    for (int i = 0; i < block; ++i) assert(std::abs(one.l[i] - pair.l[i]) < .000001f);
    Rig folded;
    folded.c.set(Percussion,0);
    folded.bars("008000000");
    folded.on(0,24);
    folded.run(7);
    Rig doubled = folded;
    doubled.on(1,36);
    doubled.run(7); folded.run(7);
    // Low-C foldback lands both 16' and 8' wires on wheel 13 per key.
    assert(folded.p.wiring.loads[13] == 2 && doubled.p.wiring.loads[13] == 4);
    for (int i = 0; i < block; ++i)
        assert(std::abs((2.f*1.048f/1.144f)*folded.l[i] - doubled.l[i]) < .000001f);
    doubled.off(0); doubled.run(6); folded.run(6);
    assert(doubled.run(2) == folded.run(2));

    Rig perc;
    perc.bars("000000008");
    perc.on(0,60);
    assert(perc.run(10) > .1f);
    perc.run(260);
    assert(perc.run(5) == 0); // 1' muted and attack spent
    perc.on(1,64);
    assert(perc.run(10) == 0); // legato: no new charge
    perc.off(0); perc.off(1); perc.run(4);
    Rig rested = perc;
    perc.on(2,67);
    rested.run(32); rested.on(2,67);
    assert(rested.run(5) > 4 * perc.run(5));
    rested.c.set(Percussion,0);
    rested.run(4);
    assert(rested.run(5) > .1f && rested.c[Eighth] == 8);

    // Isolate the accent and discriminate the actual wheel frequencies.
    // For A4 the B3 third is the tempered E6, not exactly 3 * 440.
    auto projection = [](Rig rig, double hz) {
        double re = 0, im = 0;
        rig.run(4);
        for (int b = 0; b < 24; ++b) {
            rig.run(1);
            for (int n = 0; n < block; ++n) {
                double phase = (b * block + n) * hz * 6.283185307179586 / rate;
                re += rig.l[n] * std::cos(phase);
                im += rig.l[n] * std::sin(phase);
            }
        }
        return std::hypot(re, im);
    };
    for (int mode : {1,2}) {
        Rig accent;
        accent.bars("000000000");
        accent.c.set(Percussion, mode);
        accent.c.set(Leakage, 0);
        accent.on(0,69);
        double second = projection(accent, 880), third = projection(accent, 1318.4);
        assert(mode == 1 ? second > 30 * third : third > 30 * second);
        Rig slow = accent;
        slow.c.set(Fast,0);
        slow.run(80); accent.run(80);
        assert(slow.run(8) > 50 * accent.run(8));
    }
    Rig low;
    low.bars("008000000");
    low.c.set(Percussion, 0);
    low.c.set(Leakage, 0);
    low.on(0, 48);
    float ratio = projection(low, 261.538) / projection(low, 130.769);
    assert(ratio > .07f && ratio < .10f);
    assert(colour[91].trim < .55f && colour[37].trim > .90f);

    Rig normal;
    normal.bars("008000000");
    normal.c.set(Soft,0);
    normal.on(0,69);
    Rig soft = normal;
    soft.c.set(Soft,1);
    normal.run(280); soft.run(280);
    float balance = normal.run(4) / soft.run(4);
    assert(balance > .49f && balance < .52f);

    Rig full;
    full.bars("888888888");
    full.c.set(Percussion,0);
    full.c.set(Leakage,1);
    for (int i = 0; i < 4; ++i) full.on(i,93 + i);
    assert(full.run(500) > 1);
    puts("Manual: 549 routes, 91 pitches, phase, foldback, touch, percussion, recharge and headroom passed");
}
