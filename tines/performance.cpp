// Compile with -I pointing at the desired engine revision.
#ifdef TINES_V2
#include <engine.h>
#else
#include <effects.h>
#endif
#include <array>
#include <cassert>
#include <cstdio>
#include <vector>
#include <string_view>

using namespace tines;

int main(int argc, char** argv) {
    assert(argc == 2);
    std::array<Voice, 4> keys;
    std::vector<float> pcm;
#ifndef TINES_V2
    Amplifier amp;
    const std::string_view mode(argv[1]);
    for (auto& voice : keys) {
        if (mode == "suitcase") {
            voice.set(Cabinet, 1.f);
            voice.set(Preamp, .44f);
            voice.set(Tremolo, .67f);
            voice.set(Speed, .34f);
            voice.set(Spread, 1.f);
        }
        if (mode == "trem" || mode == "stack") {
            voice.set(Tremolo, mode == "stack" ? .53f : .83f);
            voice.set(Speed, .32f);
            voice.set(Spread, .96f);
            voice.set(Chop, .81f);
            voice.set(LampDrive, .79f);
        }
        if (mode == "chorus" || mode == "stack") {
            voice.set(Chorus, mode == "stack" ? .64f : .88f);
            voice.set(ChorusSpeed, .48f);
            voice.set(Depth, .76f);
            voice.set(Dirt, .84f);
        }
        if (mode == "tape" || mode == "stack") {
            voice.set(Tape, mode == "stack" ? .53f : .85f);
            voice.set(Wear, .74f);
        }
        if (mode == "comp" || mode == "stack") {
            voice.set(Compression, mode == "stack" ? .63f : .88f);
            voice.set(Attack, .21f);
            voice.set(Recovery, .45f);
        }
    }
#endif
    auto wait = [&](int blocks) {
        for (int b = 0; b < blocks; ++b) {
            std::array<float, block> l{}, r{}, vl{}, vr{};
            for (auto& v : keys) {
                v.render(vl.data(), vr.data());
                for (int i = 0; i < block; ++i) {
                    l[i] += vl[i];
                    r[i] += vr[i];
                }
            }
#ifndef TINES_V2
            amp.process(l.data(), r.data(), keys[0]);
#endif
            for (int i = 0; i < block; ++i) {
                pcm.push_back(l[i]);
                pcm.push_back(r[i]);
            }
        }
    };
    auto shell = [&](int bass, int third, int seventh, int top, int vel) {
        keys[0].strike(bass, (vel - 11) / 127.f);
        wait(6);
        keys[1].strike(third, (vel - 8) / 127.f);
        wait(2);
        keys[2].strike(seventh, (vel - 6) / 127.f);
        wait(3);
        keys[3].strike(top, vel / 127.f);
    };
    auto lift = [&]() { for (auto& voice : keys) voice.release(); };

    // Staccato answer, then repeat the upper key while three notes ring.
    shell(38, 53, 60, 64, 78);
    wait(90); lift(); wait(88);
    shell(38, 53, 60, 64, 94);
    wait(54); lift(); wait(112);
    shell(43, 53, 59, 64, 74);
    wait(94);
    for (int velocity : {90, 112}) {
        keys[3].release();
        wait(10);
        keys[3].strike(64, velocity / 127.f);
        wait(94);
    }
    wait(64); lift(); wait(108);
    shell(36, 52, 59, 62, 85);
    wait(500); lift(); wait(92);
    shell(41, 57, 64, 67, 76);
    wait(655); lift(); wait(370);
    return std::fwrite(pcm.data(), sizeof(float), pcm.size(), stdout) == pcm.size() ? 0 : 1;
}
