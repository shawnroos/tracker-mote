"""SKAN factory patches (also used in the 0.3 reference bank). Each line of modulation is (target name, signed depth)."""
from presets import oxide, division_rate, SINE, TRIANGLE, SAW, SQUARE, SAMPLE_HOLD, SMOOTH_RANDOM

FAMILIES = ['Everyday', 'Experiments']
TARGETS = ['Off', 'Position', 'Size', 'Texture', 'Pitch', 'Density', 'Fine', 'Pos Random',
           'Size Random', 'Pitch Random', 'Jitter', 'Stereo Spread', 'Scan', 'Cutoff',
           'Resonance', 'Amp']
BASS = [(0, .65, 40, 115), (.8, .26, 40, 93), (1.2, .62, 47, 104), (2, .98, 43, 112),
        (3.2, .37, 38, 102), (3.6, .31, 39, 98), (4, 1.35, 40, 112)]
KEYS = [(0, 1.55, 60, 104), (.06, 1.51, 67, 92), (1.75, .62, 69, 110),
        (2.5, .45, 64, 95), (3.15, 1.85, 57, 104), (3.18, 1.82, 64, 94)]
LEAD = [(0, .42, 64, 106), (.55, .35, 67, 98), (1, .96, 71, 101), (2.1, .34, 69, 94),
        (2.56, .79, 67, 109), (3.5, 1.55, 62, 112)]
PAD = [(0, 4.4, 55, 98), (.4, 4., 62, 96), (2.8, 3.5, 69, 102)]


def routes(source, a, b=('Off', 0)):
    return {f'{source} {key} {slot}': value for slot, (target, depth) in zip('AB', (a, b))
            for key, value in [('Dest', TARGETS.index(target)), ('Depth', depth)]}


def lfo(rate, shape, *sends, number=1):
    sync = isinstance(rate, str)
    source = f'LFO {number}'
    return {source + ' Rate': division_rate(rate) if sync else rate, source + ' Sync': int(sync),
            source + ' Shape': shape, **routes(source, *sends)}


def sound(name, sample, about, notes, volume, grain, amp, filter_, space, motion, contour,
          character, *, pitch=0, reverse=0, scan=0, scatter=.03, jitter=.10, spread=.35):
    size, density, texture = grain
    cutoff, resonance = filter_
    mix, decay, tone, shimmer = space
    attack, fall, sustain, release = amp
    rise, duration, *sends = contour
    params = {'Size': size, 'Density': density, 'Texture': texture, 'Pos Random': scatter,
              'Jitter': jitter, 'Stereo Spread': spread, 'Scan': scan, 'Direction': reverse,
              'Cutoff': cutoff, 'Resonance': resonance, 'Volume': volume, 'Pitch': pitch,
              'Env 1 Attack': attack, 'Env 1 Decay': fall, 'Env 1 Sustain': sustain,
              'Env 1 Release': release, 'Env 2 Attack': rise, 'Env 2 Decay': duration,
              'Env 2 Release': duration, **routes('Env 2', *sends), **motion,
              'Reverb Mix': mix, 'Decay': decay, 'Tone': tone, 'Shimmer': shimmer}
    macros = [character, ('Shade', {'Cutoff': -cutoff * .84, 'Resonance': .14}),
              ('Rush', {'Density': 37, 'Size': -.12, 'Jitter': .33}),
              ('Unison', {'Pitch Random': .025, 'Stereo Spread': .55}),
              ('Swell', {'Env 1 Attack': 1.8, 'Env 1 Release': 2.2}),
              ('Halo', {'Reverb Mix': .49, 'Shimmer': .65, 'Decay': .28})]
    return dict(name=name, sample=oxide(sample), about=about, params=params, sleep=True,
                macros=[(label, False, changes) for label, changes in macros],
                play={'seconds': 9 if notes is PAD else 6.5, 'notes': notes})


