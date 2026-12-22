#pragma once
#include "controls.h"
#include "amplifier.h"

namespace b3 {
struct Stereo { float left, right; };

// Approximate 95% travel times, not time constants. Commands never
// restart the motors, even when reversed in the middle of a ramp.
struct Motor {
    float rpm = 0;
    uint32_t phase = 0;
    uint32_t step = 0;
    void command(float target, float rise, float fall, float inertia, bool first) {
        if (first) rpm = target;
        float seconds = (target > rpm ? rise : fall) * (.4f + 1.2f * inertia);
        float t = (2.995732f * block / rate) / seconds;
        rpm += (target - rpm) * (t - .5f * t * t);
        if (rpm < .01f) rpm = 0;
        step = uint32_t(rpm * (4294967296.f / (60 * rate)));
    }
};

struct Speaker {
    // Cascaded Butterworth sections form a phase-matched 800 Hz LR4 split.
    struct Filter {
        float z1 = 0, z2 = 0;
        float process(float x, bool high) {
            float b = high ? .92256128f : .003002886f;
            float y = x * b + z1;
            z1 = z2 + (high ? -2.f : 2.f) * b * x + 1.8391168f * y;
            z2 = b * x - .85112834f * y;
            return y;
        }
    };
    Filter first, second;
    Motor motor;
    float history[256]{}, shade[2]{}, brilliance[2]{}, bounce[2]{};
    float panel = 0, previousPanel = 0;
    unsigned cursor = 0;

    float delayed(float offset) const {
        unsigned i = unsigned(offset);
        float a = history[(cursor - i) & 255];
        return a + (history[(cursor - i - 1) & 255] - a) * (offset - i);
    }

    float microphone(int channel, float toward, bool high, float proximity, float reflections) {
        // Finite mic distance adds a second-order term to the rotating
        // path length. 21 and 12 samples correspond to ~16 and 9 cm.
        float radius = high ? 21.f : 12.f;
        float curve = (.04f + .21f*proximity)*(1-toward*toward);
        float direct = delayed(40 + radius*(curve-toward));
        float face = .5f + .5f*toward;
        // The high band beams more narrowly than the midrange. The bass
        // port radiates into the cabinet even when it points away.
        shade[channel] += (high ? .19f : .043f)*(direct-shade[channel]);
        brilliance[channel] += .49f*(direct-brilliance[channel]);
        float presence = brilliance[channel]-shade[channel];
        float treble = direct-brilliance[channel];
        float mid = high ? .76f+.42f*face : .82f+.35f*face;
        float air = high ? .22f+1.21f*face*face : .7f+.44f*face;
        float depth = (high ? .22f : .14f)*(.5f+proximity);
        float radiation = shade[channel] + mid*presence + air*treble;
        // Fixed shell, moving source: rear and baffle returns travel
        // different paths. Neither is a stereo pan or a room reverb.
        float back = delayed(91.f + radius*toward*.77f);
        float baffle = delayed((high ? 136.f : 159.f) - radius*curve*1.6f);
        float reflected = (.44f-.31f*face)*back + (.15f+.08f*face)*baffle;
        bounce[channel] += .34f*(reflected-bounce[channel]);
        return (1 + depth*toward)*radiation + reflections*bounce[channel];
    }

    Stereo rotate(float x, bool high, float spread, float centre, float proximity, float reflections) {
        float split = second.process(first.process(x, high), high);
        // Low-Q cabinet/driver modes (~1.1 kHz horn, ~170 Hz drum).
        float resonant = split + (high ? 1.902f : 1.9815f)*panel
                               - (high ? .927f : .9822f)*previousPanel;
        float colour = (resonant-previousPanel)*(high ? .006f : .0014f);
        previousPanel = panel;
        panel = resonant;
        history[cursor] = split + colour;
        float front = pickup(motor.phase) * centre;
        float side = pickup(motor.phase + 0x40000000u) * spread;
        Stereo result{microphone(0,front + side,high,proximity,reflections),
                      microphone(1,front - side,high,proximity,reflections)};
        cursor = (cursor + 1) & 255;
        uint32_t step = uint32_t(motor.step*(1 + (high ? .005f : .011f)*front));
        if (high) motor.phase += step;
        else motor.phase -= step;
        return result;
    }
};

struct Cabinet {
    Speaker horn, drum;
    PowerAmp power;
    bool started = false;
    float wet = 0, drive = 0, width = 0, distance = 0, balance = 0;
    float targetWet = 0, tone = 0, bass = 0, reflections = 0;

    void command(const Controls& c) {
        bool fast = c[Speed] > 0, stopped = c[CabinetMode] == 1;
        horn.motor.command(stopped ? 0.f : fast ? 405.f : 46.f, .9f, 1.f, c[Inertia], !started);
        drum.motor.command(stopped ? 0.f : fast ? 395.f : 38.f, 5.5f, 4.8f, c[Inertia], !started);
        targetWet = c[CabinetMode] > 0 ? 1.f : 0.f;
        if (!started) {
            drum.motor.phase = 0xa0000000u;
            wet = targetWet;
            drive = c[Drive];
            width = c[Width];
            distance = c[Distance];
            balance = c[Balance];
            tone = c[Tone];
            reflections = c[Reflection];
            started = true;
        }
    }



    Stereo process(float x, const Controls& c) {
        drive += .008f * (c[Drive] - drive);
        width += .005f * (c[Width] - width);
        distance += .005f * (c[Distance] - distance);
        balance += .005f * (c[Balance] - balance);
        wet += std::clamp(targetWet - wet, -.003f, .003f);
        tone += .005f * (c[Tone] - tone);
        reflections += .005f * (c[Reflection] - reflections);
        float signal = x;
        bass += .16f * (signal - bass);
        signal += 1.6f * (tone - .5f) * (signal - bass);
        uint32_t angle = uint32_t(width * 0x30000000u);
        float spread = pickup(angle), centre = pickup(angle + 0x40000000u);
        float speaker = power.process(signal,drive,consoles[int(c[Console])].push);
        auto hi = horn.rotate(speaker, true, spread, centre, 1 - distance, reflections);
        auto lo = drum.rotate(speaker, false, spread, centre, 1 - distance, reflections);
        float h = .53f + .84f * balance, l = 1.33f - .76f * balance;
        return {signal + wet * (h*hi.left + l*lo.left - signal),
                signal + wet * (h*hi.right + l*lo.right - signal)};
    }
};
} // namespace b3
