"""Six 16-bar pieces. Render only from decoded TINES bank patches, no samples or FX."""
from array import array
from math import sqrt
from pathlib import Path
import sys
import tempfile
import wave

from bank import codec, render

RATE = 44100
FRAMES = 8 * RATE


def transpose(notes, interval):
    return [(start, stop, velocity, key + interval) for start, stop, velocity, key in notes]


def riff(roots, hits):
    """Repeat a one-bar rhythm over four roots. Hits: step, length, velocity, interval."""
    return [(16 * bar + step, 16 * bar + step + length, velocity, root + interval)
            for bar, root in enumerate(roots) for step, length, velocity, interval in hits]


# Four scenes per piece. Each part is (patch number, trim, stereo position, score).
def room_tone():
    bass = riff([41, 40, 38, 43], [(0, 6, 91, 0), (9, 3, 65, 7), (13, 2, 74, 12)])
    chords = [(2, 8, 72, 57, 64), (11, 14, 54, 57, 60), (17, 24, 84, 55, 62),
              (27, 30, 65, 55, 59), (34, 40, 80, 53, 60), (43, 46, 67, 57, 64),
              (48, 52, 89, 53, 59), (55, 61, 65, 52, 60)]
    head = [(5, 8, 74, 72), (9, 11, 55, 71), (12, 18, 96, 69), (21, 23, 68, 67),
            (24, 29, 85, 64), (31, 33, 55, 65), (35, 39, 80, 69), (40, 43, 68, 72),
            (45, 49, 95, 76), (52, 55, 78, 74), (56, 62, 65, 67)]
    fills = [(0, 4, 68, 64), (14, 17, 63, 60), (19, 22, 55, 59), (28, 32, 70, 55),
             (33, 35, 61, 57), (44, 46, 72, 60), (50, 55, 62, 59), (57, 62, 80, 64)]
    return [
        [(46, .73, -.2, chords), (41, .80, .18, head)],
        [(42, .68, 0, bass), (43, .74, -.28, chords), (48, .77, .32, head)],
        [(45, .57, 0, bass), (47, .62, -.36, fills), (43, .70, .25, transpose(head, -12))],
        [(44, .55, -.12, bass[:-3] + [(48, 53, 76, 43), (56, 62, 87, 36)]),
         (46, .63, .28, chords), (41, .82, -.22, head[:-2] + [(52, 54, 59, 71), (56, 62, 79, 72)])],
    ]


def night_bus():
    roots = [33, 33, 36, 31]
    wheels = riff(roots, [(0, 3, 113, 0), (6, 2, 75, 7), (9, 1, 58, 0), (11, 3, 98, 12)])
    backbeat = riff(roots, [(3, 1, 52, 12), (4, 1, 116, 19), (10, 1, 65, 12), (12, 1, 110, 24)])
    hook = [(2, 5, 98, 57), (7, 8, 69, 60), (10, 13, 105, 64), (15, 17, 73, 62),
            (20, 22, 62, 60), (23, 26, 96, 57), (30, 31, 64, 55), (34, 37, 102, 60),
            (39, 41, 80, 64), (43, 46, 98, 67), (49, 52, 83, 62), (55, 60, 97, 55)]
    turn = riff([33, 36, 38, 40], [(0, 4, 110, 0), (5, 2, 76, 12), (9, 5, 95, 7)])
    return [
        [(50, .86, -.12, wheels), (53, .46, .4, backbeat), (51, .64, -.35, hook[:6])],
        [(54, .77, 0, wheels), (53, .51, .32, backbeat), (52, .73, -.26, hook)],
        [(56, .76, 0, turn), (55, .47, -.40, transpose(backbeat, 12)),
         (50, .52, .43, transpose(turn, 24))],
        [(49, .85, 0, wheels[:-4] + [(48, 52, 94, 31), (55, 61, 110, 33)]),
         (53, .40, -.39, backbeat[:-2]), (52, .74, .27, hook[:-1] + [(55, 60, 110, 57)])],
    ]


def catgut():
    roots = [38, 34, 41, 36]
    bass = riff(roots, [(0, 5, 97, 0), (6, 2, 76, 12), (10, 4, 85, 7)])
    pick = riff(roots, [(2, 2, 79, 19), (5, 2, 61, 24), (8, 3, 94, 26), (13, 2, 74, 24)])
    tune = [(0, 4, 84, 69), (4, 5, 61, 72), (7, 10, 100, 74), (12, 15, 72, 76),
            (17, 22, 89, 77), (24, 26, 71, 74), (27, 31, 95, 69), (34, 37, 77, 72),
            (40, 45, 99, 69), (46, 48, 70, 67), (50, 53, 83, 64), (56, 62, 102, 62)]
    snaps = riff(roots, [(3, 1, 78, 12), (6, 1, 107, 19), (11, 1, 68, 19), (14, 1, 102, 24)])
    return [
        [(63, .74, -.35, bass), (58, .60, .33, pick), (61, .63, 0, tune[2:])],
        [(59, .79, -.11, bass), (57, .56, .43, snaps), (62, .77, -.29, tune)],
        [(64, .58, .08, bass), (60, .78, -.37, tune), (63, .50, .38, pick[4:])],
        [(63, .86, 0, bass[:-1] + [(56, 62, 96, 38)]), (61, .48, .4, pick[:-2]),
         (58, .72, -.4, tune)],
    ]


