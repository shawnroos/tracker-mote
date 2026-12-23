"""Backline, TINES 41–48. Settings, velocity and pressure use native labels."""

SOUNDS = [
    ("41 Mint Condition",
     "Play an open C major seventh, first lightly, then firmly.",
     {"Hardness": .39, "Dynamics": .66, "Key knock": .03, "Key return": .02, "Bell": .38,
      "Tines": .46, "Tone bar": .37, "Beat": .17, "Decay": .61, "Release": .32,
      "Damper grip": .6, "Proximity": .4, "Offset": .51, "Drive": .12, "Treble": .59,
      "Env 1 Decay": .17, "Env 1 > Bell": .14, "Env 1 > Treble": .12, "Env 1 > Proximity": .06},
     {"Hardness": .18, "Bell": .17}, {"Treble": .24, "Drive": .18}),

    ("42 House Piano",
     "Alternate a ghost chord and an accent. Listen after lifting your fingers.",
     {"Hardness": .18, "Dynamics": .84, "Key knock": .27, "Key return": .43, "Bell": .22,
      "Tines": .36, "Tone bar": .72, "Beat": .81, "Decay": .51, "Release": .56,
      "Damper grip": .29, "Proximity": .45, "Offset": .55, "Drive": .21, "Treble": .44,
      "Env 1 Decay": .12, "Env 1 > Treble": .24, "Env 1 > Bell": .12, "LFO 1 Rate": .19,
      "LFO 1 > Pitch": .16, "LFO 1 > Offset": .05},
     {"Hardness": .28, "Key knock": .22}, {"Key return": .33, "Treble": .26}),

    ("43 Studio A",
     "Play a tight three-note voicing in the middle register.",
     {"Hardness": .36, "Dynamics": .56, "Key knock": .015, "Key return": .018, "Bell": .48,
      "Tines": .58, "Tone bar": .47, "Beat": .32, "Decay": .65, "Release": .26,
      "Damper grip": .71, "Proximity": .36, "Offset": .49, "Drive": .15, "Treble": .65,
      "Squeeze": .31, "Attack": .37, "Recovery": .27, "Env 1 Decay": .21, "Env 1 > Tines": .17,
      "Env 1 > Treble": .14, "Env 1 > Offset": -.07},
     {"Bell": .18, "Proximity": .13}, {"Treble": .22, "Drive": .26}),

    ("44 Church Basement",
     "Leave a low fifth ringing while the cabinet gently pulses.",
     {"Hardness": .24, "Dynamics": .58, "Key knock": .1, "Key return": .17, "Bell": .2,
      "Tines": .23, "Tone bar": .87, "Beat": .64, "Decay": .8, "Release": .61,
      "Damper grip": .23, "Proximity": .33, "Offset": .57, "Drive": .25, "Treble": .36,
      "Suitcase": .83, "Preamp": .37, "Tremolo": .22, "Speed": .14, "Stereo": .2,
      "Env 1 Decay": .17, "Env 1 > Treble": .28, "Env 1 > Bell": .17, "Env 2 Attack": .36,
      "Env 2 Decay": .52, "Env 2 Sustain": .24, "Env 2 > Treble": .16},
     {"Hardness": .22, "Proximity": .18}, {"Treble": .31, "Release": .25}),

    ("45 Road Warrior",
     "Punch a low octave, then back off until the bark clears.",
     {"Hardness": .6, "Dynamics": .77, "Key knock": .28, "Key return": .21, "Bell": .31,
      "Tines": .38, "Tone bar": .25, "Beat": .48, "Decay": .41, "Release": .17,
      "Damper grip": .72, "Proximity": .5, "Offset": .43, "Drive": .38, "Treble": .58,
      "Suitcase": .54, "Preamp": .6, "Env 1 Decay": .15, "Env 1 > Proximity": .24,
      "Env 1 > Offset": -.16, "Env 1 > Drive": .19, "Env 1 > Treble": .22},
     {"Proximity": .27, "Drive": .29}, {"Treble": .22, "Drive": .27}),

    ("46 Velvet Hammer",
     "Roll ninths very quietly. Let the treble come up after the strike.",
     {"Hardness": .045, "Dynamics": .65, "Key knock": .018, "Key return": .026, "Bell": .09,
      "Tines": .16, "Tone bar": .69, "Beat": .34, "Decay": .68, "Release": .48,
      "Damper grip": .37, "Proximity": .3, "Offset": .59, "Drive": .16, "Treble": .41,
      "Env 1 Decay": .22, "Env 1 > Treble": -.23, "Env 1 > Bell": -.08, "Env 2 Attack": .24,
      "Env 2 Decay": .45, "Env 2 Sustain": .2, "Env 2 > Treble": .19, "Env 2 > Proximity": .13},
     {"Hardness": .19, "Bell": .24}, {"Tines": .31, "Treble": .26}),

    ("47 Last Orders",
     "Play clipped minor chords. Let the loose dampers blur their edges.",
     {"Hardness": .3, "Dynamics": .63, "Key knock": .18, "Key return": .55, "Bell": .33,
      "Tines": .41, "Tone bar": .88, "Beat": .95, "Decay": .56, "Release": .72,
      "Damper grip": .12, "Proximity": .39, "Offset": .61, "Drive": .27, "Treble": .5,
      "Tape drive": .27, "Wear": .65, "LFO 1 Rate": .16, "LFO 1 > Pitch": .32,
      "LFO 1 > Treble": .09, "Env 1 Decay": .16, "Env 1 > Bell": .23, "Env 1 > Proximity": .12},
     {"Key knock": .17, "Hardness": .26}, {"Drive": .23, "Treble": .22}),

    ("48 Technician's Dream",
     "Play quick upper-register runs. Leave a gap before the last chord.",
     {"Hardness": .55, "Dynamics": .54, "Key knock": .012, "Key return": .01, "Bell": .57,
      "Tines": .62, "Tone bar": .19, "Beat": .09, "Decay": .53, "Release": .15,
      "Damper grip": .86, "Proximity": .32, "Offset": .53, "Drive": .11, "Treble": .69,
      "Env 1 Decay": .13, "Env 1 > Bell": .22, "Env 1 > Tines": .17, "Env 1 > Proximity": .09,
      "Env 1 > Treble": .18},
     {"Hardness": .19, "Treble": .13}, {"Bell": .25, "Proximity": .18}),
]

