#include "engine.h"
#include "../host/wav.h"
#include <cassert>
#include <complex>
#include <cstdio>
#include <vector>

using namespace strung;
using Signal = std::vector<float>;
constexpr double tau = 6.283185307179586;

static Signal play(Voice v, int note, float velocity = .8f) {
    v.pluck(note, velocity);
    Signal x;
    StringBed bed;
    for (int i = 0; i < 170; ++i) {
        float l[block], r[block];
        v.render(l, r);
        v.resonate(bed, l, r);
        for (int j = 0; j < block; ++j) x.push_back(.5f * (l[j] + r[j]));
    }
    return x;
}

// Complex projection in a Hann window. Two overlapping windows recover the
// phase drift at the nominal fundamental independently of the model maths.
static std::complex<double> bin(const Signal& x, double hz, int start, int n) {
    std::complex<double> sum{};
    for (int i = 0; i < n; ++i) {
        double angle = -tau * hz * (i + start) / rate;
        sum += x[i + start] * (1. - std::cos(tau * i / n)) * std::complex(std::cos(angle), std::sin(angle));
    }
    return sum / double(n);
}

static double pitchError(const Signal& x, double hz) {
    constexpr int lag = 4410;
    auto a = bin(x, hz, 7300, 8400);
    auto b = bin(x, hz, 7300 + lag, 8400);
    // Check the fundamental against the actual window level. The recorded
    // shamisen puts much less energy below 500 Hz than the first prototype.
    assert(std::abs(a) > .001 && std::abs(b) > .001);
    double power = 0;
    for (int i = 7300; i < 7300 + lag + 8400; ++i) power += x[i] * x[i];
    assert(std::min(std::abs(a), std::abs(b)) > .02 * std::sqrt(power / (lag + 8400)));
    double delta = std::arg(b / a) * rate / (tau * lag);
    return 1200 * std::log2((hz + delta) / hz);
}

static double rms(const Signal& x, int start = 0) {
    double power = 0;
    for (size_t i = start; i < x.size(); ++i) power += x[i] * x[i];
    return std::sqrt(power / (x.size() - start));
}

static double upper(const Signal& x) {
    double result = 0;
    for (int n = 8; n <= 20; ++n) result += std::norm(bin(x, 220. * n, 10000, 10500));
    return std::sqrt(result);
}

static void character() {
    Voice koto, sham;
    sham.set(Model, 1);
    for (Voice v : {koto, sham}) {
        double worst = 0;
        for (int note : {36, 45, 57, 60, 69, 76, 84}) {
            auto cents = pitchError(play(v, note), 440 * std::exp2((note - 69.) / 12.));
            std::printf("%d: %+.2f ct  ", note, cents);
            worst = std::max(worst, std::abs(cents));
        }
        std::printf("worst tuning error (7 notes): %.2f cents\n", worst);
        assert(worst < 3);
        v.set(Press, 2);
        assert(std::abs(pitchError(play(v, 57), 220 * std::exp2(2. / 12))) < 3);
    }
    auto k = play(koto, 57), s = play(sham, 57);
    std::printf("late RMS koto %.4f shamisen %.4f; upper %.5f vs %.5f\n",
                rms(k, 13500), rms(s, 13500), upper(k), upper(s));
    assert(rms(k, 13500) > 1.3 * rms(s, 13500));
    // Compare at matched level: a brighter koto must not force an even
    // louder shamisen just to pass the sawari test.
    assert(upper(s) / rms(s, 10000) > 2 * upper(k) / rms(k, 10000));
    assert(rms(play(koto, 57, .25f)) < rms(k) * .55);
    sham.set(Sawari, 0);
    assert(upper(s) > upper(play(sham, 57)) * 2);
    koto.set(Sawari, 0);
    koto.set(Scoop, 0);
    koto.set(Sympathy, 0);
    koto.set(Position, 1);
    auto centre = play(koto, 57);
    koto.set(Position, .15f);
    auto bridge = play(koto, 57);
    assert(std::abs(bin(bridge, 440, 4000, 6000)) > 8 * std::abs(bin(centre, 440, 4000, 6000)));
    koto.set(Sympathy, 1);
    auto choir = play(koto, 57);
    assert(std::abs(bin(choir, 440, 8000, 8500)) > 1.4 * std::abs(bin(bridge, 440, 8000, 8500)));
}

