"""Build native CUTS patches from curated samples, then audition the saved files."""
from array import array
import hashlib
import json
from pathlib import Path
import re
import sys
import wave
from zipfile import ZipFile, ZIP_DEFLATED

import patch_codec
from audition import BLOCK_SIZE, Deck, RATE, drums, save
from emu.checks.patches import resolve_patch_sample
from emu.firmware import firmware_deserialize, firmware_params
from emu.signal import read_wav_pcm
from make_patches import build_patch
from perform import sustain
from psyn_common import patch_metadata


def load(deck, filename, samples):
    data = filename.read_bytes()
    patch, extra = patch_codec.decode_patch(data)
    assert not extra and patch_codec.encode_patch(patch) == data
    assert patch['instrumentTypeId'] == deck.m.header.type_id_play_tracker
    params = firmware_params(deck.meta)
    saved = [entry['value'] for entry in patch['params']]
    assert len(saved) == len(params)
    ok, values, resets = firmware_deserialize(params, saved, True)
    assert ok and not resets, (filename, resets)
    for index, macro in deck.meta['macros'].items():
        stored = patch['macros'][index]
        assert stored['name'] == macro['name'] and stored['bipolar'] == macro['bipolar']
        mods = stored['modifiers'][:stored['modifiersCount']]
        assert [(mod['paramId'], mod['amount']) for mod in mods] == macro['modifiers']
    local = resolve_patch_sample(patch['samples'][0]['filePath'], 'CUTS', str(samples), None)
    assert local and Path(local).stem == filename.stem, filename
    pcm, channels, hz = read_wav_pcm(local)
    assert channels == 1 and hz == RATE
    deck.m.set_sample(pcm, channels, hz)
    for i in deck.meta['params']:
        deck.m.set_param([deck.voice], i, values[i])
    return pcm


def audition(deck, pcm, cue, beat):
    # Always show the literal, unprocessed record from its marked frame first.
    raw = array('h', pcm)[cue:]
    reel = [0.] * (14 * RATE)
    assert 0 < len(raw) < 3 * RATE
    reel[:len(raw)] = [x/32768 for x in raw]

    def play(seconds, key, hold=False):
        if hold:
            # One second of Auto eighth-note cycles after the first turn.
            assert key == 60
            push = deck.m.patch_values[deck.ids['Push']]
            turn = .55 * push  # Marked Baby joins 55% into its push.
            take = sustain(deck, key, round((.25*turn+.975)*RATE/BLOCK_SIZE))[0]
        else:
            take = deck.hit(key, limit=4)[0]
        start = round(seconds*RATE)
        assert start+len(take) <= len(reel) and not any(reel[start:start+len(take)])
        assert max(map(abs, take)) > .004, (key, 'silent')
        reel[start:start+len(take)] = take

    for when, key in [(3, 60), (3.375, 66), (3.75, 70), (4.125, 64), (4.5, 68)]:
        play(when, key)
    play(5, 60, hold=True)
    play(6.5, 90)
    # Bipolar M2: add half the 6-unit Travel range at full throw.
    travel = deck.ids['Travel']
    base = deck.m.patch_values[travel]
    for when, key in [(10, 60), (10.375, 66), (10.75, 70), (11, 75), (11.5, 68),
                      (12, 65), (12.375, 63), (12.75, 70), (13, 78), (13.5, 61)]:
        throw = (when-10)/3.5 * .50 - .25
        deck.m.notify_final([deck.voice], travel, base + 3*throw)
        play(when, key)
    deck.m.notify_final([deck.voice], travel, base)
    for i, x in enumerate(beat):
        reel[10*RATE+i] = .86*reel[10*RATE+i] + .50*x
    return reel


def package(image, folder, records):
    """Publish only the verified card files. Never sweep staging or demos into the ZIP."""
    here = Path(__file__).resolve().parent
    temp = folder/'CUTS-32.zip.tmp'
    with ZipFile(temp, 'w', ZIP_DEFLATED) as z:
        z.write(image, 'System/Synths/CUTS.psyn')
        z.write(here/'README.md', 'README.md')
        z.write(here.parent/'LICENSE', 'LICENSE')
        z.write(here/'install.txt', 'START HERE.txt')
        for name in ('bank.json', 'Credits.txt'):
            z.write(folder/name, name)
        for r in records:
            for subdir, ext in (('Samples', 'wav'), ('Patches', 'patch')):
                path = Path('System/Synths')/subdir/'CUTS'/(r['name']+'.'+ext)
                z.write(folder/path, path)
    temp.replace(folder/'CUTS-32.zip')


def build(image, folder):
    records = json.loads((folder/'bank.json').read_text(encoding='utf-8'))
    assert records and len({r['name'].casefold() for r in records}) == len(records)
    samples = folder/'System/Synths/Samples/CUTS'
    patches = folder/'System/Synths/Patches/CUTS'
    demos = folder/'demos'
    for path in (patches, demos):
        path.mkdir(parents=True, exist_ok=True)
    backing = drums(RATE//2)[:4*RATE]
    printed = set()
    for r in records:
        name = r['name']
        assert re.fullmatch(r'[A-Za-z0-9 -]{1,20}', name)
        sample = samples/(name+'.wav')
        assert hashlib.sha256(sample.read_bytes()).hexdigest() == r['wav_sha256']
        with wave.open(str(sample)) as w:
            last = w.getnframes()-1-.015*RATE
        assert 0 <= r['cue'] <= last
        deck = Deck(image)
        assert deck.m.header.code_name == deck.m.header.patch_folder == 'CUTS'
        assert [deck.meta['macros'][i]['name'] for i in range(6)] == [
            'Speed', 'Travel', 'Mark', 'Push', 'Space', 'Clock']
        settings = dict(r['settings'], Start=1, Clock=13, Repeat=31, Exit=1, Mark=r['cue']/last)
        filename = patches/(name+'.patch')
        patch = build_patch(patch_metadata(deck.m), 'CUTS/'+sample.name, settings)
        filename.write_bytes(patch_codec.encode_patch(patch))
        pcm = load(deck, filename, samples)
        for key, target in settings.items():
            assert abs(deck.m.patch_values[deck.ids[key]] - target) < 1e-5
        digest = hashlib.sha256(pcm).digest()
        assert digest not in printed
        printed.add(digest)
        save(demos/(name+'.wav'), audition(deck, pcm, r['cue'], backing))
        assert not deck.m.violations and not deck.m.forbidden_calls
    assert {p.stem for p in patches.glob('*.patch')} == {r['name'] for r in records}
    package(image, folder, records)
    print(len(records), 'native patches reloaded; unique WAVs, default macros, ARM routines OK')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    build(Path(sys.argv[1]), Path(sys.argv[2]))
