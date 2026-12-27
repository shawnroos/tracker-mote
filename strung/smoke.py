"""Check the actual STRUNG ARM image in the repo's Tracker CE loader harness."""
import math
import sys
from pathlib import Path

from emu.abi import ARENA_SIZE, UC_HOOK_BLOCK
from emu.checks.cpu import instructions_per_block
from emu.firmware import firmware_params
from emu.machine import Machine
from patch_keys import PATCH_IDS
from patch_codec import decode_patch
from psyn_common import Header

if not __debug__:
    raise RuntimeError("smoke.py requires assertions")

path, ce = map(Path, sys.argv[1:])
m = Machine(str(path))
h = m.header
assert h.code_name == h.display_name == h.patch_folder == "STRUNG"
assert (h.type_id_play_tracker, h.default_voices, h.max_voices, h.output_channels) == (712, 4, 4, 2)
assert m.reloc_stats["skipped"] == 0
meta = m.create_metadata()
params = firmware_params(meta)
assert meta["param_count"] == len(params) == 125
assert m.api['voice_render_post_process'], 'missing shared string bed'
assert not meta["sample_slots"]
pages = meta["flat"]
assert [s["short"] for s in pages] == ["Plk", "Pit", "Rng", "Sz", "Amp", "Play", "Str", "Env", "Lfo"]
assert sorted(e for s in pages for e in s["elements"]) == [(1, i) for i in range(len(params))]
assert len(pages) + 7 <= 16 and all(len(s["elements"]) <= 30 for s in pages)
ids = PATCH_IDS
assert len(ids) == len(params)
choices = [f"{page['short']} {params[i]['name']}" for page in pages for _, i in page['elements']]
assert len(set(choices)) == len(params) and max(len(c.encode('ascii')) for c in choices) <= 23
targets = ['Sawari', 'Press', 'Decay', 'Yuri', 'Level', 'Vibration', 'Damping', 'Beat rate',
           'Mute point', 'Brightness', 'Trigger', 'Tail', 'Position', 'Hardness', 'String size', 'Pick noise']
sources = ['Env 1', 'Env 2', 'LFO 1', 'LFO 2']
menu = ['Sawari', 'Press', 'Decay', 'Yuri', 'Level', 'Vibratn', 'Damping', 'Beat Rt',
        'Mute Pos', 'Bright', 'Trigger', 'Tail', 'Position', 'Hardness', 'Str Size', 'Pick Nse']
labels = [('^1', 'Env 1'), ('^2', 'Env 2'), ('~1', 'Lfo 1'), ('~2', 'Lfo 2')]
stems = ['Beat Hz' if dst == 'Beat Rt' else dst for dst in menu]
assert [p['name'] for p in params[61:]] == [f'{mark}{dst} < {src}' for dst in stems for mark, src in labels]
assert all((p['min'], p['default'], p['max']) == (-1, 0, 1) for p in params[61:])
assert [m.format_param(ids['Amp mode'], i) for i in range(2)] == ['Pluck', 'Env 1']
assert [m.format_param(ids['LFO 2 Rate'], i) for i in (0, 1, 13, 24)] == ['Free', '512 stp', '8 stp', '1/4 stp']
assert m.format_param(ids['LFO 1 > Damping'], -.45) == '-45%'
assert [p['name'] for p in params[28:32]] == ['Vibration', 'Beat rate', 'Damping', 'Mute point']
assert [m.format_param(29, x) for x in (0, .5, 1)] == ['0.50 Hz', '2.00 Hz', '8.00 Hz']
assert [m.format_param(31, x) for x in (0, 1)] == ['5%', '50%']
assert [m.format_param(24, i) for i in range(7)] == ['Off', 'Velocity', 'Key', 'Pluck env', 'Sine LFO', 'Drift', 'Random']
assert [m.format_param(25, i) for i in range(len(targets))] == menu
assert [m.format_param(27, x) for x in (0, .5, 1)] == ['0.25 Hz', '2.00 Hz', '16.00 Hz']
assert [p['name'] for p in params[22:24]] == ['Humanize', 'Room']
assert [m.format_param(22, x) for x in (-1, 0, 1)] == ['Down 100%', 'Tight', 'Up 100%']
assert all(p['default'] == 0 for p in params[22:24]) and params[24]['default'] == 0
assert [p['name'] for p in params[17:22]] == ['String size', 'Body size', 'Blend', 'Body decay', 'Choir decay']
assert all(p['default'] == .5 for p in params[17:22])
assert [m.format_param(19, x) for x in (0, .5, 1)] == ['String', '50/50', 'Body']
assert [m.format_param(18, x) for x in (0, .5, 1)] == ['0.25x', '1.00x', '4.00x']
for i in (20, 21):
    assert [m.format_param(i, x) for x in (0, .5, 1)] == ['0.25x', '1.00x', '4.00x']
