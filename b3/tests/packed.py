"""Stereo gates for the two-slot ARM plugin. Run with the B3K release ZIP.

The reference bank and live edits predate the keyboard refactor. The
expression and pressure hashes are from the archived three-slot instrument.
Each block is 128 little-endian floats left, then 128 right, after the cabinet.
"""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from coexist import Dispatch
from device import Part
from patch_codec import decode_patch
from presets import BANK, ENGINE, PATCHES
from triad import CHORDS, FRAME, Meter


def record(part, digest, blocks=1):
    for _ in range(blocks):
        for channel in part.m.stereo(part.voices):
            digest.update(FRAME.pack(*channel))


def preset(part, patch):
    part.load(patch)
    d = Dispatch('B3K', part.voices)
    m = part.m
    audio = sha256()
    for i in range(192):
        if i in (64, 128):
            for note in chord:
                d.lift(m, note)
            assert not d.held(m, chord)
        if i in (0, 64):
            chord = CHORDS[i // 64]
            for note in chord:
                d.press(m, note, 100)
            assert d.held(m, chord) == list(chord)
        if d.quiet >= 32:
            audio.update(bytes(2 * FRAME.size))
            continue
        active = any(map(m.is_active, part.voices))
        left, right = m.stereo(part.voices)
        audio.update(FRAME.pack(*left))
        audio.update(FRAME.pack(*right))
        quiet = not active and max(map(abs, left + right)) < 1e-5
        d.quiet = d.quiet + 1 if quiet else 0
    return audio.hexdigest()


def expression(part, patch, release, digest):
    part.load(patch)
    part.set(43, .47)
    part.macro(4, .24)
    d = Dispatch('B3K', part.voices)
    for note, velocity in zip(CHORDS[0], (61, 122, 85)):
        d.press(part.m, note, velocity)
    for i in range(48):
        if i in (8, 16, 24):
            part.macro({8: 2, 16: 3, 24: 5}[i], .65)
        if i in (29, 34, 38):
            d.lift(part.m, release[(29, 34, 38).index(i)])
        record(part, digest)


def live(part, stopped):
    # Strike around spring boundaries and change registration after silent
    # contacts settle. Exercise scanner, width, reflections and motor changes.
    d = Dispatch('B3K', part.voices)
    for pid, value in [(18, 1 if stopped else 2), (19, 1), (9, .83), (34, 6), (35, .6), (16, 0)]:
        part.set(pid, value)
    motor = {13: 0, 56: 1, 81: 2, 112: 1, 136: 0, 188: 2, 208: 0, 230: 1}
    digest = sha256()
    for i in range(256):
        if i in (0, 33, 74, 113, 149, 198):
            for note, velocity in [(48, 1), (55, 124), (64, 66)]:
                d.press(part.m, note, velocity)
        if i in (1, 34, 78, 130, 165, 220):
            for note in (55, 64, 48):
                d.lift(part.m, note)
        if i in (40, 100, 140):
            part.set(27, 9 if i == 100 else 0)
        if i in (32, 72, 110):
            part.set(34, 0 if i == 32 else 4)
        if i in (2, 13, 37, 76, 114, 170):
            for pid in (0, 2, 4, 6, 8):
                part.set(pid, 0 if i in (2, 37, 114) else 8)
        if i % 5 == 0:
            part.set(16, (i // 5) % 7)
        if i in (8, 48, 71, 123, 166, 172, 200):
            for pid in (17, 20, 21, 22, 24, 25):
                part.set(pid, ((pid * 23 + i * 13) % 99) / 98.)
        if i in motor:
            part.set(18, motor[i])
        if i in (66, 140, 173):
            part.set(19, int(i == 140))
        record(part, digest)
    return digest.hexdigest()


def pressure(part, order, digest):
    # CE registers source 0 on note-on and removes all its entries in
    # the recipient slot on note-off. PatchImpl filters repeated values.
    m = part.m
    d = Dispatch('B3K', part.voices)
    for pid, value in [(44, 7), (45, 0), (46, .75), (27, 410)]:
        part.set(pid, value)
    subscribed = set()
    cache = dict.fromkeys(part.voices, 0)
    for note, vel in [(48, 62), (55, 94), (64, 117)]:
        d.press(m, note, vel)
        subscribed.add(d.order[-1])
    record(part, digest, 5)
    for note in order:
        for value in (64, 64, 0, 100, 25):
            reached = False
            for v in part.voices:
                if v in subscribed and m.audio('voice_handles_any_note', [v]) & 255:
                    reached = True
                    if abs(cache[v] - value) > .1:
                        cache[v] = value
                        m.notify_final([v], 43, value / 100.)
            assert reached, (order, note)
            record(part, digest, 2)
        owner, = d.owners(m, note)
        d.lift(m, note)
        subscribed.discard(owner)
        record(part, digest, 3)
    assert not any(m.audio('voice_handles_any_note', [v]) & 255 for v in part.voices)
    record(part, digest, 10)


def resize(m):
    # Use the packed bridge, including the real patch handle and the
    # parameter replay that CE sends after attaching the new slot.
    a, ref = Part(m, lanes=2), Part(m, lanes=3)
    pair = [(p, Dispatch('B3K', p.voices)) for p in (a, ref)]

    def compare():
        for _ in range(6):
            left, right = (m.stereo(p.voices) for p, _ in pair)
            assert all(FRAME.pack(*x) == FRAME.pack(*y) for x, y in zip(left, right))

    for part, d in pair:
        for pid, value in [(44, 7), (45, 0), (46, .75), (27, 410)]:
            part.set(pid, value)
        d.press(m, 48, 84)
    compare()
    for part, d in pair:
        part.set(43, .75)
        d.press(m, 55, 92)
        d.press(m, 64, 110)
    compare()
    for part, _ in pair:
        m.notify_final(part.voices, 43, .97)
    compare()
    voice = m.plugin('create_voice', [2])
    assert voice
    m.plugin('voice_set_patch', [voice, a.handle])
    a.voices.append(voice)
    for pid, value in a.values.items():
        m.notify_final(a.voices, pid, value)
    compare()
    m.destroy_voice(a.voices.pop())
    compare()
    for note in (48, 55, 64):
        for _, d in pair:
            d.lift(m, note)
        compare()
    a.close()
    ref.close()


def verify(archive):
    image = archive.with_suffix('.psyn')
    m = Meter(image)
    m.set_tempo(120)
    m.tracks = None
    resize(m)
    print('ARM: stored and live pressure, 2 -> 3 -> 2 and releases matched three slots')
    orders = list(permutations(CHORDS[0]))
    expected = json.loads(Path(__file__).with_name('bank-pcm.json').read_text())
    assert len(expected) == 26 and expected.keys() == BANK.keys()
    with ZipFile(archive) as z:
        assert z.read(ENGINE) == image.read_bytes()
        part = Part(m, lanes=2)
        alloc = m.arena.alloc_calls, m.arena.free_calls
        digest = sha256()
        for i, name in enumerate(BANK):
            patch, tail = decode_patch(z.read(PATCHES + name + '.patch'))
            assert not tail and preset(part, patch) == expected[name], ('bank stereo', name)
            expression(part, patch, orders[i % 6], digest)
        assert digest.hexdigest() == '72e9f7522a8ed4c585cc721ebb91e3ae38b491992f90d8c8b614cba169309292'
        assert alloc == (m.arena.alloc_calls, m.arena.free_calls)
        part.close()
    print('ARM: 26 patches, 4992 bank and 1248 expression blocks matched', flush=True)
    for stopped, reference in enumerate((
        'e63f1ac3607ce62c40191d031d1ea3c179479d293536367fca6ec641f6e62af1',
        '5ba3101b1fadada52ba5c1aca7e2b7561cbf1301cce773804ee08da6fce34fd7',
    )):
        part = Part(m, lanes=2)
        assert live(part, stopped) == reference, ('live changes', stopped)
        part.close()
    digest = sha256()
    for order in orders:
        part = Part(m, lanes=2)
        pressure(part, order, digest)
        part.close()
    assert digest.hexdigest() == '23a621fff52c18baaacf0e4ad7b2126125a4e42ba060cbe788378675c86d0f4c'
    assert not m.violations and not m.forbidden_calls
    print('ARM: 512 live-edit and 324 pressure blocks matched across six release orders')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    verify(Path(sys.argv[1]))
