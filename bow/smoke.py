"""Exercise the packed Thumb image through Tracker's emulated PsynPluginApi."""
from cmath import exp
from math import isfinite, pi, sqrt
from pathlib import Path
import sys
from emu.abi import ARENA_SIZE, FLAG_IDLE_SLEEP, u2f
from emu.firmware import firmware_deserialize, firmware_params, tile_labels
from performance import apply_macros
from emu.machine import Machine
from patch_keys import PATCH_IDS
from patch_codec import decode_patch
from psyn_common import Header


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_bridge(m, voice):
    # The pickup bypasses radiation. With sympathy and hair muted, moving
    # Size can only change the dry signal through the bridge return.
    def pickup(size):
        m.audio('voice_reset', [voice])
        for name, value in [('Instrument', 3), ('Body', 0), ('Sympathy', 0),
                            ('Rosin', 0), ('Size', size)]:
            m.set_param([voice], PATCH_IDS[name], value)
        m.note_on(voice, 38, 107)
        samples = []
        for _ in range(90):
            samples.extend(m.render(voice)[0])
        m.note_off(voice, 38)
        return samples

    a, b = pickup(.35), pickup(.65)
    require(a == pickup(.35), 'ARM pickup not repeatable after reset')
    energy = sum(x*x for x in a)
    require(energy > .001, 'silent ARM pickup')
    change = sqrt(sum((x-y)**2 for x, y in zip(a, b)) / energy)
    require(.001 < change < .5, f'ARM dry bridge response {change}')
    print(f'ARM cello D2: relative dry pickup change {change:.5f}')


def check_pizzicato(m, voice):
    # Both styles must actually release their string, even with the gate held.
    def pluck(style, velocity):
        m.audio('voice_reset', [voice])
        m.apply_defaults([voice])
        m.set_param([voice], PATCH_IDS['Bowing'], style)
        m.note_on(voice, 50, velocity)
        energy = []
        for _ in range(155):
            l, r = m.render(voice)
            energy.append(sum(x*x for x in l + r) / 256)
        m.note_off(voice, 50)
        return tuple(sqrt(sum(energy[i:i+15])/15) for i in (0, 60, 140))

    ringing, muted = pluck(4, 103), pluck(5, 103)
    light = pluck(4, 35)
    require(ringing[0] > 2 * light[0] > .006 and muted[0] > .02, 'pluck attack or velocity')
    require(ringing[0] > 2 * ringing[2] and ringing[1] > 3 * muted[1], 'pluck decay or mute')
    print(f'ARM pizzicato D3: attack {ringing[0]/light[0]:.2f}x, open/muted at 175 ms {ringing[1]/muted[1]:.2f}x')


def check_motion(m, voice):
    # Compare the exact same bow stroke at the expected pressure dip. Wrong
    # division or ignoring the firmware tempo both leave it near full level.
    def levels(bpm, division, depth):
        m.audio('voice_reset', [voice])
        m.apply_defaults([voice])
        m.set_tempo(bpm)
        m.set_param([voice], PATCH_IDS['Division'], division)
        m.set_param([voice], PATCH_IDS['Pump'], depth)
        m.note_on(voice, 38, 102)
        beat = 44100 * 60 / bpm / division
        before, after = int(.88 * beat / 128), int(beat / 128) + 3
        energy = []
        for i in range(after + 1):
            l, r = m.render(voice)
            if i in (before, after):
                energy.append(sum(x*x for x in l + r))
        m.note_off(voice, 38)
        return energy

    for bpm, division in [(120, 1), (160, 2)]:
        dry = levels(bpm, division, 0)
        wet = levels(bpm, division, 1)
        clear, dip = [sqrt(y/x) for x, y in zip(dry, wet)]
        require(clear > .97 and dip < .21, f'ARM pump mistimed: {bpm} BPM, {clear}, {dip}')
        print(f'ARM {bpm} BPM pump: {clear:.2f}x recovery, {dip:.2f}x downbeat')


def check_variation(m, voice):
    # Reuse one voice through idle so release tails cannot provide contrast.
    def attacks(amount):
        m.audio('voice_reset', [voice])
        m.apply_defaults([voice])
        for name, value in [('Release', .11), ('Variation', amount)]:
            m.set_param([voice], PATCH_IDS[name], value)
        ratios = []
        for _ in range(6):
            m.note_on(voice, 38, 102)
            energy = []
            for _ in range(112):
                l, r = m.render(voice)
                energy.append(sum(x*x+y*y for x, y in zip(l, r)))
            ratios.append(sqrt(3*sum(energy[:15])/sum(energy[-45:])))
            m.note_off(voice, 38)
            for _ in range(60):
                m.render(voice)
            require(not m.is_active(voice), 'repeat still ringing')
        return max(ratios)/min(ratios)

    fixed, varied = attacks(0), attacks(1)
    require(varied > fixed * 1.15, f'ARM repeats lack attack contrast: {fixed}, {varied}')
    print(f'ARM same-velocity D2: normalized attack range {fixed:.2f}x to {varied:.2f}x')


