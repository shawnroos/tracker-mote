"""Packed Human M1 benchmark. From the checkout root, inside a machine slot:
~/projects/Tracker/.venv/bin/python -B tines/triad.py

blocks.json = voice renders + one part post-process, not cycles. The separate
callback totals also include plugin MIDI and isActive calls, never host costs.
"""
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from emu.abi import BLOCK_SIZE, SAMPLE_RATE, UC_HOOK_BLOCK
from emu.machine import Machine

OUT = ROOT / 'build/triad'
DEPS = Path.home() / 'projects/Tracker'
CE = Path.home() / 'Downloads/tracker-ce-src'
ARCHIVE = Path.home() / 'Tracker Backups/Factory-boot-20261222-203652/before.zip'
REFERENCE = 'eb05baa4c6ba32103248fe8b146297dba88644875154360954b155ce29536b11'
CHORDS = ((48, 55, 64), (50, 57, 65))
FRAMES = struct.Struct('<128f')
SILENCE = (0.,) * 128


def build():
    subprocess.run(['make', '-sB', '-C', str(ROOT / 'tines'), f'DEPS={DEPS}',
                    f'CE={CE}', f'OUT={OUT}', 'TINES_FLAGS=-DTINES_HUMAN_M1', 'all'],
                   stdout=sys.stderr, check=True)
    return OUT / 'TINES.psyn'


def rms(samples):
    return math.sqrt(sum(x*x for x in samples) / len(samples))


def check_note(samples, note):
    # Exclude the hammer transient; require both periodicity and signal.
    freq = 440 * 2 ** ((note - 69) / 12)
    period = round(SAMPLE_RATE / freq)
    level = rms(samples)
    assert level > .001, (note, 'silent voice')
    error = rms([x-y for x, y in zip(samples, samples[period:])]) / level
    assert error < .5 and min(samples) < 0 < max(samples), (note, level, error)
    return dict(note=note, rms=level, period_error=error)


def probe():
    assert __debug__ and BLOCK_SIZE == 128 and SAMPLE_RATE == 44100
    tone = [math.sin(i * 2 * math.pi * 440 / SAMPLE_RATE) for i in range(4096)]
    check_note(tone, 69)
    for bad in ([0.] * 4096, [.1] * 4096, tone):
        try:
            check_note(bad, 60)
        except AssertionError:
            continue
        raise RuntimeError('audio check accepted silence, DC or wrong note')


def mix(buffers):
    # CE adds successive voices in float32, not a Python double accumulator.
    result = buffers[0]
    for pair in buffers[1:]:
        result = tuple(FRAMES.unpack(FRAMES.pack(*(x+y for x, y in zip(a, b))))
                       for a, b in zip(result, pair))
    return result


def peak(rows, indices):
    i = max(indices, key=lambda k: rows[k]['render_post'])
    return dict(block=i, **rows[i])


