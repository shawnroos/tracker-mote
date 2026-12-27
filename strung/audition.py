"""Dry auditions from one or two packed ARM engines. No samples or post FX."""
import math
import sys
import wave
from array import array
from pathlib import Path

from emu.machine import Machine
from patch_keys import PATCH_IDS

# MIDI note, velocity, spacing in CE blocks. Koto: a slow press and a rake
# through D hira-joshi. Shamisen: accented low D, alternating bachi, choke.
phrases = [
    [(50, 98, 129), (57, 89, 212), (58, 66, 50), (62, 82, 102), (63, 80, 44),
     (67, 98, 134), (57, 53, 14), (58, 61, 14), (62, 67, 15), (63, 72, 16),
     (67, 78, 18), (69, 87, 19), (70, 93, 24), (74, 104, 443)],
    [(50, 116, 155), (55, 68, 58), (62, 92, 113), (65, 77, 46), (62, 87, 52),
     (55, 75, 55), (50, 105, 128), (50, 55, 37), (50, 91, 42), (50, 57, 36),
     (50, 98, 44), (55, 83, 65), (57, 71, 50), (62, 100, 118), (50, 110, 394)],
]


# An alternative reading of the same notes, with the same total duration.
# Velocity, spacing, gate (blocks, None = let ring), hand position (%).
# The koto rake accelerates into the high D. The shamisen's quiet return
# strokes leave a gap before the next accent, rather than a fixed gate.
phrasing = [
    [(91, 146, 109, 39), (85, 238, 203, 31), (54, 36, 22, 44), (90, 110, 96, 19),
     (57, 27, 19, 36), (102, 144, 112, 22), (42, 25, None, 46), (50, 21, None, 42),
     (55, 16, None, 38), (59, 13, None, 35), (66, 10, None, 32), (76, 9, None, 30),
     (83, 14, 13, 27), (101, 425, 282, 24)],
    [(111, 180, 114, 22), (54, 37, 15, 42), (94, 127, 103, 19), (82, 31, 26, 34),
     (88, 66, 50, 32), (53, 44, 13, 40), (106, 155, 84, 15), (51, 26, 11, 43),
     (86, 49, 37, 23), (60, 32, 16, 38), (102, 62, 48, 17), (73, 54, 26, 27),
     (81, 27, 22, 34), (95, 125, 88, 22), (106, 378, 216, 30)],
]


def performance(path, model, gestures=False, phrased=False, body_only=False, settings=None):
    m = Machine(str(path))
    m.create_metadata()
    assert m.header.code_name == 'STRUNG' and m.header.type_id_play_tracker == 712
    voices = [m.create_voice(i) for i in range(2)]
    m.apply_defaults(voices)
    ids = PATCH_IDS
    m.set_param(voices, ids['Instrument'], model)
    for name, value in (settings or {}).items():
        m.set_param(voices, ids[name], value)
    if body_only:
        # V5 diagnostic: no sympathetic strings, only the shared shell.
        m.set_param(voices, ids['Other strings'], 0)
    held = [None, None]
    pcm = array('f')
    for event, (note, velocity, length) in enumerate(phrases[model]):
        gate = 27 if model and length < 60 else None
        if phrased:
            velocity, length, gate, hand = phrasing[model][event]
            assert gate is None or 0 < gate < length
            m.set_param(voices, ids['Pluck position'], hand / 100)
        lane = event % 2
        if held[lane] is not None:
            m.note_off(voices[lane], held[lane])
        if gestures or phrased:
            # Use explicit directions for the alternating bachi flourish:
            # CE can allocate successive notes to different voices.
            stroke = 0
            if model:
                if event in (3, 12):
                    stroke = 3  # hammer
                elif event == 4:
                    stroke = 4  # pull off
                elif event in (7, 9):
                    stroke = 2  # upstroke
            m.set_param(voices, ids['Stroke'], stroke)
            vibrato = .24 if event in (1, 13) else 0
            if phrased and not model:
                vibrato = {1: .11, 5: .19, 13: .32}.get(event, 0)
            m.set_param(voices, ids['Yuri'], vibrato)
        m.note_on(voices[lane], note, velocity)
        held[lane] = note
        for i in range(length):
            if phrased and not model and event == 1 and 61 <= i <= 185:
                # The bass has been damped before this shared press starts.
                ramp = min(1, (i - 61) / 31, (185 - i) / 45)
                m.notify_final(voices, ids['Finger press'], ramp * ramp * (3 - 2 * ramp))
            elif not phrased and not model and event == 1 and 49 <= i <= 151:
                press = max(0, min(1, (i - 49) / 18, (151 - i) / 26))
                m.notify_final(voices, ids['Finger press'], press)
            if i == gate:
                m.note_off(voices[lane], note)
                held[lane] = None
            if not phrased and i == 195 and length > 300:
                for v, n in zip(voices, held):
                    if n is not None:
                        m.note_off(v, n)
            (l0, r0), (l1, r1) = [m.render(v) for v in voices]
            direct = [0.] * 128 if body_only else [a + b for a, b in zip(l0, l1)]
            left, right = m.post_process(voices[0], direct, [a + b for a, b in zip(r0, r1)])
            if body_only:
                assert left == right, 'expected mono body without sympathetic strings'
            for frame in zip(left, right):
                pcm.extend(frame)
    assert len(pcm) == 2 * 128 * sum(row[2] for row in phrases[model])
    assert not m.violations and not m.forbidden_calls
    # Short fade only at the clip boundary, never at an individual strike.
    for i in range(882):
        pcm[-1-i] *= (i // 2) / 441
    return pcm


def rms(pcm):
    return math.sqrt(sum(x * x for x in pcm) / len(pcm))


if __name__ == '__main__':
    phrased = sys.argv[1:2] == ['--phrasing']
    solo = sys.argv[1:2] == ['--body-only']
    args = sys.argv[2:] if phrased or solo else sys.argv[1:]
    if not __debug__ or len(args) not in (2, 3) or (solo and len(args) != 2):
        sys.exit('Use Python with assertions: audition.py [--phrasing|--body-only] output.wav [before.psyn] STRUNG.psyn')
    output, *paths = args
    with wave.open(output, 'wb') as out:
        out.setparams((2, 2, 44100, 0, 'NONE', ''))
        for model in range(2):
            if phrased and len(paths) == 1:
                labels = ['original', 'phrased']
                clips = [performance(paths[0], model, gestures=True, phrased=b) for b in (False, True)]
                assert clips[0] != clips[1]
            else:
                # Two engines always get the same playing instructions.
                labels = paths
                clips = [performance(path, model, gestures=len(paths) == 1,
                                     phrased=phrased or solo, body_only=solo) for path in paths]
            levels = [rms(x) for x in clips]
            assert all(.001 < level < 1 for level in levels)
            target = min(.095, *(level * .9 / max(map(abs, x)) for x, level in zip(clips, levels)))
            for path, pcm, level in zip(labels, clips, levels):
                scaled = array('h', (round(x * target / level * 32767) for x in pcm))
                print(f'{out.tell()/44100:.3f}s', ('Koto', 'Shamisen')[model], Path(path),
                      f'RMS {rms(scaled)/32767:.5f}, peak {max(map(abs, scaled))/32767:.3f}')
                out.writeframes(scaled.tobytes())
                out.writeframes(bytes(44100))  # quarter-second separation