assert [m.format_param(14, n) for n in range(5)] == ['Normal', 'Alternate', 'Upstroke', 'Hammer', 'Pull off']
assert params[15]['name'] == 'Yuri'
assert params[16]['name'] == 'Touch' and .7 < params[16]['default'] < .75
assert [m.format_param(0, v) for v in (0, 1)] == ["Koto", "Shamisen"]
assert all(m.format_param(i, p["default"]) for i, p in enumerate(params))
macros = [meta["macros"][i] for i in range(6)]
assert [x["name"] for x in macros] == ["Hand", "Bachi", "Press", "Sawari", "Humanize", "Sustain"]
assert [x["bipolar"] for x in macros] == [True, False, True, False, True, True]
assert list(map(tuple, macros[4]['modifiers'])) == [(22, 1.)]
pressure = meta['macros'][7]
assert pressure['name'] == 'Pressure' and pressure['modifiers'][0][0] == 15
assert abs(pressure['modifiers'][0][1] - .42) < .0001

# A plugin requesting an already-used ID gets silently reassigned. CE can
# also accept other engines' patches by parameter count alone.
factory_ids = {Header(f.read_bytes()).type_id_play_tracker for f in (ce / "synth/prebuilt").glob("*.psyn")}
assert len(factory_ids) >= 7
counts = set()
files = 0
for f in (ce / "sd-card/System/Synths/Patches").rglob("*.patch"):
    if not f.name.startswith("."):
        patch, _ = decode_patch(f.read_bytes())
        factory_ids.add(patch["instrumentTypeId"])
        counts.add(len(patch["params"]))
        files += 1
assert files and 712 not in factory_ids and counts.isdisjoint({len(params), len(params) - 1}), (factory_ids, counts)
print(f"CE: {files} factory patches; IDs {sorted(factory_ids)}, counts {sorted(counts)}; no conflict")

voices = [m.create_voice(i) for i in range(h.max_voices)]
v = voices[0]
m.apply_defaults(voices)
assert m.format_param(ids['LFO 1 Speed'], .5) == '(1.00 Hz)'
assert m.format_param(ids['Env 2 Sustain'], .5) == '(50%)'
m.set_param(voices, ids['LFO 1 Rate'], 0)
m.set_param(voices, ids['Env 2 Wave'], 0)
m.set_param(voices, ids['Env 2 > Level'], .3)
assert m.format_param(ids['LFO 1 Speed'], .5) == '1.00 Hz'
assert m.format_param(ids['Env 2 Sustain'], .5) == '50%'
assert m.format_param(ids['Amp mode'], 0) == 'Pluck via Level'
m.apply_defaults(voices)
allocs = m.arena.alloc_calls


def play(model, macro=None):
    m.audio("voice_reset", [v])
    m.apply_defaults([v])
    m.set_param([v], 0, model)
    if macro:
        # Replay CE's positive full-travel final-value notifications. The
        # emulator does not implement the physical CC/macro controller.
        for i, depth in macro["modifiers"]:
            p = params[i]
            value = p["default"] + depth * (p["max"] - p["min"]) / (2 if macro["bipolar"] else 1)
            m.notify_final([v], i, min(p["max"], max(p["min"], value)))
    m.note_on(v, 57)
    assert m.is_active(v)
    stereo = [m.post_process(v, *m.render(v)) for _ in range(28)]
    assert all(math.isfinite(x) and abs(x) < 1 for pair in stereo for channel in pair for x in channel)
    assert max(map(abs, m.render_graph(v))) > .001
    return [x for pair in stereo for channel in pair for x in channel]


