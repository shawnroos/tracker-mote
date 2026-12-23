"""Exercise extracted ARM code and compare patch data with CE's nanopb."""
import hashlib
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from device import Device, Part
from patch_codec import decode_patch, encode_patch
from presets import BANK, ENGINE, PATCHES, PATHS

if not __debug__:
    raise RuntimeError('assertions required')


def compare_nanopb(decoder, path, patch):
    fields = dict(line.split('=', 1) for line in subprocess.check_output(
        [decoder, path], text=True).splitlines())
    assert int(fields['instrumentTypeId']) == patch['instrumentTypeId'] == 714
    assert int(fields['params_count']) == len(patch['params']) == 70
    assert patch['params'][-1]['value'] == 1
    for i, entry in enumerate(patch['params']):
        present, value = fields[f'param.{i}'].split(',')
        assert present == '1' and math.isclose(float(value), entry['value'], rel_tol=1e-7)
    assert all(fields[f'sample.{i}'] == '|0' for i in range(4))
    for i, macro in enumerate(patch['macros']):
        name, bipolar, count, *mods = fields[f'macro.{i}'].split('|')
        assert name == macro['name'] and int(bipolar) == macro['bipolar']
        assert int(count) == macro['modifiersCount'] <= 6
        assert (int(count) > 0) == (i != 6)
        for j in range(int(count)):
            pid, amount = mods[j].split(':')
            expected = macro['modifiers'][j]
            assert 0 <= int(pid) == expected['paramId'] < 69
            assert 0 < abs(float(amount)) <= 2
            assert math.isclose(float(amount),expected['amount'],rel_tol=1e-7)


def phrase(part, patch, macro=None):
    part.load(patch)
    if macro is not None:
        part.macro(macro, -1 if macro == 1 else 1)
    part.play([46,56,60,65])
    blocks = 112 if part.values[26] > 100 else 12
    return tuple(x for _ in range(blocks) for channel in part.stereo() for x in channel)


def humanize(part, patch):
    # Inspect the four actual pre-mix lanes. Summed output alone cannot
    # tell a four-finger roll from a single delayed chord.
    def capture(amount, cancel=False):
        part.load(patch)
        part.macro(4,amount)
        part.play([48,55,60,64], velocity=96)
        lanes = [[] for v in part.voices]
        for k in range(80):
            if cancel and k == 1:
                part.play([48,55,60])
            bus = []
            for v, samples in zip(part.voices,lanes):
                left, right = part.m.render(v)
                assert not any(right)
                samples.extend(left)
                bus.append(left)
            part.m.post_process(part.voices[0], list(map(sum,zip(*bus))), right)
        return lanes

    dry = capture(0)
    rolled = capture(1)
    assert rolled == capture(1), 'reset must reproduce the performance'
    assert not any(capture(1,True)[3]), 'a cancelled finger sounded later'
    def onsets(lanes):
        return [next(i for i,x in enumerate(lane) if abs(x) > .0001) for lane in lanes]
    original = onsets(dry)
    half = onsets(capture(.5))
    full = onsets(rolled)
    assert max(original) < 128 and max(half[0],full[0]) < 128
    assert max(original) < max(half) < 42*44.1
    assert 110*44.1 < max(full) <= 200*44.1+128
    assert len(set(full)) == 4
    def body(lane):
        return sum(x*x for x in lane[-512:])
    ratios = [math.sqrt(body(x)/body(y)) for x,y in zip(rolled,dry)]
    assert max(ratios)-min(ratios) > .75
    print('M5 100%: lane onsets in ms', [round(x/44.1,2) for x in full],
          'held gain vs off', [round(x,3) for x in ratios])


