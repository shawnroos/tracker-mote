"""Compare a trusted historical checkout and this build with the same ARM host."""
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import psyn_emu as emu
from emu.checks.patches import resolve_patch_sample
from preset_audition import Player
from emu.checks.modulation import MOD_REFERENCE_SCENE

ROOT = Path(__file__).resolve().parents[1]


def arm_scene(binary, sample, seconds, tempo, tone, controls, events):
    machine = emu.Machine(binary)
    machine.create_metadata()
    voices = [machine.create_voice(i) for i in range(4)]
    machine.apply_defaults(voices)
    for i, value in enumerate(controls):
        machine.set_param(voices, i, value)
    if not tone:
        pcm, channels, rate = sample
        machine.set_sample(pcm, channels=channels, rate=rate)
    machine.set_tempo(tempo)
    notes = {}
    index = 0
    digest = hashlib.sha256()
    for start in range(0, round(seconds * 44100), 128):
        while events and events[0][0] <= start / 44100:
            _, note, velocity = events.pop(0)
            if note < 0:
                for voice, key in notes.items():
                    machine.note_off(voice, key)
                notes.clear()
            else:
                voice = voices[index % 4]
                index += 1
                machine.note_on(voice, int(note), round(127 * velocity))
                notes[voice] = int(note)
        for voice in voices:
            if machine.is_active(voice):
                for channel in machine.render(voice):
                    digest.update(struct.pack('<128f', *channel))
    if (events or not index or machine.violations or machine.forbidden_calls or
            digest.digest() == hashlib.sha256().digest()):
        raise ValueError('Invalid ARM scene: %s' % machine.violations)
    return digest.hexdigest()


def arm_demos(binary, sample, metadata):
    result = {}
    for line in (ROOT / 'host/out/scenes.txt').read_text().splitlines():
        name, seconds, tempo, tone, *data = line.split()
        values = list(map(float, data))
        events = list(zip(*[iter(values[52:])] * 3, strict=True))
        result['ARM ' + name] = arm_scene(binary, sample, float(seconds), float(tempo),
                                           bool(int(tone)), values[:52], events)
    if len(result) != 12:
        raise ValueError('Expected 12 ARM scenes')
    for name, overrides in [('ref', {}), ('mod_ref', MOD_REFERENCE_SCENE)]:
        controls = [overrides.get(p['name'], p['default']) for _, p in sorted(metadata['params'].items())]
        result['ARM ' + name] = arm_scene(binary, sample, 200 * 128 / 44100, 120, False,
                                           controls, [(0, 60, 100 / 127)])
    return result


