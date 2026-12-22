// Four bars on a sixteenth-note grid. All four fingers receive the same
// velocity and gate. Only the Human control changes between passes.
#include "human.h"
#include "effects.h"
#include "../host/wav.h"
#include <cassert>
#include <cstdio>

using namespace tines;
using Buffer = std::array<float, block>;

struct Hit {
    int step, length, velocity;
    std::array<int, 4> notes;
};
constexpr Hit score[] = {
    { 0, 5, 83, {41, 57, 64, 67}},  // Fmaj9
    { 6, 2, 64, {41, 57, 64, 67}},
    {10, 4, 76, {40, 55, 60, 69}},
    {16, 7, 88, {38, 53, 60, 64}},  // Dm9
    {25, 2, 66, {43, 53, 60, 69}},
    {28, 3, 94, {43, 53, 59, 64}},  // G13
    {32, 5, 73, {36, 52, 59, 62}},  // Cmaj9
    {38, 2, 57, {36, 52, 59, 64}},
    {41, 3, 85, {45, 55, 61, 65}},
    {45, 2, 97, {45, 55, 61, 70}},  // A7(b9)
    {48, 4, 81, {38, 53, 60, 69}},
    {53, 2, 72, {43, 53, 59, 64}},
    {56, 8, 63, {36, 52, 59, 62}},
};

constexpr int stepBlocks = 54, frames = rate * 11;
static std::vector<float> take(int percent) {
    std::array<Player, 4> keys;
    Amplifier stage;
    for (auto& key : keys) {
        key.tone.set(Human, percent * .01f);
        key.tone.set(Volume, .22f);
    }
    std::vector<float> audio;
    int cursor = 0, minSpread = 1000, maxSpread = 0, bassFirst = 0, topFirst = 0;
    auto until = [&](int end) {
        assert(cursor <= end);
        for (; cursor < end; ++cursor) {
            Buffer l{}, r{}, a{}, b{};
            for (auto& key : keys) {
                key.render(a.data(), b.data());
                for (int i = 0; i < block; ++i) {
                    l[i] += a[i];
                    r[i] += b[i];
                    assert(std::abs(l[i]) < .82f);
                }
            }
            stage.process(l.data(), r.data(), keys[0].tone);
            audio.insert(audio.end(), l.begin(), l.end());
        }
    };
    for (auto& hit : score) {
        int start = hit.step * stepBlocks;
        until(start);
        for (int i = 0; i < 4; ++i)
            keys[i].press(&keys, hit.notes[i], hit.velocity / 127.f);
        until(start + 1);
        bassFirst += !keys.front().pending();
        topFirst += !keys.back().pending();
        assert(!keys.front().pending() || !keys.back().pending());
        while (std::any_of(keys.begin(), keys.end(), [](auto& k) { return k.pending(); })) {
            assert(cursor < start + stepBlocks);
            until(cursor + 1);
        }
        int spread = cursor - start - 1;
        minSpread = std::min(spread, minSpread);
        maxSpread = std::max(spread, maxSpread);
        until(start + hit.length * stepBlocks);
        for (auto& key : keys) key.lift();
    }
    until((frames + block - 1) / block);
    assert(!percent ? !maxSpread : (minSpread && bassFirst && topFirst));
    for (auto& key : keys) assert(!key.active());
    audio.resize(frames);
    assert(audio.back() == 0);
    std::printf("Human %d%%: %.1f-%.1f ms, bass/top leads %d/%d\n", percent,
                minSpread * 1000. * block / rate, maxSpread * 1000. * block / rate,
                bassFirst, topFirst);
    return audio;
}

int main(int argc, char** argv) {
    assert(argc == 2);
    const std::string prefix = std::string(argv[1]) + "/TINES-Human-";
    host::Wav comparison;
    std::vector<float> previous;
    for (int percent : {0, 25, 50, 75, 100}) {
        auto audio = take(percent);
        double energy = 0;
        for (auto x : audio) energy += x*x;
        assert(energy > 0 && audio != previous);
        double gain = .125 / std::sqrt(energy / frames);
        host::Wav wav;
        for (auto x : audio) {
            assert(std::abs(x * gain) < .98);
            wav.data.push_back(std::lround(x * gain * 32767));
        }
        if (!host::WriteWav(prefix + std::to_string(percent) + ".wav", wav)) return 1;
        comparison.data.insert(comparison.data.end(), wav.data.begin(), wav.data.end());
        previous.swap(audio);
    }
    return host::WriteWav(prefix + "Compare.wav", comparison) ? 0 : 1;
}
