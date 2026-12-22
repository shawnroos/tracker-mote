#include "effects.h"
#include "human.h"
#include "../host/wav.h"
#include <cassert>
#include <cstdio>

using namespace tines;
using Buffer = std::array<float, block>;

static float probe(float velocity, int note) {
    Voice v;
    Buffer l{}, r{};
    v.set(Tremolo, 0);
    v.strike(note, velocity);
    double energy = 0, error = 0, signal = 0;
    // A close pickup can put more power in H2/H3 than in the fundamental.
    // Test the period itself, not whether H1 dominates the whole spectrum.
    const float hz = 440 * octaves((note - 69.f) / 12);
    const int period = std::lround(rate / hz);
    std::vector<float> recent(period);
    for (int b = 0; b < 160; ++b) {
        v.render(l.data(), r.data());
        for (int i = 0; i < block; ++i) {
            assert(std::isfinite(l[i]) && std::abs(l[i]) < 1);
            energy += l[i] * l[i];
            float& prev = recent[(b * block + i) % period];
            if (b > 30) {
                error += (l[i] - prev) * (l[i] - prev);
                signal += l[i] * l[i];
            }
            prev = l[i];
        }
    }
    assert(signal > 1 && error < .05 * signal);
    v.release();
    for (int i = 0; i < 300; ++i) v.render(l.data(), r.data());
    assert(!v.active() && l == Buffer{} && r == Buffer{});
    return energy;
}

static Buffer render(Voice& v, int blocks) {
    Buffer l{}, r{};
    while (blocks-- > 0) v.render(l.data(), r.data());
    return l;
}

static float power(Buffer buf) {
    float sum = 0;
    for (float x : buf) sum += x * x;
    return sum / block;
}

// Null against the same tine with both mechanical controls off. Compare
// the first 17 ms after each key event, before velocity differences decay.
static void keyNoise() {
    double worst = -200;
    for (int velocity : {1, 20, 64, 127}) {
        Voice full, quiet;
        quiet.set(Knock, 0);
        quiet.set(Return, 0);
        for (Voice* v : {&full, &quiet}) v->strike(69, velocity / 127.f);
        auto residual = [&] {
            double noise = 0, tone = 0;
            for (int j = 0; j < 6; ++j) {
                Buffer a = render(full, 1), b = render(quiet, 1);
                for (int i = 0; i < block; ++i) {
                    noise += (a[i] - b[i]) * (a[i] - b[i]);
                    tone += b[i] * b[i];
                }
            }
            assert(noise > 0 && tone > 0);
            return 10 * std::log10(noise / tone);
        };
        double down = residual();
        assert(render(full, 58) == render(quiet, 58));
        full.release();
        quiet.release();
        double up = residual();
        std::fprintf(stderr, "A4 v%d: strike %.1f dB, return %.1f dB vs tine\n", velocity, down, up);
        worst = std::max({worst, down, up});
    }
    assert(worst < -30);
}