def fingerprint(root):
    build = root / 'build'
    binary = str(build / 'MOTE.psyn')
    machine = emu.Machine(binary)
    metadata = machine.create_metadata()
    machine.apply_defaults([])
    strings = {}
    for i, p in metadata['params'].items():
        values = [p['default']] + [p['min'] + (p['max'] - p['min']) * j / 32 for j in range(33)]
        if p['is_enum']:
            values.extend(range(int(p['min']), int(p['max']) + 1))
        strings[i] = [machine.format_param(i, value) for value in values]
    ids = {p['name']: i for i, p in metadata['params'].items()}
    for lfo in ('LFO 1 ', 'LFO 2 '):
        machine.set_param([], ids[lfo + 'Sync'], 1)
        machine.set_param([], ids[lfo + 'Dest'], 4)
        for name in ('Rate', 'Depth'):
            i = ids[lfo + name]
            p = metadata['params'][i]
            strings[lfo + name] = [machine.format_param(i, p['min'] + (p['max'] - p['min']) * j / 128)
                                   for j in range(129)]
    if machine.violations:
        raise ValueError(machine.violations)
    header = vars(machine.header)
    # The bridge serializes Flat and 33 but not the SDK's 23 layout.
    # Only infer 23 from Flat while the explicit alias is the sole use.
    plugin = root / 'src/skan.cpp'
    source = (plugin if plugin.exists() else root / 'src/mote.cpp').read_text()
    if source.count('layout23') != 1 or 'metadata.layout23 = metadata.layoutFlat;' not in source:
        raise ValueError('Cannot infer layout23 from layoutFlat; inspect the SDK layout')
    result = {'metadata': metadata, 'strings': strings, 'layout23': metadata['flat'],
              'header': {k: header[k] for k in ('magic', 'api_version', 'flags', 'type_id_wave',
                         'type_id_play_tracker', 'code_name', 'display_name', 'patch_folder',
                         'default_voices', 'max_voices', 'output_channels', 'renders_aux_sends')}}
    scenes = sorted((root / 'host/out').glob('[0-9]*.wav'))
    patches = sorted((build / 'patches').glob('*.patch'))
    if len(scenes) != 12 or len(patches) != 28:
        raise ValueError('Expected 12 native scenes and 28 patches')
    for path in scenes + [build / 'host' / (name + '.f32') for name in
                          ('ref_scene', 'ref_scene_mod', 'regress_new')]:
        result[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    result.update(arm_demos(binary, emu.read_wav_pcm(str(build / 'samples/Mote_Chord.wav')), metadata))
    native = build / 'host/parity_patch'
    subprocess.run(['clang++', '-std=c++20', '-O2', '-I', root / 'src',
                    ROOT / 'host/parity_patch.cpp', '-o', native], check=True)
    for patch in patches:
        player = Player(emu, binary, patch.read_bytes(), str(build / 'samples'),
                        str(root / 'third_party/tracker-ce/sd-card/System/Synths/Samples'))
        if player.problems:
            raise ValueError(player.problems)
        digest = hashlib.sha256()
        for voice, note in zip(player.voices, (48, 55, 60, 64), strict=True):
            player.m.note_on(voice, note, 100)
        for _ in range(400):
            for voice in player.voices:
                for channel in player.m.render(voice):
                    digest.update(struct.pack('<128f', *channel))
        if player.m.violations:
            raise ValueError(player.m.violations)
        result[patch.name] = digest.hexdigest()
        sample_path = resolve_patch_sample(player.sample_path, player.m.header.code_name,
                                     str(build / 'samples'),
                                     str(root / 'third_party/tracker-ce/sd-card/System/Synths/Samples'))
        raw = subprocess.check_output([native, sample_path], input=struct.pack('<52f', *player.values[:52]))
        if len(raw) != 4 * 400 * 128 * 2 * 4 or not any(raw):
            raise ValueError('Missing native audio: ' + patch.name)
        result['native ' + patch.name] = hashlib.sha256(raw).hexdigest()
        result['file ' + patch.name] = hashlib.sha256(patch.read_bytes()).hexdigest()
    return result


def compare(base):
    base = subprocess.check_output(['git', 'rev-parse', '--verify', base + '^{commit}'], text=True).strip()
    with tempfile.TemporaryDirectory(prefix='skan-compare-') as temp:
        other = Path(temp) / 'base'
        subprocess.run(['git', 'clone', '-q', '--local', str(ROOT), str(other)], check=True)
        subprocess.run(['git', 'checkout', '-q', '--detach', base], cwd=other, check=True)
        for directory in ('third_party', '.venv'):
            (other / directory).symlink_to(ROOT / directory)
        subprocess.run(['make', 'test', 'render', 'patches'], cwd=other, check=True)
        before = fingerprint(other)
        after = fingerprint(ROOT)
        changed = [key for key in before.keys() | after.keys() if before.get(key) != after.get(key)]
        if changed:
            sys.exit('Behaviour changed: ' + ', '.join(sorted(changed)))
        print('Identical metadata, format sweeps, 12 demos, references and 28 patches (ARM and native) vs', base)


if __name__ == '__main__':
    compare(sys.argv[1])
