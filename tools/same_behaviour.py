"""Compare a trusted historical checkout and this build with the same ARM host."""
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import psyn_emu as emu
from preset_audition import Player

ROOT = Path(__file__).resolve().parents[1]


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
    if machine.violations:
        raise ValueError(machine.violations)
    header = vars(machine.header)
    result = {'metadata': metadata, 'strings': strings,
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
    return result


def compare(base):
    base = subprocess.check_output(['git', 'rev-parse', '--verify', base + '^{commit}'], text=True).strip()
    with tempfile.TemporaryDirectory(prefix='mote-compare-') as temp:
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
        print('Identical metadata, format sweeps, native scenes and 28 ARM chord renders vs', base)


if __name__ == '__main__':
    compare(sys.argv[1])
