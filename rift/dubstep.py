"""Soundclash: six bass calls and six lead replies. No samples or external FX."""
from dataclasses import dataclass

from themes import Sound, pair
from touch import Gesture

ARCHIVE = 'RIFT-Soundclash.zip'
TEMPO = 140


@dataclass(frozen=True, kw_only=True)
class Dub(Sound):
    character: str


# The two oscillators share pitch sends. Keep pitch sweeps off the subs;
# the lead replies can afford to drop or jump a whole octave.
BASSES = [
    Dub('Bass', '31 Blackout', 41, character='Deep wobble',
        settings=pair(('Shapes', .94, 'warp', .14, .063), ('Hollow', .42, 'fm', .13, .25, 12),
                      'scan', .17, -.09, .12, 'splice', .035, (.006, .29, .86, .065, .34),
                      **{'Sub': .85, 'Sub Tone': .24, 'A Cut': .435, 'A Res': .37, 'A Slope': 1}),
        gesture=Gesture('A deep swell leaves a hole on the backbeat. M3 puts a second, dirty pulse inside the swell.',
                (4, 146, 0, 46, {'A Cut': .135, 'A Scan': -.36}),
                (134, 220, .08, -74, {'B Scan': .43, 'B Shape': .16}),
                ('sine', '1/2', {'A Cut': .29, 'A Shape': .19}),
                ('tri', '1/8', {'B to A': .23, 'A Edge': .077}),
                {'E1 > A Edge': .32, 'E1 > A Cut': .14, 'E1 > Wet': .42}, level=.29),
        rift={'L2 > A Edge': .48, 'L2 > A Cut': .19, 'B to A': .71, 'A to B': -.48, 'Feedback': -.097}),

    Dub('Bass', '32 Gargoyle', 41, character='Yoi growl',
        settings=pair(('Throat', .24, 'pulse', .21, .132), ('Fang', .27, 'warp', .14, .084),
                      'tz', .086, -.043, .19, 'min', .14, (.002, .27, .77, .055, .46),
                      **{'Sub': .83, 'Routing': 0, 'A Filter': 8, 'A Cut': .34, 'A Res': .43,
                         'A Slope': 1, 'A Drive': .11, 'B Filter': 1, 'B Cut': .37, 'B Drive': 0}),
        gesture=Gesture('A low “yoi” chews through the note. Strike harder for a wider vowel. M3 roughens the throat.',
                (6, 206, .02, 38, {'A Edge': .096, 'A Cut': .38, 'A Scan': .48}),
                (112, 256, .12, -58, {'B Scan': .52, 'A Shape': .24}),
                ('tri', '1/4', {'A Cut': .395, 'A Scan': -.29, 'B to A': .116}),
                ('sine', 34.7, {'A to B': .058, 'B Shape': .081}),
                {'E1 > A Cut': .43, 'E1 > A Edge': .24, 'E1 > B to A': .25}),
        rift={'B to A': .32, 'A to B': -.37, 'L2 > A Edge': .32, 'Wet': .47, 'A Drive': .45}),

    Dub('Bass', '33 Rust Step', 41, character='Metallic riddim',
        settings=pair(('Chrome', .31, 'fm', .16, .66), ('Pulse', .65, 'pulse', .24, .078, 6.81),
                      'phase', .026, -.034, .15, 'ring', .32, (.0014, .22, .63, .038, .51),
                      **{'Routing': 0, 'Sub': .52, 'A Filter': 6, 'A Cut': .355, 'A Res': .41,
                         'B Filter': 1, 'B Cut': .415, 'B Drive': 0, 'Delay': 27}),
        gesture=Gesture('A metal gate snaps shut on the offbeat. Short notes clank. Hold for a chain of pitched rattles.',
                (1, 78, 0, 27, {'B to A': .097, 'A Shape': .21, 'A Cut': .042}),
                (8, 98, .01, -108, {'A Scan': .37, 'Wet': .35}),
                ('square', '1/8', {'Balance': .29, 'A Edge': .095}),
                ('hold', '1/16', {'B Shape': .19, 'A to B': .054}),
                {'E1 > A Shape': .31, 'E1 > A Cut': .16, 'E1 > Wet': .48}),
        rift={'L1 > A Cut': .14, 'Feedback': .158, 'L2 > B to A': .47, 'A Res': .29, 'A to B': -.38}),

    Dub('Bass', '34 Ripsaw', 41, character='Tearout',
        settings=pair(('Fang', .25, 'warp', .23, .18), ('Rotor', .46, 'fm', .13, .48, -11.78),
                      'tz', .19, -.122, .16, 'fold', .18, (.002, .21, .78, .046, .43),
                      **{'Sub': .73, 'A Cut': .72, 'A Drive': .105, 'Delay': 9}),
        gesture=Gesture('A rip of low teeth stops and starts in sixteenths. M3 drives the two saws through each other.',
                (2, 83, .03, 24, {'A Edge': .21, 'A Cut': .215}),
                (166, 255, .08, -98, {'A Scan': .63, 'B Edge': -.19}),
                ('square', '1/16', {'A Cut': .168, 'B to A': .21}),
                ('saw', '1/8', {'A to B': .18, 'B Shape': .21}),
                {'E1 > B to A': .52, 'E1 > A to B': -.44, 'E1 > Wet': .39}),
        rift={'B to A': .67, 'A to B': -.69, 'L1 > A Cut': .46, 'Feedback': -.21, 'L2 > A Edge': .41}),

    Dub('Bass', '35 Trip Switch', 41, character='Swing wobble',
        settings=pair(('Acid', .27, 'pulse', .25, .044), ('Shapes', .85, 'warp', .17, .09, 12.07),
                      'scan', .14, -.12, .14, 'diff', .08, (.004, .29, .79, .059, .405),
                      **{'Sub': .44, 'A Cut': .51, 'A Res': .39, 'A Slope': 1, 'A Drive': .075}),
        gesture=Gesture('Turn M3 slowly. The wobble goes from two bites per beat to three, with both rhythms fighting in the middle.',
                (3, 111, .015, 28, {'A Cut': .18, 'B Scan': -.46}),
                (305, 517, .23, -149, {'A Scan': .41, 'B Shape': .31}),
                ('sine', '1/8', {'A Cut': .418, 'A Edge': .23}),
                ('sine', '1/8T', {'B Scan': .23}),
                {'E1 > A Shape': .46, 'E1 > B to A': .53, 'E1 > Wet': .42}),
        rift={'L1 > A Cut': -.418, 'L1 > A Edge': -.23, 'L2 > A Cut': .418, 'L2 > A Edge': .44, 'B to A': .48}),

    Dub('Bass', '36 Drainpipe', 41, character='Wet neuro',
        settings=pair(('Hollow', .34, 'warp', .17, .13), ('Throat', .31, 'pulse', .29, .116, 7.12),
                      'phase', .051, .046, .21, 'mod', .16, (.005, .35, .71, .074, .42),
                      **{'A Filter': 9, 'A Slope': 1, 'A Res': .41, 'A Cut': .48,
                         'B Filter': 1, 'B Cut': .71, 'B Drive': 0, 'Sub': .48, 'Delay': 43}),
        gesture=Gesture('A wet snarl gets sucked down a pipe. The second gulp comes back off the grid.',
                (17, 173, .04, 47, {'A Cut': .33, 'A Scan': .32, 'B Shape': .31}),
                (275, 411, .14, -83, {'B Scan': .69, 'A Shape': .33, 'B to A': -.127}),
                ('tri', '1/4', {'A Cut': -.29, 'Wet': .16}),
                ('sine', 3.72, {'B Edge': .12, 'Balance': .14}),
                {'E1 > B to A': .22, 'E1 > A to B': -.12, 'E1 > A Edge': .29}),
        rift={'E2 > A to B': -.52, 'L2 > B to A': .44, 'Wet': .55, 'Feedback': -.134, 'B Cut': .164}),
]

