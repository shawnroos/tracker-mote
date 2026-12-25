#pragma once

#include "../src/dsp/util.h"
#include "wood.h"

namespace bow {
using skan::Clamp;
constexpr float rate = 44100;

enum Family { Bass, Cello, Viola, Violin };
constexpr const char* instruments[] = {"Auto", "Bass", "Cello", "Viola", "Violin"};
constexpr const char* strings[] = {"Auto", "IV (low)", "III", "II", "I (high)"};
constexpr const char* strokes[] = {"Natural", "Dolce", "Martele", "Detache", "Pizzicato", "Pizz Mute"};
enum Stroke { Natural, Dolce, Martele, Detache, Pizzicato, PizzMute };

// Broad spectral envelope from the VSCO 2 CE notes (see README).
// Narrow structure and mechanical loading come from the separate wood bank.
struct Instrument {
    int roots[4];
    float hz[10], weight[10];
    float airCut, treble, response, vibratoRate;
    const Wood& wood;

    int stringFor(float note, int choice) const {
        if (choice) return choice - 1;
        int i = 3;
        while (i && roots[i] > note) --i;
        return i;
    }
};
constexpr Instrument models[] = {
    {{28, 33, 38, 43}, {65, 96, 124, 163, 200, 329, 410, 670, 1140, 1490},
     {.56f, .35f, 1.33f, 1.39f, 1.28f, .67f, .68f, .36f, .55f, .48f}, .012f, .16f, 1.65f, .74f, bassWood},
    {{36, 43, 50, 57}, {106, 137, 193, 276, 326, 586, 735, 970, 1380, 2110},
     {.65f, .67f, 1.05f, .96f, 1.54f, .97f, 1.18f, .82f, .91f, .83f}, .029f, .26f, 1.17f, .91f, celloWood},
    {{48, 55, 62, 69}, {230, 265, 391, 504, 590, 773, 1170, 1450, 2060, 3060},
     {.41f, .95f, 1.45f, .56f, 1.48f, .73f, .88f, 1.16f, 1.24f, .98f}, .064f, .39f, 1.08f, .96f, violaWood},
    {{55, 62, 69, 76}, {275, 452, 525, 690, 882, 1080, 1610, 2210, 3170, 4360},
     {1.f, .32f, 1.08f, .56f, 1.43f, .72f, .66f, 2.57f, 1.95f, 3.65f}, .09f, .63f, .88f, 1.f, violinWood}
};
inline Family familyFor(float note, int choice) {
    // Instrument is 1-based; 1 is also the old Voice Sleep default.
    if (choice > 1) return static_cast<Family>(choice - 2);
    return note < 36 ? Bass : note < 55 ? Cello : note < 62 ? Viola : Violin;
}

inline float prewarp(float hz) {
    const float x = 3.14159265f * hz / rate;
    return x * (1 + x*x * (.3333333f + .1333333f*x*x));
}

// Trapezoidal state-variable bandpass, unity gain on resonance.
struct Mode {
    float a = 0, b = 0, c = 0, inverseQ = 0, s1 = 0, s2 = 0;
    void tune(float hz, float width) {
        const float g = prewarp(hz);
        inverseQ = width;
        a = 1 / (1 + g * (g + width));
        b = g * a;
        c = g * b;
    }
    float advance(float input) {
        const float d = input - s2;
        const float band = a * s1 + b * d;
        const float low = s2 + b * s1 + c * d;
        s1 = 2 * band - s1;
        s2 = 2 * low - s2;
        return band;
    }
    float process(float input) { return inverseQ * advance(input); }
};

// Radiation modes all see the same force. Share the two-sample difference
// and fold gain into the numerator; only three products per pole pair.
struct Radiation {
    float a = 0, b = 0, gain = 0, y1 = 0, y2 = 0;
    void tune(float hz, float width, float level) {
        const float g = prewarp(hz);
        const float norm = 1 / (1 + g * (g + width));
        a = 2 * (1 - g*g) * norm;
        b = 2 * width * g * norm - 1;
        gain = level * width * g * norm;
    }
    // GCC otherwise leaves a call per mode per sample across the ordered
    // kernel's floating-point optimization boundary.
    [[gnu::always_inline]] float process(float difference) {
        // Match the original ARM recurrence even when the loop is unrolled.
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        const float y = __builtin_fmaf(gain, difference, __builtin_fmaf(a, y1, b * y2));
#else
        const float y = a * y1 + b * y2 + gain * difference;
#endif
        y2 = y1;
        return y1 = y;
    }
};

// Two round trips inside the box. The long path runs between the end
// blocks; the shorter one crosses the lower bout. Only returned pressure
// reaches the port, not a copy of the direct bow signal.
struct Cavity {
    struct Sample { float length, width; };
    struct Path {
        float lag = 0, target = 0, wall = 0;
        void tune(float length) {
            target = 2 * length * rate / 343;
            if (lag == 0) lag = target;
        }
        template<float Sample::*axis>
        float read(const Sample* samples, unsigned head, float absorption) {
            lag += .002f * (target - lag);
            const unsigned n = static_cast<unsigned>(lag);
            const unsigned index = (head - n) & 511;
            const float a = samples[index + 1].*axis;
            const float b = samples[index].*axis;
            wall += absorption * (a + (lag - n) * (b - a) - wall);
            return wall;
        }
    } along, across;
    unsigned head = 0;
    float absorption = 0, leak = 0, mean = 0;
    // Largest trip: 2 * 1.08 m / (343 m/s * .63) at 44.1 kHz = 441 samples.
    // Slots 1..512 hold both paths. Slot 0 mirrors 512 so adjacent taps
    // share a wrapped address, even across the end of the ring.
    Sample history[513]{};
    void tune(const Wood& wood, float scale) {
        along.tune(wood.length / scale);
        across.tune(wood.width / scale);
        absorption = .057f * scale / wood.length;
        leak = .006f * scale / wood.length;
    }
    float process(float drive) {
#if defined(__ARM_ARCH_7EM__) && defined(__ARM_FEATURE_FMA)
        // Keep both moving taps in this feedback step. The first ten words
        // hold the two paths, head (raw bits), absorption, leak and mean.
        static_assert(sizeof(Path) == 12 && __builtin_offsetof(Path, lag) == 0 &&
                      __builtin_offsetof(Path, target) == 4 && __builtin_offsetof(Path, wall) == 8);
        static_assert(__builtin_offsetof(Cavity, along) == 0 && __builtin_offsetof(Cavity, across) == 12 &&
                      __builtin_offsetof(Cavity, head) == 24 && __builtin_offsetof(Cavity, absorption) == 28 &&
                      __builtin_offsetof(Cavity, leak) == 32 && __builtin_offsetof(Cavity, mean) == 36 &&
                      __builtin_offsetof(Cavity, history) == 40 && sizeof(Sample) == 8 &&
                      __builtin_offsetof(Sample, length) == 0 && __builtin_offsetof(Sample, width) == 4);
        static constexpr float mix[] = {.28f, .96f, .79f, .74f, .78f, .72f};
        unsigned pos, x, y;
        asm(
            "vldmia %[box], {s0-s9}\n\t"
            "vmov %[pos], s6\n\t"
            "vsub.f32 s1, s1, s0\n\t"
            "vsub.f32 s4, s4, s3\n\t"
            "vsub.f32 s6, %[drive], s9\n\t"
            "vfma.f32 s0, s1, %[slew]\n\t"
            "vfma.f32 s3, s4, %[slew]\n\t"
            "vfma.f32 s9, s8, s6\n\t"
            "vcvt.u32.f32 s1, s0\n\t"
            "vcvt.u32.f32 s4, s3\n\t"
            "vmov %[x], s1\n\t"
            "vmov %[y], s4\n\t"
            "sub %[x], %[pos], %[x]\n\t"
            "sub %[y], %[pos], %[y]\n\t"
            "ubfx %[x], %[x], #0, #9\n\t"
            "ubfx %[y], %[y], #0, #9\n\t"
            "add %[x], %[box], %[x], lsl #3\n\t"
            "add %[y], %[box], %[y], lsl #3\n\t"
            "vldr s10, [%[x], #48]\n\t"
            "vldr s11, [%[x], #40]\n\t"
            "vldr s12, [%[y], #52]\n\t"
            "vldr s13, [%[y], #44]\n\t"
            "vcvt.f32.u32 s1, s1\n\t"
            "vcvt.f32.u32 s4, s4\n\t"
            "vsub.f32 %[drive], %[drive], s9\n\t"
            "vstr s9, [%[box], #36]\n\t"
            "vstr s0, [%[box]]\n\t"
            "vstr s3, [%[box], #12]\n\t"
            // The original interpolation fuses the fraction into a-wall.
            "vsub.f32 s11, s11, s10\n\t"
            "vsub.f32 s13, s13, s12\n\t"
            "vsub.f32 s1, s0, s1\n\t"
            "vsub.f32 s4, s3, s4\n\t"
            "vsub.f32 s10, s10, s2\n\t"
            "vsub.f32 s12, s12, s5\n\t"
            "vfma.f32 s10, s11, s1\n\t"
            "vfma.f32 s12, s13, s4\n\t"
            "vfma.f32 s2, s7, s10\n\t"
            "vfma.f32 s5, s7, s12\n\t"
            "vldmia %[mix], {s6-s11}\n\t"
            "add %[x], %[box], %[pos], lsl #3\n\t"
            "add %[pos], %[pos], #1\n\t"
            "vmul.f32 s1, s5, s7\n\t"
            "vnmul.f32 s0, s5, s6\n\t"
            "vstr s2, [%[box], #8]\n\t"
            "vstr s5, [%[box], #20]\n\t"
            "vfma.f32 s1, s2, s6\n\t"
            "vfma.f32 s0, s2, s7\n\t"
            "vmul.f32 s1, s1, s9\n\t"
            "vmov.f32 s4, %[drive]\n\t"
            "vfma.f32 s4, s0, s8\n\t"
            "vfma.f32 s1, %[drive], s10\n\t"
            "vfma.f32 s2, s5, s11\n\t"
            "vmov.f32 s0, s4\n\t"
            "cmp %[pos], #512\n\t"
            "vstr d0, [%[x], #48]\n\t"
            "it eq\n\t"
            "vstreq d0, [%[box], #40]\n\t"
            "ubfx %[pos], %[pos], #0, #9\n\t"
            "str %[pos], [%[box], #24]\n\t"
            "vmov.f32 %[drive], s2\n\t"
            : [pos] "=&r"(pos), [x] "=&r"(x), [y] "=&r"(y), [drive] "+&t"(drive), "+m"(*this)
            : [box] "r"(this), [mix] "r"(mix), "m"(mix), [slew] "t"(.002f)
            : "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11",
              "s12", "s13", "cc");
        return drive;
#else
        // Vent static pressure. Each encounter with the curved wall mixes
        // directions by a rotation (.96² + .28² = 1), then loses energy.
        mean += leak * (drive - mean);
        const float source = drive - mean;
        const float a = along.read<&Sample::length>(history, head, absorption);
        const float b = across.read<&Sample::width>(history, head, absorption);
        history[head + 1] = {source + .79f * (.96f * a - .28f * b),
                             .78f * source + .74f * (.28f * a + .96f * b)};
        if (head == 511) [[unlikely]] history[0] = history[512];
        head = (head + 1) & 511;
        return a + .72f * b;
#endif
    }
};

struct BodyFilter {
    // Group the bridge feedback state within short ARM load/store offsets.
    Mode coupled[6]{};
    float velocity = 0, air = 0, top = 0;
    float plateLevel = 0, portLevel = 0;
    Cavity cavity;

