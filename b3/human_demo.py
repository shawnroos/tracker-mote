"""Same on-grid notes and MIDI velocities for all four M5 settings."""
from array import array
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from demo import Take, save
from device import Device, Part
from emu.abi import SAMPLE_RATE
from patch_codec import decode_patch
from presets import ENGINE, PATCHES


def render(archive, out):
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        m = Device(z.extract(ENGINE,tmp))
        p = Part(m)
        patch, tail = decode_patch(z.read(PATCHES + 'Night Train.patch'))
        if tail or patch['macros'][4]['name'] != 'Humanize':
            raise ValueError('missing Humanize')
        audio = array('h')
        for amount in (0,.5,.75,1):
            p.load(patch)
            p.macro(4,amount)
            t = Take(p)
            a,b,c = (48,58,63,67),(53,63,68,72),(55,65,70,74)
            for start, length, notes in [(0,330,a),(500,140,a),(875,180,a),
                                         (1250,315,b),(1750,155,b),(2125,145,c),
                                         (2500,175,b),(2875,820,a)]:
                if start > t.ms:
                    t.hold(start - t.ms)
                t.hold(length,*notes)
            clip,_ = t.finish(f'M5 {amount:.0%}')
            audio.extend(clip)
            audio.extend([0]*(8*int(SAMPLE_RATE) - len(clip)))
        p.close()
        if m.violations or m.forbidden_calls:
            raise RuntimeError((m.violations,m.forbidden_calls))
        save(out/'B3K-Humanize.wav',audio)


if __name__ == '__main__':
    render(*map(Path,sys.argv[1:]))
