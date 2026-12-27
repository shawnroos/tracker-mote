"""Build the TINES bank from packed metadata, verify the bytes, then stage a local ZIP."""
import argparse
from hashlib import sha256
from importlib import import_module
from pathlib import Path
import subprocess
import tempfile
import wave
import zipfile

import patch_codec as codec
from emu.abi import FLAG_SAMPLE_SLOTS
from patch_keys import PATCH_IDS, PATCH_KEYS
from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine
from psyn_common import Header
from sounds import SOUNDS

HERE = Path(__file__).resolve().parent
VERSION = '0.1.0-rc4'
# CLI and archive names, source module, first slot in the TINES patch folder.
ADDONS = {
    'Bent-Metal': ('bent_metal', 17),
    'Found-Objects': ('found_objects', 25),
    'Timber': ('timber', 33),
    'Backline': ('backline', 41),
    'Low-End': ('low_end', 49),
    'Plucked': ('plucked', 57),
    'Machines': ('machines', 65),
    'Organisms': ('organisms', 73),
    'Broken-Physics': ('broken_physics', 81),
}
MACROS = ['Human', 'Touch', 'Bark', 'Hold', 'Float', 'Age', 'Velocity', 'Pressure']


def make_patch(machine, values, velocity, pressure):
    meta = machine.metadata
    ids = PATCH_IDS
    assert not (values.keys() - ids.keys()), values.keys() - ids.keys()
    patch = codec.new_message('Patch')
    patch['instrumentTypeId'] = machine.header.type_id_play_tracker
    patch['sequencer'] = codec.default_sequencer()
    # No Voice section: the CE loader does not append Voice Sleep.
    for key, p in zip(PATCH_KEYS, firmware_params(meta), strict=True):
        value = values.get(key, p['default'])
        assert p['min'] <= value <= p['max']
        patch['params'].append({'value': value})
    for i, dest in enumerate(patch['macros']):
        dest['name'] = MACROS[i]
        if i < 6:
            src = meta['macros'][i]
            assert src['name'] == MACROS[i]
            dest['bipolar'] = src['bipolar']
            mods = src['modifiers']
        else:
            sends = velocity if i == 6 else pressure
            mods = [(ids[name], amount) for name, amount in sends.items()]
        assert 1 <= len(mods) <= 5
        dest['modifiersCount'] = len(mods)
        for slot, (pid, amount) in enumerate(mods):
            assert 0 < abs(amount) <= 2 and meta['params'][pid]['macro_op'] == 0
            dest['modifiers'][slot].update(paramId=pid, amount=amount)
    return patch


def routes(patch):
    # PatchImpl_perf.cpp: additive amounts, unit ranges; bipolar reaches half.
    for macro in patch['macros']:
        row = [0.] * len(patch['params'])
        for mod in macro['modifiers'][:macro['modifiersCount']]:
            idx = mod['paramId']
            assert 0 <= idx < len(row) and row[idx] == 0
            row[idx] = mod['amount'] * (.5 if macro['bipolar'] else 1.)
        yield row


def render(renderer, patch, target, *args, score=()):
    rows = [[p['value'] for p in patch['params']], *routes(patch)]
    for event in score:
        assert 4 <= len(event) <= 7
        rows.append((*event, *([0] * (7 - len(event)))))
    raw = '\n'.join(' '.join(map(str, row)) for row in rows)
    return subprocess.check_output([renderer, target, *args], input=raw, text=True).strip()


def check_decoder(decoder, path, patch):
    fields = dict(line.split('=', 1) for line in
                  subprocess.check_output([decoder, path], text=True).splitlines())
    assert fields['instrumentTypeId'] == '711'
    assert int(fields['params_count']) == len(patch['params'])
    assert all(fields[f'sample.{i}'] == '|0' for i in range(4))
    for i, p in enumerate(patch['params']):
        present, value = fields[f'param.{i}'].split(',')
        assert present == '1' and codec.float_bits(float(value)) == codec.float_bits(p['value'])
    for i, macro in enumerate(patch['macros']):
        name, polarity, count, *mods = fields[f'macro.{i}'].split('|')
        assert (name, int(polarity), int(count)) == (MACROS[i], macro['bipolar'], macro['modifiersCount'])
        for j in range(int(count)):
            pid, amount = mods[j].split(':')
            expected = macro['modifiers'][j]
            assert int(pid) == expected['paramId'] and abs(float(amount)-expected['amount']) < 1e-6


