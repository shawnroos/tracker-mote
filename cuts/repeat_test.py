"""Measure inserted cycles and the resume point from rendered ARM audio."""
from fractions import Fraction
import math
import struct
import sys

from audition import BLOCK_SIZE, Deck, RATE
from perform import PERIOD, duration, sustain
from verify import DIVISIONS


FOLLOW, FREE, QUARTER, EIGHTH, SIXTEENTH, THIRTY_SECOND, AUTO = 0, 1, 12, 14, 16, 18, 31


def check_auto(image):
    deck = Deck(image)
    m = deck.m
    repeat = deck.ids['Repeat']
    assert m.patch_values[repeat] == AUTO, m.patch_values[repeat]
    assert m.format_param(repeat, AUTO) == 'Auto'

    # Independent pad list from the listening pass. A three-step main
    # clock is different from every fixed Auto rate, including Baby.
    choices = {
        SIXTEENTH: (61, 62, 75),
        EIGHTH: (60, 63, 65, 66, 70, 71, 79, 82, 83),
        QUARTER: (64, 67, 68, 69, 72, 74, 76, 77, 78, 80, 81),
        FOLLOW: (73,),
    }
    assert sorted(n for group in choices.values() for n in group) == list(range(60, 84))
    # Keep two identical hand sequences so only Repeat differs.
    manual = Deck(image)
    ramp = struct.pack('<8820h', *range(8000, 16820))
    for d in (deck, manual):
        d.m.set_tempo(480)
        d.m.set_sample(ramp, rate=RATE)
        d.set(Clock=12, Mark=.4, Feel=.75, Exit=1)
    for mode in (0, 1):
        deck.set(Start=mode)
        manual.set(Start=mode)
        for division, notes in choices.items():
            for note in notes:
                for key in (note, note+24):
                    # Lift after the latest turn. Compare the complete
                    # output, including any upper-key playback tail.
                    tap = deck.hit(key)
                    held = sustain(deck, key, 28)
                    manual.set(Repeat=FOLLOW)
                    assert manual.hit(key) == tap, (mode, key, 'tap')
                    manual.set(Repeat=division)
                    assert sustain(manual, key, 28) == held, (mode, key, division)
                    assert len(held[0]) > len(tap[0]), (mode, key, 'no loop')
    print('Auto: 48 pads in Cue and Mark match the chosen rates; taps unchanged')


def test(image):
    deck = Deck(image)
    m, voice = deck.m, deck.voice
    repeat = deck.ids['Repeat']
    assert repeat == 15  # appended; all existing parameter IDs stay stable
    assert [m.format_param(repeat, i) for i in range(2)] == ['Follow', 'Free']
    deck.set(Clock=13)
    reference = sustain(deck, 60, 175)
    deck.set(Repeat=FOLLOW)
    assert reference == sustain(deck, 60, 175)
    # The entry lasts one step. Release just inside the middle. Short
    # divisions may already have wrapped several times in this audio block.
    m.set_tempo(960)
    step = RATE * 15 / 960
    for index, label in enumerate(DIVISIONS, 2):
        assert m.format_param(repeat, index).split()[0] == label
        deck.set(Repeat=index)
        loop = step * float(Fraction(label))
        count = math.ceil((6*BLOCK_SIZE-step)/loop)
        held = sustain(deck, 60, 6)[0]
        duration(held, 2*step + count*loop)
    print('Repeat: Follow, Free and all 29 independent divisions OK')

    m.set_tempo(120)
    deck.set(Repeat=SIXTEENTH, Clock=11, Speed=1)  # M1 makes main 2 steps
    tap = deck.hit(60)[0]
    duration(tap, PERIOD)
    held = sustain(deck, 60, 112)[0]  # lift 325 ms in, during second loop
    duration(held, 2*PERIOD)
    assert held[:5400] == tap[:5400]
    assert max(abs(held[PERIOD+i]-tap[i]) for i in range(5800, 10950)) < .005
    deck.set(Repeat=FREE)
    duration(sustain(deck, 60, 58)[0], PERIOD + .13*RATE)  # Baby at 2x
    deck.set(Clock=0, Speed=0, Repeat=SIXTEENTH)
    duration(sustain(deck, 60, 58)[0], (.26+.125)*RATE)

    # Switch at 203 ms during an eighth. Finish it, play one sixteenth
    # then one thirty-second. Release at 522 ms, resume the 125 ms pull.
    deck.set(Clock=13, Repeat=EIGHTH)
    m.note_on(voice, 60, 110)
    result = []
    for block in range(250):
        if block == 70:
            m.notify_final([voice], repeat, SIXTEENTH)
        if block == 145:
            m.notify_final([voice], repeat, THIRTY_SECOND)
        if block == 180:
            m.note_off(voice, 60)
        if not m.is_active(voice):
            break
        result.extend(m.render(voice)[0])
    duration(result, .6875*RATE)
    assert result[:round(.375*RATE)] == reference[0][:round(.375*RATE)]
    assert not m.violations and not m.forbidden_calls
    print('Repeat: M1 independence, original entry and ending, live 1/8 → 1/16 → 1/32 OK')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    check_auto(sys.argv[1])
    test(sys.argv[1])
