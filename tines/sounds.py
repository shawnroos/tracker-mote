"""TINES 0.1.0: ordered patches. Names are the native editor labels.
Each entry: name, playing note, base settings, velocity offsets, pressure offsets.
"""
SOUNDS = [
    ("01 Stage 77", "Direct, balanced tines. Try soft and hard G3 back to back.",
     {"Bell": .44, "Hardness": .40},
     {"Hardness": .12, "Bell": .16}, {"Treble": .19, "Drive": .14}),

    ("02 Night Ferry", "The lighter stereo take: shallow chorus and a slow pan.",
     {"Chorus": .24, "Rate": .32, "Depth": .33, "Delay": .12, "Dirt": .63,
      "Tremolo": .27, "Speed": .29, "Stereo": .93, "Lamp grit": 0, "Bell": .48},
     {"Bell": .09}, {"LFO > pitch": .16, "Treble": .17}),

    ("03 Suitcase", "Warm cabinet with a deep left-right pulse. Hold a wide chord.",
     {"Suitcase": 1, "Preamp": .44, "Tremolo": .68, "Speed": .34, "Stereo": 1,
      "Chop": .45, "Lamp grit": .39, "Drive": .13, "Bell": .42},
     {"Drive": .23, "Hardness": .10}, {"Drive": .28, "Treble": .23}),

    ("04 Felt Room", "Round, quiet attack. The top opens slowly under a held melody.",
     {"Hardness": .15, "Treble": .44, "Bell": .17, "Proximity": .27, "Dynamics": .65,
      "Tone bar": .61, "Key knock": .025, "Key return": .035, "Env > tone": .16,
      "Env decay": .43, "Decay": .63, "Release": .43},
     {"Bell": .23, "Treble": .19}, {"Hardness": .17, "Treble": .28}),

    ("05 Pocket", "Short dampers and a bright snap. Leave gaps between the stabs.",
     {"Hardness": .57, "Treble": .38, "Bell": .47, "Decay": .09, "Release": .045,
      "Damper grip": .90, "Tone bar": .16, "Env > tone": .98, "Env decay": .12,
      "Squeeze": .40, "Attack": .58, "Recovery": .13, "Offset": .62},
     {"Proximity": .20, "Bell": .24}, {"Treble": .30, "Release": .21}),

    ("06 Sunday", "Singing upper voices over a sustained cabinet tone. Try Human at 50%.",
     {"Suitcase": .73, "Preamp": .37, "Tone bar": .74, "Beat": .64, "Decay": .78,
      "Release": .54, "Damper grip": .36, "Bell": .37, "Tremolo": .22,
      "Speed": .18, "Stereo": .35, "Squeeze": .33, "LFO rate": .71},
     {"Treble": .21, "Hardness": .19}, {"LFO > pitch": .42, "Drive": .21}),

    ("07 Redline", "Close pickup and hot preamp. Hit low octaves hard for growl.",
     {"Proximity": .69, "Offset": .63, "Hardness": .66, "Drive": .53, "Bell": .29,
      "Dynamics": .93, "Suitcase": .82, "Preamp": .65, "Release": .17,
      "Squeeze": .38, "Attack": .42, "Recovery": .22},
     {"Proximity": .15, "Drive": .22}, {"Drive": .26, "Treble": .20}),

    ("08 Cut Glass", "A hard tip and a long bell. Play single notes above middle C.",
     {"Hardness": .80, "Proximity": .26, "Offset": .37, "Treble": .74, "Bell": .71,
      "Tone bar": .83, "Beat": .79, "Decay": .86, "Release": .53,
      "Chorus": .17, "Rate": .22, "Depth": .27, "Dirt": .16, "Env > tone": .72},
     {"Bell": .27, "Treble": .13}, {"Proximity": .31, "Drive": .19}),

    ("09 Undertow", "Dark stereo chorus. The tine shimmers while the chord decays.",
     {"Chorus": .61, "Rate": .39, "Delay": .34, "Depth": .66, "Dirt": .76,
      "Treble": .52, "Hardness": .37, "Beat": .74, "Release": .45,
      "LFO rate": .23, "LFO > tone": .45, "Bell": .34},
     {"Bell": .25, "Treble": .18}, {"LFO > tone": .38, "LFO > pitch": .20}),

    ("10 Chopper", "Fast lamp tremolo with a narrow image. Let the pulse set the rhythm.",
     {"Tremolo": .88, "Speed": .68, "Chop": .92, "Lamp grit": .79, "Stereo": .09,
      "Suitcase": .47, "Preamp": .31, "Release": .23, "Dynamics": .51,
      "Treble": .44, "Drive": .34},
     {"Hardness": .27, "Treble": .26}, {"Proximity": .29, "Drive": .24}),

    ("11 Splice", "A worn reel: slow pitch drift, soft peaks and a dark top.",
     {"Tape drive": .63, "Wear": .83, "Hardness": .32, "LFO rate": .19,
      "LFO > pitch": .31, "LFO > tone": .30, "Treble": .41, "Release": .27,
      "Env > tone": .70, "Env decay": .22, "Key return": .035},
     {"Hardness": .22, "Drive": .23}, {"LFO > pitch": .28, "Treble": .28}),

    ("12 Last Train", "A slow swell into a wide, compressed tail. Try rolled chords.",
     {"Tone bar": .88, "Beat": .88, "Decay": .81, "Release": .66,
      "Damper grip": .24, "Env > tone": .04, "Env decay": .57,
      "Hardness": .29, "Treble": .63, "LFO rate": .14, "LFO > pitch": .14,
      "Chorus": .48, "Rate": .20, "Depth": .62, "Tremolo": .32, "Speed": .09,
      "Tape drive": .16, "Wear": .39, "Squeeze": .53, "Recovery": .65},
     {"Bell": .26, "Treble": .18}, {"LFO > pitch": .21, "Treble": .18}),

    ("13 Tine Bloom", "A soft attack opens into a hanging bell. Try Env 2 > Treble.",
     {"Bell": .41, "Tines": .44, "Treble": .32, "Decay": .71, "Release": .48,
      "Env 1 Decay": .31, "Env 1 > Tines": .54, "Env 1 > Bell": .38,
      "Env 2 Attack": .20, "Env 2 Decay": .31, "Env 2 Sustain": .23,
      "Env 2 > Treble": .61, "Env 2 > Decay": -.26},
     {"Hardness": .23, "Proximity": .16}, {"Treble": .17, "Tines": .25}),

    ("14 Answer Back", "The pickup moves into the strike, then pulls away.",
     {"Offset": .59, "Proximity": .32, "Drive": .14, "Treble": .53, "Decay": .70,
      "Env 2 Shape": 1, "Env 2 Attack": .18, "Env 2 Decay": .32,
      "Env 2 > Proximity": .55, "Env 2 > Offset": -.30, "Env 2 > Drive": .28,
      "Env 1 > Pitch": .34, "Env 1 Decay": .12, "Squeeze": .30},
     {"Hardness": .19, "Bell": .14}, {"Drive": .18, "Treble": .20}),

    ("15 Pendulum", "Four-step pulse with slow independent pitch and pickup drift.",
     {"Decay": .77, "Release": .53, "Treble": .56, "Bell": .38,
      "LFO 1 Sync": 5, "LFO 1 > Level": -.19, "LFO 1 > Treble": .24,
      "LFO 2 Rate": .25, "LFO 2 > Pitch": .27, "LFO 2 > Offset": .10},
     {"Hardness": .17, "Bell": .24}, {"Proximity": .17, "Treble": .13}),

    ("16 Cut Steps", "Looping pluck with stepped pickup changes. Hold a chord.",
     {"Decay": .81, "Treble": .32, "Release": .46, "Suitcase": .32,
      "Env 1 Loop": 1, "Env 1 Attack": .07, "Env 1 Decay": .20,
      "Env 1 > Treble": .59, "Env 1 > Drive": .26, "Env 1 > Level": .19,
      "LFO 2 Wave": 5, "LFO 2 Sync": 8, "LFO 2 > Proximity": .29,
      "LFO 1 Wave": 4, "LFO 1 Sync": 6, "LFO 1 > Level": .19, "Squeeze": .35},
     {"Hardness": .16, "Bell": .22}, {"Drive": .25, "Offset": .13}),
]
