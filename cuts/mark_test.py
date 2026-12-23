"""Observe timing, gate and source position in CUTS ARM audio, not a model."""
import struct
import sys

from anchor import crossings
from audition import Deck, RATE
from perform import PERIOD, duration, sustain


NOTES = (60, 66, 70)
LEVEL = 24000


def probe(deck, hz, guard='after'):
    # A constant left side reveals the fader, right is signed distance in
    # frames from 320 ms. An attack with the fader shut doesn't count.
    mark = round(.32*hz)
    pcm = b''.join(struct.pack('<hh', LEVEL, i-mark) for i in range(hz))
    deck.m.set_sample(pcm, 2, hz, guard=guard)
    deck.set(Mark=.32, Fine=1000*(mark - .32*(hz-1-.015*hz))/hz)


def position(pair, index):
    left, right = pair
    assert left[index] > .005, ('gate closed', index, left[index])
    return LEVEL * right[index]/left[index]


def test(image):
    deck = Deck(image)
    m = deck.m
    assert [m.format_param(deck.ids['Start'], x) for x in (0, 1)] == ['Cue', 'Mark']
    assert m.format_param(deck.ids['Fine'], -3.5) == '-3.5 ms'
    probe(deck, RATE)
    deck.set(Clock=13, Start=1, Feel=.55)
    assert m.format_param(deck.ids['Mark'], .32) == '0.320 s'
    for note in NOTES:
        tap = deck.hit(note)
        held = sustain(deck, note, 175)
        duration(held[0], 3*PERIOD)
        assert tap[0][:1200] == held[0][:1200]
        assert abs(position(tap, 0)) < .02 and position(tap, 1) > .05
        if note == 70:
            # Crab winds back with the gate closed. Measure each first
            # opening directly; the previous sample has no position signal.
            left = held[0]
            openings = [i for i in range(1, 3*PERIOD) if left[i-1] == 0 < left[i]]
            assert len(openings) == 11, openings  # first tap at 0 + three + two rolls
            for i in (openings[3], openings[7]):
                assert 0 <= position(held, i) < 2, (note, i, position(held, i))
        else:
            repeat = [way for ms, way in crossings(held) if 210 < ms < 550]
            assert set(repeat) == {'+', '-'}, (note, repeat)
        deck.set(Exit=1)
        thru = sustain(deck, note+24, 175)
        duration(thru[0], 3*PERIOD + round(.68*RATE))
        assert thru[0][:3*PERIOD] == held[0][:3*PERIOD]
        assert abs(position(thru, 3*PERIOD+200) - 200) < 2
        deck.set(Exit=0)
        release = deck.hit(note+24)
        assert 0 < position(release, PERIOD+200) < 40
    print('Shared mark: frame 0 audible; held recrossings, Release and Drop OK')

    for hz in (22050, 44100, 48000):
        probe(deck, hz, 'before')
        for mode, speed, push, travel, rev in ((0, -1, .25, 1, 0), (0, 2, .75, -2, 1),
                                              (1, -2, .75, 0, 0), (1, 2, .25, 2, 1)):
            deck.set(**{'Sync M1': mode}, Clock=17, Speed=speed, Push=push,
                     Travel=travel, Space=1, Reverse=rev)
            for note in NOTES:
                pair = deck.hit(note)
                assert abs(position(pair, 0)) < .03, (hz, note, mode)
                assert position(pair, 1) * (-1 if rev else 1) > 0, (hz, note, mode)
        # Fine is in source time, even at non-native rates. B audition
        # ignores reverse, speed, space, passes and the short sync clock.
        deck.set(Passes=3)
        preview = deck.hit(59)
        duration(preview[0], RATE/5)
        assert abs(position(preview, 1000) - 1000*hz/RATE) < .05
        preview = sustain(deck, 59, 80, {'Fine': 25})
        duration(preview[0], 2*RATE/5)
        assert abs(position(preview, RATE//5+100) - (.025-.32*(.015+1/hz)+100/RATE)*hz) < 2
        deck.set(Passes=1)
    print('Mark at 22.05/44.1/48 kHz, Steps/Shape, Space, Push, Travel, reverse and live Fine OK')

    m.apply_defaults([deck.voice])
    probe(deck, RATE)
    for note in range(60, 84):
        if note in NOTES:
            continue
        deck.set(Start=0, Fine=0)
        before = deck.hit(note)
        deck.set(Start=1)
        assert before == deck.hit(note), note
    for guard in ('before', 'after'):
        m.set_sample(struct.pack('<2h', 16000, -16000), 1, 48000, guard=guard)
        for mark, fine in ((0, -100), (1, 100)):
            deck.set(Clock=29, Mark=mark, Fine=fine, Reverse=mark)
            for note in NOTES:
                sustain(deck, note+24, 8)
    print('Other 21 taps unchanged, guarded two-frame WAV at both limits OK')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    test(sys.argv[1])
