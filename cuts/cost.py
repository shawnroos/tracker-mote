"""CUTS packed ARM comparison. Unicorn block counts are not CPU cycles.

Use the unmodified revised bank as both the WAV/patch source and the reference
engine. The timed interval covers MIDI, final parameter notifications, isActive,
render and part post-processing, not file loading, the mixer, UI or other parts.
"""
from array import array
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import statistics
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from audition import Deck, RATE
from bank import load
from emu.abi import ARENA_SIZE, BLOCK_SIZE, UC_HOOK_BLOCK

BANK = '4a76ee807c6d28b1e09cb030bb2ce66b7bc69e7625bfafa4b115167ea9ea2640'
ENGINE = '322b7b9cf9d66aeeaa767491e59398b4349abe796365ab47e4e5a2c76ced990b'
FRAME = struct.Struct(f'<{BLOCK_SIZE}f')
# Disjoint patch sets. Each record is played three times, across different pads.
SELECTION = (1, 2, 4, 6, 7, 13, 9, 10, 12, 14, 19, 17, 18, 21, 26, 30)
CONFIRMATION = (3, 5, 8, 11, 15, 16, 20, 23, 24, 22, 27, 28, 29, 25, 31, 32)
assert set(SELECTION + CONFIRMATION) == set(range(1, 33))


@dataclass(frozen=True)
class Case:
    record: int
    note: int
    release: int
    tempo: int
    stereo: bool = False
    transient: bool = False

    @property
    def name(self):
        return f'{self.record:02}/{self.note}/' + ('hold' if self.release else 'tap') + ('/stereo' if self.stereo else '')


def cases(split):
    confirm = split == 'confirmation'
    records = CONFIRMATION if confirm else SELECTION
    bpm = 137 if confirm else 120
    for i in range(48):
        key = 60 + (i * 7 + 5 if confirm else i) % 24
        if i in (5, 17, 27, 40):
            key += 24  # Include the entire playback tail on four exits.
        yield Case(records[i % 16], key, (123 if confirm else 98) if i >= 24 else 0, bpm)
    # Stereo is a safety/control workload, not the mono factory mix. Include
    # an upper transient exit with a deliberately long search on a flat signal.
    for n, key in enumerate((66, 81, 84) if confirm else (68, 70, 90)):
        yield Case(records[(1 if confirm else 0) + n], key, 72 if confirm else 91, bpm, True, n == 2)


def prepare(image, root, record, case):
    deck = Deck(image)
    name = record['name']
    pcm = load(deck, root/'Patches/CUTS'/(name+'.patch'), root/'Samples/CUTS')
    deck.m.set_tempo(case.tempo)
    if case.stereo:
        if case.transient:
            stereo = struct.pack('<hh', 9000, -7000) * RATE
            deck.set(Exit=2)
        else:
            mono = array('h', pcm)
            stereo = array('h', [0]) * (2 * len(mono))
            stereo[::2], stereo[1::2] = mono, mono[::-1]
            stereo = stereo.tobytes()
        deck.m.set_sample(stereo, 2, RATE)
    return deck


def events(deck, case, block):
    m, v = deck.m, deck.voice
    if block == 0:
        m.note_on(v, case.note, 110 if case.tempo == 120 else 97)
    if block == case.release:
        m.note_off(v, case.note)
    if case.release and block < case.release and block % 8 == 4:
        # Sweep Travel and Space like bipolar step effects during a hold.
        u = block / case.release - .5
        for name, delta in [('Travel', 1.5*u), ('Space', -.36*u)]:
            pid = deck.ids[name]
            p = deck.meta['params'][pid]
            value = max(p['min'], min(p['max'], m.patch_values[pid] + delta))
            m.notify_final([v], pid, value)


