"""Level-matched wear comparisons, from a local vocal and the packed voice."""
import math
from pathlib import Path
import sys

from anchor import vocal
from audition import BLOCK_SIZE, Deck, RATE, save
from perform import duration, sustain
from repeat_demo import TURNS


TAKES = [(0, 0, 0), (.9, 0, 0), (0, .9, 0), (0, 0, .9), (.55, .45, .65)]
NOTES = {60: 'Baby', 70: 'Crab', 65: 'Scribble', 66: 'Chirp', 68: 'Orbit', 64: 'Tear'}


def phrase(image, sample, note, vinyl=0, needle=0, preamp=0):
    # A fresh deck repeats the exact same sequence of hand pressures.
    d = Deck(image)
    d.m.set_sample(sample, rate=RATE)
    d.set(Start=1, Mark=.32*RATE/(RATE-1-.015*RATE), Clock=13, Feel=.35, Exit=1)
    if vinyl or needle or preamp:
        d.set(Vinyl=vinyl, Needle=needle, Preamp=preamp)
    audio = [0.]*(3*RATE)
    for start in (0, round(.375*RATE)):
        tap = d.hit(note)[0]
        duration(tap, .25*RATE)
        audio[start:start+len(tap)] = tap
    release = (.25*TURNS.get(note, .5) + 1 - .025)*RATE
    held = sustain(d, note+24, round(release/BLOCK_SIZE))[0]
    duration(held, 1.93*RATE)
    start = round(.75*RATE)
    audio[start:start+len(held)] = held
    return audio


def rms(samples):
    return math.sqrt(sum(x*x for x in samples)/len(samples))


def build(image, path, mark, destination, previous=None):
    destination.mkdir(exist_ok=True, parents=True)
    src = vocal(path, round(mark*RATE)-round(.32*RATE))
    for note, name in NOTES.items():
        takes = [phrase(image, src, note, *settings) for settings in TAKES]
        if previous:
            assert takes[0] == phrase(previous, src, note), ('changed bypass', name)
        levels = [rms(t) for t in takes]
        scale = min(.9*level/max(map(abs,t)) for level,t in zip(levels,takes))
        matched = [[x*scale/level for x in take] for level,take in zip(levels,takes)]
        for i, take in enumerate(matched):
            for other in matched[:i]:
                assert rms([x-y for x,y in zip(take,other)]) > .0005, (name, i)
        print(name, 'matched RMS', round(20*math.log10(scale), 2), 'dBFS')
        save(destination/(name+'.wav'), [x for take in matched for x in take])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    build(Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]),
          Path(sys.argv[5]) if len(sys.argv) > 5 else None)
