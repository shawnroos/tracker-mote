"""ARM behavior checks; no SD card or running Tracker required."""
import sys
from pathlib import Path

from psyn_common import Header
from patch_codec import decode_patch
from device import Device, Part

if not __debug__:
    raise RuntimeError("assertions required")

image, ce = map(Path, sys.argv[1:])
m = Device(image)
h = m.header
assert h.code_name == h.display_name == h.patch_folder == 'B3K'
assert (h.type_id_play_tracker, h.default_voices, h.max_voices, h.output_channels) == (714, 4, 4, 2)
assert m.reloc_stats['skipped'] == 0
meta = m.metadata
assert meta['param_count'] == 69
assert [m.format_param(68,i) for i in range(3)] == ['Studio','Club','Church'] and not meta['sample_slots']
assert [s['short'] for s in meta['flat']] == ['Bars', 'Keys', 'Perc', 'Voice', 'Rotary', 'Amp', 'Tape', 'Sources', 'Mod']
from emu.firmware import firmware_params, GRID_TILES, MACRO_TILES, MAX_SECTION_PARAMS
assert len(firmware_params(meta)) == 70
assert len(meta['flat']) + MACRO_TILES <= GRID_TILES
assert max(len(s['elements']) for s in meta['flat']) <= MAX_SECTION_PARAMS
assert m.format_param(44,8) == 'Envelope' and m.format_param(66,2) == 'Tape Age'
assert m.format_param(67,-.52) == '-52%' and m.format_param(67,.4) == '+40%'
assert [m.format_param(31, i) for i in range(6)] == ['Soul','Classic','Air','Dub','Rock','Bass']
assert meta['macros'][3] == {'name':'Drawbars', 'bipolar':False, 'modifiers':[(33,1.)]}
assert meta['macros'][4] == {'name':'Humanize', 'bipolar':False, 'modifiers':[(34,1.),(35,1.)]}
assert [m.format_param(34,i) for i in (12,24,48)] == ['12 ms','41 ms','200 ms']
assert [m.format_param(11, i) for i in range(3)] == ['Off', 'Second', 'Third']
assert [m.format_param(26, i) for i in (0,1,850)] == ['Off','Off','850 ms']
assert m.format_param(27,2400) == '2.40 s'
assert [m.format_param(i, 8) for i in range(9)] == ['8'] * 9
assert all(m.format_param(i, p['default']) for i, p in meta['params'].items())
ids = {Header(p.read_bytes()).type_id_play_tracker for p in (ce / 'synth/prebuilt').glob('*.psyn')}
counts = set()
for path in (ce / 'sd-card/System/Synths/Patches').rglob('*.patch'):
    if not path.name.startswith('.'):
        patch, _ = decode_patch(path.read_bytes())
        ids.add(patch['instrumentTypeId'])
        counts.add(len(patch['params']))
assert len(ids) >= 7 and 714 not in ids and counts and counts.isdisjoint({69, 70}), (ids, counts)

post = m.api.pop('voice_render_post_process')
try:
    m.require_post()
except ValueError:
    pass
else:
    raise AssertionError('missing post callback accepted')
m.api['voice_render_post_process'] = post

a, b = Part(m), Part(m)
a.dry()
b.dry()
allocs = m.arena.alloc_calls


def run(part, count):
    return [x for _ in range(count) for x in part.render()]


def peak(samples):
    return max(map(abs, samples))


def isolated(part):
    part.reset()
    part.bars('000000008')
    part.set(11, 2)
    part.set(13, 1)
    part.play([60])
    return run(part, 12)


reference = isolated(a)
assert peak(reference) > .02
b.bars('888888888')
b.set(11, 0)
b.play([40, 52, 59, 64])
assert peak(run(b, 9)) > .1
assert isolated(a) == reference
baseline = run(a, 12)
assert isolated(a) == reference
interleaved = []
for _ in range(12):
    b.render()
    interleaved.extend(a.render())
assert interleaved == baseline
run(a, 240)
a.play([60, 64])
assert peak(run(a, 8)) < 1e-6, 'legato retriggered percussion or 1-foot not muted'
a.play([])
run(a, 35)
assert not any(m.is_active(v) for v in a.voices)
a.play([67])
assert peak(run(a, 12)) > .02
a.set(11, 0)
assert peak(run(a, 20)[-512:]) > .02, '1-foot failed to return'
a.reset()
a.bars('008000000')
m.note_on(a.voices[2], 69)
assert peak(run(a, 8)) > .04 and not m.is_active(a.voices[0])
assert peak(m.render_graph(a.voices[2])) > .02
assert not m.forbidden_calls and not m.violations and m.arena.alloc_calls == allocs

# Key Click must change the actual packed audio, not just its editor label.
def strike(click):
    a.reset()
    a.set(9, click)
    a.play([60])
    return run(a, 10)


dry, voiced, bright = [strike(c) for c in (0, meta['params'][9]['default'], .65)]
assert dry[640:] == voiced[640:] == bright[640:]
assert peak([x - y for x, y in zip(dry[:256], voiced[:256])]) > .02
assert peak([x - y for x, y in zip(bright[:256], voiced[:256])]) > .01

# Check the actual dry bus: profiles must not just rename a patch, and
# repeating a take after reset must recover the same wheel fingerprint.
def console(model,leak):
    a.set(68,model)
    a.set(10,leak)
    return strike(.46)[640:]


profiles = [console(i,0) for i in range(3)]
assert len(set(map(tuple,profiles))) == 3
assert profiles[1] == console(1,0)
spill = [peak([x-y for x,y in zip(profiles[i],console(i,1))]) for i in range(3)]
assert 0 < spill[0] < spill[1] < spill[2], spill
print('Studio, Club, Church: full leakage residuals',spill)

# Include the running cabinet and scanner on the held full registration.
for i, value in ((16,6),(17,.75),(18,2),(19,1)):
    b.set(i, value)
for _ in range(8):
    left, right = b.stereo()
assert left != right
assert m.arena.alloc_calls == allocs
for v in a.voices:
    m.plugin('voice_set_patch', [v, m.host_patch])
    assert not m.is_active(v) and not m.audio('voice_handles_any_note', [v])
old = a.handle
a.close()
b.close()
c = Part(m, old)
c.dry()
assert isolated(c) == reference
c.close()
assert not m.violations and not m.forbidden_calls
print(f'ARM: 2 parts isolated, retarget and reuse passed; {m.arena.peak} B peak, no audio allocations')
