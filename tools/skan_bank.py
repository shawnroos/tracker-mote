"""Build SKAN's ID 78 factory bank without re-encoding saved parameters."""
from pathlib import Path
import sys

from patch_codec import decode_patch
from skan_params import SPACE_PATCH_COUNT


WAVS = {f'Mote_{name}.wav': f'SKAN_{name}.wav' for name in ('Bells', 'Chord', 'Vox')}


def rename_patch(data, folder='MOTE3'):
    """Only the sample slot may change. Leave all other protobuf bytes intact."""
    patch, tail = decode_patch(data)
    # CE stores a fixed array of four slots. Only slot zero belongs to SKAN.
    if patch['instrumentTypeId'] != 78 or any(s['filePath'] for s in patch['samples'][1:]):
        raise ValueError('Expected one sample slot on an ID 78 instrument')
    slot = patch['samples'][0]
    prefix, _, leaf = slot['filePath'].partition('/')
    if prefix != folder:
        return data
    old = slot['filePath'].encode()
    slot['filePath'] = 'SKAN/' + WAVS[leaf]
    new = slot['filePath'].encode()
    # The public folder was one character longer. Re-encode only those
    # factory files. Private MOTE saves have the same length as SKAN.
    if len(old) != len(new):
        from patch_codec import encode_patch
        result = encode_patch(patch, tail)
    else:
        if data.count(old) != 1:
            raise ValueError('Ambiguous sample path')
        result = data.replace(old, new)
    if decode_patch(result) != (patch, tail):
        raise ValueError('Sample rename affected another patch field')
    return result


def build(root):
    samples = root / 'skan-samples'
    bank = root / 'skan-patches'
    samples.mkdir(exist_ok=True)
    bank.mkdir(exist_ok=True)
    for src, dest in WAVS.items():
        (samples / dest).write_bytes((root / 'samples' / src).read_bytes())
    patches = sorted((root / 'space-patches').glob('*.patch'))
    changed = 0
    for src in patches:
        data = src.read_bytes()
        target = rename_patch(data)
        changed += data != target
        (bank / src.name).write_bytes(target)
    if (len(patches) != SPACE_PATCH_COUNT or changed != 8 or
            {p.name for p in bank.iterdir()} != {p.name for p in patches} or
            {p.name for p in samples.iterdir()} != set(WAVS.values())):
        raise ValueError('Unexpected SKAN bank contents')
    print(f'ok SKAN: {len(patches)} patches, {changed} bundled sample paths, {len(WAVS)} WAVs')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
