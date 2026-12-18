#!/usr/bin/env python3
"""Writes Mote's factory .patch files.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

The parameter list (ids, names, ranges, defaults), the default macros and the
engine's type id are not repeated here: they are read from the JSON that
tools/psyn_emu.py produced by running the real MOTE.psyn. A patch that names
an unknown parameter, or sets a value outside the range the engine declares,
is an error. The files are written with tools/patch_codec.py, whose encoder
is checked byte-for-byte against the firmware's own factory patches.

Layout of each file, same as a patch saved on the device:
  instrumentTypeId   the engine's Tracker type id (from the .psyn header)
  params             one entry per engine parameter, then the host's
                     "Voice Sleep" switch (On)
  samples            slot 0 = "<CODE_NAME>/<sample>.wav", relative to
                     /System/Synths/Samples/, slots 1-3 empty
  macros             the engine's 6 default macros, then Velocity, Pressure
  sequencer          the serializer's defaults (off)
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patch_codec as codec  # noqa: E402

# name -> (sample file, {parameter display name: value})
PATCHES = {
    "Frozen Drone": ("Mote_Chord.wav", {
        "Position": 0.42, "Size": 0.45, "Density": 12.0, "Texture": 0.70,
        "Pos Random": 0.0, "Jitter": 0.0, "Stereo Spread": 0.30,
        "Amp Attack": 0.8, "Amp Release": 1.5,
    }),
    "Scatter Cloud": ("Mote_Bells.wav", {
        "Position": 0.5, "Size": 0.06, "Density": 90.0, "Pos Random": 1.0,
        "Size Random": 0.4, "Pitch Random": 0.08, "Jitter": 1.0,
        "Stereo Spread": 1.0, "Direction": 2.0, "Amp Attack": 0.05,
        "Amp Release": 1.2,
    }),
    "Sparse Stars": ("Mote_Bells.wav", {
        "Position": 0.10, "Size": 0.09, "Density": 3.0, "Pitch": 12.0,
        "Texture": 0.36, "Pos Random": 0.3, "Jitter": 0.6,
        "Stereo Spread": 0.8, "Amp Release": 2.0,
    }),
    "Vox Stretch": ("Mote_Vox.wav", {
        "Position": 0.0, "Size": 0.08, "Density": 40.0, "Pos Random": 0.02,
        "Jitter": 0.3, "Stereo Spread": 0.4, "Scan": 0.25,
        "Amp Attack": 0.01, "Amp Release": 0.4,
    }),
    "Reverse Haze": ("Mote_Chord.wav", {
        "Position": 0.8, "Size": 0.30, "Density": 20.0, "Pos Random": 0.15,
        "Size Random": 0.2, "Stereo Spread": 0.7, "Scan": -0.5,
        "Cutoff": 2500.0, "Resonance": 0.3, "Key Track": 0.5,
        "Amp Attack": 0.3, "Amp Release": 1.8, "Direction": 1.0,
    }),
}


def build_patch(meta, sample, values):
    params = meta["params"]
    by_name = {p["name"]: p for p in params}
    unknown = sorted(set(values) - set(by_name))
    if unknown:
        raise SystemExit("unknown parameter(s): %s" % ", ".join(unknown))
    patch = codec.new_message("Patch")
    patch["instrumentTypeId"] = meta["header"]["type_id_play_tracker"]
    for p in params:
        value = values.get(p["name"], p["default"])
        if not (p["min"] <= value <= p["max"]):
            raise SystemExit("%s = %r is outside %r..%r" % (p["name"], value, p["min"], p["max"]))
        if p["is_enum"] and value != int(value):
            raise SystemExit("%s is an enum; %r is not an integer" % (p["name"], value))
        entry = codec.new_message("Param")
        entry["value"] = float(value)
        patch["params"].append(entry)
    # The host-injected Voice Sleep switch, saved by the device as the last
    # parameter (1 = On). The loader accepts files with or without it.
    sleep = codec.new_message("Param")
    sleep["value"] = 1.0
    patch["params"].append(sleep)

    patch["samples"][0]["filePath"] = "%s/%s" % (meta["header"]["code_name"], sample)

    for macro in meta["macros"]:
        target = patch["macros"][macro["index"]]
        target["name"] = macro["name"]
        target["bipolar"] = bool(macro["bipolar"])
        target["modifiersCount"] = len(macro["modifiers"])
        for k, (param_id, amount) in enumerate(macro["modifiers"]):
            target["modifiers"][k]["paramId"] = int(param_id)
            target["modifiers"][k]["amount"] = float(amount)
    patch["macros"][6]["name"] = "Velocity"
    patch["macros"][7]["name"] = "Pressure"
    patch["sequencer"] = codec.default_sequencer()
    return patch


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--meta", required=True, help="JSON written by psyn_emu.py --json")
    parser.add_argument("--samples", required=True, help="directory holding the demo samples")
    parser.add_argument("--out", required=True, help="output directory")
    args = parser.parse_args()

    meta = json.load(open(args.meta))
    os.makedirs(args.out, exist_ok=True)
    for name, (sample, values) in PATCHES.items():
        if not os.path.exists(os.path.join(args.samples, sample)):
            raise SystemExit("%s references a missing sample %s" % (name, sample))
        patch = build_patch(meta, sample, values)
        data = codec.encode_patch(patch)
        again, tail = codec.decode_patch(data)
        if codec.encode_patch(again, tail) != data:
            raise SystemExit("%s does not survive a decode/encode round trip" % name)
        path = os.path.join(args.out, name + ".patch")
        with open(path, "wb") as f:
            f.write(data)
        print("[make_patches] %s: %d bytes, %d params, sample %s"
              % (path, len(data), len(patch["params"]), patch["samples"][0]["filePath"]))


if __name__ == "__main__":
    main()
