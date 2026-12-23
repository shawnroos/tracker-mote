"""Probe the stylus, input stage and fader in the packed CUTS voice."""
from array import array
import sys

from audition import Deck, RATE
from perform import duration, sustain


CONTROLS = ('Vinyl', 'Needle', 'Preamp')


def check(image):
    deck = Deck(image)
    m, v = deck.m, deck.voice
    ids = [deck.ids[name] for name in CONTROLS]
    assert ids == [16, 17, 18] and deck.ids['Repeat'] == 15
    assert all(m.patch_values[n] == 0 for n in ids)
    for layout in ('flat', 'l33'):
        section = next(s for s in deck.meta[layout] if s['name'] == 'Wear')
        rows = section if layout == 'flat' else section['subsections'][0]
        assert [i for _, i in rows['elements']] == ids
    deck.set(Start=1)
    frames = 8192
    # An exact power of two lets native Play traverse each frame once.
    # Reverse about the last frame so clicks must reappear in reverse order.
    m.set_sample(bytes(frames*2), rate=RATE)
    assert not any(deck.hit(73)[0])
    deck.set(Vinyl=1)
    dust = deck.hit(73)[0]
    # The file can end on a block boundary. Reset the last output so the
    # 32-frame retrigger crossfade cannot mix the old scuff into frame 0.
    m.audio('voice_reset', [v])
    assert max(map(abs, dust)) > .04 and deck.hit(73)[0] == dust
    # Mark reserves 15 ms after the cue, even with positive Fine. Cue
    # reverse starts at the actual end of the file and reads the same span.
    deck.set(Start=0, Reverse=1)
    back = deck.hit(73)[0]
    # Compare the active frames, not block padding or edge fades.
    duration(dust, frames)
    duration(back, frames)
    error = max(abs(dust[i]-back[frames-1-i]) for i in range(128, frames-128))
    assert error < .0005, ('shifted surface', error)
    deck.set(Start=1, Reverse=0, Vinyl=0, Needle=1, Preamp=1)
    m.audio('voice_reset', [v])
    silence = deck.hit(73)[0]
    assert not any(silence), ('idle bias', min(silence), max(silence))
    print('Wear: appended controls, clean silence and source-locked forward/reverse scuffs OK')

    # Equal peak levels: only the tightly bent groove should stress the tip.
    m.set_sample(array('h', [14000]*2048 + [14000, 0, -14000, 0]*512 +
                       [3000]*2048 + [30000]*2048).tobytes(), rate=RATE)
    deck.set(Needle=0, Preamp=0)
    clean = deck.hit(73)[0]
    m.audio('voice_reset', [v])
    literal = deck.hit(59)
    deck.set(Needle=1)
    tip = deck.hit(73)[0]
    assert abs(clean[1000]-tip[1000]) < .00001 and abs(clean[3000]-tip[3000]) > .03
    deck.set(Needle=0, Preamp=1)
    m.audio('voice_reset', [v])
    driven = deck.hit(73)[0]
    assert driven[5000] > clean[5000] and driven[7000] < clean[7000]
    deck.set(Volume=.4)
    m.audio('voice_reset', [v])
    half = deck.hit(73)[0]
    assert max(abs(a*.5-b) for a,b in zip(driven,half)) < .00001
    deck.set(Volume=.8, Vinyl=1, Needle=1)
    m.audio('voice_reset', [v])
    assert deck.hit(59) == literal, 'mark audition coloured'
    print('Wear: tracing stress, reduced headroom, output volume independence and dry preview OK')

    # Automation must ramp in and return to literal bypass during a note.
    m.set_sample(array('h', [3000]*frames).tobytes(), rate=RATE)
    deck.set(Vinyl=0, Needle=0, Preamp=0)
    m.note_on(v, 73, 110)
    m.render(v)
    base = m.render(v)[0][-1]
    deck.set(Preamp=1)
    ramp = m.render(v)[0]
    assert abs(ramp[0]-base) < .001 and ramp[-1] > base+.01
    deck.set(Preamp=0)
    m.render(v)
    assert m.render(v)[0][-1] == base
    m.audio('voice_reset', [v])
    m.set_sample(array('h', [19000, -16000]*frames).tobytes(), channels=2, rate=RATE)
    deck.set(Clock=13, Space=.85, Exit=1)
    dry = deck.hit(94)
    deck.set(Vinyl=1, Needle=1, Preamp=1)
    wet = deck.hit(94)
    assert len(wet[0]) == len(dry[0])
    assert sum(x==0 for x in dry[0][:10000]) > 1000
    for before, after in zip(dry, wet):
        assert all(y==0 for x,y in zip(before,after) if x==0), 'fader leak'
        assert max(abs(x-y) for x,y in zip(before[12000:],after[12000:])) > .05, 'dry tail'
    assert wet[0][12000] > 0 > wet[1][12000]
    for guard in ('before','after'):
        m.set_sample(array('h', [32767,-32768,-32768,32767]).tobytes(), 2, 48000, guard=guard)
        for edge in (0,1):
            deck.set(Mark=edge, Reverse=edge, Clock=29, Repeat=30, Feel=1)
            sustain(deck, 84, 8)
    assert not m.violations and not m.forbidden_calls
    print('Wear: live ramp, closed cuts, stereo runout and guarded two-frame reads OK')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    check(sys.argv[1])
