"""From repo root: python -B .../precision.py [--validate-old]. No card writes."""
import json
import math
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path.cwd() / 'tines'))
import triad as t
from sounds import SOUNDS
from bent_metal import SOUNDS as METAL

OUT = t.ROOT / 'build/precision'
BANK = SOUNDS + METAL
PEAK_LIMIT = 1e-4
BLOCK_LIMIT = 10**(-90/20)
REL_LIMIT = 10**(-70/20)


def measure(reference, candidate):
    assert len(reference) == len(candidate) == 128
    error = [x-y for x, y in zip(reference, candidate)]
    assert all(math.isfinite(x) for x in error)
    return max(map(abs, error)), sum(x*x for x in error), sum(x*x for x in reference)


def compare(a, b):
    peak = block_rms = noise = power = 0
    worst = -1
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        p, e, s = measure(x, y)
        if p > peak:
            peak, worst = p, i
        block_rms = max(block_rms, math.sqrt(e/128))
        noise += e
        power += s
    assert i > 0
    relative = math.sqrt(noise/power) if power else int(noise != 0)
    return dict(max_error=peak, max_block_rms=block_rms, max_relative_rms=relative,
                block=worst, ok=peak <= PEAK_LIMIT and block_rms <= BLOCK_LIMIT and relative <= REL_LIMIT)


def validate():
    t.probe()
    tone = [tuple(.1*math.sin(.02*i) for i in range(128))] * 2
    assert compare(tone, tone)['ok']
    for bad in ([t.SILENCE]*2, [(0.1,)*128]*2,
                [tone[0], (.001,) + tone[1][1:]], [tuple(x+.00005 for x in ch) for ch in tone]):
        assert not compare(tone, bad)['ok']
    assert not compare([(1e-6,)*128]*2, [t.SILENCE]*2)['ok']


def play(m, n, bank_index=None):
    preset = bank_index is not None
    v = [m.create_voice(i) for i in range(n)]
    m.apply_defaults(v)
    ids = m.param_ids()
    if preset:
        _, _, base, _, pressure = BANK[bank_index]
        for k, value in base.items():
            m.set_param(v, ids[k], value)
        if bank_index % 3 == 0:
            m.set_param(v, ids['Human'], .57)
    m.set_tempo(120)
    allocs = m.arena.alloc_calls, m.arena.free_calls
    streams = [[] for _ in range(2*n + 2)]
    for b in range(192 if preset else 448):
        if preset:
            if b == 0:
                for voice, note, velocity in zip(v, (38, 57, 74), (32, 115, 91)):
                    m.note_on(voice, note, velocity)
            if b == 20:
                for key, delta in pressure.items():
                    m.notify_final([v[1]], ids[key], m.patch_values[ids[key]] + .6*delta)
            if b == 32:
                m.note_off(v[1], 57)
            if b == 48:
                m.note_on(v[1], 61, 85)
            if b == 60:
                for key in ('Chorus', 'Suitcase', 'Squeeze', 'Tape drive', 'Tremolo'):
                    m.set_param(v, ids[key], 0 if base.get(key, 0) else .7)
            if b == 72:
                for voice, note in zip(v, (38, 61, 74)):
                    m.note_off(voice, note)
        else:
            if b in (64, 128):
                for voice, note in zip(v, t.CHORDS[b//64-1]):
                    m.note_off(voice, note)
            if b in (0, 64):
                for voice, note in zip(v, t.CHORDS[b//64]):
                    m.note_on(voice, note, 100)
        pairs = [m.render(voice) if m.is_active(voice) else (t.SILENCE, t.SILENCE) for voice in v]
        pairs.append(m.post_process(v[0], *t.mix(pairs)))
        for i, pair in enumerate(pairs):
            for side, samples in enumerate(pair):
                streams[2*i + side].append(samples)
    assert allocs == (m.arena.alloc_calls, m.arena.free_calls)
    assert not m.forbidden_calls and not m.violations
    return streams


def residual(reference, image, bank):
    results = []
    cases = [(3, None), (2, None)]
    if bank:
        assert len(BANK) == 24
        cases += [(3, i) for i in range(len(BANK))]
    for n, index in cases:
        a, b = t.Machine(reference), t.Machine(image)
        assert a.create_metadata() == b.create_metadata()
        name = f'default-{n}' if index is None else BANK[index][0]
        for i, (x, y) in enumerate(zip(play(a, n, index), play(b, n, index), strict=True)):
            results.append(dict(case=name, stream=i, **compare(x, y)))
    return results


def main():
    if not __debug__:
        raise RuntimeError('Benchmark requires assertions')
    validate()
    t.OUT = OUT
    OUT.mkdir(parents=True, exist_ok=True)
    with ZipFile(t.ARCHIVE) as z:
        blob = z.read('System/Synths/TINES.psyn')
    assert sha256(blob).hexdigest() == t.REFERENCE
    reference = OUT / 'backup.psyn'
    reference.write_bytes(blob)
    old = sys.argv[1:] == ['--validate-old']
    if old:
        image = t.ROOT / 'build/triad/exp3/TINES.psyn'
        assert sha256(image.read_bytes()).hexdigest() == '98670043b6614dad5028a4c94e45c2c715ee271e419f5b79cb3de91a3455d1e6'
    else:
        image = t.build()
    metrics = dict(audio_ok=1, realtime_ok=1, exact=1)
    details = dict(sha256=sha256(image.read_bytes()).hexdigest())
    for n in (3, 2):
        summary, rows = t.run(image, n)
        original, _ = t.run(reference, n, measure=False)
        assert original['audio']['asleep_by_block'] == summary['audio']['asleep_by_block']
        assert all(sum(r['voices']) + r['post'] == r['render_post'] for r in rows)
        metrics['exact'] &= int(summary['metadata_and_audio_sha256'] == original['metadata_and_audio_sha256'])
        metrics[f'peak{n}'] = max(r['render_post'] for r in rows)
        if n == 3:
            metrics.update(arena3=summary['memory']['arena'], stack3=summary['memory']['audio_stack'],
                           held3=summary['peaks']['held']['render_post'], post3=max(r['post'] for r in rows),
                           release3=summary['peaks']['release']['render_post'])
            metrics['worst_cases'] = [dict(block=i, **rows[i]) for i in
                                      sorted(range(len(rows)), key=lambda i: -rows[i]['render_post'])[:3]]
        details[str(n)] = summary
        t.save(('old-' if old else '') + f'detail-{n}.json', rows)
    errors = residual(reference, image, bank=True)
    assert len(errors) == 206
    metrics['residual_ok'] = int(all(r['ok'] for r in errors))
    for key in ('max_error', 'max_block_rms', 'max_relative_rms'):
        metrics[key] = max(r[key] for r in errors)
    metrics['exact'] &= int(metrics['max_error'] == 0)
    t.save(('old-' if old else '') + 'summary.json', dict(details, metrics=metrics, errors=errors))
    print(json.dumps(metrics, allow_nan=False))


if __name__ == '__main__':
    main()