def check_performance(m, voice):
    def play(**values):
        m.audio('voice_reset', [voice])
        m.apply_defaults([voice])
        m.note_on(voice, 38, 107)
        for _ in range(55):
            m.render(voice)
        apply_macros(m, voice, values)
        for _ in range(35):
            m.render(voice)
        mid, side = [], []
        for _ in range(35):
            left, right = m.render(voice)
            mid.extend((l+r)*.5 for l, r in zip(left, right))
            side.extend((l-r)*.5 for l, r in zip(left, right))
        m.note_off(voice, 38)
        return mid, side

    def rms(x):
        return sqrt(sum(v*v for v in x)/len(x))

    dry, narrow = play()
    wide, stereo = play(Spread=100)
    gain = rms(stereo)/rms(narrow)
    require(gain > 1.8 and max(abs(a-b) for a, b in zip(dry, wide)) < 1.e-6,
            'Spread did not widen or changed mono')
    swell = rms(play(Swell=85)[0])/rms(play(Swell=-85)[0])
    require(swell > 2, 'Swell missing on held note')
    for name in ('Grip', 'Bridge', 'Vibrato', 'Wood'):
        mid, _ = play(**{name: 75})
        require(rms(mid) > .003 and rms([a-b for a, b in zip(dry, mid)]) > .001,
                f'{name} inert on held note')
    print(f'ARM held D2: six live macros, {swell:.2f}x Swell, {gain:.2f}x side RMS, mono preserved')


def check_matrix(m, voice):
    ids = PATCH_IDS
    # Route all four real sources independently while a note is held. The
    # sources only reach output via the parameter handlers and the matrix.
    def take(routes):
        m.audio('voice_reset', [voice])
        m.apply_defaults([voice])
        for name, value in routes.items():
            m.set_param([voice], ids[name], value)
        m.note_on(voice, 45, 100)
        audio = []
        for _ in range(132):
            audio.extend(m.render(voice)[0])
        m.note_off(voice, 45)
        # Default 350 ms Release reaches the 0.0001 sleep threshold at ~461 ms.
        for _ in range(180):
            m.render(voice)
        require(not m.is_active(voice) and not any(m.render(voice)[0]), 'matrix hangs voice')
        return audio

    def error(a, b):
        return sqrt(sum((x-y)**2 for x, y in zip(a, b)) / len(a))

    dry = take({})
    require(dry == take({'LFO 1 Rate': 14, 'Env 1 Wave': 7, 'Env 2 Loop': 1}), 'unrouted source leaked')
    for source in ('Env 1', 'Env 2', 'LFO 1', 'LFO 2'):
        key = source + ' > Volume'
        require(error(take({key: -.55}), take({key: .55})) > .002, 'inert source ' + source)
    for dest, base in [('Stiffness', {}), ('Tilt', {'Flex': .85}), ('Flex', {'Tilt': .36}),
                       ('Finger', {}), ('Point', {'Finger': .19})]:
        moved = take({**base, 'Env 1 > ' + dest: .52})
        require(error(take(base) if base else dry, moved) > .001, 'inert destination ' + dest)
    print('PASS ARM: signed Env 1/2 + LFO 1/2, five live string destinations, neutral bypass and sleep')


