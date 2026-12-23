"""A self-contained listening comparison, measured on CUTS.psyn via Unicorn."""
import base64
import io
import struct
import sys
import wave
from pathlib import Path

from audition import Deck, RATE, save
from perform import sustain

# title, before, after, description, before settings, after settings
CASES = [
    ('Velocity', '110', '45', 'The quieter hit follows exactly the same path. Velocity only changes level.', {}, {'velocity': 45}),
    ('Note length', 'Tap', 'Hold', 'Hold past the turn to hear one extra orbit between the original push and pull. The gesture lasts 680 ms instead of 340 ms.', {}, {'hold': True}),
    ('Octave', 'G♯ · 68', 'G♯ · 80', 'An octave up selects Late Orbit. The fader closes 72% into each stroke instead of halfway. It does not transpose the WAV.', {}, {'note': 80}),
    ('M1 · Speed', '1×', '½×', 'In Free, the same 168 ms of record takes twice as long to cross. Listen for the pitch drop.', {}, {'Speed': -1}),
    ('M2 · Travel', '120 ms', '240 ms', 'The hand travels twice as far in the same time. Orbit scales these settings to 168 and 336 ms of source audio.', {}, {'Travel': 1}),
    ('M3 · Mark', 'Start', '50%', 'The same movement starts about 323 ms into the vowel. The source changes underneath the hand.', {}, {'Mark': .5}),
    ('M4 · Push', '50 : 50', '70 : 30', 'The turn moves from 170 to 238 ms. The push stretches and the pull snaps back. Total time stays 340 ms.', {}, {'Push': .7}),
    ('M5 · Space', '50% · original', '95% · sparse', 'Each fader gap grows from about 26 to 120 ms. The record keeps moving behind the silence and still lands at 340 ms.', {}, {'Space': .95}),
    ('M6 · Clock', 'Free', '4 steps', 'At 120 BPM four Tracker steps last 500 ms. The whole move fits inside that time, including both clicks.', {}, {'Clock': 11}),
    ('M1 · Steps', '2 steps · centre', '1 step · +50%', 'Clock sets the centre. Turn M1 halfway to the right and the entire cut snaps from 250 ms to 125 ms at 120 BPM.', {'Clock': 13}, {'Clock': 13, 'Speed': 1}),
    ('M1 · Shape', '4 steps · 1×', '4 steps · 4×', 'The hand rushes past the cue and slows near the turn. The clicks, turnaround and finish stay locked to the same times.', {'Clock': 11, 'Sync M1': 1}, {'Clock': 11, 'Sync M1': 1, 'Speed': 2}),
]


def strike(deck, config):
    m, v = deck.m, deck.voice
    m.apply_defaults([v])
    note = config.get('note', 68)
    deck.set(**{k: x for k, x in config.items() if k in deck.ids})
    if not config.get('hold'):
        return deck.hit(note, config.get('velocity', 110))
    deck.set(Repeat=0)  # Follow: the comparison adds one natural orbit.
    return sustain(deck, note, 80)


