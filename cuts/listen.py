"""Local-only audition. Supply your own three 16-bit PCM WAVs, never bundle them."""
from array import array
import sys
import wave
from pathlib import Path

from audition import Deck, RATE, save
from perform import sustain


def excerpt(path):
    # Find an attack followed by enough sound for the gesture and the exit.
    # Compare 10 ms energy windows; use only the first 30 seconds.
    with wave.open(str(path), 'rb') as src:
        channels, width, hz = src.getparams()[:3]
        if width != 2 or channels not in (1, 2):
            raise ValueError('Use a mono or stereo 16-bit PCM WAV')
        sound = array('h', src.readframes(hz * 30))
    if sys.byteorder != 'little':
        sound.byteswap()
    if channels == 2:
        sound = array('h', ((l+r)//2 for l, r in zip(sound[::2], sound[1::2])))
    hop = hz // 100
    energy = [sum(x*x for x in sound[i:i+hop]) for i in range(0, len(sound), hop)]
    if len(energy) < 72 or not max(energy):
        raise ValueError('Need at least 720 ms of non-silent material')

    def score(i):
        onset = sum(energy[i:i+4]) - sum(energy[max(0, i-4):i])
        body = sum(energy[i:i+20])
        tail = sum(energy[i+20:i+70])
        return max(0, onset) + .6*body + .12*tail

    first = max(range(len(energy)-71), key=score) * hop
    clip = sound[first:first+round(.70*hz)]
    scale = 27500 / max(map(abs, clip))
    fade = hz // 50
    pcm = array('h', (round(x * scale * min(1, (len(clip)-i-1)/fade)) for i, x in enumerate(clip)))
    if sys.byteorder != 'little':
        pcm.byteswap()
    print(path.name, f'cue {first/hz:.3f}s, {hz} Hz')
    return pcm.tobytes(), hz


def place(reel, take, seconds):
    frames = round(RATE * seconds)
    assert len(take) <= frames and max(map(abs, take)) > .001
    reel.extend(take)
    reel.extend([0.] * (frames-len(take)))


def listen(image, paths):
    deck = Deck(image)
    deck.m.set_tempo(120)
    # The same phrase, timing and dynamics for each source. All sound,
    # including the initial clean reference, passes through the ARM reader.
    reel, bank = [], []
    for index, (path, notes) in enumerate(zip(paths, ((64, 70), (67, 79), (80, 82)))):
        pcm, hz = excerpt(path)
        deck.m.set_sample(pcm, rate=hz)
        deck.m.apply_defaults([deck.voice])
        place(reel, deck.hit(73)[0], 1.)
        deck.set(Clock=13, Repeat=0, Feel=.55, Exit=1)
        for note in notes:
            place(reel, deck.hit(note)[0], .5)
            place(reel, sustain(deck, note, 175)[0], 1.)
            place(reel, sustain(deck, note+24, 175)[0], 1.5)
        # Same MIDI order as the pad layout, eight keys per source.
        for note in range(60 + 8*index, 68 + 8*index):
            place(bank, sustain(deck, note+24, 175)[0], 1.5)
    save(image.with_name('stems.wav'), reel)
    save(image.with_name('all-cuts.wav'), bank)


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('listen.py CUTS.psyn vocal.wav drums.wav melody.wav')
    image, *sources = map(Path, sys.argv[1:])
    listen(image, sources)
