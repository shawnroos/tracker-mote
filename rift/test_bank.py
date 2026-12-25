"""Regression checks for the official 0.7 bank. Run with a packed Mono HQ image."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import bank
import official
import performance
from archives import write_archives


# From the verified 0.7 release, independent of source encoders and ZIP timestamps.
BASELINES = {
    (1, 54): '699c07af34feeed984e36ff85747129262e02dbabb4b22338c8a7c55e0135aa5',
    (55, 58): 'e2f5a79724f2bad00652680c3ce6f58862d01b2002851c8be7b2f60f66e9b1ae',
    (59, 64): '30254226213960ad65892c0c916fa9cb96deffa2465518f15e22660f4d5ce1bf',
}


def check_macro_return():
    params = [{'min': 0, 'max': 1}] * 2
    macros = [dict(bipolar=False, modifiersCount=0, modifiers=[]) for _ in range(8)]
    macros[2].update(modifiersCount=2, modifiers=[dict(paramId=0, amount=1), dict(paramId=1, amount=1)])
    macros[6].update(modifiersCount=1, modifiers=[dict(paramId=1, amount=-.5)])
    saved = [.25, .75]
    live = {}
    for step, expected in [(1, {0: 1, 1: 1}), (0, {0: .25, 1: .25})]:
        live.update(bank.performance_values(params, saved, macros, 127, rift=step))
        assert live == expected, (step, live)
    print('PASS macro returns, overlapping velocity and clamp after summation')


def check_write_failure(directory):
    files = {'one.zip': {'one': b'first'}, 'two.zip': {'two': b'second'}}
    write_archives(directory, files)
    before = {name: (directory/name).read_bytes() for name in files}
    with patch.object(ZipFile, 'read', side_effect=[b'new', b'corrupt']):
        try:
            write_archives(directory, {name: {name: b'new'} for name in files})
        except ValueError as error:
            assert 'two.zip' in str(error)
        else:
            raise AssertionError('corrupt archive accepted')
    assert all((directory/name).read_bytes() == data for name, data in before.items())
    print('PASS failed read-back preserves both previous archives')


def check_release(image, ce):
    official.build(image, ce)
    with (ZipFile(image.with_name(official.FULL)) as full,
          ZipFile(image.with_name(official.PATCHES)) as patches,
          ZipFile(image.with_name(official.ADDITIONS)) as additions):
        assert full.read(official.ENGINE) == image.read_bytes()
        names = sorted(patches.namelist())
        assert len(names) == 64 and all(n.endswith('.patch') for n in names)
        assert sorted(additions.namelist()) == names[58:]
        assert all(additions.read(n) == patches.read(n) for n in names[58:])
        assert all(full.read(n) == patches.read(n) for n in names)
        for (start, end), expected in BASELINES.items():
            digest = sha256()
            for name in names[start-1:end]:
                digest.update(name.encode()+b'\0'+sha256(patches.read(name)).digest())
            assert digest.hexdigest() == expected, (start, end)
            print(f'PASS {start:02d}–{end:02d} released names and native patch bytes')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require assertions')
    check_macro_return()
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        check_write_failure(path)
        image = path/'RIFT.psyn'
        image.write_bytes(Path(sys.argv[1]).read_bytes())
        check_release(image, Path(sys.argv[2]))
