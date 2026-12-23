#include "engine.h"
#include "../host/wav.h"
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <limits>
#include <new>
#include <vector>

using namespace bow;
using Samples = std::vector<float>;
static void check(bool condition, const char* failure) {
    if (!condition) { std::fprintf(stderr, "FAIL %s\n", failure); std::exit(1); }
}

static Samples play(Engine& e, int blocks, host::Wav* wav = nullptr, float bend = 0) {
    Samples data;
    for (int i = 0; i < blocks; ++i) {
        float l[128], r[128];
        e.render(l, r, 128, bend);
        for (int n = 0; n < 128; ++n) {
            for (float x : {l[n], r[n]}) {
                check(std::isfinite(x) && std::abs(x) <= .8f, "nonfinite or excessive output");
                if (wav) wav->data.push_back(static_cast<int16_t>(32767 * x));
            }
            data.push_back((l[n] + r[n]) / 2);
        }
    }
    return data;
}

static double rms(const Samples& x) {
    double sum = 0;
    for (float v : x) sum += v*v;
    return std::sqrt(sum / x.size());
}

// Find the first high normalized autocorrelation peak, not just a peak
// around the expected frequency: an octave error must fail too.
static double fundamental(const Samples& x) {
    auto corr = [&](int lag) {
        double xx = 0, xy = 0;
        for (int j = 0; j < 4096; ++j) {
            const double a = x[j], b = x[j + lag];
            xy += a*b;
            xx += a*a + b*b;
        }
        return 2 * xy / (xx + 1.e-18);
    };
    double a = corr(7), b = corr(8);
    for (int lag = 8; lag < 1100; ++lag) {
        const double c = corr(lag + 1);
        if (b > .86 && b > a && b >= c)
            return rate / (lag + .5 * (a - c) / (a - 2*b + c));
        a = b;
        b = c;
    }
    return 0;
}

// Measure partials for a short stationary window; compare ratios, not gain.
static double partial(const Samples& x, double hz) {
    double re = 0, im = 0;
    for (int i = 0; i < 2048; ++i) {
        const double phase = 6.283185307 * i;
        const double v = x[i] * (1 - std::cos(phase / 2048));
        re += v * std::cos(phase * hz / rate);
        im += v * std::sin(phase * hz / rate);
    }
    return re*re + im*im;
}

static void character() {
    Engine e;
    e.start(36, .9f);
    play(e, 200);
    const auto cello = play(e, 30);
    e.start(69, .9f);
    const auto stroke = play(e, 200);
    const auto violin = play(e, 30);
    const double c = partial(cello, 327) / partial(cello, 131);
    const double v = partial(violin, 880) / partial(violin, 440);
    std::printf("C2 H5:H2 %+.1f dB, A4 H2:H1 %+.1f dB\n", 10*std::log10(c), 10*std::log10(v));
    // Broad regression bands around the measured VSCO-2 CE spectral balance.
    check(c > .3 && c < 15 && v > .7 && v < 16, "fundamental-heavy string without body peaks");
    e.reset();
    e.start(69, .9f);
    const auto second = play(e, 200);
    e.stop();
    play(e, 160);
    e.start(69, .9f);
    check(second != play(e, 200), "repeated strokes are identical");
    e.reset();
    e.start(69, .9f);
    check(second == play(e, 200), "reset did not restore initial state");
    e.reset();
    e.start(69, .25f);
    check(rms(play(e, 200)) < .72 * rms(stroke), "weak velocity response");
    e.start(72, .7f, true);
    check(rms(play(e, 4)) > .01, "bow dropped out during finger change");
    play(e, 90);
    check(std::abs(fundamental(play(e, 55)) - 523.25) < 6, "finger change did not settle");
}

