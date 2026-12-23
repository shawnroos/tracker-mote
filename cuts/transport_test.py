"""Boundary regressions measured on the packed voice, not a copy of its clock."""
import struct
import sys
import unittest

from audition import Deck, RATE
from perform import sustain


class TransportTest(unittest.TestCase):
    def setUp(self):
        self.deck = Deck(image)
        self.deck.m.set_sample(struct.pack('<22050h', *range(5000, 27050)), rate=RATE)
        self.deck.set(Clock=13, Start=1, Mark=.32, Exit=1)

    def test_last_audible_pass(self):
        # With a complete fade the first pass is the only audible one.
        # A held note must still loop, finish its pull and drop into the WAV.
        for key in (84, 60):
            with self.subTest(key=key):
                self.deck.set(Passes=1, Fade=1)
                reference = sustain(self.deck, key, 350)[0]
                self.assertGreater(max(reference[RATE//2:]), .05)
                self.deck.set(Passes=3)
                actual = sustain(self.deck, key, 350)[0]
                self.assertEqual(len(actual), len(reference))
                self.assertTrue(actual == reference)

    def test_late_mark_interpolation(self):
        # Same periodic groove at two exact marks, with 24 seconds of
        # extra lead-in. The scratch must not quantize to eighth-frames.
        period = struct.pack('<8h', 0, 14000, 20000, 14000, 0, -14000, -20000, -14000)

        def render(center):
            d = Deck(image)
            frames = 2*center + 663  # Mark .5 = center + .25
            d.m.set_sample((period * (frames//8+1))[:frames*2], rate=RATE)
            d.set(Start=1, Mark=.5, Clock=13)
            return d.hit(61)[0]

        early, late = render(8192), render(8192 + 2**20)
        self.assertGreater(max(early), .1)
        self.assertLess(max(abs(x-y) for x, y in zip(early, late)), .001)

    def test_preview_resizes_inside_block(self):
        # Move from the last 15 ms to a 200 ms window. Both use Free.
        # The first wrap falls near frame 663, partway through a 128-frame block.
        d = self.deck
        d.set(Mark=1)
        d.m.note_on(d.voice, 59, 110)
        preview = []
        for i in range(10):
            if i == 2:
                d.set(Mark=0)
            preview.extend(d.m.render(d.voice)[0])
        # Unity speed on a one-count-per-frame ramp, before and after frame 768.
        def frame(i):
            return preview[i] * 32768 / .8 * 127 / 110 - 5000
        for at in (704, 768):
            self.assertAlmostEqual(frame(at+40)-frame(at), 40, delta=.02)
        self.assertAlmostEqual(frame(908), 908-662.5, delta=.02)
        self.assertFalse(d.m.violations or d.m.forbidden_calls)


if __name__ == '__main__':
    image = sys.argv.pop(1)
    unittest.main()
