#!/usr/bin/env python3
"""Build the historical ID 77 fixtures used to generate the SKAN bank.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

The parameter list (ids, names, ranges, defaults), the default macros and the
engine's type id are not repeated here: they are read from the JSON that
tools/psyn_emu.py produced by running the real MOTE.psyn. A patch that names
an unknown parameter, or sets a value outside the range the engine declares,
is an error. The files are written with tools/patch_codec.py, whose encoder
is checked byte-for-byte against the firmware's own factory patches.

Three kinds of file end up in the output directory:

  * The five patches of Mote 0.1.0 are NOT regenerated. They are copied
    unchanged from patches/0.1.0/ (taken from the 0.1.0 release zip), so a
    card that already has them gets the same bytes. They hold 22 parameter
    values + Voice Sleep; REFERENCE.md "Patch compatibility" explains why they load
    correctly in 0.2. LEGACY_PATCHES below records what they contain, and the
    copy is refused if a file no longer matches that record.
  * The three patches added in 0.2.0 are written here, in the 0.2 layout
    (52 parameter values + Voice Sleep), and must come out as the bytes
    0.2.0 shipped (V020_SHA256).
  * The 20 presets added in 0.2.1 (tools/presets.py), in the same layout.
    They differ from the others in three ways: their sample is one of the
    Tracker CE samples in Samples/OXIDE/, named in place; each sets its own
    six macros; and those with a free-running LFO store Voice Sleep Off.

Layout of each generated file, same as a patch saved on the device:
  instrumentTypeId   the engine's Tracker type id (from the .psyn header)
  params             one entry per engine parameter, then the host's
                     "Voice Sleep" switch if the engine has a Voice page
  samples            slot 0 = "<folder>/<sample>.wav", relative to
                     /System/Synths/Samples/, slots 1-3 empty. The folder is
                     the engine's own (MOTE) or, for the presets, OXIDE.
  macros             6 user macros (the engine's defaults, or the preset's
                     own), then Velocity, Pressure
  sequencer          the serializer's defaults (off)
"""

import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patch_codec as codec  # noqa: E402
from psyn_common import has_voice_page  # noqa: E402
import presets as preset_data  # noqa: E402