static void playing() {
    Contact contact;
    const float held = contact.grip(.86f, 1);
    contact.grip(1.01f, 1);
    check(!contact.stuck && contact.grip(.86f, 1) < held * .75f, "no friction memory");
    contact.grip(-.7f, 1);
    check(contact.stuck && contact.grip(-.86f, 1) == held, "wrong recapture threshold");
    BowArm arm;
    arm.begin(false);
    float prev = arm.motion;
    for (int step = 0; step < 1400; ++step) {
        arm.move(.8f, 128);
        check(std::abs(arm.motion - prev) < .25f, "abrupt bow reversal");
        prev = arm.motion;
    }
    check(arm.reversals == 2, "held bow never changes direction");
    Engine e;
    e.start(38, .9f);
    double quietest = 1;
    for (int i = 0; i < 60; ++i) {
        const double level = rms(play(e, 25));
        if (i) quietest = std::min(level, quietest);
    }
    const double sustained = fundamental(play(e, 55));
    std::printf("D2 after bow change %.2f Hz, minimum 73 ms RMS %.4f\n", sustained, quietest);
    check(quietest > .005 && std::abs(sustained - 73.42) < 1, "lost string after bow change");
    auto sample = [](int family, int string, Stroke style, float sympathy) {
        Engine e;
        e.set(Model, family + 2);
        e.set(String, string);
        e.set(Bowing, style);
        e.set(Sympathy, sympathy);
        e.start(60, .8f);
        return play(e, 160);
    };
    const auto normal = sample(Cello, 0, Natural, 0);
    auto difference = [](Samples a, const Samples& b) {
        for (size_t i = 0; i < a.size(); ++i) a[i] -= b[i];
        return rms(a);
    };
    for (int f : {Bass, Viola, Violin})
        check(difference(sample(f, 0, Natural, 0), normal) > .015, "instrument selector inert");
    check(difference(sample(Cello, 1, Natural, 0), normal) > .005, "string selector inert");
    check(difference(sample(Cello, 0, Natural, 1), normal) > .0001, "no sympathetic response");
    auto dolce = sample(Cello, 0, Dolce, 0), hard = sample(Cello, 0, Martele, 0);
    dolce.resize(2205);
    hard.resize(2205);
    check(rms(hard) > 1.4 * rms(dolce), "no attack contrast");
    e.reset();
    e.set(Bowing, Detache);
    e.start(60, .8f);
    play(e, 55);
    e.stop();
    play(e, 75);
    check(!e.active(), "detached note hung");
    std::puts("PASS friction memory, bow change, instrument, string, sympathy and articulations");
}

// Compare the contact and established tone at the same note, with identical
// stroke seed and patch. Normalizing the onset by sustain rejects gain alone.
static void velocityResponse(const char* path = nullptr) {
    host::Wav wav;
    wav.channels = 2;
    bool valid = true;
    for (int key : {30, 38, 57, 69}) {
        const bool audition = path && (key == 38 || key == 69);
        double soft = 0, softAttack = 0, previous = 0;
        for (int midi : {24, 48, 76, 102, 127}) {
            Engine e;
            host::Wav* sink = audition ? &wav : nullptr;
            e.start(key, midi / 127.f);
            const double first = rms(play(e, 17, sink));
            play(e, 121, sink);
            const auto held = play(e, 75, sink);
            const double level = rms(held);
            const double cents = 1200 * std::log2(fundamental(held) / (440 * std::exp2((key-69)/12.)));
            if (midi == 24) { soft = level; softAttack = first / level; }
            if (midi == 127) {
                const double range = 20 * std::log10(level / soft);
                const double bite = 20 * std::log10(first / level / softAttack);
                std::printf("MIDI %d, velocities 24..127: sustain %+.1f dB, relative attack %+.1f dB\n", key, range, bite);
                valid &= range > 9 && bite > 3;
            }
            if (!(std::abs(cents) < 20 && level > .002 && level > previous * 1.04)) {
                std::printf("Unexpected velocity %d at note %d: %+.1f cents, RMS %.5f after %.5f\n", midi, key, cents, level, previous);
                valid = false;
            }
            previous = level;
            e.stop();
            if (audition) play(e, midi == 127 ? 165 : 108, sink);
        }
    }
    if (path) {
        check(host::WriteWav(path, wav), "cannot write velocity study");
        return;
    }
    check(valid, "velocity response, attack contrast, or tuning");
    Engine e;
    e.start(60, 0);
    check(!e.active() && rms(play(e, 10)) == 0, "zero velocity started a stroke");
    e.start(62, .2f);
    play(e, 160);
    e.start(64, 1, true);
    const double first = rms(play(e, 4));
    play(e, 85);
    const double later = rms(play(e, 40));
    check(first > .002 && later > 1.4 * first, "slur did not carry through to the stronger dynamic");
}

