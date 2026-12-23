"""Build Human M1 and compare packed audio to the archived plugin. See --help."""
import argparse
import cmath
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from triad_render import BANK, BLOCK_SIZE, CHORDS, FRAMES, ROOT, SAMPLE_RATE, WINDOW, render

DEPS = Path.home() / 'projects/Tracker'
CE = Path.home() / 'Downloads/tracker-ce-src'
ARCHIVE = Path.home() / 'Tracker Backups/Factory-boot-20261222-203652/before.zip'
REFERENCE = 'eb05baa4c6ba32103248fe8b146297dba88644875154360954b155ce29536b11'
PEAK_LIMIT = 1e-4
BLOCK_LIMIT = 10**(-90/20)
REL_LIMIT = 10**(-70/20)


def build(out):
    subprocess.run(['make', '-sB', '-C', str(ROOT / 'tines'), f'DEPS={DEPS}',
                    f'CE={CE}', f'OUT={out}', 'TINES_FLAGS=-DTINES_HUMAN_M1', 'all'],
                   stdout=sys.stderr, check=True)
    return out / 'TINES.psyn'


def rms(samples):
    return math.sqrt(sum(x*x for x in samples) / len(samples))


def check_note(samples, note):
    freq = 440 * 2 ** ((note - 69) / 12)
    period = round(SAMPLE_RATE / freq)
    level = rms(samples)
    assert level > .001 and min(samples) < 0 < max(samples), (note, 'missing tone')
    error = rms([x-y for x, y in zip(samples, samples[period:])]) / level
    # A harmonic also repeats at this period. Require energy at the actual
    # fundamental, stronger than either neighbouring semitone.
    def magnitude(offset):
        step = -2j * math.pi * freq * 2**(offset/12) / SAMPLE_RATE
        return abs(sum(x * cmath.exp(step*i) for i, x in enumerate(samples))) / len(samples)
    fundamental = magnitude(0)
    assert error < .5 and fundamental > max(.1*level, magnitude(-1), magnitude(1)), (note, error, fundamental)
    return dict(note=note, rms=level, period_error=error, fundamental=fundamental)


def compare(reference, candidate):
    peak = block_rms = noise = power = 0
    worst = -1
    exact = True
    for i, (a, b) in enumerate(zip(reference, candidate, strict=True)):
        assert len(a) == len(b) == BLOCK_SIZE
        exact &= FRAMES.pack(*a) == FRAMES.pack(*b)
        error = [x-y for x, y in zip(a, b)]
        assert all(math.isfinite(x) for x in error)
        p = max(map(abs, error))
        if p > peak:
            peak, worst = p, i
        e = sum(x*x for x in error)
        block_rms = max(block_rms, math.sqrt(e/BLOCK_SIZE))
        noise += e
        power += sum(x*x for x in a)
    assert reference
    relative = math.sqrt(noise/power) if power else int(noise != 0)
    return dict(max_error=peak, max_block_rms=block_rms, max_relative_rms=relative,
                block=worst, exact=exact,
                ok=peak <= PEAK_LIMIT and block_rms <= BLOCK_LIMIT and relative <= REL_LIMIT)


def save(out, name, value):
    (out / name).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def summarize(capture, n, out):
    rows = capture.rows
    assert len(rows) == WINDOW
    assert all(r['callbacks'] == r['render_post'] + r['midi'] + r['activity'] for r in rows)
    suffix = '' if n == 3 else '-2'
    save(out, f'detail-{n}.json', rows)
    save(out, f'blocks{suffix}.json', [r['render_post'] for r in rows])
    save(out, f'callbacks{suffix}.json', [r['callbacks'] for r in rows])
    phases = {'attack': [0], 'held': [*range(1, 64), *range(65, 128)],
              'retrigger': [64], 'release': range(128, WINDOW)}
    peaks = {}
    for phase, indices in phases.items():
        i = max(indices, key=lambda k: rows[k]['render_post'])
        peaks[phase] = dict(block=i, **rows[i])
    streams = capture.streams
    notes = [check_note([x for block in streams[2*i][start+16:start+64] for x in block], note)
             for start, chord in zip((0, 64), CHORDS) for i, note in enumerate(chord[:n])]
    assert all(abs(x) < 1 for ch in streams for frame in ch for x in frame)
    output = [x for pair in zip(streams[-2][:WINDOW], streams[-1][:WINDOW])
              for channel in pair for x in channel]
    held = rms(output[96*2*BLOCK_SIZE:128*2*BLOCK_SIZE])
    tail = rms(output[176*2*BLOCK_SIZE:])
    assert held > .001 and 0 < tail < held
    audio = dict(peak=max(map(abs, output)), rms=rms(output), held_rms=held,
                 tail_rms=tail, notes=notes, asleep_by_block=capture.sleeps)
    return dict(peaks=peaks, memory=capture.memory, audio=audio)


