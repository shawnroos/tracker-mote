#!/usr/bin/env python3
"""Mote's 20 factory presets (0.2.1): the definitions, and nothing else.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

tools/make_patches.py writes one .patch per entry, tools/check_patches.py and
tools/preset_audition.py check and play them, INSTALL.md lists them.

Samples. Every preset reads one of the 13 samples that Tracker CE ships in
its SD-card content, /System/Synths/Samples/OXIDE/ (part of the pinned
tracker-ce checkout, under that project's licence). They are referenced where they are; nothing is copied
into Mote's own folder. A patch stores the path relative to
/System/Synths/Samples/, so "OXIDE/Tex_GlassShimmer.wav" is that file whatever
engine loads the patch (REPORT.md, "Presets", shows why from the firmware
source). The firmware takes a sample's root note from its file name and
falls back to C-4 (MIDI 60); none of these names carries a note, so MIDI note
60 plays each sample as recorded. Measured fundamentals: C3 (131 Hz) for
Drone_*, Morph_*, Pad_AnalogStrings, Tex_GlassShimmer and Tex_TapeDustBed, C4
(262 Hz) for Basic_* and the other two pads; Tex_BowedMetal is inharmonic.
Presets on a C3 sample that are meant to be played as an instrument set
Pitch +12 so that the played note is the sounding note.

Per preset:
  name      file name without ".patch" (the firmware keeps 31 characters)
  family    one of FAMILIES
  sample    path relative to /System/Synths/Samples/
  about     one line for INSTALL.md and the audition index
  params    {parameter display name: value}; everything else stays at the
            engine's default
  sleep     False = the patch stores Voice Sleep Off. Required whenever a
            routed LFO is free-running (Retrig = Free run): the firmware
            does not call an idle voice at all while Voice Sleep is On, so
            such an LFO would stop during every rest. `sleep_why` says what
            the preset would lose.
  macros    six (name, bipolar, {parameter: change at full macro}). The
            change is in the parameter's own unit; make_patches.py converts
            it to the firmware's "amount" (a share of the parameter's range;
            a bipolar macro reaches half its amount at either end).
  play      the audition: tempo, length in seconds, and notes as
            (start s, length s, MIDI note, velocity 1-127)

Nobody has listened to these. They were designed from the engine's code and
tuned against measurements of the emulated ARM binary's output (level,
spectrum over time, what the modulation changes); see REPORT.md.
"""

import math

FAMILIES = [
    "Drones and pads",
    "Granular clouds and textures",
    "Rhythmic, tempo-synced",
    "Pitched, playable",
    "Glitch and stutter",
    "Evolving soundscapes",
]

# The samples of the CE SD-card content the presets may name.
CE_SAMPLE_FOLDER = "OXIDE"
CE_SAMPLES = [
    "Basic_Saw", "Basic_Sine", "Basic_SuperSaw", "Basic_Triangle",
    "Drone_SubFifth", "Drone_TapeBrass", "Morph_PluckToDrone",
    "Pad_AnalogStrings", "Pad_HarmoniumReed", "Pad_HollowChoir",
    "Tex_BowedMetal", "Tex_GlassShimmer", "Tex_TapeDustBed",
]

# Firmware limits (tracker-ce 24e7d401).
MAX_PATCH_NAME = 31     # core/source/mtStructs.h: char patchName[32]
MAX_MACRO_NAME = 20     # Patch.h: Metadata::Macro::kMaxDisplayNameLen
MAX_MACRO_MODIFIERS = 6  # Patch.proto: modifiers max_count = 6
USER_MACROS = 6

SINE, TRIANGLE, SAW, SQUARE, SAMPLE_HOLD, SMOOTH_RANDOM = range(6)
SHAPE_NAMES = ["Sine", "Triangle", "Saw", "Square", "S&H", "Smooth Rnd"]
OFF, POSITION, SIZE, TEXTURE, PITCH, DENSITY = range(6)
TARGET_NAMES = ["Off", "Position", "Size", "Texture", "Pitch", "Density"]
FORWARD, REVERSE, BOTH = range(3)

# src/mote_mod.h: kLfoDivisionNames, slowest first.
DIVISIONS = ["8 bars", "4 bars", "2 bars", "1 bar", "1/2.", "1/2", "1/4.", "1/2T", "1/4",
             "1/8.", "1/4T", "1/8", "1/16.", "1/8T", "1/16", "1/16T", "1/32"]
LFO_MIN_HZ, LFO_MAX_HZ = 0.02, 40.0


def division_rate(name):
    """The Rate value that selects tempo division `name` when Sync is on:
    the middle of that division's stretch of the knob (LfoDivisionIndex)."""
    index = DIVISIONS.index(name)
    return LFO_MIN_HZ * (LFO_MAX_HZ / LFO_MIN_HZ) ** (index / (len(DIVISIONS) - 1.0))


def division_of(rate):
    """LfoDivisionIndex() of src/mote_mod.h, as a name."""
    norm = math.log2(min(max(rate, LFO_MIN_HZ), LFO_MAX_HZ) / LFO_MIN_HZ) / math.log2(
        LFO_MAX_HZ / LFO_MIN_HZ)
    return DIVISIONS[min(len(DIVISIONS) - 1, max(0, int(norm * (len(DIVISIONS) - 1) + 0.5)))]


def lfo(number, shape, dest, depth, hz=None, sync=None, free=False):
    """One LFO. Give `hz` for a free rate or `sync` for a tempo division.
    free=True is Retrig = Free run."""
    assert (hz is None) != (sync is None)
    key = "LFO %d " % number
    return {
        key + "Rate": float(hz) if sync is None else division_rate(sync),
        key + "Shape": float(shape),
        key + "Sync": 0.0 if sync is None else 1.0,
        key + "Retrig": 0.0 if free else 1.0,
        key + "Dest": float(dest),
        key + "Depth": float(depth),
    }


