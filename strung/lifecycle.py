"""Packed STRUNG regressions at the CE selection, key and envelope boundaries."""
from hashlib import sha256
import sys
import unittest

from emu.abi import MIDI_PITCH_BEND
from emu.machine import Machine
from patch_keys import PATCH_IDS
from measure import CHANNEL


def reserve(m, remaining):
    free = m.arena.size - m.arena.used()
    assert free == m.arena.free_list[0][1] and free > remaining + 32
    assert m.arena.alloc(free - remaining - 32)
    assert m.arena.size - m.arena.used() == remaining


class Selection(unittest.TestCase):
    def test_metadata_with_exhausted_arena(self):
        m = Machine(image)
        reserve(m, 0)
        before = m.arena.alloc_calls
        meta = m.create_metadata(0)
        self.assertEqual(len(meta['params']), 125)
        self.assertEqual(m.create_metadata(), meta)
        for i, p in meta['params'].items():
            self.assertTrue(m.format_param(i, p['default']), i)
        self.assertEqual(m.arena.alloc_calls, before)
        self.assertFalse(m.violations)

    def test_parts_and_voice_resize(self):
        m = Machine(image)
        m.create_metadata()
        before = m.arena.used()
        # Independent host patches can use identical lane numbers.
        a, b, other = (m.create_voice(i) for i in (0, 1, 0))
        m.plugin('voice_set_patch', [other, m.host_alloc(4)])
        m.apply_defaults([a, b, other])
        m.set_param([a, b, other], PATCH_IDS['Humanize'], 1)
        m.note_on(a, 60)
        m.note_on(b, 48)
        m.note_on(other, 72)
        m.destroy_voice(b)  # Cancel the low note before chord ranking.
        self.assertTrue(any(m.render(a)[0]))
        self.assertTrue(any(m.render(other)[0]))
        # A replacement lane cannot inherit the cancelled ticket.
        b = m.create_voice(1)
        m.apply_defaults([b])
        m.note_on(b, 50)
        for _ in range(20):
            m.post_process(a, *m.render(b))
        zero = (0.,) * 128
        self.assertTrue(any(m.post_process(a, zero, zero)[0]))
        self.assertEqual(m.post_process(other, zero, zero), (zero, zero))
        for v in (a, other, b):
            m.destroy_voice(v)
        self.assertEqual(m.arena.used(), before)
        self.assertFalse(m.violations or m.forbidden_calls)

    def test_voice_exhaustion_and_recovery(self):
        m = Machine(image)
        m.create_metadata()
        before = m.arena.used()
        v = m.create_voice(0)
        m.apply_defaults([v])
        held = list(m.arena.blocks)
        extra = [m.arena.alloc(size - 32) for _, size in list(m.arena.free_list) if size > 32]
        self.assertEqual(m.plugin('create_voice', [1]), 0)
        m.note_on(v, 60)
        self.assertTrue(any(m.post_process(v, *m.render(v))[0]))
        for address in extra:
            m.arena.free(address)
        self.assertEqual(list(m.arena.blocks), held)
        m.destroy_voice(v)
        self.assertEqual(m.arena.used(), before)
        self.assertFalse(m.violations or m.forbidden_calls)


