"""RC2 versus coupled TINES: 65 dry strikes, no reference audio in the reel."""
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from calibrate import RATE, TEST_VELOCITY, references
from compare import metrics, render, sequence


def attack(x, note, ratio):
    # Compare a small band around the transient, not a single FFT bin.
    y = x[220:3748]
    bins = np.fft.rfftfreq(32768, 1 / RATE)
    hz = 440 * 2 ** ((note - 69) / 12)
    spectrum = np.abs(np.fft.rfft(y * np.hanning(len(y)), 32768))
    peak = max(spectrum[abs(bins - ratio * hz) < 18])
    return 20 * np.log10(peak / max(spectrum))


def evaluate(samples, old, new):
    ref = references(samples)
    before, after = [render(binary, ref) for binary in (old, new)]
    target = metrics(ref)
    errors = np.abs(np.stack([metrics(before), metrics(after)]) - target)
    assert np.isfinite(errors).all()
    for label, velocity in [('hard', 120), ('soft', 40), ('reserved', TEST_VELOCITY), ('all', None)]:
        selected = [velocity is None or v == velocity for _, v in ref]
        a, b = errors[:, selected].mean(axis=1)
        print(label, sum(selected), 'mean absolute dB error (H2, H3, decay):', a.round(2), '->', b.round(2))
        if label == 'hard':
            assert b[2] < .65 * a[2]
        if label in ('all', 'reserved'):
            assert b[2] < a[2]
    # G3 has a 2.53x component and a pickup product two harmonics higher.
    for velocity, ratio in [(80, 2.53), (120, 4.53)]:
        values = np.array([attack(bank[55, velocity], 55, ratio) for bank in (ref, before, after)])
        print(f'G3 v{velocity}, {ratio}x dB below peak (ref, RC2, revised):', values.round(1))
        assert abs(values[2] - values[0]) < abs(values[1] - values[0])
    return before, after


def preview(banks, out):
    # The short phrase is gain matched per event. For the five-velocity study
    # use just one gain per instrument so the actual playing dynamics survive.
    phrase = [sequence(bank) for bank in banks]
    scales = []
    for bank in banks:
        notes = []
        for velocity in (40, 60, 80, 100, 120):
            take = np.zeros(3 * RATE)
            x = bank[55, velocity][:int(2.94 * RATE)]
            take[:len(x)] = x
            take[len(x)-4410:len(x)] *= np.linspace(1, 0, 4410)
            notes.append(take)
        scales.append(np.concatenate(notes))
    out.mkdir(parents=True, exist_ok=True)
    for name, takes in [('TINES-Phrase', phrase), ('TINES-G3', scales)]:
        matched = np.stack([x / np.sqrt(np.mean(x*x)) for x in takes])
        matched *= .89 / abs(matched).max()
        assert np.std(matched[0] - matched[1]) > .001
        path = out / f'{name}.wav'
        sf.write(path, matched.flatten(), RATE, subtype='PCM_24')
        audio, sr = sf.read(path)
        assert sr == RATE and abs(audio - matched.flatten()).max() < 2e-7
        print(path, len(takes[0])/RATE, 'seconds per version')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    samples, old, new, out = map(Path, sys.argv[1:])
    preview(evaluate(samples, old, new), out)