def env(number, attack, decay, sustain, release, **depths):
    """One modulation envelope; depths by target name, e.g. Pitch=0.5."""
    key = "Env %d " % number
    out = {key + "Attack": attack, key + "Decay": decay, key + "Sustain": sustain,
           key + "Release": release}
    for target, depth in depths.items():
        assert target in TARGET_NAMES[1:], target
        out[key + target] = float(depth)
    return out


def merge(*parts):
    out = {}
    for part in parts:
        assert not set(out) & set(part), sorted(set(out) & set(part))
        out.update(part)
    return out


def oxide(name):
    assert name in CE_SAMPLES, name
    return "%s/%s.wav" % (CE_SAMPLE_FOLDER, name)


PRESETS = [
    # =====================================================================
    # Drones and pads
    # =====================================================================
    {
        "name": "Sub Cathedral",
        "family": "Drones and pads",
        "sample": oxide("Drone_SubFifth"),
        "about": "Dark, slow drone of long grains that crosses between the octave below "
                 "and the octave above every few seconds, like organ stops being drawn; "
                 "the grain shape breathes and it thickens while held.",
        "params": merge({
            "Position": 0.45, "Pos Random": 0.08, "Size": 1.1, "Density": 7.0, "Jitter": 0.6,
            "Texture": 0.7, "Stereo Spread": 0.75, "Cutoff": 2800.0, "Resonance": 0.12,
            "Key Track": 0.4, "Amp Attack": 1.6, "Amp Release": 4.5, "Volume": 0.65,
        }, lfo(1, SQUARE, PITCH, 0.5, hz=0.12, free=True),
           lfo(2, SINE, TEXTURE, 0.3, hz=0.17, free=True),
           env(1, 3.0, 2.0, 1.0, 3.0, Density=0.3)),
        "sleep": False,
        "sleep_why": "the octave change and the breathing run free, so the drone keeps "
                     "its slow cycle through rests; asleep, both would stand still for as "
                     "long as no note sounds.",
        "macros": [
            ("Stops", False, {"LFO 1 Rate": 0.6}),
            ("Breath", False, {"LFO 2 Depth": 0.4, "LFO 2 Rate": 0.5}),
            ("Dark", False, {"Cutoff": -2300.0, "Resonance": 0.2}),
            ("Thicken", False, {"Density": 16.0, "Size": 0.9}),
            ("Detune", False, {"Pitch Random": 0.012, "Stereo Spread": 0.25}),
            ("Slow Fade", False, {"Amp Attack": 3.0, "Amp Release": 3.0}),
        ],
        "play": {"seconds": 13.0, "notes": [(0.0, 8.5, 60, 100), (0.0, 8.5, 67, 90),
                                            (3.0, 5.5, 72, 90)]},
    },
    {
        "name": "Brass Horizon",
        "family": "Drones and pads",
        "sample": oxide("Drone_TapeBrass"),
        "about": "Warm filtered brass pad that swells: an envelope lengthens and thickens "
                 "the grains during the first seconds while a slow triangle walks through "
                 "the sample.",
        "params": merge({
            "Position": 0.35, "Pos Random": 0.12, "Size": 0.28, "Density": 9.0, "Jitter": 0.4,
            "Texture": 0.45, "Stereo Spread": 0.6, "Scan": 0.08, "Cutoff": 1900.0,
            "Resonance": 0.2, "Key Track": 0.5, "Amp Attack": 0.7, "Amp Decay": 2.0,
            "Amp Sustain": 0.85, "Amp Release": 2.8, "Volume": 0.9,
        }, lfo(1, TRIANGLE, POSITION, 0.25, hz=0.18),
           env(1, 3.0, 3.0, 0.7, 2.0, Texture=0.35, Size=0.25, Density=0.3)),
        "sleep": True,
        "macros": [
            ("Brightness", False, {"Cutoff": 6000.0, "Resonance": 0.15}),
            ("Swell", False, {"Env 1 Size": 0.3, "Env 1 Density": 0.25, "Env 1 Attack": 2.0}),
            ("Motion", False, {"LFO 1 Depth": 0.3, "Scan": 0.4}),
            ("Air", False, {"Stereo Spread": 0.4, "Pos Random": 0.4}),
            ("Grain", False, {"Size": -0.2, "Density": 30.0, "Texture": -0.3}),
            ("Slow Fade", False, {"Amp Attack": 2.5, "Amp Release": 3.0}),
        ],
        "play": {"seconds": 11.0, "notes": [(0.0, 7.0, 60, 100), (0.0, 7.0, 64, 90),
                                            (0.0, 7.0, 67, 90)]},
    },
    {
        "name": "Analog Tide",
        "family": "Drones and pads",
        "sample": oxide("Pad_AnalogStrings"),
        "about": "String pad that comes and goes like a tide: grain length swells and "
                 "shrinks on a slow sine while the read position wanders at random.",
        "params": merge({
            "Pitch": 12.0, "Position": 0.4, "Pos Random": 0.1, "Size": 0.3, "Density": 12.0,
            "Jitter": 0.5, "Texture": 0.7, "Stereo Spread": 0.8, "Scan": 0.12,
            "Cutoff": 5000.0, "Resonance": 0.1, "Key Track": 0.3, "Amp Attack": 1.2,
            "Amp Release": 3.2, "Volume": 0.9,
        }, lfo(1, SINE, SIZE, 0.4, hz=0.14, free=True),
           lfo(2, SMOOTH_RANDOM, POSITION, 0.3, hz=0.4, free=True)),
        "sleep": False,
        "sleep_why": "the tide (LFO 1) and the wander (LFO 2) run free, so a new note "
                     "joins the movement already under way instead of restarting it.",
        "macros": [
            ("Tide", False, {"LFO 1 Depth": 0.4, "LFO 1 Rate": 0.4}),
            ("Wander", False, {"LFO 2 Depth": 0.4, "Pos Random": 0.3}),
            ("Filter", False, {"Cutoff": -4200.0, "Resonance": 0.3}),
            ("Density", True, {"Density": 20.0, "Jitter": -0.4}),
            ("Octave Haze", False, {"Pitch Random": 0.03, "Stereo Spread": 0.2}),
            ("Slow Fade", False, {"Amp Attack": 3.0, "Amp Release": 3.0}),
        ],
        "play": {"seconds": 13.0, "notes": [(0.0, 9.0, 48, 100), (0.0, 9.0, 55, 90),
                                            (0.0, 9.0, 64, 90)]},
    },
    {
        "name": "Choir Vault",
        "family": "Drones and pads",
        "sample": oxide("Pad_HollowChoir"),
        "about": "Hollow choir with forward and reversed grains: an envelope carries the "
                 "read position deeper into the sample, a random LFO thins and fills it.",
        "params": merge({
            "Position": 0.2, "Pos Random": 0.2, "Size": 0.35, "Density": 14.0, "Jitter": 0.5,
            "Texture": 0.9, "Pitch Random": 0.004, "Stereo Spread": 0.9, "Direction": BOTH,
            "Cutoff": 4200.0, "Resonance": 0.25, "Key Track": 0.6, "Amp Attack": 1.4,
            "Amp Release": 3.5, "Volume": 0.9,
        }, lfo(1, SMOOTH_RANDOM, DENSITY, 0.45, hz=0.7, free=True),
           env(2, 4.0, 4.0, 0.5, 3.0, Position=0.45, Texture=-0.4)),
        "sleep": False,
        "sleep_why": "the random LFO on Density runs free so the thinning never lines up "
                     "with the notes; asleep, it would freeze during every rest.",
        "macros": [
            ("Vault", False, {"Env 2 Position": 0.4, "Env 2 Attack": 2.0}),
            ("Flutter", False, {"LFO 1 Depth": 0.4, "LFO 1 Rate": 3.0}),
            ("Filter", False, {"Cutoff": -3400.0, "Resonance": 0.3}),
            ("Voices", False, {"Density": 30.0, "Pitch Random": 0.01}),
            ("Blur", False, {"Pos Random": 0.6, "Size": 0.6}),
            ("Slow Fade", False, {"Amp Attack": 3.0, "Amp Release": 3.0}),
        ],
        "play": {"seconds": 13.0, "notes": [(0.0, 9.0, 53, 100), (0.0, 9.0, 60, 90),
                                            (0.0, 9.0, 65, 90)]},
    },
    # =====================================================================
    # Granular clouds and textures
    # =====================================================================
    {
        "name": "Glass Rain",
        "family": "Granular clouds and textures",
        "sample": oxide("Tex_GlassShimmer"),
        "about": "Short glass grains scattered over the whole sample, flipping between two "
                 "octaves, with gusts of density at random.",
        "params": merge({
            "Pitch": 12.0, "Position": 0.5, "Pos Random": 1.0, "Size": 0.045,
            "Size Random": 0.5, "Density": 30.0, "Jitter": 1.0, "Texture": 0.3,
            "Stereo Spread": 1.0, "Amp Attack": 0.01, "Amp Release": 1.5, "Volume": 1.0,
        }, lfo(1, SQUARE, PITCH, 0.5, hz=3.3),
           lfo(2, SAMPLE_HOLD, DENSITY, 0.45, hz=2.0)),
        "sleep": True,
        "macros": [
            ("One Octave", False, {"LFO 1 Depth": -0.5}),
            ("Gusts", False, {"LFO 2 Depth": 0.4, "LFO 2 Rate": 4.0}),
            ("Downpour", False, {"Density": 60.0, "Size": 0.05}),
            ("Filter", False, {"Cutoff": -12000.0, "Resonance": 0.3}),
            ("Scatter", False, {"Pitch Random": 0.2, "Size Random": 0.4}),
            ("Tail", True, {"Amp Release": 3.0, "Amp Attack": 0.4}),
        ],
        "play": {"seconds": 9.0, "notes": [(0.0, 3.0, 60, 100), (3.0, 3.0, 67, 100),
                                           (3.0, 3.0, 72, 90)]},
    },
    {
        "name": "Dust Swarm",
        "family": "Granular clouds and textures",
        "sample": oxide("Tex_TapeDustBed"),
        "about": "A swarm of very short noisy grains whose density surges and collapses at "
                 "random while the grain length slowly opens and closes.",
        "params": merge({
            "Position": 0.5, "Pos Random": 0.8, "Size": 0.012, "Size Random": 0.6,
            "Density": 60.0, "Jitter": 1.0, "Texture": 0.1, "Stereo Spread": 1.0,
            "Direction": BOTH, "Cutoff": 9000.0, "Resonance": 0.35, "Key Track": 0.2,
            "Amp Attack": 0.15, "Amp Release": 1.0, "Volume": 0.6,
        }, lfo(1, SMOOTH_RANDOM, DENSITY, 0.7, hz=0.4, free=True),
           lfo(2, SINE, SIZE, 0.4, hz=0.27, free=True)),
        "sleep": False,
        "sleep_why": "both LFOs run free: the swarm should already be moving when a note "
                     "starts, not begin from the same point every time.",
        "macros": [
            ("Surge", False, {"LFO 1 Depth": 0.4, "LFO 1 Rate": 4.0}),
            ("Grain Length", False, {"Size": 0.08, "LFO 2 Depth": 0.3}),
            ("Filter", False, {"Cutoff": -7500.0, "Resonance": 0.3}),
            ("Swarm", True, {"Density": 59.0}),
            ("Pitch Dust", False, {"Pitch Random": 0.3, "Pitch": 12.0}),
            ("Tail", False, {"Amp Release": 4.0, "Amp Attack": 1.0}),
        ],
        "play": {"seconds": 9.0, "notes": [(0.0, 6.0, 60, 100), (2.0, 4.0, 72, 90)]},
    },
    {
        "name": "Metal Filings",
        "family": "Granular clouds and textures",
        "sample": oxide("Tex_BowedMetal"),
        "about": "Bowed-metal fragments, forward and reversed: each note starts as a dense, "
                 "high burst that settles, then keeps jumping to new places in the sample.",
        "params": merge({
            "Position": 0.4, "Pos Random": 0.15, "Size": 0.07, "Size Random": 0.3,
            "Density": 24.0, "Jitter": 0.6, "Texture": 0.45, "Pitch Random": 0.02,
            "Stereo Spread": 0.9, "Direction": BOTH, "Amp Attack": 0.01, "Amp Release": 1.4,
            "Volume": 1.8,
        }, lfo(1, SAMPLE_HOLD, POSITION, 0.4, hz=1.5),
           env(1, 0.003, 1.2, 0.0, 0.5, Density=0.5, Pitch=0.5)),
        "sleep": True,
        "macros": [
            ("Burst", False, {"Env 1 Density": 0.4, "Env 1 Pitch": 0.25, "Env 1 Decay": 1.5}),
            ("Jump", False, {"LFO 1 Depth": 0.5, "LFO 1 Rate": 6.0}),
            ("Filter", False, {"Cutoff": -13000.0, "Resonance": 0.4}),
            ("Shards", False, {"Size": -0.05, "Density": 40.0}),
            ("Detune", False, {"Pitch Random": 0.2, "Stereo Spread": 0.1}),
            ("Tail", True, {"Amp Release": 3.0, "Amp Attack": 0.3}),
        ],
        "play": {"seconds": 9.0, "notes": [(0.0, 2.5, 60, 100), (2.5, 2.5, 55, 100),
                                           (5.0, 2.5, 63, 100)]},
    },
    # =====================================================================
    # Rhythmic, tempo-synced
    # =====================================================================
    {
        "name": "Pulse Reed",
        "family": "Rhythmic, tempo-synced",
        "sample": oxide("Pad_HarmoniumReed"),
        "about": "Harmonium that pumps in eighth notes: a falling saw bursts the grain "
                 "density on every eighth, and a one-bar triangle moves through the reed.",
        "params": merge({
            "Position": 0.35, "Pos Random": 0.05, "Size": 0.1, "Density": 14.0, "Jitter": 0.0,
            "Texture": 0.35, "Stereo Spread": 0.5, "Cutoff": 3500.0, "Resonance": 0.3,
            "Key Track": 0.5, "Amp Attack": 0.005, "Amp Release": 0.25, "Volume": 1.0,
        }, lfo(1, SAW, DENSITY, -0.5, sync="1/8"),
           lfo(2, TRIANGLE, POSITION, 0.3, sync="1 bar")),
        "sleep": True,
        "macros": [
            ("Pump", False, {"LFO 1 Depth": -0.4, "Density": 10.0}),
            ("Rate", False, {"LFO 1 Rate": 4.0}),
            ("Filter", False, {"Cutoff": -2800.0, "Resonance": 0.4}),
            ("Sweep", False, {"LFO 2 Depth": 0.4, "Pos Random": 0.2}),
            ("Grain", True, {"Size": 0.15, "Texture": 0.5}),
            ("Tail", False, {"Amp Release": 2.0, "Stereo Spread": 0.4}),
        ],
        "play": {"seconds": 9.0, "notes": [(0.0, 4.0, 60, 100), (0.0, 4.0, 64, 90),
                                           (4.0, 3.5, 57, 100), (4.0, 3.5, 65, 90)]},
    },
    {
        "name": "Gated Supersaw",
        "family": "Rhythmic, tempo-synced",
        "sample": oxide("Basic_SuperSaw"),
        "about": "Supersaw chopped into sixteenths by a square LFO on Density, while a "
                 "two-bar saw sweeps the grains from hard-edged to smooth.",
        "params": merge({
            "Position": 0.2, "Pos Random": 0.3, "Size": 0.05, "Density": 40.0, "Jitter": 0.1,
            "Texture": 0.5, "Stereo Spread": 0.7, "Cutoff": 2400.0, "Resonance": 0.45,
            "Key Track": 0.7, "Amp Attack": 0.003, "Amp Release": 0.2, "Volume": 1.0,
        }, lfo(1, SQUARE, DENSITY, 0.6, sync="1/16"),
           lfo(2, SAW, TEXTURE, 0.45, sync="2 bars")),
        "sleep": True,
        "macros": [
            ("Open Gate", False, {"LFO 1 Depth": -0.6, "Density": 60.0}),
            ("Gate Rate", True, {"LFO 1 Rate": 8.0}),
            ("Filter", False, {"Cutoff": 6000.0, "Resonance": -0.3}),
            ("Smooth", False, {"Texture": 0.4, "Size": 0.05}),
            ("Unison", False, {"Pitch Random": 0.012, "Stereo Spread": 0.3}),
            ("Tail", False, {"Amp Release": 1.5, "Size": 0.1}),
        ],
        "play": {"seconds": 9.0, "notes": [(0.0, 4.0, 48, 100), (0.0, 4.0, 60, 90),
                                           (0.0, 4.0, 67, 90), (4.0, 3.5, 46, 100),
                                           (4.0, 3.5, 58, 90), (4.0, 3.5, 65, 90)]},
    },
    {
        "name": "Octave Stepper",
        "family": "Rhythmic, tempo-synced",
        "sample": oxide("Drone_TapeBrass"),
        "about": "Brass that alternates between the played note and the octave above on "
                 "every eighth, picking a new place in the sample each quarter.",
        "params": merge({
            # The sample sounds C3 on MIDI 60. Pitch +18 with a square of
            # +/-6 semitones gives +12 and +24: the played note and its octave.
            "Pitch": 18.0, "Position": 0.3, "Pos Random": 0.02, "Size": 0.1, "Density": 24.0,
            "Jitter": 0.0, "Texture": 0.3, "Stereo Spread": 0.4, "Cutoff": 5000.0,
            "Resonance": 0.2, "Key Track": 0.5, "Amp Attack": 0.003, "Amp Release": 0.3,
            "Volume": 1.0,
        }, lfo(1, SQUARE, PITCH, -0.25, sync="1/4"),
           lfo(2, SAMPLE_HOLD, POSITION, 0.3, sync="1/4")),
        "sleep": True,
        "macros": [
            ("Step Rate", False, {"LFO 1 Rate": 3.0}),
            ("Timbre Jump", False, {"LFO 2 Depth": 0.5, "LFO 2 Rate": 6.0}),
            ("Filter", False, {"Cutoff": -4200.0, "Resonance": 0.4}),
            ("Staccato", False, {"Size": -0.07, "Texture": -0.3}),
            ("Wide", False, {"Stereo Spread": 0.6, "Pos Random": 0.2}),
            ("Tail", False, {"Amp Release": 2.0, "Size": 0.2}),
        ],
        "play": {"seconds": 9.0, "notes": [(0.0, 4.0, 48, 100), (4.0, 3.5, 51, 100),
                                           (4.0, 3.5, 55, 90)]},
    },
    # =====================================================================
    # Pitched, playable
    # =====================================================================
    {
        "name": "Sine Bell",
        "family": "Pitched, playable",
        "sample": oxide("Basic_Sine"),
        "about": "Bell from a sine wave: long decaying grains an octave above and below the "
                 "played note, with a dense strike at the start of each note.",
        "params": merge({
            "Size": 0.35, "Density": 14.0, "Jitter": 0.3, "Texture": 0.3,
            "Stereo Spread": 0.6, "Amp Attack": 0.003, "Amp Decay": 2.4, "Amp Sustain": 0.0,
            "Amp Release": 1.6, "Volume": 1.6,
        }, lfo(1, SQUARE, PITCH, 0.5, hz=7.0),
           env(1, 0.003, 0.12, 0.0, 0.12, Density=0.4, Size=-0.25)),
        "sleep": True,
        "macros": [
            ("Strike", False, {"Env 1 Density": 0.4, "Env 1 Decay": 0.4}),
            ("Partials", False, {"LFO 1 Depth": 0.2917, "LFO 1 Rate": 10.0}),
            ("Decay", True, {"Amp Decay": 3.0, "Amp Release": 2.0}),
            ("Filter", False, {"Cutoff": -13000.0, "Key Track": 1.0}),
            ("Detune", False, {"Pitch Random": 0.01, "Stereo Spread": 0.4}),
            ("Grain", False, {"Size": -0.3, "Texture": -0.3}),
        ],
        "play": {"seconds": 7.5, "notes": [(0.0, 0.6, 72, 110), (0.75, 0.6, 76, 95),
                                           (1.5, 0.6, 79, 100), (2.25, 0.6, 84, 105),
                                           (3.5, 2.5, 60, 110), (3.5, 2.5, 67, 95)]},
    },
    {
        "name": "Triangle Keys",
        "family": "Pitched, playable",
        "sample": oxide("Basic_Triangle"),
        "about": "Mellow keys from a triangle wave: a grainy, bright onset that smooths out "
                 "within a quarter of a second, and a light vibrato.",
        "params": merge({
            "Size": 0.22, "Density": 22.0, "Jitter": 0.15, "Texture": 0.75,
            "Stereo Spread": 0.35, "Cutoff": 6000.0, "Resonance": 0.1, "Key Track": 1.0,
            "Amp Attack": 0.003, "Amp Decay": 1.6, "Amp Sustain": 0.3, "Amp Release": 0.5,
            "Volume": 1.0,
        }, lfo(1, SINE, PITCH, 0.02, hz=5.2),
           env(1, 0.003, 0.25, 0.0, 0.25, Size=-0.45, Density=0.35, Texture=-0.6)),
        "sleep": True,
        "macros": [
            ("Tine", False, {"Env 1 Texture": -0.4, "Env 1 Density": 0.3, "Env 1 Decay": 0.5}),
            ("Vibrato", False, {"LFO 1 Depth": 0.04, "LFO 1 Rate": 2.0}),
            ("Filter", False, {"Cutoff": -5000.0, "Resonance": 0.3}),
            ("Sustain", True, {"Amp Sustain": 0.6, "Amp Decay": 2.0}),
            ("Chorus", False, {"Pitch Random": 0.006, "Stereo Spread": 0.6}),
            ("Release", False, {"Amp Release": 3.0}),
        ],
        "play": {"seconds": 7.5, "notes": [(0.0, 0.5, 60, 100), (0.5, 0.5, 64, 90),
                                           (1.0, 0.5, 67, 95), (1.5, 0.5, 72, 100),
                                           (2.0, 0.5, 67, 90), (2.5, 0.5, 64, 90),
                                           (3.25, 3.0, 48, 100), (3.25, 3.0, 60, 95),
                                           (3.25, 3.0, 64, 90)]},
    },
    {
        "name": "Saw Pluck",
        "family": "Pitched, playable",
        "sample": oxide("Basic_Saw"),
        "about": "Short filtered saw pluck: hard-edged, dense grains at the pick that turn "
                 "soft and sparse as the note dies away.",
        "params": merge({
            "Size": 0.08, "Density": 12.0, "Jitter": 0.05, "Texture": 0.7,
            "Stereo Spread": 0.4, "Cutoff": 1800.0, "Resonance": 0.4, "Key Track": 1.0,
            "Amp Attack": 0.003, "Amp Decay": 0.6, "Amp Sustain": 0.0, "Amp Release": 0.35,
            "Volume": 1.0,
        }, env(1, 0.003, 0.22, 0.0, 0.2, Density=0.5, Texture=-0.65),
           env(2, 0.003, 0.05, 0.0, 0.05, Pitch=0.5)),
        "sleep": True,
        "macros": [
            ("Pick", False, {"Env 1 Density": 0.4, "Env 1 Decay": 0.5}),
            ("Chirp", False, {"Env 2 Decay": 0.3, "Env 2 Pitch": 0.5}),
            ("Filter", False, {"Cutoff": 6000.0, "Resonance": -0.2}),
            ("Length", True, {"Amp Decay": 1.0, "Amp Release": 0.6}),
            ("Body", False, {"Size": 0.2, "Density": 20.0}),
            ("Wide", False, {"Stereo Spread": 0.6, "Pitch Random": 0.004}),
        ],
        "play": {"seconds": 6.5, "notes": [(0.0, 0.2, 48, 110), (0.25, 0.2, 60, 95),
                                           (0.5, 0.2, 55, 100), (0.75, 0.2, 63, 95),
                                           (1.0, 0.2, 48, 110), (1.25, 0.2, 60, 95),
                                           (1.5, 0.2, 58, 100), (1.75, 0.2, 67, 95),
                                           (2.5, 1.5, 36, 110), (2.5, 1.5, 60, 100),
                                           (4.5, 1.5, 43, 110), (4.5, 1.5, 62, 100)]},
    },
    {
        "name": "Pluck To Drone",
        "family": "Pitched, playable",
        "sample": oxide("Morph_PluckToDrone"),
        "about": "The sample's own pluck, then its drone: while a note is held, a slow "
                 "envelope carries the read position from the pluck into the drone within "
                 "a few seconds.",
        "params": merge({
            "Pitch": 12.0, "Position": 0.0, "Pos Random": 0.01, "Size": 0.14,
            "Density": 20.0, "Jitter": 0.2, "Texture": 0.66, "Stereo Spread": 0.5,
            "Amp Attack": 0.003, "Amp Release": 1.8, "Volume": 0.8,
        }, env(1, 5.0, 1.0, 1.0, 2.0, Position=0.92),
           env(2, 0.003, 0.4, 0.0, 0.3, Density=0.35, Texture=-0.4)),
        "sleep": True,
        "macros": [
            ("Morph Time", True, {"Env 1 Attack": 2.0}),
            ("Morph Depth", False, {"Env 1 Position": -0.6}),
            ("Pluck", False, {"Env 2 Density": 0.4, "Env 2 Decay": 0.6}),
            ("Filter", False, {"Cutoff": -13500.0, "Resonance": 0.3, "Key Track": 0.8}),
            ("Smear", False, {"Pos Random": 0.2, "Size": 0.4}),
            ("Release", True, {"Amp Release": 3.0}),
        ],
        "play": {"seconds": 12.0, "notes": [(0.0, 0.5, 60, 100), (0.6, 0.5, 67, 100),
                                            (1.5, 7.5, 55, 100), (1.5, 7.5, 62, 90)]},
    },
    # =====================================================================
    # Glitch and stutter
    # =====================================================================
    {
        "name": "Broken Tape",
        "family": "Glitch and stutter",
        "sample": oxide("Pad_AnalogStrings"),
        "about": "A string tape that will not stay put: hard-cut grains, forward and "
                 "backward, jump to a random place seven times a second under a wow of "
                 "almost two semitones.",
        "params": merge({
            "Pitch": 12.0, "Position": 0.4, "Pos Random": 0.02, "Size": 0.16, "Density": 12.0, "Jitter": 0.0,
            "Texture": 0.05, "Stereo Spread": 0.3, "Scan": 0.5, "Direction": BOTH,
            "Amp Attack": 0.005, "Amp Release": 0.4, "Volume": 0.7,
        }, lfo(1, SAMPLE_HOLD, POSITION, 0.5, hz=7.0),
           lfo(2, SMOOTH_RANDOM, PITCH, 0.08, hz=1.3)),
        "sleep": True,
        "macros": [
            ("Jump Rate", False, {"LFO 1 Rate": 12.0}),
            ("Wow", False, {"LFO 2 Depth": 0.2, "LFO 2 Rate": 3.0}),
            ("Filter", False, {"Cutoff": -13000.0, "Resonance": 0.5}),
            ("Chop", False, {"Size": -0.13, "Density": 20.0}),
            ("Tape Speed", True, {"Scan": 1.5}),
            ("Tail", False, {"Amp Release": 2.0, "Stereo Spread": 0.6}),
        ],
        "play": {"seconds": 8.0, "notes": [(0.0, 3.0, 60, 100), (3.0, 3.0, 55, 100),
                                           (4.5, 1.5, 67, 90)]},
    },
    {
        "name": "Bit Stutter",
        "family": "Glitch and stutter",
        "sample": oxide("Morph_PluckToDrone"),
        "about": "Buzzing stutter locked to the tempo: 30 ms slices repeat 32 times a "
                 "second, the slice moves every eighth, and its length changes every "
                 "sixteenth.",
        "params": merge({
            "Pitch": 12.0, "Position": 0.3, "Pos Random": 0.0, "Size": 0.03, "Density": 32.0,
            "Jitter": 0.0, "Texture": 0.0, "Stereo Spread": 0.2, "Amp Attack": 0.003,
            "Amp Release": 0.15, "Volume": 1.2,
        }, lfo(1, SAMPLE_HOLD, POSITION, 0.45, sync="1/8"),
           lfo(2, SAMPLE_HOLD, SIZE, 0.35, sync="1/16"),
           env(1, 0.003, 0.12, 0.0, 0.1, Pitch=0.25)),
        "sleep": True,
        "macros": [
            ("Slice Jump", False, {"LFO 1 Depth": 0.5, "LFO 1 Rate": 4.0}),
            ("Length Jump", False, {"LFO 2 Depth": 0.5, "LFO 2 Rate": 8.0}),
            ("Buzz", True, {"Density": 60.0}),
            ("Filter", False, {"Cutoff": -13500.0, "Resonance": 0.6}),
            ("Blip", False, {"Env 1 Pitch": 0.5, "Env 1 Decay": 0.3}),
            ("Smear", False, {"Texture": 0.7, "Jitter": 0.8, "Stereo Spread": 0.6}),
        ],
        "play": {"seconds": 8.0, "notes": [(0.0, 2.0, 60, 100), (2.0, 2.0, 63, 100),
                                           (4.0, 3.0, 55, 100)]},
    },
    {
        "name": "Skip Disc",
        "family": "Glitch and stutter",
        "sample": oxide("Pad_HollowChoir"),
        "about": "A skipping disc: an eighth-note saw replays the same short stretch of the "
                 "choir over and over, and every half note the laser lands somewhere else.",
        "params": merge({
            "Position": 0.3, "Pos Random": 0.0, "Size": 0.09, "Density": 22.0, "Jitter": 0.0,
            "Texture": 0.5, "Stereo Spread": 0.4, "Amp Attack": 0.003, "Amp Release": 0.3,
            "Volume": 1.3,
        }, lfo(1, SAW, POSITION, 0.05, sync="1/8"),
           lfo(2, SAMPLE_HOLD, POSITION, 0.3, sync="1/2"),
           env(1, 0.003, 0.1, 0.0, 0.1, Density=0.3)),
        "sleep": True,
        "macros": [
            ("Skip Length", False, {"LFO 1 Depth": 0.15}),
            ("Skip Rate", True, {"LFO 1 Rate": 6.0}),
            ("Seek", False, {"LFO 2 Depth": 0.5, "LFO 2 Rate": 3.0}),
            ("Filter", False, {"Cutoff": -13000.0, "Resonance": 0.4}),
            ("Scratch", False, {"Size": -0.06, "Texture": -0.5, "Pitch Random": 0.02}),
            ("Tail", False, {"Amp Release": 2.0, "Stereo Spread": 0.5}),
        ],
        "play": {"seconds": 9.0, "notes": [(0.0, 4.0, 60, 100), (4.0, 3.5, 57, 100),
                                           (4.0, 3.5, 64, 90)]},
    },
    # =====================================================================
    # Evolving soundscapes
    # =====================================================================
    {
        "name": "Slow Bloom",
        "family": "Evolving soundscapes",
        "sample": oxide("Pad_AnalogStrings"),
        "about": "Starts as a few separate dots of string and blooms into a full pad within "
                 "a few seconds; a second envelope moves through the sample and a four-bar "
                 "LFO keeps the grain length turning.",
        "params": merge({
            "Pitch": 12.0, "Position": 0.1, "Pos Random": 0.05, "Size": 0.06, "Density": 4.0,
            "Jitter": 0.7, "Texture": 0.3, "Stereo Spread": 0.9, "Amp Attack": 0.05,
            "Amp Release": 4.0, "Volume": 0.9,
        }, lfo(1, SINE, SIZE, 0.2, sync="4 bars", free=True),
           env(1, 5.0, 5.0, 0.7, 3.0, Density=0.4, Size=0.25, Texture=0.3),
           env(2, 6.0, 6.0, 1.0, 3.0, Position=0.6)),
        "sleep": False,
        "sleep_why": "the four-bar LFO runs free so that it follows the song, not the "
                     "note; asleep, it would lose its place in every rest.",
        "macros": [
            ("Bloom Time", True, {"Env 1 Attack": 2.0, "Env 2 Attack": 2.0}),
            ("Bloom Depth", False, {"Env 1 Density": 0.3, "Env 1 Size": 0.3}),
            ("Travel", False, {"Env 2 Position": -0.9}),
            ("Filter", False, {"Cutoff": -13000.0, "Resonance": 0.3}),
            ("Turn", False, {"LFO 1 Depth": 0.4, "LFO 1 Rate": 1.0}),
            ("Haze", False, {"Pitch Random": 0.02, "Pos Random": 0.4}),
        ],
        "play": {"seconds": 14.0, "notes": [(0.0, 10.0, 48, 100), (0.0, 10.0, 55, 90),
                                            (0.0, 10.0, 62, 90)]},
    },
    {
        "name": "Metal Weather",
        "family": "Evolving soundscapes",
        "sample": oxide("Tex_BowedMetal"),
        "about": "Bowed metal that changes like weather: a random LFO moves it between a "
                 "few drops and a storm of grains, a very slow triangle crosses the sample, "
                 "and the grains lengthen while a note is held.",
        "params": merge({
            "Position": 0.5, "Pos Random": 0.3, "Size": 0.12, "Density": 10.0, "Jitter": 0.9,
            "Texture": 0.8, "Pitch Random": 0.01, "Stereo Spread": 1.0, "Direction": BOTH,
            "Cutoff": 7000.0, "Resonance": 0.3, "Amp Attack": 0.8, "Amp Release": 4.0,
            "Volume": 1.0,
        }, lfo(1, SMOOTH_RANDOM, DENSITY, 0.55, hz=0.5, free=True),
           lfo(2, TRIANGLE, POSITION, 0.45, hz=0.04, free=True),
           env(1, 4.0, 4.0, 0.6, 3.0, Size=0.4)),
        "sleep": False,
        "sleep_why": "the 25-second position sweep and the random density LFO run free; "
                     "asleep, the weather would stand still between notes.",
        "macros": [
            ("Storm", False, {"LFO 1 Depth": 0.4, "Density": 30.0}),
            ("Wind Speed", False, {"LFO 1 Rate": 3.0, "LFO 2 Rate": 0.5}),
            ("Filter", False, {"Cutoff": -6000.0, "Resonance": 0.4}),
            ("Drift", False, {"LFO 2 Depth": 0.5, "Pos Random": 0.5}),
            ("Rust", False, {"Pitch Random": 0.15, "Texture": -0.6}),
            ("Slow Fade", False, {"Amp Attack": 3.0, "Amp Release": 4.0}),
        ],
        "play": {"seconds": 14.0, "notes": [(0.0, 10.0, 60, 100), (0.0, 10.0, 53, 90)]},
    },
    {
        "name": "Rising Glass",
        "family": "Evolving soundscapes",
        "sample": oxide("Tex_GlassShimmer"),
        "about": "A cloud of glass that climbs: each new grain is pitched a little higher "
                 "than the last until, after about six seconds, the cloud sits an octave "
                 "up; it grows denser and smoother on the way.",
        "params": merge({
            "Position": 0.3, "Pos Random": 0.4, "Size": 0.2, "Density": 9.0, "Jitter": 0.6,
            "Texture": 0.66, "Stereo Spread": 0.8, "Amp Attack": 0.4, "Amp Release": 3.0,
            "Volume": 1.0,
        }, lfo(1, SINE, POSITION, 0.2, hz=0.25),
           env(1, 6.0, 6.0, 1.0, 4.0, Pitch=0.5, Density=0.3),
           env(2, 0.01, 3.0, 0.0, 2.0, Texture=-0.5)),
        "sleep": True,
        "macros": [
            ("Climb", True, {"Env 1 Pitch": 0.5}),
            ("Climb Time", False, {"Env 1 Attack": -5.0}),
            ("Filter", False, {"Cutoff": -13000.0, "Resonance": 0.3}),
            ("Crowd", False, {"Density": 30.0, "Env 1 Density": 0.3}),
            ("Shimmer", False, {"Pitch Random": 0.03, "LFO 1 Depth": 0.3}),
            ("Slow Fade", False, {"Amp Attack": 3.0, "Amp Release": 4.0}),
        ],
        "play": {"seconds": 13.0, "notes": [(0.0, 9.0, 60, 100), (0.0, 9.0, 67, 90)]},
    },
]

