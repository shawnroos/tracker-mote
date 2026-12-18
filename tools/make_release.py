#!/usr/bin/env python3
"""Assembles the Mote release bundle and its zip, then checks the result.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

The bundle mirrors the SD card root:

    Mote-<version>/
      INSTALL.md
      LICENSE.txt
      CHECKSUMS.sha256
      System/Synths/MOTE.psyn
      System/Synths/Samples/MOTE/*.wav
      System/Synths/Patches/MOTE/*.patch

The zip holds the same tree without the top folder, so extracting it at the
card root merges into /System. It is written with fixed timestamps and sorted
entries (the same inputs give the same bytes) and contains no macOS metadata.

After writing, the zip is read back: every file must match its source, every
patch must name a sample that is in the zip, and the MOTE.psyn taken out of
the zip is loaded and played in the emulator once more. What gets verified is
the artifact that ships, not the build directory.

Nothing appears under its final name until those checks have passed. The
bundle and the zip are built as `Mote-<version>.part/` and
`Mote-<version>.zip.part`; a previous bundle and zip of the same version are
removed first. If a check fails, or anything raises, the .part files are
deleted and dist/ holds no Mote-<version> at all, so a zip in dist/ is
always one that passed. tools/test_release.py proves this.
"""

import argparse
import hashlib
import importlib.util
import os
import shutil
import sys
import tempfile
import zipfile

FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--psyn", required=True)
    parser.add_argument("--samples", required=True)
    parser.add_argument("--patches", required=True)
    parser.add_argument("--install", required=True)
    parser.add_argument("--license", required=True)
    parser.add_argument("--dist", required=True)
    parser.add_argument("--emulator", required=True, help="path to tools/psyn_emu.py")
    args = parser.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import patch_codec

    name = "Mote-%s" % args.version
    final_bundle = os.path.join(args.dist, name)
    final_zip = os.path.join(args.dist, name + ".zip")
    bundle = final_bundle + ".part"
    zip_path = final_zip + ".part"

    def discard(path):
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.exists(path):
            os.remove(path)

    # Whatever is there under the final names belongs to an earlier build.
    for path in (final_bundle, final_zip, bundle, zip_path):
        discard(path)
    os.makedirs(args.dist, exist_ok=True)

    passed = False
    try:
        passed = build_and_verify(args, patch_codec, name, bundle, zip_path,
                                  final_bundle, final_zip)
    finally:
        if not passed:
            # A failed check or an exception: leave nothing that looks like
            # a release.
            discard(bundle)
            discard(zip_path)
    if not passed:
        print("\nRELEASE CHECKS FAILED: nothing was written to %s" % args.dist)
        return 1
    print("\nRELEASE CHECKS PASSED")
    return 0


def build_and_verify(args, patch_codec, name, bundle, zip_path, final_bundle, final_zip):
    code_name = os.path.splitext(os.path.basename(args.psyn))[0]

    plan = []   # (source, path inside the bundle)
    plan.append((args.psyn, "System/Synths/%s.psyn" % code_name))
    samples = sorted(n for n in os.listdir(args.samples) if n.lower().endswith(".wav"))
    for n in samples:
        plan.append((os.path.join(args.samples, n), "System/Synths/Samples/%s/%s" % (code_name, n)))
    patches = sorted(n for n in os.listdir(args.patches) if n.endswith(".patch"))
    for n in patches:
        plan.append((os.path.join(args.patches, n), "System/Synths/Patches/%s/%s" % (code_name, n)))
    plan.append((args.install, "INSTALL.md"))
    plan.append((args.license, "LICENSE.txt"))
    if not (2 <= len(samples) <= 3):
        raise SystemExit("expected 2-3 demo samples, found %d" % len(samples))
    if not (5 <= len(patches) <= 8):
        raise SystemExit("expected 5-8 factory patches, found %d" % len(patches))

    for source, relative in plan:
        target = os.path.join(bundle, relative)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(source, target)
    sums = "".join("%s  %s\n" % (sha256(os.path.join(bundle, rel)), rel)
                   for _src, rel in sorted(plan, key=lambda p: p[1]))
    with open(os.path.join(bundle, "CHECKSUMS.sha256"), "w") as f:
        f.write(sums)
    entries = sorted([rel for _src, rel in plan] + ["CHECKSUMS.sha256"])

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in entries:
            info = zipfile.ZipInfo(rel, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o644 << 16)
            info.create_system = 3
            with open(os.path.join(bundle, rel), "rb") as f:
                z.writestr(info, f.read())

    # ---- verify the artifact that ships -----------------------------------
    problems = []
    with zipfile.ZipFile(zip_path) as z:
        if z.testzip() is not None:
            problems.append("zip CRC error")
        names = z.namelist()
        if sorted(names) != entries:
            problems.append("zip entries differ from the plan")
        for n in names:
            leaf = n.split("/")[-1]
            if leaf.startswith(".") or "__MACOSX" in n or n.startswith("/") or ".." in n:
                problems.append("unwanted entry %s" % n)
            if not all(32 <= ord(c) < 127 for c in n):
                problems.append("non-ASCII path %s" % n)
        tmp = tempfile.mkdtemp(prefix="mote-release-")
        try:
            z.extractall(tmp)
            for source, rel in plan:
                if sha256(source) != sha256(os.path.join(tmp, rel)):
                    problems.append("%s differs from its source" % rel)
            # Every patch names a sample that is in the zip, relative to
            # /System/Synths/Samples/ as the firmware resolves it.
            for n in patches:
                data = open(os.path.join(tmp, "System/Synths/Patches", code_name, n), "rb").read()
                patch, _tail = patch_codec.decode_patch(data)
                path = patch["samples"][0]["filePath"]
                if "System/Synths/Samples/" + path not in names:
                    problems.append("%s names %s, which is not in the zip" % (n, path))
            # Load and play the packaged binary one more time.
            spec = importlib.util.spec_from_file_location("psyn_emu", args.emulator)
            emu = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(emu)
            report = emu.Report()
            packaged = os.path.join(tmp, "System/Synths/%s.psyn" % code_name)
            emu.run_generic(packaged, report)
            emu.run_patches(packaged, report,
                            os.path.join(tmp, "System/Synths/Patches", code_name),
                            os.path.join(tmp, "System/Synths/Samples", code_name))
            if report.failures:
                problems.append("the packaged plugin failed in the emulator")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    if problems:
        for p in problems:
            print("  FAIL  " + p)
        return False

    # Verified: only now do the bundle and the zip get their real names.
    os.replace(bundle, final_bundle)
    os.replace(zip_path, final_zip)
    print("\n%s/" % final_bundle)
    for rel in entries:
        print("  %-52s %8d bytes" % (rel, os.path.getsize(os.path.join(final_bundle, rel))))
    print("\n%s" % final_zip)
    print("  %d bytes, %d entries, sha256 %s"
          % (os.path.getsize(final_zip), len(entries), sha256(final_zip)))
    return True


if __name__ == "__main__":
    sys.exit(main())
