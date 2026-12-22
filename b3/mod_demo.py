"""Two listening tests from the combined B3K bank, with no external effects."""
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
        m.set_tempo(120)
        p = Part(m)

        def start(name):
            patch,tail = decode_patch(z.read(PATCHES+name+'.patch'))
            if tail:
                raise ValueError(name)
            p.load(patch)
            return Take(p)

        def append(reel,t,name,seconds):
            clip,_ = t.finish(name)
            padding = 2*int(SAMPLE_RATE)*seconds - len(clip)
            assert 0 <= padding < SAMPLE_RATE
            reel.extend(clip)
            reel.extend([0]*padding)

        # Exactly one chord with no host automation or further strikes.
        reel = array('h')
        for name in ('Prism','Chopper','Frayed'):
            t = start(name)
            t.hold(5500,48,58,63,67)
            append(reel,t,name,6)
        save(out/'B3K-Hold.wav',reel)

        reel = array('h')
        a,b,c = (48,58,63,67),(53,63,68,72),(55,65,70,74)
        for name in ('Loose Hands','Ember','Undertow'):
            t = start(name)
            for start_ms,duration,chord,velocity in (
                    (0,375,a,102),(500,240,a,78),(875,490,a,117),
                    (1500,330,b,89),(2000,715,b,105),(2875,785,c,99),
                    (3750,410,b,111),(4375,310,b,79),(4875,540,c,114)):
                if start_ms > t.ms:
                    t.hold(start_ms-t.ms)
                p.play(chord,velocity)
                t.hold(duration,*chord)
            t.hold(5500-t.ms)
            p.play(a,96)
            # Simulate the system Pressure macro on just the upper two keys.
            mod = p.patch['macros'][7]['modifiers'][0]
            for i in range(40):
                pressure = max(0.,1.-abs(i-27)/12)
                m.notify_final([p.notes[n] for n in a[2:]],mod['paramId'],pressure*mod['amount'])
                t.hold(50,*a)
            append(reel,t,name,8)
        save(out/'B3K-Hands.wav',reel)
        p.close()
        assert not m.violations and not m.forbidden_calls


if __name__ == '__main__':
    render(*map(Path,sys.argv[1:]))