static Signal onset(Voice& v, int note) {
    v.pluck(note, .84f);
    Signal result;
    float l[block], r[block];
    for (int i = 0; i < 28; ++i) {
        v.render(l, r);
        result.insert(result.end(), l, l + block);
    }
    return result;
}

static void articulation() {
    for (int model : {0, 1}) {
        Voice v;
        v.set(Model, model);
        auto first = onset(v, 50);
        // Wait until the voice sleeps: a different attack must not just be
        // a crossfade from the preceding note's last nonzero output.
        v.release();
        float l[block], r[block];
        for (int i = 0; i < 1800 && v.active(); ++i) v.render(l, r);
        assert(!v.active());
        auto next = onset(v, 50);
        for (size_t i = 0; i < first.size(); ++i) next[i] -= first[i];
        double relative = rms(next) / rms(first);
        std::printf("model %d: successive strike difference %.3f\n", model, relative);
        assert(relative > .04 && relative < 1.2);
        v.reset();
        assert(onset(v, 50) == first);
    }
}

static void handContact() {
    for (int model : {0, 1}) {
        Voice v;
        v.set(Model, model);
        v.set(Touch, 1);
        v.set(Strike, 0); // isolate the slip from the audible nail/skin contact
        v.pluck(57, .5f);
        float l[block], r[block];
        v.render(l, r);
        assert(std::all_of(l, l + 64, [](float x) { return x == 0; }));
        assert(std::any_of(l + 64, l + block, [](float x) { return x != 0; }));
        v.reset();
        v.set(Touch, 0);
        v.pluck(57, .5f);
        v.render(l, r);
        assert(std::any_of(l, l + 64, [](float x) { return x != 0; }));

        // Compare the same ringing note with and without the returning hand.
        v.reset();
        v.set(Touch, 1);
        onset(v, 57);
        Voice held = v;
        v.release();
        double damped = 0, ringing = 0;
        for (int i = 0; i < 18; ++i) {
            v.render(l, r);
            if (i >= 9) for (float x : l) damped += x * x;
            held.render(l, r);
            if (i >= 9) for (float x : l) ringing += x * x;
        }
        assert(damped > 0 && damped < .25 * ringing);
    }
}

// Excite the bridge alone, then cut every voice. This must be the box
// ringing, not the open strings, the dry pluck or a leaked force bus.
static void soundbox() {
    for (int model : {0, 1}) {
        Voice v;
        StringBed bed;
        v.set(Model, model);
        v.set(Sympathy, 0);
        float l[block]{}, r[block]{};
        v.set(Body, 0);
        r[0] = 1;
        v.resonate(bed, l, r);
        for (int i = 0; i < block; ++i) assert(l[i] == 0 && r[i] == 0);
        bed.reset();
        v.set(Body, specs[Body].initial);
        v.pluck(50, .8f);
        for (int i = 0; i < 28; ++i) {
            v.render(l, r);
            v.resonate(bed, l, r);
        }
        v.pluck(67, .7f); // lane reuse cannot reset the shell
        Signal tail;
        for (int i = 0; i < 200; ++i) {
            std::fill_n(l, block, 0.f);
            std::fill_n(r, block, 0.f);
            v.resonate(bed, l, r);
            for (int j = 0; j < block; ++j) {
                assert(l[j] == r[j] && std::isfinite(l[j]));
                tail.push_back(l[j]);
            }
        }
        double early = rms(Signal(tail.begin(), tail.begin() + 1764));
        double late = rms(Signal(tail.begin() + 1764, tail.begin() + 3528));
        std::printf("model %d: isolated shell RMS at 0-40/40-80 ms %.5f / %.5f\n", model, early, late);
        assert(early > .005 && late > .001 && late < early);
        assert(rms(tail, 22050) < .001 * early); // at least 60 dB down
        double wood = std::abs(bin(tail, 99, 0, 4096));
        double skin = std::abs(bin(tail, 298, 0, 4096));
        assert(model ? skin > 4 * wood : wood > 4 * skin);
    }
}