def load_patch(machine, voices, patch):
    """Load the CE patch and return its per-voice velocity/pressure dispatch."""
    params = firmware_params(machine.metadata)
    stored = [p['value'] for p in patch['params']]
    ok, base, notes = firmware_deserialize(params, stored, patch['instrumentTypeId'] == 711)
    assert ok and not notes and base == stored
    for v in voices:
        machine.audio('voice_reset', [v])
    for i, x in enumerate(base):
        machine.set_param(voices, i, x)
    vel, pressure = list(routes(patch))[6:]
    # Replay CE final parameter dispatch before each strike, then add pressure.
    def modulate(v, speed, force):
        for i, (a, b) in enumerate(zip(vel, pressure)):
            if a or b:
                value = base[i] + speed/127*a + force*b
                machine.notify_final([v], i, min(1., max(0., value)))
    return modulate


def check_arm(machine, voices, patch):
    modulate = load_patch(machine, voices, patch)
    keys = list(zip(voices, (41, 57, 64, 67), (80, 65, 72, 105)))
    for v, note, speed in keys:
        modulate(v, speed, 0.)
        machine.note_on(v, note, speed)
    energy = peak = 0.
    for t in range(64):
        if t == 32:
            for v, _, speed in keys:
                modulate(v, speed, .6)
        if t == 48:
            for v, note, _ in keys:
                machine.note_off(v, note)
        blocks = [machine.render(v)[0] for v in voices]
        mixed = list(map(sum, zip(*blocks)))
        left, right = machine.post_process(voices[0], mixed, mixed)
        for x in left + right:
            assert abs(x) < .981
            energy += x*x
            peak = max(peak, abs(x))
    assert energy > 1 and not machine.violations and not machine.forbidden_calls
    return peak


def check_id(ce, machine):
    h = machine.header
    assert h.code_name == h.display_name == h.patch_folder == 'TINES' and h.type_id_play_tracker == 711
    assert h.default_voices == h.max_voices == 4 and h.output_channels == 2
    assert not h.flags & FLAG_SAMPLE_SLOTS and not machine.metadata['sample_slots']
    assert h.loaded_size + 128 + h.reloc_count*4 == len(machine.blob)
    assert not machine.reloc_stats['skipped']
    factory = list((ce/'synth/prebuilt').glob('*.psyn'))
    assert factory and all(Header(p.read_bytes()).type_id_play_tracker != 711 for p in factory)
    paths = list((ce/'sd-card/System/Synths/Patches').rglob('*.patch'))
    assert len(paths) > 100
    n = len(firmware_params(machine.metadata))
    for path in paths:
        data, _ = codec.decode_patch(path.read_bytes())
        assert data['instrumentTypeId'] != 711 and len(data['params']) not in (n-1, n, n+1), path
    print(f'ID and parameter counts checked against {len(factory)} CE images, {len(paths)} patches')


def package(dest, engine, patches, sounds, addon):
    guide_file = f'{addon.upper()}.txt' if addon else 'INSTALL.txt'
    guide = (HERE/guide_file).read_text().replace('@VERSION@', VERSION)
    if addon:
        guide += '\n'
    for i, (name, description, *_) in enumerate(sounds):
        t = i * (8 if addon else 5)
        guide += f'{t//60}:{t%60:02}  {name}  /  {description}\n'
    files = {'START HERE.txt': guide.encode(), 'LICENSE.txt': (HERE.parent/'LICENSE').read_bytes()}
    if not addon:
        files = {'System/Synths/TINES.psyn': engine.read_bytes(), **files}
    for path in patches:
        files['System/Synths/Patches/TINES/' + path.name] = path.read_bytes()
    assert len(files) == len(sounds) + (2 if addon else 3)
    dest.mkdir(exist_ok=True, parents=True)
    bundle = dest / f'TINES-{addon or VERSION}.zip'
    with tempfile.TemporaryDirectory(dir=dest) as directory:
        candidate = Path(directory)/bundle.name
        with zipfile.ZipFile(candidate, 'w') as z:
            for name, data in files.items():
                info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                info.external_attr = 0o100644 << 16
                z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(candidate) as z:
            assert z.testzip() is None and z.namelist() == list(files)
            for name, data in files.items():
                assert z.read(name) == data
        candidate.replace(bundle)
    checksum = sha256(bundle.read_bytes()).hexdigest()
    bundle.with_suffix('.zip.sha256').write_text(f'{checksum}  {bundle.name}\n')
    print(bundle, checksum)


