"""Packed BOW checks. Run from the repo root with the Tracker venv, after make -C bow.

--assign-only never sends MIDI or renders. Counts in blocks.json are render + post,
not cycles. The optional reference is a previous summary.json, not a new render.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from tempfile import TemporaryDirectory
import json
from math import isfinite, sqrt
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from emu.abi import ARENA_SIZE, BLOCK_SIZE, FLAG_IDLE_SLEEP, SAMPLE_RATE, UC_HOOK_BLOCK
from emu.firmware import firmware_params, firmware_deserialize
from emu.machine import Machine

FIRST, SECOND = (48, 55, 64), (50, 57, 65)
PHASES = {'attack': (0, 1), 'held': (1, 64), 'retrigger': (64, 128), 'release': (128, 192)}
CHANNEL = struct.Struct('<128f')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def save(path, data):
    path.write_text(json.dumps(data, allow_nan=False, indent=2) + '\n')
    require(json.loads(path.read_text()) == data, f'bad output: {path}')


def check_machine(m):
    require(not m.violations and not m.forbidden_calls, (m.violations, m.forbidden_calls))


def verify_metadata(m):
    meta = m.metadata
    params = firmware_params(meta)
    require(len(params) == 127 and len(meta['params']) == 126 and len(meta['macros']) == 6,
            'unexpected BOW parameter or macro count')
    require(meta['info']['max_voices'] == 4 and meta['info']['output_channels'] == 2, 'layout')
    flat = meta['flat']
    require(all(len(s['elements']) + (s['name'] == 'Voice') <= 30 for s in flat), 'editor overflow')
    require(sorted(i for s in flat for kind, i in s['elements'] if kind == 1) == list(range(126)),
            'missing or repeated controls')
    for macro in meta['macros'].values():
        require(0 < len(macro['modifiers']) <= 6 and all(0 <= i < 126 for i, _ in macro['modifiers']),
                'invalid saved macro')
    labels = [m.format_param(i, p['default']) for i, p in meta['params'].items()]
    require(all(labels), 'empty default label')
    defaults = [p['default'] for p in params]
    for n in (12, 16, 20, 21, 26, 126):
        for sleep in (0, 1):
            ok, values, _ = firmware_deserialize(params, defaults[:n] + [sleep], True)
            expected = defaults.copy()
            # Former Voice Sleep slot: Model, Width and Division are one-based.
            expected[n] = 1 if n in (12, 16, 21) else sleep
            require(ok and values == expected, f'patch prefix {n}, sleep {sleep}')
    return sha256(json.dumps([meta, labels], sort_keys=True).encode()).hexdigest()


def assign(image, count, pre_alloc=0):
    m = Machine(str(image), pre_alloc=pre_alloc)
    h = m.header
    require((h.code_name, h.patch_folder, h.type_id_play_tracker, h.default_voices, h.max_voices,
             h.output_channels) == ('BOW', 'BOW', 713, 2, 4, 2), 'wrong plugin')
    require(h.flags == FLAG_IDLE_SLEEP, 'unexpected plugin capabilities')
    require(not m.reloc_stats['skipped'], 'skipped relocation')
    m.set_tempo(120)
    reserved = pre_alloc + 32 if pre_alloc else 0
    info = {'voices': count, 'reserved_bytes': reserved, 'image_base': hex(m.image_base),
            'entry_stack': m.stack_high_water(), 'after_entry': m.arena.used() - reserved}
    # CE temporarily creates one voice on each of the first three sorted types
    # before applying project settings. Alternatively simulate a reload/re-prime.
    m.reset_stack_watermark()
    first = m.create_metadata(0 if pre_alloc else m.host_patch)
    if not pre_alloc:
        boot_voice = m.create_voice(0)
        m.apply_defaults([boot_voice])
        m.destroy_voice(boot_voice)
        m.patch_values.clear()
    info['priming_stack'] = m.stack_high_water()
    m.reset_stack_watermark()
    require(first == m.create_metadata(), 'metadata changed on second creation')
    info.update(metadata_stack=m.stack_high_water(), after_metadata=m.arena.used() - reserved,
                metadata_peak=m.arena.peak - reserved)
    m.reset_stack_watermark()
    voices = [m.create_voice(i) for i in range(count)]
    m.apply_defaults(voices)  # CE consumes injected Voice Sleep itself.
    require(len(m.patch_values) == 126 and not any(map(m.is_active, voices)), 'bad initial state')
    info.update(voice_init_stack=m.stack_high_water(), after_defaults=m.arena.used() - reserved)
    m.reset_stack_watermark()
    info['metadata_sha256'] = verify_metadata(m)
    info.update(format_stack=m.stack_high_water(), arena_peak=m.arena.peak - reserved)
    check_machine(m)
    return m, voices, info


def dispose(m, voices, info):
    for voice in voices:
        m.destroy_voice(voice)
    require(m.arena.used() - info['reserved_bytes'] == info['after_metadata'], 'leaked voice memory')
    check_machine(m)


def mix(channels):
    # Round each addition to float32, as in InstrumentImpl::renderAudioBuffer.
    result = channels[0]
    for channel in channels[1:]:
        result = CHANNEL.unpack(CHANNEL.pack(*(x+y for x, y in zip(result, channel))))
    return result


def rms(values):
    return sqrt(sum(x*x for x in values) / len(values))


def validate_audio(channels):
    require(all(isfinite(x) for ch in channels for x in ch), 'nonfinite audio')
    require(all(rms(ch) > .001 and max(ch) > min(ch) for ch in channels), 'silent or DC lane')
    require(len(set(map(tuple, channels))) == len(channels), 'duplicated lanes')


def negative_controls():
    wave = [.25, -.25] * 64
    for inputs in [([0.] * 128,), ([.25] * 128,), (wave, wave), ([float('nan')],)]:
        try:
            validate_audio(inputs)
        except ValueError:
            continue
        raise ValueError('audio check accepted invalid output')


def pitch_check(lane, note):
    # First strong peak, as in test.cpp::fundamental. Searching only near the
    # requested period also accepts every octave above the requested key.
    expected = SAMPLE_RATE / (440 * 2**((note-69)/12))
    def correlation(lag):
        xy = energy = 0.
        for i in range(1100, len(lane), 3):  # fixed window for all lags
            x, y = lane[i], lane[i-lag]
            xy += x*y
            energy += x*x + y*y
        return 2 * xy / (energy + 1.e-18)
    a, b = correlation(7), correlation(8)
    for lag in range(8, 1100):
        c = correlation(lag + 1)
        if b > .86 and b > a and b >= c:
            require(abs(lag/expected - 1) < .045, f'wrong pitch: MIDI {note}, lag {lag}')
            return lag
        a, b = b, c
    raise ValueError(f'no stable pitch for MIDI {note}')


def lane_check(m, voices, notes):
    for i, voice in enumerate(voices):
        for j, note in enumerate(notes):
            held = m.audio('voice_handles_note', [voice, note]) & 255
            require(held == (i == j), 'note not independently held')


def peak(values, start=0, end=192):
    index = max(range(start, end), key=values.__getitem__)
    return {'block': index, 'instructions': values[index]}


def playback(image, count, out):
    m, voices, info = assign(image, count)
    before = m.arena.alloc_calls
    m.reset_stack_watermark()
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.image_base,
                         end=m.image_base + m.header.code_size - 1)
    m.uc.ctl_flush_tb()
    lanes = [[] for _ in voices]
    left, right, counts, post, midi, renders = [], [], [], [], [], []
    for block in range(192):
        m.instructions = 0
        if block in (64, 128):
            for v, note in zip(voices, FIRST if block == 64 else SECOND):
                m.note_off(v, note)
        if block in (0, 64):
            for v, note in zip(voices, FIRST if block == 0 else SECOND):
                m.note_on(v, note, 100)
        midi.append(m.instructions)
        if block in (0, 64):
            lane_check(m, voices, FIRST if block == 0 else SECOND)
        if block == 128:
            require(not any(m.audio('voice_handles_any_note', [v]) & 255 for v in voices), 'stuck key')
        require(all(map(m.is_active, voices)), f'early sleep at {block}')
        audio, costs = [], []
        for v, lane in zip(voices, lanes):
            m.instructions = 0
            l, r = m.render(v)
            costs.append(m.instructions)
            require(all(isfinite(x) and abs(x) <= .8 for x in l + r), 'voice bounds')
            lane.extend(l)
            audio.append((l, r))
        renders.append(costs)
        m.instructions = 0
        l, r = m.post_process(voices[0], *(mix(group) for group in zip(*audio)))
        post.append(m.instructions)
        counts.append(sum(costs) + post[-1])
        left.extend(l)
        right.extend(r)
    m.uc.hook_del(hook)
    m.uc.ctl_flush_tb()
    m.count_instructions = False
    stack = m.stack_high_water()
    require(min(min(row) for row in renders) > 0, 'render counter missing')
    require(all(post) == bool(m.api['voice_render_post_process']), 'post counter mismatch')
    validate_audio([left, right])
    windows, lags = {}, {}
    for start, end in [(32, 64), (96, 128), (160, 192)]:
        segment = [lane[start*128:end*128] for lane in lanes]
        validate_audio(segment)
        windows[str(start)] = [rms(ch) for ch in segment]
        if start < 128:
            notes = FIRST if start == 32 else SECOND
            lags[str(start)] = [pitch_check(ch, note) for ch, note in zip(segment, notes)]
    # Default 350 ms release lasts beyond the measured clip. Check it separately.
    for _ in range(128):
        for voice in voices:
            if m.is_active(voice):
                m.render(voice)
    require(not any(map(m.is_active, voices)), 'release never slept')
    require(before == m.arena.alloc_calls, 'audio allocated')
    dispose(m, voices, info)
    raw = struct.pack(f'<{len(left)*2}f', *(x for pair in zip(left, right) for x in pair))
    (out / f'mix{count}.f32le').write_bytes(raw)
    save(out / ('blocks.json' if count == 3 else 'blocks2.json'), counts)
    save(out / f'with-midi{count}.json', [x+y for x, y in zip(counts, midi)])
    save(out / f'detail{count}.json', {'render': renders, 'post': post, 'midi': midi})
    return {'peak': peak(counts), 'phases': {k: peak(counts, a, b) for k, (a, b) in PHASES.items()},
            'midi': {str(i): midi[i] for i in (0, 64, 128)}, 'max_post': max(post),
            'with_midi': peak([x+y for x, y in zip(counts, midi)]), 'audio_stack': stack,
            'rms': rms(left + right), 'abs_peak': max(map(abs, left + right)), 'lane_rms': windows,
            'period_samples': lags, 'pcm_sha256': sha256(raw).hexdigest(), 'assignment': info}


@contextmanager
def stage_run(out, reference):
    if reference:
        baseline = reference.resolve().parent
        require(not (out.resolve().is_relative_to(baseline) or baseline.is_relative_to(out.resolve())),
                'output and reference directories overlap')
    require(not out.exists() and not out.is_symlink(), f'choose a new output directory: {out}')
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix='.bow-') as tmp:
        yield Path(tmp)
        Path(tmp).rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, default=ROOT/'build/bow/BOW.psyn')
    parser.add_argument('--out', type=Path, help='New directory, outside the reference tree')
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--assign-only', action='store_true')
    args = parser.parse_args()
    require((SAMPLE_RATE, BLOCK_SIZE, ARENA_SIZE) == (44100, 128, 1966080), 'unexpected CE ABI')
    require(not (args.assign_only and args.reference), 'assignment cannot compare playback')
    out = args.out or ROOT/'build/bow'/('assignment' if args.assign_only else 'triad')
    with stage_run(out, args.reference) as stage:
        result = run(args, stage)
    print(result)


def run(args, out):
    data = args.image.read_bytes()
    report = {'image_sha256': sha256(data).hexdigest(), 'packed_bytes': len(data)}
    if args.backup:
        with ZipFile(args.backup) as z:
            backup = z.read('System/Synths/BOW.psyn')
        report['backup_sha256'] = sha256(backup).hexdigest()
        require(data == backup, 'packed image differs from backup')
    if args.assign_only:
        checks = []
        for reserve in (0, 1048576):
            for count in range(5):
                m, voices, info = assign(args.image, count, reserve)
                dispose(m, voices, info)
                checks.append(info)
        report.update(checks=checks, image_bytes=m.header.total_mem_size, relocations=m.reloc_stats)
        save(out/'assignment.json', report)
        return (f'PASS assignment only: {len(checks)} resets of the emulated device, no MIDI or render')
    negative_controls()
    reference = json.loads(args.reference.read_text()) if args.reference else None
    for n in (3, 2):
        result = playback(args.image, n, out)
        if reference is not None:
            ref = reference[str(n)]
            require(result['pcm_sha256'] == ref['pcm_sha256'], 'default audio differs')
            require(result['assignment']['metadata_sha256'] == ref['assignment']['metadata_sha256'],
                    'metadata differs')
        report[str(n)] = result
    save(out/'summary.json', report)
    return json.dumps({'checks': 1, 'peak3': report['3']['peak']['instructions'],
                      'peak2': report['2']['peak']['instructions'],
                      'arena3': report['3']['assignment']['arena_peak'],
                      'worst_cases': report['3']['phases']})


if __name__ == '__main__':
    main()