def difference(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / len(a))


# A repeated pattern can alternate allocated voices. The first attack should
# vary across lanes, not only on the second note assigned to the same lane.
attacks = []
for voice in voices:
    m.note_on(voice, 50)
    attacks.append(m.render(voice)[0])
    m.audio("voice_reset", [voice])
assert len(set(attacks)) == h.max_voices
koto, shamisen = play(0), play(1)
assert difference(koto, shamisen) > .015 and play(0) == koto
for model, reference in enumerate([koto, shamisen]):
    delta = [difference(reference, play(model, macro)) for macro in macros]
    assert min(delta) > .001, delta
    print(f"ARM {('Koto', 'Shamisen')[model]}: macro 1..6 RMS change", [round(x, 4) for x in delta])
m.note_off(v, 57)
# M6 is still at its longest release after the last A/B.
for tail in range(2200):
    if not m.is_active(v):
        break
    last = m.post_process(v, *m.render(v))
assert not m.is_active(v) and not any(map(any, m.render(v))), max(map(abs, last[0]))
print(f"ARM: Shamisen at max Sustain macro slept after {tail * 128 / 44100:.3f}s")
# CE runs post processing only on voice zero. Excite the bed from voice
# one, silence the source, and check a persistent *stereo* tail and reset.
for voice in voices:
    m.audio('voice_reset', [voice])
m.apply_defaults(voices)
m.set_param(voices, PATCH_IDS['Body'], 0)
m.note_on(voices[1], 62)
for _ in range(64):
    m.post_process(v, *m.render(voices[1]))
zero = (0.,) * 128
l, r = m.post_process(v, zero, zero)
assert difference(l, r) > .0002 and max(map(abs, l)) > .001
m.audio('voice_reset', [v])
assert m.post_process(v, zero, zero) == (zero, zero)

# An actual stroke in lane one must leave body motion on voice zero,
# even with the open strings muted. Silence the source abruptly.
for model in (0, 1):
    for voice in voices:
        m.audio('voice_reset', [voice])
    m.apply_defaults(voices)
    m.set_param(voices, 0, model)
    m.set_param(voices, PATCH_IDS['Other strings'], 0)
    m.note_on(voices[1], 50, 102)
    for _ in range(28):
        m.post_process(v, *m.render(voices[1]))
    tail = [m.post_process(v, zero, zero) for _ in range(24)]
    assert all(l == r for l, r in tail)
    assert difference(tail[14][0], zero) > .0005
    m.set_param(voices, 0, 1 - model)
    assert m.post_process(v, zero, zero) == (zero, zero)
m.apply_defaults(voices)

# Isolate the new controls in the packed plugin. Start each pair from
# reset so a different pluck seed cannot pass as a control response.
def size_test(model, param, value):
    m.audio("voice_reset", [v])
    m.apply_defaults([v])
    m.set_param([v], 0, model)
    m.set_param([v], param, value)
    m.set_param([v], 8, 1 if param == 21 else 0)
    if param == 21:
        # Don't count the shell's own tail as sympathetic decay.
        m.set_param([v], 19, 0)
    m.note_on(v, 50, 100)
    audio = []
    for i in range(92):
        buses = m.render(v) if i < 24 else (zero, zero)
        left, _ = m.post_process(v, *buses)
        audio.extend(left)
    return audio

for model in (0, 1):
    for param in range(17, 22):
        low, high = (size_test(model, param, value) for value in (0, 1))
        assert difference(low, high) > .0005, (model, param)
        if param == 19:
            assert not any(low[24*128:]) and any(high[24*128:])
            # The old 50/50 mix buried the shell by 10-11 dB in the demos.
            # Check the intermediate gains and the relative level, not just
            # that the two endpoints differ.
            dry = low[:24*128]
            shell = high[:24*128]
            relative = math.sqrt(sum(x*x for x in shell) / sum(x*x for x in dry))
            assert .5 < relative < 2, (model, relative)
            for ratio in (.25, .5, .75):
                actual = size_test(model, param, ratio)
                theta = ratio * math.pi / 2
                expected = [a * math.cos(theta) + b * math.sin(theta) for a, b in zip(low, high)]
                assert difference(actual, expected) < .00001
        if param in (20, 21):
            # After 150 ms without any input the longer setting must
            # still be ringing above the short setting.
            silence = [0.] * 2048
            assert difference(high[-2048:], silence) > 2 * difference(low[-2048:], silence)
