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
  4. Samples in another engine's folder. The 20 presets name samples in
     Samples/OXIDE/, which belong to the Tracker CE SD-card content, not to
     Mote. The lines of the firmware source that make such a path resolve
     must be present in the pinned checkout, and a replica of that
     resolution, run against a card laid out like the real one, must find
     every sample (and must not find the controls).
  5. The presets of tools/presets.py: names, macros, the Voice Sleep rule,
     the family spread, and their list in INSTALL.md.
"""

import argparse
import json
import os
import subprocess
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import patch_codec as codec  # noqa: E402
import mote_params  # noqa: E402
import presets as preset_data  # noqa: E402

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


# The firmware lines the cross-folder sample reference rests on
# (tracker-ce 24e7d401). If the pin moves and one of them is gone, the
# argument in REPORT.md "Presets" has to be made again.
SOURCE_ANCHORS = [
    ("core/source/SdPaths.cpp",
     'return std::string(systemRoot(fs)) + "/Synths/Samples";',
     "one samples directory, /System/Synths/Samples, for every engine"),
    ("core/synth/Synth.cpp",
     "std::make_unique<FileSystemAdapter>(samplesDir + \"/\", filesystem));",
     "one file system rooted there (FileSystemId::kSamples) ..."),
    ("core/synth/Synth.cpp",
     "sampleStore = synth->createSampleStore(polysynth::Synth::FileSystemId::kSamples);",
     "... one sample store on it ..."),
    ("core/synth/Synth.cpp",
     "synth->initSamplePool(4 * 1024 * 1024, sampleStore);",
     "... and one 4 MB sample pool, shared by all engines"),
    ("synth/source/patch/PatchImpl.cpp",
     "[[maybe_unused]] auto result = patch.loadSample(sampleIdx, samplePb.filePath);",
     "loading a patch passes the stored path on unchanged"),
    ("synth/source/patch/PatchImpl.cpp",
     "auto newSampleId = samplePool->loadSample(loadedPath);",
     "PatchImpl::loadSample hands the path to the pool as it is"),
    ("synth/source/patch/PatchImpl.cpp",
     "loadedPath.find('/') == std::string::npos && instrumentType && !instrumentType->name.empty())",
     "the engine's own folder is only tried for a path without a folder"),
    ("synth/source/sample/SamplePool.cpp",
     "auto sampleSize = sampleStore->getSampleSize(filePath);",
     "the pool asks the store for that path"),
    ("synth/source/sample/SampleFileIO.cpp",
     "auto file = fileSystem->open(filePath, FileSystem::OpenOptions::kNone);",
     "the store opens it on the samples file system"),
    ("core/synth/FileSystemAdapter.cpp",
     "auto [result, file] = platformFileSystem->openFile((pathPrefix + path).c_str(), mode);",
     "which opens <samples directory>/<path>: no engine name is involved"),
    ("synth/source/patch/PatchImpl.cpp",
     'copyString(sample != nullptr ? sample->name : "", patchData.samples[sampleIdx].filePath);',
     "saving a patch writes the same path back"),
]


def firmware_sample_file(card_samples, engine_name, stored_path):
    """Which file PatchImpl::loadSample ends up reading for `stored_path`,
    on a card whose /System/Synths/Samples is `card_samples`; None when the
    slot stays empty. Replays PatchImpl::loadSample (the pool's path, then
    <engine>/<path> only if the path has no '/') and FileSystemAdapter::open
    (<prefix><path>; the absolute-path and "/"+path attempts look outside
    the samples directory and are not modelled: no patch here starts with
    '/')."""
    def opens(path):
        full = os.path.join(card_samples, path)
        return full if os.path.isfile(full) else None

    if not stored_path or stored_path.startswith("/"):
        return None
    found = opens(stored_path)
    if found is None and "/" not in stored_path and engine_name:
        found = opens(engine_name + "/" + stored_path)
    return found


def check_cross_folder(args, code_name, patches):
    """`patches` is {file name: stored sample path}."""
    print("\n[4] A Mote patch naming a sample in another engine's folder")
    missing = []
    for rel, line, _why in SOURCE_ANCHORS:
        path = os.path.join(args.tracker_ce, rel)
        text = open(path, encoding="utf-8", errors="replace").read() if os.path.exists(path) else ""
        if line not in text:
            missing.append("%s: %s" % (rel, line))
    check(not missing, "the %d firmware source lines the reference rests on are in the pinned "
          "tracker-ce: one samples directory, one file system, one store and one pool for all "
          "engines; a stored path is opened as <samples directory>/<path>"
          % len(SOURCE_ANCHORS), "; ".join(missing))

    # A card laid out like the real one: the CE content plus Mote's folder.
    card = os.path.join(args.tmp, "card-samples")
    os.makedirs(card, exist_ok=True)
    for name, target in ((preset_data.CE_SAMPLE_FOLDER,
                          os.path.join(args.ce_samples, preset_data.CE_SAMPLE_FOLDER)),
                         (code_name, args.samples)):
        link = os.path.join(card, name)
        if os.path.islink(link):
            os.remove(link)
        os.symlink(os.path.abspath(target), link)
    shipped = sorted(n[:-4] for n in os.listdir(os.path.join(card, preset_data.CE_SAMPLE_FOLDER))
                     if n.lower().endswith(".wav"))
    check(shipped == sorted(preset_data.CE_SAMPLES),
          "the pinned Tracker CE SD-card content has the %d samples of Samples/%s the presets "
          "choose from" % (len(shipped), preset_data.CE_SAMPLE_FOLDER),
          "found %s" % shipped)
    unresolved = []
    folders = {}
    for name, stored in sorted(patches.items()):
        found = firmware_sample_file(card, code_name, stored)
        folders.setdefault(stored.split("/")[0], []).append(name)
        if found is None:
            unresolved.append("%s -> %s" % (name, stored))
    check(not unresolved,
          "the firmware's path resolution, replayed on that card for engine %s, finds the "
          "sample of all %d patches (%s)"
          % (code_name, len(patches),
             ", ".join("%d in %s/" % (len(v), k) for k, v in sorted(folders.items()))),
          "; ".join(unresolved))
    used = sorted({stored.split("/")[1][:-4] for stored in patches.values()
                   if stored.startswith(preset_data.CE_SAMPLE_FOLDER + "/")})
    total = 0
    odd = []
    for leaf in used:
        with wave.open(os.path.join(card, preset_data.CE_SAMPLE_FOLDER, leaf + ".wav")) as w:
            total += w.getnframes() * 2
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 44100):
                odd.append(leaf)
    check(not odd and total < 4 * 1024 * 1024,
          "the %d CE samples in use are mono 16-bit 44.1 kHz and together take %d KB of the "
          "4,096 KB sample pool, were they all loaded at once" % (len(used), total // 1024),
          "not mono 16-bit 44.1 kHz: %s" % odd)
    check(firmware_sample_file(card, code_name, "OXIDE/Not_On_The_Card.wav") is None,
          "control: a sample that is not on the card is not found (the slot stays empty and "
          "Mote plays its built-in tone)")
    check(firmware_sample_file(card, code_name, "Mote_Chord.wav") is not None
          and firmware_sample_file(card, code_name, "Tex_GlassShimmer.wav") is None,
          "control: a bare file name is looked up in the engine's own folder only "
          "(Mote_Chord.wav is found, Tex_GlassShimmer.wav is not), so the presets must and do "
          "store the folder")


def check_presets(args, params, decoded):
    """`decoded` is {patch name: fields from the firmware decoder}."""
    print("\n[5] The %d presets of tools/presets.py" % len(preset_data.PRESETS))
    presets = preset_data.PRESETS
    names = [p["name"] for p in presets]
    by_id = {p["id"]: p for p in params}
    families = {f: [p["name"] for p in presets if p["family"] == f] for f in preset_data.FAMILIES}
    check(len(presets) == 20 and len(set(names)) == 20
          and all(p["family"] in preset_data.FAMILIES for p in presets)
          and all(3 <= len(v) <= 4 for v in families.values()),
          "20 presets with distinct names in 6 families of 3 to 4: %s"
          % "; ".join("%s %d" % (f, len(v)) for f, v in families.items()))
    samples_used = sorted({p["sample"] for p in presets})
    check(all(p["sample"].startswith(preset_data.CE_SAMPLE_FOLDER + "/") for p in presets),
          "every preset reads a Tracker CE sample in place; %d of the 13 are used"
          % len(samples_used))

    sleep_off = []
    for preset in presets:
        f = decoded.get(preset["name"] + ".patch")
        problems = []
        if f is None:
            check(False, "%s has a .patch" % preset["name"])
            continue
        values = [float(f["param.%d" % i].split(",")[1]) for i in range(len(params) + 1)]
        by_name = {p["name"]: values[p["id"]] for p in params}
        for key, want in preset["params"].items():
            got = by_name[key]
            if abs(got - want) > 1e-6 * max(1.0, abs(want)):
                problems.append("%s is %g, the preset says %g" % (key, got, want))
        if f["sample.0"] != preset["sample"] + "|0":
            problems.append("sample %s" % f["sample.0"])
        if not (1 <= len(preset["name"]) <= preset_data.MAX_PATCH_NAME):
            problems.append("name length")
        # Modulation: at least one source routed, with a depth.
        lfos = [n for n in (1, 2) if by_name["LFO %d Dest" % n] > 0
                and by_name["LFO %d Depth" % n] != 0]
        envs = [n for n in (1, 2) if any(by_name["Env %d %s" % (n, t)] != 0
                                         for t in preset_data.TARGET_NAMES[1:])]
        if not lfos and not envs:
            problems.append("no modulation source is routed")
        # Voice Sleep: Off exactly when a routed LFO is free-running.
        free = [n for n in lfos if by_name["LFO %d Retrig" % n] == 0]
        stored_sleep = values[len(params)]
        if free and stored_sleep != 0.0:
            problems.append("LFO %s runs free but Voice Sleep is On: it would stop in every "
                            "rest" % free)
        if not free and stored_sleep != 1.0:
            problems.append("Voice Sleep is Off although no routed LFO runs free")
        if not free and not preset["sleep"] or free and not preset.get("sleep_why"):
            problems.append("the preset's sleep / sleep_why entries do not match")
        if stored_sleep == 0.0:
            sleep_off.append("%s (LFO %s)" % (preset["name"], " and ".join(str(n) for n in free)))
        # Macros: six, named, each with 1-6 modifiers that do something.
        labels = []
        for k in range(preset_data.USER_MACROS):
            parts = f["macro.%d" % k].split("|")
            label, count = parts[0], int(parts[2])
            labels.append(label)
            if not (1 <= len(label) <= preset_data.MAX_MACRO_NAME):
                problems.append("macro %d name %r" % (k + 1, label))
            if not (1 <= count <= preset_data.MAX_MACRO_MODIFIERS):
                problems.append("macro %r has %d modifiers" % (label, count))
            if (label, bool(int(parts[1]))) != (preset["macros"][k][0], bool(preset["macros"][k][1])):
                problems.append("macro %d is %r" % (k + 1, label))
            seen = set()
            for mod in parts[3:3 + count]:
                pid, amount = mod.split(":")
                pid, amount = int(pid), float(amount)
                if pid not in by_id or by_id[pid]["is_enum"] or amount == 0.0 or abs(amount) > 2.0 \
                        or pid in seen:
                    problems.append("macro %r modifier %s" % (label, mod))
                seen.add(pid)
        if len(set(labels)) != preset_data.USER_MACROS:
            problems.append("macro names repeat")
        check(not problems, "%-15s %-28s 6 macros: %s"
              % (preset["name"], "LFO %s, Env %s" % ("+".join(map(str, lfos)) or "-",
                                                    "+".join(map(str, envs)) or "-"),
                 ", ".join(labels)), "; ".join(problems))
    check(len(sleep_off) == sum(1 for p in presets if not p["sleep"]),
          "Voice Sleep is Off in exactly the %d presets with a free-running LFO: %s"
          % (len(sleep_off), "; ".join(sleep_off)))

    install = open(args.install, encoding="utf-8").read()
    absent = [line for line in preset_data.install_table() if line and line not in install]
    check(not absent, "INSTALL.md lists all 20 presets with the description from "
          "tools/presets.py", "missing or out of date: %s" % absent[:2])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--decoder", required=True, help="build/host/patch_decode")
    parser.add_argument("--meta", required=True, help="JSON written by psyn_emu.py --json")
    parser.add_argument("--patches", required=True)
    parser.add_argument("--samples", required=True)
    parser.add_argument("--factory", required=True, help="firmware's sd-card/System/Synths/Patches")
    parser.add_argument("--tmp", required=True)
    parser.add_argument("--legacy", required=True, help="patches/0.1.0: the 0.1.0 patches")
    parser.add_argument("--ce-samples", required=True,
                        help="sd-card/System/Synths/Samples of the pinned tracker-ce")
    parser.add_argument("--tracker-ce", required=True, help="the pinned tracker-ce checkout")
    parser.add_argument("--install", required=True, help="INSTALL.md")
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
    check(len(names) == mote_params.FACTORY_PATCH_COUNT,
          "%d patches: %s" % (len(names), ", ".join(n[:-6] for n in names)))
    preset_files = {p["name"] + ".patch" for p in preset_data.PRESETS}
    decoded = {}
    stored_samples = {}
    legacy_names = sorted(n for n in os.listdir(args.legacy) if n.endswith(".patch"))
    unchanged = [n for n in legacy_names if n in names and
                 open(os.path.join(args.legacy, n), "rb").read() ==
                 open(os.path.join(args.patches, n), "rb").read()]
    check(len(legacy_names) == 5 and unchanged == legacy_names,
          "the 5 patches of Mote 0.1.0 are in the set, byte-identical to the 0.1.0 release: %s"
          % ", ".join(n[:-6] for n in unchanged),
          "changed or missing: %s" % sorted(set(legacy_names) - set(unchanged)))
    legacy_count = 23     # 22 parameters + Voice Sleep
    kinds = {}
    for name in names:
        path = os.path.join(args.patches, name)
        code, f = decode(args.decoder, path)
        problems = []
        if code == 0:
            decoded[name] = f
            stored_samples[name] = f["sample.0"].split("|")[0]
        if code != 0:
            problems.append("decoder error: %s" % f.get("error"))
        else:
            if int(f["instrumentTypeId"]) != type_id:
                problems.append("type id %s != %d" % (f["instrumentTypeId"], type_id))
            count = int(f["params_count"])
            # PatchImpl::deserialize(): same type id, or the engine's count,
            # or the engine's count without the injected Voice Sleep.
            is_legacy = name in legacy_names
            kinds[name] = "0.1.0 file" if is_legacy else \
                ("0.2 file, preset" if name in preset_files else "0.2 file")
            # A 0.1.0 file is accepted through the type id; its 23rd value
            # (Voice Sleep) lands on LFO 1 Rate and must be 1 = that
            # parameter's default.
            if count != (legacy_count if is_legacy else len(params) + 1):
                problems.append("%d params (expected %d)"
                                % (count, legacy_count if is_legacy else len(params) + 1))
            if is_legacy and f.get("param.%d" % (legacy_count - 1)) != "1,1":
                problems.append("0.1.0 file with Voice Sleep %s"
                                % f.get("param.%d" % (legacy_count - 1)))
            for p in params[:min(count, len(params))]:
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
            # The engine's own folder, or (presets only) the CE content.
            own = folder == code_name
            if embedded != "0" or not leaf or "/" in leaf or \
                    not (own or (folder == preset_data.CE_SAMPLE_FOLDER and name in preset_files)):
                problems.append("sample path %r" % sample)
            elif own and not os.path.exists(os.path.join(args.samples, leaf)):
                problems.append("sample %s is not in the bundle" % leaf)
            elif not own and not os.path.exists(os.path.join(args.ce_samples, folder, leaf)):
                problems.append("sample %s is not in the Tracker CE SD-card content" % sample)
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
            if len(name) - 6 > preset_data.MAX_PATCH_NAME or \
                    any(ord(c) < 32 or ord(c) > 126 for c in name):
                problems.append("file name")
        check(not problems, "%-20s %s bytes: type id %s, %s params (%s), sample %s"
              % (name, f.get("size"), f.get("instrumentTypeId"), f.get("params_count"),
                 kinds.get(name, "?"), f.get("sample.0", "").split("|")[0]), "; ".join(problems))

    check_cross_folder(args, code_name, stored_samples)
    check_presets(args, params, decoded)

    print("\n%s (%d failure%s)" % ("PATCH CHECKS FAILED" if failures else "PATCH CHECKS PASSED",
                                  failures, "" if failures == 1 else "s"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