def shift_change():
    pedal = [(0, 16, 105, 38), (16, 31, 98, 38), (32, 46, 101, 41), (48, 61, 110, 36)]
    teeth = [(0, 12, 86, 69), (12, 24, 73, 65), (24, 36, 92, 62),
             (36, 48, 84, 60), (48, 60, 94, 67)]
    switch = [(3, 8, 83, 57), (11, 13, 62, 60), (17, 23, 97, 62), (27, 31, 79, 57),
              (33, 40, 101, 65), (43, 46, 65, 60), (50, 54, 85, 55), (57, 61, 77, 60)]
    return [
        [(65, .54, -.45, switch), (66, .92, 0, pedal), (67, .43, .40, teeth[2:])],
        [(68, .82, 0, pedal), (69, .54, .42, switch), (71, .41, -.43, teeth)],
        [(70, .77, -.22, transpose(pedal, 12)), (67, .51, .37, teeth),
         (65, .48, -.43, transpose(switch, 12))],
        [(72, .88, 0, pedal[:-1] + [(48, 60, 110, 38)]), (71, .44, .39, teeth[:-1]),
         (69, .56, -.41, switch[:-2] + [(48, 60, 89, 62)])],
    ]


def dusk_chorus():
    water = [(0, 23, 87, 45), (25, 37, 74, 41), (40, 59, 89, 43)]
    canopy = [(2, 13, 70, 64), (15, 24, 83, 72), (27, 36, 66, 69), (39, 47, 72, 67), (50, 60, 86, 71)]
    calls = [(5, 9, 85, 76), (11, 13, 61, 79), (19, 26, 102, 81), (32, 34, 70, 84),
             (35, 38, 55, 81), (44, 49, 94, 79), (53, 58, 71, 76)]
    return [
        [(73, .81, 0, water), (78, .57, .54, canopy), (74, .26, -.55, calls[:3])],
        [(77, .71, -.12, water), (76, .52, -.51, canopy), (79, .74, .45, transpose(calls, -24))],
        [(75, .68, 0, transpose(water, -5)), (80, .31, .45, calls), (74, .24, -.46, canopy)],
        [(73, .78, -.10, water[:2] + [(40, 57, 90, 45)]), (78, .52, -.54, calls[1:]),
         (76, .51, .50, canopy[:-1] + [(50, 59, 74, 72)])],
    ]


def free_fall():
    gravity = [(0, 17, 98, 50), (21, 32, 82, 46), (34, 46, 89, 48), (48, 59, 94, 50)]
    high = [(1, 9, 75, 69), (11, 15, 64, 74), (18, 27, 90, 72), (30, 34, 68, 65),
            (37, 44, 77, 67), (47, 51, 64, 69), (53, 59, 94, 74)]
    # One chord, three different release orders. The note-offs carry the tune.
    def exits(key, stops):
        return [(bar*16, bar*16+stop, 86, key) for bar, stop in enumerate(stops)]
    return [
        [(81, .74, -.16, gravity), (87, .51, .44, high), (85, .54, -.48, transpose(high[2:], -12))],
        [(82, .69, -.5, exits(62, [3, 11, 7, 3])), (82, .69, 0, exits(65, [7, 3, 11, 11])),
         (82, .69, .5, exits(69, [11, 7, 3, 7]))],
        [(84, .72, 0, transpose(gravity, 12)), (83, .59, -.35, high),
         (86, .52, .48, transpose(gravity, -12))],
        [(88, .62, -.41, [(0, 19, 91, 50), (24, 54, 97, 62)]), (81, .58, .44, high[:-2]),
         (88, .54, .19, [(5, 18, 72, 69), (24, 54, 85, 57)])],
    ]


PIECES = {
    'Backline': ('Room-Tone', room_tone),
    'Low-End': ('Night-Bus', night_bus),
    'Plucked': ('Catgut', catgut),
    'Machines': ('Shift-Change', shift_change),
    'Organisms': ('Dusk-Chorus', dusk_chorus),
    'Broken-Physics': ('Free-Fall', free_fall),
}


def perform(out, bank, title, scenes):
    patches = {}
    for path in (out/bank.lower()).glob('*.patch'):
        patch, tail = codec.decode_patch(path.read_bytes())
        assert not tail
        patches[int(path.name[:2])] = patch
    assert len(scenes) == 4 and len(patches) == 8
    assert {slot for scene in scenes for slot, *_ in scene} == set(patches)
    channels = [array('f', [0]) * (FRAMES * len(scenes)) for _ in range(2)]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stem = Path(tmp)/'stem.wav'
        for index, scene in enumerate(scenes):
            for slot, trim, pan, notes in scene:
                for previous, current in zip(notes, notes[1:]):
                    assert previous[1] <= current[0], (title, index, slot, previous, current)
                render(out/'bank-render', patches[slot], stem, '--performance', score=notes)
                with wave.open(str(stem)) as wav:
                    assert wav.getparams()[:4] == (2, 2, RATE, FRAMES)
                    samples = array('h', wav.readframes(FRAMES))
                for side, channel in enumerate(channels):
                    gain = trim * sqrt(1 + (pan if side else -pan))
                    for frame, value in enumerate(samples[side::2], index * FRAMES):
                        channel[frame] += gain * value
    peak = max(max(map(abs, channel)) for channel in channels)
    assert peak > 0
    pcm = array('h', (round(29500 * x / peak) for pair in zip(*channels) for x in pair))
    dest = out/f'TINES-{title}.wav'
    with wave.open(str(dest), 'wb') as wav:
        wav.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
        wav.writeframes(pcm.tobytes())
    print(dest, sorted(patches), flush=True)


if __name__ == '__main__':
    for name, (title, score) in PIECES.items():
        perform(Path(sys.argv[1]), name, title, score())
