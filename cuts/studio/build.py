"""Build a loopback-ready static site from the approved local CUTS bank."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import wave

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_BANK = ROOT / "build/cuts/crate/repress"
OUT = ROOT / "build/cuts/studio/site"


def compile_deck():
    zig = ["zig"] if shutil.which("zig") else [
        "uv", "run", "--no-project", "--with", "ziglang==0.14.1", "python", "-m", "ziglang"]
    subprocess.run([*zig, "c++", "-target", "wasm32-wasi", "-mexec-model=reactor",
                    "-std=c++20", "-O3", "-fno-exceptions", "-fno-rtti", "-Wl,--export-dynamic",
                    "-Wl,--strip-all", str(HERE / "engine.cpp"), "-o", str(OUT / "cuts.wasm")], check=True)


def pack(BANK):
    entries = json.loads((BANK / "bank.json").read_text())
    bank = []
    for i, row in enumerate(entries):
        path = BANK / "System/Synths/Samples/CUTS" / (row["name"] + ".wav")
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["wav_sha256"]:
            raise ValueError(f"Wrong bank audio: {path}")
        with wave.open(str(path)) as wav:
            frames = wav.getnframes()
            if wav.getparams()[:3] != (1, 2, 44100) or not 664 < frames <= 4 * 44100:
                raise ValueError(f"Expected short mono PCM16/44100: {path}")
            (OUT / f"{i}.pcm").write_bytes(wav.readframes(frames))
        settings = dict(row["settings"], Start=1, Clock=13, Repeat=31, Exit=1,
                        Mark=row["cue"] / (frames - 1 - .015 * 44100))
        bank.append(dict(name=row["name"], settings=settings))
    if len(bank) != 32:
        raise ValueError("Expected the 32-patch CUTS bank")
    (OUT / "bank.json").write_text(json.dumps(bank))
    shutil.copyfile(BANK / "Credits.txt", OUT / "Credits.txt")
    for pattern in ("*.js", "*.html", "*.css"):
        for path in HERE.glob(pattern):
            shutil.copyfile(path, OUT / path.name)
    print(f"{len(bank)} presets in {OUT}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", type=Path, default=DEFAULT_BANK)
    parser.add_argument("--assets-only", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if not args.assets_only:
        compile_deck()
    pack(args.bank)
