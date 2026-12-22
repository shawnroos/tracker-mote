"""Bent Metal: add-on patches for the TINES RC4 performance engine."""
# Same schema as sounds.py. Program the geometry first; none of these
# patches needs chorus, tremolo, external FX or aftertouch to move.
SOUNDS = [
    ("17 Porcelain", "Hold a close high chord. Each tine slips out of tune on its own.",
     {"Hardness": .59, "Bell": .67, "Tines": .79, "Tone bar": .92, "Beat": .91,
      "Decay": .79, "Release": .54, "Proximity": .26, "Offset": .54, "Drive": .24,
      "Key knock": .015, "Key return": .02, "Treble": .49,
      "Env 1 > Bell": -.49, "Env 1 Decay": .23, "Env 1 > Tines": .21,
      "LFO 1 Wave": 5, "LFO 1 Rate": .27, "LFO 1 > Pitch": .35, "LFO 1 > Offset": .13,
      "LFO 2 Rate": .15, "LFO 2 > Treble": .17, "LFO 2 > Pitch": -.12},
     {"Hardness": .19, "Treble": .16}, {"Bell": .28, "Proximity": .27}),

    ("18 Ghost Bow", "Leave two beats between chords. The pickup swells in after the hammer.",
     {"Hardness": .28, "Key knock": 0, "Key return": .01, "Tines": .87, "Bell": .51,
      "Treble": .24, "Tone bar": .84, "Beat": .61, "Decay": .96, "Release": .58,
      "Damper grip": .19, "Proximity": .16, "Offset": .63, "Drive": .04,
      "Env 1 Decay": .38, "Env 1 > Level": -.65, "Env 1 > Pitch": -.76,
      "Env 2 Attack": .40, "Env 2 Decay": .54, "Env 2 Sustain": .56, "Env 2 Release": .40,
      "Env 2 > Drive": .78, "Env 2 > Proximity": .39, "Env 2 > Treble": .69,
      "LFO 1 Rate": .57, "LFO 1 > Pitch": .26, "LFO 1 > Offset": .15},
     {"Bell": .25, "Hardness": .17}, {"Proximity": .27, "Drive": .13}),

    ("19 Oil Drum", "Tap short, hard notes around C4. A bent metal ping lands on the note.",
     {"Hardness": .78, "Dynamics": .56, "Bell": .82, "Tines": .98, "Treble": .57,
      "Tone bar": .07, "Beat": .95, "Decay": .14, "Release": .16, "Damper grip": .86,
      "Key knock": .04, "Key return": .01, "Proximity": .31, "Offset": .36,
      "Pitch range": 2, "Env 1 Decay": .104, "Env 1 > Pitch": .43,
      "Env 1 > Proximity": .52, "Env 1 > Drive": .28, "Env 1 > Offset": -.24,
      "Env 2 Shape": 1, "Env 2 Attack": .095, "Env 2 Decay": .22,
      "Env 2 > Treble": .40, "Env 2 > Tines": -.56, "Squeeze": .45, "Attack": 0, "Recovery": .14,
      "Tape drive": .50, "Wear": .05},
     {"Hardness": .20, "Drive": .23}, {"Decay": .40, "Offset": .42}),

    ("20 Pole Shift", "Play a low fifth. The pickup moves across the tine as it gets closer.",
     {"Bell": .15, "Tines": .20, "Hardness": .44, "Tone bar": .12, "Beat": .04,
      "Treble": .71, "Decay": .87, "Release": .35, "Proximity": .54, "Offset": .53,
      "Drive": .32, "LFO 1 Rate": .29, "LFO 1 > Offset": -.65,
      "LFO 1 > Proximity": .48, "LFO 1 > Drive": .41, "LFO 1 > Treble": -.32,
      "LFO 2 Wave": 1, "LFO 2 Rate": .18, "LFO 2 > Offset": .29,
      "LFO 2 > Decay": .13, "Squeeze": .42, "Attack": .20, "Recovery": .29},
     {"Proximity": .21, "Hardness": .21}, {"Drive": .27, "Treble": .22}),

    ("21 Fault Line", "Strike C3 and hold. The floor drops an octave. Lift to bend back up.",
     {"Hardness": .66, "Bell": .22, "Tines": .62, "Tone bar": .38, "Beat": .66,
      "Release": .74, "Damper grip": .21, "Decay": .81, "Treble": .35, "Drive": .26,
      "Offset": .56, "Proximity": .33, "Pitch range": 2,
      "Env 1 Decay": .16, "Env 1 > Tines": .38, "Env 1 > Treble": .62,
      "Env 2 Shape": 2, "Env 2 Attack": .39, "Env 2 Release": .23, "Env 2 > Pitch": -1,
      "Env 2 > Drive": .57, "Env 2 > Offset": -.38, "Env 2 > Proximity": .43,
      "LFO 1 Rate": .42, "LFO 1 > Offset": .20, "Tape drive": .27, "Squeeze": .36},
     {"Bell": .31, "Proximity": .18}, {"Treble": .46, "Drive": .15}),

    ("22 Ratchet", "Hold a dyad. A repeating metal pluck rubs against a three-step gate.",
     {"Hardness": .69, "Bell": .31, "Tines": .90, "Treble": .21, "Tone bar": .71,
      "Decay": .93, "Release": .43, "Offset": .48, "Proximity": .37,
      "Env 1 Loop": 1, "Env 1 Attack": .024, "Env 1 Decay": .161,
      "Env 1 > Drive": .75, "Env 1 > Treble": .75, "Env 1 > Bell": .63,
      "Env 1 > Offset": .41, "Env 1 > Level": .13, "LFO 1 Wave": 4,
      "LFO 1 Sync": 6, "LFO 1 Polarity": 1, "LFO 1 > Level": -.32,
      "LFO 2 Wave": 3, "LFO 2 Sync": 3, "LFO 2 > Proximity": .34,
      "LFO 2 > Tines": .23, "Squeeze": .61, "Attack": .05, "Recovery": .23},
     {"Proximity": .26, "Hardness": .17}, {"Offset": -.25, "Treble": .25}),

    ("23 Switchyard", "Hold a single bass note for 12 steps. Two clocks switch octaves and fifths.",
     {"Hardness": .33, "Bell": .42, "Tines": .32, "Tone bar": .20, "Beat": .18,
      "Treble": .51, "Decay": .96, "Release": .29, "Damper grip": .68,
      "Drive": .41, "Offset": .50, "Proximity": .39, "Pitch range": 3,
      "LFO 1 Wave": 4, "LFO 1 Sync": 5, "LFO 1 Polarity": 1,
      "LFO 1 > Pitch": .50, "LFO 1 > Treble": -.28, "LFO 1 > Offset": .23,
      "LFO 2 Wave": 4, "LFO 2 Sync": 4, "LFO 2 Polarity": 1,
      "LFO 2 > Pitch": 7/24, "LFO 2 > Proximity": .35, "LFO 2 > Drive": .26,
      "LFO 2 > Tines": .56, "Squeeze": .34},
     {"Hardness": .28, "Bell": .22}, {"Offset": -.32, "Treble": .26}),

    ("24 Starling", "Spread four notes above C4. Each key chatters at its own changing pitch.",
     {"Hardness": .62, "Bell": .76, "Tines": .96, "Tone bar": .95, "Beat": .97,
      "Treble": .61, "Decay": .80, "Release": .49, "Proximity": .32, "Offset": .52,
      "Pitch range": 1, "LFO 1 Wave": 5, "LFO 1 Sync": 9, "LFO 1 > Pitch": .93,
      "LFO 1 > Proximity": .39, "LFO 1 > Bell": .44, "LFO 1 > Level": -.18,
      "LFO 2 Wave": 5, "LFO 2 Rate": .46, "LFO 2 > Drive": .39,
      "LFO 2 > Treble": .47, "LFO 2 > Offset": -.44,
      "Env 1 Decay": .35, "Env 1 > Pitch": -.52, "Squeeze": .32},
     {"Hardness": .24, "Treble": .18}, {"Decay": .18, "Offset": .24}),
]

