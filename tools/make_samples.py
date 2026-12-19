#!/usr/bin/env python3
"""Generates SKAN's source WAVs under the original compatibility filenames (deterministic, standard library only).

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

Every sample is synthesized here from scratch: no recorded or third-party
audio is involved, so the files are free to redistribute under the project
license. Output: mono, 16-bit PCM, 44.1 kHz WAV, the format the Tracker's
synth sample store reads on its simplest path.

File names deliberately avoid a trailing "_<note><octave>" (the firmware
reads that as the sample's root note) and the substrings 128/256/512/1024/
2048 (read as a wavetable size).
"""

import argparse
import math
import os
import struct
import wave

RATE = 44100


class Lcg:
    """Small deterministic PRNG so the output is identical on every machine."""

    def __init__(self, seed):
        self.state = seed & 0xFFFFFFFF

    def next(self):
        self.state = (self.state * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.state / 4294967296.0

    def bipolar(self):
        return 2.0 * self.next() - 1.0


def normalize(samples, peak=0.89):
    top = max(abs(s) for s in samples) or 1.0
    return [s * peak / top for s in samples]


def fade(samples, fade_in=0.005, fade_out=0.05):
    n = len(samples)
    a = int(fade_in * RATE)
    b = int(fade_out * RATE)
    for i in range(min(a, n)):
        samples[i] *= i / a
    for i in range(min(b, n)):
        samples[n - 1 - i] *= i / b
    return samples


def write_wav(path, samples):
    data = b"".join(
        struct.pack("<h", max(-32768, min(32767, int(round(s * 32767.0)))))
        for s in samples
    )
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)


def chord(seconds=3.0):
    """C minor 9 pad: detuned saw-ish partials with a slow brightness swell."""
    notes = [48, 55, 58, 62, 63, 70]  # C3 G3 Bb3 D4 Eb4 Bb4
    n = int(seconds * RATE)
    out = [0.0] * n
    rng = Lcg(1)
    for note in notes:
        for detune in (-0.06, 0.05):
            f = 440.0 * 2.0 ** ((note - 69 + detune) / 12.0)
            phase0 = rng.next() * 2.0 * math.pi
            partials = [(k, 1.0 / k) for k in range(1, 13) if f * k < 9000.0]
            for i in range(n):
                t = i / RATE
                bright = 0.25 + 0.75 * math.sin(math.pi * i / n) ** 2
                s = 0.0
                for k, a in partials:
                    s += a * (bright ** (k - 1)) * math.sin(
                        2.0 * math.pi * f * k * t + phase0 * k)
                out[i] += s
    return fade(normalize(out), 0.02, 0.25)


def vox(seconds=3.2):
    """Spoken-ish vowel glide: glottal pulse train through 3 formants."""
    vowels = [  # (F1, F2, F3) for a, e, i, o, u
        (800, 1150, 2900), (400, 1700, 2600), (270, 2140, 2950),
        (450, 800, 2830), (325, 700, 2700)]
    n = int(seconds * RATE)
    rng = Lcg(7)
    # Source: band-limited pulse train with vibrato plus a little breath.
    src = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / RATE
        f0 = 110.0 * (1.0 + 0.012 * math.sin(2.0 * math.pi * 5.1 * t)) * (
            1.0 + 0.08 * math.sin(2.0 * math.pi * 0.31 * t))
        phase += f0 / RATE
        if phase >= 1.0:
            phase -= 1.0
        pulse = (1.0 - phase) ** 6  # decaying pulse each period
        src[i] = pulse - 0.14 + 0.02 * rng.bipolar()
    out = [0.0] * n
    seg = n / (len(vowels) - 1)
    for formant in range(3):
        y1 = y2 = 0.0
        for i in range(n):
            x = i / seg
            a = min(int(x), len(vowels) - 2)
            m = x - a
            m = m * m * (3.0 - 2.0 * m)
            fc = vowels[a][formant] * (1.0 - m) + vowels[a + 1][formant] * m
            bw = 70.0 + 40.0 * formant
            r = math.exp(-math.pi * bw / RATE)
            c1 = 2.0 * r * math.cos(2.0 * math.pi * fc / RATE)
            c2 = -r * r
            y = (1.0 - r) * src[i] + c1 * y1 + c2 * y2
            y2, y1 = y1, y
            out[i] += y * (1.0, 0.7, 0.35)[formant]
    for i in range(n):  # syllable-like amplitude motion
        t = i / RATE
        out[i] *= 0.55 + 0.45 * math.sin(2.0 * math.pi * 1.6 * t) ** 2
    return fade(normalize(out), 0.01, 0.15)


def bells(seconds=4.0):
    """Inharmonic struck-bar hits on a pentatonic scale with decaying tails."""
    n = int(seconds * RATE)
    out = [0.0] * n
    rng = Lcg(42)
    scale = [60, 63, 65, 67, 70, 72, 75, 77]
    ratios = [(1.0, 1.0), (2.756, 0.6), (5.404, 0.35), (8.933, 0.2)]
    t_hit = 0.0
    while t_hit < seconds - 0.6:
        note = scale[int(rng.next() * len(scale))]
        f = 440.0 * 2.0 ** ((note - 69) / 12.0)
        amp = 0.5 + 0.5 * rng.next()
        start = int(t_hit * RATE)
        length = min(n - start, int(1.6 * RATE))
        for ratio, a in ratios:
            fk = f * ratio
            if fk > 12000.0:
                continue
            decay = 3.0 + 2.5 * ratio
            w = 2.0 * math.pi * fk / RATE
            for i in range(length):
                t = i / RATE
                out[start + i] += amp * a * math.exp(-decay * t) * math.sin(w * i)
        t_hit += 0.18 + 0.45 * rng.next()
    return fade(normalize(out), 0.001, 0.2)


SAMPLES = {
    "Mote_Chord.wav": chord,
    "Mote_Vox.wav": vox,
    "Mote_Bells.wav": bells,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="output directory")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    for name, make in SAMPLES.items():
        samples = make()
        path = os.path.join(args.out, name)
        write_wav(path, samples)
        peak = max(abs(s) for s in samples)
        rms = math.sqrt(sum(s * s for s in samples) / len(samples))
        print(f"[make_samples] {path}: {len(samples)} frames "
              f"({len(samples) / RATE:.2f} s) peak={peak:.3f} rms={rms:.3f} "
              f"bytes={os.path.getsize(path)}")


if __name__ == "__main__":
    main()
