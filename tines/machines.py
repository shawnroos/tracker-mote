"""Machines, TINES 65–72. Settings, velocity and pressure use native labels."""

SOUNDS = [
    ("65 Relay",
     "Hold C4. The pickup snaps between two positions every other step.",
     {"Hardness": .5, "Dynamics": .32, "Key knock": .31, "Key return": .27, "Bell": .26,
      "Tines": .34, "Tone bar": .14, "Beat": .08, "Decay": .74, "Release": .09,
      "Damper grip": .91, "Proximity": .39, "Offset": .52, "Drive": .31, "Treble": .41,
      "LFO 1 Wave": 4, "LFO 1 Sync": 5, "LFO 1 > Offset": .38, "LFO 1 > Treble": .37,
      "LFO 2 Wave": 4, "LFO 2 Sync": 7, "LFO 2 > Proximity": .22, "LFO 2 > Level": .11,
      "Env 1 Decay": .078, "Env 1 > Tines": .41},
     {"Hardness": .26, "Proximity": .18}, {"Drive": .32, "Treble": .39}),

    ("66 Piston",
     "Hold a low root. Every four steps the pitch falls back onto it.",
     {"Hardness": .39, "Dynamics": .21, "Key knock": .43, "Key return": .18, "Bell": .13,
      "Tines": .09, "Tone bar": .1, "Beat": .11, "Decay": .78, "Release": .19,
      "Damper grip": .72, "Proximity": .43, "Offset": .55, "Drive": .41, "Treble": .3,
      "Pitch range": 2, "LFO 1 Wave": 3, "LFO 1 Sync": 5, "LFO 1 Polarity": 1,
      "LFO 1 > Pitch": .34, "LFO 1 > Offset": -.41, "LFO 1 > Proximity": .28,
      "LFO 1 > Treble": .52, "LFO 2 Wave": 2, "LFO 2 Sync": 5, "LFO 2 Polarity": 1,
      "LFO 2 > Level": -.1036, "LFO 2 > Drive": -.32},
     {"Drive": .26, "Key knock": .32}, {"Proximity": .29, "Treble": .4}),

    ("67 Escapement",
     "Hold a high pair. A triplet gear works against the straight pulse.",
     {"Hardness": .66, "Dynamics": .16, "Key knock": .23, "Key return": .19, "Bell": .54,
      "Tines": .73, "Tone bar": .59, "Beat": .69, "Decay": .85, "Release": .15,
      "Damper grip": .76, "Proximity": .41, "Offset": .55, "Drive": .5, "Treble": .4,
      "LFO 1 Wave": 4, "LFO 1 Sync": 6, "LFO 1 > Offset": .33, "LFO 1 > Treble": .34,
      "LFO 2 Wave": 3, "LFO 2 Sync": 7, "LFO 2 > Proximity": .23, "LFO 2 > Drive": .31,
      "LFO 2 > Level": .0336, "Env 1 Decay": .1, "Env 1 > Bell": .36},
     {"Hardness": .26, "Bell": .29}, {"Tines": .26, "Treble": .4}),

    ("68 Conveyor",
     "Play a low minor third. Let the bright edge travel across the bar.",
     {"Hardness": .32, "Dynamics": .46, "Key knock": .05, "Key return": .02, "Bell": .22,
      "Tines": .32, "Tone bar": .63, "Beat": .31, "Decay": .92, "Release": .3,
      "Damper grip": .58, "Proximity": .43, "Offset": .48, "Drive": .27, "Treble": .38,
      "LFO 1 Wave": 2, "LFO 1 Sync": 8, "LFO 1 Polarity": 1, "LFO 1 > Level": -.4,
      "LFO 1 > Proximity": -.25, "LFO 2 Wave": 1, "LFO 2 Sync": 2, "LFO 2 > Offset": .41,
      "LFO 2 > Treble": .44, "LFO 2 > Drive": .33},
     {"Drive": .27, "Hardness": .26}, {"Treble": .31, "Proximity": .24}),

    ("69 Telegraph",
     "Hold two different keys. Each picks its own accents over a fast gate.",
     {"Hardness": .47, "Dynamics": .29, "Key knock": .13, "Key return": .11, "Bell": .16,
      "Tines": .21, "Tone bar": .22, "Beat": .3, "Decay": .77, "Release": .08,
      "Damper grip": .94, "Proximity": .43, "Offset": .53, "Drive": .35, "Treble": .41,
      "LFO 1 Wave": 4, "LFO 1 Sync": 8, "LFO 1 > Level": .17, "LFO 1 > Treble": .27,
      "LFO 2 Wave": 5, "LFO 2 Sync": 7, "LFO 2 > Proximity": .31, "LFO 2 > Offset": .28,
      "LFO 2 > Treble": .29, "Env 1 Decay": .14, "Env 1 > Tines": .31},
     {"Hardness": .28, "Drive": .18}, {"Proximity": .24, "Treble": .34}),

    ("70 Flywheel",
     "Let the tremble drift in and out of step with a four-step swing.",
     {"Hardness": .33, "Dynamics": .49, "Key knock": .08, "Key return": .08, "Bell": .31,
      "Tines": .28, "Tone bar": .79, "Beat": .89, "Decay": .95, "Release": .44,
      "Damper grip": .35, "Proximity": .4, "Offset": .52, "Drive": .28, "Treble": .43,
      "LFO 1 Sync": 5, "LFO 1 > Offset": .34, "LFO 1 > Treble": .36, "LFO 1 > Level": .12,
      "LFO 2 Wave": 0, "LFO 2 Rate": .418, "LFO 2 > Proximity": .32, "LFO 2 > Treble": -.27,
      "LFO 2 > Level": -.12, "LFO 2 > Pitch": .29},
     {"Proximity": .18, "Bell": .28}, {"Drive": .39, "Treble": .3}),

    ("71 Sewing Machine",
     "Keep one note down. A rapid needle stroke runs across the slower treadle.",
     {"Hardness": .63, "Dynamics": .33, "Key knock": .45, "Key return": .33, "Bell": .41,
      "Tines": .55, "Tone bar": .14, "Beat": .2, "Decay": .79, "Release": .07,
      "Damper grip": .96, "Proximity": .37, "Offset": .56, "Drive": .36, "Treble": .28,
      "Env 1 Loop": 1, "Env 1 Attack": .016, "Env 1 Decay": .081, "Env 1 > Treble": .62,
      "Env 1 > Proximity": .28, "Env 1 > Offset": -.39, "Env 1 > Bell": .42, "LFO 1 Wave": 3,
      "LFO 1 Sync": 5, "LFO 1 > Proximity": .14, "LFO 1 > Treble": .21, "LFO 2 Wave": 4,
      "LFO 2 Sync": 9, "LFO 2 > Drive": .21, "LFO 2 > Level": .09},
     {"Hardness": .19, "Key knock": .28}, {"Proximity": .26, "Treble": .36}),

    ("72 Assembly Line",
     "Play octaves. Three-step and four-step gears meet every twelve steps.",
     {"Hardness": .47, "Dynamics": .16, "Key knock": .21, "Key return": .18, "Bell": .33,
      "Tines": .43, "Tone bar": .54, "Beat": .71, "Decay": .9, "Release": .16,
      "Damper grip": .74, "Proximity": .41, "Offset": .55, "Drive": .5, "Treble": .39,
      "Pitch range": 2, "LFO 1 Wave": 4, "LFO 1 Sync": 6, "LFO 1 Polarity": 1,
      "LFO 1 > Pitch": .583333, "LFO 1 > Offset": -.35, "LFO 1 > Treble": .44, "LFO 2 Wave": 3,
      "LFO 2 Sync": 5, "LFO 2 > Proximity": .27, "LFO 2 > Level": .0768, "LFO 2 > Drive": .29,
      "Env 2 Loop": 1, "Env 2 Attack": .035, "Env 2 Decay": .17, "Env 2 Release": .055,
      "Env 2 Sustain": .16, "Env 2 > Tines": .36, "Env 2 > Treble": .24},
     {"Hardness": .26, "Bell": .31}, {"Drive": .31, "Proximity": .29}),
]

