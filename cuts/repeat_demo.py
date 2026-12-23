"""Compare independent hold clocks on each key with a single shared mark."""
import sys
from pathlib import Path

from anchor import vocal
from audition import BLOCK_SIZE, Deck, RATE, drums, save
from expressions import MOVES, filename
from perform import duration


# Time of the first turn at centre Push, as a fraction of the gesture.
TURNS = {60: .275, 65: .375, 66: .41, 70: .8, 77: 2.5/6, 78: 2/3}
EIGHTH, SIXTEENTH, THIRTY_SECOND = 14, 16, 18


def hold(deck, note, repeat, sweep=False, through=False):
    # Same entrance + one second of loops + same ending. Move the control
    # just before a boundary to avoid relying on sub-block event timing.
    start = .25*TURNS.get(note, .5)
    def before(seconds):
        return round((start + seconds - .025)*RATE/BLOCK_SIZE)
    edits = {before(.5): SIXTEENTH, before(.75): THIRTY_SECOND} if sweep else {}
    deck.set(Clock=13, Speed=0, Repeat=repeat, Feel=.75, Exit=1)
    m, v = deck.m, deck.voice
    key = note+24 if through else note
    m.note_on(v, key, 110)
    audio = []
    for block in range(2*RATE//BLOCK_SIZE):
        if block in edits:
            deck.set(Repeat=edits[block])
        if block == before(1):
            m.note_off(v, key)
        if not m.is_active(v):
            break
        audio.extend(m.render(v)[0])
    assert not m.is_active(v) and not m.violations and not m.forbidden_calls
    duration(audio, RATE*(1.93 if through else 1.25))
    return audio


def build(image, path, attack, folder):
    folder.mkdir(parents=True, exist_ok=True)
    deck = Deck(image)
    deck.m.set_sample(vocal(path, round(attack*RATE)-round(.32*RATE)), rate=RATE)
    deck.set(Start=1, Mark=.32*RATE/(RATE-1-.015*RATE))
    beat = drums(RATE//2)[:4*RATE]
    for i in range(len(MOVES)):
        note = 60+i
        track = [0.] * (8*RATE) + [.48*x for x in beat]
        def place(at, sound):
            first = round(at*RATE)
            assert first+len(sound) <= len(track)
            for j, sample in enumerate(sound, first):
                track[j] += sample
        deck.set(Clock=0, Speed=0, Travel=0, Space=.5, Push=.5, Passes=1)
        place(0, deck.hit(note)[0])
        deck.set(Speed=-.4 if note == 73 else -.78)
        place(1, deck.hit(note)[0])
        a = hold(deck, note, EIGHTH)
        b = hold(deck, note, SIXTEENTH)
        c = hold(deck, note, EIGHTH, sweep=True)
        assert a != b and a != c and b != c
        for at, sound in [(2,a), (4,b), (6,c)]:
            place(at, sound)
        # Last two bars: accents on the lower pad and a held upper exit.
        deck.set(Clock=13)
        place(8, deck.hit(note, 120)[0])
        deck.set(Travel=-.46, Space=.74, Push=.68)
        place(8.375, deck.hit(note, 86)[0])
        deck.set(Travel=.26, Space=.48, Push=.33, Passes=3, Fade=.28)
        place(9, deck.hit(note, 117)[0])
        deck.set(Travel=0, Space=.5, Push=.5, Passes=1)
        place(10, hold(deck, note, EIGHTH, sweep=True, through=True))
        save(folder/filename(i), track)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('repeat_demo.py CUTS.psyn vocal.wav attack_seconds folder')
    build(Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]))
