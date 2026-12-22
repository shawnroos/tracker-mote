"""Play the packed BOW voice using its published CE macro routes.

The plugin receives final parameters, not raw macros. Mirror the additive
part of PatchImpl_perf.cpp: bipolar amounts span -100..100, others 0..100.
"""
from array import array
from math import isfinite, sqrt
import sys
import wave

from emu.machine import Machine


def apply_macros(m, voice, values, previous=None, *, base=None):
    params = m.metadata['params']
    targets = {}
    for macro in m.metadata['macros'].values():
        value = values.get(macro['name'], 0) / (200 if macro['bipolar'] else 100)
        for pid, amount in macro['modifiers']:
            p = params[pid]
            targets.setdefault(pid, p['default'] if base is None else base[pid])
            targets[pid] += value * amount * (p['max'] - p['min'])
    for pid, value in targets.items():
        p = params[pid]
        value = min(p['max'], max(p['min'], value))
        if previous is None or previous.get(pid) != value:
            m.set_param([voice], pid, value)
            if previous is not None:
                previous[pid] = value


def phrase(m, voice, perform):
    m.audio('voice_reset', [voice])
    m.apply_defaults([voice])
    m.set_param([voice], m.param_ids()['Instrument'], 3)
    audio = array('f')
    position, previous = {}, {}

    def move(blocks, **end):
        # Linear knob rides in CE's macro units, updated every eight blocks.
        start = position.copy()
        for i in range(blocks):
            if perform and end and (i % 8 == 0 or i == blocks-1):
                for name, target in end.items():
                    a = start.get(name, 0)
                    position[name] = round(a + (target-a) * i / (blocks-1))
                apply_macros(m, voice, position, previous)
            left, right = m.render(voice)
            for l, r in zip(left, right):
                audio.extend((l, r))

    if perform:
        position.update(Swell=-74, Bridge=-34)
        apply_macros(m, voice, position, previous)
    m.note_on(voice, 38, 107)
    move(540, Swell=46, Vibrato=45, Wood=34)
    move(360, Spread=95, Grip=35, Bridge=12)
    for old, note, length, settings in [
            (38, 41, 275, dict(Bridge=44, Vibrato=25)),
            (41, 45, 350, dict(Swell=12, Vibrato=76, Grip=55)),
            (45, 43, 265, dict(Bridge=-26, Grip=0, Wood=55)),
            (43, 38, 570, dict(Swell=-69, Vibrato=12, Spread=18))]:
        m.note_on(voice, note, 99)
        m.note_off(voice, old)
        move(length, **settings)
    m.note_off(voice, 38)
    move(190)
    if m.is_active(voice) or any(audio[-256:]) or not all(isfinite(x) and abs(x) <= .8 for x in audio):
        raise RuntimeError('invalid performance audio or release')
    return audio


def render(image, output):
    m = Machine(image, pre_alloc=4096)
    m.create_metadata()
    voice = m.create_voice(0)
    pair = [phrase(m, voice, perform) for perform in (False, True)]
    m.destroy_voice(voice)
    levels = [sqrt(sum(x*x for x in take)/len(take)) for take in pair]
    if min(levels) < .005 or pair[0] == pair[1] or m.violations or m.forbidden_calls:
        raise RuntimeError('silent or identical takes, or ARM runtime violation')
    with wave.open(output, 'wb') as wav:
        wav.setparams((2, 2, 44100, 0, 'NONE', 'not compressed'))
        for take, level in zip(pair, levels):
            gain = 32767 * min(levels) / level
            samples = array('h', (round(x*gain) for x in take))
            if sys.byteorder != 'little':
                samples.byteswap()
            wav.writeframes(samples.tobytes())
    print(f'ARM dry / performed at {len(pair[0])/88200:.3f}s, matched RMS {min(levels):.5f}')


if __name__ == '__main__':
    render(*sys.argv[1:])
