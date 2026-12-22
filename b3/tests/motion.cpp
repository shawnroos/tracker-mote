#include "../part.h"
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace b3;

static float tone(float f, int n) {
    return std::sin(6.28318530718 * f * n / rate);
}

// Infer vibrato depth from zero-crossing periods rather than reading a knob.
static float vibrato(int mode) {
    Scanner v, chorus;
    float last = -1, prev = 0, periods = 0, squares = 0;
    int crossings = 0;
    double dryError = 0, wetError = 0;
    for (int k = 0; k < 400; ++k) {
        float a[block], b[block];
        for (int i = 0; i < block; ++i) a[i] = b[i] = tone(1760, k*block+i);
        v.process(mode, a);
        chorus.process(mode+3, b);
        for (int i = 0; i < block; ++i) {
            int n = k*block+i;
            assert(std::isfinite(a[i]) && std::isfinite(b[i]));
            dryError += std::abs(b[i]-tone(1760,n));
            wetError += std::abs(b[i]-a[i]);
            if (k > 1 && a[i] > 0 && prev <= 0) {
                float t = n - a[i]/(a[i]-prev);
                if (last >= 0) {
                    float error = t - last - float(rate)/1760;
                    periods += error;
                    squares += error*error;
                    ++crossings;
                }
                last = t;
            }
            prev = a[i];
        }
    }
    assert(crossings > 1900 && dryError > 100 && wetError > 100);
    return std::sqrt(squares/crossings - std::pow(periods/crossings,2));
}

static void motors() {
    Cabinet box;
    Controls c;
    box.command(c);
    assert(box.horn.motor.rpm == 46 && box.drum.motor.rpm == 38);
    for (int fast : {1,0}) {
        c.set(Speed,fast);
        float horn = 0, drum = 0;
        for (int k = 1; k < 4400; ++k) {
            box.command(c);
            float h = (box.horn.motor.rpm-46)/359, d = (box.drum.motor.rpm-38)/357;
            if (!horn && (fast ? h : 1-h) >= .95f) horn = float(k*block)/rate;
            if (!drum && (fast ? d : 1-d) >= .95f) drum = float(k*block)/rate;
        }
        assert(std::abs(horn - (fast ? .9f : 1.f)) < .01f);
        assert(std::abs(drum - (fast ? 5.5f : 4.8f)) < .01f);
        assert(std::abs(box.horn.motor.rpm - (fast ? 405 : 46)) < .4f);
        assert(std::abs(box.drum.motor.rpm - (fast ? 395 : 38)) < .4f);
        std::printf("95%% %s: horn %.3fs, drum %.3fs\n",fast ? "rise" : "fall",horn,drum);
    }
    c.set(Speed,1);
    for (int k = 0; k < 90; ++k) {
        box.command(c);
        for (int n = 0; n < block; ++n) box.process(0,c);
    }
    Motor before = box.horn.motor;
    c.set(Speed,0);
    box.command(c);
    assert(before.phase == box.horn.motor.phase && before.rpm > box.horn.motor.rpm);
    assert(box.horn.motor.rpm > before.rpm - 3);
    c.set(CabinetMode,1);
    for (int k = 0; k < 7600; ++k) box.command(c);
    assert(!box.horn.motor.step && !box.drum.motor.step);
}

static void listen(float freq) {
    Controls c;
    c.set(Drive,0);
    c.set(Speed,1);
    Cabinet box;
    float sum = 0, side = 0, high = 0, low = 1;
    for (int k = 0; k < 400; ++k) {
        box.command(c);
        float power = 0;
        for (int n = 0; n < block; ++n) {
            auto s = box.process(tone(freq,k*block+n),c);
            float mid = .5f*(s.left+s.right);
            power += mid * mid;
            side += (s.left-s.right)*(s.left-s.right);
        }
        sum += power;
        if (k > 4) {
            high = std::max(high,power / block);
            low = std::min(low,power / block);
        }
    }
    std::printf("%.0f Hz: mono RMS %.3f, L-R %.3f\n",freq,std::sqrt(sum/(400*block)),std::sqrt(side/(400*block)));
    assert(sum > 400*block*.035f && side > 400*block*.002f && high-low > .06f);
}

int main() {
    float a = vibrato(1), b = vibrato(2), c = vibrato(3);
    std::printf("V1..3 period SD (samples): %.3f %.3f %.3f\n",a,b,c);
    assert(a > .02f && b > a && c > b);
    motors();
    for (int f : {200,800,2000}) listen(f);
    Part plain, scanned;
    Controls off, on;
    off.set(Scan,0);
    plain.press(1,true);
    scanned.press(1,true);
    plain.connect(1,60,0,0);
    scanned.connect(1,60,0,0);
    for (int k = 0; k < 24; ++k) {
        float l[block]{}, r[block], l2[block]{}, r2[block];
        for (int i = 0; i < block; ++i) r[i] = r2[i] = tone(784,k*block+i);
        plain.finish(off,l,r);
        scanned.finish(on,l2,r2);
        if (!k) assert(std::abs(l[60]) > .001f);
        for (int i = 0; i < block; ++i) assert(l[i] == l2[i] && r[i] == r2[i]);
    }
    // One dry signal at both microphones when width is zero; drive must
    // change the sound but remain bounded even at maximum registration.
    Controls hot;
    hot.set(Width,0);
    hot.set(Drive,1);
    Part p;
    for (int k = 0; k < 300; ++k) {
        float l[block],r[block]{};
        if (k == 20) hot.set(CabinetMode,0);
        if (k == 30) hot.set(CabinetMode,2);
        for (int i = 0; i < block; ++i) l[i] = k < 120 ? 36*tone(440,k*block+i) : 0;
        p.finish(hot,l,r);
        for (int i = 0; i < block; ++i) {
            assert(l[i] == r[i] && std::abs(l[i]) < 1);
            if (k > 180) assert(std::abs(l[i]) < .00001f);
        }
    }
    puts("Scanner routing, mono compatibility, braking, reversal, saturation and tails passed");
}
