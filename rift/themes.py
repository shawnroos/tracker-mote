"""RIFT 0.4 · Six families. Independent of the numbered engineering studies."""
from dataclasses import dataclass

from tables import NAMES
from touch import Gesture

ARCHIVE = 'RIFT-Themes.zip'


@dataclass(frozen=True)
class Sound:
    family: str
    name: str
    key: int
    settings: dict
    gesture: Gesture
    rift: dict       # M3 travel in editor units, from the unplayed patch
    pressure: dict | None = None
    tone: dict | None = None
    scan: dict | None = None
    bite: dict | None = None


def osc(side, table, scan, fx, shape, edge, tune=0):
    return {side+' Table': NAMES.index(table), side+' Scan': scan,
            side+' FX': ('off', 'fm', 'pulse', 'warp').index(fx),
            side+' Shape': shape, side+' Edge': edge, side+' Tune': tune}


def pair(a, b, mode, forward, back, balance, op, wet, amp, **extra):
    """Explicit signal path. No default Jaw Trap feedback, sub or filter B."""
    attack, decay, sustain, release, volume = amp
    return {**osc('A', *a), **osc('B', *b),
            'Cross': ('off', 'xfm', 'tz', 'phase', 'scan').index(mode),
            'B to A': forward, 'A to B': back, 'Balance': balance,
            'Combine': ('mix', 'ring', 'xor', 'and', 'or', 'min', 'max', 'diff',
                        'compare', 'mod', 'fold', 'splice').index(op), 'Wet': wet,
            'Attack': attack, 'Decay': decay, 'Sustain': sustain, 'Release': release,
            'Volume': volume, 'Feedback': 0, 'Sub': 0, 'Routing': 1, 'Key Track': 0,
            'A Filter': 1, 'A Cut': .86, 'A Res': .12, 'A Drive': 0, 'B Filter': 0,
            **extra}


