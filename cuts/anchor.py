"""Cue-only A/B on one vocal. Times are seconds in a local 44.1 kHz stem."""
from array import array
from math import sqrt
from pathlib import Path
import struct
import sys
import wave

from audition import Deck, RATE, save
from perform import PERIOD, sustain

# Place the attack in a fast, audible part of the held motion. Both the tap
# and the repeating figure have to reach it. No change to Travel or Space.
FIGURES = (('Baby', 60, .075), ('Chirp', 66, .034),
           ('Tear', 64, .065), ('Crab', 70, .113))


def vocal(path, start):
    if start < 0:
        raise ValueError('Not enough lead-in before the attack for this comparison')
    with wave.open(str(path), 'rb') as src:
        channels, width, hz = src.getparams()[:3]
        if hz != RATE or width != 2 or channels not in (1, 2):
            raise ValueError('Expected mono or stereo 16-bit 44100 Hz PCM')
        src.setpos(start)
        data = array('h', src.readframes(RATE))
    if sys.byteorder != 'little':
        data.byteswap()
    if channels == 2:
        data = [(l+r)//2 for l, r in zip(data[::2], data[1::2])]
    if len(data) != RATE or not any(data):
        raise ValueError('Need a non-silent second around the attack')
    gain = 27500 / max(map(abs, data))
    return struct.pack(f'<{RATE}h', *(round(x*gain) for x in data))


def crossings(probe):
    # Left is constant; right passes through zero exactly at the attack.
    # Look only at sign changes with the gate open on both sides.
    flat, ramp = probe
    events = []
    for i in range(1, len(flat)):
        if min(flat[i-1], flat[i]) <= .05:
            continue
        if ramp[i-1] < 0 <= ramp[i] or ramp[i-1] >= 0 > ramp[i]:
            events.append((round(1000*i/RATE, 1), '+' if ramp[i] >= 0 else '-'))
    return events


def build(image, path, attack, original):
    start = round((attack - .32)*RATE)
    anchor = round(attack*RATE) - start
    source = vocal(path, start)
    probe = b''.join(struct.pack('<hh', 24000, i-anchor) for i in range(RATE))
    deck = Deck(image)
    deck.m.set_sample(source, rate=RATE)
    dry = deck.hit(73)[0][:RATE]
    deck.set(Clock=13, Repeat=0, Feel=.55)
    reel = list(dry)
    print(f'Clean first second: {start/RATE:.3f}s onward; attack {anchor/RATE:.3f}s in')
    for name, note, lead in FIGURES:
        pair = []
        for version, cue in [('A', original), ('B', attack-lead)]:
            # M3's endpoint reserves the final 15 ms. No per-take clipping,
            # trimming, gain matching, playback tail or sample substitution.
            frame = round(cue*RATE) - start
            assert 0 <= frame and frame + round(.2*RATE) < RATE
            deck.set(Mark=frame / (RATE - 1 - .015*RATE))
            deck.m.set_sample(source, rate=RATE)
            audio = sustain(deck, note, 175)[0]
            deck.m.set_sample(probe, 2, RATE)
            trace = sustain(deck, note, 175)
            assert 3*PERIOD <= len(audio) == len(trace[0]) < 3*PERIOD+128
            events = crossings(trace)
            assert bool(events) == (version == 'B'), (name, version, events)
            assert version == 'A' or any(125 < t < 625 for t, _ in events), name
            rms = sqrt(sum(v*v for v in audio)/len(audio))
            assert rms > .001
            print(f'{name} {version} cue {cue:.3f}s RMS {rms:.3f} open crossings (ms): {events}')
            pair.extend(audio + [0.]*(RATE-len(audio)))
        reel.extend(pair*2)
    assert len(reel) == (1 + 4*len(FIGURES))*RATE
    save(image.with_name('anchor.wav'), reel)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('anchor.py CUTS.psyn vocal.wav attack_seconds original_cue_seconds')
    build(Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]))
