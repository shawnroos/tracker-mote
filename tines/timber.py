"""Timber, TINES 33–40. Dry patches for the Human performance engine.

Each entry: name, playing cue, settings, velocity sends, pressure sends.
"""

SOUNDS = [
    # A soft mallet brings out the upper modes only for the first 40 ms.
    ("33 Rosewood", "Roll a low fifth. Accent the top note to hear the mallet.",
     {"Hardness": .19, "Dynamics": .41, "Key knock": .18, "Key return": .012,
      "Bell": .04, "Tines": 0, "Tone bar": .23, "Beat": .07, "Decay": .18,
      "Release": .51, "Damper grip": .36, "Proximity": .27, "Offset": .54,
      "Drive": .29, "Treble": .26, "Env 1 Decay": .096, "Env 1 > Treble": .50,
      "Env 1 > Bell": .42, "Env 1 > Tines": .35, "Env 1 > Offset": -.18,
      "Env 2 Shape": 1, "Env 2 Attack": .063, "Env 2 Decay": .20,
      "Env 2 > Proximity": .13},
     {"Hardness": .34, "Key knock": .17}, {"Treble": .32, "Release": .35}),

    # Start just flat. Shift the pickup away from the centre as the tube speaks.
    ("34 Bamboo", "Alternate A3 and E4 in short pairs. Pressure opens the hollow tone.",
     {"Hardness": .27, "Dynamics": .16, "Key knock": .38, "Key return": .04,
      "Bell": .06, "Tines": .035, "Tone bar": .04, "Beat": .02, "Decay": .06,
      "Release": .22, "Damper grip": .78, "Proximity": .34, "Offset": .54,
      "Drive": .45, "Treble": .33, "Pitch range": 1, "Env 1 Decay": .082,
      "Env 1 > Pitch": -.68, "Env 1 > Offset": -.48, "Env 1 > Treble": .54,
      "Env 2 Shape": 1, "Env 2 Attack": .068, "Env 2 Decay": .147,
      "Env 2 > Drive": .29, "Env 2 > Proximity": .22},
     {"Hardness": .19, "Proximity": .17}, {"Offset": -.36, "Treble": .32}),

    # A bright tongue snaps back, leaving the much darker box behind.
    ("35 Thumb Piano", "Trade high and low notes with your thumbs. Lean on the offbeats.",
     {"Hardness": .49, "Dynamics": .50, "Key knock": .12, "Key return": .06,
      "Bell": .23, "Tines": .20, "Tone bar": .54, "Beat": .48, "Decay": .28,
      "Release": .49, "Damper grip": .39, "Proximity": .29, "Offset": .49,
      "Drive": .22, "Treble": .29, "Pitch range": 1, "Env 1 Decay": .116,
      "Env 1 > Pitch": .23, "Env 1 > Bell": .61, "Env 1 > Tines": .56,
      "Env 1 > Treble": .60, "Env 1 > Proximity": .29,
      "Env 2 Shape": 1, "Env 2 Attack": .10, "Env 2 Decay": .19,
      "Env 2 > Offset": .31},
     {"Hardness": .32, "Bell": .23}, {"Proximity": .34, "Tines": .41}),

    # Keep some ring here. Each tooth holds its own small tuning error.
    ("36 Music Box", "Play a high broken chord, then repeat it an octave lower.",
     {"Hardness": .65, "Dynamics": .35, "Key knock": .08, "Key return": .10,
      "Bell": .59, "Tines": .55, "Tone bar": .77, "Beat": .83, "Decay": .46,
      "Release": .64, "Damper grip": .26, "Proximity": .19, "Offset": .55,
      "Drive": .18, "Treble": .55, "Env 1 Decay": .073,
      "Env 1 > Treble": .42, "Env 1 > Offset": -.31, "Env 1 > Tines": .27,
      "LFO 1 Wave": 5, "LFO 1 Rate": 0, "LFO 1 > Pitch": .36,
      "LFO 2 Rate": .39, "LFO 2 > Treble": .12, "LFO 2 > Pitch": .09},
     {"Bell": .28, "Hardness": .22}, {"Release": .29, "Treble": .30}),

    # The rail is the stick. Roll the body off quickly even on a held key.
    ("37 Woodblock", "Play single steps on D4 and A4. Vary velocity for rim accents.",
     {"Hardness": .44, "Dynamics": .14, "Key knock": .58, "Key return": .015,
      "Bell": 0, "Tines": 0, "Tone bar": .01, "Beat": 0, "Decay": .065,
      "Release": .04, "Damper grip": .97, "Proximity": .44, "Offset": .54,
      "Drive": .48, "Treble": .22, "Pitch range": 2, "Env 1 Decay": .047,
      "Env 1 > Pitch": .26, "Env 1 > Treble": .73, "Env 1 > Offset": -.17,
      "Env 2 Shape": 2, "Env 2 Attack": .16, "Env 2 Release": .27,
      "Env 2 > Proximity": -.15},
     {"Key knock": .30, "Hardness": .26}, {"Release": .36, "Treble": .46}),

    # Cross the pickup centre on hard strikes to suggest a buzzing membrane.
    ("38 Balafon", "Repeat a low note softly and hard. Add pressure for more buzz.",
     {"Hardness": .37, "Dynamics": .46, "Key knock": .25, "Key return": .04,
      "Tines": .09, "Bell": .12, "Tone bar": .16, "Beat": .21, "Decay": .13,
      "Release": .32, "Damper grip": .55, "Proximity": .39, "Offset": .32,
      "Drive": .38, "Treble": .38, "Env 1 Decay": .17, "Env 1 > Tines": .26,
      "Env 1 > Treble": .37, "Env 1 > Offset": -.23, "Env 1 > Proximity": .20,
      "LFO 1 Wave": 1, "LFO 1 Rate": .94, "LFO 1 > Offset": .11,
      "LFO 1 > Drive": .15},
     {"Proximity": .34, "Hardness": .27}, {"Drive": .39, "Offset": -.20}),

    # A short looping fall against two independent sample-and-hold clocks.
    ("39 Rain Sticks", "Hold a high third. Each key scatters a different pattern of seeds.",
     {"Hardness": .38, "Dynamics": .23, "Key knock": .11, "Key return": .02,
      "Tines": .07, "Bell": .07, "Tone bar": .14, "Beat": .06, "Decay": .49,
      "Release": .12, "Damper grip": .81, "Proximity": .37, "Offset": .53,
      "Drive": .42, "Treble": .28, "Pitch range": 3, "Env 1 Loop": 1,
      "Env 1 Attack": .016, "Env 1 Decay": .105, "Env 1 > Treble": .53,
      "Env 1 > Proximity": .26, "Env 1 > Offset": -.27,
      "LFO 1 Wave": 5, "LFO 1 Rate": .98, "LFO 1 > Pitch": .47,
      "LFO 1 > Level": .11, "LFO 2 Wave": 5, "LFO 2 Rate": .76,
      "LFO 2 > Treble": .28, "LFO 2 > Proximity": .19, "LFO 2 > Pitch": .19},
     {"Hardness": .35, "Treble": .24}, {"Drive": .43, "Tines": .38}),

    # Two syllables: a dark strike followed by a sweep through the pickup null.
    ("40 Talking Wood", "Give a low note half a second to answer. Shorten it to clip the vowel.",
     {"Hardness": .22, "Dynamics": .37, "Key knock": .32, "Key return": .12,
      "Tines": .02, "Bell": .05, "Tone bar": .12, "Beat": .08, "Decay": .32,
      "Release": .28, "Damper grip": .51, "Proximity": .37, "Offset": .71,
      "Drive": .31, "Treble": .20, "Pitch range": 1, "Env 1 Decay": .116,
      "Env 1 > Pitch": .71, "Env 1 > Treble": .39, "Env 1 > Proximity": .25,
      "Env 2 Shape": 1, "Env 2 Attack": .215, "Env 2 Decay": .29,
      "Env 2 > Offset": -.69, "Env 2 > Proximity": .46, "Env 2 > Treble": .62,
      "Env 2 > Drive": .37, "Env 2 > Pitch": -.35},
     {"Hardness": .26, "Proximity": .18}, {"Offset": -.25, "Drive": .42}),
]

