"""Extract the six additions for Mote 0.3.0 owners, never their existing files."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

import patch_codec
from space_sounds import ADDITIONS

# SHA-256 over sorted (path, NUL, binary SHA-256) of the 48 System/ files
# shipped in Mote-0.3.0.zip. No historical build directory needed.
CLASSIC_SPACE = 'b7a08bf74232e96bb35b3a3ad72e562fad7aea2c2e016a014598fd05fd1a5d56'


def extract(source):
    target = source.with_name(source.stem + '-patches.zip')
    temp = target.with_suffix('.zip.part')
    names = sorted('System/Synths/Patches/MOTE3/' + p['name'] + '.patch' for p in ADDITIONS)
    with ZipFile(source) as z:
        previous = sorted(n for n in z.namelist() if n.startswith('System/') and n not in names)
        digest = sha256(b''.join(n.encode() + b'\0' + sha256(z.read(n)).digest() for n in previous))
        if digest.hexdigest() != CLASSIC_SPACE or len(set(names)) != 6:
            raise ValueError('Expected the unchanged 0.3.0 engine and bank plus six patches')
        files = {n: z.read(n) for n in names}
        for name, data in files.items():
            patch, _ = patch_codec.decode_patch(data)
            values = [p['value'] for p in patch['params']]
            if not (patch['instrumentTypeId'] == 78 and len(values) == 57 and
                    0 < values[15] < 1 and values[54] > 0 and values[55] == 0):
                raise ValueError(f'{name}: expected Mote 3 with reverb, shimmer and live input')
        try:
            with ZipFile(temp, 'w') as out:
                for name, data in files.items():
                    out.writestr(z.getinfo(name), data)
            with ZipFile(temp) as out:
                if out.namelist() != names or any(out.read(n) != files[n] for n in names):
                    raise ValueError('Patch update did not round-trip')
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
    print('ok 48 unchanged payloads, six new patches:', target)


if __name__ == '__main__':
    extract(Path(sys.argv[1]))
