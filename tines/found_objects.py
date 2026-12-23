"""Found Objects, TINES 25–32. Dry patches for the Human performance engine.

As in sounds.py: name, playing cue, base settings, velocity, pressure.
"""

SOUNDS = [
    # A short rim click over a much simpler hollow body. No pitch wobble.
    ("25 Milk Bottles", "Tap D5, A4 and F5. Press harder for the glass rim.",
     {"Hardness": .54, "Dynamics": .25, "Key knock": .026, "Key return": .01,
      "Bell": .21, "Tines": .12, "Tone bar": .06, "Beat": .04,
      "Decay": .08, "Release": .46, "Damper grip": .62, "Treble": .33,
      "Proximity": .23, "Offset": .52, "Drive": .25,
      "Env 1 Decay": .088, "Env 1 > Bell": .67, "Env 1 > Tines": .53,
      "Env 1 > Treble": .62, "Env 1 > Offset": -.22,
      "Env 2 Shape": 1, "Env 2 Attack": 0, "Env 2 Decay": .24,
      "Env 2 > Proximity": .16},
     {"Hardness": .23, "Bell": .15}, {"Tines": .55, "Treble": .32}),

    # A valve rattles against the body. Two clocks, neither moves the root.
    ("26 Radiator", "Hold a low D for two beats. Pressure tightens the rattle.",
     {"Hardness": .78, "Dynamics": .46, "Key knock": .46, "Key return": .32, "Bell": .60,
      "Tines": .96, "Tone bar": .94, "Beat": .99, "Decay": .45, "Release": .49,
      "Damper grip": .35, "Proximity": .60, "Offset": .37, "Drive": .37,
      "Treble": .39, "Env 1 Decay": .18, "Env 1 > Proximity": .35,
      "Env 1 > Treble": .51, "Env 1 > Drive": .38,
      "LFO 1 Wave": 5, "LFO 1 Rate": .96, "LFO 1 > Offset": .35,
      "LFO 1 > Treble": .24, "LFO 2 Wave": 4, "LFO 2 Rate": .82,
      "LFO 2 > Level": -.052, "LFO 2 > Proximity": .19},
     {"Drive": .28, "Key knock": .39}, {"Offset": .31, "Treble": .42}),

    # One over-stretched wire, a flat rebound, then the open pitch.
    ("27 Fence Wire", "Pluck A2, leave space for the rebound, then play an octave up.",
     {"Hardness": .67, "Key knock": .13, "Key return": .025, "Bell": .28,
      "Tines": .61, "Tone bar": .14, "Beat": .17, "Decay": .34, "Release": .33,
      "Proximity": .38, "Offset": .62, "Drive": .24, "Treble": .50,
      "Pitch range": 2, "Env 1 Decay": .147, "Env 1 > Pitch": .31,
      "Env 1 > Proximity": .51, "Env 1 > Offset": -.47, "Env 1 > Tines": .31,
      "Env 2 Shape": 1, "Env 2 Attack": .141, "Env 2 Decay": .214,
      "Env 2 > Pitch": -.083, "Env 2 > Treble": .43, "Env 2 > Drive": .36},
     {"Proximity": .18, "Hardness": .24}, {"Offset": -.39, "Drive": .32}),

    # Keep the high mode alive after the tip has gone; let the bar beat underneath.
    ("28 Copper Pipe", "Strike D3 and A3 together. Let the high ring die away on its own.",
     {"Hardness": .74, "Dynamics": .67, "Key knock": .018, "Key return": .015,
      "Bell": .75, "Tines": .97, "Tone bar": .98, "Beat": .93,
      "Decay": .90, "Release": .83, "Damper grip": .13, "Proximity": .24,
      "Offset": .49, "Drive": .15, "Treble": .68, "Env 1 Decay": .142,
      "Env 1 > Offset": -.27, "Env 1 > Treble": .31, "Env 1 > Proximity": .23,
      "Env 2 Shape": 1, "Env 2 Attack": .30, "Env 2 Decay": .62,
      "Env 2 > Bell": -.56, "Env 2 > Offset": .23},
     {"Hardness": .23, "Bell": .22}, {"Proximity": .36, "Treble": .26}),

    # Two impacts in a single strike. The second one lands higher, then chokes.
    ("29 Cutlery", "Scatter short notes around C5. Try two keys a semitone apart.",
     {"Hardness": .83, "Dynamics": .20, "Key knock": .52, "Key return": .09,
      "Bell": .79, "Tines": .91, "Tone bar": .02, "Beat": .12, "Decay": .05,
      "Release": .06, "Damper grip": .96, "Treble": .79, "Drive": .50,
      "Proximity": .32, "Offset": .43, "Pitch range": 3,
      "Env 1 Decay": .064, "Env 1 > Pitch": .28, "Env 1 > Offset": .49,
      "Env 1 > Proximity": .55, "Env 2 Shape": 1, "Env 2 Attack": .102,
      "Env 2 Decay": .093, "Env 2 > Pitch": .47, "Env 2 > Drive": .19,
      "Env 2 > Offset": .38, "LFO 1 Wave": 5, "LFO 1 Rate": 1,
      "LFO 1 > Pitch": .14, "LFO 1 > Tines": .25},
     {"Hardness": .16, "Key knock": .40}, {"Release": .28, "Proximity": .35}),

    # A lid that buckles inwards and stays there until the key is released.
    ("30 Oil Can", "Alternate taps and held notes on D3. Let go to pop the lid back out.",
     {"Hardness": .47, "Key knock": .64, "Key return": .72, "Dynamics": .51,
      "Tone bar": .09, "Beat": .24, "Bell": .44, "Tines": .26, "Decay": .10,
      "Release": .46, "Damper grip": .50, "Treble": .29, "Proximity": .50,
      "Offset": .73, "Drive": .39, "Pitch range": 2, "Env 1 Decay": .084,
      "Env 1 > Pitch": .33, "Env 1 > Treble": .71, "Env 1 > Tines": .68,
      "Env 2 Shape": 2, "Env 2 Attack": .118, "Env 2 Release": .078,
      "Env 2 > Pitch": -7/12, "Env 2 > Offset": -.59, "Env 2 > Proximity": .22},
     {"Hardness": .35, "Drive": .24}, {"Release": .29, "Treble": .35}),

    # Opposing contours start the plunge. A free sine keeps flexing as it fades.
    ("31 Loose Spring", "Hold one note around C3. Tap it instead to cut the wobble short.",
     {"Hardness": .59, "Key knock": .12, "Key return": .06, "Tines": .69,
      "Bell": .43, "Tone bar": .17, "Decay": .16, "Release": .22,
      "Damper grip": .63, "Treble": .49, "Proximity": .36, "Offset": .51,
      "Drive": .28, "Pitch range": 2, "Env 1 Decay": .18, "Env 1 > Pitch": .71,
      "Env 1 > Tines": .29, "Env 2 Shape": 1, "Env 2 Attack": .184,
      "Env 2 Decay": .237, "Env 2 > Pitch": -.47, "Env 2 > Drive": .45,
      "LFO 1 Rate": .77, "LFO 1 > Pitch": -.29, "LFO 1 > Proximity": .36,
      "LFO 1 > Treble": .39, "LFO 2 Rate": .54, "LFO 2 > Offset": .32},
     {"Hardness": .28, "Bell": .43}, {"Drive": .44, "Tines": .27}),

    # Two steps per tick; every other tick sounds a fifth higher.
    ("32 Broken Clock", "Hold D4 for a bar. Change the tempo to drive the escapement.",
     {"Hardness": .41, "Dynamics": .10, "Key knock": .24, "Key return": .62,
      "Bell": .32, "Tines": .58, "Tone bar": .07, "Beat": .12, "Decay": .63,
      "Release": .04, "Damper grip": .94, "Pitch range": 2, "Proximity": .40,
      "Offset": .38, "Treble": .31, "Drive": .62, "Env 1 Decay": .069,
      "Env 1 > Tines": .40, "Env 1 > Treble": .25, "Env 1 > Level": -.20,
      "LFO 1 Wave": 2, "LFO 1 Sync": 7, "LFO 1 Polarity": 1,
      "LFO 1 > Level": -.72, "LFO 1 > Proximity": -.32, "LFO 1 > Drive": -.26,
      "LFO 2 Wave": 4, "LFO 2 Sync": 5, "LFO 2 Polarity": 1,
      "LFO 2 > Pitch": 7/12, "LFO 2 > Treble": .58, "LFO 2 > Offset": .16},
     {"Hardness": .38, "Proximity": .19}, {"Drive": .41, "Bell": .53}),
]