SOUNDS = [
    # Rubber: the plucked pitch has a different trajectory on each key-down.
    Sound('Rubber', '01 Heel Drag', 40,
        pair(('Hollow', .21, 'warp', .10, .04), ('Pulse', .64, 'pulse', .19, .09, 12),
             'phase', .012, -.028, .065, 'splice', .025, (.002, .27, .75, .083, .365),
             **{'Sub': .39, 'A Cut': .55, 'A Drive': .13}),
        Gesture('A short skid drops onto a round bass note. Dig in to stretch the scrape.',
                (3, 88, 0, 34, {'Pitch': .22, 'A Edge': .18, 'A Cut': .31}),
                (470, 350, .03, 60, {'A Scan': .7, 'A Shape': .32}),
                ('sine', 1.22, {'B Scan': .27}), ('tri', 8.2, {'B Shape': .22}),
                {'E1 Decay': .24, 'E1 > B to A': .43, 'E1 > Pitch': .37},
                expression={'VxE1 > Wet': .49}),
        {'A Edge': .23, 'B to A': .35, 'Feedback': .081}),
    Sound('Rubber', '02 Slingshot', 40,
        pair(('Shapes', .065, 'fm', .12, .50), ('Fang', .19, 'warp', .18, .16, 19.02),
             'tz', .018, .04, .12, 'fold', .07, (.002, .48, .46, .145, .48),
             **{'Sub': .24, 'A Cut': .71}),
        Gesture('The pluck springs above the note, dips below it, then lands. Hard strikes pull it further back.',
                (37, 186, 0, 43, {'Pitch': .51, 'B to A': .13, 'A Shape': .22}),
                (185, 226, 0, 75, {'Pitch': -.18, 'Balance': .38, 'A Scan': .5}),
                ('sine', 4.9, {'Pitch': .011, 'B Scan': .17}), ('tri', '1/8T', {'Wet': .09}),
                {'E1 > Pitch': .31, 'E2 > Pitch': -.24, 'E1 > A Shape': .29}),
        {'A to B': -.51, 'B to A': .41, 'Wet': .44}),
    Sound('Rubber', '03 Flat Tyre', 40,
        pair(('Acid', .16, 'pulse', .34, .025), ('Hollow', .77, 'fm', .18, .25, -12),
             'scan', .20, -.17, .19, 'diff', .14, (.002, .19, .78, .064, .48),
             **{'Sub': .28, 'A Filter': 5, 'A Cut': .57, 'A Drive': .19}),
        Gesture('A low thump rolls unevenly. Accents dent the pitch on every revolution.',
                (1, 71, 0, 20, {'Pitch': .32, 'A Cut': .35, 'A Edge': .25}),
                (33, 195, .06, -147, {'Pitch': -.07, 'A Edge': .14, 'Wet': .37}),
                ('tri', '1/8', {'A Shape': .33, 'A Cut': .19}), ('sine', 3.13, {'B to A': .24}),
                {'E2 > Pitch': -.25, 'E2 > A Edge': .32, 'E1 > Wet': .39}),
        {'A Shape': .46, 'B to A': .62, 'Feedback': -.17}),

    # Mouths: Bad Dog's consonant and throat are entirely upstream of the filters.
    Sound('Mouths', '04 Bad Dog', 43,
        pair(('Throat', .18, 'warp', .19, .12), ('Fang', .33, 'fm', .19, .37, -12.14),
             'tz', .12, -.095, .10, 'min', .13, (.003, .21, .61, .086, .52),
             **{'A Filter': 0, 'Feedback': .042, 'Delay': 19, 'Sub': .14}),
        Gesture('Soft notes mutter. Hit hard for one bark, then hold for a rough, uneven throat.',
                (7, 142, 0, 56, {'Pitch': .15, 'A Scan': .38, 'A Shape': .29}),
                (338, 530, .18, -213, {'A Scan': .68, 'B to A': .126, 'B Scan': -.33}),
                ('sine', 31, {'A to B': .053}), ('hold', 7.7, {'B Shape': .12, 'A Edge': .058}),
                {'E1 > B to A': .59, 'E1 > A to B': -.35, 'E1 > Pitch': .21},
                expression={'VxE1 > A Edge': .48}),
        {'B to A': .43, 'A to B': -.37, 'Feedback': .117, 'A Scan': .38},
        tone={'A Edge': .115, 'B Shape': .18, 'B Scan': .31}),
    Sound('Mouths', '05 Loose Tooth', 43,
        pair(('Shapes', .035, 'pulse', .13, .04, 24), ('Shards', .23, 'warp', .16, .06, 24.41),
             'phase', .009, .018, .04, 'xor', .018, (.0012, .108, .57, .056, .54),
             **{'A Filter': 2, 'A Cut': .43, 'A Res': .46}),
        Gesture('A dry click gives way to a whistle. Hit harder to split it into two beating tones.',
                (1, 28, 0, 15, {'A Cut': .51, 'Wet': .58, 'B to A': .39}),
                (670, 455, .65, 49, {'Balance': .14, 'A Cut': .08}),
                ('sine', 5.4, {'Pitch': .013}), ('sine', .75, {'B Scan': .23}),
                {'E2 > Balance': .57, 'E1 > Pitch': .43, 'E1 Decay': .051}),
        {'Wet': .33, 'A Edge': .34, 'A Cut': .25}),
    Sound('Mouths', '06 Talk Back', 43,
        pair(('Pulse', .53, 'pulse', .24, .072), ('Throat', .41, 'warp', .21, .16, 12),
             'scan', .16, .08, .10, 'max', .23, (.004, .32, .77, .08, .365),
             **{'A Filter': 8, 'A Cut': .18, 'A Res': .42, 'A Slope': 1, 'A Drive': .17}),
        Gesture('A blunt vowel gets a higher reply. Release early to interrupt it. Accents change the vowel.',
                (9, 233, .02, 30, {'A Cut': .31, 'A Shape': .46}),
                (392, 227, 0, -326, {'Pitch': .27, 'Balance': .83, 'A Cut': .72}),
                ('sine', 5.2, {'Pitch': .007}), ('tri', 1.36, {'B Scan': .31}),
                {'E1 > A Cut': .62, 'E2 Attack': -.16, 'E1 > Wet': .44}),
        {'B to A': .57, 'A to B': -.65, 'A Edge': .22, 'A Cut': .23}),

    # Dead Air: leave a clean carrier available at the end of the scan.
    Sound('Dead Air', '07 Pirate FM', 55,
        pair(('Shapes', .016, 'fm', .035, .5), ('Fray', .85, 'warp', .47, .42, 17.73),
             'phase', 0, 0, 0, 'xor', 0, (.002, .82, .53, .093, .42),
             **{'A Cut': .79}),
        Gesture('Static clears to one steady pitch. A hard hit makes the receiver hunt for longer.',
                (1, 274, 0, 77, {'B to A': .95, 'A to B': -.81, 'Wet': .76, 'A Scan': .84}),
                (63, 380, 0, 60, {'A Shape': .41, 'B to A': .39}),
                ('hold', 43, {'B Edge': .53}), ('saw', 9.5, {'B Shape': .52}),
                {'E1 Decay': 1.16, 'E2 Decay': .86, 'E1 > A Shape': .87}, level=.31),
        {'B to A': .83, 'A to B': -.52, 'Wet': .69}),
    Sound('Dead Air', '08 Busy Line', 55,
        pair(('Hollow', .34, 'fm', .095, .75), ('Shapes', .055, 'pulse', .27, .03, 6.37),
             'tz', .017, -.034, .46, 'ring', .17, (.003, .22, .82, .039, .54),
             **{'A Cut': .54, 'A Slope': 1}),
        Gesture('Two tones cut in and out together. Accents punch longer holes in the signal.',
                (1, 61, 0, 20, {'Wet': .58, 'B to A': .24}),
                (725, 527, .2, -310, {'A Shape': .31, 'B Scan': .24}),
                ('sine', '1/4', {'A Cut': .47}), ('hold', '1/32', {'A to B': .21}),
                {'A Cut': -.26, 'E1 > A Cut': .49, 'E1 > B to A': .26}),
        {'B to A': .26, 'A to B': .29, 'Wet': .56}),
    Sound('Dead Air', '09 Last Station', 55,
        pair(('Shapes', .023, 'fm', .064, .60, 12), ('Shards', .74, 'pulse', .47, .26, 28.31),
             'phase', .002, 0, .013, 'mod', .01, (.012, 1.62, .66, .23, .55),
             **{'A Filter': 2, 'A Cut': .49, 'A Res': .25}),
        Gesture('A thin whistle drifts out of tune and dissolves into hiss. Strike hard to lose it sooner.',
                (12, 310, 0, 72, {'Pitch': -.049, 'A Shape': .12}),
                (2420, 350, .91, 230, {'B to A': .86, 'A to B': -.79, 'A Cut': .35, 'Wet': .61}),
                ('sine', 3.1, {'Pitch': .019}), ('hold', 29, {'B Edge': .24, 'B Scan': .32}),
                {'E2 Attack': -1.39, 'E1 > Pitch': .23, 'E1 > A Shape': .23}),
        {'B to A': .41, 'Wet': .58, 'A Cut': .25}),

    Sound('Scrap', '10 Bin Lid', 48,
        pair(('Chrome', .51, 'warp', .26, .105), ('Rotor', .36, 'fm', .205, .61, 8.77),
             'tz', .057, .049, .18, 'ring', .69, (.0012, 1.05, .24, .17, .73),
             **{'A Filter': 6, 'A Cut': .36, 'A Res': .43, 'A Slope': 1}),
        Gesture('A broad slap buckles into a loose metallic rattle. Harder hits bend the lid further.',
                (1, 87, 0, 35, {'A Edge': .49, 'B to A': .47, 'A Cut': .09}),
                (142, 560, .05, 99, {'Pitch': -.16, 'B Shape': .27}),
                ('sine', 8.3, {'Pitch': .046}), ('tri', 4.5, {'A Scan': .24}),
                {'E2 > Pitch': -.32, 'E1 > A to B': -.54, 'L1 > Pitch': .085},
                expression={'Rand > B Scan': .19}),
        {'Feedback': .17, 'A to B': -.41, 'A Res': .35}),
    Sound('Scrap', '11 Loose Change', 48,
        pair(('Chrome', .35, 'fm', .13, .67, 24), ('Shards', .51, 'warp', .08, .14, 31.4),
             'phase', .021, .02, .22, 'ring', .32, (.0011, 1.07, .16, .07, .78),
             **{'A Cut': .20, 'A Res': .29, 'A Slope': 1}),
        Gesture('One coin hits first. Accents scatter a handful across the table.',
                (1, 204, 0, 30, {'A Cut': .87, 'Wet': .38}),
                (3, 64, .01, -37, {'A Cut': .033, 'A Shape': .17}),
                ('hold', 14.6, {'Pitch': .22, 'B Scan': .32}), ('hold', 24, {'A Scan': .36}),
                {'E2 > A Cut': .91, 'E2 Decay': .032, 'E1 > B to A': .11},
                expression={'Rand > A Scan': .29}),
        {'B to A': .32, 'A Cut': .43, 'Wet': .52}),
    Sound('Scrap', '12 Freight Hook', 48,
        pair(('Fang', .25, 'fm', .12, .705, -12), ('Chrome', .27, 'fm', .11, .58, -11.53),
             'tz', .014, -.013, .46, 'ring', .12, (.002, 1.91, .28, .285, .67),
             **{'A Cut': .68, 'A Drive': .15}),
        Gesture('A heavy iron knock leaves two low notes beating. A harder blow brings out the sharp edge.',
                (2, 110, 0, 50, {'Pitch': .076, 'B to A': .15, 'A Scan': .44}),
                (21, 865, .02, 124, {'B Shape': .16, 'Wet': .30}),
                ('sine', .74, {'Balance': .085}), ('tri', 2.7, {'B Scan': .105}),
                {'E1 > A Shape': .47, 'E1 > Wet': .59, 'E2 > B Shape': .32}),
        {'A to B': -.24, 'B to A': .21, 'Feedback': -.08}),

    Sound('Swarm', '13 Fruit Fly', 57,
        pair(('Pulse', .68, 'pulse', .35, .03, 7), ('Rotor', .14, 'warp', .09, .075, 7.43),
             'scan', .09, -.17, .14, 'diff', .16, (.005, .18, .72, .051, .64),
             **{'A Pan': -.87, 'B Pan': .83, 'A Filter': 3, 'A Cut': .295}),
        Gesture('A pinprick buzz darts between ears. Strike hard to send it further off course.',
                (8, 116, 0, 45, {'Pitch': -.19, 'A Edge': .23}),
                (316, 489, .01, -216, {'Balance': .88, 'Pitch': .09}),
                ('sine', 37, {'A Shape': .13, 'Pitch': .013}), ('hold', 5.6, {'Pitch': .074}),
                {'L2 > Pitch': .24, 'E1 > A Edge': .16, 'E2 > Pitch': .21}),
        {'A Edge': .29, 'B to A': .62, 'Wet': .56}),
    Sound('Swarm', '14 Ant Hill', 57,
        pair(('Fray', .45, 'pulse', .68, .28), ('Shards', .37, 'warp', .28, .23, 14.12),
             'xfm', .29, -.13, .14, 'and', .53, (.002, .35, .72, .052, .87),
             **{'A Cut': .21, 'A Filter': 2, 'A Res': .43}),
        Gesture('Dry ticks skitter in clusters. Accents close the gaps until the whole mass is moving.',
                (1, 35, .03, -38, {'A Cut': .72, 'Wet': -.47}),
                (177, 332, .04, -186, {'B to A': .51, 'A Edge': .29}),
                ('hold', 35.4, {'Pitch': .41, 'A Cut': .21}), ('tri', '1/8T', {'A Scan': .44}),
                {'E1 Release': -.032, 'A Cut': .22, 'L1 > A Cut': .15, 'Wet': -.38}),
        {'A to B': -.61, 'Feedback': .21, 'B to A': .62}),
    Sound('Swarm', '15 Hive Mind', 57,
        pair(('Hollow', .29, 'warp', .17, .12), ('Acid', .47, 'fm', .135, .5, 12),
             'phase', .04, -.025, .31, 'splice', .21, (.012, .48, .73, .17, .58),
             **{'Unison': 1, 'Spread': .83, 'Width': .84, 'A Cut': .74}),
        Gesture('Two buzzing lines spread apart, then move together. Add pressure to pull them into tune.',
                (11, 298, 0, 80, {'A Shape': .33, 'B to A': .17}),
                (742, 281, .09, -196, {'A Scan': .68, 'B Scan': .49, 'Pitch': .084}),
                ('tri', '1/16', {'B Shape': .104}), ('sine', .86, {'A Edge': .064}),
                {'E1 > A to B': -.33, 'E2 > Pitch': .17, 'E1 > A Edge': .21}),
        {'B to A': .33, 'A to B': -.28, 'Feedback': .071},
        pressure={'Spread': -.83, 'B to A': -.04, 'A to B': .025, 'Motion': -.78, 'Wet': -.21}),

    # Pressure: no pitch sends. Keep the sub and the fracture on different paths.
    Sound('Pressure', '16 Floorboard', 41,
        pair(('Hollow', .23, 'warp', .06, .055), ('Throat', .42, 'pulse', .24, .085, 12.38),
             'scan', .016, -.15, .03, 'diff', .04, (.005, .38, .71, .135, .36),
             **{'Sub': .81, 'Sub Tone': .28, 'A Cut': .49, 'A Drive': .08}),
        Gesture('A low note takes the weight. Hard strikes bring out a wooden creak just above it.',
                (13, 160, 0, 51, {'A Scan': .34, 'A Cut': .08}),
                (392, 441, .01, 120, {'B Edge': .24, 'A Scan': .25}),
                ('hold', 18.8, {'B Shape': .29}), ('sine', 2.3, {'B Scan': .21}),
                {'E1 > A Edge': .47, 'E2 > Balance': .91, 'E2 > A Cut': .53, 'E2 > Wet': .47}),
        {'Balance': .33, 'B to A': .66, 'A Cut': .25}),
    Sound('Pressure', '17 Hairline', 41,
        pair(('Shapes', .014, 'warp', .05, .026), ('Shards', .65, 'fm', .213, .58, 23.63),
             'phase', .002, -.064, 0, 'xor', 0, (.009, .61, .84, .18, .31),
             **{'Sub': .75, 'A Cut': .69}),
        Gesture('A thin crack grows across a steady bass note. Hit harder or add pressure to tear it open.',
                (2, 96, 0, 48, {'A Scan': .13}),
                (1860, 418, .68, 144, {'Wet': .38, 'B to A': .14, 'A Cut': .23}),
                ('hold', 18, {'B Shape': .19}), ('sine', 1.3, {'B Scan': .30}),
                {'E1 > Wet': .61, 'E2 > B to A': .42, 'E2 Attack': -.83, 'E1 > B to A': .42}),
        {'B to A': .35, 'A to B': -.53, 'Wet': .71}),
    Sound('Pressure', '18 Blowout', 41,
        pair(('Fang', .085, 'warp', .13, .09), ('Fray', .77, 'pulse', .31, .27, 17.6),
             'tz', .016, -.05, .08, 'compare', .02, (.004, 1.93, .085, .135, .45),
             **{'Sub': .72, 'A Cut': .25, 'A Slope': 1}),
        Gesture('A low rumble vents in one tearing burst. Strike harder to bring the rupture forward.',
                (1, 102, 0, 26, {'A Edge': .24, 'B to A': .17, 'A Cut': .23}),
                (1520, 214, 0, 71, {'A Cut': .96, 'B to A': .86, 'A to B': -.79, 'Wet': .96}),
                ('hold', 23, {'B Edge': .28}), ('sine', 11, {'B Scan': .19}),
                {'E2 Attack': -.82, 'E1 > A Cut': .27, 'E1 > Wet': .44}),
        {'A Cut': .38, 'B to A': .49, 'Wet': .58}),
]