EVERYDAY = [
    sound('Round Sub', 'Basic_Sine', 'Centred sine bass with a short pitch drop. Play low and leave gaps.',
          BASS, 1.33, (.55, 5, .46), (.004, .55, .8, .09), (900, .08), (0, .45, .4, 0),
          lfo(3.1, SINE, ('Fine', .04)), (.003, .095, ('Pitch', .25), ('Density', .19)),
          ('Punch', {'Env 2 Depth A': .4, 'Env 2 Decay': .15}), spread=0, jitter=0, scatter=0),
    sound('Pocket Bass', 'Basic_Saw', 'Short saw bass. The filter envelope gives the front of each note a bite.',
          BASS, 1., (.28, 11, .43), (.003, .36, .54, .11), (340, .39), (0, .4, .5, 0),
          lfo('1/8', TRIANGLE, ('Cutoff', .07)), (.003, .44, ('Cutoff', .45), ('Texture', -.35)),
          ('Snap', {'Env 2 Decay': .74, 'Env 2 Depth A': .2}), spread=.05),
    sound('Felt Piano', 'Basic_Triangle', 'Rounded keys with a bright front and a soft, short tail.',
          KEYS, 1.61, (.25, 19, .62), (.004, 1.9, .17, .65), (1200, .16), (.13, .51, .45, .04),
          lfo(4.4, SINE, ('Fine', .07)), (.004, .32, ('Cutoff', .33), ('Pitch', .5)),
          ('Hammer', {'Env 2 Decay': .45, 'Env 2 Depth B': -.48})),
    sound('Drawbars', 'Pad_HarmoniumReed', 'A compact organ for sustained chords. The tremolo follows tempo.',
          KEYS, .93, (.42, 10, .59), (.018, .3, .88, .21), (3900, .13), (.08, .49, .66, 0),
          lfo('1/8T', SINE, ('Amp', .22), ('Fine', .1)), (.005, .28, ('Pitch', .5)),
          ('Rotor', {'LFO 1 Depth A': .43, 'LFO 1 Depth B': .35})),
    sound('String Section', 'Pad_AnalogStrings', 'A slow string pad that opens into a broad stereo chord.',
          PAD, .91, (.68, 9, .82), (.48, 2, .83, 1.65), (1900, .13), (.2, .68, .48, .07),
          lfo(.32, SINE, ('Fine', .11), ('Stereo Spread', .27)), (1.7, 3, ('Cutoff', .31), ('Size', -.3)),
          ('Rosin', {'Texture': -.48, 'Cutoff': 3500}), spread=.6, scan=.22),
    sound('Soft Brass', 'Drone_TapeBrass', 'A warm brass stab. Short notes accent the filter sweep.',
          KEYS, 1.6, (.24, 18, .52), (.035, .72, .34, .27), (690, .28), (.11, .46, .44, 0),
          lfo(4.9, TRIANGLE, ('Fine', .12)), (.055, .63, ('Cutoff', .39), ('Density', .23)),
          ('Open', {'Cutoff': 2700, 'Env 2 Decay': .7})),
    sound('Ribbon Lead', 'Basic_SuperSaw', 'A sustained saw lead with vibrato and a brief scoop into pitch.',
          LEAD, 1.94, (.14, 28, .62), (.02, .6, .8, .3), (3200, .23), (.16, .54, .57, .14),
          lfo(5.6, SINE, ('Fine', .28)), (.004, .18, ('Pitch', -.09), ('Cutoff', .22)),
          ('Scoop', {'Env 2 Depth A': -.3, 'Env 2 Decay': .32})),
    sound('Nylon Pick', 'Morph_PluckToDrone', 'A dry picked string. Keep notes short for a clean arpeggio.',
          LEAD, 1.1, (.18, 14, .3), (.003, .81, .07, .22), (2600, .19), (.09, .43, .53, .05),
          lfo(2.7, SINE, ('Fine', .06)), (.004, .43, ('Position', -.24), ('Texture', -.24)),
          ('Body', {'Position': .42, 'Env 1 Sustain': .4}), scatter=.005),
]

