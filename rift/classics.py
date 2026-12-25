"""Broken Classics — original basses and leads, numbered after Six Families."""
from dataclasses import dataclass

from themes import Sound, pair
from touch import Gesture

ARCHIVE = 'RIFT-Classics.zip'


@dataclass(frozen=True, kw_only=True)
class Classic(Sound):
    origin: str


# Each M3 mapping changes the mechanism of the sound. Keep the pitch reference
# under the basses; let the lead voices go as far out of tune as they need to.
SOUNDS = [
    Classic('Bass', '19 Bootleg', 38, origin='808 sub',
        settings=pair(('Shapes', .014, 'warp', .035, .018), ('Fray', .82, 'fm', .19, .63, 18.87),
                      'phase', .001, -.018, 0, 'splice', 0, (.002, 2.24, .49, .22, .33),
                      **{'Sub': .88, 'Sub Tone': .23, 'A Cut': .52, 'Delay': 29}),
        gesture=Gesture('A clean falling boom. M3 tears the speaker cone while the sub keeps ringing.',
                (1, 82, 0, 36, {'Pitch': .38, 'A Cut': .26, 'A Edge': .055}),
                (226, 490, .11, -214, {'A Scan': .08, 'B Scan': -.61}),
                ('hold', 28, {'B Shape': .19}), ('tri', 2.7, {'B Edge': .27}),
                {'E1 > Pitch': .53, 'E1 > A Edge': .28, 'E1 > B to A': .087}, level=.32),
        rift={'A Edge': .59, 'Feedback': -.185, 'B to A': .17, 'A Cut': .32, 'E2 > Wet': .91}),

    Classic('Bass', '20 Battery Leak', 38, origin='Acid',
        settings=pair(('Shapes', .51, 'pulse', .012, .008), ('Pulse', .38, 'warp', .18, .19, 12),
                      'scan', .014, -.075, .018, 'mod', .012, (.002, .26, .66, .064, .29),
                      **{'A Filter': 5, 'A Res': .72, 'A Drive': .25, 'A Cut': .35,
                         'A Slope': 1, 'Sub': .19, 'Legato': 1, 'Glide': .086}),
        gesture=Gesture('An acid squelch grows a second set of teeth. M3 makes it bite in triplets.',
                (2, 147, .015, 62, {'A Cut': .35, 'A Shape': .12}),
                (134, 351, .09, -127, {'A Scan': .21, 'B Shape': .37}),
                ('saw', '1/16T', {'A Cut': .038}), ('tri', '1/4', {'B Scan': .29}),
                {'E1 > A Cut': .28, 'E1 Decay': .17, 'E1 > A Edge': .115, 'E1 > Wet': .27}),
        rift={'L1 > A Edge': .62, 'B to A': .78, 'A to B': -.79, 'L1 > A Cut': .385, 'A Cut': .21}),

    Classic('Bass', '21 Axle Grease', 38, origin='Reese',
        settings=pair(('Shapes', .50, 'warp', .07, .018, -.16), ('Shapes', .50, 'warp', .06, .016, .16),
                      'tz', .003, -.004, .45, 'diff', .006, (.012, .41, .84, .112, .51),
                      **{'Sub': .50, 'A Cut': .67, 'A Drive': .095, 'A Pan': -.52, 'B Pan': .52}),
        gesture=Gesture('Two saws rub against each other. M3 catches them in a grinding push and pull.',
                (7, 231, .05, 68, {'A Cut': .18, 'A Shape': .13}),
                (595, 675, .15, -243, {'A Scan': .31, 'B Scan': -.26}),
                ('sine', .68, {'Balance': .13}), ('tri', 2.17, {'B Shape': .088}),
                {'E1 > Wet': .6, 'E1 > A Edge': .26, 'E1 > A to B': -.086}),
        rift={'B to A': .56, 'A to B': -.46, 'L1 > B to A': .53, 'B Edge': .36, 'Wet': .51}),

    Classic('Bass', '22 Thumb War', 38, origin='FM slap',
        settings=pair(('Shapes', .027, 'fm', .044, .75), ('Chrome', .21, 'fm', .12, .59, 31.02),
                      'phase', 0, -.018, .012, 'ring', .005, (.0013, .48, .43, .071, .45),
                      **{'A Cut': .69, 'Sub': .23, 'Delay': 7}),
        gesture=Gesture('A wiry thumb pop turns into a steel cable whipping back. Hit hard for the second snap.',
                (1, 133, 0, 25, {'A Shape': .24, 'Pitch': .047, 'A Cut': .21}),
                (119, 97, .02, 52, {'A Scan': .135, 'B Edge': .19}),
                ('sine', 6.4, {'Pitch': .006}), ('hold', 10.8, {'B Scan': .14}),
                {'E1 > A Shape': .36, 'E2 > B to A': .28, 'E1 > Wet': .22}),
        rift={'A Shape': .51, 'A Edge': .185, 'B to A': .19, 'E2 > Wet': .84, 'A to B': -.27}),

    Classic('Bass', '23 Lockjaw', 38, origin='Dub wobble',
        settings=pair(('Shapes', .975, 'warp', .09, .043), ('Throat', .18, 'pulse', .12, .08, -12),
                      'scan', .12, -.05, .09, 'min', .09, (.006, .32, .86, .085, .42),
                      **{'Sub': .59, 'A Cut': .49, 'A Res': .48, 'A Slope': 1, 'A Drive': .11}),
        gesture=Gesture('A slow square wobble. M3 puts a fast, choking growl inside each opening.',
                (5, 161, 0, 51, {'A Cut': .16, 'B Scan': .54}),
                (44, 115, .13, -39, {'A Shape': .14, 'B Shape': .24}),
                ('sine', '1/4', {'A Cut': .26, 'Balance': .075}), ('tri', '1/16', {'B Scan': .36}),
                {'E1 > A Edge': .39, 'E1 > Wet': .32, 'E1 > A Cut': .19}),
        rift={'A Scan': -.53, 'B to A': .78, 'L2 > A Edge': .62, 'E2 > B to A': -.94, 'Feedback': .109}),

    Classic('Bass', '24 Knock Knock', 38, origin='Donk',
        settings=pair(('Hollow', .72, 'fm', .09, .896), ('Shapes', .075, 'pulse', .04, .06, 19.02),
                      'tz', .012, .006, .05, 'fold', .05, (.0012, .315, .39, .058, .46),
                      **{'A Cut': .65, 'Sub': .33, 'A Res': .21}),
        gesture=Gesture('A hollow offbeat knock. Turn M3 and it keeps answering in crooked little bursts.',
                (1, 96, .01, 24, {'A Shape': .29, 'Pitch': .16, 'A Cut': .26}),
                (3, 94, .02, -90, {'A Scan': .14, 'B Shape': .36}),
                ('square', '1/8', {'B Edge': .12}), ('hold', '1/16T', {'B Scan': .27}),
                {'E1 > A Shape': .22, 'E1 > B to A': .17, 'E1 > Pitch': .18}),
        rift={'E2 > Pitch': .54, 'E2 > A Shape': .67, 'L1 > B to A': .38, 'Wet': .78, 'A to B': -.41}),

    Classic('Lead', '25 Arc Flash', 62, origin='Hard sync',
        settings=pair(('Shapes', .52, 'pulse', .05, .112, 12), ('Pulse', .78, 'warp', .05, .037),
                      'tz', .013, .002, .07, 'splice', .008, (.003, .37, .75, .104, .47),
                      **{'Sync': 1, 'Sync Set': 0, 'A Cut': .79, 'Delay': 11}),
        gesture=Gesture('A climbing sync scream. M3 pulls it backwards through the reset until it spits sparks.',
                (94, 356, .045, 80, {'A Edge': .145, 'A Cut': .16}),
                (460, 520, .13, -119, {'A Shape': .23, 'B Scan': -.32}),
                ('sine', 5.6, {'Pitch': .011}), ('tri', 1.4, {'B Shape': .12}),
                {'E1 > A Edge': .115, 'E1 Attack': -.069, 'E1 > B to A': .14}),
        rift={'B to A': -.73, 'A Edge': .36, 'A to B': .21, 'E2 > A Edge': .39, 'Wet': .38}),

    Classic('Lead', '26 Riot Choir', 62, origin='Supersaw',
        settings=pair(('Shapes', .51, 'warp', .054, .027, -.081), ('Shapes', .49, 'pulse', .076, .01, .081),
                      'scan', .017, -.024, .43, 'xor', 0, (.005, .26, .87, .119, .65),
                      **{'Unison': 1, 'Width': .84, 'Spread': .42, 'A Cut': .81, 'A Drive': .084}),
        gesture=Gesture('A wide stack of saws. M3 shreds the middle while the two edges keep singing.',
                (6, 146, .03, 67, {'A Cut': .21, 'B Shape': .24}),
                (379, 544, .17, -194, {'A Scan': .165, 'B Scan': -.145}),
                ('tri', '1/8', {'A Shape': .065}), ('sine', 4.3, {'Balance': .096}),
                {'E1 > Wet': .32, 'E1 > A Edge': .25, 'E1 > B to A': .19}),
        rift={'Wet': .73, 'B to A': .89, 'A to B': -.77, 'Spread': .55, 'L1 > A Edge': .54}),

    Classic('Lead', '27 Dog Whistle', 62, origin='G-funk whistle',
        settings=pair(('Shapes', .017, 'fm', .056, .5, 12), ('Hollow', .77, 'fm', .18, .42, 24.09),
                      'phase', .001, -.007, .012, 'ring', .006, (.009, .24, .76, .082, .32),
                      **{'A Cut': .70, 'Glide': .155, 'Legato': 1}),
        gesture=Gesture('A sliding whistle catches a second voice. M3 stretches the vibrato into a siren.',
                (2, 149, 0, 38, {'Pitch': -.11, 'A Shape': .087}),
                (469, 237, .27, -243, {'B Scan': -.43, 'B Edge': .18}),
                ('sine', 5.25, {'Pitch': .014}), ('sine', .69, {'B Shape': .14}),
                {'E1 > Pitch': -.29, 'E1 > Wet': .22, 'E1 > A Shape': .13}, level=.35),
        rift={'L1 > Pitch': .37, 'L1 Hz': -2.26, 'Balance': .34, 'E2 > B to A': .36, 'B Tune': -5.15}),

    Classic('Lead', '28 Vacuum Leak', 62, origin='Hoover',
        settings=pair(('Pulse', .72, 'pulse', .29, .023, -12), ('Shapes', .53, 'warp', .14, .047, .135),
                      'xfm', .02, -.01, .34, 'splice', .09, (.004, .34, .78, .122, .56),
                      **{'Unison': 4, 'Spread': .53, 'Width': .87, 'A Cut': .78, 'Sub': .15}),
        gesture=Gesture('A pitch scoop sucks the note upwards. M3 reverses the dive and leaves the motor running.',
                (57, 318, 0, 76, {'Pitch': .57, 'A Cut': .22, 'A Shape': .23}),
                (270, 342, .12, -135, {'B Shape': .17, 'A Scan': -.41}),
                ('sine', 3.85, {'A Shape': .26}), ('tri', 7.27, {'Balance': .13}),
                {'E1 > Pitch': .25, 'E1 Decay': .19, 'E1 > B to A': .105}),
        rift={'E1 > Pitch': -1.43, 'L1 Hz': 19.8, 'B to A': .31, 'A to B': -.31, 'E2 > B Edge': .46}),

    Classic('Lead', '29 Glass Teeth', 62, origin='Trance pluck',
        settings=pair(('Shapes', .45, 'warp', .095, .021), ('Chrome', .27, 'fm', .091, .75, 12.06),
                      'phase', .003, .001, .14, 'mod', .018, (.0014, .41, .39, .176, .59),
                      **{'A Cut': .41, 'A Slope': 1, 'A Res': .34, 'Delay': 23}),
        gesture=Gesture('A glassy pluck. M3 breaks the tail into a fast cascade of bright, uneven splinters.',
                (1, 212, 0, 65, {'A Cut': .45, 'A Shape': .21}),
                (2, 69, .015, -62, {'B Shape': .14, 'B Scan': .23}),
                ('hold', '1/32', {'B Edge': .103}), ('tri', '1/8T', {'B Scan': .22}),
                {'E1 Decay': .221, 'E1 > A Edge': .24, 'E1 > A Cut': .16}),
        rift={'E2 > A Cut': .87, 'E2 > B to A': .76, 'L1 > A Scan': .46, 'Feedback': -.147, 'Wet': .42}),

    Classic('Lead', '30 Cart Crash', 62, origin='8-bit square',
        settings=pair(('Shapes', .99, 'pulse', .015, 0), ('Pulse', .65, 'pulse', .07, 0, 7.02),
                      'scan', .009, -.019, .011, 'xor', .008, (.0012, .132, .77, .034, .40),
                      **{'A Cut': .92, 'Delay': 3}),
        gesture=Gesture('A square-wave chirp. M3 jams the octave switch and corrupts every other pulse.',
                (1, 49, 0, 25, {'A Shape': .27, 'B Scan': .24}),
                (57, 113, .08, -135, {'B Shape': .31, 'B Scan': -.32}),
                ('square', '1/16', {'A Shape': .025}), ('hold', '1/32', {'B Edge': .11}),
                {'E1 > Wet': .46, 'E1 > Pitch': .29, 'E1 Decay': .033}, motion=.8),
        rift={'L1 > Pitch': .3125, 'Pitch': 6, 'Wet': .94, 'L2 > A Shape': .74, 'B to A': .68}),
]


