"""Exercise three packed ARM engines on one emulated M7, in CE's 8-slot budget.

PYTHONPATH=b3:tools python b3/tests/coexist.py B3K.psyn before.zip OUT [--stock]
--pinned expects TINES d3e611d in the peer archive. --bow FILE substitutes
BOW 8675e8d for the archived BOW without changing the stereo reference.
--hot loads Hot Gospel from B3K.zip beside the image. --stock is a negative
control: the original two-slot organ must lose the oldest key. Without it,
losing any key fails. Not a simulation of the UI or CPU clock.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from zipfile import ZipFile

from emu.abi import ARENA_SIZE, BLOCK_SIZE, UC_HOOK_BLOCK
from emu.firmware import load
from patch_codec import decode_patch
from presets import ENGINE, PATCHES
from psyn_common import Header
from triad import CHORDS, FRAME, Meter


SLOTS = {'B3K': 2, 'TINES': 3, 'BOW': 3}
STOCK = {
    'B3K': 'ab01d09e69fc7e68ecc1f870dfd39135b658f1f9fe5312b97c9b0a8aa49f17a9',
    'TINES': 'eb05baa4c6ba32103248fe8b146297dba88644875154360954b155ce29536b11',
    'BOW': '919c81316261cafce605b9164671d87a2d86c38b57ac67af6244da091a18ee4f',
}


# Frozen full-stereo renders: archived B3K in three slots, plus each peer.
# Two distinct host buses alone cannot prove that the third key is audible.
PCM = {
    'B3K': '0f7fe73e08cb89862b6d9fa4f1c7a20dd3aff7cbe9a2e5a90f1faf50d5e8b61d',
    'TINES': '55e7b6e1d70e6af621959d3cee17788a833e7ab7cf2db4e971eee67ae7ce6805',
    'BOW': '4df16c97e4c17d1a9f6731c0742b3d334bb04a8e65106709bbbd4ae91731447b',
}
MISSING_KEY = '8a24a5d3afc8c186865c565128d062707806f709983d963a25fde0af641fbdcb'
PINNED_TINES = '1fb941b3042cd872a1d9cc22cbb140960a2618cb9c9ffb19b44d57d53d1fafa6'
PINNED_BOW = 'e8615f0137e8f78a2d442034fd8317064b126333805bdaff1be11d5f661afe38'


class Dispatch:
    """CE slot selection for both the organ-only score and the full rack."""
    def __init__(self, name, voices):
        self.name = name
        self.voices = voices
        self.order = list(voices)
        self.quiet = 0

    def owners(self, m, note):
        return [v for v in self.voices if m.audio('voice_handles_note', [v, note]) & 255]

    def press(self, m, note, velocity):
        # InstrumentImpl::findVoiceForNote: asleep, same-pitch tail, oldest
        # released, oldest held. Stealing does NOT send an intervening note-off.
        released = [v for v in self.order if not m.audio('voice_handles_any_note', [v]) & 255]
        idle = [v for v in self.voices if not m.is_active(v)]
        matching = [v for v in released if m.audio('voice_get_last_note', [v]) == note]
        v = (idle or matching or released or self.order)[0]
        m.note_on(v, note, velocity)
        self.order.remove(v)
        self.order.append(v)
        self.quiet = 0

    def lift(self, m, note):
        for v in self.owners(m, note):
            m.note_off(v, note)

    def held(self, m, chord):
        owners = {n: self.owners(m, n) for n in chord}
        assert all(len(v) <= 1 for v in owners.values()), (self.name, owners)
        return [n for n, v in owners.items() if v]


class Engine(Dispatch):
    """Retain separate plugin APIs and patch values; share RAM, stack and host."""
    def __init__(self, m, name, stock):
        assert m.header.code_name == name and not m.reloc_stats['skipped']
        self.sha = sha256(m.blob).hexdigest()
        if name == 'B3K' and stock:
            assert self.sha == STOCK[name], (name, self.sha)
        self.context = (m.image_base, m.api, m.header, m.host_patch, m.patch_values, m.metadata)
        self.voices = [m.create_voice(i) for i in range(SLOTS[name])]
        m.apply_defaults(self.voices)
        assert not any(map(m.is_active, self.voices))
        super().__init__(name, self.voices)
        self.costs = []
        self.digest = sha256()
        self.peak = 0.

    def select(self, m):
        m.image_base, m.api, m.header, m.host_patch, m.patch_values, m.metadata = self.context

    def render(self, m, block):
        m.cost = Counter()
        channels = m.stereo(self.voices) if self.quiet < 32 else ((0.,) * BLOCK_SIZE,) * 2
        assert all(math.isfinite(x) and abs(x) < 1 for ch in channels for x in ch)
        level = max(abs(x) for ch in channels for x in ch)
        if block < 128:
            assert m.cost['voice_render_audio'], (self.name, block)
            if block % 64 >= 32:  # allow for a delayed strike or bow onset
                assert level > 1e-6, (self.name, block)
        if block in (63, 127):
            lanes = [tuple(m.tracks[v][-32*BLOCK_SIZE:]) for v in self.voices]
            assert len(set(lanes)) == len(self.voices), (self.name, 'duplicate audio')
            for lane in lanes:
                assert len(lane) == 32*BLOCK_SIZE and max(lane) - min(lane) > .0001, self.name
        self.peak = max(self.peak, level)
        self.quiet = self.quiet + 1 if not m.cost['voice_render_audio'] and level < 1e-5 else 0
        self.costs.append(m.cost['voice_render_audio'] + m.cost['voice_render_post_process'])
        for channel in channels:
            self.digest.update(FRAME.pack(*channel))


def open_rack(image, archive, stock, pinned=False, bow=None):
    m = Meter(image)
    m.set_tempo(120)
    engines = [Engine(m, 'B3K', stock)]
    with ZipFile(archive) as z:
        for name in ('TINES', 'BOW'):
            if name == 'BOW' and bow is not None:
                m.blob = bow.read_bytes()
                expected = PINNED_BOW
            else:
                m.blob = z.read(f'System/Synths/{name}.psyn')
                expected = PINNED_TINES if pinned and name == 'TINES' else STOCK[name]
            assert sha256(m.blob).hexdigest() == expected, (name, 'unexpected peer image')
            m.header = Header(m.blob)
            m.api, m.patch_values = {}, {}
            m.host_patch = m.host_alloc(64)
            load(m)
            m.create_metadata()
            engines.append(Engine(m, name, stock))
    assert len({v for e in engines for v in e.voices}) == 8
    assert len({e.context[0] for e in engines}) == 3
    assert not m.violations and not m.forbidden_calls
    return m, engines


def run(image, archive, stock, *, pinned=False, hot=False, bow=None):
    if stock and hot:
        raise ValueError('the missing-key control requires the default patch')
    m, engines = open_rack(image, archive, stock, pinned, bow)
    reference = dict(PCM, B3K=MISSING_KEY) if stock else PCM
    if hot:
        with ZipFile(image.with_suffix('.zip')) as z:
            assert z.read(ENGINE) == image.read_bytes()
            patch, tail = decode_patch(z.read(PATCHES + 'Hot Gospel.patch'))
            assert not tail and len(patch['params']) == 70
        engines[0].select(m)
        for i, param in enumerate(patch['params'][:69]):
            m.set_param(engines[0].voices, i, param['value'])
        reference = dict(PCM, B3K='8f7b4e45f3eec6c7ec0d1df760d262f75ff38c65ce73730f92cc0eeaecb6fd13')
    allocated = m.arena.alloc_calls, m.arena.free_calls
    resident = m.arena.used()
    m.reset_stack_watermark()
    m.tracks = None
    m.cost = Counter()
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + ARENA_SIZE - 1)
    m.uc.ctl_flush_tb()
    ownership = {}
    for block in range(192):
        if block in (64, 128):
            for e in engines:
                e.select(m)
                for n in chord:
                    e.lift(m, n)
                assert not any(m.audio('voice_handles_any_note', [v]) & 255 for v in e.voices)
        if block in (0, 64):
            chord = CHORDS[block // 64]
            m.tracks = {v: [] for e in engines for v in e.voices}
            # Deliver the ninth note to B3K last, after all other slots are full.
            for e in reversed(engines):
                e.select(m)
                for n in chord:
                    e.press(m, n, 100)
        for e in engines:
            e.select(m)
            e.render(m, block)
            if block in (0, 63, 64, 127):
                held = e.held(m, chord)
                ownership.setdefault(str(block), {})[e.name] = held
                expected = chord[1:] if stock and e.name == 'B3K' else chord
                assert held == list(expected), (block, e.name, held, expected)
        if block == 127:
            m.tracks = None
    m.uc.hook_del(hook)
    m.uc.ctl_flush_tb()
    m.count_instructions = False
    assert allocated == (m.arena.alloc_calls, m.arena.free_calls)
    combined = [sum(row) for row in zip(*(e.costs for e in engines))]
    assert len(combined) == 192 and min(combined) > 0
    peak = combined.index(max(combined))
    report = dict(slots=SLOTS, held=ownership, all_nine_held=all(
        sum(map(len, row.values())) == 9 for row in ownership.values()),
        arena_bytes=resident, arena_peak=m.arena.peak, stack_bytes=m.stack_high_water(),
        peak_block=peak, peak_instructions=combined[peak], realtime_allocations=0,
        engines={e.name: dict(image_sha256=e.sha, image_base=hex(e.context[0]),
                              audio_sha256=e.digest.hexdigest(), peak=e.peak,
                              at_combined_peak=e.costs[peak]) for e in engines})
    for e in reversed(engines):
        e.select(m)
        for v in reversed(e.voices):
            m.destroy_voice(v)
    assert not m.violations and not m.forbidden_calls
    for name, engine in report['engines'].items():
        assert engine['audio_sha256'] == reference[name], (name, 'stereo mismatch', engine)
    return report, dict(total=combined, **{e.name: e.costs for e in engines})


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('image', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--stock', action='store_true', help='expect the known missing key')
    p.add_argument('--pinned', action='store_true')
    p.add_argument('--hot', action='store_true')
    p.add_argument('--bow', type=Path, help='packed BOW from 8675e8d')
    args = p.parse_args()
    summary, blocks = run(args.image, args.archive, args.stock,
                          pinned=args.pinned, hot=args.hot, bow=args.bow)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in [('blocks', blocks), ('report', summary)]:
        path = args.out / f'{name}.json'
        path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
        assert json.loads(path.read_text()) == data
    print(json.dumps(summary))