# Four bars at 120 BPM: start, stop, velocity, then up to three MIDI notes.
SCORES = {
    "25 Milk Bottles": [
        (0, 2, 96, 74), (3, 4, 71, 69), (6, 8, 104, 77), (9, 11, 83, 76),
        (12, 14, 94, 72), (15, 16, 56, 69), (16, 20, 99, 67, 74), (22, 23, 69, 65),
        (24, 26, 86, 69), (28, 31, 91, 72, 76), (32, 34, 98, 74), (35, 36, 60, 69),
        (38, 39, 109, 77), (40, 41, 66, 79), (42, 44, 88, 81), (45, 47, 72, 76),
        (48, 50, 101, 72, 77), (51, 52, 57, 69), (54, 56, 86, 67), (57, 61, 97, 62, 69, 74)],
    "26 Radiator": [
        (0, 10, 104, 38), (12, 13, 83, 38), (15, 21, 110, 41), (23, 24, 60, 45),
        (26, 30, 89, 36), (32, 44, 115, 38, 45), (46, 47, 69, 50), (48, 50, 97, 43),
        (51, 52, 72, 41), (54, 61, 112, 38)],
    "27 Fence Wire": [
        (0, 4, 105, 45), (6, 8, 79, 57), (9, 11, 85, 55), (12, 15, 99, 50),
        (16, 22, 112, 38), (23, 24, 56, 50), (26, 29, 87, 53), (30, 32, 76, 55),
        (33, 38, 107, 57), (40, 42, 85, 60), (43, 46, 94, 57), (48, 51, 106, 43),
        (52, 54, 68, 41), (55, 61, 108, 38, 50)],
    "28 Copper Pipe": [
        (0, 12, 108, 50), (14, 19, 84, 57), (20, 30, 97, 53, 60),
        (32, 38, 74, 65), (39, 44, 89, 64), (45, 58, 106, 50, 57, 62)],
    "29 Cutlery": [
        (0, 1, 116, 72), (2, 3, 52, 73), (3, 4, 88, 78), (6, 7, 99, 71, 72),
        (10, 11, 75, 76), (12, 13, 109, 69), (13, 14, 54, 76), (15, 16, 69, 73),
        (16, 17, 120, 72, 79), (19, 20, 85, 72), (22, 23, 105, 83), (23, 24, 52, 80),
        (26, 27, 97, 77), (28, 29, 91, 70), (30, 31, 68, 72), (31, 32, 62, 73),
        (32, 33, 113, 72, 73), (35, 36, 65, 66), (38, 39, 105, 77), (41, 42, 74, 76),
        (42, 43, 49, 71), (44, 45, 116, 69, 70), (47, 48, 67, 73), (48, 49, 98, 72),
        (50, 51, 62, 77), (51, 52, 84, 78), (54, 55, 112, 83), (56, 57, 71, 79),
        (57, 58, 61, 76), (58, 59, 55, 73), (60, 61, 109, 69, 72, 73)],
    "30 Oil Can": [
        (0, 1, 114, 50), (3, 4, 68, 50), (6, 10, 108, 50), (12, 13, 89, 57),
        (15, 16, 53, 53), (16, 18, 119, 50), (20, 21, 71, 50), (22, 27, 98, 48),
        (28, 29, 88, 45), (31, 32, 57, 48), (32, 38, 113, 50), (39, 40, 73, 57),
        (42, 43, 102, 53), (44, 45, 65, 53), (47, 51, 107, 43), (54, 55, 85, 48),
        (56, 57, 72, 50), (58, 61, 118, 50)],
    "31 Loose Spring": [
        (0, 8, 108, 48), (10, 11, 72, 48), (12, 13, 87, 55), (14, 15, 59, 48),
        (16, 22, 113, 50), (24, 29, 83, 57), (30, 31, 69, 53), (32, 42, 108, 38),
        (44, 45, 91, 50), (46, 47, 87, 53), (48, 51, 99, 55), (52, 53, 65, 57),
        (54, 61, 108, 50)],
    "32 Broken Clock": [
        (0, 15, 101, 62), (16, 23, 88, 60), (25, 31, 93, 57), (32, 37, 105, 55, 62),
        (39, 40, 66, 65), (40, 47, 91, 64), (48, 51, 89, 60), (53, 62, 115, 62)],
}