static void pressureResponse() {
    // Match speed and rise time on an open string and remove hair noise.
    // With velocity affecting only those controls the resulting waveforms
    // would match. The remaining difference comes from the contact force.
    auto isolated = [](float v) {
        Engine e;
        const auto touch = Touch::at(v, Natural);
        e.set(Speed, .22f / touch.travel);
        e.set(Attack, .06f / touch.rise);
        e.set(Rosin, 0);
        e.start(69, v);
        return play(e, 65);
    };
    auto soft = isolated(.25f);
    const auto hard = isolated(1);
    for (size_t i = 0; i < hard.size(); ++i) soft[i] -= hard[i];
    const double contrast = rms(soft) / rms(hard);
    std::printf("Matched-speed contact difference %.3f\n", contrast);
    check(contrast > .01, "velocity did not change grip at matched speed");
}

static void cavityResponse() {
    // No sound at the port before the shortest crossing. Check the full
    // Size range, including the longest bass path near the buffer limit.
    for (const auto& model : models) {
        for (float scale : {.63f, 1.f, 1.37f}) {
            Cavity box;
            box.tune(model.wood, scale);
            const int across = int(2 * model.wood.width * rate / (343 * scale));
            const int along = int(2 * model.wood.length * rate / (343 * scale));
            int arrival = -1;
            double first = 0, second = 0, late = 0;
            for (int i = 0; i < 22050; ++i) {
                const float pressure = box.process(i == 0 ? 1.f : 0.f);
                check(std::isfinite(pressure), "unstable cavity");
                if (arrival < 0 && pressure != 0) arrival = i;
                if (i < along) first += pressure * pressure;
                if (i >= along && i < along + 20) second += pressure * pressure;
                if (i > 20000) late += pressure * pressure;
            }
            check(arrival == across && first > .0001 && second > .0001 && late < first * 1.e-6,
                  "missing wall return or trapped cavity pressure");
        }
    }
    std::puts("PASS cavity travel and decay across four bodies at three sizes");
}

static void woodResponse() {
    // With radiation and sympathy muted, Size can reach the pickup only
    // through the bridge reflection. Keep gesture, note and noise identical.
    auto pickup = [](float size) {
        Engine e;
        e.set(Size, size);
        e.set(Body, 0);
        e.set(Sympathy, 0);
        e.set(Rosin, 0);
        e.start(38, .84f);
        return play(e, 90);
    };
    auto delta = pickup(.35f);
    const auto reference = pickup(.65f);
    for (size_t i = 0; i < delta.size(); ++i) delta[i] -= reference[i];
    const double change = rms(delta) / rms(reference);
    std::printf("Dry pickup change with body size %.5f\n", change);
    check(change > .001, "body cannot move the string");

    // Probe the body alone, without an envelope, hair, or ringing strings.
    // Neumann 08, 06, 04, 03: RMS of 50..70 ms relative to 0..20 ms.
    constexpr double measured[] = {-24.63, -24.36, -30.86, -40.87};
    for (int family = Bass; family <= Violin; ++family) {
        const auto& model = models[family];
        BodyFilter body;
        body.tune(model, .5f, .55f);
        Samples response;
        for (int i = 0; i < 22050; ++i) {
            const float impulse = i == 0 ? 1.f : 0.f;
            float mid, side;
            body.radiate(impulse, body.load(model, impulse), 1, 0, mid, side);
            response.push_back(mid);
        }
        auto energy = [&](int start) { return rms(Samples(response.begin()+start, response.begin()+start+882)); };
        const double initial = energy(0), ring = energy(2205), late = energy(21168);
        const double decay = 20*std::log10(ring/initial);
        std::printf("%s: 50 ms %+.1f dB, 480 ms %+.1f dB\n", instruments[family+1],
                    decay, 20*std::log10(late/initial));
        check(initial > .0001 && std::abs(decay - measured[family]) < 5 && late < .01 * ring,
              "body impulse did not ring and decay");
    }
}

