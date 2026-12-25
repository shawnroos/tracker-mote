"""Combine the 64-preset release and the reference bank into one presets-only ZIP."""
from pathlib import Path
import sys
from zipfile import ZipFile

from archives import write_archives
from patch_codec import decode_patch, encode_patch


FOLDER = 'System/Synths/Patches/RIFT/'
ARCHIVE = 'RIFT-92-Presets.zip'


def patches(path, count):
    with ZipFile(path) as archive:
        names = sorted(n for n in archive.namelist() if n.endswith('.patch'))
        assert len(names) == count, path
        for number, name in enumerate(names, 1):
            assert name.startswith(f'{FOLDER}{number:02d} ') and Path(name).parent == Path(FOLDER), name
            data = archive.read(name)
            patch, tail = decode_patch(data)
            assert not tail and patch['instrumentTypeId'] == 717, name
            yield Path(name).stem[3:], data, patch


def build(official, reference):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    sounds = {}
    for title, data, patch in patches(official, 64):
        assert len(patch['params']) == 192 and title not in sounds, title
        sounds[title] = data

    # Only 59–64 may overlap. Older references need Smooth Trig, Smooth Hz
    # and eight inactive routes inserted before the final Voice Sleep value.
    promoted = set(list(sounds)[58:])
    defaults = [{'value': v} for v in [1, 1.5] + [0]*24]
    for title, data, original in patches(reference, 34):
        params = original['params']
        if len(params) == 166:
            data = encode_patch(dict(original, params=params[:-1]+defaults+params[-1:]))
            restored, tail = decode_patch(data)
            del restored['params'][165:191]
            assert not tail and restored == original, title
        else:
            assert len(params) == 192, title
        if title in sounds:
            assert title in promoted and sounds[title] == data, title
            promoted.remove(title)
        else:
            sounds[title] = data

    assert not promoted and len(sounds) == len(set(sounds.values())) == 92
    files = {f'{FOLDER}{i:02d} {title}.patch': data for i, (title, data) in enumerate(sounds.items(), 1)}
    write_archives(official.parent, {ARCHIVE: files})


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
