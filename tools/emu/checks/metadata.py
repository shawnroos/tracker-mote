import math
import mote_params
from emu.abi import FLAG_IDLE_SLEEP, FLAG_SAMPLE_SLOTS
from emu.firmware import firmware_deserialize, firmware_params, GRID_TILES, MACRO_TILES, MAX_LIST_STRING, MAX_SECTION_PARAMS, tile_labels


def check_metadata(m, report, expect):
    meta = m.metadata
    h = m.header
    params = meta["params"]
    n = len(params)
    report.check(meta["param_count"] == n and sorted(params) == list(range(n)),
                 "metadata: %d parameters with contiguous ids" % n)
    if expect.get("param_count") is not None:
        report.check(n == expect["param_count"],
                     "metadata: parameter count is %d" % expect["param_count"], "got %d" % n)
    bad = []
    for pid, p in sorted(params.items()):
        if not p["name"] or len(p["name"]) > 18:
            bad.append("%d: name %r (1..18 chars)" % (pid, p["name"]))
        if not (math.isfinite(p["min"]) and math.isfinite(p["max"]) and p["min"] < p["max"]):
            bad.append("%d %s: range %r..%r" % (pid, p["name"], p["min"], p["max"]))
        if abs(p["min"]) > 65500 or abs(p["max"]) > 65500:
            bad.append("%d %s: range exceeds half-float storage" % (pid, p["name"]))
        if p["default"] is None or not (p["min"] <= p["default"] <= p["max"]):
            bad.append("%d %s: default %r outside %r..%r"
                       % (pid, p["name"], p["default"], p["min"], p["max"]))
        if p["curve"] in (1, 2) and p["min"] <= 0:
            bad.append("%d %s: exponential curve needs min > 0" % (pid, p["name"]))
        if p["curve"] > 3 or p["macro_op"] > 1:
            bad.append("%d %s: bad curve/macro_op" % (pid, p["name"]))
    report.check(not bad, "metadata: every parameter has a name <= 18 chars, a finite "
                 "range and a default inside it", "; ".join(bad))
    ccs = [p["midi_cc"] for p in params.values() if p["midi_cc"] is not None]
    report.check(len(ccs) == len(set(ccs)) and all(0 <= c < 128 for c in ccs),
                 "metadata: %d MIDI CC assignments, no duplicates" % len(ccs))

    info = meta["info"]
    report.check(info is not None and info["output_channels"] == h.output_channels,
                 "metadata: output channels (%s) match the header (%d)"
                 % (info and info["output_channels"], h.output_channels))

    slots = meta["sample_slots"]
    has_flag = bool(h.flags & FLAG_SAMPLE_SLOTS)
    report.check(bool(slots) == has_flag,
                 "metadata: %d sample slot(s), header HAS_SAMPLE_SLOTS=%d" % (len(slots), has_flag))
    for s in slots:
        report.info("sample slot %r type=%d default_path=%r" % (s["name"], s["type"], s["default_path"]))

    if expect.get("golden"):
        problems = mote_params.compare(params)
        report.check(not problems,
                     "parameter contract: all %d (id, name, min, max, default) rows match the "
                     "golden table in tools/mote_params.py (ids are append-only)"
                     % len(mote_params.GOLDEN_PARAMS), "; ".join(problems[:6]))

    check_layout(meta, h, report, expect)