    Mode open[4]{};
    Radiation modes[26]{};
    float previous = 0, older = 0;
    float bass = 0, rolloff = 0, highpass = 0, lowpass = 0, previousSize = -1;
    int played = 0;

    void select(const Instrument& model, int string, float note) {
        played = string;
        // One narrow mode per string, at the closest of its first six
        // harmonics. Do not drive the played string sympathetically.
        for (int i = 0; i < 4; ++i) {
            const float root = 440 * skan::SemitonesToRatio(model.roots[i] - 69);
            const int n = static_cast<int>(Clamp(.5f + skan::SemitonesToRatio(note - model.roots[i]), 1, 6));
            open[i].tune(root * n, .005f + 3 / (root * n));
        }
    }
    void tune(const Instrument& model, float size, float brilliance) {
        lowpass = .067f + model.treble * (.24f + brilliance);
        if (size == previousSize) return;
        previousSize = size;
        constexpr float widths[] = {.095f, .12f, .085f, .15f, .11f, .14f, .15f, .145f, .21f, .19f};
        const float scale = 1.37f - .74f * size;
        cavity.tune(model.wood, scale);
        const float depth = skan::Abs(model.wood.vent);
        plateLevel = model.wood.trim * (1.22f + .54f * depth);
        portLevel = model.wood.trim * model.wood.vent;
        for (int i = 0; i < 6; ++i) {
            const auto& m = model.wood.low[i];
            coupled[i].tune(scale * m.hz, m.width * model.wood.loss);
        }
        for (int i = 0; i < 10; ++i) {
            const float level = model.wood.bed * model.weight[i] * (i < 5 ? 1 + .43f * depth : .94f);
            modes[i].tune(scale * model.hz[i], widths[i], model.wood.trim * level);
        }
        for (int i = 0; i < 16; ++i) {
            const auto& m = model.wood.upper[i];
            modes[10+i].tune(scale * m.hz, m.width * model.wood.loss, model.wood.trim * 1.20f * m.level);
        }
        highpass = scale * model.airCut;
    }
    // Opposing cross-forces couple the cavity to the first plate mode.
    // Only low modes move the termination. Their mechanical weights are
    // positive even where the microphone sees cancelling radiation.
    // Keep the bridge in the sample loop: outlining it changes ARM rounding.
    [[gnu::always_inline]] float load(const Instrument& model, float force) {
        const float pressure = cavity.process(force + .32f * top);
        const auto* low = model.wood.low;
#if defined(__ARM_ARCH_7EM__) && defined(__ARM_FEATURE_FMA)
        // Process the six coupled modes in order. A mode loads as
        // a,b,c,inverseQ,s1,s2 in s0..s5. Store the updated pair in place
        // from d2; splitting the pair across C++ temporaries adds copies.
        static_assert(sizeof(Mode) == 24 && __builtin_offsetof(Mode, a) == 0 &&
                      __builtin_offsetof(Mode, b) == 4 && __builtin_offsetof(Mode, c) == 8 &&
                      __builtin_offsetof(Mode, inverseQ) == 12 &&
                      __builtin_offsetof(Mode, s1) == 16 && __builtin_offsetof(Mode, s2) == 20);
        static_assert(sizeof(Peak) == 12 && __builtin_offsetof(Peak, level) == 8);
        auto* plate = coupled;
        float radiated, motion, port;
        // s7 is input minus old s2. s6 is the low state; s8 goes from
        // rounded b*d to band, then to the pressure contribution.
#define BOW_MODE_LOAD \
        "vldmia %[plate]!, {s0-s5}\n\t" \
        "vmov.f32 s6, s5\n\t"
#define BOW_MODE_STEP \
        "vfma.f32 s6, s1, s4\n\t" \
        "vmul.f32 s8, s1, s7\n\t" \
        "vfma.f32 s6, s2, s7\n\t" \
        "vfma.f32 s8, s0, s4\n\t" \
        "vfnms.f32 s5, s6, %[two]\n\t" \
        "vfnms.f32 s4, s8, %[two]\n\t" \
        "vmul.f32 s8, s3, s8\n\t" \
        "vstr d2, [%[plate], #-8]\n\t"
#define BOW_DIRECT_MODE \
        BOW_MODE_LOAD \
        "vsub.f32 s7, %[force], s5\n\t" \
        BOW_MODE_STEP
#define BOW_PLATE(levelOffset) \
        BOW_DIRECT_MODE \
        "vldr s7, [%[low], #" #levelOffset "]\n\t" \
        "vadd.f32 %[motion], %[motion], s8\n\t" \
        "vfma.f32 %[sum], s7, s8\n\t"
        asm(
            // Match the packed port and top subtractions, including
            // where s2 enters each expression, not just the final sum.
            BOW_MODE_LOAD
            "vmov.f32 s7, s5\n\t"
            "vfma.f32 s7, %[top], %[coupling]\n\t"
            "vfnms.f32 s7, %[pressure], %[portGain]\n\t"
            "vfma.f32 s7, %[force], %[weight]\n\t"
            BOW_MODE_STEP
            "vmov.f32 %[port], s8\n\t"
            BOW_MODE_LOAD
            "vmov.f32 s7, s5\n\t"
            "vfnms.f32 s7, %[air], %[coupling]\n\t"
            "vfms.f32 s7, %[pressure], %[topGain]\n\t"
            "vadd.f32 s7, s7, %[force]\n\t"
            BOW_MODE_STEP
            "vmov.f32 %[top], s8\n\t"
            // Start with plate 2, fuse the top, then add plates 3..5.
            BOW_DIRECT_MODE
            "vldr s7, [%[low], #32]\n\t"
            "vldr s6, [%[low], #20]\n\t"
            "vmul.f32 %[sum], s8, s7\n\t"
            "vadd.f32 %[motion], %[top], s8\n\t"
            "vfma.f32 %[sum], s6, %[top]\n\t"
            BOW_PLATE(44) BOW_PLATE(56) BOW_PLATE(68)
            : [plate] "+&r"(plate), [sum] "=&t"(radiated), [motion] "=&t"(motion),
              [top] "+&t"(top), [port] "=&t"(port), "+m"(coupled)
            : [low] "r"(low), "m"(model.wood.low), [force] "t"(force), [two] "t"(2.f),
              [air] "t"(air), [pressure] "t"(pressure), [coupling] "t"(.38f),
              [portGain] "t"(.16f), [topGain] "t"(.11f), [weight] "t"(.7f)
            : "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8");
#undef BOW_PLATE
#undef BOW_DIRECT_MODE
#undef BOW_MODE_STEP
#undef BOW_MODE_LOAD
        air = port;
        radiated = __builtin_fmaf(low[0].level, air, radiated);
        motion = __builtin_fmaf(.7f, air, motion);
#else
        const float port = coupled[0].process(.7f * force - .38f * top + .16f * pressure);
        top = coupled[1].process(force + .38f * air - .11f * pressure);
        air = port;
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        // Match the unrolled ARM sums: plate 2 with the top, then
        // plates 3..5, with the port mixed last. Keep the inner loop
        // compact so the compiler need not spill all six filter states.
        const float first = coupled[2].process(force);
        float radiated = __builtin_fmaf(low[1].level, top, low[2].level * first);
        float motion = top + first;
#pragma GCC unroll 1
        for (int i = 3; i < 6; ++i) {
            const float plate = coupled[i].process(force);
            motion += plate;
            radiated = __builtin_fmaf(low[i].level, plate, radiated);
        }
        radiated = __builtin_fmaf(low[0].level, air, radiated);
        motion = __builtin_fmaf(.7f, air, motion);
#else
        float radiated = low[0].level * air + low[1].level * top;
        float motion = .7f * air + top;
        for (int i = 2; i < 6; ++i) {
            const float plate = coupled[i].process(force);
            motion += plate;
            radiated += low[i].level * plate;
        }
#endif
#endif
        velocity = .014f * motion;
        return plateLevel * radiated + portLevel * pressure;
    }
    struct Frame {
        float input, plates, difference;
        float sum, spread;
        void mix(float amount, float& mid, float& side) const {
            mid = (1 - amount) * input + amount * sum;
            side = .16f * amount * spread;
        }
    };