def test(archive, decoder, tmp):
    with ZipFile(archive) as z:
        names = {PATCHES + name + '.patch' for name in BANK}
        assert len({name.casefold() for name in names}) == 26 and sorted(z.namelist()) == sorted(names | {ENGINE})
        assert z.read(ENGINE) == archive.with_suffix('.psyn').read_bytes()
        m = Device(z.extract(ENGINE, tmp))
        assert m.header.type_id_play_tracker == 714 and m.header.patch_folder == 'B3K'
        assert m.reloc_stats['skipped'] == 0 and not m.metadata['sample_slots']
        assert sorted(i for s in m.metadata['flat'] for _, i in s['elements']) == list(range(69))
        # Formatting a UI label may allocate. Keep it out of the audio audit.
        scanner = [m.format_param(16,i) for i in range(7)]
        assert scanner == ['Off','V1','V2','V3','C1','C2','C3']
        assert [m.format_param(18,i) for i in range(3)] == ['Direct','Stop','Run']
        a, b = Part(m), Part(m)
        allocations = m.arena.alloc_calls
        sounds = set()
        patches = {}
        for name, sound in BANK.items():
            path = Path(z.extract(PATCHES + name + '.patch',tmp))
            blob = path.read_bytes()
            patch, tail = decode_patch(blob)
            patches[name] = patch
            assert not tail and encode_patch(patch) == blob
            compare_nanopb(decoder, path, patch)
            values = [v['value'] for v in patch['params']]
            assert values[:9] == list(map(int,sound.bars))
            assert scanner[int(values[16])] == sound.scanner
            assert ('Direct','Stop','Fast' if values[19] else 'Slow')[int(values[18])] == sound.cab
            last = 'Leak' if sound.tape is None else 'Tape Age'
            assert [x['name'] for x in patch['macros'][:6]] == ['Speed','Swell','Drive','Drawbars','Humanize',last]
            assert values[34:36] == [0,0]
            assert sum(bool(v) for v in values[44:68:3]) == len(sound.routing)
            assert not any(values[44+3*len(sound.routing):68]) and values[68] == 1
            assert patch['macros'][7]['modifiers'][0] == {'paramId':43,'amount':1.}
            hand = patch['macros'][4]
            assert not hand['bipolar'] and hand['modifiersCount'] == 2
            assert hand['modifiers'][:2] == [{'paramId':pid,'amount':1.} for pid in (34,35)]
            morph = dict(sound.settings).get('Bar Morph', 0)
            assert values[31:33] == [PATHS.index(sound.path),1]
            assert math.isclose(values[33], morph, abs_tol=1e-6)
            sweep = patch['macros'][3]
            assert not sweep['bipolar'] and sweep['modifiersCount'] == 1
            assert sweep['modifiers'][0] == {'paramId':33,'amount':1.}
            # Bloom and release are envelope controls, independent of tape.
            assert values[26:28] == [sound.bloom_ms, sound.release_ms], name
            if sound.tape is None:
                assert values[28:31] == [0]*3, name
            else:
                assert all(math.isclose(values[i],v,abs_tol=1e-6) for i,v in enumerate(sound.tape,28))
            audio = phrase(a, patch)
            assert max(map(abs,audio)) > .02 and audio not in sounds, name
            sounds.add(audio)
            assert phrase(b,decode_patch(encode_patch(patch))[0]) == audio
            # Expression often starts fully open, and Rock Chord has all
            # drawbars out. Check both ends of a bipolar control.
            for i, macro in enumerate(patch['macros'][:6]):
                moved = False
                for amount in ((-1,1) if macro['bipolar'] else (1,)):
                    b.macro(i,amount)
                    for pid, value in b.values.items():
                        if m.metadata['params'][pid]['is_enum']:
                            value = int(value + .5)
                        moved |= value != values[pid]
                    if i == 5 and sound.tape is not None:
                        assert all(abs(b.values[k]-1) < 1.e-6 for k in (28,29,30))
                    b.macro(i,0)
                    assert all(b.values[k] == values[k] for k in range(69)), (name,i)
                assert moved, (name,i)
        humanize(a,patches['Bare Eight'])
        # Follow M4 with one held chord. The other part plays the anchor
        # registrations manually, with the same uninterrupted phase clock.
        for part in (a,b):
            part.load(patches['Bare Eight'])
            part.play([53,60,63,69])
        stops = ['008000000','808000000','888000000','888800008','888888888']
        for i in (0,1,2,3,4,3,2,1,0):
            a.macro(3,i/4)
            b.bars(stops[i])
            for _ in range(5):
                assert a.stereo() == b.stereo(), ('M4 stop',i)
        assert [a.values[k] for k in range(9)] == list(map(int,stops[0]))
        jazz = patches['Jazz Trio']
        baseline = phrase(a,jazz)
        for i in range(6):
            changed = phrase(a,jazz,i)
            assert max(abs(x-y) for x,y in zip(changed,baseline)) > .00001, i
        # A v1 patch stores host Voice Sleep at index 26. CE maps it
        # positionally to Bloom. Both 0 and 1 ms must leave the sound alone.
        for old_sleep in (0,1):
            a.load(jazz)
            a.set(26,old_sleep)
            a.set(34,old_sleep)
            a.set(36,old_sleep)
            a.play([46,56,60,65])
            assert tuple(x for _ in range(12) for ch in a.stereo() for x in ch) == baseline
        still = patches['Still']
        clean = phrase(a,still)
        assert phrase(a,still,5) != clean
        # Each individual Tape knob reaches the packaged signal, not just
        # the patch editor or a macro that could hide a missing modulator.
        for pid in (28,29,30):
            a.load(still)
            a.set(pid,1)
            a.play([46,56,60,65])
            wet = tuple(x for _ in range(12) for ch in a.stereo() for x in ch)
            assert max(abs(x-y) for x,y in zip(clean,wet)) > .001, pid
        # Bloom, release and eventual sleep on a real ARM lane.
        a.load(still)
        a.set(26,120)
        a.set(27,180)
        a.play([60])
        def energy(blocks):
            return sum(x*x for _ in range(blocks) for ch in a.stereo() for x in ch)
        onset = energy(6)
        energy(36)
        body = energy(6)
        assert body > 12*onset > 0
        a.play([])
        assert energy(6) > body*.25 and m.is_active(a.voices[0])
        energy(70)
        assert not m.is_active(a.voices[0]) and energy(4) < 1.e-8
        # Same patch in two parts. Speed/drive changes on B must leave A
        # sample-identical to an uninterrupted, separately rendered take.
        def duet(other):
            a.load(still)
            a.macro(5,.3)
            a.play([52,64])
            if other:
                b.load(still)
                b.play([48,55])
            audio = []
            for i in range(25):
                if other:
                    b.macro(0,i % 2)
                    b.macro(2,i/24)
                    b.macro(5,i/24)
                    b.stereo()
                audio.append(a.stereo())
            return audio
        assert duet(False) == duet(True)
        for broken in (dict(jazz,instrumentTypeId=0),dict(jazz,params=jazz['params'][:-2])):
            try:
                a.load(broken)
            except ValueError:
                continue
            raise AssertionError('malformed bank accepted')
        assert m.arena.alloc_calls == allocations, (allocations, m.arena.alloc_calls, m.forbidden_calls)
        a.close()
        b.close()
        assert not m.violations and not m.forbidden_calls
        print(f'ZIP: {len(sounds)} distinct ARM sounds, CE nanopb, reload, 6 macros, dual parts, negative controls passed')
        print('sha256', hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        test(*map(Path, sys.argv[1:]),tmp)
