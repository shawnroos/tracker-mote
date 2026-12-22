"""Compare short acoustic windows with dry ARM renders. See README for sources.

No recorded samples are needed to build or use the instrument. Pass the two
Ogg files to the optional comparison; only aggregate numbers are printed.
"""
from array import array
from math import cos, log10, pi, sin
from pathlib import Path
from statistics import median
import subprocess
import sys

from emu.machine import Machine

RATE = 44100
# Seconds, approximate MIDI pitches. The last two in each group are reserved
# for a second check. The shamisen player strums several strings together;
# compare with a C-G-C strum, not a measured response of one open string.
KOTO = [(3.996, [63]), (5.922, [65]), (7.847, [71]), (12.487, [70]),
        (14.612, [51]), (16.218, [63]), (16.877, [65]), (22.000, [70])]
SHAMISEN = [(t, [48, 55, 60]) for t in (2.464, 3.936, 7.363, 8.820, 13.913, 19.531, 22.549, 25.687)]


def recording(path):
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-threads', '1', '-i', str(path),
                                    '-t', '29', '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'])
    return array('f', data)


def render(path, instrument, notes):
    m = Machine(str(path))
    m.create_metadata()
    voices = [m.create_voice(i) for i in range(len(notes))]
    m.apply_defaults(voices)
    m.set_param(voices, m.param_ids()['Instrument'], instrument)
    pcm = []
    for block in range(100):
        if block < len(notes):
            m.note_on(voices[block], notes[block], 100)
        pairs = [m.render(v) for v in voices[:block + 1]]
        left, right = [[sum(frame) for frame in zip(*channel)] for channel in zip(*pairs)]
        left, right = m.post_process(voices[0], left, right)
        pcm.extend(.5 * (l + r) for l, r in zip(left, right))
    assert not m.violations and not m.forbidden_calls
    return pcm


def spectrum(x):
    # Hann-windowed radix-2 FFT, fixed length for all instruments and sources.
    n = len(x)
    a = [v * (1 - cos(2*pi*i/n)) for i, v in enumerate(x)]
    j = 0
    for i in range(n):
        if i < j:
            a[i], a[j] = a[j], a[i]
        bit = n // 2
        while j & bit:
            j -= bit
            bit //= 2
        j += bit
    w = 1
    while w < n:
        for k in range(w):
            z = complex(cos(k*pi/w), -sin(k*pi/w))
            for i in range(k, n, 2*w):
                t = a[i + w] * z
                a[i + w] = a[i] - t
                a[i] += t
        w *= 2
    return [abs(z)**2 for z in a[:n//2]]


def db(value):
    return 10 * log10(max(1e-15, value))


def features(x):
    assert len(x) >= 11025
    energy = lambda a, b: sum(v*v for v in x[a:b]) / (b-a)
    attack = energy(0, 1323)
    sustain = energy(7056, 11025)
    # Peak 5-ms frame in the first 60 ms; robust against a few ms of
    # uncertainty in the start of the field recording.
    frames = [energy(i, i+220) for i in range(0, 2640, 220)]
    values = [db(sustain/attack), 5 * frames.index(max(frames))]
    for i in (0, 5292):
        p = spectrum(x[i:i+4096])
        def power(lo, hi):
            return sum(p[round(lo*4096/RATE):round(hi*4096/RATE)])
        total = power(90, 8000)
        values.extend(db(power(lo, hi)/total) for lo, hi in
                      [(90, 500), (500, 1500), (1500, 3000), (3000, 8000)])
    return values


def summarize(path, model, events):
    is_plugin = path.suffix == '.psyn'
    source = None if is_plugin else recording(path)
    noteset = {}
    rows = []
    for t, notes in events:
        offset = round(t * RATE)
        if is_plugin:
            if tuple(notes) not in noteset:
                noteset[tuple(notes)] = features(render(path, model, notes))
            rows.append(noteset[tuple(notes)])
        else:
            rows.append(features(source[offset:offset+11025]))
    return [[median(column) for column in zip(*group)] for group in (rows[:-2], rows[-2:])]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 4:
        sys.exit('calibrate.py koto.ogg shamisen.ogg [previous.psyn] STRUNG.psyn')
    for model, events in enumerate([KOTO, SHAMISEN]):
        print(('Koto', 'Shamisen')[model], 'decay dB, peak ms, early/late band dB (90/500/1500/3000/8000 Hz)')
        target = summarize(Path(sys.argv[model+1]), model, events)
        for path in [None, *sys.argv[3:]]:
            values = target if path is None else summarize(Path(path), model, events)
            for label, ref, row in zip(('fit', 'check'), target, values):
                mae = sum(abs(a-b) for a, b in zip(ref[2:], row[2:]))/8
                print(path or 'acoustic', label, *(f'{v:.1f}' for v in row), f'band MAE {mae:.2f} dB')