    void excite(Frame& frame, float sympathy) {
        float input = frame.input;
        float ring = 0;
        for (int i = 0; i < 4; ++i) ring += open[i].process(i == played ? 0 : input);
        finishExcitation(frame, sympathy, ring);
    }

    void finishExcitation(Frame& frame, float sympathy, float ring) {
        const float input = frame.input + .42f * sympathy * ring;
        bass += highpass * (input - bass);
        rolloff += lowpass * (input - bass - rolloff);
        const float difference = rolloff - older;
        older = previous;
        previous = rolloff;
        // radiate() writes both stereo sums before mix() reads them.
        frame.input = input;
        frame.difference = difference;
    }

    // The played string has zero sympathetic drive. If already at rest it
    // stays there for the entire block. Keep the other three in string order.
    [[gnu::noinline]] void exciteThree(Frame* __restrict frames, int count, float sympathy,
                                      Mode& __restrict a, Mode& __restrict b, Mode& __restrict c) {
        for (int i = 0; i < count; ++i) {
            const float input = frames[i].input;
            float ring = a.process(input);
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
            // Round the first product, then fuse each following string.
            ring = __builtin_fmaf(b.inverseQ, b.advance(input), ring);
            ring = __builtin_fmaf(c.inverseQ, c.advance(input), ring);
#else
            ring += b.process(input);
            ring += c.process(input);
#endif
            finishExcitation(frames[i], sympathy, ring);
        }
    }

#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
    // A newly selected string may still be ringing. Advance it with zero
    // drive, choosing the undriven filter once for the whole chunk.
    template<int Played>
    [[gnu::noinline]] void exciteRinging(Frame* __restrict frames, int count, float sympathy) {
        // Packed ARM rounds the first driven product, then fuses its
        // neighbour. Only playing string 0 reverses the first pair.
        constexpr int first = Played == 0 ? 1 : 0;
        constexpr int second = 1 - first;
        for (int i = 0; i < count; ++i) {
            const float x = frames[i].input;
            float ring = open[first].process(x);
            ring = __builtin_fmaf(open[second].inverseQ, open[second].advance(Played == second ? 0 : x), ring);
            ring = __builtin_fmaf(open[2].inverseQ, open[2].advance(Played == 2 ? 0 : x), ring);
            ring = __builtin_fmaf(open[3].inverseQ, open[3].advance(Played == 3 ? 0 : x), ring);
            finishExcitation(frames[i], sympathy, ring);
        }
    }
#endif

