"""Build and test the standalone SLURRY Sample Editor effect."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from build import HERE, OUT, ROOT, compile_flags, module, preset, write_zip
from slurry_bank import PARAMS, PRESETS


def package():
    if not __debug__:
        raise RuntimeError("Build without -O: verification requires assertions")
    work = OUT / "SLURRY"
    work.mkdir(parents=True, exist_ok=True)
    binary = module("SLURRY", work, PARAMS, 336, brand="")
    files = {"System/Effects/SLURRY.ptfx": binary,
             "LICENSE": (ROOT / "LICENSE").read_bytes(),
             "SLURRY.md": (HERE / "SLURRY.md").read_bytes()}
    for title, values in PRESETS.items():
        files[f"System/Effects/Presets/SLURRY/{title}.ptp"] = preset("SLURRY.ptfx", PARAMS, values)

    bundle = ROOT / "dist/SLURRY.zip"
    bundle.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=bundle.parent) as temp:
        archive = Path(temp) / bundle.name
        write_zip(archive, files)
        exe = work / "test"
        subprocess.run([os.getenv("HOST_CXX", "clang++"), *compile_flags("SLURRY", work),
                        "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        HERE / "slurry_test.cpp", "-o", exe], check=True)
        subprocess.run([exe], check=True)
        subprocess.run([sys.executable, HERE / "slurry_arm_test.py", archive], check=True)
        archive.replace(bundle)
    (work / "SLURRY.ptfx").write_bytes(binary)
    print(bundle)


if __name__ == "__main__":
    package()