static void motionResponse() {
    // Constant input isolates the duck from bow reversals and vibrato.
    for (float bpm : {90.f, 160.f}) {
        const float cycles[] = {1, 2, 4, 4.f/3, 3};
        for (int division = 1; division <= 5; ++division) {
            Motion fx;
            fx.prepare(bpm, division, 0, 128);
            const int period = std::lround(rate * 60 / (bpm * cycles[division - 1]));
            float previous = .2f;
            for (int i = 0; i < period * 2; ++i) {
                float l = .2f, r = .2f;
                fx.process(l, r, 0, 0, 0, 1, 1);
                check(l == r && std::abs(l - previous) < .003f, "pump edge or stereo mismatch");
                if (i == period + 240) check(l < .055f, "missed tempo dip");
                if (i == period * 9/10 || i == period * 19/10) check(l > .197f, "pump did not recover");
                previous = l;
            }
        }
    }
    Motion fx;
    auto steady = [&](float level) {
        float l = 0, r = 0;
        for (int i = 0; i < 4096; ++i) {
            l = level;
            r = .5f * level;
            fx.process(l, r, 1, 0, 0, 0, 1);
        }
        check(l == 2*r, "compressor moved the stereo centre");
        return l;
    };
    const float quiet = steady(.025f), loud = steady(.25f);
    check(quiet > .045f && loud < .22f && loud > 2 * quiet, "compressor did not reduce dynamics");
    // A sine makes discontinuities in a moving tape head easy to catch.
    float previous = 0;
    for (int i = 0; i < 60000; ++i) {
        float l = .25f * std::sin(6.2831853f * 440 * i / rate), r = -l;
        fx.process(l, r, 0, i < 30000 ? 1 : 0, 0, 0, 1);
        check(std::abs(l - previous) < .018f && r == -l, "tape clock step or channel skew");
        previous = l;
    }
    check(!fx.transport.age, "tape history survived bypass");
    std::puts("PASS pump timing at 90/160 BPM, linked compression and smooth tape modulation");
}

static void effectsResponse() {
    // Change one FX control under a held note. Compare the mid and side
    // against a voice with the same seed, including the smoothing interval.
    for (auto id : {Width, Chorus, Tape, Tremolo, Comp, Wear, Rotor, Pump}) {
        Engine dry, wet;
        dry.start(38, .84f);
        wet.start(38, .84f);
        check(play(dry, 75) == play(wet, 75), "FX baseline not repeatable");
        wet.set(id, controls[id].max);
        double midError = 0, sideError = 0;
        for (int block = 0; block < 120; ++block) {
            float l[128], r[128], a[128], b[128];
            dry.render(l, r, 128);
            wet.render(a, b, 128);
            for (int i = 0; i < 128; ++i) {
                const double dl = a[i] - l[i], dr = b[i] - r[i];
                midError += (dl+dr)*(dl+dr);
                sideError += (dl-dr)*(dl-dr);
            }
        }
        if (id == Width || id == Chorus)
            check(sideError > .01 && midError < 1.e-8, "widening inert or changed mono");
        else if (id == Rotor)
            check(sideError > .1 && midError > .001, "rotor motion or shading absent");
        else
            check(midError > .1, "level, tape or motion control inert");
    }
    // A constant centre signal makes an abrupt first delayed sample obvious.
    Effects insert;
    float previous = 0;
    for (int n = 0; n < 1024; ++n) {
        float l = .4f, r = .4f;
        insert.process(l, r, 1, 1, 0, 0, 5, 1);
        check(std::abs((l-r) - previous) < .01f, "chorus clicked on entry");
        previous = l-r;
    }
    Engine wet;
    for (int i = Width; i < Count; ++i) wet.set(i, controls[i].max);
    wet.set(Release, .025f);
    wet.start(45, 1);
    const auto first = play(wet, 110);
    wet.reset();
    wet.start(45, 1);
    check(first == play(wet, 110), "FX state leaked through reset");
    wet.stop();
    play(wet, 24);
    check(!wet.active() && rms(play(wet, 2)) == 0, "effect held voice awake");
    std::puts("PASS live width, chorus, mono fold, tape, tremolo, FX reset and sleep");
}

