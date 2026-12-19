"""SKAN's classic compatibility contract: the golden (id, name, min, max, default) table.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

A .patch file, and a patch saved inside a project, store parameter values by
position only. The firmware loads them by index (PatchImpl::deserialize), so
the meaning of an index must never change once a version has shipped.

THE RULE: this table is append-only.
  * At each version boundary the first appended row must absorb either
    stored Voice Sleep value (0 or 1) as its default. Record each new end
    in VOICE_SLEEP_BOUNDARIES, keeping all previous ends.
  * Rows are never renumbered, reordered, removed or renamed.
  * min, max and default of a shipped row do not change.
  * New parameters go at the end, with a default that leaves an old patch
    sounding as it did.

tools/psyn_emu.py compares the metadata the running plugin reports against
this table, row by row, so `make verify` fails on any renumbering,
reordering, renaming or range/default change. Changing a row here to make
that check pass defeats its purpose: the row is the promise made to every
patch already saved on somebody's card.

Ids 0-21 shipped in Mote 0.1.0. Ids 22-51 were added in 0.2.0.
"""

V010_PARAM_COUNT = 22
VOICE_SLEEP_BOUNDARIES = (V010_PARAM_COUNT, 52)

GOLDEN_PARAMS = [
    # id, display name,     min,     max,     default
    # ---- 0.1.0 ----------------------------------------------------------
    (0,  "Position",        0.0,     1.0,     0.25),
    (1,  "Size",            0.008,   4.0,     0.15),
    (2,  "Density",         0.25,    120.0,   16.0),
    (3,  "Pitch",           -24.0,   24.0,    0.0),
    (4,  "Fine",            -100.0,  100.0,   0.0),
    (5,  "Texture",         0.0,     1.0,     0.66),
    (6,  "Pos Random",      0.0,     1.0,     0.1),
    (7,  "Size Random",     0.0,     1.0,     0.0),
    (8,  "Pitch Random",    0.0,     1.0,     0.0),
    (9,  "Jitter",          0.0,     1.0,     0.2),
    (10, "Stereo Spread",   0.0,     1.0,     0.5),
    (11, "Scan",            -2.0,    2.0,     0.0),
    (12, "Cutoff",          40.0,    16000.0, 16000.0),
    (13, "Resonance",       0.0,     1.0,     0.1),
    (14, "Key Track",       0.0,     1.0,     0.0),
    (15, "Amp Attack",      0.002,   6.0,     0.02),
    (16, "Amp Decay",       0.005,   6.0,     0.5),
    (17, "Amp Sustain",     0.0,     1.0,     1.0),
    (18, "Amp Release",     0.01,    8.0,     0.6),
    (19, "Trigger",         0.0,     1.0,     1.0),
    (20, "Direction",       0.0,     2.0,     0.0),
    (21, "Volume",          0.0,     2.0,     1.0),
    # ---- 0.2.0 ----------------------------------------------------------
    # Id 22 is where a 0.1.0 patch stores the firmware's Voice Sleep value
    # (0 or 1). Range 0.02..40 with default 1.0 makes both land on the
    # default: 1 is the default, 0 is out of range and gets reset to it.
    (22, "LFO 1 Rate",      0.02,    40.0,    1.0),
    (23, "LFO 1 Shape",     0.0,     5.0,     0.0),
    (24, "LFO 1 Sync",      0.0,     1.0,     0.0),
    (25, "LFO 1 Retrig",    0.0,     1.0,     1.0),
    (26, "LFO 1 Dest",      0.0,     5.0,     0.0),
    (27, "LFO 1 Depth",     -1.0,    1.0,     0.0),
    (28, "LFO 2 Rate",      0.02,    40.0,    1.0),
    (29, "LFO 2 Shape",     0.0,     5.0,     0.0),
    (30, "LFO 2 Sync",      0.0,     1.0,     0.0),
    (31, "LFO 2 Retrig",    0.0,     1.0,     1.0),
    (32, "LFO 2 Dest",      0.0,     5.0,     0.0),
    (33, "LFO 2 Depth",     -1.0,    1.0,     0.0),
    (34, "Env 1 Attack",    0.002,   6.0,     0.01),
    (35, "Env 1 Decay",     0.005,   6.0,     0.5),
    (36, "Env 1 Sustain",   0.0,     1.0,     0.0),
    (37, "Env 1 Release",   0.01,    8.0,     0.5),
    (38, "Env 1 Position",  -1.0,    1.0,     0.0),
    (39, "Env 1 Size",      -1.0,    1.0,     0.0),
    (40, "Env 1 Texture",   -1.0,    1.0,     0.0),
    (41, "Env 1 Pitch",     -1.0,    1.0,     0.0),
    (42, "Env 1 Density",   -1.0,    1.0,     0.0),
    (43, "Env 2 Attack",    0.002,   6.0,     0.01),
    (44, "Env 2 Decay",     0.005,   6.0,     0.5),
    (45, "Env 2 Sustain",   0.0,     1.0,     0.0),
    (46, "Env 2 Release",   0.01,    8.0,     0.5),
    (47, "Env 2 Position",  -1.0,    1.0,     0.0),
    (48, "Env 2 Size",      -1.0,    1.0,     0.0),
    (49, "Env 2 Texture",   -1.0,    1.0,     0.0),
    (50, "Env 2 Pitch",     -1.0,    1.0,     0.0),
    (51, "Env 2 Density",   -1.0,    1.0,     0.0),
]