def run(path, count, measure=True):
    m = Machine(path)
    h = m.header
    assert h.code_name == h.display_name == h.patch_folder == 'TINES'
    assert (h.type_id_play_tracker, h.default_voices, h.max_voices, h.output_channels) == (711, 4, 4, 2)
    assert not m.reloc_stats['skipped'] and m.api.get('voice_render_post_process')
    meta = m.create_metadata()
    assert meta['param_count'] == len(m.param_ids()) == 98
    assert meta['macros'][0]['name'] == 'Human'
    m.set_tempo(120)
    before = m.arena.used()
    voices = [m.create_voice(i) for i in range(count)]
    assert len(set(voices)) == count
    m.apply_defaults(voices)
    m.reset_stack_watermark()
    allocations = (m.arena.alloc_calls, m.arena.free_calls)
    if measure:
        m.count_instructions = True
        hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.image_base,
                             end=m.image_base + h.code_size - 1)
        m.uc.ctl_flush_tb()  # include code translated during setup

    rows, output = [], []
    tracks = [[] for _ in voices]
    digest = sha256(json.dumps(meta, sort_keys=True).encode())
    for b in range(192):
        start = m.instructions
        # Release the outgoing keys before replacement or the SDK's held-note
        # stack will bring the first chord back at the final note-off.
        if b in (64, 128):
            for v, note in zip(voices, CHORDS[b // 64 - 1]):
                m.note_off(v, note)
        if b in (0, 64):
            for v, note in zip(voices, CHORDS[b // 64]):
                m.note_on(v, note, 100)
        midi = m.instructions - start
        active = [m.is_active(v) for v in voices]
        assert b >= 128 or all(active), (b, active)
        activity = m.instructions - start - midi
        buffers, renders = [], []
        for v, awake, track in zip(voices, active, tracks):
            mark = m.instructions
            pair = m.render(v) if awake else (SILENCE, SILENCE)
            renders.append(m.instructions - mark)
            assert not measure or not awake or renders[-1] > 0
            for channel in pair:
                assert all(math.isfinite(x) and abs(x) < 1 for x in channel)
                digest.update(FRAMES.pack(*channel))
            track.extend(pair[0])
            buffers.append(pair)
        mark = m.instructions
        stereo = m.post_process(voices[0], *mix(buffers))
        post = m.instructions - mark
        assert not measure or post > 0
        for channel in stereo:
            assert all(math.isfinite(x) and abs(x) < 1 for x in channel)
            digest.update(FRAMES.pack(*channel))
            output.extend(channel)
        rows.append(dict(voices=renders, post=post, render_post=sum(renders)+post,
                         midi=midi, activity=activity, callbacks=m.instructions-start))
    if measure:
        m.uc.hook_del(hook)
        m.uc.ctl_flush_tb()
        m.count_instructions = False
    stack = m.stack_high_water()
    notes = [check_note(track[(start+16)*128:(start+64)*128], note)
             for start, chord in zip((0, 64), CHORDS) for track, note in zip(tracks, chord)]
    held = rms(output[96*256:128*256])
    tail = rms(output[176*256:])
    assert held > .001 and 0 < tail < held, (held, tail)
    # Follow release outside the timed window until each voice sleeps.
    sleeps = []
    for v in voices:
        for b in range(192, 448):
            if not m.is_active(v):
                break
            m.render(v)
        assert not m.is_active(v) and not any(map(any, m.render(v)))
        sleeps.append(b)
    assert allocations == (m.arena.alloc_calls, m.arena.free_calls)
    assert not m.violations and not m.forbidden_calls
    phases = {'attack': [0], 'held': [*range(1, 64), *range(65, 128)],
              'retrigger': [64], 'release': range(128, 192)}
    summary = dict(peaks={k: peak(rows, indices) for k, indices in phases.items()},
                   audio=dict(peak=max(map(abs, output)), rms=rms(output), held_rms=held,
                              tail_rms=tail, notes=notes, asleep_by_block=sleeps),
                   metadata_and_audio_sha256=digest.hexdigest(),
                   memory=dict(packed=path.stat().st_size, image_with_bss=h.total_mem_size,
                               before_voices=before, arena=m.arena.used(), arena_peak=m.arena.peak,
                               audio_stack=stack, realtime_allocations=0))
    return summary, rows


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def main():
    if not __debug__:
        raise RuntimeError('Do not disable benchmark assertions')
    probe()
    with ZipFile(ARCHIVE) as z:
        reference = z.read('System/Synths/TINES.psyn')
    assert sha256(reference).hexdigest() == REFERENCE
    image = build()
    blob = image.read_bytes()
    same = blob == reference
    archived = OUT / 'backup.psyn'
    archived.write_bytes(reference)
    report = dict(sha256=sha256(blob).hexdigest(), backup_sha256=REFERENCE, identical=same)
    metrics = dict(audio_ok=1, realtime_ok=1, matches_reference=1)
    for n, suffix in ((3, ''), (2, '-2')):
        result, rows = run(image, n)
        if not same:
            original, _ = run(archived, n, measure=False)
            if result['metadata_and_audio_sha256'] != original['metadata_and_audio_sha256']:
                metrics['matches_reference'] = 0
        report[str(n)] = result
        blocks = [row['render_post'] for row in rows]
        metrics[f'peak{n}'] = max(blocks)
        if n == 3:
            metrics.update(arena3=result['memory']['arena'], stack3=result['memory']['audio_stack'],
                           held3=result['peaks']['held']['render_post'], post3=max(r['post'] for r in rows),
                           release3=result['peaks']['release']['render_post'])
            metrics['worst_cases'] = [dict(block=i, **rows[i]) for i in
                                      sorted(range(192), key=blocks.__getitem__, reverse=True)[:3]]
        save(f'blocks{suffix}.json', blocks)
        save(f'callbacks{suffix}.json', [row['callbacks'] for row in rows])
        save(f'detail{suffix}.json', rows)
    save('summary.json', dict(report, metrics=metrics))
    print(json.dumps(metrics))


if __name__ == '__main__':
    main()
