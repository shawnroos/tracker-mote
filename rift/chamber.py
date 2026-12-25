"""Chamber Damage. Strike, bow and breath at rest; unstable partials under the fingers."""
from dataclasses import dataclass

from tables import NAMES
from themes import Sound, pair
from touch import Gesture

ARCHIVE = 'RIFT-Chamber.zip'


@dataclass(frozen=True, kw_only=True)
class Instrument(Sound):
    model: str


# The hammer is much shorter than the string. The strike stays short even as the tail breaks up.
PIANOS = [
    Instrument('Piano', '43 Felt Tip', 57, model='Felt upright',
        settings=pair(('Hammer', .016, 'warp', .018, .006), ('Hammer', .065, 'fm', .028, .505, .051),
                      'phase', .001, 0, .27, 'diff', 0, (.004, 1.83, .129, .189, .435),
                      **{'A Cut': .62, 'Key Track': .52, 'A Pan': -.32, 'B Pan': .39, 'Delay': 31}),
        gesture=Gesture('The upright reels like a failing tape motor. The pitch drags down as the felt swallows the top end.',
                (1, 39, 0, 17, {'A Scan': .095, 'A Cut': .065, 'Pitch': .004}),
                (3, 644, 0, 146, {'B Scan': .085, 'A Scan': .061, 'A Cut': .069}),
                ('sine', 1.57, {'Balance': .046}), ('tri', .65, {'B Edge': .014}),
                {'E1 > A Edge': .124, 'E1 > B to A': .037, 'E2 > A Scan': .057}, level=.54),
        scan={'A Scan': .36, 'L2 > A Scan': .45, 'B Scan': .32},
        bite={'A Edge': .21, 'L1 > A Shape': .55, 'Feedback': -.082, 'L1 > Wet': .71, 'Sustain': .294},
        rift={'L1 > Pitch': .36, 'L1 Hz': -.38, 'Pitch': -8, 'L1 > A Cut': .435, 'A Cut': -.13}),
    Instrument('Piano', '44 Nine Foot', 50, model='Concert grand',
        settings=pair(('Hammer', .068, 'fm', .045, .501), ('Hammer', .036, 'warp', .016, .009, 12.034),
                      'tz', .001, -.002, .163, 'ring', .006, (.002, 2.85, .155, .284, .415),
                      **{'A Cut': .71, 'Key Track': .46, 'A Pan': -.21, 'B Pan': .47, 'Sync': 3, 'Sync Set': 0}),
        gesture=Gesture('The octave string runs backwards on alternate cycles. Ring modulation pulls a low, beating bell out of the grand.',
                (2, 56, 0, 38, {'Pitch': .006, 'A Scan': .087, 'A Cut': .16}),
                (5, 1070, .014, 203, {'A Scan': .077, 'Balance': .121, 'B Scan': .047}),
                ('sine', 1.12, {'B Shape': .038}), ('tri', .62, {'A Edge': .004}),
                {'E1 > A Shape': .174, 'E1 > A Scan': .088, 'E2 > Balance': .093}, level=.56),
        scan={'A Scan': .27, 'B Scan': .47, 'L1 > B Scan': .31},
        bite={'Wet': .87, 'B Tune': -16.9, 'A Shape': .14, 'B Edge': .085, 'Sustain': .17},
        rift={'Sync Set': .984, 'B to A': .124, 'L2 > B to A': .18, 'L1 > Wet': .46, 'Rand > B Shape': .18}),
    Instrument('Piano', '45 Loose Tack', 62, model='Saloon piano',
        settings=pair(('Hammer', .132, 'pulse', .033, .014, -.061), ('Hammer', .114, 'fm', .063, .756, .128),
                      'scan', .019, -.024, .41, 'xor', 0, (.0014, 1.32, .16, .133, .49),
                      **{'A Cut': .796, 'A Pan': -.47, 'B Pan': .51}),
        gesture=Gesture('Loose tuning pins jump in uneven steps. The two strings turn into short bursts of digital crackle.',
                (1, 56, 0, 23, {'A Scan': .127, 'A Shape': .175, 'B Shape': .116}),
                (3, 392, .02, 94, {'A Scan': .072, 'B Scan': .103}),
                ('hold', 8.3, {'B Edge': .008}), ('sine', 2.34, {'Balance': .064}),
                {'E1 > A Edge': .073, 'E1 > Wet': .072, 'E1 > B Shape': .129}, level=.49),
        scan={'A Scan': .41, 'L1 > B Scan': .71, 'Rand > A Scan': .19},
        bite={'Wet': .88, 'A Shape': .69, 'B to A': .79, 'L1 > A Edge': .34, 'Sustain': .22},
        rift={'L1 > Pitch': .42, 'L1 Hz': 15.8, 'L1 > A Cut': .94, 'A Cut': -.32, 'L1 > Wet': -.76}),
    Instrument('Piano', '46 Milk Teeth', 72, model='Toy piano',
        settings=pair(('Hammer', .084, 'fm', .12, .811), ('Chrome', .188, 'warp', .11, .044, 19.29),
                      'phase', .009, -.013, .082, 'mod', .019, (.0012, .86, .107, .117, .54),
                      **{'A Cut': .823, 'Delay': 14, 'A Res': .18}),
        gesture=Gesture('A toy piano winds up into a mechanical ratchet. Each rising tooth ends with a different metallic click.',
                (1, 82, 0, 30, {'A Shape': .087, 'A Scan': .165, 'Pitch': .018}),
                (2, 326, .02, 74, {'Balance': .21, 'B Scan': .31}),
                ('saw', 2.1, {'A Edge': .011}), ('hold', 14.21, {'B Shape': .061}),
                {'E1 > B to A': .057, 'E1 > A Shape': .108, 'E2 > Balance': .11}, level=.47),
        scan={'A Scan': .49, 'B Scan': .24, 'L1 > A Scan': -.44},
        bite={'Wet': .47, 'A Shape': .33, 'L2 > B to A': .15, 'B Tune': -8.65, 'Sustain': .43},
        rift={'L1 Hz': 8.7, 'L1 > Pitch': .29, 'L1 > A Cut': .56, 'A Cut': -.28, 'L2 > Wet': .48}),
]