print("ARM: both instruments respond to all five size, balance and decay controls")
m.apply_defaults(voices)

# Replay the stroke and pitch controls through the actual new handlers.
def gesture(stroke, yuri=0, touch=params[16]['default']):
    m.audio('voice_reset', [v])
    m.set_param([v], 0, 1)
    m.set_param([v], 14, stroke)
    m.set_param([v], 15, yuri)
    m.set_param([v], 16, touch)
    m.note_on(v, 50)
    return [x for _ in range(65) for x in m.post_process(v, *m.render(v))[0]]

normal, alternating, up, hammer, pull = [gesture(i) for i in range(5)]
assert normal == alternating
assert all(difference(normal, stroke) > .005 for stroke in (up, hammer, pull))
assert difference(hammer, pull) > .005
clean = gesture(0, touch=0)
assert difference(clean[:512], normal[:512]) > .01
assert difference(clean[4096:], normal[4096:]) > .001
assert gesture(0) == normal
shake = gesture(0, .9)
assert normal[:4096] == shake[:4096] and difference(normal[6144:], shake[6144:]) > .001
# Route every source through the packed parameter handlers; reset the
# random seed before each pass so variation cannot mask a dead route.
def modulated(source, target=4, depth=.75, rate=.5):
    m.audio('voice_reset', [v])
    m.apply_defaults([v])
    for param, value in enumerate((source, target, depth, rate), 24):
        m.set_param([v], param, value)
    m.note_on(v, 50, 92)
    return [x for _ in range(90) for x in m.post_process(v, *m.render(v))[0]]

plain = modulated(0)
assert modulated(4, depth=0) == plain
for source in range(1, 7):
    assert difference(plain, modulated(source)) > .0005, source
for destination in range(7):
    assert difference(plain, modulated(1, destination)) > .0005, destination
assert difference(modulated(4, rate=0), modulated(4, rate=1)) > .005
assert difference(modulated(3), modulated(3, depth=-.75)) > .005
assert modulated(5) == modulated(5)
print('ARM: six legacy sources, original routes, rate, polarity and bypass passed')

# Exercise the packed depth handlers and the DSP they drive. Use a
# square at note start so latched destinations see a nonzero source.
def patch(settings, bpm=120):
    m.audio('voice_reset', [v])
    m.set_tempo(bpm)
    m.apply_defaults([v])
    for key, value in settings.items():
        m.set_param([v], ids[key], value)
    m.note_on(v, 57, 108)


def direct(blocks):
    return [x for _ in range(blocks) for x in m.render(v)[0]]


def audio(settings, bpm=120):
    patch(settings, bpm)
    return direct(96)


for model in (0, 1):
    base = {'Instrument': model, 'LFO 1 Wave': 4, 'LFO 1 Rate': 19, 'Vibration': .45}
    plain = audio(base)
    for dest in targets:
        settings = base if dest != 'Mute point' else {**base, 'Damping': .35}
        reference = plain if settings is base else audio(settings)
        depth = -.65 if dest in ('Brightness', 'Tail') else .65
        routed = audio({**settings, 'LFO 1 > ' + dest: depth})
        assert difference(reference, routed) > .0001, (model, dest)
    # Four simultaneous sources must each contribute, even on a single target.
    weights = {s + ' > Press': w for s, w in zip(sources, (.25, -.4, .15, .28))}
    mix = audio({**base, **weights})
    for param in weights:
        assert difference(mix, audio({**base, **weights, param: 0})) > .001, param

