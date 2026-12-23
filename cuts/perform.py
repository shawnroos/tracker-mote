"""Check the full performance bank and render the three original comparisons."""
from pathlib import Path
import math
import struct
import sys
import wave

from audition import BLOCK_SIZE, Deck, RATE, save

NOTES = (60, 66, 69)
PERIOD = RATE // 4  # two steps at 120 BPM


def sustain(deck, note, blocks, edit=None):
    m, v = deck.m, deck.voice
    m.note_on(v, note, 110)
    left, right = [], []
    for block in range(1500):
        if block == blocks:
            m.note_off(v, note)
        if edit and block == 30:
            deck.set(**edit)
        if not m.is_active(v):
            assert block > blocks, ('stopped before release', note, block)
            break
        a, b = m.render(v)
        left.extend(a)
        right.extend(b)
    else:
        raise RuntimeError('held scratch did not release')
    assert all(-1 <= x <= 1 for side in (left, right) for x in side)
    assert not m.violations and not m.forbidden_calls, (m.violations, m.forbidden_calls)
    return left, right


def duration(signal, frames):
    assert frames - 1 <= len(signal) < frames + BLOCK_SIZE + 1, (len(signal), frames)


def check_bank(deck):
    m, v = deck.m, deck.voice
    m.apply_defaults([v])
    m.set_tempo(120)
    # Non-zero asymmetric stereo ramp: silent returns, gain, direction and
    # a spurious retrigger are all visible without listening to a test tone.
    src = b''.join(struct.pack('<hh', 9000+i, -19000+i) for i in range(11025))
    m.set_sample(src, 2, 22050)
    deck.set(Clock=13, Repeat=0, Exit=1)
    middles = set()
    for note in range(60, 84):
        tap = deck.hit(note)[0]
        assert sustain(deck, note, 4)[0] == tap, note
        held, right = sustain(deck, note, 175)
        duration(held, 3*PERIOD)
        assert held[:2000] == tap[:2000], note
        # Every cut must have an audible, characteristic middle, rather
        # than silence held open by isActive or a full retrigger of the tap.
        body = held[PERIOD:2*PERIOD]
        assert max(body) > .1 and min(right[PERIOD:2*PERIOD]) < -.1, note
        assert body != tap[:PERIOD], note
        middles.add(tuple(body))
        # Beyond the latest splice (2/3), we should hear the original
        # ending, not a fresh attack. The silent tail is block padding.
        assert max(abs(a-b) for a, b in zip(held[2*PERIOD+8000:3*PERIOD],
                                           tap[8000:PERIOD])) < .003, note
        if note in (61, 62, 70, 71, 75):
            turn = (PERIOD+1)//2
            exposed = held[turn+64:turn+PERIOD//2-64]
            reset = held[turn+PERIOD//2+64:turn+PERIOD-64]
            assert max(exposed) > .1 and not any(reset), note
            if note in (61, 62):
                assert (exposed[1200] < exposed[3600]) == (note == 61), note
        if note in (61, 62, 63, 70, 71, 74, 75, 79, 82, 83):
            deck.set(Space=.95)
            sparse = sustain(deck, note, 175)[0][PERIOD:2*PERIOD]
            assert sparse.count(0.) > body.count(0.) + PERIOD//10, note
            deck.set(Space=.5)
        thru, _ = sustain(deck, note+24, 175)
        duration(thru, 5*PERIOD)
        if note != 73:  # upper Play uses a travel-limited slip before runout
            assert thru[:3*PERIOD] == held[:3*PERIOD], note
        assert thru[3*PERIOD+200] < thru[3*PERIOD+2000], note
        # Reverse a short, gated hit and check Release and Transient across
        # every upper pad. A smooth ramp has no new transient.
        deck.set(Clock=17, Reverse=1, Exit=0, Feel=.8, Space=.83)
        release = sustain(deck, note+24, 29)[0]
        assert len(release) >= 2*RATE/16, note
        deck.set(Exit=2)
        transient = deck.hit(note+24)[0]
        duration(transient, 2*PERIOD + RATE/16)
        deck.set(Clock=13, Reverse=0, Exit=1, Feel=0, Space=.5)
    assert len(middles) == 24
    # Only 84–107 play through. Other octaves retain the original stop keys.
    assert deck.hit(36)[0] == deck.hit(108)[0] == deck.hit(60)[0]
    print('24 distinct held middles; 48 stop/play pads, release, drop, transient and reverse OK')


def check(deck):
    m, v = deck.m, deck.voice
    m.apply_defaults([v])
    assert [m.format_param(deck.ids['Exit'], n) for n in range(3)] == ['Release', 'Drop', 'Transient']
    # Positive mono ramp: position stays observable throughout every open gate.
    source = struct.pack('<22050h', *range(5000, 27050))
    m.set_sample(source, rate=22050)
    deck.set(Clock=13, Repeat=0)
    for note in NOTES:
        tap = deck.hit(note)[0]
        assert sustain(deck, note, 8)[0] == tap
        # Two sustained cycles inserted between the entry and the tail.
        hold = sustain(deck, note, 175)[0]
        duration(hold, 3 * PERIOD)
        assert hold[:5500] == tap[:5500]
        assert hold[PERIOD:2*PERIOD] != tap[:PERIOD]
        assert max(abs(hold[2*PERIOD+i] - tap[i]) for i in range(6000, 10990)) < .002
        assert sustain(deck, note, 175)[0] == hold
        altered = sustain(deck, note, 175, {'Feel': 1})[0]
        assert len(altered) == len(hold) and altered[PERIOD:2*PERIOD] != hold[PERIOD:2*PERIOD]
        deck.set(Feel=0)
        # One extra beat of runout cannot be mistaken for a copied attack.
        deck.set(Exit=1)
        thru = sustain(deck, note+24, 175)[0]
        duration(thru, 3*PERIOD + RATE)
        assert thru[:3*PERIOD] == hold[:3*PERIOD]
        assert thru[3*PERIOD+1000] < thru[3*PERIOD+5000]
        deck.set(Exit=0)
        release = deck.hit(note+24)[0]
        drop = sustain(deck, note+24, 0, {'Exit': 1})[0]  # Exit is latched at strike
        assert release == drop
        direct = deck.hit(note+24)[0]
        assert 0 < release[PERIOD+80] < direct[PERIOD+80] * .2
        assert release[PERIOD+1000] < direct[PERIOD+1000]
        deck.set(Exit=2)
        assert deck.hit(note+24)[0] == direct  # no new attack -> Cue
        deck.set(Exit=0)
    print('Tap identity, original entry and pull, two held cycles, Feel, all three play-through keys OK')

    # M2 changes on the next turn. A different note must steal even a held move.
    a = sustain(deck, 60, 100)[0]
    b = sustain(deck, 60, 100, {'Travel': 1})[0]
    assert a[:5500] == b[:5500] and a[6000:10000] != b[6000:10000]
    deck.set(Travel=0)
    # Two half-strokes at the original two steps surround a one-step middle.
    shorter = sustain(deck, 60, 60, {'Speed': 1})[0]
    duration(shorter, 1.5 * PERIOD)
    deck.set(Speed=0)
    m.note_on(v, 84, 110)
    for _ in range(115):
        m.render(v)
    m.note_on(v, 61, 110)
    m.note_off(v, 84)
    m.note_off(v, 61)
    for _ in range(87):
        m.render(v)
    assert not m.is_active(v)
    # Stereo, attack on the right only. A new scan must not use a previous file.
    stereo = b''.join(struct.pack('<hh', 0, 15000 if i >= 4410 else 0) for i in range(11025))
    for guard in ('before', 'after'):
        m.set_sample(stereo, 2, 22050, guard=guard)
        deck.set(Exit=2)
        left, right = deck.hit(84)
        assert not any(left) and right[PERIOD+160] > .2
        duration(right, PERIOD + round(.30*RATE))
        deck.set(Exit=1)
        assert deck.hit(84)[1][PERIOD+160] == 0
    m.note_on(v, 84)
    m.note_off(v, 84)
    for _ in range(90):
        m.render(v)
    assert m.is_active(v)
    m.set_sample(None)
    assert not any(m.render(v)[0]) and not m.is_active(v)
    # Minimum time division: a held middle may wrap inside one audio block.
    deck.set(Clock=29, Exit=2)
    m.set_sample(struct.pack('<2h', 18000, -17000), 1, 48000)
    for note in range(60, 84):
        sustain(deck, note + 24, 10)
    m.note_on(v, 69)
    m.render(v)
    m.audio('voice_reset', [v])
    assert not m.is_active(v) and not m.violations and not m.forbidden_calls
    print('Live travel, stealing, right-channel transient, short WAV, 1/64 step, unload and reset OK')


def demo(deck, folder):
    m, v = deck.m, deck.voice
    m.apply_defaults([v])
    m.set_sample(None)
    deck.set(Clock=13, Repeat=0, Feel=.65)
    reel = []
    for note in NOTES:
        for key, blocks, slot in [(note, 0, .5), (note, 175, 1.), (note+24, 175, 1.5)]:
            take = sustain(deck, key, blocks)[0]
            assert len(take) < int(slot*RATE)
            reel.extend(take + [0.] * (int(slot*RATE) - len(take)))
    save(folder / 'hold.wav', reel)

    # A two-syllable sample: short vowel followed by an accented second onset.
    with wave.open(str(folder / 'vowel.wav'), 'rb') as w:
        n = w.getnframes()
        vowel = struct.unpack(f'<{n}h', w.readframes(n))
    phrase = [int(vowel[i] * min(1, (3200-i)/230)) for i in range(3200)] + [0]*1210
    phrase.extend(int(.7*vowel[int(i*1.3)] + 7000*math.sin(i*.06)*math.exp(-i/700))
                  for i in range(int(n/1.3)))
    m.set_sample(struct.pack(f'<{len(phrase)}h', *phrase), rate=22050)
    reel = []
    for exit_mode in range(3):
        deck.set(Exit=exit_mode)
        take = sustain(deck, 90, 80)[0]
        assert len(take) < int(1.5*RATE)
        reel.extend(take + [0.] * (int(1.5*RATE) - len(take)))
    save(folder / 'exits.wav', reel)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    image = Path(sys.argv[1])
    instrument = Deck(image)
    demo(instrument, image.parent)
    check(instrument)
    check_bank(instrument)
