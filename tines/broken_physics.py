"""Broken Physics, TINES 81–88. Settings, velocity and pressure use native labels."""

SOUNDS = [
    ("81 Negative Hammer",
     "Hold a chord for a beat. The body should arrive after the strike.",
     {"Hardness": .18, "Dynamics": .48, "Key knock": 0, "Key return": .008, "Bell": .19,
      "Tines": .32, "Tone bar": .78, "Beat": .53, "Decay": .93, "Release": .57,
      "Damper grip": .23, "Proximity": .4, "Offset": .49, "Drive": .29, "Treble": .46,
      "Env 1 Decay": .34, "Env 1 > Proximity": -.4, "Env 1 > Offset": .48,
      "Env 1 > Level": -.44, "Env 1 > Treble": -.46, "Env 2 Attack": .31, "Env 2 Decay": .47,
      "Env 2 Sustain": .3, "Env 2 > Drive": .32, "Env 2 > Tines": .42, "Env 2 > Treble": .32},
     {"Bell": .28, "Hardness": .17}, {"Proximity": .27, "Drive": .31}),

    ("82 Exit Choir",
     "Play three notes together. Lift them one at a time to write a second melody.",
     {"Hardness": .25, "Dynamics": .38, "Key knock": 0, "Key return": .03, "Bell": .27,
      "Tines": .35, "Tone bar": .92, "Beat": .73, "Decay": .97, "Release": .96,
      "Damper grip": .045, "Proximity": .48, "Offset": .51, "Drive": .36, "Treble": .59,
      "Env 1 Decay": .19, "Env 1 > Bell": .21, "Env 2 > Tines": -.26, "Env 2 Shape": 2,
      "Env 2 Attack": 0, "Env 2 Release": .074, "Env 2 > Level": -.35, "Env 2 > Treble": -.55,
      "Env 2 > Proximity": -.31, "Env 2 > Offset": .4, "Env 2 > Drive": -.21},
     {"Bell": .19, "Hardness": .24}, {"Release": .04, "Treble": .28}),

    ("83 Liquid Metal",
     "Hold C3. The bright strike liquefies and drifts below the original note.",
     {"Hardness": .74, "Dynamics": .52, "Key knock": .03, "Key return": .04, "Bell": .66,
      "Tines": .93, "Tone bar": .8, "Beat": .96, "Decay": .91, "Release": .58,
      "Damper grip": .23, "Proximity": .39, "Offset": .51, "Drive": .24, "Treble": .53,
      "Pitch range": 2, "Env 1 Decay": .25, "Env 1 > Tines": .07, "Env 1 > Treble": .39,
      "Env 1 > Proximity": .17, "Env 2 Attack": .48, "Env 2 Decay": .39, "Env 2 Sustain": .62,
      "Env 2 Release": .22, "Env 2 > Pitch": -.39, "Env 2 > Offset": -.44,
      "Env 2 > Tines": -.78, "Env 2 > Treble": -.33, "LFO 1 Rate": .43, "LFO 1 > Pitch": .058},
     {"Hardness": .22, "Bell": .29}, {"Drive": .33, "Treble": .34}),

    ("84 Gravity Well",
     "Hold a low fifth for a bar. The whole chord sinks two octaves.",
     {"Hardness": .47, "Dynamics": .48, "Key knock": .075, "Key return": .03, "Bell": .46,
      "Tines": .55, "Tone bar": .55, "Beat": .53, "Decay": .97, "Release": .42,
      "Damper grip": .55, "Proximity": .42, "Offset": .52, "Drive": .29, "Treble": .64,
      "Pitch range": 3, "Env 1 Decay": .26, "Env 1 > Proximity": .18, "Env 1 > Tines": .34,
      "Env 2 Shape": 2, "Env 2 Attack": .62, "Env 2 Release": .52, "Env 2 > Pitch": -1,
      "Env 2 > Treble": -.57, "Env 2 > Offset": .23, "Env 2 > Tines": -.44,
      "Env 2 > Drive": .28},
     {"Hardness": .27, "Bell": .24}, {"Drive": .36, "Treble": .31}),

    ("85 Magnetic Tape",
     "Alternate single notes and chords. Listen for two different rates of drag.",
     {"Hardness": .32, "Dynamics": .49, "Key knock": .065, "Key return": .07, "Bell": .32,
      "Tines": .37, "Tone bar": .68, "Beat": .62, "Decay": .81, "Release": .56,
      "Damper grip": .35, "Proximity": .39, "Offset": .55, "Drive": .29, "Treble": .46,
      "Pitch range": 1, "LFO 1 Rate": .17, "LFO 1 > Pitch": .51, "LFO 1 > Treble": .24,
      "LFO 2 Wave": 1, "LFO 2 Rate": .69, "LFO 2 > Pitch": .11, "LFO 2 > Offset": .15,
      "LFO 2 > Level": .055, "Env 1 Decay": .24, "Env 1 > Pitch": -.72,
      "Env 1 > Proximity": .17, "Tape drive": .43, "Wear": .69},
     {"Hardness": .28, "Drive": .19}, {"Proximity": .29, "Treble": .34}),

    ("86 Inside Out",
     "Hold a dark low chord. Its edge brightens as the body fades.",
     {"Hardness": .59, "Dynamics": .43, "Key knock": .015, "Key return": .01, "Bell": .41,
      "Tines": .85, "Tone bar": .69, "Beat": .81, "Decay": .93, "Release": .59,
      "Damper grip": .25, "Proximity": .32, "Offset": .64, "Drive": .2, "Treble": .12,
      "Env 1 Decay": .36, "Env 1 > Bell": -.37, "Env 1 > Treble": -.12, "Env 2 Attack": .46,
      "Env 2 Decay": .47, "Env 2 Sustain": .62, "Env 2 Release": .28, "Env 2 > Treble": .86,
      "Env 2 > Proximity": .41, "Env 2 > Offset": -.45, "Env 2 > Drive": .43,
      "Env 2 > Bell": .57},
     {"Hardness": .27, "Bell": .21}, {"Drive": .27, "Treble": .23}),

    ("87 Quantum Bell",
     "Tap a bell and hold. The same strike jumps between three octaves.",
     {"Hardness": .65, "Dynamics": .43, "Key knock": .02, "Key return": .015, "Bell": .64,
      "Tines": .85, "Tone bar": .86, "Beat": .67, "Decay": .84, "Release": .47,
      "Damper grip": .38, "Proximity": .33, "Offset": .52, "Drive": .25, "Treble": .57,
      "Pitch range": 3, "LFO 1 Wave": 4, "LFO 1 Rate": .54, "LFO 1 Polarity": 1,
      "LFO 1 > Pitch": .5, "LFO 1 > Tines": -.59, "LFO 1 > Treble": -.32, "LFO 2 Wave": 4,
      "LFO 2 Rate": .37, "LFO 2 Polarity": 1, "LFO 2 > Pitch": -.5, "LFO 2 > Offset": -.27,
      "LFO 2 > Proximity": .27, "Env 1 Decay": .15, "Env 1 > Bell": .26},
     {"Hardness": .24, "Bell": .23}, {"Proximity": .32, "Treble": .33}),

    ("88 Event Horizon",
     "Let a chord hang. Slow collapse and fast pitch scatter pull it apart.",
     {"Hardness": .36, "Dynamics": .4, "Key knock": .02, "Key return": .02, "Bell": .32,
      "Tines": .55, "Tone bar": .92, "Beat": .93, "Decay": .96, "Release": .84,
      "Damper grip": .14, "Proximity": .41, "Offset": .48, "Drive": .27, "Treble": .39,
      "Pitch range": 2, "Env 2 Shape": 2, "Env 2 Attack": .71, "Env 2 Release": .48,
      "Env 2 > Pitch": -.79, "Env 2 > Tines": .43, "Env 2 > Offset": -.38,
      "Env 2 > Treble": .51, "Env 2 > Drive": .41, "LFO 1 Wave": 5, "LFO 1 Rate": .66,
      "LFO 1 > Pitch": .23, "LFO 1 > Proximity": .21, "LFO 2 Wave": 5, "LFO 2 Rate": .37,
      "LFO 2 > Pitch": .17, "LFO 2 > Treble": .3, "LFO 2 > Level": .08},
     {"Hardness": .26, "Bell": .26}, {"Drive": .33, "Proximity": .24}),
]