static void sharedBed() {
    for (int model : {0, 1}) {
        StringBed bed;
        Voice v;
        v.set(Model, model);
        v.set(Sympathy, 1);
        v.set(Body, 0); // exercise the open strings in isolation
        v.pluck(62, .9f);
        float l[block], r[block];
        for (int i = 0; i < 60; ++i) {
            v.render(l, r);
            v.resonate(bed, l, r);
        }
        // A new strike on the same voice must not erase the other strings.
        v.pluck(55, .6f);
        double peak = 0;
        for (int i = 0; i < 1800; ++i) {
            std::fill_n(l, block, 0.f);
            std::fill_n(r, block, 0.f);
            v.resonate(bed, l, r);
            for (int j = 0; j < block; ++j) {
                double value = std::max(std::abs(l[j]), std::abs(r[j]));
                assert(std::isfinite(value) && value < 1);
                if (i < 16) peak = std::max(peak, value);
                if (i > 1760) assert(value < .00001);
            }
        }
        assert(peak > .001);
    }
}

// One impulse on either internal bus isolates the shell or the open strings.
static Signal impulse(int model, bool choir, float size, float decay) {
    Voice v;
    StringBed bed;
    v.set(Model, model);
    v.set(BodySize, size);
    v.set(choir ? ChoirDecay : BodyDecay, decay);
    v.set(Sympathy, choir ? 1 : 0);
    v.set(Balance, choir ? 0 : 1);
    Signal result;
    for (int i = 0; i < 170; ++i) {
        float direct[block]{}, force[block]{};
        if (i == 0) (choir ? direct : force)[0] = 1;
        v.resonate(bed, direct, force);
        result.insert(result.end(), direct, direct + block);
    }
    return result;
}

static void sizesAndDecay() {
    for (int model : {0, 1}) {
        Voice v;
        v.set(Model, model);
        v.set(Sympathy, 0);
        v.set(Balance, 0);
        for (int note : {45, 57, 69}) {
            v.set(StringSize, 0);
            auto thin = play(v, note);
            v.set(StringSize, 1);
            auto thick = play(v, note);
            double hz = 440 * std::exp2((note - 69.) / 12.);
            assert(std::abs(pitchError(thin, hz)) < 3);
            assert(std::abs(pitchError(thick, hz)) < 3);
            for (size_t i = 0; i < thin.size(); ++i) thin[i] -= thick[i];
            assert(rms(thin) > .002);
        }
        // Doubling the shell size halves its modal frequencies, but
        // turning the size dial must not retune the played string.
        const double hz = model ? 298 : 99;
        auto small = impulse(model, false, 0, .5f);
        auto large = impulse(model, false, 1, .5f);
        auto strength = [](const Signal& x, double f) { return std::abs(bin(x, f, 0, 8192)); };
        assert(strength(small, 4 * hz) > 4 * strength(large, 4 * hz));
        assert(strength(large, hz / 4) > 4 * strength(small, hz / 4));
        v.set(BodySize, 0);
        auto dry = play(v, 57);
        v.set(BodySize, 1);
        assert(dry == play(v, 57));
        for (bool choir : {false, true}) {
            auto shortTail = impulse(model, choir, .5f, 0);
            auto longTail = impulse(model, choir, .5f, 1);
            assert(rms(longTail, 8820) > 4 * rms(shortTail, 8820));
            assert(rms(longTail, 17640) < rms(longTail, 1));
        }
    }
    std::puts("Size: 12 tuned string extremes, body octave shifts and independent tails passed");
}