static void matrixControls() {
    // Minimum segment duration is just over one control frame.
    for (int shape = 0; shape < 3; ++shape) {
        float s[] = {float(shape), 0, 0, 0, .4f, 0};
        Contour env;
        for (int b = 0; b < 8; ++b) env.tick(s, true);
        assert(env.value == (shape == 0 ? .4f : shape == 1 ? 0.f : 1.f));
        for (int b = 0; b < 4; ++b) env.tick(s, false);
        assert(env.value == 0 && env.stage == Contour::Done);
        s[1] = 1;
        env = {};
        int peaks = 0;
        for (int b = 0; b < 40; ++b) peaks += env.tick(s, true) == 1;
        assert(peaks >= 6);
        for (int b = 0; b < 8; ++b) env.tick(s, false);
        assert(env.stage == Contour::Done);
    }
    for (int wave = 0; wave < 6; ++wave) {
        Oscillator bi, uni;
        float s[] = {float(wave), 0, 8, 0, 0};
        float lo = 1, hi = -1;
        for (int i = 0; i < 512; ++i) {
            s[3] = 0;
            float x = bi.tick(s, 120);
            s[3] = 1;
            assert(uni.tick(s, 120) == .5f*(1+x));
            assert(x >= -1.f && x <= 1.f);
            lo = std::min(lo, x);
            hi = std::max(hi, x);
        }
        assert(hi - lo > .5f);
    }
    Voice note, free;
    for (Voice* v : {&note, &free}) {
        v->set(Lfo1Retrig, v == &free);
        v->set(routeId(Target::Pitch, 2), 1.f);
        v->set(PitchRange, 1);
        v->strike(55, .8f);
        render(*v, 19);
        v->release();
        render(*v, 350);
        assert(!v->active());
        v->strike(55, .8f);
    }
    assert(render(note, 4) != render(free, 4));
    for (Voice* v : {&note, &free}) {
        v->reset();
        v->strike(55, .8f);
    }
    assert(render(note, 4) == render(free, 4));
    // Stress every route together, including abrupt edits across zero.
    Voice stacked;
    stacked.set(PitchRange, 3);
    stacked.set(Lfo2Wave, 5);
    stacked.set(Lfo2Sync, 9);
    stacked.strike(60, 1);
    for (int b = 0; b < 150; ++b) {
        if (b % 25 == 0)
            for (int i = MatrixStart; i < count; ++i) stacked.set(i, b / 25 % 3 - 1);
        for (float x : render(stacked, 1)) assert(std::isfinite(x) && std::abs(x) < 1.5f);
    }
    std::puts("Matrix: ADSR/AD/AR, loop, six waves, polarity, retrig and stacked edits passed.");
}

static void mechanics() {
    // The bar must accept energy from a free tine, then give it back.
    float a = 1, b = 0;
    Coupling exchange(1.5707963f / rate);
    for (int i = 0; i < 2 * rate; ++i) {
        exchange.rotate(a, b);
        assert(std::abs(a*a + b*b - 1.f) < .001f);
        if (i == rate - 1) assert(b > .999f);
    }
    assert(a < -.999f);

    // A tine coming towards the hammer compresses the tip more strongly.
    auto impulse = [](float speed, float samples) {
        Hammer h;
        h.launch(samples);
        float momentum = 0.f;
        for (int i = 0; i < 260; ++i) {
            float push = h.hit(speed + momentum);
            assert(push >= 0 && std::isfinite(push));
            momentum += push;
        }
        assert(!h.remaining && h.hit(0.f) == 0.f && h.speed < speed + momentum);
        return momentum;
    };
    for (float samples : {3.f, 6.f, 12.f, 48.f, 125.f}) {
        assert(impulse(-.25f, samples) > 1.4f * impulse(.25f, samples));
        assert(std::abs(impulse(0.f, samples) - 1.f) < .08f);
    }
    assert(Regulation::at(69).cents == 0);
    for (int n = 0; n < 128; ++n) {
        const auto k = Regulation::at(n);
        assert(std::abs(k.cents) <= 2.4f && k.pickup != Regulation::at(n+1).pickup);
        Voice v;
        v.set(Tines, 1);
        v.set(Felt, 1);
        v.set(Bar, 1);
        v.set(Distance, 1);
        v.set(Bell, 1);
        v.strike(n, 1.f);
        auto first = render(v, 1);
        assert(power(first) > 0);
        v.reset();
        v.strike(n, 1.f);
        assert(render(v, 1) == first);
        for (int i = 0; i < 24; ++i) {
            if (i % 6 == 0) v.strike(n, 1.f);
            for (float x : render(v, 1)) assert(std::isfinite(x) && std::abs(x) < 1.1f);
        }
    }
    std::puts("Hammer rebound, fork exchange and 128-key regulation/restrike sweep passed.");
}