STRINGS = [
    Instrument('Strings', '47 Wolf Note', 48, model='Solo cello',
        settings=pair(('Bow', .057, 'warp', .051, .021), ('Hollow', .32, 'fm', .089, .49, .041),
                      'tz', .014, -.026, .17, 'min', .045, (.091, .32, .84, .17, .445),
                      **{'A Cut': .654, 'A Res': .244, 'Key Track': .32, 'Delay': 22}),
        gesture=Gesture('The cello bucks in triplets. A second string an octave down pushes the bow through zero and back.',
                (17, 177, 0, 61, {'A Scan': .128, 'Pitch': -.014, 'B to A': .029}),
                (431, 716, .18, -135, {'A Shape': .079, 'A Cut': .112, 'A Scan': .067}),
                ('sine', 5.09, {'Pitch': .012, 'A Scan': .016}), ('tri', '1/8T', {'B Shape': .035}),
                {'E1 > A Edge': .186, 'E1 > B to A': .059, 'E1 > A Cut': .18}, level=.42),
        scan={'A Scan': .42, 'VxE2 > A Scan': .56, 'B Scan': -.26},
        bite={'B Tune': -12.04, 'B to A': .43, 'A to B': -.285, 'Wet': .48},
        rift={'L2 > B to A': .72, 'L2 > A Cut': -.58, 'A Cut': -.26, 'L2 > A Edge': .41, 'VxE2 > A to B': .38}),
    Instrument('Strings', '48 Red Rosin', 69, model='Solo violin',
        settings=pair(('Bow', .124, 'pulse', .049, .012), ('Fray', .41, 'fm', .084, .614, 12.19),
                      'phase', .004, -.008, .026, 'splice', .025, (.061, .31, .81, .131, .475),
                      **{'A Cut': .795, 'Key Track': .29, 'Delay': 4}),
        gesture=Gesture('Bow hair catches and releases at random. Flecks of noise cut holes in the violin until only the scrape is left.',
                (9, 153, .01, 68, {'Pitch': -.028, 'A Scan': .087, 'Balance': .087}),
                (395, 674, .27, -172, {'A Scan': .075, 'A Shape': .081}),
                ('sine', 5.92, {'Pitch': .016}), ('hold', 37.2, {'B Scan': .33, 'B Shape': .128}),
                {'E1 > B to A': .031, 'E1 > A Edge': .088, 'E1 > A Cut': .135}, level=.395),
        scan={'A Scan': .46, 'L2 > A Scan': .61, 'B Scan': .38, 'Rand > B Scan': -.34},
        bite={'A Shape': .81, 'A Edge': .43, 'Wet': .75, 'A Cut': .15},
        rift={'L2 > Wet': .86, 'L2 > A Edge': .76, 'B to A': .26, 'A to B': -.32, 'L2 Hz': 34.6}),
    Instrument('Strings', '49 Gut Punch', 55, model='Pizzicato',
        settings=pair(('Bow', .027, 'fm', .046, .495), ('Hammer', .091, 'warp', .045, .018, 12.041),
                      'scan', .028, -.015, .176, 'fold', .014, (.002, .472, .085, .113, .51),
                      **{'A Cut': .474, 'A Res': .28, 'Key Track': .48, 'Delay': 46}),
        gesture=Gesture('The pluck keeps bouncing. Each rebound opens a short burst of folded string and delayed feedback.',
                (1, 71, 0, 30, {'Pitch': .036, 'A Scan': .165, 'A Shape': .095}),
                (2, 211, 0, -88, {'A Cut': .215, 'B Scan': .102}),
                ('tri', 13.6, {'B Shape': .052}), ('sine', 3.8, {'Balance': .039}),
                {'E1 > A Cut': .285, 'E1 > B to A': .29, 'E1 > Pitch': .04}, level=.49),
        scan={'A Scan': .31, 'B Scan': .38, 'E2 > A Scan': .59, 'L1 > B Scan': -.32},
        bite={'Wet': .71, 'Feedback': .189, 'B to A': .64, 'L1 > B to A': .57, 'Sustain': .455},
        rift={'E2 > Pitch': .68, 'E2 > A Cut': .69, 'A Cut': -.109, 'E2 Decay': -.157, 'E2 > Wet': -.82}),
    Instrument('Strings', '50 Split Desk', 62, model='Viola section',
        settings=pair(('Bow', .092, 'warp', .028, .025, -.041), ('Bow', .045, 'pulse', .087, .021, .056),
                      'scan', .038, -.041, .434, 'diff', .029, (.118, .37, .89, .195, .64),
                      **{'Unison': 2, 'Spread': .293, 'Width': .77, 'A Cut': .685, 'Key Track': .28}),
        gesture=Gesture('The section splits across the stereo field. Two different bow speeds trade a high and a low note from side to side.',
                (45, 234, .08, 95, {'A Scan': .089, 'B Shape': .09, 'Pitch': -.008}),
                (361, 488, .39, -157, {'A Cut': .105, 'B Scan': .132}),
                ('sine', 5.27, {'Pitch': .009, 'Balance': .059}), ('tri', 6.03, {'B Scan': .032}),
                {'E1 > A Shape': .14, 'E1 > A Edge': .14, 'E1 > A Cut': .19}, level=.41),
        scan={'A Scan': .48, 'B Scan': .48, 'L1 > A Scan': .52, 'L2 > B Scan': -.48},
        bite={'A Edge': .196, 'B Shape': .71, 'L2 > B Edge': .28, 'Spread': .67, 'B Tune': 6.94},
        rift={'L1 > Balance': .94, 'L1 Hz': -3.58, 'L2 Hz': 2.75, 'A Pan': -.77, 'B Pan': .64}),
]

