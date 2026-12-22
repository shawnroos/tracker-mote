"""Level-matched comparisons. Both sides run their own extracted ARM code."""
from array import array
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from audition import riff
from demo import Take, save
from device import Device, Part
from emu.abi import SAMPLE_RATE
from patch_codec import decode_patch
from presets import ENGINE, PATCHES


def compare(out, name, clips, seconds):
    # Only attenuate. Use a single gain per take; preserve swell, click
    # levels and compression within each performance.
    level = min(rms for _,rms in clips)
    reel = array('h')
    for audio,rms in clips:
        pad = seconds*2*int(SAMPLE_RATE) - len(audio)
        if not 0 <= pad < SAMPLE_RATE:
            raise ValueError((name,pad))
        reel.extend(round(v*level/rms) for v in audio)
        reel.extend([0]*pad)
    save(out/name,reel)


def cabinet(t):
    p = t.part
    p.set(17,.44)
    p.set(14,.42)
    t.hold(430,57)
    t.hold(490,57,60,64,67)
    t.hold(110)
    t.hold(260,53,57,60,65)
    t.hold(95)
    p.macro(0,1)
    chord = (48,58,63,67)
    for n in range(20):
        p.set(14,.42+.58*n/19)
        t.hold(100,*chord)
    t.hold(860,*chord)
    p.macro(0,0)
    t.hold(95)
    t.hold(360,53,60,63,68)
    t.hold(105)
    t.hold(960,55,59,65,69)
    t.hold(110)
    t.hold(1550,48,58,62,67)


def render(archive,out):
    baseline = out/'before/B3.zip'
    consoles, scanners, rotors = [],[],[]
    for zpath in ([baseline,archive] if baseline.exists() else [archive]):
        old = zpath == baseline
        with TemporaryDirectory() as tmp, ZipFile(zpath) as z:
            engine = 'System/Synths/B3.psyn' if old else ENGINE
            patches = 'System/Synths/Patches/B3/' if old else PATCHES
            m = Device(z.extract(engine,tmp))
            p = Part(m)
            patch,tail = decode_patch(z.read(patches+'Jazz Trio.patch'))
            assert not tail and (68 if old else 69) == m.metadata['param_count']
            for model in (['Previous'] if old else ['Club','Studio','Church']):
                p.load(patch)
                p.dry()
                p.bars('888000000')
                p.set(11,0)
                if not old:
                    p.set(68,['Studio','Club','Church'].index(model))
                take = Take(p)
                riff(take.hold)
                consoles.append(take.finish('Dry '+model))

            label = 'Previous' if old else 'Club'
            p.load(patch)
            p.set(18,0)
            p.set(17,0)
            take = Take(p)
            riff(take.hold)
            scanners.append(take.finish('C3 and percussion '+label))
            p.load(patch)
            take = Take(p)
            cabinet(take)
            rotors.append(take.finish('Swell and Leslie '+label))
            p.close()
            if m.violations or m.forbidden_calls:
                raise RuntimeError((m.violations,m.forbidden_calls))
    compare(out,'B3K-Console.wav',consoles,4)
    compare(out,'B3K-Scanner.wav',scanners,4)
    compare(out,'B3K-Cabinet.wav',rotors,8)


if __name__ == '__main__':
    render(*map(Path,sys.argv[1:]))
