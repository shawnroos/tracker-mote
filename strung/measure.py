"""Verify packed stereo and optionally measure aligned ARM render/post work.

One run per decoded patch. No mixing, MIDI, parameter, or activity-check
instructions in these counts. The emulated cost is not a device deadline.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct
from zipfile import ZipFile

from emu.abi import ARENA_SIZE, MIDI_PITCH_BEND, UC_HOOK_BLOCK
from emu.machine import Machine
from patch_codec import decode_patch

CHANNEL = Struct('<128f')
NOTES = (62, 50, 69, 57)
REFERENCE = Path(__file__).with_name('reference.json')


def digest(data):
    return sha256(data).hexdigest()


def contract(m):
    # Match names, defaults, half-precision bounds, layouts and macro routes.
    # smoke.py also checks formatters against edited patch values.
    meta = m.create_metadata(0)
    labels = []
    for i, p in meta['params'].items():
        steps = range(int(p['min']), int(p['max']) + 1) if p['is_enum'] else (
            p['min'], p['default'], p['max'], .37 * p['max'] + .63 * p['min'])
        labels.append([m.format_param(i, x) for x in steps])
    assert m.create_metadata() == meta
    return digest(json.dumps([meta, labels], sort_keys=True).encode())


def sum_bus(channels):
    # InstrumentImpl accumulates each new lane into a float32 buffer.
    total = channels[0]
    for part in channels[1:]:
        total = CHANNEL.unpack(CHANNEL.pack(*(a + b for a, b in zip(total, part))))
    return total


def play(m, voices, patch, live):
    for v in voices:
        m.audio('voice_reset', [v])
    m.set_tempo(120)
    values = [p['value'] for p in patch['params']]
    assert len(values) == 125 and patch['instrumentTypeId'] == 712
    for i, value in enumerate(values):
        m.set_param(voices, i, value)
    stereo = sha256()
    trace = []
    quiet = 0
    for block in range(192):
        if block == 0:
            for v, note in zip(voices, NOTES):
                m.note_on(v, note, 100)
        if live and block == 32:
            macro = patch['macros'][5]
            for mod in macro['modifiers'][:macro['modifiersCount']]:
                i = mod['paramId']
                p = m.metadata['params'][i]
                span = (p['max'] - p['min']) * (.5 if macro['bipolar'] else 1)
                target = values[i] + span * mod['amount']
                m.notify_final(voices, i, max(p['min'], min(p['max'], target)))
        if live and block == 64:
            m.notify_final(voices, m.param_ids()['Yuri'], .42)
            for v in voices:
                m.midi(v, MIDI_PITCH_BEND, pitch_bend=-4096)
        if live and block == 96:
            for v, note in zip(voices, NOTES):
                m.note_off(v, note)
                m.note_on(v, note + 2, 113)
        if block == (160 if live else 128):
            for v, note in zip(voices, NOTES):
                m.note_off(v, note + (2 if live else 0))
        active = [v for v in voices if m.is_active(v)]
        if block == 0:
            assert active == voices
        m.instructions = 0
        parts = [m.render(v) for v in active]
        voice_cost = m.instructions
        buses = [sum_bus(ch) for ch in zip(*parts)] if parts else [(0.,) * 128] * 2
        # CE stops running the shared tail after 32 quiet, inactive blocks.
        if active:
            quiet = 0
        pair = m.post_process(voices[0], *buses) if quiet < 32 else buses
        if not active:
            quiet = quiet + 1 if max(map(abs, pair[0] + pair[1])) < 1e-5 else 0
        trace.append((voice_cost, m.instructions - voice_cost))
        for channel in pair:
            assert all(abs(x) < 1 for x in channel)
            stereo.update(CHANNEL.pack(*channel))
    return stereo.hexdigest(), trace


def measure(image, bank, profile):
    m = Machine(str(image))
    result = {'contract': contract(m), 'patches': {}}
    voices = [m.create_voice(i) for i in range(4)]
    allocations = m.arena.alloc_calls
    m.reset_stack_watermark()
    if profile:
        m.count_instructions = True
        m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base, end=m.arena_base + ARENA_SIZE)
        m.uc.ctl_flush_tb()
    traces = {}
    with ZipFile(bank) as archive:
        paths = sorted(name for name in archive.namelist() if name.endswith('.patch'))
        assert len(paths) == len(set(paths)) == 16
        for path in paths:
            raw = archive.read(path)
            patch, tail = decode_patch(raw)
            assert not tail
            name = Path(path).stem
            row = result['patches'][name] = {'patch': digest(raw)}
            for mode in ('held', 'live'):
                row[mode], costs = play(m, voices, patch, mode == 'live')
                if profile:
                    traces[name + '/' + mode] = costs
                    total = list(map(sum, costs))
                    assert max(total) > 0
                    print(name, mode, 'peak', max(total), 'block', total.index(max(total)), flush=True)
    assert m.arena.alloc_calls == allocations and not m.forbidden_calls and not m.violations
    print('arena peak', m.arena.peak, 'stack', m.stack_high_water(), 'audio allocations 0')
    if profile:
        profile.write_text(json.dumps({'image': digest(image.read_bytes()), 'traces': traces}))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('bank', type=Path)
    parser.add_argument('--profile', type=Path, help='write aligned [voices, post] instruction traces')
    args = parser.parse_args()
    if not __debug__:
        parser.error('assertions required')
    expected = json.loads(REFERENCE.read_text())
    actual = measure(args.image, args.bank, args.profile)
    assert actual['contract'] == expected['contract'], 'metadata or formatters changed'
    assert actual['patches'].keys() == expected['patches'].keys()
    for name, row in actual['patches'].items():
        for field, value in row.items():
            assert value == expected['patches'][name][field], (name, field, value)
    print('Packed metadata, labels, 16 patch files and 6,144 stereo blocks matched')
