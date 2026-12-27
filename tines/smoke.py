"""Exercise the packaged TINES voice in the Tracker CE ARM harness."""
import cmath
import math
import sys
from emu.machine import Machine
from patch_keys import PATCH_IDS
from emu.firmware import firmware_deserialize, firmware_params, tile_labels

if not __debug__:
    raise RuntimeError("Assertions required")
m = Machine(sys.argv[1])
assert m.header.code_name == m.header.display_name == m.header.patch_folder == 'TINES' and m.header.type_id_play_tracker == 711
assert not m.reloc_stats['skipped']
meta = m.create_metadata()
assert meta['param_count'] == len(PATCH_IDS) == 98
ids = PATCH_IDS
params = firmware_params(meta)
assert len(params) == 98 and all(ok for _, _, ok in tile_labels(meta['flat']))
assert all(len(page['elements']) <= 30 for page in meta['flat'])
pages = [page['elements'] for sec in meta['l33'] for page in [sec, *sec['subsections']]]
assert max(map(len, pages)) <= 9
assert sorted(pid for page in pages for _, pid in page) == list(range(98))
assert all(len(p['name']) < 24 for p in params)
legacy = [p['default'] for p in params[:39]]
ok, upgraded, issues = firmware_deserialize(params, legacy, True)
assert ok and not issues and upgraded[:39] == legacy and not any(upgraded[62:])
assert m.format_param(ids['LFO 2 Sync'], 5) == '4 stp'
assert m.format_param(ids['Env 1 Shape'], 0) == 'ADSR'
tines = 38
assert meta['params'][tines]['name'] == 'Tines' and meta['params'][tines]['default'] == .5
assert any(p['name'] == 'Resonator' and p['elements'][0][1] == tines for p in meta['flat'])
human = 32
assert meta['params'][human]['name'] == 'Human' and meta['params'][human]['default'] == 0
first = sys.argv[3] if len(sys.argv) > 3 else 'Hammer'
if first == 'Human':
    assert meta['macros'][0]['modifiers'] == [(human, 1.)] and not meta['macros'][0]['bipolar']
assert len(meta["flat"]) == 9
assert m.api.get("voice_render_post_process")
for i, unit in ((13, "Hz"), (23, "Hz"), (25, "ms"), (30, "ms"), (31, "ms"),
                (33, "%"), (34, "ms"), (35, "Hz"), (36, "ct"), (37, "%")):
    assert unit in m.format_param(i, .5)
assert sorted(i for page in meta["flat"] for _, i in page["elements"]) == list(range(98))
expected = (['Human', 'Touch', 'Bark', 'Hold', 'Float', 'Age'] if first == 'Human' else
            ['Hammer', 'Chime', 'Bloom', 'Bark', 'Float', 'Hold'])
assert [meta['macros'][i]['name'] for i in range(6)] == expected
# Formatting uses the UI allocator. Complete those checks before taking
# the allocation baseline for the real-time callbacks.
for pid in range(62, 98):
    assert params[pid]['min'] == -1 and params[pid]['max'] == 1
    assert [m.format_param(pid, value) for value in (-.5, 0, .5)] == ['-50%', 'Off', '+50%']
voices = [m.create_voice(i) for i in range(4)]
m.apply_defaults(voices)
notes = [41, 57, 64, 67]
allocations = m.arena.alloc_calls
for v, note in zip(voices, notes):
    m.note_on(v, note)
for v, note in zip(voices, notes):
    samples = [x for _ in range(48) for x in m.render(v)[0]]
    assert all(math.isfinite(x) and abs(x) < 1 for x in samples)
    hz = 440 * 2 ** ((note - 69) / 12)
    period = round(44100 / hz)
    signal = sum(x*x for x in samples)
    error = sum((x-y)**2 for x, y in zip(samples, samples[period:]))
    assert signal > 1
    relative_error = error / signal
    print(f'ARM {note}: RMS {math.sqrt(signal / len(samples)):.4f}, period error {relative_error:.4f}')
    assert relative_error < .25
    m.note_off(v, note)
    for _ in range(250):
        if not m.is_active(v):
            break
        m.render(v)
    assert not m.is_active(v) and not any(map(any, m.render(v)))
# Compare the actual packed plugin, not just the host compiler's DSP.
def g3(velocity):
    v = voices[0]
    m.audio("voice_reset", [v])
    m.note_on(v, 55, velocity)
    x = [a for _ in range(87) for a in m.render(v)[0]][2205:11025]
    def harmonic(k):
        step = -2j * math.pi * k * 195.998 / 44100
        return abs(sum(a * cmath.exp(step * i) for i, a in enumerate(x)))
    decibels = 20 * math.log10(harmonic(3) / harmonic(1))
    print(f'ARM G3 velocity {velocity}: H3/H1 {decibels:.2f} dB')
    return decibels