EXPERIMENTS = [
    sound('Ice Choir', 'Pad_HollowChoir', 'A reverse choir lifts into a bright octave. Hold Freeze after the chord opens.',
          PAD, 1.09, (.51, 12, .94), (.62, 2, .85, 2.2), (5200, .19), (.48, .96, .72, .9),
          lfo(.25, TRIANGLE, ('Position', .4), ('Scan', .63)), (1.2, 2.5, ('Pitch', .5), ('Cutoff', -.28)),
          ('Throat', {'Scan': -1.6, 'Resonance': .43}), reverse=1, spread=.82),
    sound('Clockwork Rain', 'Tex_GlassShimmer', 'Tiny glass grains jump around the sample on sixteenth notes.',
          PAD, 1.97, (.055, 53, .37), (.007, .83, .64, 1.1), (6900, .31), (.29, .86, .79, .68),
          lfo('1/16', SAMPLE_HOLD, ('Position', .64), ('Pitch', .51)), (.2, 1.7, ('Jitter', .7)),
          ('Storm', {'Size Random': .8, 'Pitch Random': .42}), spread=.94, jitter=.04),
    sound('Rust Cathedral', 'Tex_BowedMetal', 'A bowed metal drone folds down an octave as its resonance rises.',
          PAD, 1.20, (1.14, 6, .78), (.31, 1.4, .72, 2.6), (1700, .46), (.42, .96, .46, .46),
          lfo(.37, SMOOTH_RANDOM, ('Resonance', .35), ('Cutoff', .28)), (.72, 3.1, ('Pitch', -.5)),
          ('Grind', {'Resonance': .44, 'Pitch Random': .12}), pitch=-12, reverse=2, scan=-.33),
    sound('Broken Radio', 'Tex_TapeDustBed', 'Dust and narrow resonant whistles cut in and out on the beat.',
          PAD, .61, (.09, 35, .21), (.01, .6, .82, .62), (2400, .78), (.14, .57, .45, .2),
          lfo('1/8.', SQUARE, ('Amp', .72), ('Cutoff', .31)), (.04, 1.3, ('Scan', .86)),
          ('Tune', {'Cutoff': 5900, 'Scan': -1.4}), scatter=.6, jitter=.84),
    sound('Orbit Fifths', 'Drone_SubFifth', 'A high and low fifth trade places above a slow brass-like bed.',
          PAD, 1.0, (.29, 16, .73), (.12, 1, .75, 1.4), (2200, .24), (.34, .91, .62, .72),
          lfo('1/4.', SQUARE, ('Pitch', 7/24), ('Stereo Spread', .48)), (.37, 2.5, ('Density', .47)),
          ('Orbit', {'LFO 1 Depth A': .21, 'LFO 1 Rate': 3}), pitch=7, scan=.42),
    sound('Tape Reverse', 'Drone_TapeBrass', 'Reverse tape starts in tune, then slips sideways into a shower of grains.',
          PAD, .88, (.33, 14, .91), (.28, 2, .81, 1.6), (3500, .16), (.32, .84, .48, .38),
          lfo(.59, SAW, ('Fine', .9), ('Size', -.37)), (2.1, 2.6, ('Pitch Random', .36), ('Jitter', .64)),
          ('Splice', {'Pos Random': .72, 'Scan': -1.2}), reverse=1, scan=.72, spread=.75),
    sound('Pixel Harp', 'Basic_Sine', 'A hard-edged octave pulse breaks a sine wave into a bright, pitched rattle.',
          LEAD, 1.21, (.044, 48, .19), (.003, 1.2, .31, .83), (5400, .24), (.35, .85, .73, .83),
          lfo('1/16T', SQUARE, ('Pitch', .5), ('Texture', .36)), (.006, .76, ('Size', .23)),
          ('Bits', {'LFO 1 Rate': -5, 'Size Random': .56}), pitch=12, spread=.8),
    sound('Low Gravity', 'Morph_PluckToDrone', 'A pluck stretches into a rising cloud. Freeze the last chord and play over it.',
          PAD, 1.49, (.47, 11, .68), (.07, 1, .8, 2.8), (4300, .28), (.46, .97, .68, .89),
          lfo(.21, SINE, ('Position', .53), ('Size Random', .64)), (2.7, 3.2, ('Pitch', .75), ('Scan', .83)),
          ('Lift', {'Env 2 Attack': -2, 'Env 2 Depth A': .25}), reverse=2, spread=.88),
]
for group, family in zip((EVERYDAY, EXPERIMENTS), FAMILIES):
    for preset in group:
        preset['family'] = family
