"""Fast policy checks and a packed-plugin live bypass regression."""
from contextlib import redirect_stdout
from io import StringIO
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import precision as p
from patch_keys import PATCH_IDS
from triad_render import BANK, Machine, SILENCE, bank_events, count_instructions

IMAGE = p.ROOT / 'build/precision/TINES.psyn'


class Policy(unittest.TestCase):
    def test_fundamental(self):
        for note in (48, 55, 64):
            def tone(offset):
                step = 2*math.pi*440*2**((note+offset-69)/12)/44100
                return [.3*math.sin(step*i) for i in range(6144)]
            p.check_note(tone(0), note)
            for bad in ([0.]*6144, [.1]*6144, tone(1), tone(12), tone(-12)):
                with self.assertRaises(AssertionError):
                    p.check_note(bad, note)

    def test_audio_bounds(self):
        # Isolate peak, block RMS and relative RMS failures respectively.
        for signal, delta in ((.3, (.00011,)+(0.,)*127), (.3, (.00004,)*128), (.001, (1e-6,)*128)):
            ref = [(signal,)*128]
            actual = [tuple(signal+d for d in delta)]
            self.assertFalse(p.compare(ref, actual)['ok'])
            self.assertTrue(p.compare(ref, ref)['exact'])
        self.assertFalse(p.compare([SILENCE], [(1e-8,)*128])['ok'])
        self.assertTrue(p.compare([(.1,)*128], [(.100001,)*128])['ok'])

    def test_failed_gate_does_not_publish(self):
        for exact, residual, expected in ((False, 0, 1), (True, 1, 1), (False, 1, 0)):
            with TemporaryDirectory() as out:
                def candidate(path):
                    image = path / 'TINES.psyn'
                    image.write_bytes(b'candidate')
                    return image
                image = Path(out) / 'TINES.psyn'
                image.write_bytes(b'previous')
                metrics = dict(audio_ok=1, realtime_ok=1, residual_ok=residual, exact=0)
                args = ['precision.py', '--out', out] + (['--exact'] if exact else [])
                with patch.object(sys, 'argv', args), patch.object(p, 'build', candidate), \
                     patch.object(p, 'evaluate', return_value=metrics), redirect_stdout(StringIO()) as stdout:
                    self.assertEqual(p.main(), expected)
                    self.assertEqual(json.loads(stdout.getvalue()), metrics)
                self.assertEqual(image.read_bytes(), b'previous' if expected else b'candidate')


class Packed(unittest.TestCase):
    def setUp(self):
        self.m = Machine(IMAGE)
        self.m.create_metadata()
        self.voice = self.m.create_voice(0)
        self.m.apply_defaults([self.voice])

    def test_velocity_and_pressure(self):
        m = self.m
        voices = [self.voice, m.create_voice(1), m.create_voice(2)]
        # Verify the actual bank schedule, including pressure reset on replacement.
        for index, (_, _, _, velocity, pressure) in enumerate(BANK):
            self.assertTrue(velocity and pressure)
            events = bank_events(m, voices, index)
            for block, speed, force in ((0, 115, 0), (20, 115, .6), (48, 85, 0)):
                if block == 48:
                    events(32)
                with patch.object(m, 'notify_final', wraps=m.notify_final) as notify:
                    events(block)
                    final = {i: x for (targets, i, x), _ in notify.call_args_list
                             if targets == [voices[1]]}
                for key in velocity.keys() | pressure.keys():
                    i = PATCH_IDS[key]
                    x = m.patch_values[i] + velocity.get(key, 0)*speed/127 + pressure.get(key, 0)*force
                    self.assertAlmostEqual(final[i], min(1., max(0., x)))

    def test_return_to_idle(self):
        m, v = self.m, self.voice
        count_instructions(m)
        def cost():
            start = m.instructions
            m.post_process(v, SILENCE, SILENCE)
            return m.instructions-start
        dry = max(cost() for _ in range(4))
        self.assertGreater(dry, 0)
        for key in ('Tremolo', 'Chorus', 'Tape drive', 'Squeeze'):
            with self.subTest(effect=key):
                pid = PATCH_IDS[key]
                m.set_param([v], pid, .7)
                self.assertGreater(min(cost() for _ in range(3)), dry*1.2)
                m.set_param([v], pid, 0.)
                costs = [cost() for _ in range(80)]
                self.assertGreater(costs[0], dry*1.2)  # still ramping, not a hard cut
                recovered = max(costs[-10:])
                print(f'{key}: fresh {dry}, off block 1 {costs[0]}, off blocks 71–80 max {recovered}')
                self.assertLess(recovered, dry*1.05)
        self.assertFalse(m.violations or m.forbidden_calls)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.psyn'):
        IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)