soft, hard = g3(40), g3(120)
assert soft < -20 and hard > -6 and hard - soft > 20
# Use the post-mix callback on voice zero, including while that voice sleeps.
m.audio("voice_reset", [voices[0]])
constant = (0.25,) * 128
assert m.post_process(voices[0], constant, constant) == (constant, constant)
m.set_param(voices, 21, 0.)   # linear pan null check with lamp drive off
m.set_param(voices, 12, .85)  # tremolo
m.set_param(voices, 14, 1.)   # full stereo
pan = [m.post_process(voices[0], constant, constant) for _ in range(90)]
assert max(pair[0][0] for pair in pan) > .36 and min(pair[0][0] for pair in pan) < .14
assert all(abs(l + r - .5) < 1e-6 for pair in pan for l, r in zip(*pair))
m.set_param(voices, 18, 1.)   # cabinet
m.set_param(voices, 19, .95)  # preamp
for _ in range(30):
    left, right = m.post_process(voices[0], constant, constant)
assert abs(left[-1]) + abs(right[-1]) < .001  # DC blocked
hot = tuple(3 * math.sin(.06 * i) for i in range(128))
processed = m.post_process(voices[0], hot, hot)
assert .25 < max(abs(x) for ch in processed for x in ch) < .981
print("ARM post-mix: dry bypass, stereo pulse, cabinet DC rejection and output bound passed")
def pedal_trace(values):
    m.audio("voice_reset", [voices[0]])
    m.apply_defaults([voices[0]])
    for i, value in values.items():
        m.set_param([voices[0]], i, value)
    trace = []
    for b in range(26):
        amp = .51 if b < 8 else .105
        x = tuple(amp * math.sin(.058 * (128*b+i)) for i in range(128))
        l, r = m.post_process(voices[0], x, x)
        assert max(map(abs, l+r)) < .981
        trace.extend(l+r)
    return trace


def rms_diff(x, y):
    return math.sqrt(sum((a-b)**2 for a, b in zip(x, y)) / len(x))


pedals = [
    ({12:.78}, [12, 20, 21]),  # opto
    ({22:.89}, [22, 23, 24, 25, 26]),  # BBD
    ({27:.79}, [27, 28]),  # tape
    ({29:.90}, [29, 30, 31]),  # compressor
]
dry = pedal_trace({})
for settings, controls in pedals:
    original = pedal_trace(settings)
    assert rms_diff(original, dry) > .01
    for control in controls:
        changed = pedal_trace({**settings, control: 0. if control in settings else 1.})
        assert rms_diff(original, changed) > 1e-5, control
stack = {12:.64, 22:.7, 27:.62, 29:.77}
assert pedal_trace(stack) == pedal_trace(stack)
assert pedal_trace({20:1., 21:1., 25:1., 28:1., 30:1.}) == dry
print("ARM: four pedals, 13 active control contrasts, reset repeatability and bypass passed")
def motion(settings, note=67, velocity=85):
    v = voices[0]
    m.audio('voice_reset', [v])
    m.apply_defaults([v])
    for i, value in settings.items():
        m.set_param([v], i, value)
    m.note_on(v, note, velocity)
    return [s for _ in range(80) for s in m.render(v)[0]]


flat = motion({})
assert flat == motion({tines: .5})
# Every send must have its own working control on the packaged instrument.
for dest in ('Tines', 'Bell', 'Decay', 'Proximity', 'Offset', 'Drive', 'Treble', 'Pitch', 'Level'):
    base = {'Pitch': 'Pitch range', 'Level': 'Volume'}.get(dest, dest)
    sends = [ids[f'{src} > {dest}'] for src in ('Env 1', 'Env 2', 'LFO 1', 'LFO 2')]
    for layout in ([sec['elements'] for sec in meta['flat']], pages):
        rows = [[pid for _, pid in row] for row in layout]
        assert any([ids[base], *sends] == row[i:i+5] for row in rows for i in range(len(row)))
    for pid in sends:
        a, b = motion({pid: -.6}), motion({pid: .6})
        assert min(rms_diff(a, flat), rms_diff(b, flat), rms_diff(a, b)) > 1e-6, (dest, pid)
    # Opposite sends from identical LFOs cancel before clamping.
    assert motion({ids['LFO 2 Wave']: 0, ids['LFO 2 Rate']: .35, sends[2]: 1., sends[3]: -1.}) == flat

