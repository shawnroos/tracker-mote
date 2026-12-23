#pragma once

#include <algorithm>
#include "../src/dsp/sample_view.h"
#include "../src/dsp/util.h"

namespace cuts {

// Colour the signal at the stylus, before velocity, volume and the fader.
// No free-running noise or filter tail can fill a closed cut.
struct Wear {
    float vinyl = 0, needle = 0, preamp = 0;

    bool active() const { return vinyl || needle || preamp; }

    void approach(const Wear& target) {
        auto slew = [](float x, float y) {
            return x + skan::Clamp(y - x, -1.f/128, 1.f/128);
        };
        vinyl = slew(vinyl, target.vinyl);
        needle = slew(needle, target.needle);
        preamp = slew(preamp, target.preamp);
    }

    // Index the surface by source frame, never elapsed playback time.
    // Each group of 2048 frames can have one short, irregular scuff.
    // Cache only the location, never the PCM or grit. Unsigned distance
    // also catches a backwards crossing. An absent scuff starts beyond
    // this cell, so its offset can never fall inside the 48-frame window.
    uint32_t cellStart = ~2047u, scuffStart = 0;

    float surface(uint32_t frame) {
        if (frame - cellStart >= 2048u) {
            cellStart = frame & ~2047u;
            const uint32_t cell = (frame >> 11) * 2654435761u + 0x43b789abu;
            scuffStart = cellStart + ((cell & 3u) ? (cell >> 16) % 2000u : 2048u);
        }
        const uint32_t offset = frame - scuffStart;
        uint32_t bits = frame * 0x9e3779b9u;
        bits = (bits ^ (bits >> 16)) * 0x85ebca6bu;
        const float grit = float(bits >> 16) * (1.f / 32768.f) - 1.f;
        if (offset < 48) {
            const float decay = 1.f - offset * (1.f / 48);
            return grit * (.016f + .23f * decay * decay);
        }
        return .016f * grit;
    }

    float colour(float x, float near, float far, float dirt) const {
        // A scuffed pressing loses detail. A blunt tip has more trouble
        // tracing tight bends than a smooth, equally loud groove.
        const float bend = x - far;
        x += vinyl * (.45f * (near - x) + .32f * (far - x) + dirt);
        if (needle) {
            const float stress = std::min(1.f, 15.f * skan::Abs(bend));
            const float buzz = .078f * stress * skan::SoftLimit(25.f * bend);
            x += needle * (.55f * (near - x) + buzz - .25f * bend * stress);
        }
        // The folded bias and run-time cubic can round differently on ARM.
        // Leave exact zeros alone rather than generating a tiny DC floor.
        if (preamp && x != 0) {
            // An off-centre soft knee runs out of headroom sooner on one
            // polarity. Subtract the resting bias so digital zero stays zero.
            constexpr float bias = .17f;
            const float driven = skan::SoftLimit((1.6f + 2.4f * preamp) * x + bias);
            x += preamp * (.49f * (driven - skan::SoftLimit(bias)) - x);
        }
        return skan::Clamp(x, -1.f, 1.f);
    }

    void read(const skan::SampleView& s, uint32_t a, uint32_t b, float mix,
              float amp, float& left, float& right) {
        float dirt = 0;
        if (vinyl) {
            const float first = surface(a);
            dirt = first * (1-mix) + surface(b) * mix;
        }
        auto channel = [&](unsigned ch) {
            auto sample = [&](uint32_t frame) { return s.data[frame*s.stride + ch] * (1.f/32768); };
            const float p = sample(a), q = sample(b);
            const float x = p + (q-p)*mix;
            float near = x, far = x;
            if (vinyl || needle) {
                // Interpolate the neighbours too: no discontinuity at the
                // next integer frame, including reverse and two-frame WAVs.
                const float l = sample(a ? a-1 : 0), r = sample(std::min(b+1, s.frames-1));
                const float ll = sample(a > 1 ? a-2 : 0), rr = sample(std::min(b+2, s.frames-1));
                near = .5f * ((l+q)*(1-mix) + (p+r)*mix);
                far = .5f * ((ll+r)*(1-mix) + (l+rr)*mix);
            }
            return amp * colour(x, near, far, dirt);
        };
        left = channel(0);
        right = s.stereo ? channel(1) : left;
    }
};

} // namespace cuts