static void pizzicato() {
    for (int key = 28; key <= 88; ++key) {
        double ring = 0;
        for (Stroke style : {Pizzicato, PizzMute}) {
            Engine e;
            e.set(Bowing, style);
            e.set(Vibrato, 0);
            e.start(key, .8f);
            const double attack = rms(play(e, 12));
            const auto early = play(e, 45);
            const double hz = fundamental(early);
            const double cents = 1200 * std::log2(hz / (440 * std::exp2((key-69)/12.)));
            if (!(std::abs(cents) < 18))
                std::printf("Pizzicato %d MIDI %d: %.1f cents\n", style, key, cents);
            check(std::abs(cents) < 18 && attack > .01, "pluck pitch or missing attack");
            const double held = rms(play(e, 45));
            if (style == Pizzicato) ring = held;
            else check(held < .60 * ring, "muted string rang as long as open string");
            play(e, 110);
            check(rms(play(e, 12)) < .28 * attack, "pluck sustained like a bow");
        }
    }
    // Midpoint plucks cancel even harmonics; gain changes alone cannot
    // produce this contrast. Disable variation for an exact midpoint.
    auto octave = [](float position) {
        Engine string;
        string.set(Bowing, Pizzicato);
        string.set(Position, position);
        string.set(Variation, 0);
        string.set(Rosin, 0);
        string.set(Body, 0);
        string.start(50, .8f);
        play(string, 15);
        auto x = play(string, 24);
        return partial(x, 293.66) / partial(x, 146.83);
    };
    check(octave(.25f) > 10 * octave(1), "pluck point did not shape harmonics");
    Engine e;
    e.set(Bowing, Pizzicato);
    e.start(50, .8f);
    const auto first = play(e, 80);
    e.start(53, .9f, true);
    check(rms(play(e, 12)) > .025, "legato suppressed a pluck");
    e.set(Bowing, Natural);
    e.start(50, .8f, true);
    play(e, 220);
    check(rms(play(e, 25)) > .02, "could not return to a held bow");
    e.set(Bowing, Pizzicato);
    e.start(50, .8f);
    play(e, 2000);
    check(!e.active(), "spent string kept voice awake");
    e.reset();
    e.start(50, .8f);
    check(first == play(e, 80), "pluck reset left stale energy");
    std::puts("PASS open and muted plucks MIDI 28..88, re-pluck, bow transition and sleep");
}

static void strokeVariation() {
    // Noise, alternating polarity and different output gains must not pass
    // this test. Compare the attack to the sustain and the balance of partials.
    struct Range {
        double low = 1.e9, high = -1.e9;
        void add(double x) { low = std::min(low, x); high = std::max(high, x); }
        double span() const { return high - low; }
    };
    for (float amount : {0.f, 1.f}) {
        Engine e;
        e.set(Variation, amount);
        e.set(Rosin, 0);
        e.set(Vibrato, 0);
        e.set(Release, .08f);
        Range attack, color, sustain;
        Samples attacks;
        for (int i = 0; i < 10; ++i) {
            e.start(38, .8f);
            auto onset = play(e, 15);
            attacks.insert(attacks.end(), onset.begin(), onset.end());
            play(e, 43);
            const auto held = play(e, 58);
            const double level = rms(held);
            check(level > .005 && std::abs(fundamental(held) - 73.42) < 1, "variation lost D2");
            attack.add(20 * std::log10(rms(onset) / level));
            sustain.add(20 * std::log10(level));
            double low = 0, high = 0;
            for (int h = 1; h <= 14; ++h) (h <= 3 ? low : high) += partial(held, h * 73.416);
            color.add(10 * std::log10(high / low));
            e.stop();
            play(e, 50);
            check(!e.active(), "residual motion in repeat test");
        }
        std::printf("D2 Variation %.0f%%: attack span %.2f, color %.2f, sustain %.2f dB\n",
                    100 * amount, attack.span(), color.span(), sustain.span());
        if (amount == 0) check(attack.span() < 2 && color.span() < 2, "variation bypass");
        else check(attack.span() > 4 && color.span() > 2.5 && sustain.span() < 6, "no controlled stroke contrast");
        e.reset();
        for (int i = 0; i < 10; ++i) {
            e.start(38, .8f);
            const auto onset = play(e, 15);
            check(std::equal(onset.begin(), onset.end(), attacks.begin() + i * onset.size()),
                  "stroke sequence depends on previous gate length or reset");
            e.stop();
            play(e, 50);
        }
    }
}