class Performance(unittest.TestCase):
    def setUp(self):
        self.m = Machine(image)
        self.m.create_metadata()
        self.v = self.m.create_voice(0)
        self.m.apply_defaults([self.v])
        self.before = self.m.arena.alloc_calls

    def tearDown(self):
        self.assertEqual(self.m.arena.alloc_calls, self.before)
        self.assertFalse(self.m.violations or self.m.forbidden_calls)

    def set(self, name, value):
        self.m.set_param([self.v], PATCH_IDS[name], value)

    def down(self):
        return self.m.audio('voice_handles_any_note', [self.v]) & 1

    def test_stolen_note_never_replucks_on_lift(self):
        m, v = self.m, self.v
        m.note_on(v, 48)
        m.render(v)
        m.note_on(v, 67)
        m.render(v)
        m.note_off(v, 67)
        self.assertFalse(self.down(), 'the stolen 48 sounded again')
        self.assertEqual(m.audio('voice_get_last_note', [v]), 67)
        self.assertTrue(any(m.render(v)[0]), 'release tail was cut')

    def test_stale_lift_and_zero_velocity(self):
        m, v = self.m, self.v
        m.note_on(v, 48)
        m.note_on(v, 67)
        m.note_off(v, 48)
        self.assertTrue(self.down() and any(m.render(v)[0]))
        m.note_on(v, 67, 0)
        self.assertFalse(self.down())
        self.assertTrue(any(m.render(v)[0]), 'velocity zero started a silent strike')

    def test_spent_lane_is_free(self):
        m, v = self.m, self.v
        self.set('Damping', 1)
        m.note_on(v, 60)
        for _ in range(500):
            if not m.is_active(v):
                break
            m.render(v)
        self.assertFalse(m.is_active(v))
        self.assertFalse(self.down(), 'silent lane still owns 60')
        m.note_on(v, 72)
        m.note_off(v, 72)
        self.assertFalse(m.is_active(v))

    def test_repluck_samples_new_model(self):
        # Compare before post-process: switching the shared body alone
        # must not count as changing the vibrating string.
        m, v = self.m, self.v
        self.set('LFO 1 Rate', 17)  # 2 steps, 250 ms
        self.set('LFO 1 Wave', 4)
        self.set('LFO 1 > Trigger', 1)
        def take(change):
            m.audio('voice_reset', [v])
            self.set('Instrument', 0)
            m.note_on(v, 57)
            for _ in range(64):
                m.render(v)
            self.set('Instrument', change)
            return [m.render(v) for _ in range(40)]
        same, changed = take(0), take(1)
        self.assertEqual(same[:20], changed[:20])
        self.assertNotEqual(same[-1], changed[-1])

    def contact_take(self, model, stroke):
        m, v = self.m, self.v
        m.audio('voice_reset', [v])
        m.apply_defaults([v])
        for name, value in [('Instrument', model), ('Stroke', stroke), ('Touch', 1),
                            ('Pick noise', .93), ('Sawari', .84), ('Start bend', -7),
                            ('Decay', .97), ('Release', .75), ('Damping', .17),
                            ('Mute point', 1), ('Room', .37)]:
            self.set(name, value)
        pcm = sha256()
        block = 0

        def until(end):
            nonlocal block
            while block < end:
                raw = m.render(v)
                if block in (0, 18, 165):
                    self.assertTrue(any(raw[0]), block)
                for channel in (*raw, *m.post_process(v, *raw)):
                    pcm.update(CHANNEL.pack(*channel))
                block += 1

        # The lift and scrape overlap, consuming the same random sequence.
        m.note_on(v, 54, 19)
        until(1)
        m.note_off(v, 54)
        until(18)
        # Reuse the dirty ring. Change delay and finger position on both
        # sides of the first wrap, then cross the head renormalization.
        m.note_on(v, 1, 117)
        for at, up in ((40, True), (79, False), (113, True), (149, False)):
            until(at)
            self.set('Mute point', 0 if up else 1)
            self.set('Finger press', 4 if up else -4)
            m.midi(v, MIDI_PITCH_BEND, pitch_bend=8191 if up else -8192)
        until(153)
        m.note_off(v, 1)
        until(165)
        # A very short delay with a clocked re-pluck.
        self.set('Touch', 0 if stroke % 2 else .63)
        self.set('Start bend', 7)
        self.set('Damping', 1)
        self.set('LFO 1 Rate', 17)
        self.set('LFO 1 Wave', 4)
        self.set('LFO 1 > Trigger', 1)
        m.note_on(v, 123, 122)
        until(256)
        m.note_off(v, 123)
        until(260)
        return pcm.hexdigest()

    def test_contact_history(self):
        # Direct, force, left and right from the packed pre-optimization
        # build at 68d4c0d. Rows are instrument IDs, columns are strokes.
        expected = (
            (
                'c1c15c0268d4d9f03ef8c53491c9c5ccaeb1cb41bb4e23666c32a81bfd07bc5a',
                '0c8b0c62a36277060f4810079551443057e6825d64f3fea4d6c7b6b39e62f7cc',
                '071ab6f3212b59b09fdb37b273d5b667f971454f3bf46715b556b0edd813c2b9',
                '357330945ee23f6d8462eb40e65e25e67a616ae17e42c3ba0910ace57dfc573b',
                '185eeebbee665d78fceb93206add837090dbd760bd0c2f554a131a0f6c1ca3e4',
            ),
            (
                'cfd495c2ab6ee07b56994a8208cbf20cd5b7937a55017bd8fa45d5d4670fbfc0',
                'dd8302ddcb22567efb61a72188791f8550417e468b910d128c5c9be90c1c5df7',
                'd1642125d17d139acd63a672f308b47010662f0ac2c02a22e19db3f447a398f7',
                '3d7bc2ae144230b3b41766d68fac1eb291b301be6393aff1b73189689bd9d32b',
                '7f82d91cf1294d6bfc74afb8afaff7548bc640e7bc03ebaddd41080ab248d38b',
            ),
        )
        for model, row in enumerate(expected):
            for stroke, digest in enumerate(row):
                with self.subTest(model=model, stroke=stroke):
                    self.assertEqual(self.contact_take(model, stroke), digest)

    def test_malformed_values_do_not_reach_dsp(self):
        m, v = self.m, self.v
        def take(invalid):
            m.audio('voice_reset', [v])
            m.apply_defaults([v])
            self.set('LFO 1 > Press', .7)
            if invalid:
                for name in ('Finger press', 'LFO 1 Rate', 'Body', 'Destination'):
                    self.set(name, float('nan'))
                m.set_tempo(float('nan'))
            m.note_on(v, 50)
            return [m.post_process(v, *m.render(v)) for _ in range(4)]
        self.assertEqual(take(False), take(True))

    def test_switch_sustaining_envelope_to_ad(self):
        m, v = self.m, self.v
        self.set('Amp mode', 1)
        self.set('Env 1 Attack', 0)
        self.set('Env 1 Decay', .02)
        for kind in (0, 2):
            with self.subTest(kind=kind):
                m.audio('voice_reset', [v])
                self.set('Env 1 Wave', kind)
                m.note_on(v, 60)
                for _ in range(20):
                    m.render(v)
                self.assertTrue(any(m.render(v)[0]))
                self.set('Env 1 Wave', 1)
                m.note_off(v, 60)
                for _ in range(12):
                    m.render(v)
                self.assertFalse(m.is_active(v), 'AD inherited an endless sustain')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        sys.exit('Use Python with assertions: lifecycle.py STRUNG.psyn')
    image = sys.argv.pop()
    unittest.main(verbosity=2)
