"""Exercise all 48 pads from a First pressing ZIP, not the staging tree."""
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from audition import Deck, RATE
from bank import load
from crate import selections
from perform import duration


STROKE = RATE // 4  # Clock = 2 steps at 120 BPM
DROP = RATE // 20


def through(deck, key):
    # Retrigger while the previous playback is still running, as on a pattern.
    m, voice = deck.m, deck.voice
    m.note_on(voice, key, 110)
    m.note_off(voice, key)
    audio = []
    while len(audio) < STROKE + DROP:
        assert m.is_active(voice), ('early stop', key)
        left, right = m.render(voice)
        assert left == right and all(-1 < x < 1 for x in left), key
        audio.extend(left)
    assert not m.violations and not m.forbidden_calls
    return audio[:STROKE], audio[STROKE:STROKE+DROP]


def check_patch(deck, filename, samples, record):
    name = record['name']
    pcm = load(deck, filename, samples)
    frames = len(pcm)//2
    assert frames == record['frames'], name
    values = {k: deck.m.patch_values[i] for k, i in deck.ids.items()}
    # Agreement between partners does not prove that either starts at
    # the intended frame. Recover the actual cue from the saved values.
    cue = values['Mark'] * (frames-1-.015*RATE) + values['Fine']*RATE/1000
    assert abs(cue-record['cue']) < .5, (name, 'wrong cue', cue, record['cue'])
    settings = dict(record['settings'], Start=1, Exit=1, Repeat=31, Clock=13)
    for param in deck.meta['params'].values():
        k = param['name']
        if k != 'Mark':
            expected = settings.get(k, param['default'])
            assert abs(values[k]-expected) < 1e-5, (name, k, values[k], expected)


def check(synths, record):
    name = record['name']
    patches = synths/'Patches/CUTS'
    samples = synths/'Samples/CUTS'
    wav = samples/(name+'.wav')
    assert sha256(wav.read_bytes()).hexdigest() == record['wav_sha256'], name
    # Two identical performances keep the seeded hand movements in step.
    lower, upper = Deck(synths/'CUTS.psyn'), Deck(synths/'CUTS.psyn')
    for deck in (lower, upper):
        check_patch(deck, patches/(name+'.patch'), samples, record)
    levels = []
    for key in range(60, 84):
        tap, right = lower.hit(key)
        duration(tap, STROKE)
        assert tap == right
        partner, tail = through(upper, key+24)
        # Play and Slip intentionally use different amounts of record.
        if key != 73:
            assert tap[32:STROKE] == partner[32:], (name, key, 'stroke after choke')
        if key == 60:
            reference = tail
            assert max(map(abs, tail)) > .004, (name, 'quiet drop')
        assert tail == reference, (name, key, 'misaligned drop')
        for note, take in ((key, tap), (key+24, partner)):
            # Ignore the old record's choke and exclude the playback tail.
            stroke = take[32:STROKE]
            peak = max(map(abs, stroke))
            rms = sqrt(sum(x*x for x in stroke)/len(stroke))
            assert .004 < peak < 1, (name, note, peak)
            # A single sharp click can clear the peak check. Require at
            # least -46 dBFS over the stroke for Backward and Backspin.
            if key in (62, 74):
                assert rms >= .005, (name, note, 'weak reverse stroke', rms)
            levels.append((rms, name, note, peak))
    return levels


def verify(archive):
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        records = json.loads(z.read('bank.json'))
        expected = selections()
        assert len(records) == len(expected)
        for row, spec in zip(records, expected):
            assert {k: row[k] for k in spec} == spec, spec['name']
        root = Path(tmp)
        files = [p for p in z.namelist() if p.startswith('System/Synths/')]
        assert len(files) == len(set(files)) == 65
        z.extractall(root, files)
        synths = root/'System/Synths'
        print('Engine:', sha256((synths/'CUTS.psyn').read_bytes()).hexdigest())
        levels = []
        for record in records:
            rows = check(synths, record)
            levels.extend(rows)
            rms, name, key, peak = min(rows)
            print(f'{name}: quietest MIDI {key}, RMS {rms:.5f}, peak {peak:.4f}')
        assert len(levels) == 1536
        print('1536 audible pads, 768 aligned Drops, 736 matched scratch pairs')
        print('Quietest:', min(levels))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    verify(sys.argv[1])
