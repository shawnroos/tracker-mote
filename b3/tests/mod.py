"""Measure routing with the actual ARM voice, not just the serialized slots."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from device import Device, Part
from patch_codec import decode_patch, encode_patch
from presets import BANK, ENGINE, EXPERIMENTS, PATCHES
from release import compare_nanopb

if not __debug__:
    raise RuntimeError('assertions required')


def capture(part, patch, *, mute=False, tempo=120, other=None):
    part.m.set_tempo(tempo)
    part.load(patch)
    if mute:
        for pid in range(44,68,3):
            part.set(pid,0)
    part.play([48,58,62,67])
    audio = []
    for i in range(65):
        if other:
            other.stereo()
        audio.extend(part.stereo()[0])
    return audio


def check_lanes(p, patch):
    # Same key, same wheel phase, different lane. Only a per-note source
    # may separate them. Use the saved CE poly-pressure mapping on lane 1.
    m = p.m
    def pair(source, depth=1, slot=0, velocity=100):
        p.load(patch)
        for i in range(44,68,3):
            p.set(i,0)
        p.set(11,0)
        p.set(33,.45)
        p.set(44+3*slot,source)
        p.set(45+3*slot,0)
        p.set(46+3*slot,depth)
        m.note_on(p.voices[0],60,100)
        m.note_on(p.voices[1],60,velocity)
        mod = patch['macros'][7]['modifiers'][0]
        assert mod == {'paramId':43,'amount':1.}
        m.notify_final([p.voices[1]],mod['paramId'],.44*mod['amount'])
        for _ in range(8):
            a, b = [m.render(v)[0] for v in p.voices[:2]]
            m.post_process(p.voices[0],list(map(sum,zip(a,b))),[0.]*128)
        return a,b

    flat, ref = pair(0)
    assert flat == ref and max(map(abs,flat)) > .01
    for slot in range(8):
        baseline, pressed = pair(7,.85,slot)
        assert baseline == flat and pressed != flat, slot
    assert pair(7,-.85)[1] not in (flat,pressed)
    assert pair(7,0) == (flat,flat)
    for source in (1,2,4,5,8):
        a,b = pair(source,.4)
        assert a == b and a != flat, source
    for source in (3,6):
        a,b = pair(source,.4,velocity=38)
        assert a != b, source
    assert pair(0,velocity=38) == (flat,flat)


def verify(archive,decoder,tmp):
    with ZipFile(archive) as z:
        assert len(EXPERIMENTS) == 6 and EXPERIMENTS.keys() <= BANK.keys()
        assert set(z.namelist()) == {ENGINE} | {PATCHES+k+'.patch' for k in BANK}
        assert z.read(ENGINE) == (archive.parent/'B3K.psyn').read_bytes()
        m = Device(z.extract(ENGINE,tmp))
        patches = {}
        for name,sound in EXPERIMENTS.items():
            path = Path(z.extract(PATCHES+name+'.patch',tmp))
            patch,tail = decode_patch(path.read_bytes())
            assert not tail and encode_patch(patch) == path.read_bytes()
            compare_nanopb(decoder,path,patch)
            patches[name] = patch
            values = [v['value'] for v in patch['params']]
            for j,(source,target,depth) in enumerate(sound.routing):
                i = 44+j*3
                assert m.format_param(i,values[i]) == source
                assert m.format_param(i+1,values[i+1]) == target
                assert abs(values[i+2]-depth) < 1e-6
        p,q = Part(m),Part(m)
        allocs = m.arena.alloc_calls
        check_lanes(p,patches['Prism'])
        q.load(patches['Loose Hands'])
        q.play([47,54,61,65])
        for name,patch in patches.items():
            active = capture(p,patch)
            assert active == capture(p,patch,other=q), name
            dry = capture(p,patch,mute=True)
            assert max(abs(x-y) for x,y in zip(active,dry)) > .001, name
        assert capture(p,patches['Chopper']) != capture(p,patches['Chopper'],tempo=60)
        assert capture(p,patches['Frayed']) == capture(p,patches['Frayed'],tempo=60)
        assert m.arena.alloc_calls == allocs and not m.violations and not m.forbidden_calls
        p.close()
        q.close()
        print('Modulation: six ARM patches, all eight sources/slots, polarity, tempo, isolation and bypass passed')


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        verify(*map(Path,sys.argv[1:]),tmp)