static void modulation() {
    float base[Count], current[Matrix];
    for (int i = 0; i < Count; ++i) base[i] = controls[i].initial;
    Modulators mod{};
    for (auto dest : destinations) {
        const int first = depthId(dest);
        const float span = dest == Pitch ? 12 : controls[dest].max - controls[dest].min;
        for (int s = 0; s < sources; ++s) {
            std::copy_n(base, Matrix, current);
            mod.value[s] = .5f;
            base[first+s] = base[dest] < controls[dest].max - .125f*span ? .25f : -.25f;
            mod.apply(base, current, 1);
            for (int i = 0; i < Matrix; ++i) {
                float expected = base[i] + (i == dest ? .5f*base[first+s]*span : 0);
                check(std::abs(current[i]-expected) < 1.e-5f, "matrix depth, scale or crosstalk");
            }
            mod.value[s] = base[first+s] = 0;
        }
    }
    base[depthId(Volume)] = 1;
    base[depthId(Volume)+1] = -1;
    mod.value[0] = mod.value[1] = 1;
    mod.apply(base, current, 1);
    check(current[Volume] == base[Volume], "depths clipped before summing");
    base[Lfo1Wave] = 2; // saw up, eight steps
    base[Lfo1Polarity] = 0;
    base[Lfo2Retrig] = 0;
    base[Lfo2Wave] = 2;
    base[Lfo2Polarity] = 0;
    base[Lfo2Rate] = 0;
    base[Lfo2Hz] = 1;
    mod.strike(base);
    for (int j = 0; j < 86; ++j) mod.tick(base, true, 128, 120, 123);
    mod.tick(base, true, 0, 60, 123);
    check(std::abs(mod.value[2]-.25f)<.001f, "eight steps at 120 BPM");
    for (int j = 0; j < 86; ++j) mod.tick(base, true, 128, 60, 123);
    mod.tick(base, true, 0, 60, 123);
    check(std::abs(mod.value[2]-.375f)<.001f, "tempo change reset the clock");
    mod.strike(base);
    mod.tick(base, true, 0, 60, 123);
    check(mod.value[2] == 0 && std::abs(mod.value[3]-.5f)<.001f, "note/free LFO retrigger");
    base[Env1Wave] = 1;
    base[Env1Loop] = 1;
    base[Env1Attack] = base[Env1Decay] = .04f;
    mod.strike(base);
    int peaks = 0;
    for (int j=0; j<100; ++j) {
        mod.tick(base, true, 128, 120, 123);
        peaks += mod.value[0] == 1;
    }
    check(peaks == 4, "AD envelope stopped looping");
    for (int j=0; j<95; ++j) mod.tick(base, false, 128, 120, 123);
    check(mod.value[0] == 0, "looping envelope ignored key up");
    for (int wave = 0; wave < 6; ++wave) {
        base[Lfo1Wave] = wave;
        base[Lfo1Rate] = lastRate;
        mod.strike(base);
        float lo = 1, hi = 0;
        for (int j = 0; j < 200; ++j) {
            mod.tick(base, true, 128, j ? 148 : std::numeric_limits<float>::quiet_NaN(), 123);
            lo = std::min(lo, mod.value[2]); hi = std::max(hi, mod.value[2]);
        }
        check(lo >= 0 && hi <= 1 && hi-lo > .7f, "LFO wave range");
    }
    std::puts("PASS 68 signed routes, clock, retrigger, loop, key up and six waves");
}