static void stringContact() {
    // Isolate position-selective loss from the dry path, room and body.
    // Halfway along the string, partial 2 has a node and 3 an antinode.
    // A third of the way along, partial 3 survives instead.
    auto partial = [](float point, int harmonic) {
        String string;
        string.pluck(.12f, .8f, .25f, 0);
        string.tune(300.f, .997f, block, .00032f, point);
        Signal x(12000);
        for (float& s : x) s = string.step(0);
        return std::abs(bin(x, 147. * harmonic, 6000, 6000));
    };
    assert(partial(.5f, 2) > 6 * partial(1.f / 3, 2));
    assert(partial(1.f / 3, 3) > 6 * partial(.5f, 3));

    for (int model : {0, 1}) {
        Voice v;
        v.set(Model, model);
        v.set(Scoop, 0);
        v.set(Sawari, 0);
        v.set(Sympathy, 0);
        v.set(Balance, 0);
        v.set(Decay, 1);
        v.set(BeatRate, 1);
        v.set(Vibration, 0);
        auto free = play(v, 69);
        v.set(Vibration, 1);
        auto split = play(v, 69);
        auto partner = [](const Signal& x) { return std::abs(bin(x, 447.76, 2800, 18000)); };
        assert(partner(split) > 10 * partner(free));
        // Removing the palm must not uncover a still-running loud note.
        v.pluck(57, .8f);
        float l[block], r[block];
        for (int i = 0; i < 30; ++i) v.render(l, r);
        v.set(Damping, 1);
        for (int i = 0; i < 70; ++i) v.render(l, r);
        v.set(Damping, 0);
        for (int i = 0; i < 100; ++i) {
            v.render(l, r);
            for (float sample : l) assert(std::abs(sample) < .0001f);
        }
    }
    std::puts("String: second polarization, harmonic nodes and non-rebounding palm mute passed");
}

static void modulation() {
    Modulator m;
    auto tick = [&](Source source) { return m.step(source, .65f, 1.f / 32, sine); };
    m.start(60, 123);
    assert(tick(Source::Velocity) == .65f && tick(Source::Key) == 0);
    m.start(48, 123);
    assert(tick(Source::Key) == -.5f);
    m.start(72, 123);
    assert(tick(Source::Key) == .5f);
    m.start(60, 123);
    float held = tick(Source::Random);
    for (int i = 0; i < 100; ++i) assert(tick(Source::Random) == held);
    m.start(60, 456);
    assert(tick(Source::Random) != held);
    m.start(60, 123);
    assert(tick(Source::Drift) == held);
    for (int i = 1; i < 32; ++i) tick(Source::Drift);
    assert(tick(Source::Drift) != held);
    m.start(60, 123);
    assert(tick(Source::Pluck) == 1);
    for (int i = 1; i < 32; ++i) tick(Source::Pluck);
    assert(std::abs(tick(Source::Pluck) - std::exp(-1.)) < .001);
    m.start(60, 123);
    for (int i = 0; i < 32; ++i)
        assert(std::abs(tick(Source::Lfo) - std::sin(tau * i / 32)) < .00001);
    std::puts("Per-strike velocity, key tracking, held random, drift, envelope and LFO passed");
}