FLUTES = [
    Instrument('Flute', '51 Open Hole', 72, model='Concert flute',
        settings=pair(('Air', .057, 'fm', .039, .504), ('Fray', .47, 'warp', .215, .21, 18.79),
                      'phase', .001, -.003, .009, 'ring', .002, (.057, .25, .83, .12, .325),
                      **{'A Cut': .715, 'Key Track': .43, 'Delay': 13}),
        gesture=Gesture('A clean flute loses its centre. A breath loop swells into a hollow ring, then drops back into a whistle.',
                (6, 118, 0, 57, {'Balance': .083, 'A Scan': .069, 'Pitch': -.012}),
                (545, 494, .21, -93, {'A Scan': .066, 'A Shape': .024}),
                ('sine', 5.43, {'Pitch': .008, 'A Scan': .017}), ('hold', 57.3, {'B Edge': .275, 'B Scan': .32}),
                {'E1 > A Shape': .113, 'E1 > Balance': .121, 'E2 > A Scan': .048}, level=.43),
        scan={'A Scan': .31, 'E2 > A Scan': .57, 'B Scan': -.36},
        bite={'B Tune': -26.1, 'A Shape': .085, 'L1 > A Shape': .13, 'B Shape': .39},
        rift={'E2 > Wet': .99, 'E2 > B to A': .17, 'E2 > Pitch': .643, 'E2 Attack': -.306, 'E2 Decay': .234}),
    Instrument('Flute', '52 Split Reed', 57, model='Bamboo flute',
        settings=pair(('Air', .106, 'warp', .067, .028), ('Hollow', .21, 'fm', .243, .661, 19.26),
                      'tz', .007, -.014, .026, 'min', .035, (.077, .29, .79, .145, .367),
                      **{'A Cut': .641, 'A Res': .185, 'Key Track': .375,
                         'Routing': 0, 'B Filter': 8, 'B Slope': 1, 'B Cut': .51, 'B Res': .64}),
        gesture=Gesture('A second, lower voice takes over the bamboo flute. Its mouth opens and closes against a ragged air column.',
                (15, 207, 0, 68, {'Pitch': -.071, 'A Scan': .076, 'Balance': .104}),
                (381, 659, .15, -261, {'A Scan': .076, 'B Shape': .123, 'A Cut': .087}),
                ('sine', 4.54, {'Pitch': .012}), ('hold', 46.8, {'B Scan': .23, 'B Edge': .256}),
                {'E1 > Pitch': -.083, 'E1 > A Edge': .123, 'E1 > B to A': .061}, level=.41),
        scan={'A Scan': .47, 'B Scan': .29, 'E2 > B Scan': -.52},
        bite={'B Tune': -31.22, 'A to B': .29, 'L2 > A to B': .14, 'B Shape': .21},
        rift={'Balance': .51, 'L1 > B Cut': .65, 'L1 Hz': -2.28, 'E2 > Balance': -.46, 'B Drive': -.105}),
    Instrument('Flute', '53 Bottle Bank', 65, model='Panpipes',
        settings=pair(('Air', .085, 'pulse', .036, .009), ('Fray', .76, 'fm', .36, .573, 16.53),
                      'scan', .016, -.009, .017, 'and', .013, (.018, .482, .54, .132, .418),
                      **{'A Cut': .672, 'A Pan': -.32, 'B Pan': .71, 'Key Track': .24}),
        gesture=Gesture('A triplet pattern picks a pipe at random while a straight sixteenth-note saw cuts each puff short.',
                (3, 106, 0, 52, {'Pitch': .031, 'Balance': .224, 'A Cut': .11}),
                (79, 365, 0, 67, {'A Scan': .119, 'A Shape': .072}),
                ('hold', '1/8T', {'B Edge': .25}), ('saw', '1/16', {'B Scan': .22}),
                {'E1 > Balance': .179, 'E1 > B to A': .082, 'E1 > A Shape': .114}, level=.49),
        scan={'A Scan': .37, 'B Scan': -.47, 'L2 > A Scan': .34, 'L2 > B Scan': -.59},
        bite={'Wet': .88, 'B to A': .71, 'A Shape': .41, 'L2 > Wet': .53},
        rift={'L1 > Pitch': .73, 'L2 > A Cut': -.83, 'A Cut': -.34, 'L2 > Pitch': -.185, 'L1 > Balance': .51}),
    Instrument('Flute', '54 Fox Call', 79, model='Piccolo',
        settings=pair(('Air', .088, 'fm', .053, .491), ('Air', .146, 'pulse', .061, .032, 12.092),
                      'phase', .003, -.004, .052, 'xor', 0, (.024, .17, .72, .079, .274),
                      **{'A Cut': .784, 'Key Track': .24, 'Delay': 6, 'Sync': 2, 'Sync Set': 0}),
        gesture=Gesture('The piccolo flips between two registers. A hard square trill slows until you can hear the two calls answering.',
                (2, 84, 0, 49, {'Pitch': .026, 'A Scan': .087, 'Balance': .091}),
                (228, 326, .22, -131, {'B Shape': .213, 'A Scan': .073}),
                ('sine', 6.54, {'Pitch': .011}), ('square', 11.3, {'B Edge': .018}),
                {'E1 > Pitch': .044, 'E1 > A Shape': .092, 'E1 > Balance': .12}, level=.45),
        scan={'A Scan': .28, 'B Scan': .46, 'L2 > B Scan': .4},
        bite={'A Shape': .14, 'B Shape': .57, 'B Edge': .26, 'L2 > Wet': .53},
        rift={'L2 > Pitch': .32, 'L2 Hz': -8.3, 'L2 > Balance': -.79, 'Balance': .43, 'Sync Set': .32}),
]