PARAM_COUNT = len(GOLDEN_PARAMS)

# Patches in the bundle: 5 from 0.1.0, 3 added in 0.2.0, 20 presets in 0.2.1.
FACTORY_PATCH_COUNT = 5 + 3 + 20
SPACE_PATCH_COUNT = 50  # independent release count, including eight starter patches

# The firmware appends "Voice Sleep" after the engine's own parameters.
PARAM_COUNT_WITH_VOICE_SLEEP = PARAM_COUNT + 1
V010_PARAM_COUNT_WITH_VOICE_SLEEP = V010_PARAM_COUNT + 1

# The Tracker Patch Editor tiles, in order: (section name, tile label, icon,
# parameter names). The label and icon are what SynthPatchEditor.cpp derives
# from the section name; psyn_emu.py replays that derivation and compares.
EXPECTED_TILES = [
    ("Grain Oscillator", "Osc", "osc",
     ["[Source]", "Position", "Pos Random", "Scan", "Direction"]),
    ("Grain", "Grain", "gear",
     ["Size", "Size Random", "Density", "Jitter", "Texture", "Pitch", "Fine", "Pitch Random"]),
    ("Filter", "Filter", "filter", ["Cutoff", "Resonance", "Key Track"]),
    ("Amp Envelope", "Amp Env", "env",
     ["Amp Attack", "Amp Decay", "Amp Sustain", "Amp Release"]),
    ("Voice", "Voice", "gear", ["Trigger", "Stereo Spread", "Volume"]),
    ("LFO 1", "LFO 1", "lfo",
     ["LFO 1 Rate", "LFO 1 Shape", "LFO 1 Sync", "LFO 1 Retrig", "LFO 1 Dest", "LFO 1 Depth"]),
    ("LFO 2", "LFO 2", "lfo",
     ["LFO 2 Rate", "LFO 2 Shape", "LFO 2 Sync", "LFO 2 Retrig", "LFO 2 Dest", "LFO 2 Depth"]),
    ("Mod Envelope 1", "Env 1", "env",
     ["Env 1 Attack", "Env 1 Decay", "Env 1 Sustain", "Env 1 Release", "Env 1 Position",
      "Env 1 Size", "Env 1 Texture", "Env 1 Pitch", "Env 1 Density"]),
    ("Mod Envelope 2", "Env 2", "env",
     ["Env 2 Attack", "Env 2 Decay", "Env 2 Sustain", "Env 2 Release", "Env 2 Position",
      "Env 2 Size", "Env 2 Texture", "Env 2 Pitch", "Env 2 Density"]),
]


def compare(params):
    """`params` is {id: {"name", "min", "max", "default"}} as reported by the
    plugin. Returns a list of differences from the golden table (empty when
    the contract holds)."""
    problems = []

    def close(a, b):
        # The plugin ABI carries ranges as 16-bit floats.
        return a is not None and abs(a - b) <= 1e-3 * abs(b) + 1e-6

    for pid, name, lo, hi, default in GOLDEN_PARAMS:
        p = params.get(pid)
        if p is None:
            problems.append("id %d (%s) is missing" % (pid, name))
            continue
        if p["name"] != name:
            problems.append("id %d is %r, the contract says %r" % (pid, p["name"], name))
        for label, got, want in (("min", p["min"], lo), ("max", p["max"], hi),
                                 ("default", p["default"], default)):
            if not close(got, want):
                problems.append("id %d %s: %s is %r, the contract says %r"
                                % (pid, name, label, got, want))
    extra = sorted(set(params) - {row[0] for row in GOLDEN_PARAMS})
    if extra:
        problems.append("ids %s are not in the golden table (append them there, at the end)"
                        % extra)
    return problems