def check_ownership(m, voice):
    def held(key):
        return bool(m.audio('voice_handles_note', [voice, key]) & 255)

    def start(style):
        m.audio('voice_reset', [voice])
        m.apply_defaults([voice])
        m.set_param([voice], PATCH_IDS['Release'], .025)
        m.set_param([voice], PATCH_IDS['Bowing'], style)
        m.note_on(voice, 50, 100)

    def advance(n):
        for _ in range(n):
            if m.is_active(voice):
                m.render(voice)

    # No MIDI note-off for D3. CE can reuse the silent voice for A3.
    start(5)
    advance(450)
    require(not m.is_active(voice) and not held(50), 'expired pluck still owns its key')
    m.note_on(voice, 57, 100)
    advance(15)
    m.note_off(voice, 57)
    advance(20)
    require(not m.is_active(voice) and not held(50), 'released A3 replayed expired D3')

    # Ordinary bowed legato still returns to the held key; zero velocity lifts it.
    start(0)
    m.note_on(voice, 57, 100)
    require(held(50) and held(57), 'lost legato stack')
    m.note_off(voice, 57)
    require(held(50) and not held(57) and m.audio('voice_get_last_note', [voice]) == 50,
            'missing legato return')
    m.note_on(voice, 50, 0)
    advance(20)
    require(not held(50) and not m.is_active(voice), 'velocity zero still owns key')

    # CE keeps up to eight keys per voice. Repeats move to the top without
    # duplicating ownership. All Notes Off first discards previous keys.
    start(0)
    for key in range(51, 59):
        m.note_on(voice, key, 81)
    require(not held(50) and all(held(k) for k in range(51, 59)), 'wrong key evicted')
    m.note_on(voice, 53, 63)
    require(m.audio('voice_get_current_velocity', [voice, m.scratch]) & 255 and
            abs(u2f(m.u32(m.scratch)) - 63/127) < 1.e-6, 'wrong re-strike velocity')
    m.note_off(voice, 53)
    require(not held(53) and held(51) and held(58), 'duplicate key or wrong eviction')
    m.audio('voice_clear_previous_notes', [voice])
    require(held(58) and not any(held(k) for k in range(51, 58)), 'previous notes retained')
    m.note_off(voice, 58)
    require(not m.audio('voice_handles_any_note', [voice]) & 255, 'stuck held key')

    # Overlap must not force the short Detache release onto the next bow.
    for style, expected in enumerate((12, 13, 9, 5)):
        start(3)
        advance(60)
        m.set_param([voice], PATCH_IDS['Bowing'], style)
        m.note_on(voice, 52, 100)
        advance(35)
        m.note_off(voice, 50)
        m.note_off(voice, 52)
        advance(expected - 1)
        require(m.is_active(voice), f'early release after Detache -> {style}')
        advance(1)
        require(not m.is_active(voice), f'late release after Detache -> {style}')
    print('PASS ARM: pluck retirement, legato return, velocity-zero lift and articulation transitions')


def check_selection(image):
    # The old packed image faulted while constructing metadata at 72 and 80 KiB.
    # Model other resident engines with a single non-evictable allocation.
    for kib in (72, 80, 96, 120):
        m = Machine(image, pre_alloc=ARENA_SIZE - kib*1024 - 32)
        used = m.arena.used()
        calls = m.arena.alloc_calls
        first = m.create_metadata()
        require(first == m.create_metadata(0) == m.create_metadata(), 're-prime changed metadata')
        for pid, p in first['params'].items():
            for value in (p['min'], p['default'], p['max']):
                require(m.format_param(pid, value), 'missing label for ' + p['name'])
        require(calls == m.arena.alloc_calls, 'metadata or formatter allocated')
        voice = m.create_voice(0)
        require(m.arena.alloc_calls == calls + 1, 'voice must fit one allocation')
        m.apply_defaults([voice])
        require(not m.is_active(voice), 'selection played a note')
        # Block the remaining space; CE expects NULL, not a partial voice or a fault.
        remaining = ARENA_SIZE - m.arena.used()
        guard = m.arena.alloc(remaining - 32) if remaining > 32 else 0
        require(m.plugin('create_voice', [1]) == 0, 'failed allocation returned a voice')
        m.arena.free(guard)
        m.destroy_voice(voice)
        require(m.arena.used() == used and not m.violations and not m.forbidden_calls,
                f'leak or fault with {kib} KiB available')
    print('PASS selection: 72/80/96/120 KiB, no metadata allocations, clean voice refusal')