def validate():
    assert len(SOUNDS) == len({s.origin for s in SOUNDS}) == 12
    assert len({tuple(sorted(s.rift.items())) for s in SOUNDS}) == 12
    for n, sound in enumerate(SOUNDS, 19):
        assert sound.name.startswith(f'{n:02} ')
        assert (sound.family, sound.key) == (('Bass', 38) if n < 25 else ('Lead', 62))
        assert sound.gesture.velocity and 1 <= len(sound.rift) <= 5
        assert {'Volume', 'Velocity', 'Sustain'}.isdisjoint(sound.rift)


def guide():
    lines = ['# RIFT · Broken Classics', '', 'Twelve original patches for RIFT 0.4. No samples required.',
             'Back up your patches before copying. With RIFT 0.4 installed, copy just the patches.',
             'These follow Six Families and use different filenames from the 34 reference patches.', '',
             'Hold one note. Move M3 Rift from zero to halfway, then all the way and back.',
             'Try short accents at halfway. Use pressure to push the two oscillators together.',
             'M1 Scan, M2 Bite, M4 Tone, M5 Motion and M6 Skew keep their usual mappings.']
    for sound in SOUNDS:
        if sound.name[:2] in ('19', '25'):
            lines += ['', f'## {sound.family} · MIDI {sound.key}', '']
        lines.append(f'- **{sound.name}** ({sound.origin}) — {sound.gesture.description}')
    return '\n'.join(lines)+'\n'
