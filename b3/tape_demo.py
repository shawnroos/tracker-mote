"""Native tape bank. No external pitch modulation, effects or drums."""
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
        device = Device(z.extract(ENGINE, tmp))
        p = Part(device)

        def start(name):
            patch, tail = decode_patch(z.read(PATCHES + name + '.patch'))
            if tail or patch['macros'][5]['name'] != 'Tape Age':
                raise ValueError(name)
            p.load(patch)
            return Take(p)

        # Same notes, same wheel origin on each take. Match RMS only here.
        clips = []
        for age in (0, .30, .95):
            t = start('Still')
            p.macro(5, age)
            t.hold(3570, 53, 63, 68, 72)
            clips.append(t.finish(f'Tape Age {age:.0%}'))
        target = min(rms for _,rms in clips)
        comparison = array('h')
        for audio,rms in clips:
            comparison.extend(round(x*target/rms) for x in audio)
            comparison.extend([0]*(8*int(SAMPLE_RATE)-len(audio)))
        save(out/'B3K-Age.wav', comparison)

        # Leave one lane free for overlapping tails. No automated expression.
        t = start('Tide')
        for notes in ((49,65,68),(49,63,68),(48,63,68),(48,63,67),
                      (46,63,67),(46,61,65),(49,61,65),(49,65,68)):
            t.hold(1510,*notes)
        t.hold(2600)
        audio,_ = t.finish('Tide')
        save(out/'B3K-Tide.wav',audio)

        # Same 75 BPM offbeats as the dub mockup. Increase M6 halfway.
        t = start('Cut')
        a,b,c,d = (60,63,67,70),(60,63,65,68),(62,65,67,70),(59,62,65,68)
        for ms,length,chord in [
            (397,107,a),(1188,94,a),(1420,66,a),(2006,138,a),(2810,81,a),
            (3596,105,b),(4407,79,b),(5202,111,b),(5418,68,b),
            (6794,148,a),(7606,104,a),(8408,87,a),(8624,71,a),(9201,86,a),
            (9997,118,c),(10807,99,c),(11602,136,d)]:
            t.hold(ms-t.ms)
            if ms == 6794:
                p.macro(5,.68)
            t.hold(length,*chord)
        t.hold(12800-t.ms)
        cut,_ = t.finish('Cut')

        t = start('Roots')
        for bar,root in enumerate((48,53,48,55)):
            for ms,length,key in [(8,564,root),(1020,208,root+7),(1578,568,root),
                                  (2200,163,root+7),(2605,357,root+12 if bar!=3 else 59)]:
                t.hold(bar*3200+ms-t.ms)
                t.hold(length,key)
        t.hold(12800-t.ms)
        bass,_ = t.finish('Roots')
        if len(bass) != len(cut):
            raise ValueError('stem length mismatch')
        save(out/'B3K-Cut.wav',array('h',(round(.84*(a+b)) for a,b in zip(cut,bass))))
        p.close()
        if device.violations or device.forbidden_calls:
            raise RuntimeError((device.violations,device.forbidden_calls))


if __name__ == '__main__':
    render(*map(Path,sys.argv[1:]))
