"""Compare archived and candidate ARM callbacks on all 24 bank base settings."""
import struct
from hashlib import sha256
from triad import Machine, mix, FRAMES, OUT
from sounds import SOUNDS
from bent_metal import SOUNDS as METAL

if not __debug__:
    raise RuntimeError('Do not disable benchmark assertions')
assert len(SOUNDS + METAL) == 24
old, new = [Machine(OUT / name) for name in ('backup.psyn', 'TINES.psyn')]
assert old.blob != new.blob
assert old.create_metadata() == new.create_metadata()
ids = old.param_ids()
assert len(ids) == 98
voices = {m: [m.create_voice(i) for i in range(3)] for m in (old, new)}
for m in voices:
    m.apply_defaults(voices[m])


def render(m, base, pressure, index):
    v = voices[m]
    for voice in v:
        m.audio('voice_reset', [voice])
    m.apply_defaults(v)
    for k, value in base.items():
        m.set_param(v, ids[k], value)
    if index % 3 == 0:
        m.set_param(v, ids['Human'], .57)
    for voice, note, velocity in zip(v, (38, 57, 74), (32, 115, 91)):
        m.note_on(voice, note, velocity)
    digest = sha256()
    for b in range(96):
        if b == 20:
            for k, delta in pressure.items():
                m.notify_final([v[1]], ids[k], m.patch_values[ids[k]] + .6 * delta)
        if b == 32:
            m.note_off(v[1], 57)
        if b == 48:
            m.note_on(v[1], 61, 85)
        if b == 60:
            for name in ('Chorus', 'Suitcase', 'Squeeze', 'Tape drive', 'Tremolo'):
                m.set_param(v, ids[name], 0 if base.get(name, 0) else .7)
        if b == 72:
            for voice, note in zip(v, (38, 61, 74)):
                m.note_off(voice, note)
        buffers = [m.render(voice) for voice in v]
        for pair in [*buffers, m.post_process(v[0], *mix(buffers))]:
            for ch in pair:
                digest.update(FRAMES.pack(*ch))
        if b in (0, 27, 44, 56, 92):
            for voice in v:
                digest.update(struct.pack('<64f', *m.render_graph(voice)))
    assert not m.forbidden_calls and not m.violations
    return digest.digest()


for i, (name, _, base, _, pressure) in enumerate(SOUNDS + METAL):
    assert render(old, base, pressure, i) == render(new, base, pressure, i), name
print('24/24 base patches: exact ARM voice, post, graph and metadata, including staggered releases and live edits')