# Four bars at 120 BPM. Start and stop in sixteenths, velocity, then MIDI keys.
SCORES = {
    "33 Rosewood": [
        (0, 3, 89, 48), (3, 5, 68, 55), (5, 8, 99, 62), (8, 11, 75, 55),
        (12, 15, 104, 64, 67), (16, 19, 95, 45), (19, 21, 63, 52), (21, 24, 96, 60),
        (24, 26, 74, 64), (27, 31, 106, 67, 72), (32, 35, 94, 41), (35, 37, 62, 48),
        (37, 39, 85, 57), (39, 41, 73, 60), (41, 44, 103, 64), (44, 47, 81, 60),
        (48, 50, 92, 43), (51, 53, 68, 50), (54, 56, 84, 59), (57, 61, 98, 48, 55, 64)],
    "34 Bamboo": [
        (0, 1, 106, 57), (1, 2, 62, 64), (4, 5, 83, 57), (6, 7, 96, 64),
        (7, 8, 55, 67), (10, 12, 89, 62), (13, 14, 75, 60), (15, 16, 53, 57),
        (16, 17, 110, 55), (17, 18, 62, 62), (20, 21, 86, 55), (22, 23, 98, 62),
        (23, 24, 54, 64), (26, 28, 97, 60), (30, 31, 75, 55), (32, 33, 108, 57),
        (33, 34, 69, 64), (36, 37, 82, 57), (38, 39, 103, 67), (39, 40, 55, 69),
        (42, 44, 86, 72), (45, 46, 64, 67), (48, 49, 98, 64), (49, 50, 63, 62),
        (52, 53, 89, 60), (54, 55, 55, 55), (56, 60, 103, 57, 64)],
    "35 Thumb Piano": [
        (0, 2, 94, 60), (2, 3, 62, 72), (3, 5, 101, 67), (5, 6, 69, 64),
        (6, 9, 98, 69), (9, 11, 76, 64), (11, 14, 104, 67, 74), (14, 16, 60, 60),
        (16, 18, 83, 57), (18, 19, 72, 72), (19, 22, 102, 69), (22, 24, 64, 64),
        (25, 27, 97, 76), (27, 29, 72, 67), (29, 31, 81, 72), (32, 34, 93, 53),
        (34, 35, 56, 72), (35, 37, 105, 69), (37, 38, 70, 65), (38, 41, 91, 60, 67),
        (41, 43, 64, 64), (43, 46, 107, 65, 69), (46, 48, 70, 60), (48, 50, 91, 55),
        (51, 53, 98, 62, 67), (54, 56, 66, 64), (57, 61, 96, 60, 67, 72)],
    "36 Music Box": [
        (0, 3, 78, 72), (3, 6, 61, 79), (6, 10, 88, 83), (10, 13, 68, 79),
        (13, 16, 81, 76), (16, 19, 76, 60), (19, 22, 65, 67), (22, 26, 86, 71),
        (26, 29, 71, 67), (29, 32, 60, 64), (32, 35, 82, 69), (35, 38, 62, 76),
        (38, 42, 94, 81), (42, 45, 72, 79), (45, 48, 83, 76), (48, 51, 76, 74),
        (51, 54, 56, 71), (54, 60, 89, 67, 72, 76)],
    "37 Woodblock": [
        (bar*16 + step, bar*16 + step + 1, velocity, key)
        for bar, hits in enumerate([
            [(0, 110, 62), (3, 71, 69), (6, 97, 69), (8, 85, 62),
             (10, 59, 62), (12, 105, 69), (15, 53, 62)],
            [(0, 102, 62), (2, 61, 62), (4, 114, 69), (7, 79, 62),
             (9, 91, 69), (11, 57, 69), (12, 118, 62)],
        ] * 2)
        for step, velocity, key in hits],
    "38 Balafon": [
        (0, 3, 56, 48), (4, 7, 116, 48), (8, 10, 76, 55), (11, 14, 110, 60),
        (15, 16, 54, 55), (16, 18, 102, 45), (19, 21, 81, 52), (22, 24, 109, 57),
        (24, 25, 61, 60), (26, 29, 115, 64), (30, 32, 78, 57), (32, 36, 112, 41, 48),
        (37, 39, 70, 53), (40, 42, 99, 57), (43, 46, 110, 60), (46, 48, 77, 57),
        (48, 51, 116, 43), (52, 54, 86, 50), (54, 55, 62, 55), (56, 61, 110, 48, 55, 60)],
    "39 Rain Sticks": [
        (0, 12, 78, 79), (14, 16, 59, 84), (16, 28, 89, 76, 79), (29, 31, 64, 72),
        (32, 39, 93, 69, 76), (40, 45, 76, 72, 79), (46, 48, 59, 84),
        (48, 55, 85, 76, 79, 83), (56, 59, 66, 79), (60, 62, 47, 72)],
    "40 Talking Wood": [
        (0, 6, 104, 48), (8, 9, 81, 48), (10, 11, 67, 48), (12, 15, 89, 55),
        (16, 22, 108, 45), (23, 24, 62, 52), (26, 30, 98, 57), (32, 37, 111, 41),
        (39, 40, 78, 48), (40, 42, 93, 53), (43, 47, 87, 52), (48, 52, 105, 43),
        (53, 54, 76, 50), (55, 56, 70, 55), (56, 62, 114, 48)],
}
