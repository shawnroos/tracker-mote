"""Check the hand against source positions and gates in the packed ARM voice."""
from array import array
import sys

from audition import BLOCK_SIZE, Deck, RATE
from mark_test import NOTES, TURNS, position, probe
from perform import PERIOD, duration, sustain


def pcm(samples):
    return array('h', (round(x*32767) for x in samples)).tobytes()


def test(image):
    deck = Deck(image)
    probe(deck, RATE)
    deck.set(Clock=13, Start=1, Exit=1)
    deck.m.set_tempo(480)
    for key in range(60, 108):
        fixed = deck.hit(key)
        assert fixed == deck.hit(key), ('default not fixed', key)
        deck.set(Feel=.35)
        a, b = deck.hit(key), deck.hit(key)
        deck.set(Feel=0)
        if key in (73, 97):
            assert a == b == fixed, ('Play / Slip', key)
            continue
        assert len(a[0]) == len(b[0]) == len(fixed[0]), key
        assert abs(position(a, 0)) < .02 and abs(position(b, 0)) < .02, key
        assert pcm(a[1]) != pcm(b[1]), ('identical takes', key)
        assert deck.hit(key) == fixed, ('bypass', key)
    preview = deck.hit(59)
    deck.set(Feel=1)
    assert deck.hit(59) == preview, 'preview must stay literal'
    print('Feel: 46 varied attacks on the mark, fixed bypass, Play, Slip and preview OK')

    # Four exactly equal periods. Compare the first and third, not just
    # neighbours: alternating between two strokes would pass that test.
    deck.m.set_tempo(120)
    deck.set(Repeat=0, Feel=.85)
    for note in NOTES:
        if note == 73:
            continue
        turn = round(TURNS.get(note, .5)*PERIOD)
        pair = sustain(deck, note, round((turn+3.5*PERIOD)/BLOCK_SIZE))
        duration(pair[0], 5*PERIOD)
        windows = []
        for start in range(turn, turn+4*PERIOD, PERIOD):
            closest = min(abs(position(pair, i)) for i in range(start, start+PERIOD)
                          if pair[0][i] > .01)
            assert closest < 12, ('missed mark', note, closest)
            windows.append(pair[1][start+64:start+PERIOD-64])
        for earlier, later in zip(windows, windows[2:]):
            assert max(abs(x-y) for x,y in zip(earlier, later)) > .0005, ('two-cycle repeat', note)
    print('Feel: all 23 scratches vary beyond A/B, four open recrossings and exact release timing OK')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    test(sys.argv[1])