static void performanceMatrix() {
    Parameters p{};
    for (int i = 0; i < count; ++i) p[i] = specs[i].initial;
    p[Env1Attack] = 0;
    p[Lfo1Wave] = p[Lfo2Wave] = 4; // square starts at +1
    p[Env2Wave] = 2; // AR, zero attack
    p[Env1Sustain] = 1;
    Performance controls;
    for (int d = 0; d < int(Destination::Count); ++d) {
        for (int s = 0; s < 4; ++s) {
            int slot = depthId(Destination(d), s);
            p[slot] = -.7f;
            controls.start(p, 60, 123);
            auto cv = controls.tick(p, true, .75f, 120, block);
            for (int i = 0; i < int(Destination::Count); ++i)
                assert(cv.depth[i] == (i == d ? -.7f : 0));
            p[slot] = 0;
        }
    }
    p[depthId(Destination::Press, 0)] = .75f;
    p[depthId(Destination::Press, 1)] = -.25f;
    p[depthId(Destination::Damping, 2)] = .6f;
    p[depthId(Destination::Damping, 3)] = .6f;
    controls.start(p, 60, 123);
    auto cv = controls.tick(p, true, 1, 120, block);
    assert(cv(Destination::Press) == .5f && cv(Destination::Damping) == 1);

    for (int shape : {0, 1, 2}) {
        p[Env1Wave] = shape;
        p[Env1Attack] = p[Env1Decay] = p[Env1Release] = .02f;
        p[Env1Sustain] = .4f;
        for (int loop : {0, 1}) {
            p[Env1Loop] = loop;
            Envelope e;
            e.start();
            auto advance = [&](bool held) { return e.tick(&p[Env1Wave], held, .002f); };
            int peaks = 0;
            float prior = 0;
            for (int i = 0; i < 120; ++i) {
                float y = advance(true);
                if (y > .95f && prior < .95f) ++peaks;
                prior = y;
            }
            assert(loop ? peaks >= 4 : peaks == 1);
            if (!loop) assert(std::abs(prior - (shape == 0 ? .4f : shape == 1 ? 0.f : 1.f)) < .0001f);
            for (int i = 0; i < 30; ++i) advance(false);
            assert(e.done());
        }
    }
    p[Lfo1Wave] = 2; // unipolar ramp
    p[Lfo1Polarity] = 0;
    p[Lfo1Rate] = 13; // 8 steps at 120 bpm = 1 s
    p[Lfo1Retrig] = 0;
    p[depthId(Destination::Vibration, 2)] = 1;
    controls = {};
    auto phase = [&]() {
        controls.start(p, 64, 987);
        return controls.tick(p, true, .5f, 120, block)(Destination::Vibration);
    };
    assert(phase() == 0 && phase() > 0);
    p[Lfo1Retrig] = 1;
    assert(phase() == 0);
    for (int wave = 0; wave < 6; ++wave) {
        Lfo lfo;
        p[Lfo1Wave] = wave;
        float lo = 1, hi = 0;
        for (int i = 0; i < 400; ++i) {
            float y = lfo.tick(&p[Lfo1Wave], 120, float(block) / rate);
            assert(y >= 0 && y <= 1);
            lo = std::min(lo, y);
            hi = std::max(hi, y);
        }
        assert(hi - lo > .5f);
    }
    std::puts("64 independent depths, simultaneous routes, stage loops, free phase and six LFO shapes passed");
}

static void chordAndRoom() {
    ChordBatch batch;
    int patchA = 0, patchB = 0;
    auto top = batch.join(&patchA, 0, 69);
    auto solo = batch.join(&patchB, 0, 48);
    auto low = batch.join(&patchA, 1, 50);
    auto cut = batch.join(&patchA, 2, 57);
    cut.cancel();
    auto highOrder = top.take();
    assert(highOrder.rank == 1 && highOrder.count == 2);
    assert(solo.take().count == 1 && low.take().rank == 0);
    assert(batch.join(&patchA, 2, 62).take().count == 1);

    Voice player(3);
    player.set(Humanize, 1);
    float l[block], r[block];
    player.pluck(69, .8f, {3, 4});
    player.render(l, r);
    assert(player.active() && !rms(Signal(l, l + block)));
    player.release();
    assert(!player.active());
    // A stolen, waiting stroke cannot fire later; an isolated note on a
    // high-numbered lane starts immediately, like a fresh solo strike.
    player.pluck(69, .8f, {3, 4});
    auto immediate = onset(player, 50);
    assert(immediate.front() != 0);
    player.reset();
    auto first = onset(player, 50);
    player.reset();
    assert(onset(player, 50) == first);

    Room room;
    double early = 0, late = 0, end = 0, stereo = 0;
    for (int i = 0; i < 600; ++i) {
        std::fill_n(l, block, 0.f);
        std::fill_n(r, block, 0.f);
        if (i == 2) l[0] = r[0] = 1;
        room.process(l, r, block, 1);
        for (int t = 0; t < block; ++t) {
            assert(std::isfinite(l[t]) && std::isfinite(r[t]));
            double power = l[t]*l[t] + r[t]*r[t];
            int elapsed = (i - 2) * block + t;
            if (elapsed > 0 && elapsed < 557) assert(power == 0);
            if (elapsed >= 557 && i < 80) early += power;
            if (i >= 80 && i < 160) late += power;
            if (i > 550) end += power;
            stereo += std::abs(l[t] - r[t]);
        }
    }
    assert(early > .01 && late > .00001 && late < early && end < 1e-8 && stereo > 1);
    room.reset();
    std::fill_n(l, block, .123f);
    std::fill_n(r, block, -.43f);
    room.process(l, r, block, 0);
    for (int i = 0; i < block; ++i) assert(l[i] == .123f && r[i] == -.43f);
    std::puts("Chord grouping, cancellation, solo timing, room decay and bypass passed");
}