def main(image, ce):
    check_selection(image)
    m = Machine(image, pre_alloc=4096)
    h = m.header
    meta = m.create_metadata()
    require(h.type_id_play_tracker == 713 and h.code_name == h.patch_folder == 'BOW', 'identity')
    require(h.default_voices == 2 and h.max_voices == meta['info']['max_voices'] == 4, 'voices')
    require(h.output_channels == meta['info']['output_channels'] == 2, 'stereo')
    require(h.flags == FLAG_IDLE_SLEEP, 'Voice Sleep capability')
    require(not m.reloc_stats['skipped'], 'skipped relocations')
    params = firmware_params(meta)
    require(len(meta['params']) == 126 and len(params) == 127, 'Voice Sleep')
    require([t[0] for t in tile_labels(meta['flat'])] ==
            ['Bow', 'Strk', 'Voice', 'Plr', 'FX', 'Motion', 'Str', 'Env', 'Lfo'], 'tiles')
    routed = {0, 1, 2, 3, 6, 7, 8, 9, 10, 11, 15, *range(52, 58)}
    seen = []
    for section in meta['flat']:
        rows = [i for kind, i in section['elements'] if kind == 1]
        require(len(rows) == len(section['elements']) <= 30, 'CE section length')
        seen.extend(rows)
        for j, i in enumerate(rows):
            if i in routed:
                label = params[i]['name']
                stem = {'Rate Vib': 'Hz Vib', 'Stiffness': 'Stiff'}.get(label, label)
                if section['short'] == 'V':
                    stem = ' ' + stem
                sources = [('^1', 'Env 1'), ('^2', 'Env 2'), ('~1', 'Lfo 1'), ('~2', 'Lfo 2')]
                require([params[d]['name'] for d in rows[j+1:j+5]] ==
                        [f'{mark}{stem} < {src}' for mark, src in sources],
                        'matrix order: ' + params[i]['name'])
    require(sorted(seen) == list(range(126)), 'missing or duplicated row')
    require(all((p['min'], p['max'], p['default']) == (-1, 1, 0) for p in params[58:126]), 'depths')
    require(m.format_param(28, 13) == '8 stp' and m.format_param(36, 0) == 'ADSR' and
            m.format_param(32, 5) == 'S&H', 'source menus')
    require(params[20]['name'] == 'Variation' and params[20]['midi_cc'] == 89, 'stroke variation')
    require([p['midi_cc'] for p in params[16:20]] == [85, 86, 87, 88], 'FX CC')
    require([p['midi_cc'] for p in params[21:26]] == [14, 15, 16, 17, 18], 'Motion CC')
    require([m.format_param(21, i) for i in range(1, 6)] == ['1/4', '1/8', '1/16', '1/8.', '1/8T'],
            'pump divisions')
    for sleep in (0, 1):
        old = [p['default'] for p in params[:16]] + [sleep]
        accepted, restored, _ = firmware_deserialize(params, old, True)
        require(accepted and restored[:16] == old[:16] and restored[16:20] == [1, 0, 0, 0],
                'legacy patch enables effects')
        prior = [p['default'] for p in params[:20]] + [sleep]
        accepted, restored, _ = firmware_deserialize(params, prior, True)
        require(accepted and restored[:20] == prior[:20] and restored[20:26] == [sleep, 1, 0, 0, 0, 0],
                'v7 patch migration')
        v8 = [p['default'] for p in params[:21]] + [sleep]
        accepted, restored, _ = firmware_deserialize(params, v8, True)
        require(accepted and restored[:26] == v8[:21] + [1, 0, 0, 0, 0], 'v8 patch enables Motion')
        prior = [p['default'] for p in params[:26]] + [sleep]
        accepted, restored, _ = firmware_deserialize(params, prior, True)
        require(accepted and restored[:27] == prior and not any(restored[52:57] + restored[58:126])
                and restored[-1] == 1, 'v10 patch enables modulation')
    require([m.format_param(12, n) for n in range(1, 6)] ==
            ['Auto', 'Bass', 'Cello', 'Viola', 'Violin'], 'instruments')
    require(m.format_param(13, 1) == 'IV (low)', 'string selector')
    require([m.format_param(14, i) for i in range(6)] ==
            ['Natural', 'Dolce', 'Martele', 'Detache', 'Pizzicato', 'Pizz Mute'], 'bowing styles')
    require([(meta['macros'][i]['name'], meta['macros'][i]['bipolar']) for i in range(6)] ==
            [('Grip', True), ('Swell', True), ('Bridge', True), ('Spread', False),
             ('Vibrato', False), ('Wood', True)], 'performance macros')
    for idx, param in meta['params'].items():
        require(m.format_param(idx, param['default']), 'formatter ' + param['name'])
    for macro in meta['macros'].values():
        require(2 <= len(macro['modifiers']) <= 6 and all(params[pid]['macro_op'] == 0 and 0 < abs(amount) <= 2
                for pid, amount in macro['modifiers']), 'macro ' + macro['name'])

    # CE accepts mismatched engines with matching parameter counts as well.
    stock = {f.stem: Header(f.read_bytes()).type_id_play_tracker
             for f in (ce / 'synth/prebuilt').glob('*.psyn')}
    require(stock and 713 not in stock.values(), 'stock plugin ID collision')
    patches = list((ce / 'sd-card/System/Synths/Patches').glob('*/*.patch'))
    require(patches, 'missing factory patches')
    for file in patches:
        patch, _ = decode_patch(file.read_bytes())
        require(patch['instrumentTypeId'] != 713 and len(patch['params']) not in (126, 127),
                f'possible patch collision: {file}')
    print(f'ID 713 clear in {len(stock)} prebuilt headers + {len(patches)} factory patches; '
          f"macros: {', '.join(mac['name'] for mac in meta['macros'].values())}")

    voices = [m.create_voice(i) for i in range(h.max_voices)]
    m.apply_defaults(voices)
    v = voices[0]
    require(not m.is_active(v), 'voice initially active')
    m.reset_stack_watermark()
    before = m.arena.alloc_calls
    m.note_on(v, 69, 102)
    require(m.is_active(v), 'note did not start')
    audio = []
    for _ in range(64):
        l, r = m.render(v)
        require(all(isfinite(x) and abs(x) <= .8 for x in l + r), 'output bounds')
        audio.extend(l)
    rms = sqrt(sum(x*x for x in audio[-4096:]) / 4096)
    require(rms > .01 and l != r and any(m.render_graph(v)), 'silent voice, stereo or graph')
    # Short AMDF around A4. The broader octave-aware test is in test.cpp.
    lag = min(range(85, 115), key=lambda n: sum(abs(audio[i] - audio[i-n])
                                               for i in range(4096, len(audio))))
    require(99 <= lag <= 102, f'wrong A4 period {lag}')
    def partial(hz):
        return abs(sum(x * exp(-2j*pi*hz*i/44100) for i, x in enumerate(audio[-2048:])))
    ratio = partial(880) / partial(440)
    require(.8 < ratio < 4, f'ARM violin harmonic balance {ratio}')
    m.set_param([v], PATCH_IDS['Release'], .025)
    m.note_off(v, 69)
    require(m.is_active(v), 'hard cut')
    for _ in range(24):
        m.render(v)
    require(not m.is_active(v) and not any(m.render(v)[0]), 'did not sleep')
    # Same MIDI note on all four bodies through actual SDK parameter callbacks.
    fingerprints = set()
    voice = voices[0]  # Reset the same RNG seed each time: only the model varies.
    for i in range(4):
        m.audio('voice_reset', [voice])
        m.set_param([voice], PATCH_IDS['Instrument'], i + 2)
        m.note_on(voice, 60, 100)
        for _ in range(54):
            l, r = m.render(voice)
        require(all(isfinite(x) for x in l + r) and max(map(abs, l)) > .003, 'silent model')
        fingerprints.add(l)
        m.note_off(voice, 60)
    require(len(fingerprints) == 4, 'identical models')
    # Open violin A4; hold patch, pitch and stroke seed constant across velocities.
    levels = []
    for velocity in (24, 127):
        m.audio('voice_reset', [voice])
        m.note_on(voice, 69, velocity)
        take = []
        for _ in range(115):
            take.extend(m.render(voice)[0])
        attack = sqrt(sum(x*x for x in take[:2176]) / 2176)
        sustain = sqrt(sum(x*x for x in take[-4096:]) / 4096)
        require(sustain > .002 and attack > 0, 'silent velocity test')
        levels.append((sustain, attack / sustain))
        m.note_off(voice, 69)
    require(levels[1][0] > 2.4 * levels[0][0] and levels[1][1] > 1.3 * levels[0][1],
            f'ARM velocity contrast: {levels}')
    print(f'ARM A4 velocity 24→127: {levels[1][0]/levels[0][0]:.2f}x sustain, '
          f'{levels[1][1]/levels[0][1]:.2f}x relative attack')
    check_ownership(m, voice)
    check_bridge(m, voice)
    check_performance(m, voice)
    check_variation(m, voice)
    check_motion(m, voice)
    check_pizzicato(m, voice)
    check_matrix(m, voice)
    require(before == m.arena.alloc_calls and not m.forbidden_calls, 'audio-path allocation or I/O')
    stack = m.stack_high_water()
    for voice in voices:
        m.destroy_voice(voice)
    require(not m.violations, str(m.violations))
    print(f'PASS ARM: A4 lag {lag}, RMS {rms:.4f}, H2:H1 amplitude {ratio:.2f}, release to idle, '
          f'4 voices allocated, arena peak {m.arena.peak} B, audio stack watermark {stack} B')


if __name__ == '__main__':
    main(sys.argv[1], Path(sys.argv[2]))
