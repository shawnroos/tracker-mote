"""Unstrung: patch settings and full-travel M6 changes in editor units."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Sound:
    name: str
    instrument: str
    description: str
    settings: dict
    gesture: str
    changes: dict


SOUNDS = (
    # Empty changes keep the engine's own bipolar Sustain macro.
    Sound('Koto', 'Koto', 'Dry koto with the original pluck, wood and open strings.',
          {}, 'Sustain', {}),
    Sound('Shamisen', 'Shamisen', 'Dry shamisen with the original skin and sawari.',
          {}, 'Sustain', {}),

    Sound('Koto Cedar', 'Koto', 'A softer hand rolls up the strings in a small room.', {
        'Pluck position': .43, 'Hardness': .39, 'Pick noise': .22, 'Touch': .85,
        'Body size': .56, 'String/body': .43, 'Other strings': .49,
        'Decay': .67, 'Release': .56, 'Humanize': .38, 'Room': .24, 'Yuri': .045,
    }, 'Bloom', {'Other strings': .32, 'Choir decay': .18, 'Room': .28, 'Humanize': .26}),

    Sound('Shamisen Bachi', 'Shamisen', 'A close, low bachi strike with a short, dry skin response.', {
        'Stroke': 'Alternate', 'Pluck position': .18, 'Hardness': .69, 'Pick noise': .48,
        'Body': .58, 'Body decay': .42, 'String/body': .54, 'Touch': .89, 'Sawari': .46,
        'Damping': .085, 'Release': .35, 'Humanize': -.26, 'Room': .11,
    }, 'Bite', {'Pluck position': -.11, 'Hardness': .25, 'Sawari': .26, 'Damping': .14}),

    # Hairline changes. The ear should still be able to find the string.
    Sound('Hairline', 'Koto', 'Two nearly coincident pitches drift apart inside a long glassy note.', {
        'Pluck position': .14, 'String size': .22, 'Body size': .61, 'String/body': .36,
        'Vibration': .39, 'Beat rate': .28, 'Decay': .84, 'Release': .68, 'Other strings': .61,
        'Choir decay': .72, 'Room': .36, 'Humanize': .24, 'Source': 'Drift',
        'Destination': 'Press', 'Mod depth': .026, 'Mod rate': .33,
        'LFO 1 Rate': '12 steps', 'LFO 1 > Beat rate': .16, 'Env 2 > Hardness': .21,
    }, 'Split', {'Beat rate': .54, 'Vibration': .55, 'Mod depth': .12, 'Detune': .43}),

    Sound('Moth Wing', 'Shamisen', 'A soft stroke leaves a little flutter of contact noise behind it.', {
        'Stroke': 'Pull off', 'Pluck position': .8, 'Hardness': .18, 'Pick noise': .18,
        'String size': .28, 'Body size': .25, 'String/body': .27, 'Sawari': .16,
        'Decay': .94, 'Release': .54, 'Humanize': -.3, 'Room': .19,
        'Env 2 Loop': 'On', 'Env 2 Attack': .019, 'Env 2 Decay': .084,
        'Env 2 > Sawari': .49, 'LFO 2 Wave': 'Sine', 'LFO 2 Rate': '3 steps',
        'LFO 2 > Yuri': .085, 'LFO 2 > Vibration': .31,
    }, 'Swarm', {'Env 2 Decay': -.051, 'Sawari': .41, 'LFO 2 > Yuri': .41, 'Room': .28}),

    Sound('Ghost Frets', 'Koto', 'A light finger near the midpoint leaves an octave hanging behind the attack.', {
        'Pluck position': .09, 'String size': .04, 'Hardness': .78, 'String/body': .09,
        'Damping': .3, 'Mute point': 1, 'Decay': 1, 'Sawari': .025, 'Other strings': .09,
        'Room': .26, 'Touch': .36, 'Env 2 Decay': .072, 'Env 2 > Damping': -.28,
        'LFO 1 Rate': '8 steps', 'LFO 1 > Mute point': -.012, 'Yuri': .095,
    }, 'Slide', {'Mute point': -.37, 'LFO 1 > Mute point': .23, 'Vibration': .7, 'Damping': -.135}),

    Sound('Loose Change', 'Shamisen', 'An envelope crosses the trigger once. The second strike lands with a different string gauge.', {
        'Body size': .12, 'Body': .75, 'String/body': .69, 'Body decay': .78,
        'Stroke': 'Alternate', 'Damping': .25, 'Hardness': .93, 'Pick noise': .48,
        'Env 2 Attack': .235, 'Env 2 Decay': .31, 'Env 2 > Trigger': .85,
        'Env 2 > String size': -.72, 'Env 2 > Position': .93, 'Room': .23,
        'Humanize': .21, 'Start bend': -.45, 'Settle': .02,
    }, 'Scatter', {'Env 2 Attack': .51, 'Humanize': .65, 'Env 2 > Press': .77, 'Body decay': .2}),

    # Shapes a hand cannot make: a reverse envelope, a closing throat,
    # a slow clock against fast strokes and a broken capstan.
    Sound('Backwards Rain', 'Koto', 'The nail disappears. A bowed swell opens upwards and falls out of tune.', {
        'Amp mode': 'Follow Env 1', 'Env 1 Wave': 'AR', 'Env 1 Attack': .32,
        'Env 1 Release': .175, 'Env 2 Attack': .49, 'Env 2 Decay': .23,
        'Env 2 > Press': .32, 'Env 1 > Brightness': .76, 'Brightness': .19,
        'String size': .17, 'Body size': .82, 'Body decay': .76, 'String/body': .34,
        'Decay': .99, 'Room': .62, 'Humanize': -.47, 'Vibration': .54, 'Beat rate': .36,
        'LFO 1 Rate': '6 steps', 'LFO 1 > Vibration': .31,
    }, 'Undertow', {'Env 1 Attack': .19, 'Env 2 > Press': -1.3, 'Room': .33, 'Detune': .65}),

    Sound('Tin Throat', 'Shamisen', 'A tiny skin and a bending buzz make a pair of uneven vowel sounds.', {
        'Pluck position': .075, 'String size': .8, 'Body size': .055, 'Body': .9,
        'String/body': .45, 'Body decay': .86, 'Sawari': .43, 'Decay': .96,
        'Amp mode': 'Follow Env 1', 'Env 1 Attack': .021, 'Env 1 Release': .115,
        'Env 2 Loop': 'On', 'Env 2 Attack': .095, 'Env 2 Decay': .24,
        'Env 2 > Sawari': .55, 'Env 2 > Press': .57, 'Env 2 > Brightness': .86,
        'Brightness': .085, 'LFO 2 > Yuri': .53, 'LFO 2 Warp X': 4, 'Room': .19,
    }, 'Choke', {'Env 2 Decay': -.17, 'Env 2 > Press': -.96, 'String size': -.62, 'LFO 2 > Level': .45}),

    Sound('Tide Clock', 'Koto', 'Three-step plucks drift across an eight-step sweep of the pick and damper.', {
        'Stroke': 'Alternate', 'String size': .27, 'Pluck position': .51, 'Body size': .65,
        'Damping': .135, 'Mute point': .6, 'Release': .42, 'Room': .41, 'Humanize': .34,
        'LFO 1 Wave': 'Square', 'LFO 1 Rate': '3 steps', 'LFO 1 > Trigger': 1,
        'LFO 2 Rate': '8 steps', 'LFO 2 Retrig': 'Free', 'LFO 2 > Position': .47,
        'LFO 2 > Mute point': .34, 'LFO 2 > Damping': .14, 'LFO 2 > Hardness': -.39,
    }, 'Riptide', {'LFO 2 > Press': .48, 'Humanize': -.99, 'Body size': .34, 'Choir decay': .43}),

    Sound('Bad Splice', 'Shamisen', 'A warped tape loop jumps between pitches as the head loses contact.', {
        'Body size': .74, 'Body decay': .36, 'String/body': .23, 'Vibration': .67,
        'Decay': .91, 'Room': .22, 'Start bend': -1.8, 'Settle': .03, 'Stroke': 'Upstroke',
        'LFO 1 Wave': 'Saw down', 'LFO 1 Rate': '2 steps', 'LFO 1 Warp X': -3,
        'LFO 1 > Trigger': .94, 'LFO 1 > Level': .95, 'LFO 1 Polarity': 'Uni',
        'LFO 2 Wave': 'Sample & hold', 'LFO 2 Rate': '6 steps', 'LFO 2 > Press': .73,
        'LFO 2 > Pick noise': .64, 'LFO 2 > Sawari': .58, 'LFO 2 Retrig': 'Free',
    }, 'Dropout', {'LFO 2 > Level': .77, 'LFO 2 > Press': .27, 'Start bend': -3.8, 'Room': .4}),

    # Extreme body scale, fast physical re-strikes and unstable tuning.
    Sound('Sunken Bell', 'Koto', 'An oversized cavity and a detuned choir keep ringing after the string stops.', {
        'Body size': 1, 'Body decay': 1, 'Body': .98, 'String/body': .94,
        'String size': .96, 'Hardness': .98, 'Pick noise': .73, 'Damping': .48,
        'Other strings': .96, 'Detune': .78, 'Choir decay': 1, 'Room': .75,
        'Start bend': 5.3, 'Settle': .12, 'Humanize': -.67,
        'Env 2 > Damping': -.42, 'Env 2 Decay': .37, 'Env 2 > Press': .9,
        'LFO 1 Rate': '2 steps', 'LFO 1 > Vibration': .93, 'Beat rate': .92,
    }, 'Surface', {'Body size': -.73, 'String/body': -.38, 'Damping': -.27, 'Room': -.45}),

    Sound('Rubber Teeth', 'Shamisen', 'A bachi ratchet stretches a different string on each rebound.', {
        'String size': .56, 'Body size': .39, 'Body decay': .29, 'String/body': .31,
        'Hardness': .98, 'Sawari': .94, 'Start bend': -5.2, 'Settle': .041,
        'Humanize': .32, 'Damping': .32, 'Room': .12, 'Touch': .96,
        'LFO 1 Wave': 'Square', 'LFO 1 Rate': '3/4 step', 'LFO 1 > Trigger': 1,
        'LFO 2 Wave': 'Sample & hold', 'LFO 2 Rate': '8 steps', 'LFO 2 > String size': 1,
        'LFO 2 > Position': .71, 'LFO 2 > Damping': .28, 'LFO 2 > Press': .93,
    }, 'Snap', {'Start bend': 11.2, 'Settle': -.03, 'Pick noise': .5, 'Humanize': .55}),

    Sound('Bird Relay', 'Koto', 'A looping AD envelope picks the wire. An unrelated clock decides the accent.', {
        'Pluck position': .08, 'String size': .02, 'Body size': .04, 'String/body': .18,
        'Hardness': .82, 'Pick noise': .06, 'Damping': .37, 'Finger press': 3, 'Room': .53,
        'Stroke': 'Hammer', 'Env 2 Loop': 'On', 'Env 2 Attack': .045, 'Env 2 Decay': .096,
        'Env 2 > Trigger': .97, 'Env 2 > Press': -.84, 'Env 2 > Sawari': .61,
        'LFO 1 Rate': '1 step', 'LFO 1 > Brightness': .92, 'Brightness': .3,
        'LFO 2 Wave': 'Sample & hold', 'LFO 2 Rate': '4 steps', 'LFO 2 > Position': .95,
        'LFO 2 > String size': .8, 'LFO 2 Retrig': 'Free', 'Humanize': -.56,
    }, 'Flock', {'Env 2 Decay': -.069, 'Env 2 Attack': -.032, 'Humanize': -.44, 'LFO 1 > Press': .83}),

    Sound('Fault Line', 'Shamisen', 'A loose drumhead under a snapped string. The impact drops into a low rumble.', {
        'Body size': .98, 'Body': .93, 'Body decay': .86, 'String/body': .84,
        'Pick noise': 1, 'String size': .98, 'Start bend': 7, 'Settle': .052,
        'Finger press': -3.75, 'Sawari': .87, 'Damping': .48, 'Tail': .59, 'Room': .26,
        'LFO 1 Wave': 'Square', 'LFO 1 Rate': '3/2 step', 'LFO 1 > Trigger': 1,
        'LFO 2 Wave': 'Saw up', 'LFO 2 Rate': '4 steps', 'LFO 2 > Position': .86,
        'LFO 2 > Hardness': .81, 'LFO 2 > Press': -1, 'LFO 2 > Damping': .48,
        'Env 2 > Brightness': .86, 'Brightness': .27, 'Humanize': .63,
    }, 'Rupture', {'String/body': -.66, 'Body size': -.55, 'Damping': -.29, 'Release': .44}),
)