// Delay histories are initialized lazily. Unlike CE's zero-filled slots,
// exercise cold and reused voices with NaNs in all unwritten samples.
static void coldHistory() {
    auto take = [](unsigned char fill) {
        alignas(Engine) unsigned char storage[sizeof(Engine)];
        std::fill_n(storage, sizeof(storage), fill);
        Engine& e = *new (storage) Engine(1);
        e.set(Chorus, 1);
        e.set(Wear, 1);
        e.set(Flex, .85f);
        e.set(Tilt, .36f);
        e.set(Finger, .32f);
        e.set(Stiffness, .65f);
        e.set(Bowing, PizzMute);
        e.start(28, .85f);
        auto result = play(e, 30);
        e.reset();
        e.start(28, .85f);
        check(play(e, 30) == result, "delay history survived reset");
        e.~Engine();
        return result;
    };
    check(take(0) == take(0xff), "unwritten delay history affected output");
    std::puts("PASS cold and reused delay histories");
}

static void verify() {
    coldHistory();
    modulation();
    pizzicato();
    strokeVariation();
    motionResponse();
    effectsResponse();
    cavityResponse();
    woodResponse();
    velocityResponse();
    pressureResponse();
    character();
    playing();
    bool valid = true;
    for (int note = 28; note <= 88; ++note) {
        Engine e;
        e.start(note, .8f);
        play(e, 85);
        const double early = rms(play(e, 55));
        play(e, 345);
        auto held = play(e, 55);
        const double hz = fundamental(held), late = rms(held);
        const double cents = 1200 * std::log2(hz / (440 * std::exp2((note-69)/12.)));
        const bool ok = std::abs(cents) < 18 && early > .01 && late > .01 && late > .48 * early;
        if (!ok || note % 12 == 0 || note == 69 || note == 88)
            std::printf("MIDI %2d: %7.2f Hz %+6.1f cents RMS %.4f -> %.4f\n", note, hz, cents, early, late);
        valid &= ok;
        e.stop();
        check(e.active() && rms(play(e, 5)) > .001, "missing release");
        play(e, 160);
        check(!e.active() && rms(play(e, 2)) == 0, "voice did not sleep");
    }
    check(valid, "pitch or sustain");
    Engine e;
    e.start(69, .85f);
    play(e, 64);
    e.set(Release, .025f);
    e.stop();
    play(e, 24);
    check(!e.active(), "release step on note-off row");
    e.set(Position, std::numeric_limits<float>::quiet_NaN());
    e.start(69, .85f);
    play(e, 64, nullptr, 2);
    check(std::abs(fundamental(play(e, 50, nullptr, 2)) - 493.88) < 5, "pitch bend");
    for (int mask = 0; mask < 64; ++mask) {
        Engine e;
        for (int i = 0; i < Count; ++i) e.set(i, mask & (1 << (i % 6)) ? controls[i].max : controls[i].min);
        e.set(Volume, 1);
        e.start(mask & 1 ? 0 : 127, 1);
        play(e, 42);
        e.start(55, .75f, true);
        for (int i = 0; i < Count; ++i) e.set(i, mask & (1 << (i % 6)) ? controls[i].min : controls[i].max);
        e.set(Volume, 1);
        play(e, 42, nullptr, -2);
        e.stop();
        play(e, 8);
    }
    std::puts("PASS MIDI 28..88 pitch, sustain, release, sleep, pitch bend and 64 paired control corners");
}

static void demo(const char* path) {
    host::Wav wav;
    wav.channels = 2;
    Engine e;
    for (int key : {36, 43, 48, 50, 55, 62, 69, 67, 64, 62}) {
        if (key == 55) {
            e.set(Vibrato, .28f);
            e.set(Attack, .025f);
            e.set(Size, .43f);
        }
        e.start(key, key == 43 || key == 67 ? .62f : .9f);
        play(e, key == 36 || key == 69 ? 360 : 135, &wav);
        if (key == 69) {
            e.set(Speed, .78f);
            e.set(Pressure, .55f);
            play(e, 190, &wav);
        }
        e.stop();
        play(e, 32, &wav);
    }
    play(e, 150, &wav);
    check(host::WriteWav(path, wav), "cannot write WAV");
    std::printf("Wrote %s: %zu stereo frames\n", path, wav.frames());
}

