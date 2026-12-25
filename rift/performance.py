"""RIFT 0.7 Performance. Build a separate creative bank, never the reference ZIP.

PYTHONPATH=tools python rift/performance.py build/rift/mono/RIFT.psyn /path/to/tracker-ce
"""
import struct
import sys
from pathlib import Path

from archives import write_archives
import bank
import chamber
import classics
import dubstep
import themes
from make_patches import macro_amount
from playbook import MAPS


SOUNDS = themes.SOUNDS + classics.SOUNDS + dubstep.SOUNDS + chamber.SOUNDS
FOLDER = 'System/Synths/Patches/RIFT/'
ARCHIVE = 'RIFT-07-Performance.zip'
PATCHES = 'RIFT-07-Patches.zip'


def encode(m, schema, sound, design):
    assert sound.name == design.name
    ids = m.param_ids()
    settings = {**sound.settings, 'Smooth Hz': design.smooth_hz}
    menus = schema['menus']
    macros = {mac['index']: mac.copy() for mac in schema['macros']}

    def slot(index, source, dest, depth):
        settings[f'R{index} Source'] = menus['Source'].index(source)
        settings[f'R{index} Dest'] = menus['Dest'].index(dest)
        settings[f'R{index} Depth'] = depth

    link = design.link
    assert link.pad in (5, 6) and 1 <= link.slot <= 6
    slot(7, link.source, f'Depth {link.slot}', 0)
    for number, pad in enumerate(design.pads, 1):
        mac = macros[number-1]
        mac['name'] = pad.label
        slot(number, pad.source, pad.dest, pad.depth if number == 3 else 0)
        if number == 3:
            continue  # bank.patch applies the original M3 destinations below.
        changes = {f'R{number} Depth': pad.depth, pad.knob: pad.travel}
        if number == link.pad:
            changes['R7 Depth'] = link.depth
        if number == 2 and sound.bite and 'Sustain' in sound.bite:
            changes['Sustain'] = sound.bite['Sustain']
        mods = []
        for name, delta in changes.items():
            p = schema['params'][ids[name]]
            amount = macro_amount(p, delta, mac['bipolar'])
            assert not p['is_enum'] and name != 'Volume' and 0 < abs(amount) <= 2, (sound.name, name)
            mods.append((p['id'], struct.unpack('<f', struct.pack('<f', amount))[0]))
        mac['modifiers'] = mods
    return bank.patch(m, dict(schema, macros=list(macros.values())), settings,
                      sound.rift, sound.gesture, sound.pressure)[0]


def controls(params, patch, positions, velocity=100, pressure=0, *, clamp=True):
    """Sum active CE modifiers before clamping, always starting from saved knobs."""
    values = [entry['value'] for entry in patch['params'][:-1]]
    assert len(values) == len(params)
    final = bank.macro_values(params, values, patch['macros'], positions, velocity, pressure, clamp=clamp)
    for i, value in final.items():
        values[i] = value
    return values


def guide():
    lines = ['# RIFT 0.7 · Performance 01–54', '',
             'For Mono HQ 0.7. Back up your patches before replacing the same filenames.',
             'M1, M4, M5 and M6 start in the middle. M2 and M3 start at zero.',
             'Use Tracker step FX to move the macros. M3 retains each original signature move.',
             'Routes 1, 2, 4, 5 and 6 follow the matching macro numbers. R3 moves at rest.',
             'R7 changes another depth. R8 is free. Velocity and pressure keep their original assignments.']
    for sound, design in zip(SOUNDS, MAPS, strict=True):
        lines += ['', '## '+sound.name, sound.gesture.description, '']
        for i, pad in enumerate(design.pads, 1):
            if i == 3:
                effect = ', '.join(sound.rift) + f'. At rest: {pad.source} → {pad.dest}'
            else:
                effect = f'{pad.source} → {pad.dest} ({pad.depth:+.0%}), {pad.knob}'
                if i == design.link.pad:
                    effect += f', {design.link.source} → Depth {design.link.slot}'
                if i == 2 and sound.bite and 'Sustain' in sound.bite:
                    effect += ', Sustain'
            lines.append(f'- M{i} {pad.label}: {effect}')
    return '\n'.join(lines)+'\n'


def patches(m, schema):
    """Encode and check 01–54 for both the standalone and official banks."""
    files = {}
    signatures = [set() for _ in range(6)]
    for n, (sound, design) in enumerate(zip(SOUNDS, MAPS, strict=True), 1):
        assert int(sound.name[:2]) == n
        data = encode(m, schema, sound, design)
        patch, tail = bank.decode_patch(data)
        assert not tail and len(patch['params']) == 192
        macros = patch['macros']
        assert [mac['bipolar'] for mac in macros[:6]] == [True, False, False, True, True, True]
        assert len({mac['name'] for mac in macros[:6]}) == 6
        for i, mac in enumerate(macros[:6]):
            assert 0 < len(mac['name']) <= 7
            mods = mac['modifiers'][:mac['modifiersCount']]
            signatures[i].add(tuple(sorted((v['paramId'], v['amount']) for v in mods)))
        files[FOLDER+sound.name+'.patch'] = data
    assert len(files) == 54 and all(len(group) == 54 for group in signatures), list(map(len, signatures))
    print('PASS 54 unique mappings per macro, 54 native patch round trips')
    return files


def build(image, ce):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    m = bank.Rack(str(image), pre_alloc=4096)
    schema = bank.editor(m, ce, voices=(1, 1))
    files = patches(m, schema)
    write_archives(image.parent, {
        PATCHES: files,
        ARCHIVE: {'System/Synths/RIFT.psyn': image.read_bytes(), 'README.md': guide().encode(), **files},
    })
    return m, schema


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