# A square at 2 steps cycles every 250 ms at 120 BPM and 500 ms at 60.
# The gate must reopen after >100 ms of silence. Free speed ignores BPM.
gate = {'LFO 1 Wave': 4, 'LFO 1 Rate': 17, 'LFO 1 > Level': 1, 'Decay': .9}
for bpm in (60, 120):
    patch(gate, bpm)
    span = 44100 * 30 / (bpm * 128)
    peaks = [max(map(abs, m.render(v)[0])) for _ in range(math.ceil(span)+4)]
    assert peaks[0] > .001 and not any(peaks[math.ceil(.5*span)+1:math.floor(span)])
    assert max(peaks[math.ceil(span):]) > .001 and m.is_active(v)
    print(f'ARM gate {bpm} BPM: reopened at block {next(i for i, x in enumerate(peaks) if i > .75*span and x)}')
free_speed = {**gate, 'LFO 1 Rate': 0, 'LFO 1 Speed': .875}
assert audio(free_speed, 120) == audio(free_speed, 60)
patch({'Amp mode': 1, 'Env 1 Attack': .45, 'Env 1 Release': .05, 'Decay': 1})
swell = direct(175)
assert max(map(abs, swell[:256])) < .2 * max(map(abs, swell[16000:]))
m.note_off(v, 57)
assert any(direct(8)) and not any(direct(20)[-512:]) and not m.is_active(v)
patch({'LFO 1 > Trigger': 1, 'LFO 1 Rate': 17, 'LFO 1 Wave': 4, 'Damping': 1})
burst = direct(99)
assert max(map(abs, burst[70*128:85*128])) < .0001 and max(map(abs, burst[87*128:])) > .01
m.note_off(v, 57)
assert not any(direct(180)[-4096:]) and not m.is_active(v)
print('ARM: both profiles respond to 16 destinations; four-way sum, clock, free speed, amp and trigger release passed')

# Apply the hand to a ringing string. Kill neither the gate nor the
# resonators: inspect the direct bus before shared resonance and effects.
def ringing(model, motion=0, beat=.5, damping=0, point=.4):
    m.audio('voice_reset', [v])
    m.apply_defaults([v])
    for param, value in [(0, model), (28, motion), (29, beat), (31, point)]:
        m.set_param([v], param, value)
    m.note_on(v, 57, 102)
    pcm = []
    for frame in range(164):
        if frame == 32:
            m.notify_final([v], 30, damping)
        pcm.extend(m.render(v)[0])
    assert all(math.isfinite(x) for x in pcm)
    return pcm

for model in (0, 1):
    free = ringing(model)
    previous = free
    for amount in (.25, .5, .75, 1):
        vibrating = ringing(model, motion=amount)
        assert difference(previous, vibrating) > .001
        previous = vibrating
    assert difference(ringing(model, 1, 0), ringing(model, 1, 1)) > .002
    assert free == ringing(model, beat=1, point=0)
    power = []
    for pressure in (0, .25, .5, .75, 1):
        muted = ringing(model, damping=pressure)
        assert muted[:4096] == free[:4096]
        power.append(sum(x*x for x in muted[6144:]))
    assert all(b < .8*a for a, b in zip(power, power[1:])), power
    assert difference(ringing(model, damping=.4, point=0), ringing(model, damping=.4, point=1)) > .001
    print('ARM string', model, 'held energy after contact dB:', [round(10*math.log10(p/power[0]), 1) for p in power])

# Send deliberately unsorted notes to CE lanes in one audio row. Timing
# comes from the plugin, never from the audition sequencer.
def chord_onsets(amount, cancel=False):
    notes = (62, 50, 69, 57)
    for voice in voices:
        m.audio('voice_reset', [voice])
    m.apply_defaults(voices)
    m.notify_final(voices, 22, amount)
    for voice, note in zip(voices, notes):
        m.note_on(voice, note)
        assert m.is_active(voice)
    starts = {}
    for frame in range(60):
        if frame == 1 and cancel:
            m.note_off(voices[2], 69)
        for voice, note in zip(voices, notes):
            if note in starts:
                continue
            direct, _ = m.render(voice)
            if any(direct):
                starts[note] = frame * 128 + next(i for i, x in enumerate(direct) if x)
    return starts

assert set(chord_onsets(0).values()) == {0}
for amount in (.5, 1, -1):
    starts = chord_onsets(amount)
    ordered = sorted(starts, key=starts.get)
    assert ordered == sorted((50, 57, 62, 69), reverse=amount < 0)
    assert min(starts.values()) == 0
    assert (1800 < max(starts.values()) < 2700 if amount == .5 else 6400 < max(starts.values()) < 7300)
    print('ARM chord:', amount, {note: round(starts[note]/44.1, 1) for note in ordered}, 'ms')
