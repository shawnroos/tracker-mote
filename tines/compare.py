"""Compare two render.cpp binaries with jRhodes3d mono, without bundling samples."""
import argparse
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf

from calibrate import RATE, TEST_VELOCITY, align, levels, references


def render(binary, strikes):
    commands = "".join(f"{n} {v}\n" for n, v in strikes)
    raw = subprocess.check_output([binary.resolve()], input=commands.encode())
    audio = np.frombuffer(raw, dtype=np.float32).reshape(len(strikes), RATE * 3)
    assert np.isfinite(audio).all() and np.max(abs(audio)) < 1
    return {k: align(x.astype(float)) for k, x in zip(strikes, audio)}


def metrics(bank):
    result = []
    for (note, velocity), wave in bank.items():
        harmonics, decay = levels(wave, note)
        result.append([*harmonics[:2], decay])
    return np.array(result)


def sequence(bank):
    # Same keys, timing and relative loudness targets in each take. The
    # reference files have been peak-normalized individually by their author.
    events = [
        (0, .85, .58, [(55, 40)]),
        (1, .85, .78, [(55, 80)]),
        (2, 1.40, 1., [(55, 120)]),
        (3.55, 1.25, .91, [(40, 100)]),
        (5, 2.20, .95, [(40, 80), (55, 80), (62, 80), (65, 80)]),
    ]
    out = np.zeros(round(RATE * 7.5))
    for start, duration, gain, keys in events:
        segment = np.zeros(round(RATE * duration))
        for i, key in enumerate(keys):
            delay = i * 530
            x = bank[key][:len(segment)-delay]
            segment[delay:] += x / np.sqrt(np.mean(x*x))
        fade = round(.08 * RATE)
        segment[-fade:] *= np.cos(np.linspace(0, np.pi/2, fade))**2
        segment[:20] *= np.linspace(0, 1, 20)
        i = round(start * RATE)
        out[i:i+len(segment)] = gain * segment / np.sqrt(np.mean(segment**2))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("samples", "original", "revised", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    reference = references(args.samples)
    banks = [render(binary, reference) for binary in [args.original, args.revised]]
    if all(np.array_equal(banks[0][k], banks[1][k]) for k in reference):
        raise ValueError("Identical renders. Check the -I paths for both revisions.")
    target = metrics(reference)
    errors = np.abs(np.stack([metrics(bank) for bank in banks]) - target)
    held = np.array([v == TEST_VELOCITY for _, v in reference])
    assert held.sum() == 15 and np.isfinite(errors).all()
    for label, selection in [("fit", ~held), ("reserved", held), ("all", slice(None))]:
        scores = errors[:, selection].mean(axis=1)
        print(f"{label}: mean absolute dB error [H2, H3, decay] old/new\n{scores.round(2)}")
    print("G3 hard, H2/H3 relative to H1 in dB, old/new/reference:")
    for bank in [*banks, reference]:
        print(levels(bank[55, 120], 55)[0][:2].round(2))
    # Refuse a comparison which improves the fit while regressing on the
    # withheld velocity. Neither test is an assessment of listening preference.
    for selection in (held, ~held):
        before, after = errors[:, selection].mean(axis=1)
        assert after[:2].mean() < before[:2].mean() and after[2] < before[2]

    args.out.mkdir(exist_ok=True, parents=True)
    takes = np.stack([sequence(bank) for bank in [*banks, reference]])
    takes *= .88 / abs(takes).max()
    credits = ("Reference: Jeff Learman, jRhodes3d, https://github.com/sfzinstruments/"
               "jlearman.jRhodes3d (https://creativecommons.org/licenses/by/4.0/). "
               "Mono excerpts trimmed, gain matched, faded and arranged.")
    for name, take in [*zip(("Original", "Revised", "Mark-I"), takes),
                       ("Compare", takes.flatten())]:
        path = args.out / f"TINES-{name}.wav"
        with sf.SoundFile(path, "w", RATE, 1, subtype="PCM_16") as wav:
            wav.title = f"TINES {name}"
            if name in ("Mark-I", "Compare"):
                wav.comment = credits
            wav.write(take)
        print(path, f"{len(take)/RATE:.2f}s, peak {max(abs(take)):.3f}")


if __name__ == "__main__":
    main()
