#pragma once

#include "controls.h"
#include "room.h"

namespace strung {

// A damped complex pole pair. Rotating both coordinates allows retuning while
// the note rings without the energy jumps of a displacement-only recurrence.
struct Mode {
    float x = 0, y = 0, c = 0, s = 0;
    // The isolated contact modes round the cosine before gain. The modal
    // banks retain the SDK's fused expression; changing either alters PCM.
    template<float (*phaseSine)(float) = sine>
    void tune(float hz, float loss) {
        float phase = hz / rate;
        float gain = 1 - loss;
        c = gain * phaseSine(phase + .25f);
        s = gain * sine(phase);
    }
    float step(float drive = 0) {
        float next = c * x - s * y + drive;
        y = s * x + c * y;
        return x = next;
    }
};

// Bridge force drives a single radiating shell, not one box per finger.
// Losses are per sample. The signed weights describe flexure seen from
// one listening position; neighbouring lobes needn't move in phase.
struct Resonance { float hz, loss, level; };
class Soundbox {
    // Koto air and board: 84/99 Hz (Coaldrake). The other frequencies,
    // decay rates and radiation weights are voicing choices, not IR data.
    static constexpr Resonance wood[] = {
        {84, .00035f, .81f}, {99, .00029f, .86f}, {164, .00052f, -.59f},
        {228, .00067f, .50f}, {316, .00079f, -.46f}, {389, .0011f, .42f},
        {485, .0013f, .37f}, {568, .0015f, -.34f}, {735, .0017f, .32f}
    };
    static constexpr Resonance skin[] = {
        {211, .00078f, .45f}, {298, .00060f, .55f}, {376, .0012f, -.43f},
        {516, .0014f, .73f}, {631, .0018f, .63f}, {747, .0021f, -.49f},
        {898, .0024f, .56f}, {1075, .0029f, .50f}, {1390, .0038f, -.39f}
    };
    static_assert(std::size(wood) == std::size(skin));
    std::array<Mode, std::size(wood)> modes{};
    std::array<float, std::size(wood)> weights{};
public:
    void tune(bool sham, float size, float decay) {
        // Move the whole family of modes together. Keep the modal state
        // through knob changes and temper the drive on long, narrow peaks.
        float scale = 1.f / sizeRatio(size);
        float loss = 1.f / decayRatio(decay);
        // Smaller, higher modes get less energy from the bridge pulse.
        // Make up part of that loss without changing the decay time.
        float drive = __builtin_sqrtf(std::min(1.f, loss)) * octaves(.5f - size);
        for (size_t i = 0; i < modes.size(); ++i) {
            const auto& m = sham ? skin[i] : wood[i];
            modes[i].tune(m.hz * scale, m.loss * loss);
            weights[i] = m.loss * m.level * drive;
        }
    }
    float step(float force) {
        float pressure = 0;
        for (size_t i = 0; i < modes.size(); ++i)
            pressure += modes[i].step(weights[i] * force);
        return pressure;
    }
};

// Instrument-wide body and sympathetic response. CE calls this once on
// voice zero after summing all lanes, even during the final tail.
class StringBed {
    // D hira-joshi: the first and sixth strings share D4. A small difference
    // in their tuning makes them beat. Honchoshi uses D3, G3 and D4.
    static constexpr float koto[] = {293.66f, 146.83f, 196.f, 220.f, 233.08f, 293.66f,
                                     311.13f, 392.f, 440.f, 466.16f, 587.33f, 622.25f, 784.f};
    // Three open shamisen strings plus one upper mode each. For the bass
    // use the third: the second already coincides with the open treble.
    static constexpr float shamisen[] = {146.83f, 196.f, 293.66f, 440.49f, 392.f, 587.32f};
    Soundbox box;
    Room room;
    std::array<Mode, 13> strings{};
    bool skin = false;
    float detune = -1, size = -1, bodyDecay = -1, choirDecay = -1;
    float directGain = -1, shellGain = -1, choirDrive = 1;
public:
    void reset() {
        room.reset();
        box = {};
        strings = {};
        size = detune = directGain = -1;
    }
    void process(float* left, float* right, const Parameters& p) {
        bool sham = p[Model] >= .5f;
        if (sham != skin) reset();
        skin = sham;
        int n = skin ? 6 : 13;
        if (size != p[BodySize] || bodyDecay != p[BodyDecay]) {
            size = p[BodySize];
            bodyDecay = p[BodyDecay];
            box.tune(skin, size, bodyDecay);
        }
        if (detune != p[Drift] || choirDecay != p[ChoirDecay]) {
            detune = p[Drift];
            choirDecay = p[ChoirDecay];
            float loss = 1.f / decayRatio(choirDecay);
            choirDrive = __builtin_sqrtf(std::min(1.f, loss));
            float spread = .00045f + .013f * detune * detune;
            for (int i = 0; i < n; ++i) {
                float hz = skin ? shamisen[i] : koto[i];
                strings[i].tune(hz * (1 + (i % 2 ? spread : -spread)),
                                ((skin ? .000155f : .000057f) + hz * .00000004f) * loss);
            }
        }
        // The default shell averaged 11 dB (wood) / 10 dB (skin) below
        // the direct path. Trim before soft limiting, then crossfade at
        // constant power. A 50/50 knob now gives both paths equal weight.
        float ratio = p[Balance];
        float direct = ratio == 1 ? 0 : controlSine(.25f * (1.f - ratio));
        float wet = ratio == 0 ? 0 : controlSine(.25f * ratio);
        if (directGain < 0) { directGain = direct; shellGain = wet; }
        float directStep = (direct - directGain) / block;
        float shellStep = (wet - shellGain) / block;
        for (int t = 0; t < block; ++t) {
            // CE sums the two buses channel by channel without panning:
            // L = direct radiation, R = bridge force. Decode to stereo here.
            directGain += directStep;
            shellGain += shellStep;
            float shell = (skin ? 22.f : 32.f) * p[Body] * box.step(right[t]);
            float sound = directGain * left[t] + shellGain * (shell / (1.f + std::abs(shell)));
            float drive = sound * (skin ? .00020f : .000128f) * choirDrive;
            float a = 0, b = 0;
            for (int i = 0; i < n; ++i) {
                float value = strings[i].step(drive);
                if (i % 2) a += value;
                else b += value;
            }
            left[t] = sound + p[Sympathy] * (a + .49f * b);
            right[t] = sound + p[Sympathy] * (b + .49f * a);
        }
        directGain = direct;
        shellGain = wet;
        room.process(left, right, block, p[RoomMix]);
        // Four coincident attacks can overload the sum even though each
        // string is bounded. Round only the peaks, preserving stereo width.
        for (int t = 0; t < block; ++t) {
            float peak = std::max(std::abs(left[t]), std::abs(right[t]));
            if (peak > .8f) {
                float excess = peak - .8f;
                float gain = (.8f + excess / (1.f + 5.f * excess)) / peak;
                left[t] *= gain;
                right[t] *= gain;
            }
        }
    }
};

} // namespace strung
