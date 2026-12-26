"""Build standalone Tracker CE v1 .ptfx modules from C++ and positional .ptp banks."""
import os
from pathlib import Path
from shutil import copyfile
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

from bank import ADDITIONS, CONTROLS, PRESETS
from factory import UPDATE_HASH, check_layout, check_payloads

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "build/fx"
CE = ROOT / "third_party/tracker-ce/core/effector"
TC = os.getenv("TOOLCHAIN", str(ROOT / "third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-"))
BUNDLE = ROOT / "dist/MOTE-FX.zip"
SCRATCH = {"Granular": 352, "Slicer": 352, "Delay": 352, "Space": 160}  # KiB


def run(*args):
    return subprocess.run(args, stdout=subprocess.PIPE, text=True, check=True).stdout


def settings(work, controls, scratch_kib):
    labels = [p.label for p in controls]
    assert len(labels) == 12 and labels[3] == "Mix" and "Seed" in labels
    vary = labels.index("Vary") if "Vary" in labels else 12
    tail = labels.index("Tail") if "Tail" in labels else 12
    lines = ["namespace fx {", "enum Param { " + ", ".join(labels) + " };",
             f"constexpr unsigned tailIndex = {tail}, varyIndex = {vary}, scratchBytes = {scratch_kib * 1024};",
             "struct Range { float lo, hi, initial; };", "constexpr Range limits[] = {"]
    for p in controls:
        assert len(p.label) <= 7 and p.low <= p.default <= p.high
        lines.append(f"  {{{p.low}, {p.high}, {p.default}}},")
    lines.append("};")
    for i, p in enumerate(controls):
        if p.choices:
            assert len(p.choices) <= 16
            items = r"\000".join(p.choices)
            lines.append(f'extern "C" __attribute__((used)) const char list{i}[] = "{items}";')
    (work / "settings.h").write_text("\n".join(lines + ["}"]) + "\n")


def compile_flags(name, work):
    return ["-std=c++17", "-Wall", "-Wextra", "-Werror", f'-DEFFECT_HEADER="{name}.h"',
            "-I", work, "-I", ROOT / "src", "-I", CE]


def module(name, work, controls, scratch_kib, *, brand="MOTE"):
    settings(work, controls, scratch_kib)
    obj = work / "plugin.o"
    run(TC + "g++", *compile_flags(name, work), "-mcpu=cortex-m7", "-mthumb",
        "-mfloat-abi=hard", "-mfpu=fpv5-sp-d16", "-O3", "-ffreestanding", "-fPIC", "-fno-math-errno",
        "-mpic-data-is-text-relative", "-fno-exceptions", "-fno-rtti", "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables", "-fno-tree-loop-distribute-patterns",
        "-fvisibility=hidden", "-nostdlib", "-c", HERE / "plugin.cpp", "-o", obj)

    def link(origin):
        elf = work / "module.elf"
        raw = work / "code.bin"
        run(TC + "ld", "--defsym", f"ORIGIN_ADDR={origin}", "-T", HERE / "link.ld",
            "--entry=plugin_init", obj, "-o", elf)
        run(TC + "objcopy", "-O", "binary", elf, raw)
        return raw.read_bytes()

    relocated = link(0x20100000)
    code = link(0)
    if code != relocated:
        raise ValueError(f"{name}: address-dependent image; CE has no relocation pass")
    elf = work / "module.elf"
    symbols = {sym: int(addr, 16) for addr, _, sym in
               (line.split() for line in run(TC + "nm", elf).splitlines())}
    bss = int(run(TC + "size", elf).splitlines()[1].split()[2])
    assert len(code) + bss <= 128 * 1024 and scratch_kib <= 384
    display = f"{brand} {name}" if brand else name
    header = struct.pack("<4sHH32s16sB3x7I", b"PTFX", 1, 0x12, display.encode(),
                         brand.encode(), 12, scratch_kib * 1024, 472, len(code), bss,
                         *(symbols["plugin_" + key] for key in ("init", "set_param", "process_block")))
    for i, p in enumerate(controls):
        unit = struct.pack("<HB", symbols[f"list{i}"], len(p.choices)) if p.choices else p.unit.encode()
        header += struct.pack("<8s4f6scx", p.label.encode(), p.low, p.high, p.default, 1,
                              unit, b"l" if p.choices else b"d")
    assert len(header) == 472
    print(f"{name}: code {len(code)}, bss {bss}, scratch {scratch_kib} KiB")
    return header + code


def preset(filename, params, values):
    assert len(values) == 12 and all(p.low <= v <= p.high for p, v in zip(params, values))
    # CE's PTFP v1 struct aligns the float array at byte 52.
    return struct.pack("<4sH42sBB2x12f", b"PTFP", 1, filename.encode(), 12, 0, *values)


def write_zip(path, files):
    with ZipFile(path, "w") as z:
        for key, data in sorted(files.items()):
            z.writestr(ZipInfo(key), data)


def publish(archive, update):
    # Renaming two files isn't atomic. Restore the last good full bundle if
    # the second rename fails. Both staged files live on the same volume.
    backup = archive.with_suffix(".previous")
    if BUNDLE.exists():
        copyfile(BUNDLE, backup)
    archive.replace(BUNDLE)
    try:
        update.replace(BUNDLE.parent / update.name)
    except OSError:
        if backup.exists():
            backup.replace(BUNDLE)
        else:
            BUNDLE.unlink()
        raise


def package():
    if not __debug__:
        raise RuntimeError("Assertions required; do not use python -O")
    check_layout()
    payload = {}
    additions = {}
    for name, params in CONTROLS.items():
        work = OUT / name
        work.mkdir(exist_ok=True, parents=True)
        filename = name + ".ptfx"
        data = module(name, work, params, SCRATCH[name])
        (work / filename).write_bytes(data)
        payload[f"System/Effects/MOTE/{filename}"] = data
        for title, values in PRESETS[name].items():
            path = f"System/Effects/Presets/MOTE {name}/{title}.ptp"
            payload[path] = preset(filename, params, values)
            if title in ADDITIONS[name]:
                additions[path] = payload[path]
    payload["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    payload["MOTE FX.md"] = (HERE / "README.md").read_bytes()
    BUNDLE.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUNDLE.parent) as tmp:
        archive = Path(tmp) / BUNDLE.name
        write_zip(archive, payload)
        run_tests(archive)
        update = Path(tmp) / "MOTE-FX-48-presets.zip"
        write_zip(update, additions)
        with ZipFile(update) as z:
            assert sorted(z.namelist()) == sorted(additions)
            check_payloads(z, ADDITIONS, UPDATE_HASH)
        publish(archive, update)
    print(BUNDLE, BUNDLE.parent / update.name)


def run_tests(archive):
    for name in CONTROLS:
        work = OUT / name
        exe = work / "test"
        run(os.getenv("HOST_CXX", "clang++"), *compile_flags(name, work),
            "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
            HERE / "test.cpp", "-o", exe)
        subprocess.run([exe, name], check=True)
    subprocess.run([sys.executable, HERE / "arm_test.py", archive], check=True)


if __name__ == "__main__":
    package()
