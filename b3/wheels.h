#pragma once
#include <array>
#include <cstdint>

namespace b3 {
constexpr int block = 128, rate = 44100, ranks = 9;
constexpr int offsets[ranks] = {-12, 7, 0, 12, 19, 24, 28, 31, 36};

constexpr int wheel(int midi, int rank) {
    while (midi < 36) midi += 12;
    while (midi > 96) midi -= 12;
    int w = midi - 36 + 13 + offsets[rank];
    if (w < 13) w += 12;
    while (w > 91) w -= 12;
    return w;
}

// Mechanical gearing, including the last seven 192-tooth wheels.
// https://www.goodeveca.net/RotorOrgan/ToneWheelSpec.html
constexpr double frequency(int w) {
    constexpr int driving[] = {85,71,67,105,103,84,74,98,96,88,67,108};
    constexpr int driven[] = {104,82,73,108,100,77,64,80,74,64,46,70};
    int gear = w < 85 ? (w - 1) % 12 : w - 80;
    int teeth = w < 85 ? 2 << ((w - 1) / 12) : 192;
    return 20.0 * teeth * driving[gear] / driven[gear];
}

// Wheels sharing a shaft. Five positions above the first 48 are blanks.
constexpr int partner(int w) {
    if (w <= 36) return w + 48;
    if (w <= 41) return 0;
    if (w <= 48) return w + 43;
    return w - (w <= 84 ? 48 : 43);
}

// Conservative fit to the *shape* of a recalibrated M-111 tone sweep:
// bass pickups have more second harmonic; the very top is less prominent.
// Keep some top end for the dry console: the recording includes its signal path.
struct Colour { float second, third, trim; };
inline constexpr auto colour = [] {
    std::array<Colour, 92> bank{};
    for (int w = 1; w <= 91; ++w) {
        float f = float(frequency(w));
        float bass = 1.f / (1.f + (f / 134.f) * (f / 134.f));
        bank[w] = {.011f + .136f * bass, .002f + .014f * bass,
                   1.f / (1.f + .000195f * f)};
    }
    return bank;
}();

inline constexpr auto steps = [] {
    std::array<uint32_t, 92> t{};
    for (int i = 1; i <= 91; ++i)
        t[i] = uint32_t(frequency(i) * 4294967296.0 / rate + .5);
    return t;
}();

inline constexpr auto sine = [] {
    std::array<float, 1025> table{};
    for (int i = 0; i < 1024; ++i) {
        double x = (i < 512 ? i : i - 1024) * (3.141592653589793 / 512);
        double term = x, sum = x;
        for (int n = 3; n <= 19; n += 2) {
            term *= -x * x / ((n - 1) * n);
            sum += term;
        }
        table[i] = float(sum);
    }
    return table;
}();

inline float pickup(uint32_t phase) {
    auto i = phase >> 22;
    float fraction = float(phase & 0x3fffffu) * (1.f / 4194304);
    return sine[i] + fraction * (sine[i + 1] - sine[i]);
}

// All taps of one generator agree, even after the 32-bit frame clock wraps.
constexpr uint32_t phaseAt(int w, uint32_t frame) {
    return steps[w] * frame + uint32_t(w * w) * 0x9e3779b9u;
}
} // namespace b3
