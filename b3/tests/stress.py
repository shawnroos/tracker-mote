"""Compare simultaneous attacks on one four-lane or two two-lane parts.

These are plugin instructions, not CPU cycles. CE dispatch and mixing, sample
tracks, host effects and interrupt overhead are outside the emulator.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from device import Device, Part
from emu.abi import ARENA_SIZE, BLOCK_SIZE, UC_HOOK_BLOCK
from patch_codec import decode_patch
from presets import ENGINE, PATCHES

if not __debug__:
    raise RuntimeError('assertions required')


class Meter(Device):
    def audio(self, name, *args, **kwargs):
        before = self.instructions
        result = super().audio(name, *args, **kwargs)
        if self.count_instructions:
            self.cost[name] += self.instructions - before
        return result


def run(image, patch, lanes):
    m = Meter(image)
    parts = [Part(m, lanes=lanes) for _ in range(4 // lanes)]
    for p in parts:
        p.load(patch)
        p.set(16, 6)  # Rock Chord, plus C3. All nine ranks and fast cabinet.
        assert all(p.values[i] == 8 for i in range(9))
        assert p.values[11] == 0 and p.values[18] == 2 and p.values[19] == 1
    assert sum(len(p.voices) for p in parts) == 4
    allocs = m.arena.alloc_calls
    digest = sha256()
    frame = struct.Struct(f'<{BLOCK_SIZE}f')
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + ARENA_SIZE)
    m.uc.ctl_flush_tb()
    voices = [v for p in parts for v in p.voices]
    rows = []

    def block(label, *, press=(), lift=(), macros=()):
        m.cost = Counter()
        m.instructions = 0
        for part in parts:
            for index, amount in macros:
                part.macro(index, amount)
        # CE sends a replacement note-on directly to the occupied lane.
        # part.cpp separately checks the allocator's choice of victim.
        for voice, note in zip(voices, lift):
            m.note_off(voice, note)
        for voice, note in zip(voices, press):
            m.note_on(voice, note)
        for part in parts:
            left, right = part.stereo()
            assert left != right and max(map(abs,left)) > .001, label
            for channel in (left, right):
                digest.update(frame.pack(*channel))
        assert m.instructions == sum(m.cost.values()) > 0
        assert m.cost['voice_render_audio'] and m.cost['voice_render_post_process']
        rows.append((label, m.instructions, m.cost.copy()))
        # Direct SDK callers send offs back to the attack slot, not always
        # the slot CE would select after pressure subscriptions move.
        for note in lift:
            assert not any(m.audio('voice_handles_note', [v, note]) & 255 for v in voices), (label, note)

    chord = [40, 52, 59, 64]
    replacement = [43, 55, 62, 67]
    block('attack', press=chord)
    for _ in range(2):
        block('settling')
    for _ in range(8):
        block('held')
    block('macro sweep', macros=((0,1),(1,-.4),(2,1),(3,.5),(4,1),(5,1)))
    block('steal + return', press=replacement, macros=[(i,0) for i in range(6)])
    for voice, old, new in zip(voices, chord, replacement):
        assert not m.audio('voice_handles_note',[voice,old])
        assert m.audio('voice_handles_note',[voice,new])
    block('release', lift=replacement)
    for part in parts:
        for pid, value in ((26,90),(27,72),(28,1),(29,1),(30,1)):
            part.set(pid,value)
    block('tape attack', press=chord)
    for _ in range(3):
        block('tape settling')
    block('tape release', lift=chord)
    # Eight live routes while all ranks, both tape clocks and C3 run.
    for part in parts:
        for slot, target in enumerate((5,6,3,4,7,8,9,18)):
            part.set(44+slot*3,slot+1)
            part.set(45+slot*3,target)
            part.set(46+slot*3,-.3)
        part.set(43,.5)
    block('matrix attack', press=replacement)
    for _ in range(4):
        block('matrix settling')
    block('matrix release', lift=replacement)
    m.uc.hook_del(hook)
    m.uc.ctl_flush_tb()
    m.count_instructions = False
    for p in parts:
        for _ in range(80):
            left, right = p.stereo()
        assert not any(m.is_active(v) or m.audio('voice_handles_any_note',[v]) for v in p.voices)
        assert max(map(abs,left + right)) < 1.e-6
        assert m.arena.alloc_calls == allocs
    for p in parts:
        p.close()
    assert not m.violations and not m.forbidden_calls
    reference = {4: '0d79306ff270af77e3a2050d4bd1b1786ef8137f54e59220124688e04d173192',
                 2: '8fea17a1c6a0c5fd84451f4666f71f77dd2a9e0eb3ba8f3cf03d2ff8c13b81bb'}
    assert digest.hexdigest() == reference[lanes], ('stress stereo', lanes, digest.hexdigest())
    print(f'{len(parts)} x {lanes} voices: {m.arena.peak} B peak, audio SHA256 {digest.hexdigest()}')
    for label in dict.fromkeys(r[0] for r in rows):
        group = [row for row in rows if row[0] == label]
        _, total, cost = max(group, key=lambda row: row[1])
        voices = cost['voice_render_audio']
        post = cost['voice_render_post_process']
        span = f'{min(r[1] for r in group)}..{total}' if len(group) > 1 else str(total)
        print(f'  {label:16s} {span} instructions; '
              f'peak: voices {voices}, post {post}, other {total-voices-post}')


if __name__ == '__main__':
    archive = Path(sys.argv[1])
    print('Stress ZIP SHA256', sha256(archive.read_bytes()).hexdigest())
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        image = z.extract(ENGINE, tmp)
        patch, tail = decode_patch(z.read(PATCHES + 'Rock Chord.patch'))
        assert not tail
        for lanes in (4, 2):
            run(image, patch, lanes)
