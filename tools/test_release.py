#!/usr/bin/env python3
"""Proves that tools/make_release.py never leaves an unverified release.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

Runs make_release.py into a scratch dist directory four times:

  1. with a patch that names a sample which is not in the bundle (a failed
     check): exit status 1, and no bundle, zip or .part file is left;
  2. with a MOTE.psyn cut in half (the emulator raises): the same, and a zip
     left by an "earlier build" under the final name is gone too;
  3. with a missing INSTALL.md (an exception while the bundle is assembled):
     the same;
  4. with the real inputs: exit status 0, the bundle and the zip exist under
     their final names, and no .part file is left.

Without run 4 the first three would pass for a script that never writes
anything; without runs 1-3, run 4 says nothing about failure.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patch_codec  # noqa: E402

failures = 0


def check(condition, text, detail=""):
    global failures
    if condition:
        print("  ok    " + text)
    else:
        failures += 1
        print("  FAIL  " + text + (": " + detail if detail else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--python", required=True, help="interpreter with unicorn installed")
    parser.add_argument("--psyn", required=True)
    parser.add_argument("--samples", required=True)
    parser.add_argument("--patches", required=True)
    parser.add_argument("--install", required=True)
    parser.add_argument("--license", required=True)
    parser.add_argument("--emulator", required=True)
    args = parser.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    work = tempfile.mkdtemp(prefix="mote-release-test-")
    version = "0.0.0-test"
    name = "Mote-" + version
    try:
        dist = os.path.join(work, "dist")

        def run(label, psyn=args.psyn, patches=args.patches, install=args.install):
            result = subprocess.run(
                [args.python, os.path.join(here, "make_release.py"), "--version", version,
                 "--psyn", psyn, "--samples", args.samples, "--patches", patches,
                 "--install", install, "--license", args.license, "--dist", dist,
                 "--emulator", args.emulator],
                capture_output=True, text=True)
            left = sorted(os.listdir(dist)) if os.path.isdir(dist) else []
            return result, left

        print("[release] a failed release must leave nothing behind")

        # 1. A failed check: one patch names a sample that is not shipped.
        bad_patches = os.path.join(work, "patches")
        shutil.copytree(args.patches, bad_patches)
        victim = sorted(n for n in os.listdir(bad_patches) if n.endswith(".patch"))[0]
        patch, tail = patch_codec.decode_patch(open(os.path.join(bad_patches, victim), "rb").read())
        patch["samples"][0]["filePath"] = "MOTE/Not_In_The_Bundle.wav"
        with open(os.path.join(bad_patches, victim), "wb") as f:
            f.write(patch_codec.encode_patch(patch, tail))
        result, left = run("bad patch", patches=bad_patches)
        check(result.returncode == 1 and "which is not in the zip" in result.stdout
              and "RELEASE CHECKS FAILED" in result.stdout,
              "a patch naming a sample that is not in the bundle: the check fails, exit "
              "status %d" % result.returncode, result.stdout[-300:] + result.stderr[-300:])
        check(left == [], "and dist/ is empty afterwards (no bundle, no zip, no .part)",
              "left behind: %s" % left)

        # 2. The emulator raises, and an older zip sits under the final name.
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, name + ".zip"), "wb") as f:
            f.write(b"an earlier build")
        os.makedirs(os.path.join(dist, name))
        broken = os.path.join(work, "MOTE.psyn")
        data = open(args.psyn, "rb").read()
        with open(broken, "wb") as f:
            f.write(data[:len(data) // 2])
        result, left = run("broken psyn", psyn=broken)
        check(result.returncode != 0 and "RELEASE CHECKS PASSED" not in result.stdout,
              "a MOTE.psyn cut in half (the emulator raises): exit status %d"
              % result.returncode)
        check(left == [], "and dist/ is empty afterwards: the zip and bundle of the earlier "
              "build are gone too", "left behind: %s" % left)

        # 3. An exception while the bundle is being put together.
        result, left = run("missing input", install=os.path.join(work, "no-such-INSTALL.md"))
        check(result.returncode != 0 and left == [],
              "a missing input file (exception while copying): exit status %d, dist/ empty"
              % result.returncode, "left behind: %s" % left)

        # 4. The real inputs.
        result, left = run("good")
        check(result.returncode == 0 and "RELEASE CHECKS PASSED" in result.stdout,
              "the real inputs: the checks pass, exit status %d" % result.returncode,
              result.stdout[-400:] + result.stderr[-400:])
        check(left == [name, name + ".zip"],
              "and dist/ holds exactly the bundle and the zip under their final names",
              "found: %s" % left)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("%s (%d failure%s)" % ("RELEASE SCRIPT TESTS FAILED" if failures
                                 else "RELEASE SCRIPT TESTS PASSED",
                                 failures, "" if failures == 1 else "s"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