static void tails() {
    int longest = 0;
    for (int model : {0, 1}) for (int note : {24, 57, 96, 127}) for (int extreme : {-1, 0, 1}) {
        Voice v;
        if (extreme) {
            for (int i = Position; i < Volume; ++i) v.set(i, extreme > 0 ? specs[i].hi : specs[i].lo);
            v.set(Volume, 1);
        }
        v.set(Model, model);
        v.pluck(note, 1);
        StringBed bed;
        float l[block], r[block], peak = 0;
        int frames = 0;
        while (v.active() && frames < rate * 9) {
            if (frames == block * 70) v.release();
            v.render(l, r);
            v.resonate(bed, l, r);
            for (auto channel : {l, r}) for (int i = 0; i < block; ++i) {
                assert(std::isfinite(channel[i]) && std::abs(channel[i]) < 1);
                peak = std::max(peak, std::abs(channel[i]));
            }
            frames += block;
        }
        assert(!v.active() && peak > .005f);
        v.render(l, r);
        for (int i = 0; i < block; ++i) assert(l[i] == 0 && r[i] == 0);
        longest = std::max(longest, frames);
    }
    std::printf("24 finite bounded release tails; longest total %.3f s\n", double(longest) / rate);
}

static void demo(const char* path) {
    host::Wav wav;
    wav.channels = 2;
    wav.sample_rate = rate;
    Voice pair[] = {Voice(0), Voice(1)};
    StringBed bed;
    constexpr int notes[] = {50, 57, 62, 65, 64, 57, 53, 50, 50, 50, 57, 62, 55, 53, 50, 45,
                             50, 57, 65, 62, 69, 65, 64, 62};
    float peak = 0;
    for (int step = 0; step < 24; ++step) {
        Voice& v = pair[step % 2];
        int part = step / 8;
        v.set(Model, part == 1);
        v.set(Position, .1f + .14f * (step % 4));
        v.set(Sawari, part == 1 ? .45f : .25f);
        v.set(Sympathy, part == 2 ? .94f : .34f);
        v.set(Drift, part == 2 ? .45f : .16f);
        v.set(Press, 0);
        v.set(Scoop, part == 2 ? -1.3f : .14f);
        v.pluck(notes[step], step % 3 ? .72f : .92f);
        int length = step % 8 == 7 ? 480 : (step % 4 == 1 ? 68 : 134);
        for (int i = 0; i < length; ++i) {
            if (i == 45 && step % 8 == 3) v.set(Press, 2);
            if (i == 104) v.set(Press, 0);
            if (i == 50 && part == 1) v.release();
            if (i == 180) for (auto& voice : pair) voice.release();
            float a[block], b[block], c[block], d[block];
            pair[0].render(a, b);
            pair[1].render(c, d);
            for (int j = 0; j < block; ++j) { a[j] += c[j]; b[j] += d[j]; }
            v.resonate(bed, a, b);
            for (int j = 0; j < block; ++j) for (float sample : {a[j], b[j]}) {
                sample *= .72f;
                if (step == 23 && i >= length - 40) sample *= (length - i - 1) / 40.f;
                peak = std::max(peak, std::abs(sample));
                assert(std::isfinite(sample) && std::abs(sample) < 1);
                wav.data.push_back(int16_t(sample * 32767));
            }
        }
    }
    assert(peak > .2f && host::WriteWav(path, wav));
    std::printf("WAV %.3f s, peak %.3f: %s\n", double(wav.frames()) / rate, peak, path);
}

int main(int argc, char** argv) {
    assert(argc == 2);
    std::setbuf(stdout, nullptr);
    articulation();
    handContact();
    character();
    soundbox();
    sharedBed();
    sizesAndDecay();
    stringContact();
    modulation();
    performanceMatrix();
    chordAndRoom();
    tails();
    demo(argv[1]);
}
