"""One twelve-second performance per key, rendered from the packed CUTS image."""
import math
from pathlib import Path
import sys

from anchor import vocal
from audition import Deck, RATE, drums, save
from emu.abi import BLOCK_SIZE
from perform import duration, sustain

# Name, cue offset from attack (ms), listening cue. Mark gestures take the
# exact attack. For short strokes keep the needle inside the voiced sound.
MOVES = [
    ('Baby', 0, 'A push and a pull. The hold rubs a smaller part of the vowel.'),
    ('Forward', -5, 'A single push. The return stays silent.'),
    ('Backward', -6, 'A pull that runs back into the consonant.'),
    ('Stab', -4, 'A sharp attack that doubles up on the hold.'),
    ('Tear 1+2', -12, 'One push, then a hitch halfway through the pull.'),
    ('Scribble', 9, 'Four tiny rubs on the same patch of sound.'),
    ('Chirp', 0, 'The fader hides the turn. The hold doubles the chirp.'),
    ('Transform', -9, 'Six separate bursts across a push and pull.'),
    ('1-click Orbit', -8, 'One gap on each stroke. Listen for four sounds.'),
    ('2-click Orbit', -6, 'Two gaps on each stroke split the word into six.'),
    ('Crab', 0, 'Four finger taps that bunch up towards the end.'),
    ('Hydroplane', -6, 'Ten little catches on one push, then seven per loop.'),
    ('Drag', -14, 'A slow, wide rub. The pull reaches deeper than Baby.'),
    ('Play', 0, 'The whole word. Compare two speed curves at 2s, then forward and reverse at 4s. The upper key is Slip.'),
    ('Backspin', -10, 'A long reverse sweep that loses speed.'),
    ('Chop', -3, 'A steady push with a hard cutoff.'),
    ('Tear 2+1', -11, 'The hitch moves to the push. One smooth pull follows.'),
    ('Drill', 12, 'Six fast rubs with the far turns cut out.'),
    ('Chirp Flare', -3, 'A quick chirp opens into a one-click orbit.'),
    ('3-3-2', -2, 'Three accents spaced three, three and two ticks apart.'),
    ('Late Orbit', -7, 'The click falls late in each stroke.'),
    ('Tear Flare', -7, 'Each half of the split stroke gets its own click.'),
    ('Twiddle', -2, 'Two finger taps become two pairs on the hold.'),
    ('Brake', -6, 'A forward push winds down to a stop.'),
]


def filename(index):
    return f'{index+1:02}-{MOVES[index][0].replace(" ", "-").replace("+", "-")}.wav'


def render(deck, note, beat):
    play = note == 73
    offset = MOVES[note-60][1]
    deck.set(Start=int(note in (60, 66, 70)), Mark=(.32+offset/1000)*RATE/(RATE-1-.015*RATE))
    # Keep the loudness relationship between hits. Only the last two bars
    # have accompaniment; there are no external effects on the deck.
    audio = [0.] * (8*RATE) + [.49*x for x in beat]
    last = 0
    levels = []

    def strike(at, *, key=note, velocity=110, hold=0, **changes):
        nonlocal last
        settings = dict(Clock=0, Repeat=0, Speed=0, Travel=0, Push=.5, Space=.5, Feel=0,
                        Reverse=0, Passes=1, Fade=.32, Exit=1)
        settings['Sync M1'] = 0
        deck.set(**(settings | changes))
        if hold:
            blocks = round(hold*RATE/BLOCK_SIZE)
            take = sustain(deck, key, blocks)[0]
        else:
            take = deck.hit(key, velocity)[0]
        if key == note and hold:
            duration(take, round(1.5*RATE))
        if key == note+24:
            period = .75 if hold else .25
            duration(take, round((period + .68 - offset/1000)*RATE))
        start = round(at*RATE)
        end = start + len(take)
        assert last <= start and end <= len(audio), (note, at, last/RATE, end/RATE)
        last = end
        level = sum(x*x for x in take)/len(take)
        assert level > 1e-6, (note, at, level)
        levels.append(round(10*math.log10(level)))
        for i, x in enumerate(take, start):
            audio[i] += x

    strike(0)
    strike(1, Speed=-.4 if play else -0.78)
    if play:  # Play uses the whole remainder and ignores Space and Travel.
        for at, speed in [(2, -1.3), (3, 1.3)]:
            strike(at, Clock=10, Speed=speed, **{'Sync M1': 1})
        strike(4)
        strike(5, Reverse=1)
    else:
        strike(2, Travel=-.86)
        strike(3, Travel=.73)
        # Longer than a stock tap so even the shortest gaps are clear.
        gap_clock = 11 if note in (67, 71, 74, 78, 79, 81) else 12
        strike(4, Clock=gap_clock, Space=.18)
        strike(5, Clock=gap_clock, Space=.83 if note == 66 else .94)
    strike(6, Clock=12, Feel=.92, hold=1.1, Push=.56, Space=.58)

    # Four different calls. Answer on the same pad with a fading repeat,
    # then hold its upper partner for two loops and drop into the vocal.
    if play:
        strike(8, Clock=11, velocity=119)
        strike(8.625, Clock=10, Reverse=1, velocity=94)
        strike(9.5, key=97, Clock=13, Travel=.6, Exit=1, velocity=105)
    else:
        starts = [(0, 3, 6), (0, 4, 6), (0, 3, 7), (0, 4, 7)][note % 4]
        for step, velocity, travel, push, gap in zip(starts, (121, 78, 111),
                (.12, -.59, .37), (.32, .68, .58), (.38, .84, .62)):
            strike(8+step/8, Clock=14 if velocity == 78 else 13,
                   Travel=travel, Push=push, Space=gap, velocity=velocity)
        strike(9.375, Clock=14, Travel=-.25, Space=.65, Passes=3, Fade=.29, velocity=118)
        strike(10.125, Clock=13, Travel=-.42, Push=.27, velocity=85)
    strike(10.5, key=note+24, Clock=13, Travel=.39, Push=.43, Space=.46, Feel=.8, hold=.49)
    print(note, 'hit RMS dBFS:', *levels, flush=True)
    return audio


def build(image, path, attack, output):
    output.mkdir(exist_ok=True, parents=True)
    deck = Deck(image)
    deck.m.set_sample(vocal(path, round(attack*RATE)-round(.32*RATE)), rate=RATE)
    beat = drums(RATE//2)[:4*RATE]
    for index in range(len(MOVES)):
        save(output/filename(index), render(deck, 60+index, beat))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('expressions.py CUTS.psyn vocal.wav attack_seconds output_directory')
    build(Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]))