def main(out, ce, decoder, dest, *, addon=None):
    sounds, scores = SOUNDS, {}
    if addon:
        module, first = ADDONS[addon]
        collection = import_module(module)
        sounds, scores = collection.SOUNDS, collection.SCORES
        assert [name for name, *_ in sounds] == list(scores)
        assert [name[:2] for name in scores] == [str(i) for i in range(first, first + 8)]
    if not __debug__:
        raise RuntimeError('Bank checks require assertions')
    engine = out/'human-arm/TINES.psyn'
    machine = Machine(str(engine))
    meta = machine.create_metadata()
    check_id(ce, machine)
    assert len(firmware_params(meta)) == meta['param_count'] == len(PATCH_IDS) == 98
    voices = [machine.create_voice(i) for i in range(4)]
    allocations = machine.arena.alloc_calls
    bank = out/(addon.lower() if addon else 'bank')
    bank.mkdir(exist_ok=True)
    renderer = out/'bank-render'
    audio, patches, matrix, performances = [], [], [], []
    for name, description, values, velocity, pressure in sounds:
        assert len(name) <= 31 and name.isascii() and '/' not in name
        patch = make_patch(machine, values, velocity, pressure)
        vol = float(render(renderer, patch, '--level'))
        patch['params'][PATCH_IDS['Volume']]['value'] = vol
        path = bank/(name+'.patch')
        path.write_bytes(codec.encode_patch(patch))
        decoded, tail = codec.decode_patch(path.read_bytes())
        assert not tail and codec.encode_patch(decoded) == path.read_bytes()
        check_decoder(decoder, path, decoded)
        if addon:
            take = bank/(name+'-performance.wav')
            render(renderer, decoded, take, '--performance', score=scores[name])
            with wave.open(str(take)) as wav:
                assert wav.getparams()[:4] == (2, 2, 44100, 8*44100)
                performances.append(wav.readframes(wav.getnframes()))
        elif not patches:
            assert name == '01 Stage 77'
            render(renderer, decoded, out/'TINES-Metallicity.wav', '--tines')
        preview = bank/(name+'.wav')
        results = render(renderer, decoded, preview)
        print(name, results, flush=True)
        with wave.open(str(preview)) as wav:
            assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()) == (2, 2, 44100, 220500)
            part = wav.readframes(wav.getnframes())
            assert part not in audio and len(part) == 882000
            audio.append(part)
        if any(p['value'] for p in decoded['params'][PATCH_IDS['Env 1 > Tines']:]):
            pair = bank/(name+'-matrix.wav')
            render(renderer, decoded, pair, '--matrix')
            with wave.open(str(pair)) as wav:
                assert wav.getnframes() == 441000 and wav.getnchannels() == 2
                matrix.append(wav.readframes(wav.getnframes()))
        patches.append(path)
    for path in patches:
        patch, _ = codec.decode_patch(path.read_bytes())
        peak = check_arm(machine, voices, patch)
        print(f'ARM {path.stem} peak {peak:.3f}', flush=True)
    assert machine.arena.alloc_calls == allocations
    assert len(sounds) == len(set(patches)) == (8 if addon else 16)
    assert len(matrix) == (8 if addon else 4)
    reels = [('Bank', audio), ('Matrix', matrix)]
    if addon:
        reels = [(addon, performances), (addon+'-AB', matrix), (addon+'-Keys', audio)]
    for title, clips in reels:
        with wave.open(str(out/f'TINES-{title}.wav'), 'wb') as wav:
            wav.setparams((2, 2, 44100, 0, 'NONE', 'not compressed'))
            wav.writeframes(b''.join(clips))
    package(dest, engine, patches, sounds, addon)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for title in ADDONS:
        group.add_argument('--'+title.lower(), dest='addon', action='store_const', const=title)
    for arg in ('out', 'ce', 'decoder', 'dest'):
        parser.add_argument(arg, type=Path)
    main(**vars(parser.parse_args()))