SOUNDS = PIANOS + STRINGS + FLUTES


def validate():
    assert len(PIANOS) == len(STRINGS) == len(FLUTES) == 4
    assert len({s.model for s in SOUNDS}) == 12
    for i, sound in enumerate(SOUNDS):
        assert sound.name.startswith(f'{43+i} ')
        assert NAMES[sound.settings['A Table']] == ('Hammer', 'Bow', 'Air')[i//4]
        assert sound.settings['A Scan'] < .2 and sound.settings['A FX'] != 0
        assert sound.gesture.velocity
    for control in ('scan', 'bite', 'rift'):
        routes = [getattr(s, control) for s in SOUNDS]
        assert all(r and len(r) <= 5 and 'Volume' not in r for r in routes)
        assert len({frozenset(r) for r in routes}) == len(SOUNDS), control


def guide():
    lines = ['# RIFT 0.5 · Chamber Damage · Take 2', '',
             'Replaces Chamber Damage 43–54. Keep a copy of your originals.', '',
             'These twelve patches require the 0.5 engine included here. No sample files needed.',
             'Back up your engine and patches before copying. The new table IDs follow User (10).', '',
             'Begin with Scan centred and Bite and Rift at zero. Turn M1 Scan clockwise for overtone',
             'clusters. Bite changes how each instrument breaks up. Rift sets the parts in motion.',
             'Start with the monitor level low. The macros change the spectrum, not the volume knob.']
    family = None
    for sound in SOUNDS:
        if family != sound.family:
            family = sound.family
            lines += ['', f'## {family} · {NAMES[sound.settings["A Table"]]}', '']
        lines.append(f'- **{sound.name}** ({sound.model}, MIDI {sound.key}) — {sound.gesture.description}')
    return '\n'.join(lines)+'\n'