def wav(samples):
    payload = io.BytesIO()
    with wave.open(payload, 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', ''))
        out.writeframes(struct.pack(f'<{len(samples)}h', *(round(x*32767) for x in samples)))
    return 'data:audio/wav;base64,' + base64.b64encode(payload.getvalue()).decode()


def plot(audio, probe, label, side):
    # The stereo probe is [constant, sample index]. Divide out the gate and
    # velocity to read the stylus position. Don't draw through closed gates.
    flat, ramp = probe
    lengths = [i for i, x in enumerate(flat) if x > 0]
    duration = round(1000 * lengths[-1] / RATE)
    path, levels = [], []
    pen = 'M'
    for i in range(0, len(flat), 70):
        x = 700 * i / (.7 * RATE)
        peak = max(map(abs, audio[i:i+70])) * 48
        levels.append(f'M{x:.1f} {110-peak:.1f}v{2*peak:.1f}')
        if flat[i] < .0001:
            pen = 'M'
        else:
            ms = 30000 * ramp[i] / flat[i] / 22.05
            path.append(f'{pen}{x:.1f} {74-ms*.13:.1f}')
            pen = 'L'
    return f'''<div class="chart {side}"><div><b>{side} &nbsp; {label}</b><span>{duration} ms</span></div>
    <svg viewBox="0 0 700 146" preserveAspectRatio="none" role="img" aria-label="{side}: {label}. Audible record position above waveform. {duration} milliseconds.">
    <path stroke="#373834" d="M0 75H700 M0 110H700 {''.join(f'M{x} 0V144' for x in range(0,701,100))}"/>
    <path stroke="currentColor" stroke-width="3" d="{''.join(path)}"/>
    <path stroke="currentColor" stroke-width="2" d="{''.join(levels)}"/></svg></div>'''


def build(image):
    deck = Deck(image)
    cases = {tuple(sorted(v.items())) for row in CASES for v in row[-2:]}
    sounds = {k: strike(deck, dict(k))[0] for k in cases}
    with wave.open(str(image.with_name('vowel.wav')), 'rb') as source:
        assert source.getframerate() == 22050
        count = source.getnframes()
    deck.m.set_sample(b''.join(struct.pack('<hh', 30000, i) for i in range(count)), 2, 22050)
    probes = {k: strike(deck, dict(k)) for k in cases}
    assert not deck.m.violations and not deck.m.forbidden_calls
    tabs, options, panels, reel = [], [], [], []
    for i, (title, a, b, desc, before, after) in enumerate(CASES):
        charts, pair = [], []
        for side, label, config in [('A', a, before), ('B', b, after)]:
            k = tuple(sorted(config.items()))
            audio = sounds[k]
            assert len(audio) == len(probes[k][0]) < RATE * .75
            charts.append(plot(audio, probes[k], label, side))
            pair.extend(audio + [0.] * (RATE * 3 // 4 - len(audio)))
        half = len(pair)//2
        assert pair[:half] != pair[half:], title
        reel.extend(pair)
        selected = title == 'M5 · Space'
        options.append(f'<option {"selected" if selected else ""}>{title}</option>')
        tabs.append(f'<button aria-pressed="{str(selected).lower()}" aria-controls="p{i}">{title}</button>')
        panels.append(f'''<section id="p{i}" {'' if selected else 'hidden'}><h2>{title}</h2><p>{desc}</p>
        {''.join(charts)}<div class="axis"><span>0</span><span>350</span><span>700 ms</span></div>
        <audio aria-label="{title}: listen to A B A B" controls preload="none" src="{wav(pair*2)}"></audio></section>''')
    save(image.with_name('orbit.wav'), reel)
    output = image.with_name('orbit.html')
    output.write_text(PAGE.replace('BUTTONS', ''.join(tabs)).replace('OPTIONS', ''.join(options)).replace('PANELS', ''.join(panels)))
    print(output, len(cases), 'ARM renders plus position probes')


PAGE = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CUTS · One-click orbit</title><style>
*{box-sizing:border-box}body{margin:0;background:#121311;color:#f4f2e9;color-scheme:dark;font:16px/1.45 system-ui,sans-serif}main{max-width:840px;margin:auto;padding:clamp(16px,4vw,36px)}header,.axis,.chart div{display:flex;justify-content:space-between;gap:8px}header,.axis,.chart div,button{font:13px/1.35 ui-monospace,monospace}header,.B{color:#b7f477}.A{color:#f1c590}h1{font-size:clamp(28px,5vw,42px);letter-spacing:-.04em;line-height:1.05;margin:16px 0 10px}h2{font-size:20px;margin:18px 0 4px}p{margin:0 0 14px;color:#d1d2c9}nav{display:flex;flex-wrap:wrap;gap:5px;border-bottom:1px solid #40413a;padding:4px 0 16px}button{border:1px solid #53564d;background:none;color:inherit;padding:8px 10px;border-radius:3px;cursor:pointer}button[aria-pressed=true]{background:#b7f477;color:#121311;border-color:#b7f477}button:hover{border-color:#b7f477}button:focus-visible{outline:2px solid white;outline-offset:2px}.chart{margin-top:12px}.chart div{margin-bottom:5px}svg{display:block;width:100%;fill:none;background:#1b1d19}audio{display:block;width:100%;margin:14px 0}.axis,footer{color:#b9bbb2}footer{font-size:14px}footer b{color:#f4f2e9}
select{display:none}@media(max-width:580px){nav,h2{display:none}select{display:block;width:100%;padding:9px;color:#b7f477;background:#20221e;border:1px solid #666a5f;border-radius:3px;font:600 16px system-ui;margin-bottom:12px}p{font-size:15px}svg{height:86px}}
</style><main><header><b>CUTS / G♯ 68</b><span>120 BPM · ARM</span></header><h1>One-click orbit</h1>
<p>Push the record, then pull it back. Close the fader once each way. Pick one change and press play to hear <b class="A">A</b> → <b class="B">B</b> twice.</p>
<nav aria-label="Compare one change">BUTTONS</nav><select aria-label="Compare one change">OPTIONS</select>PANELS
<footer><b>Read the trace:</b> Up moves forward through the WAV. Down moves back. Gaps mark silence. The waveform below shows the output level. Every take uses the same synthetic “ah”. Both traces use the same 700 ms time scale.</footer></main>
<script>const menu=document.querySelector('select');menu.onchange=()=>buttons[menu.selectedIndex].click();const buttons=[...document.querySelectorAll('button')];const panels=[...document.querySelectorAll('section')];buttons.forEach((b,i)=>b.onclick=()=>{menu.selectedIndex=i;panels.forEach((p,j)=>{const a=p.querySelector('audio');a.pause();a.currentTime=0;p.hidden=j!==i;buttons[j].setAttribute('aria-pressed',String(j===i))})})</script></html>'''

if __name__ == '__main__':
    build(Path(sys.argv[1]))
