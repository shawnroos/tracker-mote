"""Level-matched ARM chord takes. All notes of a chord land on one CE row."""
import sys
import wave
from array import array
from pathlib import Path

from audition import rms
from emu.machine import Machine
from patch_keys import PATCH_IDS

# MIDI notes in deliberately non-pitch order, spacing and gate in blocks,
# signed M5 travel. Every finger receives the same velocity.
CHORDS = [
    ((62, 50, 69, 57), 248, 181, .54),
    ((63, 55, 70, 58), 180, 123, -.68),
    ((62, 53, 67, 57), 175, 95, .36),
    ((62, 50, 69, 57), 510, 215, .88),
]


def take(plugin, model, human, room, modulation=None):
    machine = Machine(str(plugin))
    meta = machine.create_metadata()
    voices = [machine.create_voice(i) for i in range(4)]
    machine.apply_defaults(voices)
    ids = PATCH_IDS
    machine.set_param(voices, ids['Instrument'], model)
    machine.set_param(voices, ids['Room'], room)
    if modulation:
        source, destination, depth, speed = modulation
        for key, value in zip(('Source', 'Destination', 'Mod depth', 'Mod rate'),
                              (source, destination, depth, speed)):
            machine.set_param(voices, ids[key], value)
    macro = meta['macros'][4]
    assert macro['name'] == 'Humanize' and macro['bipolar']
    (destination, depth), = macro['modifiers']
    assert destination == ids['Humanize']
    pcm = array('f')
    for notes, spacing, gate, travel in CHORDS:
        machine.notify_final(voices, destination, travel * depth if human else 0.)
        for v, note in zip(voices, notes):
            machine.note_on(v, note, 94)
        for i in range(spacing):
            if i == gate:
                for v, note in zip(voices, notes):
                    machine.note_off(v, note)
            parts = [machine.render(v) for v in voices]
            buses = [[sum(frame) for frame in zip(*bus)] for bus in zip(*parts)]
            stereo = machine.post_process(voices[0], *buses)
            for frame in zip(*stereo):
                pcm.extend(frame)
    assert not machine.violations and not machine.forbidden_calls
    peak = max(map(abs, pcm))
    assert 0 < rms(pcm) < .5 and peak < 1, (model, human, room, modulation, peak)
    for i in range(882):
        pcm[-i-1] *= (i // 2) / 441
    return pcm


def render(plugin, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for model, name in enumerate(('Koto', 'Shamisen')):
        # Koto: independent slow pressure drift. Shamisen: the sawari
        # bites on the attack and recedes with the pluck envelope.
        route = (5, 1, .16, .58) if model == 0 else (3, 0, .64, .83)
        versions = [('Tight', False, 0), ('Human', True, 0), ('Room', True, .58),
                    ('Motion', True, .58, route)]
        takes = [take(plugin, model, *settings) for _, *settings in versions]
        for a, b in zip(takes, takes[1:]):
            assert rms([x - y for x, y in zip(a, b)]) > .001
        target = min(.095, *(.9 * rms(p) / max(map(abs, p)) for p in takes))
        with wave.open(str(directory / (name + '.wav')), 'wb') as out:
            out.setparams((2, 2, 44100, 0, 'NONE', ''))
            for (label, *_), pcm in zip(versions, takes):
                gain = target * 32767 / rms(pcm)
                data = array('h', (round(x * gain) for x in pcm))
                print(name, label, f'{out.tell()/44100:.3f}s', f'RMS {rms(data)/32767:.5f}',
                      f'peak {max(map(abs, data))/32767:.3f}', flush=True)
                out.writeframes(data.tobytes())
                out.writeframes(bytes(44100))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        sys.exit('Use Python with assertions: chords.py STRUNG.psyn output-directory')
    render(*map(Path, sys.argv[1:]))
