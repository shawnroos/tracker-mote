"""Behavior checks on the packed Cortex-M7 code, not a Python copy of the score."""
import struct
import sys
from fractions import Fraction

from audition import Deck, RATE, BLOCK_SIZE

DIVISIONS = '128 96 64 48 32 24 16 12 8 6 4 3 2 3/2 1 3/4 1/2 3/8 1/3 1/4 3/16 1/6 1/8 1/12 1/16 1/24 1/32 1/48 1/64'.split()


def runs(signal):
    # Count complete closures, not dips in stylus speed near a turnaround.
    return int(signal[0] != 0) + sum(a == 0 and b != 0 for a, b in zip(signal, signal[1:]))


def check_m1(deck):
    m, v = deck.m, deck.voice
    speed = deck.ids['Speed']
    assert deck.meta['macros'][0]['bipolar']
    assert m.format_param(deck.ids['Sync M1'], 0) == 'Steps'
    assert m.format_param(deck.ids['Sync M1'], 1) == 'Shape'
    deck.set(Clock=0)
    assert m.format_param(speed, 0) == '1.00x'
    m.set_tempo(120)
    deck.set(Clock=13, Speed=0)
    # M1's bipolar modifier adds ±half the four-octave control range.
    for amount, division in [(-100, '8'), (-80, '6'), (-50, '4'), (-30, '3'),
                             (0, '2'), (6, '2'), (20, '3/2'), (50, '1'),
                             (70, '3/4'), (100, '1/2')]:
        final = amount * .02
        m.notify_final([v], speed, final)
        assert m.format_param(speed, final).split()[0] == division
        a = deck.hit(61)[0]
        assert abs(sum(x != 0 for x in a) - float(Fraction(division))*RATE/8) < 3, amount
    for index, offset, expected in [(1, -2, '128'), (29, 2, '1/64'), (15, 1.6, '1/3')]:
        deck.set(Clock=index)
        assert m.format_param(speed, offset).split()[0] == expected
    # A new M1 value affects the next strike, not the remaining half of this one.
    deck.set(Clock=13, Speed=0)
    m.note_on(v, 61)
    m.note_off(v, 61)
    m.render(v)
    deck.set(Speed=2)
    blocks = 1
    while m.is_active(v):
        m.render(v)
        blocks += 1
        assert blocks <= 87
    assert blocks == 87 and len(deck.hit(61)[0]) == 22 * BLOCK_SIZE
    deck.set(**{'Sync M1': 1})
    assert m.format_param(speed, 2) == '4.00x'
    print('M1: Free, nine snapped divisions, limits, strike latch and Shape labels OK')


def check_sync(deck):
    m, v = deck.m, deck.voice
    # Longest setting at a high tempo; test sub-step lengths at musical tempo.
    for i, div in enumerate(DIVISIONS, 1):
        bpm = 960 if i < 9 else 103
        m.set_tempo(bpm)
        deck.set(Clock=i, Speed=0)
        audio = deck.hit(61)[0]
        target = RATE * 15 * float(Fraction(div)) / bpm
        assert target - 1 <= len(audio) <= target + BLOCK_SIZE, (div, len(audio), target)
        assert abs(sum(x != 0 for x in audio) - target) < 3, div
    check_m1(deck)
    deck.set(Clock=19)
    m.set_tempo(120)
    for key in range(24):
        deck.set(Speed=-2)
        slow = deck.hit(60 + key)[0]
        deck.set(Speed=2)
        fast = deck.hit(60 + key)[0]
        assert len(slow) == len(fast) == 15 * BLOCK_SIZE and slow != fast, key
    # Play half of two steps at 120, then halve the tempo. No phase reset.
    deck.set(Clock=13, Speed=0)
    m.note_on(v, 60)
    for _ in range(43):
        m.render(v)
    m.note_off(v, 60)  # release just before the turn: test a tap, not a sustain
    m.set_tempo(60)
    blocks = 0
    while m.is_active(v):
        m.render(v)
        blocks += 1
        assert blocks < 100
    assert blocks == 87, blocks
    deck.set(Clock=0, **{'Sync M1': 0})
    print('All 29 Tracker steps, 24 gestures at both speed extremes, mid-cut tempo change OK')


def check_space(deck, originals):
    # A positive ramp makes exact silence observable even during reversals.
    m, v = deck.m, deck.voice
    assert deck.meta['macros'][4]['bipolar']
    for key, centre in enumerate(originals):
        m.notify_final([v], deck.ids['Space'], 0.)
        tight = deck.hit(60 + key)[0]
        m.notify_final([v], deck.ids['Space'], 1.)
        sparse = deck.hit(60 + key)[0]
        assert len(tight) == len(centre) == len(sparse)
        if key == 13:  # uncut Play
            assert tuple(tight) == centre == tuple(sparse)
            continue
        audible = [sum(x > 0 for x in take) for take in (tight, centre, sparse)]
        assert audible[0] >= audible[1] > audible[2] > 0, (key, audible)
        assert audible[2] < .6 * audible[1], (key, audible)
        assert max(sparse) > .05, key
    deck.set(Space=.5)
    print('M5: all 23 scratches gain silence without length changes; Play stays identical')


