#pragma once

#include <algorithm>
#include <array>
#include <cmath>

namespace strung {

// A round trip of transverse waves, observed as force at the bridge. Inject
// the two slopes of the plucked string once, then let the string circulate.
// The fractional end point slides continuously during a left-hand bend.
class String {
    static constexpr int mask = 8191;
    std::array<float, mask + 1> line{};
    int head = 0;
    float length = 0, delta = 0, slope = 0, width = 0, scale = 0;
    float filter = 0, pick = 0, low = 0, prev = 0, reflected = 0;
    float spread = 0, decay = 0, rolloff = 0, materialLoss = 1;

    int spacing = 0;
    float contact = 0;

    float tap(int i, float fraction) const {
        if (i < 0) return 0;
        float a = line[i & mask];
        float b = i ? line[(i - 1) & mask] : 0;
        return a + fraction * (b - a);
    }

    float read(int i, float f) const {
        // The four samples are usually valid and contiguous. A bend can
        // move back into unwritten history, so check the actual read index.
        int first = (i - 2) & mask;
        float a, b, c, d;
        if (i >= 2 && first <= mask - 3) {
            d = line[first];
            c = line[first + 1];
            b = line[first + 2];
            a = line[first + 3];
        } else {
            if (i < -1) return 0;
            a = line[(i + 1) & mask];
            b = i < 0 ? 0 : line[i & mask];
            c = i < 1 ? 0 : line[(i - 1) & mask];
            d = i < 2 ? 0 : line[first];
        }
        // Third-order Lagrange interpolation avoids the note-dependent
        // high-frequency losses of a linearly interpolated delay loop.
        // Match the CE build's fused differences. At index one the
        // fourth sample is still zero and the original folds c-b first.
        float second = __builtin_fmaf(2.f, b, -c) - a;
        float third = i == 1 ? __builtin_fmaf(3.f, c - b, a)
                             : __builtin_fmaf(-3.f, b, a + __builtin_fmaf(3.f, c, -d));
        return b + f * ((c - b) + (1 - f) * (.5f * second + (1 + f) * third / 6));
    }

public:
    void pluck(float position, float hardness, float stiffness, float thickness) {
        head = 0;
        length = low = prev = reflected = pick = 0;
        width = position;
        scale = .68f / (.19f + position);
        // Thin strings release sharply and retain their upper partials.
        // Vary loss symmetrically around the same one-sample group delay.
        filter = std::clamp((.13f + .7f * hardness * hardness) * (1.f - .68f * thickness), .035f, .96f);
        materialLoss = 1.f + .86f * thickness;
        spread = stiffness;
    }

    void tune(float period, float gain, int frames, float pressure, float point) {
        // A routed Trigger can keep a held string clocking indefinitely.
        // Keep at least a full ring of history and the same write index.
        if (head >= 2 * (mask + 1)) head -= mask + 1;
        period = std::clamp(period, 6.f, float(mask - 3));
        // Subtract the group delay of the symmetric loss filter (one sample)
        // and of the all-pass that stretches the high partials of a stiff string.
        float group = (1 + spread) / (1 - spread);
        // First curvature correction to atan(group*tan(pi/period)); without
        // it the short treble strings beat against the other polarization.
        float phase = 3.14159265f / period;
        float delay = period - 1 - group / (1 + phase * phase * (group * group - 1) / 3);
        if (length == 0) {
            length = delay;
            slope = 1 / period;
        }
        delta = (delay - length) / frames;
        decay = gain;
        rolloff = std::min(.85f, std::min(.69f, .0032f * period) * materialLoss + 95.f * pressure);
        // Symmetric taps around the returning wave model a lossy finger
        // at a fraction of the sounding length. Keep both in valid history
        // through bends, even at the minimum and maximum periods.
        int available = std::min(int(std::min(delay, length)) - 1,
                                 mask - 1 - int(std::max(delay, length)));
        spacing = std::min(int(period * point + .5f), available);
        contact = spacing > 0 ? std::min(.48f, period * pressure) : 0.f;
    }

    float step(float contactLoss) {
        int lag = int(length);
        int i = head - lag;
        float f = length - lag;
        float x = read(i, f);
        if (contact > 0) {
            // At a node the two samples agree with x. At an antinode
            // they oppose it. The convex blend only removes energy.
            float pair = tap(i + spacing, f) + tap(i - spacing, f);
            x += contact * (.5f * pair - x);
        }
        length += delta;
        float smooth = prev + rolloff * (.5f * (x + low) - prev);
        low = prev;
        prev = x;
        float wave = reflected - spread * smooth;
        reflected = smooth + spread * wave;
        float phase = head * slope;
        // Integrate the last fraction of each slope so the corners fall at
        // the actual release position, not on the nearest sample boundary.
        float drive = 0;
        if (phase < 1) {
            float up = std::clamp((width - phase) / slope, 0.f, 1.f);
            float end = std::min((1.f - phase) / slope, 1.f);
            drive = scale * (up - width * end);
        }
        pick += filter * (drive - pick);
        // A closing sawari collision diverts a fraction of returning energy
        // into the bridge. Never inject energy back into the delay loop.
        float force = wave * decay * (1 - contactLoss) + pick;
        line[head++ & mask] = force;
        return force;
    }
};
} // namespace strung
