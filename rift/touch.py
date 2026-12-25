"""RIFT performance bank. All changes live in native patch fields.

Env times in milliseconds; negative release selects looping. LFO rates in Hz or
Tracker divisions. Velocity changes are additive at 127, in editor units. A send
such as 'E1 > Wet' moves the envelope depth, not the resting wet level.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Gesture:
    description: str
    strike: tuple
    follow: tuple
    pulse: tuple
    drift: tuple
    velocity: dict
    level: float = .46
    motion: float = .78
    expression: dict = field(default_factory=dict)

    def settings(self, params):
        # Clear inherited sends, including the nonzero engine defaults.
        out = {p['name']: 0 for p in params if ' > ' in p['name']}
        out.update({'Motion': self.motion, 'Velocity': self.level})
        for source, envelope in [('E1', self.strike), ('E2', self.follow)]:
            a, d, s, r, routes = envelope
            out.update({source+' Attack': max(.001001, a/1000), source+' Decay': d/1000,
                        source+' Sustain': s, source+' Release': abs(r)/1000,
                        source+' Loop': int(r < 0)})
            out.update({source+' > '+dest: depth for dest, depth in routes.items()})
        for source, oscillator in [('L1', self.pulse), ('L2', self.drift)]:
            wave, rate, routes = oscillator
            out[source+' Wave'] = ('sine','tri','saw','square','hold').index(wave)
            out[source+' Retrig'] = 1
            out[source+' Clock'] = 0
            if isinstance(rate, str):
                out[source+' Clock'] = ('free','1/1','1/2','1/4','1/8','1/8T','1/16',
                                       '1/16T','1/32','1/64').index(rate)
            else:
                out[source+' Hz'] = rate
            out.update({source+' > '+dest: depth for dest, depth in routes.items()})
        out.update(self.expression)
        return out


def filter_study(description):
    return Gesture(description,
        (4, 172, .07, 80, {'A Cut': .15, 'A Edge': .095}),
        (359, 530, .19, -129, {'A Scan': .47, 'B Scan': -.29}),
        ('tri', .56, {'A Cut': .32}), ('sine', 3.4, {'B Shape': .12}),
        {'A Drive': .14, 'E1 Decay': .095},
        expression={'VxE1 > A Cut': .27, 'Rand > A Scan': .11})


GESTURES = {
    '01 Jaw Trap': Gesture('Hit harder for a sharper bite. Hold for a second, slower jaw movement.',
        (2, 78, .04, 48, {'A Edge': .13, 'A Cut': .29}),
        (218, 380, .13, 90, {'A Scan': .59, 'B Scan': -.41}),
        ('tri', '1/8', {'B to A': .10}), ('sine', .69, {'A Shape': .14}),
        {'E1 > A Edge': .49, 'Wet': .26, 'L1 > B to A': .19}),
    '02 Drill Press': Gesture('A hard strike spins up the sync teeth. The motor then sinks into a fast chatter.',
        (2, 124, .05, 52, {'A Edge': .08, 'Pitch': .17}),
        (94, 490, .42, 82, {'B to A': .35, 'A Cut': .23}),
        ('saw', '1/16', {'A Scan': .24}), ('tri', 13.2, {'A Edge': .038}),
        {'E1 > A Edge': .32, 'A to B': -.23, 'L2 > A Edge': .088}),
    '03 Wire Bite': Gesture('Velocity stretches the pitch snap and brings out the metallic XOR attack.',
        (1, 39, 0, 18, {'Pitch': .14, 'A Shape': .25}),
        (9, 148, .08, 52, {'A Scan': .62, 'Wet': -.31}),
        ('sine', 19.3, {'A Edge': .12}), ('hold', 32, {'B to A': .085}),
        {'E1 > Pitch': .65, 'E1 Decay': .049, 'B to A': .26}, .61),
    '04 Wrong Mouth': Gesture('A harder note opens the vowel wider. The two throats move past each other.',
        (16, 260, .12, 65, {'A Scan': .16, 'B Scan': -.32}),
        (348, 512, .14, -148, {'B Scan': .43, 'A to B': .41}),
        ('sine', .84, {'A Scan': .24}), ('hold', '1/8T', {'Wet': .11}),
        {'E1 > A Scan': .55, 'E2 Attack': -.23, 'L2 > Wet': .21}),
    '05 Glass Wasp': Gesture('The attack flicks upward. High velocity adds a fast flutter to the wings.',
        (3, 62, 0, 48, {'Pitch': .09, 'A Shape': .16}),
        (175, 640, .54, 170, {'B Edge': .36, 'A Scan': .45}),
        ('tri', 8.7, {'B to A': .063}), ('sine', 24.1, {'Wet': .17}),
        {'E1 > A Shape': .38, 'L1 > B to A': .21, 'B Edge': .13}, .51),
    '06 Ratchet': Gesture('A forceful strike engages more teeth. The two clocks chop and shift the comparison.',
        (1, 90, 0, 26, {'A Edge': .20, 'B to A': .24}),
        (12, 93, .05, -34, {'B Edge': .29}),
        ('square', '1/16', {'Wet': -.24, 'A Cut': .32}), ('saw', '1/8T', {'B Scan': .52}),
        {'Wet': .29, 'E1 > A Edge': .41, 'L1 > Wet': -.41}),
    '07 Heat Sink': Gesture('Hard hits drop further in pitch. The folded top recedes to expose the sub.',
        (1, 24, 0, 18, {'Pitch': .19, 'A Edge': .26}),
        (5, 394, .07, 81, {'A Cut': .21, 'Wet': .40}),
        ('sine', 2.25, {'A Scan': .13}), ('tri', 5.4, {'A to B': .059}),
        {'E1 > Pitch': .78, 'E2 Decay': .27, 'L2 > A to B': .12}, .58),
    '08 Swarf': Gesture('A short shower of filings. Play harder to lengthen it and roughen the feedback.',
        (1, 41, 0, 26, {'Wet': -.31, 'B to A': -.35}),
        (8, 94, 0, 34, {'B Scan': -.48, 'A Scan': .58}),
        ('hold', 47, {'A to B': .19}), ('saw', 22, {'Balance': .21}),
        {'Decay': .16, 'Feedback': .23, 'L1 > A to B': .35}, .60),
    '09 Split Tongue': Gesture('The first tongue strikes on the left. Velocity decides how far the reply crosses right.',
        (5, 123, .04, 80, {'Balance': -.52, 'A Scan': -.47}),
        (206, 331, .22, 90, {'Balance': .14, 'B Shape': .37}),
        ('tri', '1/4', {'B Edge': .13}), ('sine', .56, {'A to B': .17}),
        {'E2 > Balance': .38, 'B to A': .26, 'L1 > B Edge': .15}),
    '10 Broken Radar': Gesture('Hard attacks steepen the pitch ramp and scatter the returning signal.',
        (4, 91, .02, 32, {'B to A': .45}),
        (126, 176, .06, -97, {'Wet': -.44, 'A Scan': .57}),
        ('saw', '1/8T', {'Pitch': .044}), ('hold', '1/16', {'A Shape': .12}),
        {'L1 > Pitch': .36, 'L2 > A Shape': .28, 'A to B': -.33}),
    '11 Clang Skin': Gesture('Strike harder for a longer metallic ring. Both LFOs act during the short impact.',
        (1, 28, 0, 20, {'B Shape': .17, 'Pitch': .11}),
        (7, 83, 0, 31, {'A to B': .44, 'B Scan': -.57}),
        ('sine', 41, {'B Edge': .082}), ('tri', 29, {'B to A': .064}),
        {'Decay': .31, 'E1 > B Shape': .63, 'E2 > A to B': .42}, .58),
    '12 Chain Saw': Gesture('The teeth catch first. Lean in for a wider sync sweep and more uneven running.',
        (8, 237, .19, 79, {'A Edge': .09, 'A Cut': .16}),
        (370, 584, .6, 92, {'B Edge': .42, 'A Scan': .51}),
        ('saw', 5.27, {'A Edge': .056}), ('hold', 12.3, {'B to A': .072}),
        {'E1 > A Edge': .43, 'L2 > B to A': .16, 'B Shape': .34}),
    '13 Fault Line': Gesture('Soft attacks stay pitched. A hard strike briefly cracks the wave, then leaves a moving tone.',
        (2, 122, 0, 44, {'B to A': .015}),
        (236, 392, .08, 92, {'A Scan': -.36}),
        ('sine', .38, {'A Scan': .075}), ('tri', 4.07, {'A Scan': .025}),
        {'E1 > B to A': .57, 'E1 Decay': .18, 'L2 > A Scan': .10}, .43, .66),
    '14 Low Throat': Gesture('A low vowel opens into a growl. Harder strikes bring the second vowel in earlier.',
        (13, 174, .09, 77, {'B to A': .17, 'B Scan': .46}),
        (490, 650, .41, 141, {'A Scan': .56, 'A to B': -.31}),
        ('sine', .63, {'A Scan': .22}), ('sine', 5.1, {'B to A': .09}),
        {'E2 Attack': -.39, 'Feedback': .112, 'L2 > B to A': .21}, .47),
    '15 Chain Dog': Gesture('A quick lunge settles into a pulsing growl. Play harder to speed up the pulse.',
        (3, 105, .04, 61, {'A Edge': .17, 'Wet': .28}),
        (168, 270, .31, -105, {'A to B': -.27}),
        ('tri', 2.4, {'B to A': .23, 'A Edge': .083}), ('sine', .59, {'A Scan': .24}),
        {'L1 Hz': 4.8, 'E1 > A Edge': .21, 'Feedback': -.14}),
    '16 Cavern': Gesture('The first rumble gives way to a slower wave of cross-FM. Harder notes reach it sooner.',
        (28, 542, .06, 165, {'A Scan': .48}),
        (940, 870, .59, 218, {'A to B': -.15, 'B to A': .23}),
        ('sine', .32, {'B Scan': .32}), ('tri', .77, {'Wet': .14}),
        {'E2 Attack': -.73, 'E2 > B to A': .24, 'Feedback': .079}, .42),
    '17 Hot Mic': Gesture('A hard note bites into its own phase. The second envelope draws the two waves together.',
        (8, 196, .08, 107, {'B to A': .048, 'A Scan': .38}),
        (430, 540, .46, 180, {'Wet': .37, 'B Scan': .44}),
        ('sine', .41, {'A Scan': .13}), ('sine', 5.38, {'A to B': .029}),
        {'E1 > B to A': .28, 'Feedback': -.14, 'L2 > A to B': .073}),
    '18 Half Rate': Gesture('Velocity drives the initial FM burst. The half-speed modulator keeps its tuning as the wave moves.',
        (2, 106, .03, 38, {'A Shape': .09}), (317, 540, .26, 88, {'A Scan': .62}),
        ('tri', 1.45, {'A Scan': .19}), ('sine', 6.2, {'A Shape': .064}),
        {'E1 > A Shape': .56, 'A Shape': .20, 'L2 > A Shape': .088}),
    '19 Torn Pulse': Gesture('Push harder for a short burst of sync. Pulse width keeps shifting after the attack.',
        (4, 152, .05, 69, {'A Edge': .10}), (203, 416, .33, 83, {'A Shape': .58}),
        ('saw', '1/8', {'A Scan': .21}), ('sine', 3.9, {'A Shape': .17}),
        {'A Edge': .153, 'E1 > A Edge': .42, 'L1 > A Scan': .26}),
    '20 Buckle': Gesture('Hard hits fold the front of the note. A slower bend turns the wave back on itself.',
        (5, 170, .04, 71, {'A Edge': .094}), (460, 505, .25, -128, {'A Shape': .68}),
        ('sine', .66, {'A Scan': .24}), ('tri', 4.8, {'A Edge': .054}),
        {'E1 > A Edge': .48, 'A Shape': .24, 'L2 > A Edge': .17}),
    '21 Bite Back': Gesture('Velocity feeds the last sample into the next. Two overlapping scans push the feedback in and out of lock.',
        (7, 190, .08, 78, {'A Scan': .38}), (380, 462, .18, -137, {'A Scan': .44}),
        ('tri', 1.71, {'A Scan': .16}), ('sine', 7.29, {'A Scan': .062}),
        {'Feedback': .145, 'E2 Attack': -.26, 'L2 > A Scan': .095}, .44),
    '22 Maw': Gesture('Play softly for a moving vowel. Dig in for a folded attack, then a second bite from the sync oscillator.',
        (6, 140, .06, 72, {'A Edge': .07, 'B Scan': -.46}),
        (390, 526, .22, 108, {'B Edge': .095, 'A Scan': .62}),
        ('sine', .82, {'A Shape': .24, 'B Scan': -.22}), ('tri', 4.7, {'B Shape': .21}),
        {'E1 > A Edge': .52, 'E2 > B Edge': .42, 'L2 > B Shape': .31, 'A Shape': .26}, .42),
    '23 Rat King': Gesture('A fast pitch pull gives way to two oscillators chasing each other. Velocity sets the strength of the return path.',
        (3, 98, .06, 60, {'B to A': .23}), (230, 482, .29, 96, {'A to B': -.24}),
        ('sine', 1.37, {'A Scan': .21}), ('hold', '1/8T', {'B Scan': .18}),
        {'A to B': -.31, 'E1 > B to A': .41, 'L2 > B Scan': .34}),
    '24 Kickback': Gesture('A harder strike reverses the wave more violently. A slow return and a fast wobble keep it moving.',
        (2, 76, .015, 40, {'B to A': .19}), (129, 370, .14, -104, {'A Scan': .55}),
        ('tri', 1.4, {'A to B': .11}), ('sine', 7.7, {'B to A': .063}),
        {'E1 > B to A': .64, 'A to B': -.21, 'L2 > B to A': .14}),
    '25 Splinter': Gesture('A light tap keeps the pitch intact. A hard one cracks it into phase noise that clears on the decay.',
        (1, 74, 0, 35, {'B to A': .035}), (76, 410, .025, 96, {'A to B': .083}),
        ('tri', .92, {'A Scan': .31}), ('hold', 12.3, {'B Scan': .13}),
        {'E1 > B to A': .63, 'E2 > A to B': .31, 'E1 Decay': .14}, .50),
    '26 Rip Tide': Gesture('Both read heads sweep in opposite directions. Play harder to send them further across the tables.',
        (13, 197, .04, 94, {'A Scan': .48, 'B Scan': -.32}),
        (610, 530, .19, -168, {'B to A': .30, 'A to B': -.29}),
        ('sine', .49, {'A Scan': .22, 'B Scan': -.21}), ('tri', 3.13, {'A to B': .11}),
        {'B to A': .42, 'E2 > A to B': -.33, 'L2 > A to B': .19}),
    '27 Snap Jaw': Gesture('Velocity folds the attack. Each note starts from a different part of the table.',
        (2, 127, .02, 51, {'A Edge': .055}), (292, 450, .12, 92, {'A Shape': .48}),
        ('sine', 1.1, {'A Scan': .14}), ('tri', 5.1, {'A Shape': .06}),
        {'E1 Decay': .10, 'A Shape': .13},
        expression={'VxE1 > A Edge': .79, 'Rand > A Scan': .32}),
    '28 Undertow': Gesture('A harder strike pulls the return path backwards after the first vowel.',
        (8, 230, .06, 71, {'B Scan': -.39}), (384, 485, .14, 98, {'A Scan': .54}),
        ('tri', .78, {'B to A': .092}), ('sine', 3.8, {'A Scan': .11}),
        {'B to A': .19, 'E2 Attack': -.16},
        expression={'VxE2 > A to B': -.74, 'Rand > B Scan': .27}),
    '29 Loose Pins': Gesture('The attack scatters into phase noise. Each new strike shifts the modulation balance.',
        (2, 82, 0, 38, {'B to A': .013}), (149, 281, .05, 82, {'B Scan': .37}),
        ('tri', 2.1, {'A Scan': .13}), ('sine', 6.2, {'A to B': .036}),
        {'A Scan': .19, 'E2 Decay': .27},
        expression={'VxE1 > B to A': .58, 'VxE2 > A to B': -.31,
                    'Rand > B to A': .13, 'Rand > A Scan': -.28}),
    '30 Overload': filter_study('Ladder: the driven low-pass closes over the sharp attack.'),
    '31 Wire Rack': filter_study('Comb+: positive feedback reinforces a series of evenly spaced harmonics.'),
    '32 Hollow Wire': filter_study('Comb-: reversing the feedback shifts the peaks halfway between the Comb+ peaks.'),
    '33 Dictation': filter_study('Vowel: three resonances move together. Turn Tone to reach the U and I extremes.'),
    '34 Phase Sink': filter_study('Phaser: four moving notches cut through the harmonics.'),
}
