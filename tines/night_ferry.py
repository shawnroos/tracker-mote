"""Night Ferry. One four-part score, rendered dry and with TINES's tremolo and chorus."""
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
import soundfile as sf

RATE, BLOCK, BPM, PPQ = 44100, 128, 86, 480
# Bass, two inner voices, touch, rhythm, then (sixteenth, pitch, accent).
# The A–G–F–E answer returns over each change of harmony.
SCORE = [
    (38, 53, 60,  21, 'roll', [(4,69,9),(9,67,2),(12,65,6),(14,64,-4)]),
    (34, 53, 57,  30, 'air',  [(0,62,9),(7,65,6),(10,69,11),(14,72,1)]),
    (43, 53, 58,  38, 'roll', [(2,69,8),(6,67,4),(9,65,2),(12,62,6)]),
    (33, 55, 61,  42, 'air',  [(0,64,6),(5,65,1),(8,64,10),(13,61,-3)]),

    (38, 53, 60,  53, 'push', [(0,62,5),(3,64,1),(6,69,14),(10,67,4),(13,65,8)]),
    (43, 53, 59,  58, 'lift', [(0,64,8),(6,67,14),(9,69,2),(12,71,9),(15,74,0)]),
    (36, 52, 59,  63, 'push', [(2,76,12),(7,74,1),(10,71,8),(13,67,-4)]),
    (41, 52, 57,  56, 'air',  [(0,69,12),(4,67,1),(6,64,6),(12,60,-5)]),

    (35, 53, 57,  71, 'lift', [(0,62,15),(3,65,1),(6,69,8),(10,74,11),(14,72,-2)]),
    (40, 50, 56,  82, 'push', [(0,71,11),(6,67,16),(10,65,8),(12,64,4),(15,62,-6)]),
    (33, 55, 60,  87, 'lift', [(0,64,10),(3,67,0),(6,71,15),(11,72,6),(14,76,5)]),
    (45, 55, 61,  94, 'push', [(0,77,9),(3,76,2),(6,73,14),(9,70,1),(12,69,11),(14,67,0)]),

    (38, 53, 60, 107, 'hit',  [(0,69,16),(3,69,2),(6,76,13),(10,74,5),(12,72,11),(15,69,3)]),
    (34, 53, 57, 111, 'lift', [(0,77,14),(5,76,4),(8,72,7),(11,69,9),(14,65,1)]),
    (43, 53, 58, 114, 'hit',  [(0,67,9),(3,69,1),(6,74,13),(10,72,2),(12,70,8),(14,69,-2)]),
    (33, 55, 61, 100, 'push', [(0,64,14),(3,65,1),(6,67,9),(9,70,5),(12,69,8)]),

    (34, 53, 57,  74, 'air',  [(1,69,11),(6,67,1),(10,65,7),(14,64,-2)]),
    (43, 53, 58,  47, 'roll', [(0,62,10),(6,65,9),(9,69,2),(13,67,6)]),
    (38, 53, 60,  27, 'air',  [(0,65,8),(5,64,1),(10,62,2),(14,57,-9)]),
    (38, 53, 59,  16, 'end',  [(5,64,7),(10,69,-4)]),
]

# Each row is lane, onset, length, accent. Small delays roll the chord by hand.
FIGURES = {
    'roll': [(0,0,12,-5),(1,1.1,12,-8),(2,2.2,11,0),(1,14,1.3,-15)],
    'air':  [(0,0,9,-2),(1,.12,6,-12),(2,.26,6,-6),(1,8,6,-10),(2,8.14,6,-3)],
    'push': [(0,0,5,1),(1,.12,3,-9),(2,.2,3,-4),(1,6,4,-4),(2,6.09,4,1),
             (0,10,4,-11),(1,12,2,-12),(2,12.11,2,-6)],
    'lift': [(0,0,7,-3),(1,2,3,-11),(2,2.12,3,-5),(0,7,6,-9),(1,8,5,-8),(2,8.08,5,0)],
    'hit':  [(0,0,4,3),(1,.04,3,-6),(2,.12,3,2),(0,6,3,-1),(1,6.1,3,1),
             (2,6.15,3,5),(1,10,1.3,-12),(2,10.08,1.3,-4),(0,12,3,2)],
    'end':  [(0,0,17,-7),(1,1.2,16,-4),(2,3,14,0)],
}


def ticks(sixteenth):
    whole = int(sixteenth)
    swing = .105 * (whole % 2)
    return round((sixteenth + swing) * PPQ / 4)


