#!/usr/bin/env python3
"""Proves that tools/make_release.py never leaves an unverified release.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

Runs make_release.py into a scratch dist directory six times:

  1. with a patch that names a sample which is not in the bundle (a failed
     check): exit status 1, and no bundle, zip or .part file is left;
 1b. with a preset that names a sample the Tracker CE SD-card content does
     not have: the same;
 1c. with the real inputs but another engine SHA-256 pinned: the same;
  2. with a MOTE.psyn cut in half (the emulator raises): the same, and a zip
     left by an "earlier build" under the final name is gone too;
  3. with a missing INSTALL.md (an exception while the bundle is assembled):
     the same;
  4. with the real inputs: exit status 0, the bundle and the zip exist under
     their final names, and no .part file is left.

Without run 4 the first three would pass for a script that never writes
anything; without runs 1-3, run 4 says nothing about failure.

Then, with the zip of run 4, it runs the shell commands of INSTALL.md
(taken from the file itself) against mock SD cards: a first install and an
update, each on a card with `System` and on a card with `.system`. An update
must replace MOTE.psyn, add the new patches, and leave every other file on
the card as it was, including a patch the user saved over a factory name.
"""

import argparse
import hashlib
import os
import re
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


def install_commands(install_md):
    """The four ```sh blocks of INSTALL.md that hold unzip commands, in order:
    install on System, install on .system, update on System, update on
    .system."""
    text = open(install_md, encoding="utf-8").read()
    blocks = []
    for body in re.findall(r"```sh\n(.*?)```", text, re.S):
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        if any(line.startswith("unzip") for line in lines):
            blocks.append(lines)
    return text, blocks


def tree(root):
    """{relative path: sha256} of every file under root."""
    out = {}
    for folder, _dirs, files in os.walk(root):
        for name in files:
            path = os.path.join(folder, name)
            out[os.path.relpath(path, root)] = hashlib.sha256(open(path, "rb").read()).hexdigest()
    return out


