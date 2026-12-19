import math
import skan_params
import os
from emu.abi import BLOCK_SIZE, skan_targets
from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine
from emu.signal import flatten, read_wav_pcm, stats, stats_of


def run_legacy_patches(path, report, legacy_dir, sample_dir, results=None):
    """[12b] Patches saved by Mote 0.1.0 (22 parameters + Voice Sleep) loaded
    by this build the way the firmware loads them: by position."""
    import patch_codec
    print("\n[12b] Backward compatibility: Mote 0.1.0 patches in this build")
    names = sorted(n for n in os.listdir(legacy_dir) if n.endswith(".patch"))
    report.check(len(names) == 5, "%d patches from the 0.1.0 release in %s"
                 % (len(names), os.path.relpath(legacy_dir)))
    m = Machine(path)
    meta = m.create_metadata()
    params = firmware_params(meta)
    v010 = skan_params.V010_PARAM_COUNT
    report.check(len(params) == skan_params.PARAM_COUNT_WITH_VOICE_SLEEP
                 and params[-1]["name"] == "Voice Sleep",
                 "the firmware's parameter list for this build: %d engine parameters + Voice Sleep at "
                 "index %d (it was at index %d in 0.1.0)" % (len(params) - 1, len(params) - 1, v010))
    landing = params[v010]
    report.info("index %d now holds %r: range %g..%g, default %g"
                % (v010, landing["name"], landing["min"], landing["max"], landing["default"]))

    all_ok = True
    for name in names:
        patch, _tail = patch_codec.decode_patch(open(os.path.join(legacy_dir, name), "rb").read())
        stored = [p["value"] for p in patch["params"]]
        accepted, values, notes = firmware_deserialize(
            params, stored, patch["instrumentTypeId"] == m.header.type_id_play_tracker)
        problems = []
        if not accepted:
            problems.append("the firmware would reject it")
        if len(stored) != skan_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP:
            problems.append("%d stored values, expected %d" % (len(stored), v010 + 1))
        if accepted:
            # Every 0.1.0 knob lands on the same parameter with the same value.
            for i in range(v010):
                if values[i] != stored[i]:
                    problems.append("%s: stored %r, loaded %r" % (params[i]["name"], stored[i],
                                                                 values[i]))
                if params[i]["name"] != skan_params.GOLDEN_PARAMS[i][1]:
                    problems.append("index %d is now %s" % (i, params[i]["name"]))
            # Every 0.2 parameter, and Voice Sleep, at its default.
            for i in range(v010, len(params)):
                if values[i] != params[i]["default"]:
                    problems.append("%s loads as %r, default is %r"
                                    % (params[i]["name"], values[i], params[i]["default"]))
        all_ok = all_ok and not problems
        report.check(not problems,
                     "%-20s %d values: indices 0-%d land on the same 22 parameters unchanged; "
                     "stored Voice Sleep %g at index %d -> %s; all %d new parameters and Voice "
                     "Sleep at their defaults"
                     % (name, len(stored), v010 - 1, stored[v010], v010,
                        "default LFO 1 Rate" if not notes else notes[0],
                        len(params) - 1 - v010), "; ".join(problems[:4]))

    # The other value a 0.1.0 patch can hold at index 22: Voice Sleep Off.
    patch, _tail = patch_codec.decode_patch(open(os.path.join(legacy_dir, names[0]), "rb").read())
    stored = [p["value"] for p in patch["params"]]
    stored[v010] = 0.0
    _acc, values, notes = firmware_deserialize(params, stored, True)
    report.check(values[v010] == landing["default"] and values[-1] == 1.0 and len(notes) == 1,
                 "a 0.1.0 patch saved with Voice Sleep Off (0 at index %d): %s. "
                 "Voice Sleep itself comes back On - the one thing such a patch loses"
                 % (v010, notes[0] if notes else "?"))
    # Control: the argument depends on the range of the parameter at index
    # 22. With a parameter whose range includes 0 there, the stored 0 would
    # be taken as a real value.
    fake = list(params)
    fake[v010] = dict(landing, min=0.0, default=0.5)
    _acc, values, notes = firmware_deserialize(fake, stored, True)
    report.check(values[v010] == 0.0 and not notes,
                 "control: if index %d had a range that includes 0, the stale Voice Sleep "
                 "value would stick (so this check can fail)" % v010)

    # Heard: each 0.1.0 patch plays identically whether loaded by position
    # (as above) or with every new parameter pushed explicitly to default.
    worst = 0.0
    for name in names:
        patch, _tail = patch_codec.decode_patch(open(os.path.join(legacy_dir, name), "rb").read())
        stored = [p["value"] for p in patch["params"]]
        _acc, values, _notes = firmware_deserialize(params, stored, True)
        leaf = patch["samples"][0]["filePath"].partition("/")[2]
        pcm, channels, rate = read_wav_pcm(os.path.join(sample_dir, leaf))
        renders = []
        for use_loader in (True, False):
            d = Machine(path)
            d.create_metadata()
            dv = d.create_voice(0)
            d.apply_defaults([dv])
            if use_loader:
                for i in range(len(params) - 1):
                    d.set_param([dv], i, values[i])
            else:
                for i in range(v010):
                    d.set_param([dv], i, stored[i])
            d.set_sample(pcm, channels=channels, rate=rate, guard="after")
            d.note_on(dv, 60, 100)
            renders.append(flatten([d.render(dv) for _ in range(120)]))
            all_ok = all_ok and not d.violations
        worst = max(worst, max(abs(a - b) for a, b in zip(*renders)))
        all_ok = all_ok and stats_of(renders[0]) > 0.003
    report.check(worst == 0.0 and all_ok,
                 "the five 0.1.0 patches, loaded by position, render bit-identically to the "
                 "same 22 values on an otherwise default patch (modulation off)",
                 "max difference %g" % worst)