    // Sympathetic strings feed the microphone, not the bridge. A string
    // selected mid-note can still ring from its previous sympathetic drive.
    [[gnu::noinline]] void exciteBlock(Frame* __restrict frames, int count, float sympathy) {
        if (open[played].s1 == 0 && open[played].s2 == 0) {
            auto other = [&](int i) -> Mode& { return open[i < played ? i : i + 1]; };
            exciteThree(frames, count, sympathy, other(0), other(1), other(2));
            return;
        }
#if defined(__arm__) && defined(__ARM_FEATURE_FMA)
        switch (played) {
            case 0: return exciteRinging<0>(frames, count, sympathy);
            case 1: return exciteRinging<1>(frames, count, sympathy);
            case 2: return exciteRinging<2>(frames, count, sympathy);
            default: return exciteRinging<3>(frames, count, sympathy);
        }
#else
        for (int i = 0; i < count; ++i) excite(frames[i], sympathy);
#endif
    }

    // Only the six coupled modes feed back into the string. The 26 output
    // modes can reuse their coefficients across consecutive samples without
    // changing either the recurrence or the order of the stereo sums.
    template<int N>
#if defined(__GNUC__) && !defined(__clang__)
    __attribute__((noinline, optimize("no-associative-math")))
#endif
    void radiate(Frame* frames) {
#if defined(__ARM_ARCH_7EM__) && defined(__ARM_FEATURE_FMA)
        if constexpr (N == 8) {
            // Keep all sixteen ordered sums and eight shared differences live.
            // A contiguous mode load replaces five separately issued loads;
            // rotating recurrence registers avoid state-copy moves. Each pair
            // starts both rounded b*y2 products before its dependent FMAs.
            // No layout or alignment beyond Radiation's float alignment changes.
            static_assert(sizeof(Radiation) == 5 * sizeof(float));
            static_assert(sizeof(Frame) == 5 * sizeof(float));
            static_assert(__builtin_offsetof(Radiation, a) == 0 && __builtin_offsetof(Radiation, b) == 4 &&
                          __builtin_offsetof(Radiation, gain) == 8 && __builtin_offsetof(Radiation, y1) == 12 &&
                          __builtin_offsetof(Radiation, y2) == 16);
            static_assert(__builtin_offsetof(Frame, plates) == 4 && __builtin_offsetof(Frame, difference) == 8 &&
                          __builtin_offsetof(Frame, sum) == 12 && __builtin_offsetof(Frame, spread) == 16);
            static_assert(sizeof(modes) == 26 * sizeof(Radiation));
            auto* mode = modes;
            const auto* end = modes + 26;
#define BOW_RAD_PAIR(dst0, dst1, prev, old, diff0, diff1, sum0, sum1) \
            "vmul.f32 " #dst0 ", s25, " #old "\n\t" \
            "vmul.f32 " #dst1 ", s25, " #prev "\n\t" \
            "vfma.f32 " #dst0 ", s24, " #prev "\n\t" \
            "vfma.f32 " #dst0 ", s26, " #diff0 "\n\t" \
            "vfma.f32 " #dst1 ", s24, " #dst0 "\n\t" \
            "vadd.f32 " #sum0 ", " #sum0 ", " #dst0 "\n\t" \
            "vfma.f32 " #dst1 ", s26, " #diff1 "\n\t" \
            "vadd.f32 " #sum1 ", " #sum1 ", " #dst1 "\n\t"
#define BOW_RAD_FINISH(even, odd, plate, sum, spread) \
            "vldr s24, [%[frames], #" #plate "]\n\t" \
            "vadd.f32 s24, s24, " #even "\n\t" \
            "vadd.f32 s24, s24, " #odd "\n\t" \
            "vsub.f32 s25, " #even ", " #odd "\n\t" \
            "vstr s24, [%[frames], #" #sum "]\n\t" \
            "vstr s25, [%[frames], #" #spread "]\n\t"
            // s0..7: even sums; s8..15: odd sums; s16..23: differences.
            // s24..26: a, b, gain. After eight steps s28 is y1, s27 is y2.
            asm volatile(
                "vmov s0, %[zero]\n\t"
                "vmov.f32 s1, s0\n\t" "vmov.f32 s2, s0\n\t"
                "vmov.f32 s3, s0\n\t" "vmov.f32 s4, s0\n\t"
                "vmov.f32 s5, s0\n\t" "vmov.f32 s6, s0\n\t"
                "vmov.f32 s7, s0\n\t" "vmov.f32 s8, s0\n\t"
                "vmov.f32 s9, s0\n\t" "vmov.f32 s10, s0\n\t"
                "vmov.f32 s11, s0\n\t" "vmov.f32 s12, s0\n\t"
                "vmov.f32 s13, s0\n\t" "vmov.f32 s14, s0\n\t"
                "vmov.f32 s15, s0\n\t"
                "vldr s16, [%[frames], #8]\n\t"
                "vldr s17, [%[frames], #28]\n\t"
                "vldr s18, [%[frames], #48]\n\t"
                "vldr s19, [%[frames], #68]\n\t"
                "vldr s20, [%[frames], #88]\n\t"
                "vldr s21, [%[frames], #108]\n\t"
                "vldr s22, [%[frames], #128]\n\t"
                "vldr s23, [%[frames], #148]\n\t"
                "1:\n\t"
                "vldmia %[mode]!, {s24-s28}\n\t"
                BOW_RAD_PAIR(s29, s30, s27, s28, s16, s17, s0, s1)
                BOW_RAD_PAIR(s27, s28, s30, s29, s18, s19, s2, s3)
                BOW_RAD_PAIR(s29, s30, s28, s27, s20, s21, s4, s5)
                BOW_RAD_PAIR(s27, s28, s30, s29, s22, s23, s6, s7)
                "vstr s28, [%[mode], #-8]\n\t"
                "vstr s27, [%[mode], #-4]\n\t"
                "vldmia %[mode]!, {s24-s28}\n\t"
                BOW_RAD_PAIR(s29, s30, s27, s28, s16, s17, s8, s9)
                BOW_RAD_PAIR(s27, s28, s30, s29, s18, s19, s10, s11)
                BOW_RAD_PAIR(s29, s30, s28, s27, s20, s21, s12, s13)
                BOW_RAD_PAIR(s27, s28, s30, s29, s22, s23, s14, s15)
                "vstr s28, [%[mode], #-8]\n\t"
                "vstr s27, [%[mode], #-4]\n\t"
                "cmp %[mode], %[end]\n\t"
                "bne 1b\n\t"
                BOW_RAD_FINISH(s0, s8, 4, 12, 16)
                BOW_RAD_FINISH(s1, s9, 24, 32, 36)
                BOW_RAD_FINISH(s2, s10, 44, 52, 56)
                BOW_RAD_FINISH(s3, s11, 64, 72, 76)
                BOW_RAD_FINISH(s4, s12, 84, 92, 96)
                BOW_RAD_FINISH(s5, s13, 104, 112, 116)
                BOW_RAD_FINISH(s6, s14, 124, 132, 136)
                BOW_RAD_FINISH(s7, s15, 144, 152, 156)
                : [mode] "+&r" (mode)
                : [end] "r" (end), [frames] "r" (frames), [zero] "r" (0)
                : "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7",
                  "s8", "s9", "s10", "s11", "s12", "s13", "s14", "s15",
                  "s16", "s17", "s18", "s19", "s20", "s21", "s22", "s23",
                  "s24", "s25", "s26", "s27", "s28", "s29", "s30", "cc", "memory");
#undef BOW_RAD_FINISH
#undef BOW_RAD_PAIR
            return;
        }
#endif
        float even[N]{}, odd[N]{};
        for (int i = 0; i < 26; i += 2) {
            auto& a = modes[i];
            auto& b = modes[i + 1];
            // Finish one recurrence before loading the other mode's state.
            for (int j = 0; j < N; ++j) even[j] += a.process(frames[j].difference);
            for (int j = 0; j < N; ++j) odd[j] += b.process(frames[j].difference);
        }
        for (int j = 0; j < N; ++j) {
            auto& f = frames[j];
            f.sum = (f.plates + even[j]) + odd[j];
            f.spread = even[j] - odd[j];
        }
    }

    void radiate(float input, float plates, float mix, float sympathy, float& mid, float& side) {
        Frame f{input, plates, 0, 0, 0};
        excite(f, sympathy);
        radiate<1>(&f);
        f.mix(mix, mid, side);
    }
};
} // namespace bow