def evaluate(reference, image, out):
    report = dict(sha256=sha256(image.read_bytes()).hexdigest(), backup_sha256=REFERENCE)
    metrics = dict(audio_ok=1, realtime_ok=1)
    errors = []
    assert len(BANK) == 24 and BLOCK_SIZE == 128 and SAMPLE_RATE == 44100
    cases = [(3, None, False), (2, None, False), (3, None, True)]
    cases.extend((3, i, False) for i in range(len(BANK)))
    for n, index, wet in cases:
        name = BANK[index][0] if index is not None else ('wet' if wet else f'default-{n}')
        a = render(reference, n, preset=index, wet=wet, measure=wet)
        b = render(image, n, preset=index, wet=wet, measure=index is None)
        assert a.metadata == b.metadata and a.sleeps == b.sleeps, name
        for i, (x, y) in enumerate(zip(a.streams, b.streams, strict=True)):
            errors.append(dict(case=name, stream=i, **compare(x, y)))
        if index is not None:
            continue
        if wet:
            save(out, 'wet.json', dict(before=[r['render_post'] for r in a.rows],
                                       after=[r['render_post'] for r in b.rows]))
            metrics['wet_peak3'] = max(r['render_post'] for r in b.rows)
            continue
        report[str(n)] = summarize(b, n, out)
        metrics[f'peak{n}'] = max(r['render_post'] for r in b.rows)
        if n == 3:
            peaks = report['3']['peaks']
            metrics.update(arena3=b.memory['arena'], stack3=b.memory['audio_stack'],
                           held3=peaks['held']['render_post'], post3=max(r['post'] for r in b.rows),
                           release3=peaks['release']['render_post'])
            metrics['worst_cases'] = [dict(block=i, **b.rows[i]) for i in
                                      sorted(range(WINDOW), key=lambda i: -b.rows[i]['render_post'])[:3]]
    metrics['residual_ok'] = int(all(r['ok'] for r in errors))
    metrics['exact'] = int(all(r['exact'] for r in errors))
    for key in ('max_error', 'max_block_rms', 'max_relative_rms'):
        metrics[key] = max(r[key] for r in errors)
    save(out, 'summary.json', dict(report, metrics=metrics, errors=errors))
    return metrics


def main():
    if not __debug__:
        raise RuntimeError('Benchmark requires assertions')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--exact', action='store_true', help='also require bit-identical samples')
    cli.add_argument('--out', type=Path, default=ROOT / 'build/precision')
    args = cli.parse_args()
    with ZipFile(ARCHIVE) as z:
        blob = z.read('System/Synths/TINES.psyn')
    assert sha256(blob).hexdigest() == REFERENCE
    args.out.mkdir(parents=True, exist_ok=True)
    # Do not replace the last passing image or traces with a failed candidate.
    with TemporaryDirectory(dir=args.out) as tmp:
        out = Path(tmp).resolve()
        reference = out / 'backup.psyn'
        reference.write_bytes(blob)
        metrics = evaluate(reference, build(out), out)
        print(json.dumps(metrics, allow_nan=False))
        required = ['audio_ok', 'realtime_ok', 'residual_ok']
        if args.exact:
            required.append('exact')
        if not all(metrics[k] for k in required):
            return 1
        for f in out.iterdir():
            f.replace(args.out / f.name)
    return 0


if __name__ == '__main__':
    sys.exit(main())
