#!/usr/bin/env python3
"""Verifies Mote's factory patches with the firmware's own decoder.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

  1. tools/patch_codec.py must reproduce every factory patch shipped with the
     firmware byte-for-byte (decode, then encode), so its writer emits the
     serializer's exact wire format.
  2. build/host/patch_decode (nanopb's pb_decode + the generated Patch.pb.c
     from the pinned tracker-ce) must accept each Mote patch, and the fields
     it returns must satisfy what PatchImpl::deserialize() and
     Synth::loadPatchByPath() require for the engine described by the JSON
     that tools/psyn_emu.py wrote from the real MOTE.psyn.
  3. Controls: the same decoder must accept a firmware factory patch, and
     must reject two deliberately broken files, otherwise step 2 proves
     nothing.
"""

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patch_codec as codec  # noqa: E402

failures = 0


def check(condition, text, detail=""):
    global failures
    if condition:
        print("  ok    " + text)
    else:
        failures += 1
        print("  FAIL  " + text + (": " + detail if detail else ""))
    return bool(condition)


def decode(decoder, path):
    result = subprocess.run([decoder, path], capture_output=True, text=True)
    fields = {}
    for line in result.stdout.splitlines():
        key, _, value = line.partition("=")
        fields[key] = value
    return result.returncode, fields


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--decoder", required=True, help="build/host/patch_decode")
    parser.add_argument("--meta", required=True, help="JSON written by psyn_emu.py --json")
    parser.add_argument("--patches", required=True)
    parser.add_argument("--samples", required=True)
    parser.add_argument("--factory", required=True, help="firmware's sd-card/System/Synths/Patches")
    parser.add_argument("--tmp", required=True)
    args = parser.parse_args()

    meta = json.load(open(args.meta))
    params = meta["params"]
    code_name = meta["header"]["code_name"]
    type_id = meta["header"]["type_id_play_tracker"]

    print("[1] Writer against the firmware's factory patches")
    check(codec.roundtrip(args.factory) == 0,
          "tools/patch_codec.py reproduces every factory patch byte-for-byte")

    print("\n[2] Controls for the firmware decoder (nanopb pb_decode + Patch.pb.c)")
    factory_oxide = sorted(os.listdir(os.path.join(args.factory, "OXIDE")))[0]
    code, fields = decode(args.decoder, os.path.join(args.factory, "OXIDE", factory_oxide))
    check(code == 0 and fields.get("sample.0", "").startswith("OXIDE/"),
          "accepts the factory patch OXIDE/%s (sample %s)" % (factory_oxide, fields.get("sample.0")))
    names = sorted(n for n in os.listdir(args.patches) if n.endswith(".patch"))
    first = open(os.path.join(args.patches, names[0]), "rb").read()
    os.makedirs(args.tmp, exist_ok=True)
    truncated = os.path.join(args.tmp, "truncated.patch")
    open(truncated, "wb").write(first[:len(first) // 2])
    code, fields = decode(args.decoder, truncated)
    check(code != 0, "rejects a truncated patch (%s)" % fields.get("error"))
    # Copy the top-level fields but drop the fourth `samples` entry: a
    # fixed-count array with the wrong number of elements.
    body = bytearray()
    pos = 0
    samples_seen = 0
    while pos < len(first):
        start = pos
        key, pos = codec.read_varint(first, pos)
        if key & 7 == 0:
            _value, pos = codec.read_varint(first, pos)
        else:
            length, pos = codec.read_varint(first, pos)
            pos += length
        if key >> 3 == 7:
            samples_seen += 1
            if samples_seen == 4:
                continue
        body += first[start:pos]
    short = os.path.join(args.tmp, "three_samples.patch")
    open(short, "wb").write(bytes(body))
    code, fields = decode(args.decoder, short)
    check(code != 0, "rejects a patch with 3 instead of 4 sample entries (%s)" % fields.get("error"))

    print("\n[3] Mote factory patches")
    check(3 <= len(names) <= 5, "%d patches: %s" % (len(names), ", ".join(n[:-6] for n in names)))
    for name in names:
        path = os.path.join(args.patches, name)
        code, f = decode(args.decoder, path)
        problems = []
        if code != 0:
            problems.append("decoder error: %s" % f.get("error"))
        else:
            if int(f["instrumentTypeId"]) != type_id:
                problems.append("type id %s != %d" % (f["instrumentTypeId"], type_id))
            count = int(f["params_count"])
            # PatchImpl::deserialize(): same type id, or the engine's count,
            # or the engine's count without the injected Voice Sleep.
            if count not in (len(params), len(params) + 1):
                problems.append("%d params (engine has %d + Voice Sleep)" % (count, len(params)))
            for p in params:
                has, value = f["param.%d" % p["id"]].split(",")
                value = float(value)
                if has != "1":
                    problems.append("%s has no value" % p["name"])
                elif not (p["min"] <= value <= p["max"]):
                    problems.append("%s=%g outside %g..%g (the device would reset it)"
                                    % (p["name"], value, p["min"], p["max"]))
                elif p["is_enum"] and value != int(value):
                    problems.append("%s=%g is not an enum step" % (p["name"], value))
            if count == len(params) + 1 and f["param.%d" % len(params)] not in ("1,1", "1,0"):
                problems.append("Voice Sleep value %s" % f["param.%d" % len(params)])
            sample, embedded = f["sample.0"].split("|")
            folder, _, leaf = sample.partition("/")
            if folder != code_name or embedded != "0":
                problems.append("sample path %r" % sample)
            if not os.path.exists(os.path.join(args.samples, leaf)):
                problems.append("sample %s is not in the bundle" % leaf)
            if len(sample) > 256:
                problems.append("sample path too long")
            for k in (1, 2, 3):
                if f["sample.%d" % k] != "|0":
                    problems.append("unexpected sample slot %d" % k)
            for k in range(8):
                parts = f["macro.%d" % k].split("|")
                label, modifier_count = parts[0], int(parts[2])
                if len(label) > 32 or not (0 <= modifier_count <= 6):
                    problems.append("macro %d" % k)
                for mod in parts[3:3 + modifier_count]:
                    pid = int(mod.split(":")[0])
                    if not (0 <= pid < len(params)):
                        problems.append("macro %d modifier references param %d" % (k, pid))
            if not f["sequencer"].startswith("1,0,"):
                problems.append("sequencer %s" % f["sequencer"])
            if len(name) - 6 > 31 or any(ord(c) < 32 or ord(c) > 126 for c in name):
                problems.append("file name")
        check(not problems, "%-20s %s bytes: type id %s, %s params, sample %s"
              % (name, f.get("size"), f.get("instrumentTypeId"), f.get("params_count"),
                 f.get("sample.0", "").split("|")[0]), "; ".join(problems))

    print("\n%s (%d failure%s)" % ("PATCH CHECKS FAILED" if failures else "PATCH CHECKS PASSED",
                                  failures, "" if failures == 1 else "s"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