static void articulation() {
    Voice v;
    v.strike(55, .75f);
    render(v, 64);
    Voice sustained = v, muted = v, loose = v, tight = v;
    muted.set(Return, 0);
    loose.set(FeltGrip, 0);
    tight.set(FeltGrip, 1);
    for (auto* a : {&v, &muted, &loose, &tight}) a->release();
    assert(render(v, 1) == render(sustained, 1));  // felt still in flight
    render(muted, 1);
    assert(render(v, 3) != render(muted, 3));       // key return after contact
    assert(power(render(loose, 40)) > 3 * power(render(tight, 40)));

    Voice fresh, stolen = v;
    auto last = render(v, 1);
    v.strike(55, .75f);
    fresh.strike(55, .75f);
    assert(render(v, 1).front() == last.back());
    render(fresh, 1);
    assert(render(v, 2) != render(fresh, 2));      // beyond 48-sample fade
    stolen.strike(60, .75f);
    fresh.reset();
    fresh.strike(60, .75f);
    assert(render(stolen, 3) == render(fresh, 3)); // no old pitch on a steal
    for (int i = 0; i < 100; ++i) {
        v.strike(55, 1.f);
        assert(power(render(v, 3)) < 1.f);
        v.release();
        render(v, 1);
    }
    std::puts("Felt travel, release, repeated strikes and voice stealing passed.");
}

// A constant BBD clock must delay a sine without adding other pitches.
static void clockImages() {
    constexpr int period = 40, samples = period * 250;
    double worst = -200;
    for (float clock : {.27f, .4f, .53f}) {
        BucketLine line;
        double energy = 0, x = 0, y = 0;
        for (int i = -8192; i < samples; ++i) {
            double phase = 6.283185307179586 * i / period;
            double out = line.step(std::sin(phase), clock, .365f);
            if (i < 0) continue;
            energy += out * out;
            x += out * std::sin(phase);
            y += out * std::cos(phase);
        }
        double tone = 2 * (x*x + y*y) / samples;
        assert(tone > .18 * samples);
        double noise = 10 * std::log10(std::max(1.e-16, (energy - tone) / tone));
        std::fprintf(stderr, "BBD %.2f: %.1f dB residual relative to tone\n", clock, noise);
        worst = std::max(worst, noise);
    }
    assert(worst < -60);
}

static void humanTiming() {
    Player a, b;
    Buffer l{}, r{};
    auto advance = [&](Player& key) { key.render(l.data(), r.data()); };
    auto pair = [&] {
        a.press(&a, 41, .7f);
        b.press(&a, 69, .7f);
        advance(a);
        advance(b);
    };
    // The default setting follows the direct path, including release.
    Voice direct;
    direct.strike(41, .7f);
    a.press(&a, 41, .7f);
    b.press(&a, 69, .7f);
    for (int i = 0; i < 100; ++i) {
        if (i == 32) { a.lift(); direct.release(); }
        advance(b);
        advance(a);
        assert(l == render(direct, 1));
    }

    for (Player* key : {&a, &b}) {
        key->reset();
        key->tone.set(Human, 1);
    }
    pair();
    assert(a.pending() != b.pending());
    Player& late = a.pending() ? a : b;
    late.lift();
    for (int i = 0; i < 46; ++i) {
        advance(late);
        assert(!late.active() && l == Buffer{});
    }

    // Stealing a waiting voice replaces the queued key, not just its pitch.
    a.reset();
    b.reset();
    pair();
    Player& stolen = a.pending() ? a : b;
    stolen.press(&a, 62, .6f);
    Voice fresh;
    fresh.strike(62, .6f);
    for (int i = 0; i < 46; ++i) {
        advance(stolen);
        assert(l == render(fresh, 1));
    }

    // Reset and destruction before first render remove the waiting note.
    for (int i = 0; i < 32; ++i) {
        Player transient;
        transient.tone.set(Human, 1);
        transient.press(&a, 46, .9f);
        if (i % 2) transient.reset();
    }
    a.reset();
    a.press(&a, 62, .6f);
    advance(a);
    fresh.reset();
    fresh.strike(62, .6f);
    assert(l == render(fresh, 1));
    std::puts("Human: bypass, cut, steal, reset and lifetime passed.");
}