def test(image):
    deck = Deck(image)
    m, v = deck.m, deck.voice
    h = m.header
    assert (h.code_name, h.type_id_play_tracker, h.default_voices, h.max_voices) == ('CUTS', 716, 1, 1)
    assert len(deck.meta['sample_slots']) == 1
    assert [s['name'] for s in deck.meta['flat']] == ['Deck', 'Hands', 'Time', 'Wear']
    for i, name in enumerate(['Speed', 'Travel', 'Mark', 'Push', 'Space', 'Clock']):
        macro = deck.meta['macros'][i]
        assert macro['name'] == name and macro['modifiers'] == [(deck.ids[name], 1)]
    for i, div in enumerate(DIVISIONS, 1):
        assert m.format_param(deck.ids['Clock'], i).split()[0] == div
    assert max(deck.hit(60)[0]) > .1  # original vowel with no file
    assert max(deck.hit(60, 40)[0]) < .3

    # A nonzero rising ramp makes position and fader observable independently.
    ramp = [5000 + i for i in range(22050)]
    pcm = struct.pack('<22050h', *ramp)
    m.set_sample(pcm, rate=22050, base_pitch=40)
    hits = []
    for k in range(24):
        a, b = deck.hit(60+k)
        assert a == b == deck.hit(36+k)[0], k
        assert max(a) > .09 and a[-1] == 0
        hits.append(tuple(a))
    assert len(set(hits)) == 24
    check_space(deck, hits)
    baby, forward, backward, _, tear, scribble, chirp, transform, one, two, crab, hydro = hits[:12]
    assert forward[200] < forward[4000] and backward[200] > backward[4000]
    assert baby[500] < baby[4200] and baby[7000] > baby[10500]
    assert max(chirp[1800:4800]) == 0 and chirp[500] > 0 and chirp[6200] > 0
    # At an open-fader halt only the motion attenuator dips. No 1 ms silent gaps.
    assert tear[10500] > .1 and min(tear[11380:11440]) < .02 and tear[12200] > .1
    assert sum(x == 0 for x in two[:18000]) > sum(x == 0 for x in one[:14500]) > 1400
    assert runs(transform) == 6 and runs(crab) == 4
    assert sum(x < .02 for x in hydro[100:-150]) > 20
    for t in (.125, .375, .625, .875):
        i = round(t * .275 * RATE)
        assert min(scribble[i-5:i+6]) < .01
    print('24 distinct one-shots, two-octave repeat, motion, fader windows, velocity OK')

    deck.set(Speed=1)
    fast = deck.hit(61)[0]
    assert abs(2*len(fast) - len(forward)) <= BLOCK_SIZE
    assert abs(fast[1000] - forward[2000]) < .001
    deck.set(Speed=0, Travel=1)
    long = deck.hit(61)[0]
    assert len(long) == len(forward) and abs(long[2000] - forward[4000]) < .001
    deck.set(Travel=0, Reverse=1)
    assert max(abs(a-b) for a, b in zip(deck.hit(61)[0], backward)) < .00001
    deck.set(Reverse=0, Mark=.3)
    assert deck.hit(61)[0][500] > forward[2000]
    deck.set(Mark=0, Push=.7)
    # A positive ramp goes quiet at the turnaround. Locate the dip rather
    # than assuming that a longer push is louder at an arbitrary frame.
    for signal, split in ((baby, .5), (deck.hit(60)[0], .7)):
        turn = min(range(4000, 9500), key=signal.__getitem__)
        assert abs(turn - .260 * RATE * split) < 5, (split, turn)
        assert signal[turn] < .01
    deck.set(Push=.5, Space=.9)
    assert sum(deck.hit(67)[0]) < sum(transform) * .5
    deck.set(Space=.5, Clock=13, Passes=3, Fade=.5)
    m.set_tempo(100)
    repeat = deck.hit(61)[0]
    period = round(.3 * RATE)
    assert 3*period <= len(repeat) < 3*period + BLOCK_SIZE
    assert abs(repeat[period+900]*2 - repeat[900]) < .001
    assert abs(repeat[period*2+900]*4 - repeat[900]) < .001
    deck.set(Clock=0, Passes=1)
    assert runs(hits[22]) == 2 and runs(hits[19]) == 3
    assert RATE <= len(hits[13]) < RATE + BLOCK_SIZE
    print('Speed vs travel, cue, reverse, push, space, sync, repeats and variations OK')

    check_sync(deck)
    m.note_on(v, 60)
    m.render(v)
    m.note_on(v, 61, 110)
    m.render(v)
    m.note_off(v, 61)
    after = m.render(v)[0]
    assert list(after) == list(forward[BLOCK_SIZE:2*BLOCK_SIZE]), 'old pad re-fired on release'
    m.note_off(v, 60)
    m.set_sample(None)
    assert not any(m.render(v)[0]) and not m.is_active(v)
    for guard in ('before', 'after'):
        m.set_sample(struct.pack('<4h', 18000, -12000, 8000, -6000), 2, 48000, guard=guard)
        deck.set(Travel=3, Speed=2, Mark=1, Reverse=1)
        a, b = deck.hit(60)
        assert max(a) > .1 and min(b) < -.1 and max(b) <= 0
    m.note_on(v, 60)
    m.audio('voice_reset', [v])
    assert not m.is_active(v) and not any(m.render(v)[0])
    assert not m.violations and not m.forbidden_calls, (m.violations, m.forbidden_calls)
    print('Retrigger, unload, stereo 2-frame guards, reset and audio API checks OK')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O; assertions required')
    test(sys.argv[1])
