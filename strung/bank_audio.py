"""Audition decoded Unstrung patches on the ARM image, not their design dicts."""
from array import array
import hashlib
import sys
import wave
from pathlib import Path
from zipfile import ZipFile

from audition import rms
from bank import ARCHIVE, PATCH_DIR
from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine
from patch_codec import decode_patch

GROUPS = ('Natural', 'Hairline', 'Mirage', 'Rupture')
RATE = 44100


def take(m, voices, params, patch, travel):
    # Replay the additive CE modifier amounts read from the patch. Nothing
    # outside the synth changes the pitch, attacks, gate, tempo or space.
    for voice in voices:
        m.audio('voice_reset', [voice])
    m.set_tempo(120)
    stored = [x['value'] for x in patch['params']]
    accepted, values, notes = firmware_deserialize(params, stored, True)
    assert accepted and not notes and stored == values
    for i, value in enumerate(values):
        m.set_param(voices, i, value)
    macro = patch['macros'][5]
    assert 2 <= macro['modifiersCount'] <= 5
    # From neutral to maximum covers half the range of a bipolar knob.
    if macro['bipolar']:
        travel *= .5
    for mod in macro['modifiers'][:macro['modifiersCount']]:
        i, amount = mod['paramId'], mod['amount']
        p = params[i]
        assert not p['macro_op'] and not p['is_enum']
        target = values[i] + amount * travel * (p['max'] - p['min'])
        m.notify_final(voices, i, min(p['max'], max(p['min'], target)))

    first, second = voices
    audio = array('f')
    m.note_on(first, 50, 102)
    for frame in range(690):
        if frame == 282:
            m.note_off(first, 50)
        if frame == 345:
            m.note_on(first, 57, 92)
            m.note_on(second, 62, 96)
        if frame == 584:
            m.note_off(first, 57)
            m.note_off(second, 62)
        a, b = m.render(first)
        if frame >= 345:
            c, d = m.render(second)
            a = [x+y for x, y in zip(a, c)]
            b = [x+y for x, y in zip(b, d)]
        for pair in zip(*m.post_process(first, a, b)):
            audio.extend(pair)
    audio = audio[:4*RATE]
    # A 25 ms fade at the clip boundary, not on individual strikes.
    for i in range(2204):
        audio[-i-1] *= (i//2) / 1102
    assert not m.forbidden_calls and not m.violations
    assert len(audio) == 4*RATE and .001 < rms(audio) < .45 and max(map(abs, audio)) < 1
    assert all(rms(audio[i:i+2*RATE]) > .001 for i in (0, 2*RATE))
    for _ in range(2400):
        if not any(m.is_active(v) for v in voices):
            break
        for voice in voices:
            if m.is_active(voice):
                m.render(voice)
    assert not any(m.is_active(v) for v in voices), 'stuck voice'
    return audio


def reel(folder, title, clips):
    # Match the takes by RMS with a common ceiling for the reel.
    target = min(.085, *(.89*rms(p)/max(map(abs, p)) for p in clips))
    with wave.open(str(folder / (title + '.wav')), 'wb') as out:
        out.setparams((2, 2, RATE, 0, 'NONE', ''))
        for pcm in clips:
            gain = 32767*target/rms(pcm)
            data = array('h', (round(x*gain) for x in pcm))
            assert abs(rms(data)/32767 - target) < .00001
            out.writeframes(data.tobytes())
        assert out.tell() == 2*len(clips)*RATE
        print(title, 2*len(clips), 'seconds, matched RMS', round(target, 5), flush=True)


def audition(image, folder):
    m = Machine(str(image))
    params = firmware_params(m.create_metadata())
    voices = [m.create_voice(i) for i in range(2)]
    allocations = m.arena.alloc_calls
    with ZipFile(folder / ARCHIVE) as bank:
        assert hashlib.sha256(image.read_bytes()).hexdigest() in bank.read('Unstrung.txt').decode()
        paths = sorted(p for p in bank.namelist() if p.startswith(PATCH_DIR + '/') and p.endswith('.patch'))
        assert len(paths) == 4*len(GROUPS)
        overview = []
        for group, title in enumerate(GROUPS):
            clips = []
            for path in paths[4*group:4*group+4]:
                patch, tail = decode_patch(bank.read(path))
                assert not tail and patch['instrumentTypeId'] == m.header.type_id_play_tracker == 712
                passes = [take(m, voices, params, patch, travel) for travel in (0, .5, 1)]
                levels = [rms(p) for p in passes]
                deltas = [rms([x-y for x, y in zip(a, b)]) / rms(a) for a, b in zip(passes, passes[1:])]
                print(Path(path).stem, patch['macros'][5]['name'], 'RMS', [round(v, 4) for v in levels],
                      'M6 relative changes', [round(d, 3) for d in deltas], flush=True)
                assert min(deltas) > .05, path
                clips.extend((passes[0], passes[2]))
                overview.append(passes[0])
            reel(folder, title, clips)
        reel(folder, 'Unstrung', overview)
    assert m.arena.alloc_calls == allocations and not m.forbidden_calls and not m.violations
    print(f'{len(paths)} decoded patches, {3*len(paths)} ARM performances; all voices slept, no audio allocations or violations')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        sys.exit('Use Python with assertions: bank_audio.py STRUNG.psyn bank-directory')
    audition(*map(Path, sys.argv[1:]))
