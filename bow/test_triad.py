"""Fast regression tests for the comparison harness; no compiler or plugin needed."""
import math
from pathlib import Path
import tempfile
import unittest

import triad


class TriadTest(unittest.TestCase):
    def test_pitch_rejects_other_octaves(self):
        for key in triad.FIRST + triad.SECOND:
            for offset in (-12, 0, 12):
                hz = 440 * 2**((key + offset - 69) / 12)
                tone = [math.sin(2 * math.pi * hz * i / triad.SAMPLE_RATE) for i in range(4096)]
                with self.subTest(key=key, offset=offset):
                    if offset:
                        with self.assertRaises(ValueError):
                            triad.pitch_check(tone, key)
                    else:
                        triad.pitch_check(tone, key)

    def test_reference_is_never_an_output(self):
        with tempfile.TemporaryDirectory() as root:
            baseline = Path(root) / 'baseline'
            baseline.mkdir()
            ref = baseline / 'summary.json'
            ref.write_text('{}')
            alias = Path(root) / 'alias'
            alias.symlink_to(baseline, target_is_directory=True)
            for out in (baseline, alias, Path(root), baseline / 'candidate'):
                with self.assertRaises(ValueError):
                    with triad.stage_run(out, ref):
                        self.fail('accepted overlapping paths')
            self.assertEqual(ref.read_text(), '{}')

    def test_failed_run_publishes_nothing_and_success_cannot_be_replaced(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / 'result'
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                with triad.stage_run(out, None) as stage:
                    (stage / 'blocks.json').write_text('partial')
                    raise ValueError('mismatch')
            self.assertEqual(list(Path(root).iterdir()), [])
            with triad.stage_run(out, None) as stage:
                (stage / 'blocks.json').write_text('verified')
            with self.assertRaises(ValueError):
                with triad.stage_run(out, None):
                    self.fail('accepted existing output')
            self.assertEqual((out / 'blocks.json').read_text(), 'verified')


if __name__ == '__main__':
    unittest.main()