# 120 BPM: start step, stop step, velocity, then one to three notes.
SCORES = {
    "65 Relay": [
        (0, 12, 104, 60), (14, 16, 67, 64), (16, 23, 90, 67), (24, 31, 86, 64),
        (32, 46, 102, 57, 64), (48, 51, 87, 60), (52, 55, 71, 62), (56, 62, 106, 60)],
    "66 Piston": [
        (0, 14, 115, 38), (16, 23, 92, 38), (24, 28, 81, 45), (28, 32, 93, 41),
        (32, 48, 113, 36), (48, 50, 90, 36), (51, 53, 69, 36), (54, 62, 112, 38)],
    "67 Escapement": [
        (0, 23, 90, 64, 71), (24, 29, 68, 74), (30, 42, 101, 62, 69), (43, 47, 72, 67),
        (48, 60, 98, 60, 67, 76)],
    "68 Conveyor": [
        (0, 16, 94, 45, 48), (16, 31, 100, 41, 45), (32, 44, 89, 48, 52), (44, 48, 65, 55),
        (48, 62, 103, 43, 47)],
    "69 Telegraph": [
        (0, 11, 95, 72), (13, 15, 67, 74), (16, 20, 86, 67), (22, 30, 98, 69, 76),
        (32, 37, 88, 72), (39, 42, 69, 76), (43, 47, 97, 74), (48, 61, 90, 67, 72)],
    "70 Flywheel": [
        (0, 28, 99, 50), (30, 32, 61, 62), (32, 47, 86, 53, 60), (48, 61, 103, 50, 57)],
    "71 Sewing Machine": [
        (0, 9, 102, 65), (10, 15, 68, 72), (16, 26, 91, 67), (27, 30, 71, 74),
        (32, 44, 105, 69, 76), (45, 47, 83, 67), (48, 53, 75, 65), (54, 61, 111, 60)],
    "72 Assembly Line": [
        (0, 24, 104, 38, 50), (24, 34, 82, 41), (36, 48, 95, 36, 48), (48, 60, 109, 38, 50)],
}
