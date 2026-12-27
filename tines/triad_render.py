"""Single packed ARM renderer for default chords, wet diagnostics and bank playback."""
from dataclasses import dataclass
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from emu.abi import BLOCK_SIZE, SAMPLE_RATE, UC_HOOK_BLOCK
from emu.machine import Machine
from patch_keys import PATCH_IDS
from bank import load_patch, make_patch
from sounds import SOUNDS
from bent_metal import SOUNDS as METAL

BANK = SOUNDS + METAL
CHORDS = ((48, 55, 64), (50, 57, 65))
EFFECTS = ('Chorus', 'Suitcase', 'Squeeze', 'Tape drive', 'Tremolo')
FRAMES = struct.Struct(f'<{BLOCK_SIZE}f')
SILENCE = (0.,) * BLOCK_SIZE
WINDOW = 192


def mix(buffers):
    # CE accumulates voices in float32, then runs one stereo post pass on voice zero.
    result = buffers[0]
    for pair in buffers[1:]:
        result = tuple(FRAMES.unpack(FRAMES.pack(*(x+y for x, y in zip(a, b))))
                       for a, b in zip(result, pair))
    return result


def count_instructions(m):
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.image_base,
                         end=m.image_base + m.header.code_size - 1)
    m.uc.ctl_flush_tb()  # Include code translated during setup.
    return hook


def chord_events(m, voices, b):
    # Release outgoing keys first, or CE's held-note stack restores them later.
    if b in (64, 128):
        for v, note in zip(voices, CHORDS[b//64-1]):
            m.note_off(v, note)
    if b in (0, 64):
        for v, note in zip(voices, CHORDS[b//64]):
            m.note_on(v, note, 100)


def bank_events(m, voices, index):
    _, _, base, velocity, pressure = BANK[index]
    modulate = load_patch(m, voices, make_patch(m, base, velocity, pressure))
    ids = PATCH_IDS
    if index % 3 == 0:
        m.set_param(voices, ids['Human'], .57)

    def press(v, note, speed):
        modulate(v, speed, 0.)
        m.note_on(v, note, speed)

    def events(b):
        if b == 0:
            for v, note, speed in zip(voices, (38, 57, 74), (32, 115, 91), strict=True):
                press(v, note, speed)
        elif b == 20:
            modulate(voices[1], 115, .6)
        elif b == 32:
            m.note_off(voices[1], 57)
        elif b == 48:
            press(voices[1], 61, 85)
        elif b == 60:
            for key in EFFECTS:
                m.set_param(voices, ids[key], 0 if base.get(key, 0) else .7)
        elif b == 72:
            for v, note in zip(voices, (38, 61, 74), strict=True):
                m.note_off(v, note)
    return events


@dataclass
class Capture:
    metadata: dict
    streams: list  # L/R per voice, then L/R summed post; each a list of blocks.
    rows: list
    sleeps: list
    memory: dict


def render(path, count, *, preset=None, wet=False, measure=False):
    m = Machine(path)
    h = m.header
    assert h.code_name == h.display_name == h.patch_folder == 'TINES'
    assert (h.type_id_play_tracker, h.default_voices, h.max_voices, h.output_channels) == (711, 4, 4, 2)
    assert not m.reloc_stats['skipped'] and m.api.get('voice_render_post_process')
    meta = m.create_metadata()
    assert meta['param_count'] == len(PATCH_IDS) == 98 and meta['macros'][0]['name'] == 'Human'
    m.set_tempo(120)
    before = m.arena.used()
    voices = [m.create_voice(i) for i in range(count)]
    assert len(set(voices)) == count
    m.apply_defaults(voices)
    if wet:
        for key in EFFECTS:
            m.set_param(voices, PATCH_IDS[key], .7)
    events = bank_events(m, voices, preset) if preset is not None else None

    m.reset_stack_watermark()
    allocations = (m.arena.alloc_calls, m.arena.free_calls)
    if measure:
        hook = count_instructions(m)
    rows = []
    streams = [[] for _ in range(2*count + 2)]
    sleeps = [None] * count
    for b in range(448 if preset is None else WINDOW):
        if measure and b == WINDOW:
            m.uc.hook_del(hook)
            m.uc.ctl_flush_tb()
            m.count_instructions = False
        start = m.instructions
        if events is None:
            chord_events(m, voices, b)
        else:
            events(b)
        midi = m.instructions - start
        active = [m.is_active(v) for v in voices]
        activity = m.instructions - start - midi
        buffers, renders = [], []
        for i, (v, awake) in enumerate(zip(voices, active)):
            if preset is None and not awake:
                assert b >= 128, (b, i, 'premature sleep')
                if sleeps[i] is None:
                    sleeps[i] = b
            mark = m.instructions
            pair = m.render(v) if awake else (SILENCE, SILENCE)
            renders.append(m.instructions - mark)
            assert not m.count_instructions or not awake or renders[-1] > 0
            if preset is not None and awake and b in (0, 27, 44, 56, 92):
                assert tuple(m.render_graph(v)) == pair[0][::2]
            buffers.append(pair)
        mark = m.instructions
        stereo = m.post_process(voices[0], *mix(buffers))
        post = m.instructions - mark
        if m.count_instructions:
            assert post > 0
            rows.append(dict(voices=renders, post=post, render_post=sum(renders)+post,
                             midi=midi, activity=activity, callbacks=m.instructions-start))
        for i, pair in enumerate([*buffers, stereo]):
            for side, samples in enumerate(pair):
                streams[2*i+side].append(samples)
    if preset is None:
        assert None not in sleeps
        for v in voices:
            assert not m.is_active(v) and not any(map(any, m.render(v)))
    assert allocations == (m.arena.alloc_calls, m.arena.free_calls)
    assert not m.violations and not m.forbidden_calls
    memory = dict(packed=path.stat().st_size, image_with_bss=h.total_mem_size,
                  before_voices=before, arena=m.arena.used(), arena_peak=m.arena.peak,
                  audio_stack=m.stack_high_water(), realtime_allocations=0)
    return Capture(meta, streams, rows, sleeps, memory)
