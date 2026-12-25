#pragma once
#include "instrument.h"

namespace bow {
// A round trip between bow and termination. Age masks unwritten history
// on a new string so that note-on need not clear two large delay buffers.
template<unsigned Samples>
struct DelayLine {
    static_assert(Samples > 1 && (Samples & (Samples - 1)) == 0);
    static constexpr unsigned mask = Samples - 1;
    float wave[mask + 1]; // age bounds both reads, including the interpolation tap.
    float read(unsigned head, unsigned age, float lag) const {
        const unsigned n = static_cast<unsigned>(lag);
        if (age < n) return 0;
        const float x = wave[(head - n) & mask];
        const float y = age > n ? wave[(head - n - 1) & mask] : 0;
        // Keep the fractional part in the FPU (VRINTZ on the M7)
        // instead of moving the integer index back for conversion.
        return x + (lag - __builtin_truncf(lag)) * (y - x);
    }
    // A fingertip a quarter of the way along the string preferentially
    // damps partials that move there. The two taps agree at a node.
    float muted(unsigned head, unsigned age, float lag, float period) const {
        const float reach = Clamp(period * .25f, 0, Clamp(lag - 1, 0, mask - 1 - lag));
        const float pair = read(head, age, lag - reach) + read(head, age, lag + reach);
        const float center = read(head, age, lag);
        return center + Clamp(.00013f * period, 0, .4f) * (.5f * pair - center);
    }
};

using Line = DelayLine<2048>;
// At the MIDI 18 pitch floor a full period is ~1907 samples. Only the
// bridge leg is bounded by half a period (pluck point <= .5, bow < .41).
// Its single interpolated read therefore fits in 1024, even on a slide.
using BridgeLine = DelayLine<1024>;

// Loss at a light touch depends on motion at the contact point. At a
// harmonic node both taps agree. A firm touch also absorbs those partials.
struct FingerLoss {
    float point, amount, broad;
    FingerLoss(float period, float force, float where) : point(period * where) {
        const float q = force * force;
        amount = Clamp(.0012f * period * (.28f * force + .72f * q), 0, .43f);
        broad = 1 - Clamp(.0017f * period * q*q, 0, .94f);
    }
    float read(const Line& line, unsigned head, unsigned age, float lag, float period, bool muted) const {
        const float x = muted ? line.muted(head, age, lag, period) : line.read(head, age, lag);
        if (amount == 0) return x;
        const float offset = Clamp(point, 0, Clamp(lag - 1, 0, Line::mask - 1 - lag));
        const float pair = line.read(head, age, lag - offset) + line.read(head, age, lag + offset);
        return broad * (x + amount * (.5f * pair - x));
    }
};

// First-order allpass: long waves take d samples; shorter waves travel
// faster. Take its low-frequency delay out of the line to keep pitch.
struct Dispersion {
    float a = 0, state = 0;
    void tune(float d) { a = (d - 1) / (d + 1); }
    float run(float x) {
        const float y = state - a*x;
        state = x + a*y;
        return y;
    }
};

struct Polar {
    Dispersion along, across, bridge;
    float delay = 0, lag = 0, step = 0, pickup = 0, old = 0, older = 0;
    float tilt = 0, coupling = 0, projection = 0;
    unsigned crossAge = 0;
    bool bending = false;
    Line cross;

    void reset() {
        lag = old = older = along.state = across.state = bridge.state = 0;
        crossAge = 0;
        bending = false;
    }
    void tune(float period, float gauge, float stiffness, float flex, float angle, int frames) {
        tilt = angle;
        coupling = .64f * Clamp(angle / .36f, 0, 1) * Clamp(flex / .35f, 0, 1);
        projection = 1 / (1 + tilt*tilt);
        const float d = stiffness * Clamp(period * .022f, .4f, 10.f) * (1 + .34f*gauge);
        // Keep the compensating sample once enabled, including through
        // modulation zero crossings. The legacy path stays untouched.
        bending |= stiffness > 0;
        along.tune(1 + d);
        across.tune(1 + d);
        const float extra = flex * Clamp(period * .004f, .06f, 1.7f);
        bridge.tune(Clamp(extra, .01f, 2));
        delay = d + extra*tilt*tilt;
        const float next = Clamp(period - delay - 2, 2, Line::mask-1);
        if (!crossAge) lag = next;
        step = (next - lag)/frames;
    }
    float nutReturn(const Line& nut, const FingerLoss& finger, unsigned head,
                    unsigned age, float nutLag, float period, bool mute) {
        if (!bending) return finger.read(nut, head, age, nutLag, period, mute);
        return along.run(finger.read(nut, head, age, nutLag - 1, period, mute));
    }
    float reflect(float x, float velocity, unsigned head, float reflection,
                  float loss, const FingerLoss& finger, bool mute) {
        pickup = x;
        if (!coupling) {
            crossAge = 0;
            return velocity - reflection*x;
        }
        if (!crossAge) old = older = across.state = bridge.state = 0;
        lag += step;
        const float back = finger.read(cross, head, crossAge, lag, lag+2+delay, mute);
        const float smooth = old + loss*(back + older - 2*old);
        older = old;
        old = back;
        const float y = across.run(smooth);
        // Resolve onto the compliant bridge axis, delay just that component,
        // then rotate back. Both planes drive and feel the same wooden body.
        const float transverse = tilt*x + y;
        const float change = (bridge.run(transverse)-transverse)*projection;
        pickup = x + coupling*y;
        cross.wave[head] = Clamp(.999f*(reflection*(y + change) - coupling*velocity),-1.3f,1.3f);
        if (crossAge <= Line::mask) ++crossAge;
        return velocity - reflection*(x + tilt*change);
    }
};
} // namespace bow