LEADS = [
    Dub('Lead', '37 Air Raid', 65, character='Dub siren',
        settings=pair(('Shapes', .068, 'fm', .12, .5, -12), ('Pulse', .51, 'warp', .16, .07),
                      'phase', .009, -.025, .125, 'ring', .061, (.008, .33, .76, .086, .35),
                      **{'A Cut': .73, 'A Pan': -.58, 'B Pan': .64}),
        gesture=Gesture('The siren climbs in slow waves. M3 snaps the glide into two alternating distress calls.',
                (3, 153, .01, 51, {'Pitch': -.17, 'A Shape': .19}),
                (308, 473, .22, -76, {'Balance': .51, 'B Scan': .38}),
                ('sine', '1/2', {'Pitch': .23, 'A Scan': .13}),
                ('square', '1/4', {'B Shape': .11}),
                {'E1 > Pitch': -.38, 'E1 > Wet': .48, 'E1 > A Shape': .21}, motion=.8),
        rift={'L1 > Pitch': -.23, 'L2 > Pitch': .3125, 'Pitch': 6, 'B to A': .092, 'E2 > A Shape': .38}),

    Dub('Lead', '38 Lip Curl', 65, character='Vocal stab',
        settings=pair(('Throat', .22, 'warp', .24, .125, -12), ('Hollow', .65, 'fm', .135, .67, .11),
                      'scan', .18, -.11, .21, 'max', .24, (.002, .21, .52, .056, .395),
                      **{'A Filter': 8, 'A Cut': .61, 'A Res': .39, 'A Slope': 1, 'A Drive': .14}),
        gesture=Gesture('A sharp “eh” curls down into an “ow”. M3 turns the reply into a stuttering laugh.',
                (6, 184, .02, 48, {'Pitch': .18, 'A Cut': -.45, 'B Shape': .21}),
                (142, 214, .04, -71, {'A Scan': .46, 'A Cut': .29}),
                ('tri', '1/8T', {'B Scan': .34, 'A Shape': .13}),
                ('sine', 6.3, {'Pitch': .014, 'Balance': .125}),
                {'E1 > Pitch': .26, 'E1 > A Edge': .37, 'E1 > B to A': .54}),
        rift={'L1 > Pitch': .235, 'L1 > A Cut': .59, 'B to A': .77, 'A to B': -.67, 'Wet': .54}),

    Dub('Lead', '39 Ricochet', 65, character='Laser zap',
        settings=pair(('Shapes', .053, 'fm', .089, .75), ('Chrome', .23, 'pulse', .15, .037, 6.56),
                      'tz', .021, .014, .072, 'ring', .12, (.0012, .268, .33, .068, .455),
                      **{'A Filter': 7, 'A Cut': .55, 'A Res': .29, 'B Filter': 1, 'B Cut': .83, 'B Drive': 0}),
        gesture=Gesture('A laser dives into a hollow ping. M3 makes it skip back up in smaller, jagged jumps.',
                (1, 117, 0, 26, {'Pitch': .64, 'A Shape': .145, 'A Cut': .18}),
                (12, 84, .02, -116, {'A Scan': .13, 'B Scan': .39}),
                ('hold', '1/8', {'B Edge': .079}), ('tri', '1/16', {'B Shape': .098}),
                {'E1 > Pitch': .35, 'E1 > B to A': .16, 'E1 Decay': -.07}),
        rift={'E2 > Pitch': .435, 'E2 > B to A': .42, 'L1 > A Cut': .165, 'Wet': .41, 'A Res': .24}),

    Dub('Lead', '40 Flatline', 65, character='Screech',
        settings=pair(('Fang', .33, 'pulse', .29, .153), ('Shards', .38, 'fm', .127, .52, -12),
                      'phase', .029, -.036, .09, 'splice', .17, (.003, .35, .72, .051, .475),
                      **{'Sync': 2, 'Sync Set': .52, 'A Filter': 2, 'A Cut': .64, 'A Res': .31, 'Delay': 4}),
        gesture=Gesture('One long screech cuts across the bass. M3 frays it into a shower of sparks.',
                (56, 133, .08, 34, {'A Edge': .13, 'Pitch': .091, 'A Cut': .17}),
                (358, 396, .09, -103, {'A Shape': .38, 'B Edge': .155}),
                ('sine', 6.7, {'Pitch': .019}), ('hold', '1/32', {'B Scan': .32, 'A Scan': .107}),
                {'E1 > A Edge': .185, 'E1 > B to A': .091, 'E1 Attack': -.048}),
        rift={'L2 > A Edge': .57, 'B to A': .375, 'A to B': -.28, 'Feedback': .149, 'A Cut': .126}),

    Dub('Lead', '41 Chopper', 65, character='Gated stabs',
        settings=pair(('Shapes', .47, 'pulse', .09, .015), ('Acid', .39, 'warp', .115, .09, 7.02),
                      'scan', .063, -.088, .39, 'xor', .022, (.0014, .285, .77, .032, .475),
                      **{'A Cut': .485, 'A Slope': 1, 'A Res': .18, 'A Pan': -.61, 'B Pan': .55}),
        gesture=Gesture('A clipped fifth punches holes in the beat. Turn M3 for a second rhythm an octave below.',
                (1, 66, .01, 26, {'A Cut': .23, 'B Shape': .22}),
                (98, 245, .05, -86, {'A Scan': .23, 'B Scan': .33}),
                ('square', '1/16', {'A Cut': .49, 'Balance': .18}),
                ('square', '1/8T', {'A Shape': .087}),
                {'E1 > Wet': .51, 'E1 > A Edge': .14, 'E1 > B to A': .37}, motion=.8),
        rift={'L2 > Pitch': .3125, 'Pitch': -6, 'Wet': .48, 'L1 > A Cut': -.17, 'L2 > A Cut': .21}),

    Dub('Lead', '42 Cold Snap', 65, character='Ice pluck',
        settings=pair(('Chrome', .17, 'fm', .065, .61), ('Shapes', .069, 'warp', .15, .065, 12.14),
                      'phase', .005, -.016, .21, 'diff', .056, (.0016, .47, .29, .087, .49),
                      **{'A Cut': .62, 'A Res': .27, 'Delay': 38}),
        gesture=Gesture('A high glass note splinters on the way down. M3 leaves a trail of little ice clicks.',
                (2, 233, .03, 52, {'A Cut': .32, 'A Shape': .15}),
                (6, 89, .05, -129, {'B Shape': .21, 'A Scan': .14}),
                ('hold', '1/8T', {'B Scan': .24}), ('tri', '1/16T', {'Balance': .16}),
                {'E1 > A Shape': .26, 'E1 > B to A': .16, 'E1 > Wet': .33}),
        rift={'E2 > B to A': .43, 'L1 > A Edge': .28, 'L2 > A Cut': .34, 'Feedback': -.086, 'Wet': .43}),
]

