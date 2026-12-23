"""Generate an original voiced 'ah' for an empty deck. No sampled record."""
import math
import random
import struct
import sys
import wave
from pathlib import Path

RATE = 22050


def ah():
    rng = random.Random(229)
    phase = 0
    bands = [(790, 100, 1), (1210, 125, .76), (2520, 190, .38), (3650, 320, .21)]
    filters = [0j] * len(bands)
    signal = []
    for i in range(int(.66 * RATE)):
        t = i / RATE
        phase += (184 + 47 * math.exp(-22*t) - 40*t + 4*math.sin(36*t)) / RATE
        pulse = phase >= 1
        phase %= 1
        noise = rng.uniform(-1, 1)
        source = pulse + noise * (.058 + .24 * math.exp(-90*t))
        y = 0
        for k, (f, bw, weight) in enumerate(bands):
            angle = math.tau * f * (1 + .055 * math.sin(11*t)) / RATE
            pole = math.exp(-math.pi * bw / RATE) * complex(math.cos(angle), math.sin(angle))
            filters[k] = filters[k] * pole + source
            y += weight * filters[k].imag
        env = min(1, 500*t, 7*(.66-t)) * (1 - .39*t)
        signal.append(env * math.tanh(1.1*y))
    return [int(x * 27000) for x in signal]


if __name__ == '__main__':
    header = Path(sys.argv[1])
    samples = ah()
    with header.open('w') as out:
        print(f'constexpr int vowelRate = {RATE};', file=out)
        print('constexpr int16_t vowel[] = {', file=out)
        for i in range(0, len(samples), 16):
            print(','.join(map(str, samples[i:i+16])) + ',', file=out)
        print('};', file=out)
    with wave.open(str(header.with_suffix('.wav')), 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', ''))
        out.writeframes(struct.pack(f'<{len(samples)}h', *samples))
