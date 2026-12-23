#pragma once

#include <algorithm>
#include "middle.h"
#include "../src/dsp/sample_view.h"

namespace cuts {

enum class ExitMode { Release, Drop, Transient };

// Bounded lookahead only for Transient exits. Compare successive 2 ms
// windows against the recent envelope. Require a new attack, not the sound
// already playing under the needle. A smooth or short source keeps its cue.
inline float nextAttack(const skan::SampleView& s, float cue, float hz) {
    float envelope = 0;
    for (int bin = 0; bin < 125; ++bin) {
        const float start = cue + hz * (.002f * bin);
        float peak = 0;
        for (int j = 0; j < 4; ++j) {
            const auto frame = uint32_t(start + hz * (.0005f * j));
            if (frame >= s.frames) return cue;
            const int16_t* p = s.data + frame * s.stride;
            peak = std::max(peak, skan::Abs(float(p[0])));
            if (s.stereo) peak = std::max(peak, skan::Abs(float(p[1])));
        }
        if (bin >= 6 && peak > 900 && peak > envelope * 3) return start;
        envelope = std::max(peak, envelope * .86f);
    }
    return cue;
}

// Advance in integer frames plus a fraction: a long WAV must not stall
// when a sub-frame increment becomes smaller than a float's resolution.
struct Runout {
    uint32_t frame = 0;
    float fraction = 0;
    float speed = 1;
    float attack = 0;
    bool playing = false;

    void start(float position, ExitMode mode) {
        frame = uint32_t(position);
        fraction = position - frame;
        speed = mode == ExitMode::Release ? 0.f : 1.f;
        attack = 0;
        playing = true;
    }

    void advance(const skan::SampleView& s) {
        attack = std::min(1.f, attack + 1.f / 16);
        speed = std::min(1.f, speed + 1.f / 705); // ~16 ms to platter speed
        fraction += speed * s.rate_ratio;
        const uint32_t whole = uint32_t(fraction);
        frame += whole;
        fraction -= whole;
        if (frame >= s.frames) playing = false;
    }
};

} // namespace cuts