DEFAULT_TEMPO = 120.0


def by_name():
    return {p["name"]: p for p in PRESETS}


def routing(preset):
    """Human-readable modulation routing of a preset, one string per source."""
    v = preset["params"]
    lines = []
    for n in (1, 2):
        key = "LFO %d " % n
        dest = int(v.get(key + "Dest", 0))
        depth = v.get(key + "Depth", 0.0)
        if dest == OFF or depth == 0.0:
            continue
        rate = v.get(key + "Rate", 1.0)
        speed = division_of(rate) if v.get(key + "Sync", 0.0) else "%.3g Hz" % rate
        amount = ("%+.1f st" % (depth * 24.0)) if dest == PITCH else ("%+d %%" % round(depth * 100))
        lines.append("LFO %d %s %s, %s -> %s %s"
                     % (n, SHAPE_NAMES[int(v.get(key + "Shape", 0))], speed,
                        "free run" if v.get(key + "Retrig", 1.0) == 0.0 else "on note",
                        TARGET_NAMES[dest], amount))
    for n in (1, 2):
        key = "Env %d " % n
        parts = []
        for target in TARGET_NAMES[1:]:
            depth = v.get(key + target, 0.0)
            if depth:
                parts.append("%s %s" % (target, ("%+.1f st" % (depth * 24.0)) if target == "Pitch"
                                        else ("%+d %%" % round(depth * 100))))
        if parts:
            lines.append("Env %d (A %.3g s, D %.3g s, S %d %%) -> %s"
                         % (n, v.get(key + "Attack", 0.01), v.get(key + "Decay", 0.5),
                            round(100 * v.get(key + "Sustain", 0.0)), ", ".join(parts)))
    return lines


def install_table():
    """The preset list of INSTALL.md (check_patches.py requires INSTALL.md to
    contain exactly these lines)."""
    lines = []
    for family in FAMILIES:
        lines.append("")
        lines.append("**%s**" % family)
        lines.append("")
        lines.append("| Preset | Sample | What it is |")
        lines.append("| :--- | :--- | :--- |")
        for p in PRESETS:
            if p["family"] == family:
                lines.append("| `%s` | %s | %s |"
                             % (p["name"], p["sample"].split("/")[1][:-4], p["about"]))
    return lines[1:]


if __name__ == "__main__":
    print("\n".join(install_table()))
