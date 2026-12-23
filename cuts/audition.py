"""Render the actual ARM image. The only sound outside CUTS is the optional beat."""
import math
import random
import struct
import sys
import wave
from pathlib import Path

from emu.machine import Machine
from emu.abi import BLOCK_SIZE

RATE = 44100


class Deck:
    def __init__(self, image):
        self.m = m = Machine(str(image))
        self.meta = m.create_metadata()
        self.ids = m.param_ids()
        self.voice = m.create_voice(0)
        m.apply_defaults([self.voice])
        m.set_tempo(120)

    def set(self, **params):
        for name, value in params.items():
            self.m.set_param([self.voice], self.ids[name], value)

    def hit(self, note, velocity=110, limit=3):
        m, v = self.m, self.voice
        m.note_on(v, note, velocity)
        m.note_off(v, note)  # tap, never hold
        left, right = [], []
        while m.is_active(v):
            if len(left) >= RATE * limit:
                raise RuntimeError(f'note {note} did not sleep')
            a, b = m.render(v)
            left.extend(a)
            right.extend(b)
        assert not m.violations and not m.forbidden_calls, (m.violations, m.forbidden_calls)
        assert len(left) and all(-1 <= x <= 1 for channel in (left, right) for x in channel)
        return left, right


def save(path, samples):
    assert max(map(abs, samples)) < 1
    with wave.open(str(path), 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', ''))
        out.writeframes(struct.pack(f'<{len(samples)}h', *(round(32767*x) for x in samples)))
    print(f'{path}: {len(samples)/RATE:.2f} s')


def guide(deck, path):
    # Audition the whole word first, then every key with the same settings.
    audio = deck.hit(73)[0]
    audio.extend([0.] * (RATE - len(audio)))
    for key in range(24):
        cut = deck.hit(60 + key)[0]
        assert len(cut) < RATE
        audio.extend(cut + [0.] * (RATE - len(cut)))
    save(path, audio)


def space_demo(deck, path):
    # One beat per strike at 100 BPM: tight, original, sparse, then a rest.
    audio = []
    beat = RATE * 3 // 5
    for note in (68, 60, 64, 67):
        for amount in (0, .5, .95):
            deck.set(Space=amount)
            samples = deck.hit(note)[0]
            assert len(samples) < beat
            audio.extend(samples + [0.] * (beat - len(samples)))
        audio.extend([0.] * beat)
    deck.set(Space=.5)
    save(path, audio)


def drums(beat):
    # Original kick, snare and swung hats, no external samples.
    rng = random.Random(22)
    audio = [0.] * (16 * beat)
    for step in range(32):
        start = round((.5 * step + .047 * (step % 2)) * beat)
        for i in range(min(RATE // 4, len(audio) - start)):
            t = i / RATE
            n = rng.uniform(-1, 1)
            hit = n * (.054 if step % 2 else .092) * math.exp(-73*t)
            if step % 8 in (0, 3, 5):
                hit += .34 * math.sin(math.tau * (53*t + 1.8*(1 - math.exp(-55*t)))) * math.exp(-15*t)
            if step % 8 in (2, 6):
                hit += (.2*n + .14*math.sin(math.tau*190*t)) * math.exp(-23*t)
            audio[start + i] += hit
    return audio


def routine(deck, path):
    beat = round(60 * RATE / 96)
    audio = drums(beat)
    # Beat, key, speed, travel, passes. Choke the previous scratch at each strike.
    chart = [(0, 0, 1, 1, 1), (.55, 6, 1, 1, 1), (1.5, 6, 1.2, 1, 2),
             (2, 4, .8, .85, 1), (3, 7, .8, .8, 1), (4, 1, .72, 1, 1),
             (4.55, 2, .72, 1, 1), (5, 3, 1, 1, 2), (5.55, 5, 1, .8, 1),
             (6, 8, 1.1, 1, 2), (7, 9, .75, 1, 1), (8, 11, .6, 1, 1),
             (9, 10, .8, 1, 1), (9.55, 10, 1.2, 1, 1), (10, 4, .65, .7, 1),
             (11, 0, 1.4, .55, 3), (12, 6, 1, 1, 2), (12.55, 6, 1.35, .75, 2),
             (13, 7, .85, 1.4, 1), (14, 9, 1.5, .6, 2), (15, 0, .5, .8, 1)]
    m, v = deck.m, deck.voice
    m.set_tempo(96)
    for i in range(0, len(audio), BLOCK_SIZE):
        if chart and round(chart[0][0] * beat) <= i:
            _, key, speed, travel, passes = chart.pop(0)
            deck.set(Speed=math.log2(speed), Travel=math.log2(travel), Passes=passes)
            m.note_on(v, 60 + key, 115)
            m.note_off(v, 60 + key)
        if m.is_active(v):
            for j, x in enumerate(m.render(v)[0][:len(audio)-i]):
                audio[i+j] += .79*x
    assert not chart and not m.violations and not m.forbidden_calls
    save(path, audio)


if __name__ == '__main__':
    image = Path(sys.argv[1])
    instrument = Deck(image)
    guide(instrument, image.with_name('keys.wav'))
    space_demo(instrument, image.with_name('space.wav'))
    routine(instrument, image.with_name('routine.wav'))