# 120 BPM: start step, stop step, velocity, then one to three notes.
SCORES = {
    "41 Mint Condition": [
        (0, 6, 55, 48, 59, 64), (8, 13, 109, 48, 59, 64), (15, 16, 54, 67),
        (16, 22, 78, 45, 55, 60), (24, 27, 89, 64), (28, 31, 68, 67), (32, 40, 84, 50, 60, 65),
        (42, 46, 68, 53, 59, 64), (48, 51, 75, 62), (52, 54, 93, 64), (55, 62, 83, 48, 59, 67)],
    "42 House Piano": [
        (0, 2, 48, 46, 53, 60), (3, 7, 108, 46, 53, 60), (9, 11, 63, 65), (12, 15, 90, 62),
        (16, 18, 52, 43, 53, 58), (19, 24, 117, 43, 53, 58), (26, 28, 58, 62), (29, 31, 76, 65),
        (32, 36, 97, 48, 55, 63), (39, 41, 52, 48, 55, 63), (42, 46, 109, 41, 51, 57),
        (49, 51, 73, 60), (52, 54, 68, 57), (55, 60, 91, 46, 53, 62)],
    "43 Studio A": [
        (0, 5, 87, 52, 59, 66), (7, 9, 51, 52, 59, 66), (10, 14, 96, 54, 61, 67),
        (16, 22, 83, 55, 62, 69), (23, 24, 68, 71), (24, 27, 105, 74), (28, 30, 68, 71),
        (31, 36, 92, 54, 60, 67), (39, 41, 74, 62), (42, 46, 90, 52, 59, 64), (48, 50, 64, 67),
        (51, 53, 71, 66), (54, 61, 89, 48, 59, 64)],
    "44 Church Basement": [
        (0, 13, 78, 41, 48), (16, 26, 85, 45, 52, 60), (28, 31, 58, 64),
        (32, 44, 99, 46, 53, 62), (46, 49, 71, 60, 65), (50, 60, 84, 41, 48, 57)],
    "45 Road Warrior": [
        (0, 3, 116, 38, 50), (4, 6, 79, 53), (7, 9, 48, 38), (10, 13, 105, 45, 57),
        (14, 15, 59, 45), (16, 21, 121, 41, 53), (22, 23, 66, 57), (24, 27, 83, 60),
        (28, 30, 112, 50, 62), (32, 34, 47, 38, 50), (36, 38, 84, 38, 50),
        (40, 45, 120, 38, 50), (47, 48, 64, 48), (48, 51, 95, 43, 55), (52, 54, 106, 41, 53),
        (55, 61, 116, 38, 50)],
    "46 Velvet Hammer": [
        (0, 10, 53, 48, 55, 62), (12, 15, 45, 67), (16, 25, 66, 45, 52, 59), (26, 30, 51, 64),
        (32, 38, 61, 41, 52, 60), (40, 46, 58, 43, 53, 62), (48, 52, 72, 64, 71),
        (54, 61, 54, 48, 59, 62)],
    "47 Last Orders": [
        (0, 2, 79, 45, 55, 60), (5, 7, 56, 45, 55, 60), (9, 12, 101, 52, 60, 67),
        (16, 19, 72, 43, 53, 58), (23, 26, 93, 50, 58, 65), (28, 30, 51, 60),
        (31, 35, 86, 41, 52, 57), (37, 39, 64, 64), (41, 43, 85, 40, 50, 56), (48, 49, 62, 59),
        (50, 52, 83, 62), (54, 58, 96, 45, 55, 60)],
    "48 Technician's Dream": [
        (0, 2, 85, 60), (2, 4, 71, 64), (4, 6, 92, 67), (6, 8, 82, 71), (8, 11, 109, 74),
        (12, 14, 68, 71), (14, 16, 63, 69), (16, 18, 91, 67), (18, 20, 60, 64),
        (20, 22, 77, 62), (22, 24, 71, 64), (24, 29, 98, 67, 71, 76), (32, 34, 84, 65),
        (34, 36, 70, 69), (36, 38, 92, 72), (38, 40, 81, 76), (40, 43, 99, 79),
        (44, 46, 70, 76), (46, 48, 61, 74), (48, 51, 82, 71, 74), (56, 62, 105, 60, 67, 76)],
}