# The 0.1.0 patches: name -> (sample file, {parameter display name: value}).
# A record of the shipped files, used to check the copies; not written out.
LEGACY_PATCHES = {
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

# SHA-256 of the five files as shipped in Mote-0.1.0.zip (its
# CHECKSUMS.sha256). The copies must match.
LEGACY_SHA256 = {
    "Frozen Drone": "8aa893e86e72d1bdf03804bbe20139aa392787846162c2547da8304a71eee63a",
    "Reverse Haze": "fc32f603f2e67fe9619d95661ac253d4b122e99d0a88ac80e3f69638f0f64d48",
    "Scatter Cloud": "7f4c28e49d8156c98116182b8a248cb4e5ac5238cc87f5fc15837f1efda73d12",
    "Sparse Stars": "d5ed403af81d2b569d36b9896b70d4e6a7cdea96bec18744e6df2869776ba666",
    "Vox Stretch": "435e92c2016c4d24422a947375ac5969b9510b822dbc9f4d515e74e385b7d210",
}

# New in 0.2: patches that use the LFOs and the modulation envelopes.
# LFO Shape: 0 Sine, 1 Triangle, 2 Saw, 3 Square, 4 S&H, 5 Smooth Random.
# LFO Dest:  0 Off, 1 Position, 2 Size, 3 Texture, 4 Pitch, 5 Density.
PATCHES = {
    # A slow free-running sweep through the chord, with the grain shape
    # wandering on its own.
    "Tide Drift": ("Mote_Chord.wav", {
        "Position": 0.45, "Size": 0.35, "Density": 14.0, "Texture": 0.6,
        "Pos Random": 0.03, "Jitter": 0.2, "Stereo Spread": 0.6,
        "Amp Attack": 0.6, "Amp Release": 2.0,
        "LFO 1 Rate": 0.12, "LFO 1 Shape": 0.0, "LFO 1 Retrig": 0.0,
        "LFO 1 Dest": 1.0, "LFO 1 Depth": 0.35,
        "LFO 2 Rate": 0.4, "LFO 2 Shape": 5.0, "LFO 2 Retrig": 0.0,
        "LFO 2 Dest": 3.0, "LFO 2 Depth": 0.25,
    }),
    # Each note starts as a dense, high burst and settles: one envelope
    # drives Pitch, Density and Size together, a slower one opens Position.
    "Pluck Bloom": ("Mote_Bells.wav", {
        "Position": 0.15, "Size": 0.12, "Density": 10.0, "Texture": 0.4,
        "Pos Random": 0.1, "Jitter": 0.4, "Stereo Spread": 0.7,
        "Amp Attack": 0.005, "Amp Release": 1.5,
        "Env 1 Attack": 0.003, "Env 1 Decay": 0.35, "Env 1 Sustain": 0.0,
        "Env 1 Release": 0.3, "Env 1 Pitch": 0.25, "Env 1 Density": 0.45,
        "Env 1 Size": -0.08,
        "Env 2 Attack": 1.2, "Env 2 Decay": 2.0, "Env 2 Sustain": 1.0,
        "Env 2 Release": 1.0, "Env 2 Position": 0.4,
    }),
    # Tempo-locked: an eighth-note gate on Density and a new place in the
    # sample every sixteenth.
    "Tempo Stutter": ("Mote_Vox.wav", {
        "Position": 0.3, "Size": 0.07, "Density": 30.0, "Pos Random": 0.02,
        "Jitter": 0.1, "Stereo Spread": 0.5, "Amp Attack": 0.01,
        "Amp Release": 0.3,
        "LFO 1 Rate": 3.72, "LFO 1 Shape": 3.0, "LFO 1 Sync": 1.0,
        "LFO 1 Dest": 5.0, "LFO 1 Depth": 0.45,
        "LFO 2 Rate": 7.72, "LFO 2 Shape": 4.0, "LFO 2 Sync": 1.0,
        "LFO 2 Dest": 1.0, "LFO 2 Depth": 0.3,
    }),
}


# SHA-256 of the three files as shipped in Mote-0.2.0.zip (its
# CHECKSUMS.sha256). What this script writes for them must match.
V020_SHA256 = {
    "Pluck Bloom": "7f7cbf3e77231f4852dad76eb24349f9a828b0249e9957e535f77ea51f967653",
    "Tempo Stutter": "d4534731f783004acbc1ada1ef2313f800e4344520012d523fe9b48f266e669a",
    "Tide Drift": "0b68d98b7d04624b77349e48360878a6f5316675375d4b40f9f37e437cf87ecb",
}


def macro_amount(param, change, bipolar):
    """The firmware's modifier amount for "this parameter moves by `change`
    when the macro is fully up". PatchImpl::updateMacroParamValue adds
    macro value * amount * (max - min) / macro range, where the macro value
    reaches 100 and the macro range is 100, or 200 for a bipolar macro."""
    return change / (param["max"] - param["min"]) * (2.0 if bipolar else 1.0)


def build_patch(meta, sample, values, macros=None, voice_sleep=True):
    """`sample` is the path stored in the patch, relative to
    /System/Synths/Samples/. `macros` is a preset's six (name, bipolar,
    {parameter name: change at full macro}); None keeps the engine's
    defaults."""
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
    # Older emulator reports expose the flat pages but not the host flag.
    if meta.get("has_voice_sleep", has_voice_page(meta)):
        sleep = codec.new_message("Param")
        sleep["value"] = 1.0 if voice_sleep else 0.0
        patch["params"].append(sleep)

    patch["samples"][0]["filePath"] = sample

    if macros is None:
        for macro in meta["macros"]:
            target = patch["macros"][macro["index"]]
            target["name"] = macro["name"]
            target["bipolar"] = bool(macro["bipolar"])
            target["modifiersCount"] = len(macro["modifiers"])
            for k, (param_id, amount) in enumerate(macro["modifiers"]):
                target["modifiers"][k]["paramId"] = int(param_id)
                target["modifiers"][k]["amount"] = float(amount)
    else:
        if len(macros) != preset_data.USER_MACROS:
            raise SystemExit("a preset sets %d macros, not %d"
                             % (len(macros), preset_data.USER_MACROS))
        for index, (label, bipolar, changes) in enumerate(macros):
            if not (1 <= len(label) <= preset_data.MAX_MACRO_NAME):
                raise SystemExit("macro name %r: 1 to %d characters"
                                 % (label, preset_data.MAX_MACRO_NAME))
            if not (1 <= len(changes) <= preset_data.MAX_MACRO_MODIFIERS):
                raise SystemExit("macro %r has %d modifiers" % (label, len(changes)))
            target = patch["macros"][index]
            target["name"] = label
            target["bipolar"] = bool(bipolar)
            target["modifiersCount"] = len(changes)
            for k, (param_name, change) in enumerate(changes.items()):
                if param_name not in by_name:
                    raise SystemExit("macro %r: unknown parameter %s" % (label, param_name))
                p = by_name[param_name]
                amount = macro_amount(p, change, bipolar)
                # Metadata::Macro::ParamModifier::kMaxAmount is 2.
                if p["is_enum"] or amount == 0.0 or abs(amount) > 2.0:
                    raise SystemExit("macro %r: %s by %r is not a usable modifier"
                                     % (label, param_name, change))
                target["modifiers"][k]["paramId"] = int(p["id"])
                target["modifiers"][k]["amount"] = float(amount)
    patch["macros"][6]["name"] = "Velocity"
    patch["macros"][7]["name"] = "Pressure"
    patch["sequencer"] = codec.default_sequencer()
    return patch


def copy_legacy(meta, legacy_dir, samples_dir, out_dir):
    """Copies the 0.1.0 patches unchanged, after checking each against its
    record in LEGACY_PATCHES."""
    import struct
    by_name = {p["name"]: p for p in meta["params"]}
    found = sorted(n[:-6] for n in os.listdir(legacy_dir) if n.endswith(".patch"))
    if found != sorted(LEGACY_PATCHES):
        raise SystemExit("%s holds %s, expected %s" % (legacy_dir, found, sorted(LEGACY_PATCHES)))

    def f32(x):
        return struct.unpack("<f", struct.pack("<f", x))[0]

    for name, (sample, values) in sorted(LEGACY_PATCHES.items()):
        data = open(os.path.join(legacy_dir, name + ".patch"), "rb").read()
        if hashlib.sha256(data).hexdigest() != LEGACY_SHA256[name]:
            raise SystemExit("%s/%s.patch is not the file shipped in Mote 0.1.0 (SHA-256 "
                             "differs)" % (legacy_dir, name))
        patch, _tail = codec.decode_patch(data)
        stored = [p["value"] for p in patch["params"]]
        if len(stored) != 23 or stored[22] != 1.0:
            raise SystemExit("%s: not a 0.1.0 patch with Voice Sleep On" % name)
        if patch["samples"][0]["filePath"] != "%s/%s" % (meta["header"]["code_name"], sample):
            raise SystemExit("%s: sample is %s" % (name, patch["samples"][0]["filePath"]))
        if not os.path.exists(os.path.join(samples_dir, sample)):
            raise SystemExit("%s references a missing sample %s" % (name, sample))
        for p in meta["params"][:22]:
            want = f32(values.get(p["name"], p["default"]))
            if stored[p["id"]] != want:
                raise SystemExit("%s: %s is %r in the file, %r in its record"
                                 % (name, p["name"], stored[p["id"]], want))
        unknown = sorted(set(values) - set(by_name))
        if unknown:
            raise SystemExit("%s: unknown parameter(s) %s" % (name, unknown))
        with open(os.path.join(out_dir, name + ".patch"), "wb") as f:
            f.write(data)
        print("[make_patches] %s: copied unchanged from %s (%d bytes, 22 params + Voice Sleep)"
              % (os.path.join(out_dir, name + ".patch"), os.path.relpath(legacy_dir), len(data)))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--meta", required=True, help="JSON written by psyn_emu.py --json")
    parser.add_argument("--samples", required=True, help="directory holding the demo samples")
    parser.add_argument("--legacy", required=True, help="patches/0.1.0: the 0.1.0 patches")
    parser.add_argument("--ce-samples", required=True,
                        help="sd-card/System/Synths/Samples of the pinned tracker-ce")
    parser.add_argument("--out", required=True, help="output directory")
    args = parser.parse_args()

    meta = json.load(open(args.meta))
    os.makedirs(args.out, exist_ok=True)
    code_name = meta["header"]["code_name"]
    jobs = []     # (name, sample path in the patch, local file, values, macros, sleep)
    for name, (sample, values) in PATCHES.items():
        jobs.append((name, "%s/%s" % (code_name, sample), os.path.join(args.samples, sample),
                     values, None, True))
    for preset in preset_data.PRESETS:
        folder, _, leaf = preset["sample"].partition("/")
        if folder != preset_data.CE_SAMPLE_FOLDER or leaf[:-4] not in preset_data.CE_SAMPLES:
            raise SystemExit("%s: %s is not one of the Tracker CE samples"
                             % (preset["name"], preset["sample"]))
        jobs.append((preset["name"], preset["sample"],
                     os.path.join(args.ce_samples, preset["sample"]),
                     preset["params"], preset["macros"], preset["sleep"]))
    names = [job[0] for job in jobs] + list(LEGACY_PATCHES)
    if len(set(n.lower() for n in names)) != len(names):
        raise SystemExit("two patches share a name (the card's file system ignores case)")
    copy_legacy(meta, args.legacy, args.samples, args.out)
    for name, sample, local, values, macros, voice_sleep in jobs:
        if not os.path.exists(local):
            raise SystemExit("%s references a missing sample %s (looked for %s)"
                             % (name, sample, local))
        if not (1 <= len(name) <= preset_data.MAX_PATCH_NAME) or name != name.strip() or \
                any(not (c.isalnum() or c == " ") for c in name) or not name.isascii():
            raise SystemExit("patch name %r: 1 to %d letters, digits and spaces"
                             % (name, preset_data.MAX_PATCH_NAME))
        patch = build_patch(meta, sample, values, macros, voice_sleep)
        data = codec.encode_patch(patch)
        if name in V020_SHA256 and hashlib.sha256(data).hexdigest() != V020_SHA256[name]:
            raise SystemExit("%s.patch is no longer the file shipped in Mote 0.2.0 "
                             "(SHA-256 differs)" % name)
        again, tail = codec.decode_patch(data)
        if codec.encode_patch(again, tail) != data:
            raise SystemExit("%s does not survive a decode/encode round trip" % name)
        path = os.path.join(args.out, name + ".patch")
        with open(path, "wb") as f:
            f.write(data)
        print("[make_patches] %s: %d bytes, %d params, sample %s%s"
              % (path, len(data), len(patch["params"]), patch["samples"][0]["filePath"],
                 "" if voice_sleep else ", Voice Sleep Off"))


if __name__ == "__main__":
    main()