def check_layout(meta, h, report, expect):
    params = meta["params"]
    slots = meta["sample_slots"]
    flat = meta["flat"]
    report.check(1 <= len(flat) <= GRID_TILES - MACRO_TILES,
                 "layout: %d section tiles + %d macro tiles = %d of the %d tiles in the "
                 "Patch Editor grid (no macro tile is pushed out)"
                 % (len(flat), MACRO_TILES, len(flat) + MACRO_TILES, GRID_TILES),
                 "%d sections leave room for only %d macro tiles"
                 % (len(flat), GRID_TILES - len(flat)))
    seen = {}
    slot_seen = set()
    bad = []
    for sec in flat:
        if len(sec["elements"]) > 9:
            bad.append("%s has %d elements" % (sec["name"], len(sec["elements"])))
        for kind, ident in sec["elements"]:
            if kind == 1:
                if ident not in params:
                    bad.append("%s references unknown param %d" % (sec["name"], ident))
                seen[ident] = seen.get(ident, 0) + 1
            elif kind == 2:
                if not (0 <= ident < len(slots)):
                    bad.append("%s references unknown sample slot %d" % (sec["name"], ident))
                slot_seen.add(ident)
            elif kind != 0:
                bad.append("%s has element type %d" % (sec["name"], kind))
    missing = [params[p]["name"] for p in params if p not in seen]
    dup = [params[p]["name"] for p, c in seen.items() if c > 1]
    report.check(not bad and not missing and not dup and len(slot_seen) == len(slots),
                 "layout: every parameter and sample slot appears exactly once on the Tracker pages",
                 "; ".join(bad + ["missing: %s" % missing if missing else "",
                                  "duplicated: %s" % dup if dup else ""]))
    for sec in flat:
        names = []
        for kind, ident in sec["elements"]:
            names.append("[%s]" % slots[ident]["name"] if kind == 2 else params[ident]["name"])
        report.info("page %-18s (%s): %s" % (sec["name"], sec["short"], ", ".join(names)))
    has_voice = any(sec["name"] == "Voice" or sec["short"] == "Voice" for sec in flat)
    if h.flags & FLAG_IDLE_SLEEP:
        report.check(has_voice, "layout: a 'Voice' page exists, so the firmware can add "
                     "its Voice Sleep switch")
    # Lists and labels the Patch Editor builds, with its buffer sizes.
    bad = []
    for sec in flat:
        shown = len(sec["elements"]) + (1 if sec["name"] == "Voice" else 0)
        if shown > MAX_SECTION_PARAMS:
            bad.append("%s lists %d entries (the editor shows %d)"
                       % (sec["name"], shown, MAX_SECTION_PARAMS))
        if len(sec["name"]) > MAX_LIST_STRING - 1:
            bad.append("section name %r is cut at %d characters" % (sec["name"], MAX_LIST_STRING - 1))
    for pid, p in sorted(params.items()):
        if len(p["name"]) > MAX_LIST_STRING - 1:
            bad.append("parameter name %r is cut" % p["name"])
    labels = tile_labels(flat)
    for sec, (label, _icon, fits) in zip(flat, labels):
        if not fits:
            bad.append("tile label of %r is cut to %r" % (sec["name"], label))
    report.check(not bad, "layout: every section list, section name, parameter name and tile "
                 "label fits the Patch Editor's buffers", "; ".join(bad))
    if expect.get("tiles"):
        got = []
        for sec, (label, icon, _fits) in zip(flat, labels):
            names = ["[%s]" % slots[ident]["name"] if kind == 2 else params[ident]["name"]
                     for kind, ident in sec["elements"]]
            got.append((sec["name"], label, icon, names))
        want = [tuple(t) for t in expect["tiles"]]
        diffs = ["tile %d is %r, expected %r" % (i + 1, g, w)
                 for i, (g, w) in enumerate(zip(got, want)) if tuple(g) != tuple(w)]
        if len(got) != len(want):
            diffs.append("%d tiles, expected %d" % (len(got), len(want)))
        report.check(not diffs, "layout: the %d section tiles, as SynthPatchEditor.cpp labels "
                     "them, are: %s" % (len(got), ", ".join(
                         "%s (%s)" % (label, icon) for _n, label, icon, _e in got)),
                     "; ".join(diffs[:3]))

    bad = []
    for sec in meta["l33"]:
        for group in [sec] + sec["subsections"]:
            if len(group["elements"]) > 9:
                bad.append("%s: %d elements in a 3x3 page" % (group["name"], len(group["elements"])))
            for kind, ident in group["elements"]:
                if kind == 1 and ident not in params:
                    bad.append("unknown param %d" % ident)
    report.check(not bad, "layout: 3x3 layout (Polyend Synth) is consistent", "; ".join(bad))

    bad = []
    for index, macro in sorted(meta["macros"].items()):
        if not (0 <= index < 8):
            bad.append("macro index %d" % index)
        if macro["name"] is None or len(macro["name"]) > 20:
            bad.append("macro %d name %r" % (index, macro["name"]))
        if len(macro["modifiers"]) > 6:
            bad.append("macro %d has %d modifiers (patch files hold 6)"
                       % (index, len(macro["modifiers"])))
        for pid, amount in macro["modifiers"]:
            if pid not in params or not (-2.0 <= amount <= 2.0):
                bad.append("macro %d modifier (%d, %g)" % (index, pid, amount))
    report.check(not bad, "macros: %d default macros reference valid parameters"
                 % len(meta["macros"]), "; ".join(bad))


def check_voice_sleep(meta, report):
    params = firmware_params(meta)
    defaults = [p["default"] for p in params]
    count = len(meta["params"])
    boundaries = mote_params.VOICE_SLEEP_BOUNDARIES
    report.check(boundaries[-1] == count and len(params) == count + 1,
                 "Voice Sleep follows the last registered boundary (id %d)" % count)
    for boundary in boundaries:
        if boundary == count:
            report.info("No engine row at id %d yet; the next row must absorb both "
                        "Voice Sleep values as its default." % count)
            continue
        for switch in (0, 1):
            stored = defaults[:boundary] + [switch]
            accepted, values, _ = firmware_deserialize(params, stored, True)
            report.check(accepted and values == defaults,
                         "Voice Sleep %d at id %d leaves every appended parameter "
                         "at its default" % (switch, boundary))


def check_editor(m, report, results):
    h = m.header
    print("\n[2] create_metadata (what the Patch Editor will show)")
    meta = m.create_metadata()
    if h.code_name == "MOTE3":
        check_metadata(m, report, {"param_count": 56})
    else:
        check_metadata(m, report, {"param_count": mote_params.PARAM_COUNT, "golden": True,
                                   "tiles": mote_params.EXPECTED_TILES})
        check_voice_sleep(meta, report)
    results["params"] = [{"id": pid, **p} for pid, p in sorted(meta["params"].items())]
    results["pages"] = meta["flat"]
    results["macros"] = [{"index": i, **mac} for i, mac in sorted(meta["macros"].items())]
    results["sample_slots"] = meta["sample_slots"]
    results["header"] = {"code_name": h.code_name, "type_id_play_tracker": h.type_id_play_tracker,
                         "flags": h.flags, "max_voices": h.max_voices}

    print("\n[3] format_param for every parameter at min / default / max")
    bad = []
    for pid, p in sorted(meta["params"].items()):
        texts = [m.format_param(pid, v) for v in (p["min"], p["default"], p["max"])]
        report.info("%2d %-15s %-12s | %-12s | %-12s" % (pid, p["name"], *texts))
        for t in texts:
            if not t or len(t) > 31 or any(ord(c) < 32 or ord(c) > 126 for c in t):
                bad.append("%s -> %r" % (p["name"], t))
    report.check(not bad, "every value formats to 1..31 printable characters", "; ".join(bad))
    for v in (float("nan"), float("inf"), -1e30, 1e30):
        for pid in meta["params"]:
            m.format_param(pid, v)
    m.format_param(-1, 0.0)
    m.format_param(9999, 0.0)
    report.check(not m.violations, "format_param survives NaN / inf / huge values and bad ids",
                 "; ".join(m.violations[:3]))
    return meta
