"""Organisms, TINES 73–80. Settings, velocity and pressure use native labels."""

SOUNDS = [
    ("73 Lungs",
     "Hold a low triad for two bars. Let it exhale between swells.",
     {"Hardness": .15, "Dynamics": .49, "Key knock": .01, "Key return": .02, "Bell": .15,
      "Tines": .19, "Tone bar": .89, "Beat": .66, "Decay": .97, "Release": .71,
      "Damper grip": .18, "Proximity": .32, "Offset": .57, "Drive": .25, "Treble": .28,
      "Env 1 Decay": .33, "Env 1 > Treble": -.25, "Env 1 > Proximity": -.19, "LFO 1 Rate": .18,
      "LFO 1 > Treble": .27, "LFO 1 > Proximity": .24, "LFO 1 > Level": .14, "LFO 2 Wave": 0,
      "LFO 2 Rate": .135, "LFO 2 > Pitch": .32, "LFO 2 > Offset": .14},
     {"Hardness": .22, "Bell": .26}, {"Treble": .31, "Release": .24}),

    ("74 Cicada",
     "Play high notes in uneven bursts. The wingbeats continue while held.",
     {"Hardness": .66, "Dynamics": .2, "Key knock": .05, "Key return": .03, "Bell": .68,
      "Tines": .81, "Tone bar": .25, "Beat": .7, "Decay": .61, "Release": .14,
      "Damper grip": .74, "Proximity": .4, "Offset": .54, "Drive": .33, "Treble": .49,
      "Pitch range": 1, "Env 1 Loop": 1, "Env 1 Attack": .035, "Env 1 Decay": .064,
      "Env 1 > Tines": .29, "Env 1 > Treble": .46, "Env 1 > Proximity": .24,
      "Env 1 > Offset": -.28, "LFO 1 Wave": 4, "LFO 1 Rate": .99, "LFO 1 > Pitch": .19,
      "LFO 1 > Level": .12, "LFO 2 Wave": 1, "LFO 2 Rate": .41, "LFO 2 > Drive": .25,
      "LFO 2 > Treble": .32},
     {"Hardness": .23, "Bell": .24}, {"Proximity": .24, "Treble": .26}),

    ("75 Whale Song",
     "Sustain a low note through the long pitch arc. Release for a slow slide.",
     {"Hardness": .15, "Dynamics": .51, "Key knock": 0, "Key return": .01, "Bell": .08,
      "Tines": .09, "Tone bar": .67, "Beat": .33, "Decay": .97, "Release": .86,
      "Damper grip": .15, "Proximity": .3, "Offset": .62, "Drive": .22, "Treble": .27,
      "Pitch range": 2, "Env 1 Decay": .41, "Env 1 > Pitch": -.44, "Env 1 > Proximity": -.16,
      "Env 1 > Treble": -.22, "Env 2 Attack": .59, "Env 2 Decay": .48, "Env 2 Sustain": .28,
      "Env 2 Release": .34, "Env 2 > Pitch": .58, "Env 2 > Offset": -.37,
      "Env 2 > Treble": .46, "Env 2 > Drive": .36, "LFO 1 Rate": .38, "LFO 1 > Pitch": .025},
     {"Hardness": .21, "Bell": .18}, {"Proximity": .3, "Treble": .29}),

    ("76 Murmuration",
     "Spread three notes above C4. Each one wanders around the others.",
     {"Hardness": .34, "Dynamics": .47, "Key knock": .03, "Key return": .015, "Bell": .35,
      "Tines": .57, "Tone bar": .92, "Beat": .95, "Decay": .83, "Release": .64,
      "Damper grip": .28, "Proximity": .33, "Offset": .5, "Drive": .23, "Treble": .49,
      "Pitch range": 1, "LFO 1 Wave": 5, "LFO 1 Rate": .37, "LFO 1 > Pitch": .21,
      "LFO 1 > Proximity": .17, "LFO 1 > Treble": .24, "LFO 2 Wave": 5, "LFO 2 Rate": .27,
      "LFO 2 > Pitch": -.15, "LFO 2 > Offset": .23, "LFO 2 > Level": .1, "Env 2 Attack": .37,
      "Env 2 Decay": .58, "Env 2 Sustain": .33, "Env 2 > Tines": .33},
     {"Hardness": .24, "Bell": .29}, {"Drive": .29, "Treble": .33}),

    ("77 Heartwood",
     "Hold a low third. Listen for the quieter second beat after each pulse.",
     {"Hardness": .23, "Dynamics": .35, "Key knock": .22, "Key return": .06, "Bell": .06,
      "Tines": .04, "Tone bar": .65, "Beat": .41, "Decay": .84, "Release": .32,
      "Damper grip": .58, "Proximity": .42, "Offset": .56, "Drive": .36, "Treble": .23,
      "LFO 1 Wave": 0, "LFO 1 Rate": .316, "LFO 1 > Level": .13, "LFO 1 > Proximity": .19,
      "LFO 1 > Treble": .19, "LFO 2 Wave": 0, "LFO 2 Rate": .452, "LFO 2 > Level": .13,
      "LFO 2 > Offset": -.21, "LFO 2 > Drive": .25, "Env 1 Decay": .094, "Env 1 > Treble": .41},
     {"Hardness": .22, "Key knock": .26}, {"Drive": .35, "Treble": .26}),

    ("78 Fireflies",
     "Hold a high open chord. Listen for single notes flashing through it.",
     {"Hardness": .45, "Dynamics": .4, "Key knock": .015, "Key return": .02, "Bell": .4,
      "Tines": .61, "Tone bar": .82, "Beat": .72, "Decay": .89, "Release": .6,
      "Damper grip": .32, "Proximity": .33, "Offset": .52, "Drive": .21, "Treble": .34,
      "LFO 1 Wave": 5, "LFO 1 Rate": .53, "LFO 1 > Proximity": .3, "LFO 1 > Treble": .31,
      "LFO 1 > Level": .14, "LFO 2 Wave": 5, "LFO 2 Rate": .43, "LFO 2 > Offset": .25,
      "LFO 2 > Tines": .32, "LFO 2 > Treble": .23, "Env 1 Decay": .21, "Env 1 > Tines": .28},
     {"Bell": .35, "Hardness": .18}, {"Treble": .29, "Release": .3}),

    ("79 Throat",
     "Use short and long notes around C3 to separate the two vowels.",
     {"Hardness": .21, "Dynamics": .47, "Key knock": .04, "Key return": .06, "Bell": .16,
      "Tines": .08, "Tone bar": .52, "Beat": .32, "Decay": .72, "Release": .38,
      "Damper grip": .5, "Proximity": .49, "Offset": .55, "Drive": .32, "Treble": .29,
      "Pitch range": 1, "Env 1 Decay": .23, "Env 1 > Offset": -.46, "Env 1 > Treble": .51,
      "Env 1 > Proximity": .22, "Env 2 Shape": 1, "Env 2 Attack": .32, "Env 2 Decay": .42,
      "Env 2 > Offset": .32, "Env 2 > Proximity": .29, "Env 2 > Drive": .38,
      "Env 2 > Pitch": .29, "LFO 1 Rate": .62, "LFO 1 > Pitch": .055, "LFO 1 > Treble": .13},
     {"Hardness": .25, "Drive": .22}, {"Offset": -.32, "Treble": .36}),

    ("80 Nervous System",
     "Hold a fifth. Retrigger on a different root to change the flicker.",
     {"Hardness": .52, "Dynamics": .38, "Key knock": .19, "Key return": .2, "Bell": .28,
      "Tines": .47, "Tone bar": .26, "Beat": .43, "Decay": .72, "Release": .18,
      "Damper grip": .78, "Proximity": .43, "Offset": .49, "Drive": .32, "Treble": .37,
      "Pitch range": 2, "LFO 1 Wave": 5, "LFO 1 Rate": .91, "LFO 1 > Pitch": .24,
      "LFO 1 > Offset": .39, "LFO 1 > Treble": .42, "LFO 2 Wave": 5, "LFO 2 Rate": .63,
      "LFO 2 > Proximity": .3, "LFO 2 > Drive": .34, "LFO 2 > Level": .14, "Env 1 Loop": 1,
      "Env 1 Attack": .055, "Env 1 Decay": .17, "Env 1 > Tines": .48, "Env 1 > Bell": .43},
     {"Hardness": .24, "Key knock": .27}, {"Proximity": .36, "Treble": .28}),
]

