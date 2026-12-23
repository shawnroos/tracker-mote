"""Render the packed image against the same beat before/after mark alignment."""
from pathlib import Path
import struct
import sys

from anchor import FIGURES, crossings, vocal
from audition import Deck, RATE, drums, save
from perform import sustain


def build(image, path, attack):
    first = round((attack - .32) * RATE)
    anchor = round(attack * RATE) - first
    source = vocal(path, first)
    probe = b''.join(struct.pack('<hh', 24000, i-anchor) for i in range(RATE))
    deck = Deck(image)
    # Keep the hand fixed so the comparison isolates the starting position.
    deck.set(Clock=13, Feel=0, Repeat=0)
    beat = RATE // 2
    bar = 4*beat
    dry = [0.] * (8*bar)
    backing = drums(beat)[:bar] * 8
    takes = {}
    selected = [row for row in FIGURES if row[1] in (60, 66, 70)]
    for index, (name, note, lead) in enumerate(selected):
        for mode in (0, 1):
            # A: the hand-tuned B cues from anchor.wav. B: the identical
            # mark for all three cuts, selected with coarse + fine controls.
            last = RATE - 1 - .015*RATE
            if mode:
                deck.set(Start=1, Mark=.32, Fine=1000*(anchor - .32*last)/RATE)
            else:
                deck.set(Start=0, Mark=(round((attack-lead)*RATE) - first)/last, Fine=0)
            deck.m.set_sample(probe, 2, RATE)
            trace = sustain(deck, note, 175)
            flat, ramp = trace
            if mode:
                assert flat[0] > .01 and abs(24000*ramp[0]/flat[0]) < .02
                assert ramp[1] > 0
                print(f'{name}: mark at frame 0, first 3 positions (frames from attack):',
                      [round(24000*ramp[i]/flat[i], 3) for i in range(3)])
            else:
                print(f'{name}: old first open crossing {crossings(trace)[0][0]} ms')
            deck.m.set_sample(source, rate=RATE)
            tap = deck.hit(note)[0]
            hold = sustain(deck, note, 175)[0]
            assert len(tap) < beat and len(hold) < 2*beat
            if mode:
                # The source itself may cross zero at the mark. The ramp above
                # proves the timing and the open gate independently of the WAV.
                assert tap[:100] == hold[:100]
                takes[note] = (tap, hold)
            offset = (2*index + mode)*bar
            for step, hit in ((0, tap), (4, tap), (6, tap), (8, hold)):
                place(dry, offset + round(step*beat/4), hit)

    for step, note, hold in [(0,60,0), (3,66,0), (6,70,0), (8,60,1),
                             (16,70,0), (20,66,0), (22,60,0), (24,66,1), (30,70,0)]:
        place(dry, 6*bar + round(step*beat/4), takes[note][hold])
    save(image.with_name('mark-dry.wav'), dry)
    save(image.with_name('mark-beat.wav'), [.86*x + .72*y for x,y in zip(dry, backing)])


def place(track, i, sound):
    # A new hit steals any block padding. No shifting to a detected onset.
    length = min(len(sound), len(track)-i)
    assert length > 0 and not any(sound[length:])
    track[i:i+length] = sound[:length]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('beat.py CUTS.psyn vocal.wav attack_seconds')
    build(Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]))