SOUNDS = BASSES + LEADS


def validate():
    assert len(BASSES) == len(LEADS) == 6
    assert len({s.character for s in SOUNDS}) == len(SOUNDS)
    for n, s in enumerate(SOUNDS, 31):
        assert s.name.startswith(f'{n:02} ')
        assert (s.family, s.key) == (('Bass', 41) if n < 37 else ('Lead', 65))
        assert s.gesture.velocity and s.rift and 'Volume' not in s.rift
        assert any(isinstance(lfo[1], str) and lfo[2] for lfo in (s.gesture.pulse, s.gesture.drift))
        if s.family == 'Bass':
            assert s.settings['Sub'] > 0
            assert not any(k.endswith('Pitch') for k in (*s.gesture.settings([]), *s.rift, *s.gesture.velocity))


def guide():
    lines = ['# RIFT · Soundclash', '', 'Six bass calls and six lead replies. Set the Tracker to 140 BPM.',
             'Use MIDI 41 for the bass and 65 for the answer. Leave space on beat three.',
             'Hold a note and turn M3 Rift, then try short, hard accents. On Trip Switch, M3 moves',
             'from straight eighths to triplets. The rhythms follow the Tracker clock.', '',
             'For RIFT 0.4. Back up your own patches first. Only copy the .patch files if you already',
             'have this engine installed. No samples required.']
    for bass, lead in zip(BASSES, LEADS):
        lines += ['', f'## {bass.name} + {lead.name}', '']
        for s in (bass, lead):
            lines.append(f'- **{s.name}** · {s.character}. {s.gesture.description}')
    return '\n'.join(lines)+'\n'