def score():
    notes = [(0, 3, 69, 2.5, 1)]
    for bar, (bass, mid, high, touch, pattern, melody) in enumerate(SCORE):
        start = 4 + bar * 16
        for lane, when, length, accent in FIGURES[pattern]:
            key = (bass, mid, high)[lane]
            if lane == 0 and when > 0:
                key += 12
            notes.append((start + when, lane, key, length, touch + accent))
        for i, (when, key, accent) in enumerate(melody):
            nxt = melody[i+1][0] if i + 1 < len(melody) else 16
            length = (nxt - when) * (.66 if pattern == 'hit' else .90)
            notes.append((start + when + .08, 3, key, length, touch + accent))

    # Assign all 127 velocities without turning the melody into a scale.
    # Match each missing step to a distinct nearby strike, in order of touch.
    order = sorted(range(len(notes)), key=lambda i: notes[i][-1])
    desired = np.array([notes[i][-1] for i in order])
    cost = np.full((len(notes)+1, 128), np.inf)
    cost[:, 0] = 0
    for i, value in enumerate(desired):
        cost[i+1, 1:] = np.minimum(cost[i, 1:], cost[i, :-1] + (np.arange(1, 128)-value)**2)
    velocity = [n[-1] for n in notes]
    target = 127
    for i in reversed(range(len(notes))):
        if target and cost[i+1, target] < cost[i, target]:
            velocity[order[i]] = target
            target -= 1
    assert set(velocity) == set(range(1, 128))
    events = []
    for (t, lane, key, length, _), v in zip(notes, velocity):
        events += [(ticks(t), lane, key, v), (ticks(t + length), lane, key, 0)]
    return sorted(events, key=lambda e: (e[0], e[3] != 0, e[1]))


def delta(n):
    data = [n & 127]
    while n >= 128:
        n >>= 7
        data.insert(0, (n & 127) | 128)
    return bytes(data)


def midi(events):
    track = bytearray(b'\0\xff\x51\x03' + round(60000000/BPM).to_bytes(3, 'big'))
    # One channel per hand/part: two players can overlap the same key.
    for lane in range(4):
        track.extend(bytes([0, 0xc0 | lane, 4]))  # GM Electric Piano 1
    last = 0
    for tick, lane, key, vel in events:
        track.extend(delta(tick - last) + bytes([(0x90 if vel else 0x80) | lane, key, vel]))
        last = tick
    track.extend(b'\0\xff\x2f\0')
    return struct.pack('>4sIHHH4sI', b'MThd', 6, 0, 1, PPQ, b'MTrk', len(track)) + track


def main():
    binary, dest = map(Path, sys.argv[1:])
    dest.mkdir(exist_ok=True, parents=True)
    events = score()
    seconds = 60 / (PPQ * BPM)
    commands = ''.join(f'{round(t*seconds*RATE/BLOCK)} {i} {n} {v}\n' for t,i,n,v in events)
    raw = subprocess.check_output([binary.resolve()], input=commands.encode())
    audio = np.frombuffer(raw, dtype=np.float32).reshape(-1, 6).astype(float)
    assert np.isfinite(audio).all() and abs(audio[-128:]).max() < 1e-6
    stage, stereo, light = np.split(audio, 3, axis=1)
    assert np.array_equal(stage[:, 0], stage[:, 1])
    # Reference every mix to the dry peak, before quantizing to 24-bit.
    audio *= .84 / np.max(abs(stage))
    assert np.max(abs(audio)) < 1 and np.max(abs(stage[:RATE//2])) > .0001
    for mix in (stereo, light):
        assert np.std(mix[:, 0] - mix[:, 1]) > .002
    assert np.std(stereo - light) > .002
    for name, channels in [('Stage', stage), ('Stereo', stereo), ('Light', light)]:
        path = dest / f'Night-Ferry-{name}.wav'
        with sf.SoundFile(path, 'w', RATE, 2, subtype='PCM_24') as f:
            f.title = 'Night Ferry - TINES ' + name
            f.write(channels)
        take, rate = sf.read(path)
        assert rate == RATE and abs(take - channels).max() < 2e-7
        print(name, round(len(take)/rate, 3), 's, peak', round(abs(take).max(), 4))
        for first, last in [(0, 4), (4, 8), (8, 12), (12, 16), (16, 20)]:
            a = round((1 + first*4)*60*rate/BPM)
            b = round((1 + last*4)*60*rate/BPM)
            print(f'  {a/rate:.1f}s: {10*np.log10(np.mean(take[a:b]**2)):.1f} dBFS RMS')
    (dest / 'Night-Ferry.mid').write_bytes(midi(events))
    print('Velocity 127 at', round(next(t for t,_,_,v in events if v == 127)*seconds, 2), 'seconds')


if __name__ == '__main__':
    main()