assert 69 not in chord_onsets(1, cancel=True)
for voice in voices:
    m.audio('voice_reset', [voice])
m.apply_defaults(voices)
m.set_param(voices, 23, .8)
m.set_param(voices, 8, 0)
# Stereo decay must come from the room, not the sympathetic string bed.
impulse = (1.,) + zero[1:]
m.post_process(v, impulse, zero)
room_tail = [m.post_process(v, zero, zero) for _ in range(100)]
assert max(difference(l, r) for l, r in room_tail[15:]) > .0001
# CE stops shared processing after 32 consecutive quiet blocks.
quiet = 0
for frame in range(600):
    stereo = m.post_process(v, zero, zero)
    peak = max(abs(x) for channel in stereo for x in channel)
    quiet = quiet + 1 if peak < .00001 else 0
    if quiet == 32:
        break
assert quiet == 32, peak
m.audio('voice_reset', [v])
assert all(m.post_process(v, zero, zero) == (zero, zero) for _ in range(16))
m.apply_defaults(voices)
# The full-scale sum can exceed any individual string's peak. Include
# the attack, not just the two blocks sampled for instruction counting.
for instrument in (0, 1):
    for voice in voices:
        m.audio('voice_reset', [voice])
    m.apply_defaults(voices)
    m.set_param(voices, 0, instrument)
    m.set_param(voices, 24, 1)  # Velocity -> Level
    m.set_param(voices, 25, 4)
    m.set_param(voices, 26, 1)
    for voice, note in zip(voices, (62, 50, 69, 57)):
        m.note_on(voice, note, 127)
    peak = 0
    for frame in range(110):
        parts = [m.render(voice) for voice in voices]
        buses = [[sum(samples) for samples in zip(*bus)] for bus in zip(*parts)]
        stereo = m.post_process(v, *buses)
        assert all(math.isfinite(x) for channel in stereo for x in channel)
        peak = max(peak, *(abs(x) for channel in stereo for x in channel))
    print('ARM boosted chord peak:', instrument, peak)
    assert .5 < peak < 1, peak

for voice in voices:
    m.audio('voice_reset', [voice])
m.apply_defaults(voices)
m.set_param(voices, 23, .6)
m.set_param(voices, 24, 5)  # Drift -> Press
m.set_param(voices, 25, 1)
m.set_param(voices, 28, .75)
m.set_param(voices, 30, .35)
for name, value in [('Env 1 > Vibration', .12), ('Env 2 > Mute point', .3),
                    ('LFO 1 > Brightness', -.4), ('LFO 2 > Press', .05)]:
    m.set_param(voices, ids[name], value)
for i, voice in enumerate(voices):
    m.note_on(voice, 52 + 5 * i)
    assert m.is_active(voice)
instructions = instructions_per_block(m, voices, blocks=2)
assert instructions > 0
# instructions_per_block measures only per-voice DSP. Count the once-per-
# instrument callback separately with a full four-lane sum.
blocks = [m.render(voice) for voice in voices]
buses = [[sum(frame) for frame in zip(*bus)] for bus in zip(*blocks)]
m.post_process(v, *buses)
m.instructions = 0
m.count_instructions = True
hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base, end=m.arena_base + ARENA_SIZE)
m.uc.ctl_flush_tb()
for _ in range(2):
    stereo = m.post_process(v, *buses)
    assert all(math.isfinite(x) and abs(x) < 1 for channel in stereo for x in channel)
m.uc.hook_del(hook)
m.uc.ctl_flush_tb()
m.count_instructions = False
post = m.instructions / 2
assert post > 0
assert m.arena.alloc_calls == allocs and not m.violations and not m.forbidden_calls, (allocs, m.arena.alloc_calls, m.violations, m.forbidden_calls)
print(f"ARM: release slept; 4 voices, {m.arena.peak} B arena peak; {instructions:g} voice + {post:g} shared instructions/128 frames (2 blocks); no audio allocations or violations")