# Six additions for 0.3.1. Keep these at the end to preserve audition
# numbering and let existing installations add just the new patches.
ROOMS = [
    sound('Dub Stab', 'Basic_SuperSaw', 'Play short offbeat chords. A dark room hangs behind the filter snap.',
          KEYS, 1.8, (.19, 23, .45), (.005, .83, .13, .34), (820, .34), (.27, .69, .32, .06),
          lfo('1/8.', SINE, ('Cutoff', .11), ('Amp', .22)), (.006, .54, ('Cutoff', .4), ('Texture', -.28)),
          ('Skank', {'Env 1 Decay': -.56, 'Env 2 Decay': -.32, 'Reverb Mix': .21}), spread=.53),
    sound('Cane Flute', 'Pad_HarmoniumReed', 'A quick breath gives way to a narrow, wavering lead with a light plate tail.',
          LEAD, 1.28, (.26, 16, .71), (.074, .72, .72, .39), (2300, .18), (.23, .61, .61, .13),
          lfo(5.1, SINE, ('Fine', .19), ('Amp', .09)), (.01, .35, ('Pitch Random', .15), ('Cutoff', .29)),
          ('Breath', {'Env 2 Decay': .8, 'Env 2 Depth A': .25, 'Tone': .29}), pitch=12, spread=.18),
    sound('Rosewood', 'Basic_Triangle', 'A hollow mallet with a falling strike and a short, bright reflection.',
          LEAD, 1.97, (.23, 19, .49), (.003, 2.0, .24, .42), (1800, .28), (.2, .37, .77, .12),
          lfo(3.3, TRIANGLE, ('Texture', .17)), (.003, .17, ('Pitch', .79), ('Density', .36)),
          ('Mallet', {'Env 2 Decay': .24, 'Env 2 Depth A': -.46, 'Diffusion': -.42}), jitter=.03),
]
HALOS = [
    sound('Glass Canon', 'Tex_GlassShimmer', 'Two clocks divide a held note into a pitched pattern. Freeze between repeats.',
          PAD, 1.39, (.16, 28, .63), (.018, 1.1, .8, 1.7), (5900, .19), (.38, .89, .72, .82),
          lfo('1/8', SQUARE, ('Pitch', .25), ('Stereo Spread', .33)) |
          lfo('1/4.', SQUARE, ('Pitch', 3.5/24), ('Amp', .26), number=2),
          (.4, 3.2, ('Position', .49)), ('Canon', {'LFO 2 Rate': 1.1, 'LFO 2 Depth A': .15}),
          pitch=2, spread=.6, jitter=.02),
    sound('Undertow', 'Pad_AnalogStrings', 'Low reverse strings wash in slowly, leaving a high octave in the reverb.',
          PAD, 1.14, (.9, 7, .96), (.84, 2.1, .9, 2.4), (1150, .35), (.49, .97, .56, .94),
          lfo(.19, SINE, ('Scan', .87), ('Cutoff', .28)) |
          lfo(.33, SMOOTH_RANDOM, ('Size Random', .62), ('Fine', .59), number=2),
          (1.9, 3.7, ('Pitch', -.5), ('Stereo Spread', .66)),
          ('Surface', {'Env 2 Depth A': .5, 'Cutoff': 3800, 'Tone': .3}), pitch=-12, reverse=1, scan=-.36),
    sound('Morse Choir', 'Pad_HollowChoir', 'A chopped choir leaves a smooth, sustained chord behind each burst.',
          PAD, 1.05, (.095, 37, .41), (.006, .65, .63, .84), (3600, .22), (.4, .93, .67, .6),
          lfo('1/8T', SQUARE, ('Amp', .92), ('Texture', .31)) |
          lfo('1/4', SAMPLE_HOLD, ('Position', .5), ('Cutoff', .21), number=2),
          (.13, 1.6, ('Pitch', .5), ('Jitter', .72)),
          ('Signal', {'LFO 1 Rate': 3.8, 'Decay': -.45, 'Reverb Mix': -.28}), spread=.77),
]
for preset in ROOMS:
    preset['family'] = 'Rooms and plates'
for preset in HALOS:
    preset['family'] = 'Shimmer and freeze'
ADDITIONS = ROOMS + HALOS
PRESETS = EVERYDAY + EXPERIMENTS + ADDITIONS
