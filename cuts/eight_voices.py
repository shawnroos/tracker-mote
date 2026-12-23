"""Replay a 4+3+1 Tracker pattern on packed ARM plugins. No card writes.

Each part runs on a separate emulated machine, on the same block timeline.
The sum counts plugin instructions only. This does NOT simulate deadlines,
CE allocation/stealing, shared RAM, FX, host mixing or hardware dropouts.
"""
import argparse
from array import array
from contextlib import contextmanager
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics
import struct

from audition import Deck, RATE
from bank import load
from emu.abi import ARENA_SIZE, BLOCK_SIZE, UC_HOOK_BLOCK
from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine
from patch_codec import decode_patch


PAIRS = ((('B3K', 'Rock Chord'), ('BOW', '01 Close Cello')),
         (('FAT', 'Baleful Pad'), ('PHZ', 'Billowy Pad')))
CHORDS = ((48, 55, 60, 64), (43, 50, 59))
GESTURES = (70, 69, 81, 66)
RECORD = '02 In the News'
FRAME = struct.Struct(f'<{BLOCK_SIZE}f')


def accompaniment(root, code, name, count):
    machine = Machine(str(root / (code + '.psyn')))
    meta = machine.create_metadata()
    assert machine.header.code_name == code and not meta['sample_slots']
    assert count <= min(machine.header.max_voices, meta['info']['max_voices'])
    voices = [machine.create_voice(i) for i in range(count)]
    machine.apply_defaults(voices)
    patch, extra = decode_patch((root/'Patches'/code/(name+'.patch')).read_bytes())
    saved = [param['value'] for param in patch['params']]
    same = patch['instrumentTypeId'] == machine.header.type_id_play_tracker
    ok, values, resets = firmware_deserialize(firmware_params(meta), saved, same)
    assert ok and not extra and not resets, (code, name, resets)
    for pid in meta['params']:
        machine.set_param(voices, pid, values[pid])
    return machine, voices


def turntable(root, image):
    deck = Deck(image)
    assert deck.m.header.code_name == 'CUTS' and deck.meta['info']['max_voices'] == 1
    load(deck, root/'Patches/CUTS'/(RECORD+'.patch'), root/'Samples/CUTS')
    deck.set(Feel=1, Vinyl=1, Needle=1, Preamp=1)
    for name in ('Feel', 'Vinyl', 'Needle', 'Preamp'):
        assert deck.m.patch_values[deck.ids[name]] == deck.meta['params'][deck.ids[name]]['max']
    return deck.m, [deck.voice]


@contextmanager
def meter(machine):
    allocations = machine.arena.alloc_calls
    hook = machine.uc.hook_add(UC_HOOK_BLOCK, machine._on_block, begin=machine.arena_base,
                               end=machine.arena_base + ARENA_SIZE - 1)
    machine.uc.ctl_flush_tb()
    machine.count_instructions = True
    try:
        yield
    finally:
        machine.count_instructions = False
        machine.uc.hook_del(hook)
        machine.uc.ctl_flush_tb()
    assert machine.arena.alloc_calls == allocations, 'allocation in playback'
    assert not machine.violations and not machine.forbidden_calls, machine.header.code_name


def render_part(machine, voices, beats, chord=None):
    """Strike the chord on step 1, replace the scratch every four steps."""
    machine.set_tempo(120)
    costs, digest = [], sha256()
    channels = machine.header.output_channels
    assert channels in (1, 2)
    previous = None
    with meter(machine):
        for beat in range(beats):
            notes = chord or (GESTURES[beat % len(GESTURES)],)
            peaks = [0.] * len(voices)
            bus_peak = 0.
            # Use absolute boundaries to avoid accumulating block rounding errors.
            start = len(costs)
            end = math.ceil((beat + 1) * RATE / (2 * BLOCK_SIZE))
            for block in range(start, end):
                machine.instructions = 0
                if block == start and (not chord or beat % len(GESTURES) == 0):
                    # CE sends OFF on the same track before each replacement.
                    for i, (v, note) in enumerate(zip(voices, notes, strict=True)):
                        if previous:
                            machine.note_off(v, previous[i])
                        machine.note_on(v, note, 100)
                    previous = notes
                mix = [array('f', [0.]) * BLOCK_SIZE for _ in range(2)]
                for i, v in enumerate(voices):
                    assert machine.is_active(v), (machine.header.code_name, block, i, 'inactive')
                    for c, samples in enumerate(machine.render(v)[:channels]):
                        assert all(map(math.isfinite, samples))
                        peaks[i] = max(peaks[i], max(map(abs, samples)))
                        for j, x in enumerate(samples):
                            mix[c][j] += x
                # InstrumentImpl runs the post-processor once, on voice zero.
                for samples in machine.post_process(voices[0], *mix)[:channels]:
                    assert all(map(math.isfinite, samples))
                    bus_peak = max(bus_peak, max(map(abs, samples)))
                    digest.update(FRAME.pack(*samples))
                assert machine.instructions > 0
                costs.append(machine.instructions)
            assert min(peaks) > 1e-6 and bus_peak > 1e-6, (machine.header.code_name, beat, peaks, bus_peak)
    return dict(instructions=costs, audio=digest.hexdigest(), voices=len(voices))


def stats(counts):
    return dict(mean=statistics.mean(counts), p95=sorted(counts)[math.ceil(.95*len(counts))-1],
                peak=max(counts), peak_block=counts.index(max(counts)))


def combined(parts):
    assert [part['voices'] for part in parts] == [4, 3, 1]
    rows = zip(*(part['instructions'] for part in parts), strict=True)
    return stats([sum(row) for row in rows])


def run(root, candidate, bars):
    beats = bars * len(GESTURES)
    parts, totals = {}, {}
    images = {'installed': root/'CUTS.psyn'}
    if candidate:
        images['candidate'] = candidate
    for label, image in images.items():
        part = render_part(*turntable(root, image), beats)
        if parts:
            assert part['audio'] == parts['installed']['audio'], 'CUTS audio changed'
        parts[label] = part
    files = dict(images)
    files['record'] = root/'Samples/CUTS'/(RECORD+'.wav')
    files['scratch_patch'] = root/'Patches/CUTS'/(RECORD+'.patch')
    for pair in PAIRS:
        names = [code for code, _ in pair]
        for (code, name), chord in zip(pair, CHORDS, strict=True):
            parts[code] = render_part(*accompaniment(root, code, name, len(chord)), beats, chord)
            files[code] = root/(code+'.psyn')
            files[code+'_patch'] = root/'Patches'/code/(name+'.patch')
        for label in images:
            key = '+'.join([*names, label])
            totals[key] = combined([parts[n] for n in [*names, label]])
    return dict(bars=bars, bpm=120, blocks=len(parts['installed']['instructions']),
                sha256={k: sha256(p.read_bytes()).hexdigest() for k, p in files.items()},
                totals=totals, parts=parts)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('synths', type=Path, help='Tracker System/Synths directory')
    parser.add_argument('--candidate', type=Path, help='additional CUTS.psyn for exact comparison')
    parser.add_argument('--bars', type=int, default=2)
    args = parser.parse_args()
    if args.bars < 1:
        parser.error('need at least one bar')
    print(json.dumps(run(args.synths, args.candidate, args.bars)))