# MixerImpl::renderAudioBuffer (tracker-ce 24e7d401, MixerImpl.cpp:150) ends
# with saturateHardClip(buffer, -6 dB): the summed parts are halved and then
# clamped to +/-1, so a part at 0 dB gain clips when its voices sum to 2.0.
# A part's default gain is -9 dB (core/synth/Synth.h: kGainDefault), which
# puts that point at 5.6.
CHORD_PEAK_MAX = 2.0


def resolve_patch_sample(sample_path, code_name, sample_dir, ce_samples):
    """The local file for the sample a patch names. The firmware opens
    /System/Synths/Samples/<sample_path> whatever engine loads the patch
    (one FileSystemAdapter rooted there serves every engine; Synth.cpp
    162-166, PatchImpl::loadSample). The bundle's own folder is
    `sample_dir`; any other folder must exist in `ce_samples`, the
    Samples directory of the Tracker CE SD-card content."""
    folder, _, leaf = sample_path.partition("/")
    if not folder or not leaf or "/" in leaf or ".." in sample_path:
        return None
    if folder == code_name:
        local = os.path.join(sample_dir, leaf)
    elif ce_samples:
        local = os.path.join(ce_samples, folder, leaf)
    else:
        return None
    return local if os.path.isfile(local) else None


def run_patches(path, report, patch_dir, sample_dir, ce_samples=None):
    """Loads every factory patch into the real plugin the way
    PatchImpl::deserialize() does (all parameters, then the sample named in
    the patch) and plays it."""
    import patch_codec
    print("\n[13] Factory patches played through the plugin")
    names = sorted(n for n in os.listdir(patch_dir) if n.endswith(".patch"))
    expected = skan_params.SPACE_PATCH_COUNT if os.path.basename(path) in ("SKAN.psyn", "MOTE3.psyn") else skan_params.FACTORY_PATCH_COUNT
    report.check(len(names) == expected,
                 "%d factory patches found" % len(names),
                 "expected %d" % expected)
    renders = {}
    modulated = 0
    from make_patches import LEGACY_PATCHES as classic_starters
    for name in names:
        patch, _tail = patch_codec.decode_patch(open(os.path.join(patch_dir, name), "rb").read())
        m = Machine(path)
        meta = m.create_metadata()
        names_by = {d["name"]: pid for pid, d in meta["params"].items()}
        h = m.header
        voices = [m.create_voice(i) for i in range(h.max_voices)]
        m.apply_defaults(voices)
        params = firmware_params(meta)
        stored = [p["value"] for p in patch["params"]]
        legacy = len(stored) == skan_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP
        accepted, values, reset = firmware_deserialize(
            params, stored, patch["instrumentTypeId"] == h.type_id_play_tracker)
        if legacy:
            # A 0.1.0 file: its Voice Sleep value sits on LFO 1 Rate. "On"
            # (1) is that parameter's default; nothing may be reset.
            reset = reset + ([] if stored[-1] == 1.0 else ["Voice Sleep was not On"])
        if accepted and h.code_name == "SKAN":
            m.patch_values.update(enumerate(values))
            m.create_metadata()
        for pid in range(len(meta["params"]) if accepted else 0):
            m.set_param(voices, pid, values[pid])
        space = h.code_name in ("SKAN", "MOTE3")
        if space:
            routed = accepted and any(values[i] not in (0, 15) and values[i + 1] != 0
                                      for i in (26, 28, 34, 36, 42, 44, 50, 52))
        else:
            routed = accepted and (
                any(values[names_by["LFO %d Dest" % i]] > 0 and values[names_by["LFO %d Depth" % i]] != 0
                    for i in (1, 2)) or
                any(values[names_by["Env %d %s" % (i, t)]] != 0 for i in (1, 2) for t in skan_targets))
        sample_path = patch["samples"][0]["filePath"]
        local = resolve_patch_sample(sample_path, h.code_name, sample_dir, ce_samples)
        okay = (accepted and patch["instrumentTypeId"] == h.type_id_play_tracker
                and local is not None and not reset
                and (len(stored) == 57 if h.code_name == "SKAN" else
                     len(stored) in (len(params), skan_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP))
                and routed == (name[:-6] not in classic_starters if space else not legacy))
        modulated += 1 if routed else 0
        if local is not None:
            pcm, channels, rate = read_wav_pcm(local)
            m.set_sample(pcm, channels=channels, rate=rate, guard="after")
        chord = (48, 55, 60, 64)[:len(voices)]
        for voice, note in zip(voices, chord):
            m.note_on(voice, note, 100)
        mix = []
        for _ in range(400):
            left = [0.0] * BLOCK_SIZE
            right = [0.0] * BLOCK_SIZE
            for voice in voices:
                bl, br = m.render(voice)
                left = [a + b for a, b in zip(left, bl)]
                right = [a + b for a, b in zip(right, br)]
            mix.append(m.post_process(voices[0], tuple(left), tuple(right)))
        st = stats(mix)
        renders[name] = [v for left, right in mix for v in left + right]
        # Four voices at velocity 100, all starting in the same block: the
        # loudest a patch gets. Each voice is soft-limited below 0.98 by the
        # engine; their sum may pass 1.0, as one voice of most factory
        # engines does (see [0]). CHORD_PEAK_MAX is where the firmware's
        # synth mixer clips a part whose gain is at 0 dB.
        report.check(okay and not m.violations and not m.forbidden_calls and st["finite"] and st["rms"] > 0.003
                     and st["peak"] < CHORD_PEAK_MAX,
                     "%-20s type id %d, %d params (%s), sample %s: 4-note chord for 1.2 s "
                     "rms=%.4f peak=%.4f (sum of %d voices)"
                     % (name, patch["instrumentTypeId"], len(patch["params"]),
                        h.display_name if space else "0.1.0 file, no modulation" if legacy else "0.2 file, modulation routed",
                        sample_path, st["rms"], st["peak"], len(voices)),
                     "; ".join(m.violations[:2]) or "reset=%s sample found=%s peak=%.3f"
                     % (reset, local is not None, st["peak"]))
    keys = sorted(renders)
    distinct = True
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = renders[keys[i]], renders[keys[j]]
            energy = sum(v * v for v in a) or 1.0
            if math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / energy) < 0.2:
                distinct = False
    report.check(distinct, "the patches sound different from one another")
    report.check(modulated == len(names) - 5 and modulated >= 3,
                 "%d patches use modulation beyond amplitude, %d are starter patches"
                 % (modulated, len(names) - modulated))
