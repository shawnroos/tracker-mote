"""Use one RMS adjustment per performance; never normalize individual notes."""
import argparse
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf


def take(binary, mode):
    raw = subprocess.check_output([binary.resolve(), mode])
    audio = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(float)
    assert np.isfinite(audio).all() and abs(audio[-128:]).max() < 1e-5
    return audio / np.sqrt(np.mean(audio**2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("previous", "current", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    old = take(args.previous, "stage")
    stage = take(args.current, "stage")
    suitcase = take(args.current, "suitcase")
    assert not np.allclose(old, stage)
    assert np.array_equal(stage[:, 0], stage[:, 1])
    assert np.std(suitcase[:, 0] - suitcase[:, 1]) > .1
    names = ("Dry", "Trem", "Chorus", "Tape", "Comp", "Stack")
    takes = np.stack([stage, *(take(args.current, k.lower()) for k in names[1:])])
    for name, audio in zip(names[1:], takes[1:]):
        difference = np.std(audio - stage)
        stereo = np.std(audio[:, 0] - audio[:, 1])
        assert difference > .03, name
        assert (stereo > .03) == (name in ("Trem", "Chorus", "Stack")), name
    takes *= .91 / np.max(abs(takes))
    args.output.mkdir(parents=True, exist_ok=True)
    for name, audio in [*zip(names, takes), ("Compare", takes.reshape(-1, 2))]:
        path = args.output / f"TINES-{name}.wav"
        sf.write(path, audio, 44100, subtype="PCM_16")
        readback, rate = sf.read(path)
        assert rate == 44100 and np.max(abs(readback - audio)) < .000032
        print(path, f"{len(audio)/rate:.3f}s peak {abs(audio).max():.3f}",
              f"RMS {np.sqrt(np.mean(readback**2)):.4f}")


if __name__ == "__main__":
    main()