# 120 BPM: start step, stop step, velocity, then one to three notes.
SCORES = {
    "81 Negative Hammer": [
        (0, 9, 88, 50, 57, 64), (12, 20, 78, 48, 55, 62), (23, 29, 91, 45, 52, 60),
        (32, 43, 102, 41, 52, 57), (46, 49, 62, 60), (51, 60, 88, 43, 53, 59)],
    "82 Exit Choir": [
        (0, 3, 80, 60), (6, 9, 82, 67), (12, 15, 83, 64), (17, 22, 91, 57, 64),
        (27, 29, 73, 69), (32, 38, 92, 53, 60, 67), (43, 46, 72, 59), (49, 54, 89, 48, 55, 64)],
    "83 Liquid Metal": [
        (0, 13, 110, 48), (16, 26, 85, 55), (28, 31, 67, 60), (32, 45, 104, 53, 60),
        (48, 58, 93, 48, 55)],
    "84 Gravity Well": [
        (0, 18, 102, 57, 64), (21, 30, 87, 60), (32, 50, 112, 55, 62), (52, 60, 89, 69)],
    "85 Magnetic Tape": [
        (0, 7, 88, 65), (8, 15, 74, 64), (16, 28, 95, 57, 60, 64), (30, 32, 56, 67),
        (33, 40, 87, 62), (42, 46, 75, 60), (48, 59, 104, 53, 60, 69)],
    "86 Inside Out": [
        (0, 15, 103, 43, 50), (16, 28, 83, 48, 55, 59), (32, 43, 99, 41, 48, 55),
        (46, 60, 92, 45, 52, 60)],
    "87 Quantum Bell": [
        (0, 10, 98, 60), (12, 15, 68, 67), (16, 29, 88, 62, 69), (32, 39, 86, 65),
        (41, 46, 71, 64), (48, 60, 103, 57, 64)],
    "88 Event Horizon": [
        (0, 21, 87, 55, 62, 69), (25, 30, 63, 74), (32, 56, 102, 48, 55, 64)],
}
