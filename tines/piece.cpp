// Read a block-timed performance: block, voice, MIDI key, MIDI velocity (0 = release).
// Write interleaved float32 stereo pairs: Stage, Stereo, Light.
#include "effects.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstdlib>

using namespace tines;
using Buffer = std::array<float, block>;

int main() {
    std::array<Voice, 4> voices;
    Voice colour;
    colour.set(Chorus, .48f);
    colour.set(ChorusSpeed, .32f);
    colour.set(Depth, .52f);
    colour.set(Dirt, .63f);
    colour.set(Tremolo, .27f);
    colour.set(Speed, .29f);
    colour.set(Spread, .93f);
    colour.set(LampDrive, 0);
    Voice light = colour;
    light.set(Chorus, .24f);
    light.set(Delay, .12f);
    light.set(Depth, .33f);
    // Headroom before all paths, so the safety knee never sets dynamics.
    for (auto& voice : voices) voice.set(Volume, .22f);
    Amplifier stage, pedals, subtle;
    std::array<bool, 128> seen{};
    std::array<int, 4> held{};
    int cursor = 0, attacks = 0;
    float peak = 0;
    auto playUntil = [&](int end) {
        assert(end >= cursor);
        for (; cursor < end; ++cursor) {
            Buffer l{}, r{}, a{}, b{};
            for (auto& voice : voices) {
                voice.render(a.data(), b.data());
                for (int i = 0; i < block; ++i) {
                    l[i] += a[i];
                    r[i] += b[i];
                }
            }
            a = l;
            b = r;
            Buffer lightL = l, lightR = r;
            stage.process(l.data(), r.data(), voices[0]);
            pedals.process(a.data(), b.data(), colour);
            subtle.process(lightL.data(), lightR.data(), light);
            std::array<float, 6 * block> output;
            for (int i = 0; i < block; ++i) {
                int j = i * 6;
                for (float sample : {l[i], r[i], a[i], b[i], lightL[i], lightR[i]}) {
                    assert(std::isfinite(sample) && std::abs(sample) < .82f);
                    peak = std::max(peak, std::abs(sample));
                    output[j++] = sample;
                }
            }
            if (std::fwrite(output.data(), sizeof(float), output.size(), stdout) != output.size())
                std::abort();
        }
    };

    int when, lane, pitch, velocity;
    while (std::scanf("%d%d%d%d", &when, &lane, &pitch, &velocity) == 4) {
        assert(lane >= 0 && lane < 4 && pitch > 0 && pitch < 128);
        playUntil(when);
        if (velocity) {
            assert(!held[lane] && velocity > 0 && velocity < 128);
            held[lane] = pitch;
            voices[lane].strike(pitch, velocity / 127.f);
            seen[velocity] = true;
            ++attacks;
        } else {
            assert(held[lane] == pitch);
            held[lane] = 0;
            voices[lane].release();
        }
    }
    for (int i = 1; i < 128; ++i) assert(seen[i]);
    playUntil(cursor + 420);
    for (auto& v : voices) assert(!v.active());
    std::fprintf(stderr, "%d attacks, 127/127 velocities, max %.4f below safety knee, all voices asleep\n",
                 attacks, peak);
}