def perform(deck, case, mute=False):
    m, v = deck.m, deck.voice
    if mute:
        deck.set(Volume=0)
    digest = sha256()
    counts = []
    peak = 0.
    allocs = m.arena.alloc_calls
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + ARENA_SIZE - 1)
    m.uc.ctl_flush_tb()
    m.count_instructions = True
    try:
        for block in range(6*RATE//BLOCK_SIZE):
            m.instructions = 0
            events(deck, case, block)
            if not m.is_active(v):
                break
            left, right = m.post_process(v, *m.render(v))
            assert m.instructions > 0 and all(-1 <= x <= 1 for x in left + right), case.name
            counts.append(m.instructions)
            peak = max(peak, max(map(abs, left)), max(map(abs, right)))
            digest.update(FRAME.pack(*left))
            digest.update(FRAME.pack(*right))
        else:
            raise ValueError('Voice did not sleep: ' + case.name)
    finally:
        m.count_instructions = False
        m.uc.hook_del(hook)
        m.uc.ctl_flush_tb()
    assert len(counts) > case.release and (peak == 0 if mute else peak > 0), case.name
    return dict(name=case.name, counts=counts, audio=digest.hexdigest(),
                allocations=m.arena.alloc_calls-allocs,
                violations=len(m.violations)+len(m.forbidden_calls))


def run(image, root, records, schedule):
    results = {}
    for case in schedule:
        record = records[case.record-1]
        assert case.name not in results
        deck = prepare(image, root, record, case)
        row = perform(deck, case)
        row['group'] = 'stereo' if case.stereo else ('dry' if record['gear'] == 'Studio' else 'wear')
        results[case.name] = row
    return results


def stats(rows, group=None):
    values = sorted(n for row in rows.values()
                    if (row['group'] == group if group else row['group'] != 'stereo')
                    for n in row['counts'])
    return dict(blocks=len(values), mean=statistics.mean(values),
                p95=values[math.ceil(.95*len(values))-1], peak=values[-1])


def matches(a, b):
    return a['audio'] == b['audio'] and len(a['counts']) == len(b['counts'])


def report(reference, trial):
    score = {}
    for name, group in [('mono', None), ('dry', 'dry'), ('wear', 'wear'), ('stereo', 'stereo')]:
        baseline, current = stats(reference, group), stats(trial, group)
        score[name] = current
        mean_key = 'mean_block_cost_pct' if not group else name+'_mean_cost_pct'
        score[mean_key] = 100 * (current['mean'] / baseline['mean'])
        score[name+'_peak_pct'] = 100 * (current['peak'] / baseline['peak'])
    score['peak_block_cost_pct'] = max(score[k+'_peak_pct'] for k in ('mono','dry','wear','stereo'))
    score['timed_blocks'] = sum(len(r['counts']) for r in trial.values())
    score['missing_cases'] = len(reference.keys() ^ trial.keys())
    score['mismatches'] = [k for k, r in reference.items() if k not in trial or not matches(r, trial[k])]
    score['matched_audio_pct'] = 100*(len(reference)-len(score['mismatches']))/len(reference)
    score['audio_allocations'] = sum(r['allocations'] for r in trial.values())
    score['host_violations'] = sum(r['violations'] for r in trial.values())
    worst = sorted(trial.values(), key=lambda r: max(r['counts']), reverse=True)[:6]
    score['worst_cases'] = [dict(id=r['name'], group=r['group'], peak=max(r['counts']),
                                 block=r['counts'].index(max(r['counts']))) for r in worst]
    return score


def probe(image, root, records):
    case = next(cases('selection'))
    good = perform(prepare(image, root, records[case.record-1], case), case)
    silent = perform(prepare(image, root, records[case.record-1], case), case, mute=True)
    assert not matches(good, silent)
    assert not matches(good, dict(good, counts=good['counts'][:-1]))
    assert sum(good['counts']) > len(good['counts'])*BLOCK_SIZE
    return dict(rejects_silence=True, rejects_shortened_lifetime=True,
                blocks=len(good['counts']), valid=good['audio'], muted=silent['audio'])


def main(image, split):
    assert split in ('selection', 'confirmation', 'probe') and RATE == 44100 and BLOCK_SIZE == 128
    path = Path(os.environ.get('CUTS_BANK', Path.home()/'projects/Tracker/.worktrees/feat/cuts/build/cuts/crate/repress/CUTS-32.zip'))
    assert sha256(path.read_bytes()).hexdigest() == BANK
    with TemporaryDirectory() as directory, ZipFile(path) as z:
        z.extractall(directory)
        root = Path(directory)/'System/Synths'
        original = root/'CUTS.psyn'
        assert sha256(original.read_bytes()).hexdigest() == ENGINE
        records = json.loads(z.read('bank.json'))
        if split == 'probe':
            return probe(original, root, records)
        schedule = list(cases(split))
        assert len(schedule) == 51
        reference = run(original, root, records, schedule)
        assert not any(r['allocations'] or r['violations'] for r in reference.values())
        trial = run(image, root, records, schedule)
        result = report(reference, trial)
        result['image'] = sha256(image.read_bytes()).hexdigest()
        result['split'] = split
        result['cases_measured'] = len(trial)
        result['trace_hash'] = sha256(json.dumps(trial,sort_keys=True).encode()).hexdigest()
        dest = image.parent/f'cost-{split}.json'
        dest.write_text(json.dumps(trial))
        return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    print(json.dumps(main(Path(sys.argv[1]), sys.argv[2])))
