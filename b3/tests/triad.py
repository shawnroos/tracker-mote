"""B3K coexistence fixture. Measures emulated plugin instructions, NOT CPU cycles.

From the checkout: PYTHONPATH=b3:tools python b3/tests/triad.py IMAGE OUT
Use --voices 2 for the 3+3+2 comparison. blocks.json contains only voice
renders and the shared post-mix. costs.json also includes MIDI and isActive
calls. Excludes host mixing, UI and interrupts.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from device import Device, Part
from emu.abi import ARENA_SIZE, BLOCK_SIZE, SAMPLE_RATE, UC_HOOK_BLOCK

CHORDS = ((48, 55, 64), (50, 57, 65))
FRAME = struct.Struct(f'<{BLOCK_SIZE}f')


class Meter(Device):
    def audio(self, name, *args, **kwargs):
        start = self.instructions
        value = super().audio(name, *args, **kwargs)
        if self.count_instructions:
            self.cost[name] += self.instructions - start
        return value

    def stereo(self, voices):
        # CE adds both buses in float32, rounding after each voice. The usual
        # Part.stereo() audition helper rounds only once before the cabinet.
        buses = ((0.,) * BLOCK_SIZE,) * 2
        for voice in voices:
            if self.is_active(voice):
                audio = self.render(voice)
                if self.tracks is not None:
                    self.tracks[voice].extend(audio[0])
                buses = tuple(FRAME.unpack(FRAME.pack(*(x+y for x, y in zip(a, b))))
                              for a, b in zip(buses, audio))
        return self.post_process(voices[0], *buses)


def check_pitch(samples, note):
    # The default 888 registration must contain the 16' wheel, one octave
    # below the key. Inspect the manual before scanner and cabinet modulation.
    assert len(samples) == 48 * BLOCK_SIZE and min(samples) < 0 < max(samples)
    rms = math.sqrt(sum(x*x for x in samples) / len(samples))
    assert math.isfinite(rms) and rms > .001, (note, rms)
    step = math.tau * 220 * 2**((note - 69) / 12) / SAMPLE_RATE
    a = sum(x * math.cos(i * step) for i, x in enumerate(samples))
    b = sum(x * math.sin(i * step) for i, x in enumerate(samples))
    amplitude = 2 * math.hypot(a, b) / len(samples)
    assert amplitude > .2 * rms, (note, amplitude, rms)
    return amplitude


def probe():
    n = 48 * BLOCK_SIZE
    tone = [math.sin(i * math.tau * 220 / SAMPLE_RATE) for i in range(n)]
    check_pitch(tone, 69)
    for bad in ([0.] * n, [.2] * n, tone, [math.nan] * n):
        try:
            check_pitch(bad, 48)
        except AssertionError:
            continue
        raise RuntimeError('audio check accepted silence, DC, wrong pitch or NaN')


def check_chord(m, voices, notes):
    assert len(voices) == len(notes)
    amplitudes = {}
    for v, n in zip(voices, notes):
        for pitch in notes:
            assert m.audio('voice_handles_note', [v, pitch]) & 255 == (pitch == n), n
        amplitudes[str(n)] = check_pitch(m.tracks[v][16*BLOCK_SIZE:], n)
    return amplitudes


def measure(image, lanes):
    assert SAMPLE_RATE == 44100 and BLOCK_SIZE == 128
    m = Meter(image)
    assert m.header.code_name == 'B3K' and m.header.type_id_play_tracker == 714
    m.set_tempo(120)
    part = Part(m, lanes=lanes)
    assert len(set(part.voices)) == lanes
    allocated = m.arena.alloc_calls
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + ARENA_SIZE)
    m.uc.ctl_flush_tb()
    m.reset_stack_watermark()
    digest = sha256()
    costs = []
    amplitudes = {}
    peak = 0.0
    quiet = 0
    for block in range(192):
        m.instructions = 0
        m.cost = Counter()
        if block in (64, 128):
            for v, note in zip(part.voices, notes):
                m.note_off(v, note)
        if block in (0, 64):
            m.tracks = {v: [] for v in part.voices}
            notes = CHORDS[block // 64][:lanes]
            for v, note in zip(part.voices, notes):
                m.note_on(v, note, 100)

        # CE skips subsequent blocks after 32 quiet post-process tail blocks.
        left, right = m.stereo(part.voices) if quiet < 32 else ((0.,) * BLOCK_SIZE,) * 2
        assert all(math.isfinite(x) and abs(x) < 1 for x in left + right), block
        level = max(map(abs, left + right))
        if not m.cost['voice_render_audio'] and level < 1e-5:
            quiet += 1
        else:
            quiet = 0
        if block < 128:
            assert m.cost['voice_render_audio'] > 0
            assert m.cost['voice_render_post_process'] > 0 and level > 1e-5, block
        peak = max(peak, level)
        for channel in (left, right):
            digest.update(FRAME.pack(*channel))
        assert m.instructions == sum(m.cost.values())
        costs.append(m.cost.copy())
        # Probe after sampling; ownership queries aren't part of the score.
        if block in (63, 127):
            amplitudes.update(check_chord(m, part.voices, notes))
            m.tracks = None
        elif block == 128:
            assert not any(m.audio('voice_handles_any_note', [v]) & 255 for v in part.voices)

    m.uc.hook_del(hook)
    m.uc.ctl_flush_tb()
    m.count_instructions = False
    assert 0.001 < peak < 1 and level < 1e-5, (peak, level)
    assert not any(m.is_active(v) for v in part.voices)
    assert allocated == m.arena.alloc_calls
    stack = m.stack_high_water()
    audio_allocations = m.arena.alloc_calls - allocated
    part.close()
    assert not m.violations and not m.forbidden_calls
    totals = [c['voice_render_audio'] + c['voice_render_post_process'] for c in costs]
    loudest = max(range(len(totals)), key=totals.__getitem__)
    report = dict(voices=lanes, blocks=len(costs), image_sha256=sha256(image.read_bytes()).hexdigest(),
                  audio_sha256=digest.hexdigest(), arena_peak_bytes=m.arena.peak,
                  peak_instructions=totals[loudest], peak_block=loudest, breakdown=costs[loudest],
                  attack=totals[0], held=max(totals[1:64] + totals[65:128]),
                  retrigger=totals[64], release=max(totals[128:]), audio_peak=peak,
                  audio_allocations=audio_allocations, notes_verified=len(amplitudes),
                  wheel_amplitudes=amplitudes, callback_peak=max(sum(c.values()) for c in costs),
                  stack_bytes=stack, worst_cases=[dict(block=i, instructions=totals[i], **costs[i])
                      for i in sorted(range(len(totals)), key=totals.__getitem__, reverse=True)[:3]])
    return report, totals, costs


def main():
    if not __debug__:
        raise RuntimeError('enable assertions for this test')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--voices', type=int, choices=(2, 3), default=3)
    parser.add_argument('--reference', type=Path, help='require identical rendered audio')
    args = parser.parse_args()
    probe()
    report, totals, costs = measure(args.image, args.voices)
    if args.reference:
        reference = json.loads(args.reference.read_text())
        assert report['voices'] == reference['voices']
        assert report['audio_sha256'] == reference['audio_sha256'], 'stereo output changed'
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in [('blocks', totals), ('costs', costs), ('report', report)]:
        path = args.out / f'{name}.json'
        path.write_text(json.dumps(data, indent=2) + '\n')
        assert json.loads(path.read_text()) == data
    print(json.dumps(report))


if __name__ == '__main__':
    main()
