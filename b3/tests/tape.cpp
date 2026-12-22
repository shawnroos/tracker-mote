#include "../manual.h"
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace b3;

static void transportTest(int id) {
    Controls c;
    c.set(id,1);
    Transport clock;
    uint32_t frame = 0xfffff000u; // cross the integer sample counter wrap
    double maximum = 0;
    int changes = 0;
    for (int b = 0; b < 3500; ++b) {
        auto before = clock;
        clock.advance(c);
        for (int w : {1,46,91}) {
            uint32_t end = before.phase(w,frame) + block*before.increment(w);
            // Each oscillator rounds its step down by <1 phase unit per
            // sample, then resynchronizes to the same shared clock.
            assert(clock.phase(w,frame+block) - end <= uint32_t(block));
            double cents = 1200 * std::log2(double(clock.increment(w))/steps[w]);
            assert(std::abs(cents - 1200*std::log2(1. + clock.speed/4294967296.)) < .001);
            maximum = std::max(maximum,std::abs(cents));
        }
        if ((before.speed > 0) != (clock.speed > 0)) ++changes;
        frame += block;
    }
    std::printf("%s: %.2f cents peak, %d crossings\n",specs[id].name,maximum,changes);
    if (id == Wow) assert(maximum > 17 && maximum < 20.01 && changes >= 6 && changes < 14);
    else assert(maximum > 3.5 && maximum < 4.01 && changes > 85);
    auto end = clock.phase(91,frame) + block*clock.increment(91);
    c.set(id,0);
    clock.advance(c);
    assert(clock.phase(91,frame+block)-end <= uint32_t(block));
    assert(clock.increment(91) == steps[91]);
}

static double wornPower(int hz) {
    TapeColour tape;
    double sum = 0;
    for (int i = 0; i < rate; ++i) {
        float x = .3f*std::sin(6.28318530718*hz*i/rate);
        if (i == 0) assert(tape.process(.35f,0) == .35f);
        float y = tape.process(x,1);
        if (i >= 4096) sum += y*y;
    }
    for (int n = 0; n < 4096; ++n) tape.process(0,0);
    assert(tape.process(.7f,0) == .7f && !tape.wear);
    return sum;
}

int main() {
    transportTest(Wow);
    transportTest(Flutter);
    assert(wornPower(6000) < .12*wornPower(220));

    Controls c;
    c.set(Bloom,1);
    assert(c[Bloom] == 0);
    c.set(Bloom,1000);
    c.set(Release,2000);
    Part p;
    Key key;
    float left[block],right[block];
    auto run = [&] {
        key.render(c,p,left,right);
        p.frame += block;
    };
    key.press(60,{.8f,1,0},c);
    for (int n = 0; n < 172; ++n) run();
    assert(std::abs(key.level-.5f) < .002f);
    key.lift(c[Release]);
    float start = key.level;
    for (int n = 0; n < 345; ++n) {
        run();
        // A sustained tail must never feed the borrowed percussion bus.
        for (float v : right) assert(v == 0);
    }
    assert(key.active() && std::abs(key.level-start*.25f) < .001f);
    float peak = 0;
    for (float v : left) peak = std::max(peak,std::abs(v));
    assert(peak > .01f);
    for (int n = 345; n < 690; ++n) run();
    assert(!key.active() && !key.level);
    run();
    for (float v : left) assert(v == 0);
    // Reclaiming an active tail must cancel its countdown.
    c.set(Bloom,0);
    key.press(62,{.8f,1,0},c);
    run();
    key.lift(50);
    run();
    key.press(65,{.8f,1,0},c);
    for (int n = 0; n < 20; ++n) run();
    assert(key.active() && key.level == 1 && !key.remaining);
    key.lift(0);
    for (int n = 0; n < 3; ++n) run();
    assert(!key.active());
    puts("Tape: coherent speed, wrap, bypass, wear, early lift, tail, re-strike passed");
}