static void effects() {
    Voice v;
    Amplifier amp;
    Buffer l{}, r{};
    auto process = [&](float input) {
        l.fill(input);
        r.fill(input);
        amp.process(l.data(), r.data(), v);
        for (int i = 0; i < block; ++i)
            assert(std::abs(l[i]) < .981f && std::abs(r[i]) < .981f);
    };
    process(.2f);
    assert(l.back() == .2f && l == r);
    v.set(Chorus, 1);
    v.set(Depth, 1);
    v.set(Delay, 1);
    for (int i = 0; i < 12; ++i) process(.25f);
    process(0);
    assert(power(l) > 1e-4f);  // charge still in the line
    v.set(Chorus, 0);
    for (int i = 0; i < 90; ++i) process(.3f);
    v.set(Chorus, 1);
    for (int i = 0; i < 12; ++i) {
        process(0);
        assert(power(l) + power(r) < 1e-10f);
    }
    for (int i = 0; i < count; ++i) v.set(i, 1);
    for (int b = 0; b < 500; ++b) {
        v.set(Delay, b % 2);
        process((b % 3 - 1) * 3.f);
    }
    for (int i = 0; i < 80; ++i) process(0);
    assert(power(l) + power(r) < 1e-10f);
    std::puts("Dry null, BBD tail, bypass flush and stacked extremes passed.");
}

int main(int argc, char** argv) {
    matrixControls();
    mechanics();
    keyNoise();
    articulation();
    clockImages();
    humanTiming();
    effects();
    assert(argc == 2);
    for (int n : {36, 48, 57, 69, 76, 84}) assert(probe(1.f, n) > 3 * probe(.45f, n));
    host::Wav wav;
    wav.channels = 2;
    std::array<Voice, 4> voices;
    Amplifier amp;
    float peak = 0;
    double energy = 0;
    auto play = [&](int blocks) {
        for (int b = 0; b < blocks; ++b) {
            Buffer left{}, right{};
            for (auto& v : voices) {
                Buffer l, r;
                v.render(l.data(), r.data());
                for (int i = 0; i < block; ++i) {
                    left[i] += l[i];
                    right[i] += r[i];
                }
            }
            amp.process(left.data(), right.data(), voices[0]);
            for (int i = 0; i < block; ++i) for (float x : {left[i], right[i]}) {
                assert(std::isfinite(x) && std::abs(x) < 1);
                peak = std::max(peak, std::abs(x));
                energy += x*x;
                wav.data.push_back(std::lround(x * 32767));
            }
        }
    };
    auto chord = [&](std::array<int,4> notes, float velocity, int hold, int space) {
        for (int i = 0; i < 4; ++i) {
            voices[i].strike(notes[i], velocity * (i == 3 ? 1.f : .86f));
            play(i == 0 ? 9 : 3);
        }
        play(hold);
        for (auto& v : voices) v.release();
        play(space);
    };
    // Soft root + shell voicings, then harder strikes into a close pickup.
    chord({41,57,64,67}, .69f, 404, 92);
    chord({40,55,62,67}, .62f, 178, 75);
    chord({45,55,60,71}, .78f, 409, 115);
    for (auto& v : voices) {
        v.set(Distance, .79f);
        v.set(Felt, .86f);
        v.set(Bell, .78f);
        v.set(Drive, .48f);
        v.set(Volume, .56f);
        v.set(Tremolo, .08f);
    }
    chord({43,53,58,69}, .97f, 85, 100);
    chord({43,53,58,67}, .78f, 88, 80);
    chord({36,52,58,69}, .96f, 275, 124);
    for (auto& v : voices) {
        v = Voice{};
        v.set(Cabinet, 1.f);
        v.set(Tremolo, .77f);
        v.set(Spread, 1.f);
        v.set(Speed, .27f);
        v.set(Release, .48f);
    }
    chord({41,57,64,67}, .78f, 808, 435);
    double rms = std::sqrt(energy / wav.data.size());
    assert(peak > .25f && rms > .035 && wav.data.back() == 0);
    if (!host::WriteWav(argv[1], wav)) return 1;
    std::printf("6 pitch, velocity and release probes passed. %.2fs, peak %.3f, RMS %.3f\n",
                double(wav.frames()) / rate, peak, rms);
}