sync = {ids['LFO 1 Sync']: 7, ids['LFO 1 > Treble']: .6}
m.set_tempo(120)
slow = motion(sync)
assert motion({**sync, ids['LFO 1 Rate']: 1.}) == slow
m.set_tempo(180)
assert rms_diff(slow, motion(sync)) > .001
m.set_tempo(120)
assert motion({ids['LFO 1 Wave']: 5, ids['LFO 1 Sync']: 9, ids['Env 2 Loop']: 1}) == flat
print("ARM matrix: 36 signed sends, cancellation, tempo, bypass and RC3 defaults passed.")
# The G4 ring sits between the F4 (7.42x) and B4 (7.15x) anchors.
def partial(x, multiple, start, hz=391.9954):
    size = 4096
    step = -2j * math.pi * hz * multiple / 44100
    return abs(sum(x[start+i] * (1 - math.cos(2*math.pi*i/size)) * cmath.exp(step*i)
                   for i in range(size)))


sweep = [motion({tines: t}) for t in (0., .25, .5, .75, 1.)]
ring_ratio = max((7.29 + .005*i for i in range(17)), key=lambda r: partial(flat, r, 256))
assert 7.30 < ring_ratio < 7.36
ring = [partial(x, ring_ratio, 256) for x in sweep]
fundamental = [partial(x, 1., 256) for x in sweep]
print('ARM Tines: partial/fundamental dB',
      [round(20*math.log10(a/b), 1) for a, b in zip(ring, fundamental)])
assert all(b > 1.25*a for a, b in zip(ring, ring[1:]))
assert max(fundamental) < 1.1 * min(fundamental)
assert partial(sweep[-1], ring_ratio, 6000) > 5 * partial(flat, ring_ratio, 6000)
assert sweep[0] == motion({3: 0.})  # mute only bending modes, not key noise or pickup
# G3: check the short mode and its pickup product. There is no oscillator
# at 4.53x. Pulling back the pickup should reduce that product relative to
# the underlying mode, even though both takes have exactly the same strike.
def clang(proximity):
    x = motion({PATCH_IDS['Proximity']: proximity}, 55, 120)
    return [partial(x, ratio, 128, 195.998) for ratio in (2.53, 4.53)]


far, close = clang(0.), clang(.48)
assert min(close) > .05 and close[1]*far[0] > 2 * far[1]*close[0], (far, close)
print('ARM: G3 pickup sideband responds to proximity', far, close)
assert flat == motion({34: 1., 35: 1.})
for settings in ({33: .88, 34: .4}, {35: .6, 36: .45}, {35: .8, 37: .75}):
    moved = motion(settings)
    assert moved == motion(settings) and rms_diff(moved, flat) > .001
    for source in settings:
        assert rms_diff(moved, motion({**settings, source: 0.})) > .0001
m.apply_defaults(voices)
print("ARM: tone envelope, pitch/tone LFO, note reset and zero depth passed")

# Dispatch all four notes before the next render, as on one Tracker step.
def chord(amount, order, blocks=46):
    for v in voices:
        m.audio("voice_reset", [v])
        m.notify_final([v], human, amount)
    for i in order:
        m.note_on(voices[i], notes[i], 80)
        assert m.is_active(voices[i])
    audio = [[] for _ in voices]
    for _ in range(blocks):
        for i in order:
            audio[i].extend(m.render(voices[i])[0])
    return [x for x in audio if x]


def starts(traces):
    return [next(i for i, value in enumerate(x) if value != 0) for x in traces]


grid = chord(0., range(4))
assert starts(grid) == [0]*4
assert chord(1., [0])[0] == grid[0]
spans = []
for h, lo, hi in [(.25, 4, 6), (.5, 10, 13), (.75, 18, 24), (1., 31, 40)]:
    played = chord(h, range(4))
    offsets = starts(played)
    span = max(offsets)
    assert min(offsets) == 0 and lo*128 <= span <= hi*128, (h, offsets)
    spans.append(span)
    # Measure the gesture from the rendered audio, regardless of which hand leads.
    t = sorted(offsets)
    if h == .5:
        assert t[1] > .55*span  # one leading note
    if h == .75:
        assert t[1] < .3*span and t[2] > .7*span  # two pairs
    if h == 1.:
        assert all(b-a >= .15*span for a, b in zip(t, t[1:]))  # full roll
    for i, start in enumerate(offsets):
        # The change must be more than an audio delay: different hammer velocity.
        assert rms_diff(played[i][start:start+512], grid[i][:512]) > 1e-5
assert all(a < b for a, b in zip([0]+spans, spans))
assert chord(1., [3, 1, 2, 0]) == played

# Different instruments must never form a chord, even in the same audio block.
m.plugin("voice_set_patch", [voices[1], m.meta_builder])
assert chord(1., [0, 1]) == grid[:2]
m.plugin("voice_set_patch", [voices[1], m.host_patch])
print('ARM Human: grid, solo, pitch order, velocity and patch isolation passed; spans (samples)', spans)
assert m.arena.alloc_calls == allocations and not m.violations and not m.forbidden_calls
print('TINES ARM: four voices, tuning, release, silence and allocation checks passed')
