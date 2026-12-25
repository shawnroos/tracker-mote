"""Exercise the one-voice HQ image via the packed Tracker CE callbacks."""
from hashlib import sha256
from math import isfinite
from pathlib import Path
import sys

from archives import write_archives
import bank
import chamber
import classics
import dubstep
import movement
import themes
from tables import NAMES


def note_stack(m, voice, schema):
    # A clean tone lets us check the pitch in the audio, not just the SDK's held-note list.
    controls = {'A Table': NAMES.index('Shapes'), 'A Scan': 0, 'A FX': 0, 'A Tune': 0,
                'Balance': 0, 'Sub': 0, 'Motion': 0, 'Cross': 0, 'Sync': 0, 'Wet': 0,
                'Feedback': 0, 'Unison': 0, 'A Filter': 0, 'B Filter': 0,
                'Attack': .002, 'Decay': .018, 'Sustain': .12, 'Release': .025, 'Glide': .006}

    def held(note):
        assert m.plugin('voice_get_last_note', [voice]) == note
        frames = [x for _ in range(30) for x in m.render(voice)[0]]
        tail = frames[-2048:]
        crossings = [i for i in range(1,len(tail)) if tail[i-1] <= 0 < tail[i]]
        assert len(crossings) > 5
        hz = 44100 * (len(crossings)-1) / (crossings[-1]-crossings[0])
        assert abs(hz - 440 * 2**((note-69)/12)) < 2, (note,hz)
        return max(map(abs,frames[:512]))

    def release(note):
        m.note_off(voice,note)
        assert not m.plugin('voice_handles_any_note',[voice])
        assert any(m.render(voice)[0])
        for _ in range(12):
            m.render(voice)
        assert not m.is_active(voice) and not any(m.render(voice)[0])

    for legato in (0,1):
        _, values = bank.patch(m,schema,{**controls, 'Legato':legato})
        bank.load(m,[voice],values)
        m.note_on(voice,57,100)
        initial = held(57)
        m.note_on(voice,69,100)
        overlap = held(69)
        m.note_off(voice,69)
        resumed = held(57)
        if legato:
            assert max(overlap,resumed) < initial*.3
        else:
            assert min(overlap,resumed) > initial*.65
        m.note_on(voice,64,100)
        m.note_off(voice,57)  # a stale note-off must not release the current note
        held(64)
        m.note_on(voice,64,100)  # duplicate notes must not stick after one note-off
        held(64)
        release(64)
    print('PASS 220 → 440 → 220 Hz, last-note priority, legato vs retrigger, stale off, repeat and release')


def presets(m, voice, schema):
    seen = set()
    studies = [themes.Sound('Reference', name, key, settings, bank.GESTURES[name], bank.GROWL.get(name))
               for name,key,settings in bank.PATCHES]
    for group, sounds, tempo in [('Reference',studies,120),('Themes',themes.SOUNDS,120),
                                 ('Classics',classics.SOUNDS,120),('Soundclash',dubstep.SOUNDS,dubstep.TEMPO),
                                 ('Chamber',chamber.SOUNDS,120)]:
        m.set_tempo(tempo)
        for s in sounds:
            data, values = bank.patch(m,schema,s.settings,s.rift,s.gesture,s.pressure,s.tone,
                                      scan=s.scan,bite=s.bite)
            macros = bank.decode_patch(data)[0]['macros']
            bank.load(m,[voice],values)
            bank.perform(m,voice,values,macros,100)
            m.note_on(voice,s.key,100)
            for i in range(12):
                if i == 6:
                    bank.perform(m,voice,values,macros,100,1,scan=1,bite=1)
                left,right = m.render(voice)
                assert all(isfinite(x) and abs(x)<1 for x in left+right), s.name
                if i == 5:
                    assert any(left) and any(right), s.name
                    seen.add((left,right))
            m.note_off(voice,s.key)
        print('PASS mono stereo-output smoke:',group,len(sounds),flush=True)
    assert len(seen)==88


def run(image,ce):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    m = bank.Rack(str(image),pre_alloc=4096)
    schema = bank.editor(m,ce,voices=(1,1))
    voice = m.create_voice(0)
    m.apply_defaults([voice])
    m.reset_stack_watermark()
    allocated = m.arena.alloc_calls,m.arena.free_calls
    note_stack(m,voice,schema)
    presets(m,voice,schema)
    bank.check_slots(m,voice,bank.patch(m,schema,{})[1])
    examples = movement.check(m,voice,schema)
    assert not m.violations and not m.forbidden_calls
    final = m.arena.alloc_calls,m.arena.free_calls
    assert allocated == final, (allocated,final)
    print('PASS no allocations or frees during playback',allocated,final)
    print('PASS mono HQ, stereo, 88 patches; stack',m.stack_high_water(),'arena',m.arena.peak)
    out = image.with_name('RIFT-07-Mono-HQ.zip')
    assert len(examples)==4
    guide = ('RIFT 0.7 Mono HQ · Tracker+ CE\n'
             'Back up System/Synths/RIFT.psyn and your patches first. Replace, do not install both.\n'
             'One note, stereo output, 2x oscillator rate. Old patches start with eight slots off.\n'
             'Older Voice Sleep preferences revert to On. Use 0.7 for these new patches.\n'
             'In Routes select a source, destination and signed depth per row. Both filters share Filter.\n'
             'Hold one note and vary M3 with Tracker step FX: 0, 10, 25, 80, 100, 40, 5, 0%.\n\n'
             + ''.join(f'{s.name} (MIDI {s.key}) — {s.description}\n' for s in movement.STUDIES))
    write_archives(out.parent, {out.name: {
        'System/Synths/RIFT.psyn': image.read_bytes(), **examples, 'README.txt': guide.encode(),
    }})
    print(out,sha256(image.read_bytes()).hexdigest())


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
