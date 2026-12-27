"""Build a sample-free CE patch bank using the packed STRUNG engine's metadata."""
import hashlib
import re
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

import patch_codec as codec
from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine
from patch_keys import PATCH_IDS
from unstrung import SOUNDS

PATCH_DIR = 'System/Synths/Patches/STRUNG/Presets'
ARCHIVE = 'Unstrung.zip'


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def make_patch(machine, params, sound):
    ids = PATCH_IDS
    values = [p['default'] for p in params]
    for name, value in {'Instrument': sound.instrument, **sound.settings}.items():
        i = ids[name]
        p = params[i]
        if isinstance(value, str):
            assert p['is_enum'], name
            choices = {machine.format_param(i, n): n for n in range(int(p['min']), int(p['max']) + 1)}
            value = choices[value]
        assert p['min'] <= value <= p['max'], (name, value)
        assert not p['is_enum'] or int(value) == value, (name, value)
        values[i] = f32(value)

    patch = codec.new_message('Patch')
    patch['instrumentTypeId'] = machine.header.type_id_play_tracker
    patch['params'] = [{'value': v} for v in values]
    patch['sequencer'] = codec.default_sequencer()
    # Preserve the native macros unless the patch specifies its own M6.
    # Custom gestures are unipolar, in fractions of the knob range.
    macros = dict(machine.metadata['macros'])
    macros.setdefault(6, {'name': 'Velocity', 'bipolar': False, 'modifiers': []})
    mods = []
    for name, delta in sound.changes.items():
        i = ids[name]
        p = params[i]
        assert not p['is_enum'] and p['macro_op'] == 0, name
        assert p['min'] - 1e-6 <= values[i] + delta <= p['max'] + 1e-6, (sound.name, name, delta)
        mods.append((i, delta / (p['max'] - p['min'])))
    if mods:
        assert 2 <= len(mods) <= 5
        macros[5] = {'name': sound.gesture, 'bipolar': False, 'modifiers': mods}
    else:
        assert macros[5]['name'] == sound.gesture and macros[5]['bipolar']
    assert set(macros) == set(range(8)) and macros[4]['name'] == 'Humanize'
    for index, spec in macros.items():
        slot = patch['macros'][index]
        assert 0 < len(spec['name']) <= 20 and spec['name'].isascii()
        slot.update(name=spec['name'], bipolar=spec['bipolar'], modifiersCount=len(spec['modifiers']))
        for k, (i, amount) in enumerate(spec['modifiers']):
            assert 0 < abs(amount) <= 2 and 0 <= i < len(params)
            slot['modifiers'][k] = {'paramId': i, 'amount': f32(amount)}
    return patch


def check_file(path, decoder, params, expected):
    data = path.read_bytes()
    patch, tail = codec.decode_patch(data)
    assert not tail and patch == expected and codec.encode_patch(patch) == data
    stored = [p['value'] for p in patch['params']]
    assert firmware_deserialize(params, stored, True) == (True, stored, [])
    # Also read through the pinned firmware's nanopb descriptors; a
    # symmetric mistake in our Python encoder/decoder must not pass.
    output = subprocess.check_output([decoder, path], text=True)
    fields = dict(line.split('=', 1) for line in output.splitlines())
    assert fields['instrumentTypeId'] == '712' and fields['params_count'] == str(len(params))
    assert fields['sequencer'] == '1,0,3,1,1,0'
    assert all(fields[f'sample.{i}'] == '|0' for i in range(4))
    for i, want in enumerate(stored):
        present, value = fields[f'param.{i}'].split(',')
        assert present == '1' and f32(float(value)) == want, (path, i)
    for i, macro in enumerate(patch['macros']):
        label, bipolar, count, *mods = fields[f'macro.{i}'].split('|')
        assert (label, int(bipolar), int(count)) == (macro['name'], macro['bipolar'], macro['modifiersCount'])
        assert len(mods) == len(macro['modifiers'])
        for item, wanted in zip(mods, macro['modifiers']):
            target, amount = item.split(':')
            assert int(target) == wanted['paramId'] and f32(float(amount)) == wanted['amount']


def build(image, decoder, out):
    m = Machine(str(image))
    params = firmware_params(m.create_metadata())
    assert m.header.code_name == m.header.patch_folder == 'STRUNG' and m.header.type_id_play_tracker == 712
    assert len(params) == len(PATCH_IDS) == 125 and not m.metadata['sample_slots']
    assert len(SOUNDS) == len({s.name.lower() for s in SOUNDS}) == 16
    assert [s.instrument for s in SOUNDS] == ['Koto', 'Shamisen'] * 8
    assert [s.name for s in SOUNDS[:2]] == ['Koto', 'Shamisen']
    assert all(not s.settings and not s.changes for s in SOUNDS[:2])
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    guide = ['UNSTRUNG / 16 patches for STRUNG V10 (Tracker CE, type 712)',
             '01-04 Natural / 05-08 Hairline / 09-12 Mirage / 13-16 Rupture',
             '01 and 02 use the dry factory settings. M6 Sustain is bipolar; start in the centre.',
             'Patches only. Requires the 125-control STRUNG engine.', 'Engine SHA256: ' + digest, '',
             'Merge the 16 .patch files into ' + PATCH_DIR + '/ under your existing system root.',
             'Back up first. Do not replace your System folder or overwrite personal patches.',
             'Use four voices. Hold notes for at least a second. Try 120 BPM first.',
             'M1 Hand / M2 Bachi / M3 Press / M4 Sawari / M5 Humanize / M6 varies per patch.', '']
    out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        files = {}
        for n, sound in enumerate(SOUNDS, 1):
            name = f'{n:02} {sound.name}'
            assert re.fullmatch('[a-zA-Z0-9 ]{1,31}', name)
            path = folder / (name + '.patch')
            patch = make_patch(m, params, sound)
            path.write_bytes(codec.encode_patch(patch))
            check_file(path, decoder, params, patch)
            files[f'{PATCH_DIR}/{path.name}'] = path.read_bytes()
            m6 = patch['macros'][5]
            targets = m6['modifiers'][:m6['modifiersCount']]
            guide += [f'{name} / {sound.instrument} / M6 {sound.gesture}', sound.description,
                      'Moves: ' + ', '.join(params[mod['paramId']]['name'] for mod in targets), '']
            print(name, sound.instrument, 'M6:', sound.gesture, 'nanopb OK')
        files['Unstrung.txt'] = ('\n'.join(guide) + '\n').encode('ascii')
        # A stable timestamp and fixed member order make rebuilds byte-comparable.
        with ZipFile(folder / ARCHIVE, 'w') as z:
            for name, data in files.items():
                z.writestr(ZipInfo(name), data)
        with ZipFile(folder / ARCHIVE) as z:
            assert z.namelist() == list(files) and all(z.read(n) == data for n, data in files.items())
        (folder / ARCHIVE).replace(out / ARCHIVE)
    print(out / ARCHIVE, 'engine', digest)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        sys.exit('Use Python with assertions: bank.py STRUNG.psyn patch_decode output')
    build(*map(Path, sys.argv[1:]))
