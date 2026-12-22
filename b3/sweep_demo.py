"""Play the M4 assignments from the extracted ZIP, without external effects."""
from array import array
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from demo import Take, save
from device import Device, Part
from patch_codec import decode_patch
from presets import ENGINE, PATCHES


def render(archive, out):
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        m = Device(z.extract(ENGINE, tmp))
        p = Part(m)

        def start(name):
            patch, tail = decode_patch(z.read(PATCHES + name + '.patch'))
            if tail or patch['macros'][3]['name'] != 'Drawbars':
                raise ValueError(name)
            p.load(patch)
            return Take(p)

        # Keep the same keys down through all five stops and back.
        t = start('Bare Eight')
        chord = (53,60,63,69)
        t.hold(700,*chord)
        for section in range(4):
            for step in range(1,26):
                p.macro(3,(25*section+step)/100)
                t.hold(32,*chord)
            t.hold(550,*chord)
        for step in reversed(range(100)):
            p.macro(3,step/100)
            t.hold(18,*chord)
        t.hold(600,*chord)
        save(out/'B3K-Drawbars.wav',t.finish('Classic')[0])

        # Two other paths: float through a sustained pad, then put a
        # different registration on each offbeat using discrete M4 locks.
        t = start('Tide')
        for i in range(101):
            p.macro(3,i/100)
            t.hold(52,49,60,65,68)
        t.hold(2600)
        reel = array('h',t.finish('Air')[0])
        t = start('Cut')
        for i, value in enumerate((0,.25,.5,.75,1,.75,.5,.25,0)):
            p.macro(3,value)
            chord = (60,63,67,70) if i<4 or i==8 else (60,63,65,68)
            t.hold(155,*chord)
            t.hold(645)
        reel.extend(t.finish('Dub')[0])
        save(out/'B3K-Air-Dub.wav',reel)
        p.close()
        if m.violations or m.forbidden_calls:
            raise RuntimeError((m.violations,m.forbidden_calls))


if __name__ == '__main__':
    render(*map(Path,sys.argv[1:]))