# 64 sixteenths at 120 BPM per sound. Start, end, velocity, then MIDI notes.
SCORES = {
    "17 Porcelain": [
        (0, 19, 69, 62, 65, 69, 76), (20, 23, 52, 77), (24, 29, 81, 72, 76),
        (30, 31, 45, 69), (32, 43, 87, 55, 62, 65, 71), (44, 46, 61, 74),
        (47, 60, 70, 60, 64, 67, 74)],
    "18 Ghost Bow": [
        (0, 14, 76, 50, 57, 65, 76), (16, 30, 82, 46, 53, 62, 69),
        (32, 42, 62, 48, 55, 62, 65), (44, 59, 87, 45, 55, 60, 64)],
    "19 Oil Drum": [
        (0, 2, 95, 50), (3, 4, 68, 62), (6, 9, 110, 65), (10, 11, 52, 64),
        (12, 14, 78, 60), (15, 16, 47, 57), (16, 18, 101, 50, 62),
        (19, 21, 74, 69), (22, 24, 106, 67), (25, 26, 67, 65), (28, 30, 86, 60, 64),
        (32, 34, 98, 50), (35, 36, 68, 62), (38, 42, 113, 65, 69), (43, 44, 58, 72),
        (44, 46, 79, 74), (47, 48, 46, 72), (48, 51, 108, 55, 67), (51, 53, 71, 65),
        (54, 56, 86, 64), (57, 61, 92, 50, 57, 62)],
    "20 Pole Shift": [
        (0, 23, 84, 38, 45), (24, 27, 60, 50), (28, 31, 94, 48),
        (32, 45, 106, 41, 48), (46, 48, 65, 43), (49, 60, 80, 38, 45, 53)],
    "21 Fault Line": [
        (0, 11, 98, 50), (14, 17, 77, 57), (20, 30, 91, 53),
        (32, 35, 60, 50), (36, 43, 102, 48), (46, 48, 68, 45), (49, 58, 112, 50)],
    "22 Ratchet": [
        (0, 15, 85, 50, 57), (16, 27, 69, 53, 60), (28, 30, 99, 65),
        (32, 47, 87, 55, 62), (48, 51, 65, 57), (52, 61, 94, 50, 62)],
    "23 Switchyard": [
        (0, 15, 93, 38), (16, 31, 82, 34), (32, 43, 99, 41),
        (44, 47, 66, 45), (48, 61, 101, 36)],
    "24 Starling": [
        (0, 7, 59, 76), (8, 15, 69, 69, 76), (16, 30, 79, 62, 65, 69, 76),
        (32, 35, 85, 79), (36, 38, 60, 77), (39, 43, 68, 72, 76),
        (44, 59, 84, 57, 64, 67, 74)],
}