# 120 BPM: start step, stop step, velocity, then one to three notes.
SCORES = {
    "73 Lungs": [
        (0, 27, 88, 45, 52, 59), (31, 43, 74, 41, 52, 57), (46, 59, 96, 43, 50, 59)],
    "74 Cicada": [
        (0, 4, 93, 76), (5, 7, 69, 79), (9, 16, 100, 83), (18, 22, 86, 76, 79),
        (23, 25, 52, 81), (26, 31, 103, 74), (33, 42, 85, 71, 78), (44, 47, 76, 76),
        (49, 55, 99, 79, 83), (57, 60, 73, 76)],
    "75 Whale Song": [
        (0, 17, 91, 41), (21, 30, 77, 48), (32, 46, 104, 38), (49, 59, 83, 45)],
    "76 Murmuration": [
        (0, 18, 84, 64, 67, 71), (20, 29, 71, 69, 74), (32, 46, 97, 62, 67, 72),
        (48, 59, 85, 60, 64, 71)],
    "77 Heartwood": [
        (0, 15, 103, 45, 48), (16, 23, 79, 40), (25, 30, 71, 43), (32, 45, 98, 41, 45),
        (48, 60, 95, 38, 45)],
    "78 Fireflies": [
        (0, 11, 78, 72), (13, 27, 86, 67, 74, 81), (29, 32, 54, 79), (33, 43, 91, 69, 76),
        (45, 59, 83, 64, 71, 79)],
    "79 Throat": [
        (0, 6, 99, 48), (8, 10, 72, 48), (11, 15, 91, 55), (16, 24, 103, 52), (26, 27, 59, 50),
        (28, 31, 81, 48), (32, 38, 111, 45), (40, 42, 67, 52), (44, 47, 85, 55),
        (48, 54, 97, 43), (56, 61, 106, 48)],
    "80 Nervous System": [
        (0, 12, 98, 50, 57), (14, 17, 64, 55), (19, 25, 83, 53), (26, 30, 108, 48),
        (32, 42, 86, 45, 52), (44, 46, 72, 57), (47, 53, 83, 55), (55, 61, 100, 50, 57)],
}
