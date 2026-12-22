// Host audition and gain calibration. Input rows come from decoded patch data:
// base values followed by full-scale offsets for M1-M6, velocity and pressure.
#include "effects.h"
#include "human.h"
#include "../host/wav.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <span>
#include <vector>

using namespace tines;
using Audio = std::vector<float>;
using Params = std::array<float, count>;
struct Patch {
    Params base;
    std::array<Params, 8> routes;
};

struct Event {
    int start, stop, velocity;
    std::array<int, 4> notes;
};
constexpr Event phrase[] = {
    {   0,  258,  74, {41, 57, 64, 67}},
    { 315,  413,  58, {41, 57, 64, 67}},
    { 475,  612, 111, {43, 53, 59, 64}},
    { 660,  764,  67, {69}},
    { 792,  887,  88, {67}},
    { 915, 1005, 118, {64}},
    {1040, 1360,  87, {36, 52, 59, 62}},
};

static Audio play(const Patch& patch, int route = -1, int blocks = (5*rate+block-1)/block,
                  std::span<const Event> score = phrase) {
    std::array<Player, 4> keys;
    Amplifier amp;
    Audio audio;
    audio.reserve(blocks * 2 * block);
    for (int b = 0; b < blocks; ++b) {
        for (auto& e : score) {
            if (b == e.stop)
                for (int k = 0; k < 4 && e.notes[k]; ++k) keys[k].lift();
            if (b != e.start) continue;
            float velocity = e.velocity / 127.f;
            for (int k = 0; k < 4; ++k) {
                for (int i = 0; i < count; ++i) {
                    float value = patch.base[i];
                    if (route != 6) value += velocity * patch.routes[6][i];
                    if (route >= 0 && route != 6) value += patch.routes[route][i];
                    keys[k].tone.set(i, value);
                }
                if (e.notes[k]) keys[k].press(&keys, e.notes[k], velocity);
            }
        }
        std::array<float, block> l{}, r{}, vl{}, vr{};
        for (auto& key : keys) {
            key.render(vl.data(), vr.data());
            for (int i = 0; i < block; ++i) {
                l[i] += vl[i];
                r[i] += vr[i];
            }
        }
        amp.process(l.data(), r.data(), keys[0].tone);
        for (int i = 0; i < block; ++i) {
            assert(std::abs(l[i]) < .981f && std::abs(r[i]) < .981f);
            audio.push_back(l[i]);
            audio.push_back(r[i]);
        }
    }
    return audio;
}

static double rms(const Audio& a) {
    double sum = 0;
    for (float s : a) sum += s*s;
    return std::sqrt(sum / a.size());
}

static float peakLevel(const Audio& audio) {
    float peak = 0;
    for (float x : audio) peak = std::max(peak, std::abs(x));
    return peak;
}

static void append(host::Wav& wav, const Audio& audio, double gain = 1., int seconds = 5) {
    int frames = seconds * rate;
    for (int i = 0; i < frames; ++i) {
        // Fade the last 50 ms only to join the independent takes.
        float fade = std::min(1.f, (frames-1-i) / (.05f*rate));
        for (int ch = 0; ch < 2; ++ch) {
            float x = audio[2*i+ch] * fade;
            assert(std::abs(x * gain) < .99);
            wav.data.push_back(std::lround(x * 32767 * gain));
        }
    }
}

int main(int argc, char** argv) {
    assert(argc == 2 || argc == 3);
    Patch patch;
    auto read = [](Params& params) {
        for (auto& x : params) if (std::scanf("%f", &x) != 1) std::abort();
    };
    read(patch.base);
    for (auto& route : patch.routes) read(route);
    if (std::string(argv[1]) == "--level") {
        // Match the actual patch volume, not just the preview WAV.
        float lo = .01f, hi = .94f;
        for (int step = 0; step < 10; ++step) {
            patch.base[Volume] = (lo + hi) * .5f;
            // A short, hard strike can reach the peak limit before RMS.
            auto audio = play(patch);
            if (rms(audio) < .118 && peakLevel(audio) < .899f) lo = patch.base[Volume];
            else hi = patch.base[Volume];
        }
        std::printf("%.5f\n", lo);
        return 0;
    }
    host::Wav wav;
    wav.channels = 2;
    if (argc == 3 && std::string(argv[2]) == "--performance") {
        // One chord or note at a time, measured in sixteenth notes at 120 BPM.
        auto at = [](int step) { return (step * rate + 4 * block) / (8 * block); };
        std::vector<Event> score;
        int start, stop, velocity;
        while (std::scanf("%d%d%d", &start, &stop, &velocity) == 3) {
            assert(0 <= start && start < stop && stop <= 64 && velocity > 0 && velocity <= 127);
            assert(score.empty() || score.back().stop <= at(start));
            Event e{at(start), at(stop), velocity, {}};
            for (int& key : e.notes)
                if (std::scanf("%d", &key) != 1 || key < 0 || key > 127) std::abort();
            assert(e.notes[0]);
            score.push_back(e);
        }
        assert(!score.empty());
        auto take = play(patch, -1, (8*rate+block-1)/block, score);
        assert(rms(take) > .01);
        append(wav, take, std::min(.108/rms(take), .90/peakLevel(take)), 8);
        return host::WriteWav(argv[1], wav) ? 0 : 1;
    }
    if (argc == 3 && std::string(argv[2]) == "--matrix") {
        auto on = play(patch);
        std::fill(patch.base.begin() + MatrixStart, patch.base.end(), 0.f);
        auto off = play(patch);
        const double a = rms(off), b = rms(on);
        const double target = std::min({.118, .91*a/peakLevel(off), .91*b/peakLevel(on)});
        append(wav, off, target/a);
        append(wav, on, target/b);
        for (size_t i = 0; i < on.size(); ++i) on[i] = on[i]/b - off[i]/a;
        assert(rms(on) > .02);
        return host::WriteWav(argv[1], wav) ? 0 : 1;
    }
    if (argc == 3) {
        assert(std::string(argv[2]) == "--tines");
        Audio previous;
        for (float value : {0.f, .25f, .5f, .75f, 1.f}) {
            patch.base[Tines] = value;
            Audio audio = play(patch);
            assert(previous != audio);
            append(wav, audio, .118 / rms(audio));
            previous.swap(audio);
        }
        return host::WriteWav(argv[1], wav) ? 0 : 1;
    }
    Audio base = play(patch);
    double level = rms(base);
    float peak = peakLevel(base);
    std::printf("volume %.3f RMS %.4f peak %.3f", patch.base[Volume], level, peak);
    std::fflush(stdout);
    assert(level > .109 && level < .126 && peak < .90f);
    // Compare the first chord at full macro, without velocity, and under pressure.
    for (int route = 0; route < 8; ++route) {
        auto changed = play(patch, route, 300);
        for (size_t i = 0; i < changed.size(); ++i) changed[i] -= base[i];
        double delta = rms(changed);
        assert(delta > .0001);
    }
    std::puts(" 6 macros + velocity + pressure active");
    append(wav, base);
    return host::WriteWav(argv[1], wav) ? 0 : 1;
}