def validate():
    assert len(SOUNDS) == 18
    assert len({s.name[3:] for s in SOUNDS}) == len(SOUNDS)
    families = ('Rubber', 'Mouths', 'Dead Air', 'Scrap', 'Swarm', 'Pressure')
    for i, sound in enumerate(SOUNDS):
        assert sound.name.startswith(f'{i+1:02} ') and sound.family == families[i//3]
        assert sound.gesture.velocity and sound.rift
        assert sound.key == SOUNDS[i-i%3].key


def guide():
    lines = ['# RIFT · Six families', '', '18 native patches for RIFT 0.4. No samples required.',
             'Back up your patches before copying. If you already run RIFT 0.4, only copy the .patch files.',
             'The 34 reference patches have different filenames. These sounds do not replace them.', '',
             'Tap a key softly, strike it hard, then hold it. M3 Rift pushes each sound further.',
             'M1 Scan, M2 Bite, M5 Motion and M6 Skew use the engine mappings.',
             'M4 Tone moves the filters except on Bad Dog, where it shapes the oscillators directly.']
    family = None
    for s in SOUNDS:
        if s.family != family:
            family = s.family
            lines += ['', f'## {family} · try MIDI note {s.key}', '']
        lines.append(f'- **{s.name}** — {s.gesture.description}')
    return '\n'.join(lines)+'\n'
