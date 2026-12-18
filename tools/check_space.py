"""Mote 3: drive the actual Tracker ARM entry points, including post-process."""
from pathlib import Path
import math
import sys

from emu.abi import ARENA_SIZE, BLOCK_SIZE, UC_HOOK_BLOCK
from emu.checks.bounds import check_bounds
from emu.checks.cpu import check_libraries, check_stack, instructions_per_block
from emu.checks.events import check_events
from emu.checks.load import check_load, check_teardown
from emu.checks.metadata import check_editor
from emu.checks.render import check_sample, check_voices
from emu.firmware import firmware_deserialize, firmware_params, tile_labels
from emu.signal import stats
from mote_params import GOLDEN_PARAMS
from psyn_common import Report
from preset_audition import write_wav

SILENCE = (0.,) * BLOCK_SIZE
DESTINATIONS = ['Off', 'Position', 'Size', 'Texture', 'Pitch', 'Density', 'Fine',
                'Pos Random', 'Size Random', 'Pitch Random', 'Jitter', 'Stereo Spread',
                'Scan', 'Cutoff', 'Resonance', 'Amp']


def contract(m, report):
    meta = m.metadata
    labels = [label for label, _, _ in tile_labels(meta['flat'])]
    report.check(labels == ['Samples', 'Grain', 'Filter', 'Reverb', 'Voice', 'LFO 1',
                             'LFO 2', 'Env 1', 'Env 2'] and meta['flat'][0]['elements'][0] == (2, 0)
                 and meta['sample_slots'][0]['name'] == 'Load WAV', 'Samples > Load WAV first; nine tiles')
    report.check(m.header.code_name == 'MOTE3' and m.header.type_id_play_tracker == 78
                 and all(not firmware_deserialize(firmware_params(meta), [0] * n, False)[0]
                         for n in (22, 23, 52, 53)), 'ID 78 and count reject all classic patch layouts')
    rows = [r[1:] for r in GOLDEN_PARAMS[:15]]
    rows.extend([('Reverb Mix', 0, 1, 0), ('Decay', 0, 1, .55), ('Tone', 0, 1, .55),
                 ('Diffusion', 0, 1, .6)])
    rows.extend(r[1:] for r in GOLDEN_PARAMS[19:22])
    for group, start in zip(('LFO 1', 'LFO 2', 'Env 1', 'Env 2'), (22, 28, 34, 43)):
        for i in range(4):
            _, name, lo, hi, default = GOLDEN_PARAMS[start + i]
            rows.append((name, lo, hi, GOLDEN_PARAMS[15+i][-1] if group == 'Env 1' else default))
        for slot in 'AB':
            amp = group == 'Env 1' and slot == 'A'
            rows.append((f'{group} Dest {slot}', 0, 15, 15 if amp else 0))
            rows.append((f'{group} Depth {slot}', -1, 1, 1 if amp else 0))
    rows.extend([('Shimmer', 0, 1, 0), ('Freeze', 0, 1, 0)])
    bad = []
    for i, (name, lo, hi, default) in enumerate(rows):
        p = meta['params'][i]
        if name != p['name'] or not all(math.isclose(p[k], v, abs_tol=1.e-6, rel_tol=5.e-4) for k, v in
                                        zip(('min', 'max', 'default'), (lo, hi, default))):
            bad.append(name)
        if ' Dest ' in name and [m.format_param(i, d) for d in range(16)] != DESTINATIONS:
            bad.append(name)
    report.check(not bad, 'all 56 parameter rows and eight lists of 16 choices', str(bad))


def check_sends(m, report):
    # Fresh voices have identical random seeds and phases. Only changing a
    # single destination should change the performance. Keep Amp independent
    # so we can also test Env 1 A as a freely assignable route.
    def phrase(slot=None):
        v = m.create_voice(1)
        m.apply_defaults([v])
        m.set_param([v], 42, 0)
        if slot is not None:
            m.set_param([v], slot, 4)
            m.set_param([v], slot + 1, .5)
        m.note_on(v, 60)
        audio = [x for _ in range(60) for x in m.render(v)[0]]
        m.destroy_voice(v)
        return audio

    plain = phrase()
    diffs = [max(abs(x-y) for x, y in zip(phrase(slot), plain))
             for slot in (26, 28, 34, 36, 42, 44, 50, 52)]
    report.check(min(diffs) > .01, 'each of the eight ARM sends changes pitch independently', str(diffs))


def check_octave(m, report):
    # A bin-centred sine at 215.33 Hz: test the 430.66 Hz component of
    # the compiled plugin, not just the desktop algorithm.
    def response(amount):
        voice = m.create_voice(0)
        m.apply_defaults([voice])
        for pid, value in [(15, 1), (16, .85), (17, .70), (18, .70), (54, amount)]:
            m.set_param([voice], pid, value)
        omega = 2 * math.pi * 10 / 2048
        total = 0j
        for n in range(512):
            offsets = range(n * BLOCK_SIZE, (n + 1) * BLOCK_SIZE)
            tone = [.05 * math.sin(omega*i) for i in offsets]
            wet, _ = m.post_process(voice, tone, tone)
            if n >= 256:
                total += sum(x * complex(math.cos(2*omega*i), math.sin(2*omega*i))
                             for x, i in zip(wet, offsets))
        m.destroy_voice(voice)
        return abs(total) / (256 * BLOCK_SIZE)

    plain, shimmer = response(0), response(1)
    report.check(shimmer > .0001 and shimmer > 8 * plain,
                 f'ARM 430.66 Hz component: plain {plain:.7f}, shimmer {shimmer:.7f}')


