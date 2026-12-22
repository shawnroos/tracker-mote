#pragma once

#include <array>
#include <cstddef>

namespace strung {

// One short stereo room after the shell and open strings. Reset by
// invalidating the old samples rather than clearing delay RAM in audio.
class Room {
    template<std::size_t N> struct Delay {
        std::array<float, N> line;
        std::size_t head = 0;
        bool full = false;
        float low = 0;
        void reset() { head = 0; full = false; low = 0; }
        float read() const { return full ? line[head] : 0.f; }
        void write(float value) {
            line[head++] = value;
            if (head == N) { head = 0; full = true; }
        }
        float diffuse(float input) {
            float out = read() - .56f * input;
            write(input + .56f * out);
            return out;
        }
        float damp() {
            low += .40f * (read() - low);
            return low;
        }
    };
    Delay<149> nearL;
    Delay<223> nearR;
    Delay<557> a;
    Delay<733> b;
    Delay<991> c;
    Delay<1277> d;
    float mix = 0;
public:
    void reset() {
        nearL.reset(); nearR.reset();
        a.reset(); b.reset(); c.reset(); d.reset();
        mix = 0;
    }

    void process(float* left, float* right, int frames, float target) {
        if (target == 0 && mix == 0) return;
        float change = (target - mix) / frames;
        for (int i = 0; i < frames; ++i) {
            mix += change;
            float l = nearL.diffuse(left[i]);
            float r = nearR.diffuse(right[i]);
            float x = a.damp(), y = b.damp(), z = c.damp(), w = d.damp();
            // Orthogonal Hadamard scatter, with the 1/2 normalization
            // folded into four lossy returns. Longer paths lose more.
            a.write(l + .445f * (x + y + z + w));
            b.write(r + .430f * (x - y + z - w));
            c.write(-r + .410f * (x + y - z - w));
            d.write(l + .385f * (x - y - z + w));
            float dry = 1.f - .50f * mix;
            left[i] = dry * left[i] + .37f * mix * (x + z - w);
            right[i] = dry * right[i] + .37f * mix * (y + w - z);
        }
        mix = target;
        if (mix == 0) reset();
    }
};
} // namespace strung