// One unprocessed voice. The two phrases use only available performance
// controls; no external samples, doubling, normalization or reverb.
static void solo(const char* path) {
    host::Wav wav;
    wav.channels = 2;
    Engine e;
    auto stroke = [&](int key, float velocity, int length, bool slur = false) {
        e.start(key, velocity, slur);
        play(e, length, &wav);
    };
    auto lift = [&](int length) { e.stop(); play(e, length, &wav); };
    auto swell = [&](float start, float end, int length) {
        for (int i = 0; i < length; ++i) {
            e.set(Speed, start + (end - start) * i / (length - 1));
            play(e, 1, &wav);
        }
    };
    e.set(Speed, .37f);
    e.set(Release, .57f);
    stroke(38, .78f, 95);
    swell(.37f, .65f, 205);
    stroke(41, .83f, 118, true);
    stroke(43, .72f, 109, true);
    lift(16);
    stroke(45, .88f, 165);
    swell(.65f, .39f, 190);
    lift(128);
    e.set(Attack, .065f);
    e.set(Vibrato, .34f);
    stroke(69, .8f, 185);
    swell(.39f, .62f, 145);
    stroke(72, .76f, 140, true);
    stroke(74, .88f, 210, true);
    lift(23);
    stroke(72, .71f, 134);
    stroke(69, .77f, 160, true);
    swell(.62f, .25f, 220);
    lift(300);
    check(host::WriteWav(path, wav), "cannot write solo");
    std::printf("Wrote %s: %zu stereo frames\n", path, wav.frames());
}

// Repeat the same motif in four registers with no mastering or effects.
static void familyDemo(const char* path) {
    host::Wav wav;
    wav.channels = 2;
    constexpr int keys[] = {30, 42, 54, 66};
    for (int f = Bass; f <= Violin; ++f) {
        Engine e;
        e.set(Model, f + 2);
        e.set(Bowing, Dolce);
        e.start(keys[f], .82f);
        play(e, 290, &wav);
        e.start(keys[f] + 3, .75f, true);
        play(e, 135, &wav);
        e.stop();
        play(e, 21, &wav);
        e.set(Bowing, Martele);
        e.start(keys[f] + 5, .88f);
        play(e, 124, &wav);
        e.stop();
        play(e, 20, &wav);
        e.set(Bowing, Natural);
        e.start(keys[f], .78f);
        play(e, 265, &wav);
        e.stop();
        play(e, 175, &wav);
    }
    check(host::WriteWav(path, wav), "cannot write four-instrument demo");
    std::printf("Wrote %s: %zu stereo frames\n", path, wav.frames());
}

static void celloDemo(const char* path) {
    host::Wav wav;
    wav.channels = 2;
    Engine e;
    e.set(Model, Cello + 2);
    e.set(Sympathy, .65f);
    e.set(Release, .57f);
    e.start(38, .9f);
    play(e, 1340, &wav); // include a real bow change before the shift
    e.start(41, .86f, true);
    play(e, 195, &wav);
    e.start(45, .72f, true);
    play(e, 202, &wav);
    e.stop();
    play(e, 17, &wav);
    e.set(Bowing, Detache);
    for (int key : {50, 50, 48}) {
        e.start(key, .78f);
        play(e, 88, &wav);
        e.stop();
        play(e, 33, &wav);
    }
    e.set(Bowing, Dolce);
    e.start(45, .79f);
    play(e, 228, &wav);
    e.start(41, .69f, true);
    play(e, 212, &wav);
    e.start(38, .82f, true);
    play(e, 340, &wav);
    e.stop();
    play(e, 375, &wav);
    check(host::WriteWav(path, wav), "cannot write exposed cello");
    std::printf("Wrote %s: %zu stereo frames\n", path, wav.frames());
}

int main(int argc, char** argv) {
    if (argc == 2) {
        velocityResponse(argv[1]);
    } else if (argc == 5) {
        demo(argv[1]);
        solo(argv[2]);
        familyDemo(argv[3]);
        celloDemo(argv[4]);
    } else {
        check(argc == 1, "expected four output paths");
        verify();
    }
}