def measure_post(m, voice):
    m.instructions = 0
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base, end=m.arena_base + ARENA_SIZE)
    m.uc.ctl_flush_tb()
    m.reset_stack_watermark()
    for _ in range(8):
        m.post_process(voice, SILENCE, SILENCE)
    m.uc.hook_del(hook)
    m.uc.ctl_flush_tb()
    m.count_instructions = False
    return m.instructions / 8, m.stack_high_water()


def effect(m, voices, report, demo):
    owner = voices[0]
    before = m.arena.used()
    extra = m.create_voice(0)
    after = m.arena.used()
    m.apply_defaults([extra])
    report.check(119000 < after - before < 130000 and before < 240000,
                 f'one tank per part; four voices + image {before} B, second owner +{after-before} B')
    impulse = (.5,) + SILENCE[1:]
    report.check(m.post_process(owner, impulse, SILENCE) == (impulse, SILENCE), 'bit-exact dry bypass')
    dry, _ = measure_post(m, owner)
    for pid, value in [(15, .47), (16, .93), (17, .72), (54, .82), (41, .15),
                       (28, 13), (29, -.23), (46, .42), (50, 1), (51, .18)]:
        m.set_param(voices + [extra], pid, value)
    # Voice zero itself never plays. CE still invokes its callback after
    # summing the others, and until 32 consecutive quiet blocks after idle.
    left, right, held = [], [], []
    quiet = 0
    for i in range(3500):
        if i == 0:
            m.note_on(voices[1], 60)
            m.note_on(voices[2], 67)
        if i == 600:
            m.set_param(voices, 55, 1)
        if i == 650:
            m.note_off(voices[1], 60)
            m.note_off(voices[2], 67)
        if i == 1150:
            m.note_on(voices[3], 72)
        if i == 1310:
            m.note_off(voices[3], 72)
        if i == 1950:
            m.set_param(voices, 55, 0)
            m.set_param(voices, 16, .45)
        active = [v for v in voices if m.is_active(v)]
        if not active and quiet >= 32:
            break
        a, b = SILENCE, SILENCE
        for v in active:
            l, r = m.render(v)
            a, b = tuple(x+y for x,y in zip(a,l)), tuple(x+y for x,y in zip(b,r))
        wet = m.post_process(owner, a, b)
        if not active and 900 < i < 1950:
            held.append(wet)
        quiet = quiet + 1 if not active and max(map(abs, wet[0] + wet[1])) < 1.e-5 else 0
        left.extend(wet[0]); right.extend(wet[1])
    report.check(len(held) > 500 and stats(held)['rms'] > .0005 and quiet == 32 and i > 1950,
                 f'held audio during {len(held)} idle blocks, thaw to CE sleep at block {i}')
    report.check(all(math.isfinite(x) and abs(x) < 1 for ch in (left, right) for x in ch),
                 'finite stereo freeze performance with headroom')
    write_wav(str(demo), left, right)
    m.post_process(owner, impulse, impulse)
    report.check(m.post_process(extra, SILENCE, SILENCE) == (SILENCE, SILENCE), 'second part isolated')
    wet, stack = measure_post(m, owner)
    report.check(0 < dry < wet < 80000 and 0 < stack < 1024,
                 f'post-process instructions per block: dry {dry:.0f}, shimmer {wet:.0f}; stack {stack} B')
    m.audio('voice_reset', [owner])
    report.check(all(m.post_process(owner, SILENCE, SILENCE) == (SILENCE, SILENCE) for _ in range(130)),
                 'reset drops all delayed audio')
    m.destroy_voice(extra)
    m.apply_defaults(voices)
    for v in voices:
        m.plugin('voice_reset', [v])
    for pid, value in [(1, .25), (2, 120), (12, 3000), (26, 12), (28, 5), (34, 3),
                       (36, 6), (44, 13), (50, 4), (52, 9)]:
        m.set_param(voices, pid, value)
    for pid in (27, 29, 35, 37, 45, 51, 53):
        m.set_param(voices, pid, .1)
    for v in voices:
        m.note_on(v, 60)
        for _ in range(120):
            m.render(v)
    cost = instructions_per_block(m, voices) + wet
    report.check(0 < cost < .3 * BLOCK_SIZE / 44100 * 600e6,
                 f'four dense voices + shimmer: {cost:.0f} instructions/block (not hardware cycles)')
    for v in voices:
        m.plugin('voice_reset', [v])
    m.apply_defaults(voices)


def main(root):
    report, results = Report(), {}
    m = check_load(str(root / 'MOTE3.psyn'), report)
    check_editor(m, report, results)
    contract(m, report)
    voices = check_voices(m, report, results)
    sample, ref = check_sample(m, report, results, str(root / 'samples/Mote_Chord.wav'), None)
    check_sends(m, report)
    check_octave(m, report)
    effect(m, voices, report, root / 'Shimmer-Freeze.wav')
    check_bounds(m, report, voices, sample)
    check_events(m, report, voices, sample)
    check_stack(m, report, voices, sample, str(root / 'sdk/OXIDE.psyn'), results)
    check_libraries(m, report, voices, sample, str(root / 'MOTE3.map'))
    check_teardown(m, report, voices, sample, ref, results)
    report.check(not m.violations, 'no ARM memory guard violation', str(m.violations[:2]))
    print('MOTE3 ARM failures:', report.failures)
    return int(bool(report.failures))


if __name__ == '__main__':
    sys.exit(main(Path(sys.argv[1])))