def test_install_commands(args, zip_path, work):
    print("[release] the commands in INSTALL.md, run against mock SD cards")
    text, blocks = install_commands(args.install)
    names = set(re.findall(r"Mote-[0-9][0-9A-Za-z.\-]*\.zip", text))
    check(names == {"Mote-%s.zip" % args.expect_version},
          "INSTALL.md names the zip of this version (Mote-%s.zip) in every command"
          % args.expect_version, "it names %s" % sorted(names))
    check(len(blocks) == 4, "INSTALL.md has 4 command blocks (install and update, for "
          "System and for .system cards)", "found %d" % len(blocks))
    if len(blocks) != 4:
        return
    check("unzip -o" not in " ".join(blocks[0] + blocks[1])
          and not any(re.match(r"unzip -o .*'System/\*' -d /Volumes", line)
                      for block in blocks for line in block),
          "no command overwrites files on the card wholesale (`unzip -o` appears only "
          "for the single file MOTE.psyn or into a scratch folder)")

    psyn_new = hashlib.sha256(open(args.psyn, "rb").read()).hexdigest()
    all_patches = {n for n in os.listdir(args.patches) if n.endswith(".patch")}
    count = len(all_patches)

    def run_block(lines, card, scratch):
        for line in lines:
            command = re.sub(r"Mote-[0-9][0-9A-Za-z.\-]*\.zip", zip_path, line)
            command = command.replace("/Volumes/TRACKER", card).replace("/tmp/mote", scratch)
            result = subprocess.run(command, shell=True, capture_output=True, text=True)
            # unzip returns 0 or 1 (warning); cp -n may return 1 when it skips.
            if result.returncode > 1:
                return "%s -> exit %d: %s" % (line, result.returncode, result.stderr[-200:])
        return ""

    for index, (label, root) in enumerate((("System", "System"), (".system", ".system"))):
        # --- first install: a card with other engines, no Mote ---------------
        card = os.path.join(work, "card-install-%d" % index)
        synths = os.path.join(card, root, "Synths")
        os.makedirs(os.path.join(synths, "Patches", "OXIDE"))
        os.makedirs(os.path.join(synths, "Samples", "OXIDE"))
        os.makedirs(os.path.join(card, root, "Fonts"))
        for rel, content in (("ACD.psyn", b"acd"), ("Patches/OXIDE/Init.patch", b"oxide"),
                             ("Samples/OXIDE/Tex_GlassShimmer.wav", b"the card's own sample"),
                             ("../Fonts/font.bin", b"font")):
            with open(os.path.join(synths, rel), "wb") as f:
                f.write(content)
        before = tree(card)
        error = run_block(blocks[index], card, os.path.join(work, "scratch-i%d" % index))
        after = tree(card)
        prefix = root + "/Synths/"
        added = {k for k in after if k not in before}
        check(not error and after.get(prefix + "MOTE.psyn") == psyn_new
              and len([k for k in added if k.startswith(prefix + "Patches/MOTE/")]) == count
              and len([k for k in added if k.startswith(prefix + "Samples/MOTE/")]) == 3
              and all(after[k] == v for k, v in before.items())
              and all(k.startswith(prefix) for k in added)
              and (root == "System" or not os.path.exists(os.path.join(card, "System"))),
              "first install on a card with /%s: the engine, 3 samples and %d patches arrive, "
              "the card's other files are untouched%s"
              % (root, count, "" if root == "System" else ", and no /System folder is created"),
              error or "added: %s" % sorted(added)[:6])

        # --- update: a card with an older Mote and the user's own work ------
        card = os.path.join(work, "card-update-%d" % index)
        synths = os.path.join(card, root, "Synths")
        os.makedirs(os.path.join(synths, "Patches", "MOTE"))
        os.makedirs(os.path.join(synths, "Samples", "MOTE"))
        os.makedirs(os.path.join(synths, "Samples", "OXIDE"))
        mine = {
            "ACD.psyn": b"acd",
            "MOTE.psyn": b"the 0.1.0 engine",
            "Samples/OXIDE/Tex_GlassShimmer.wav": b"the card's own sample",
            "Patches/MOTE/Glass Rain.patch": b"a patch of mine named like a new preset",
            "Patches/MOTE/My Patch.patch": b"my own patch",
            "Patches/MOTE/Frozen Drone.patch": b"my edit, saved over the factory name",
            "Patches/MOTE/Tide Drift.patch": b"a patch of mine that happens to share a new name",
            "Samples/MOTE/Mote_Chord.wav": b"my replacement sample",
            "Samples/MOTE/field.wav": b"my recording",
        }
        for rel, content in mine.items():
            with open(os.path.join(synths, rel), "wb") as f:
                f.write(content)
        before = tree(card)
        error = run_block(blocks[2 + index], card, os.path.join(work, "scratch-u%d" % index))
        after = tree(card)
        kept = [k for k, v in before.items()
                if k != prefix + "MOTE.psyn" and after.get(k) != v]
        added = sorted(k[len(prefix):] for k in after if k not in before)
        check(not error and after.get(prefix + "MOTE.psyn") == psyn_new,
              "update on a card with /%s: MOTE.psyn is replaced by the new engine" % root,
              error or "MOTE.psyn is %s" % after.get(prefix + "MOTE.psyn"))
        check(not kept, "  every other file that was on the card is byte-identical afterwards, "
              "including a patch saved over a factory name and one named like a new "
              "factory patch", "changed: %s" % kept)
        added_patches = {os.path.basename(k) for k in added if k.startswith("Patches/MOTE/")}
        kept_names = {"Frozen Drone.patch", "Tide Drift.patch", "Glass Rain.patch"}
        check(added_patches == all_patches - kept_names
              and len(after) == len(before) + len(added)
              and (root == "System" or not os.path.exists(os.path.join(card, "System"))),
              "  the factory files that were not on the card are added: %d patches and %d "
              "samples" % (len(added_patches), len(added) - len(added_patches)),
              "added: %s" % added)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--python", required=True, help="interpreter with unicorn installed")
    parser.add_argument("--psyn", required=True)
    parser.add_argument("--samples", required=True)
    parser.add_argument("--patches", required=True)
    parser.add_argument("--install", required=True)
    parser.add_argument("--license", required=True)
    parser.add_argument("--emulator", required=True)
    parser.add_argument("--ce-samples", required=True)
    parser.add_argument("--engine-sha256")
    parser.add_argument("--expect-version", required=True,
                        help="the release version INSTALL.md must name")
    args = parser.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    work = tempfile.mkdtemp(prefix="mote-release-test-")
    version = "0.0.0-test"
    name = "Mote-" + version
    try:
        dist = os.path.join(work, "dist")

        def run(label, psyn=args.psyn, patches=args.patches, install=args.install,
                engine=args.engine_sha256):
            result = subprocess.run(
                [args.python, os.path.join(here, "make_release.py"), "--version", version,
                 "--psyn", psyn, "--samples", args.samples, "--patches", patches,
                 "--install", install, "--license", args.license, "--dist", dist,
                 "--emulator", args.emulator, "--ce-samples", args.ce_samples]
                + (["--engine-sha256", engine] if engine else []),
                capture_output=True, text=True)
            left = sorted(os.listdir(dist)) if os.path.isdir(dist) else []
            return result, left

        print("[release] a failed release must leave nothing behind")

        # 1. A failed check: one patch names a sample that is not shipped.
        bad_patches = os.path.join(work, "patches")
        shutil.copytree(args.patches, bad_patches)
        victim = "Frozen Drone.patch"
        patch, tail = patch_codec.decode_patch(open(os.path.join(bad_patches, victim), "rb").read())
        assert patch["samples"][0]["filePath"].startswith("MOTE/")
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

        # 1b. A preset names a sample that Tracker CE does not ship.
        bad_presets = os.path.join(work, "presets")
        shutil.copytree(args.patches, bad_presets)
        victim = "Glass Rain.patch"
        patch, tail = patch_codec.decode_patch(open(os.path.join(bad_presets, victim), "rb").read())
        assert patch["samples"][0]["filePath"].startswith("OXIDE/")
        patch["samples"][0]["filePath"] = "OXIDE/Not_On_The_Card.wav"
        with open(os.path.join(bad_presets, victim), "wb") as f:
            f.write(patch_codec.encode_patch(patch, tail))
        result, left = run("bad preset", patches=bad_presets)
        check(result.returncode == 1
              and "and not in the Tracker CE SD-card content" in result.stdout and left == [],
              "a preset naming a sample that the Tracker CE SD-card content does not have: the "
              "check fails, exit status %d, dist/ empty" % result.returncode,
              result.stdout[-300:] + result.stderr[-300:])

        # 1c. The engine is not the pinned one.
        result, left = run("other engine", engine="0" * 64)
        check(result.returncode == 1 and "is not the pinned engine" in result.stdout
              and left == [],
              "an engine whose SHA-256 is not the pinned one: the check fails, exit status %d, "
              "dist/ empty" % result.returncode, result.stdout[-300:] + result.stderr[-300:])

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
        if left == [name, name + ".zip"]:
            test_install_commands(args, os.path.join(dist, name + ".zip"), work)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("%s (%d failure%s)" % ("RELEASE SCRIPT TESTS FAILED" if failures
                                 else "RELEASE SCRIPT TESTS PASSED",
                                 failures, "" if failures == 1 else "s"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
