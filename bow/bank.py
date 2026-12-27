"""Build a local Tracker CE bank and audition the decoded patches in Unicorn."""
from array import array
from math import isfinite, sqrt
from pathlib import Path
import sys
import wave
from zipfile import ZipFile, ZIP_DEFLATED

from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine
from patch_keys import PATCH_IDS, PATCH_KEYS
from make_patches import build_patch
from patch_codec import decode_patch, encode_patch
from performance import apply_macros

# Name, audition note, two Performance columns to play, base patch.
# Leave headroom for all six macros, even on the more treated sounds.
BANK = [
    ('01 Close Cello', 38, ('Swell', 'Wood'), {'Instrument': 3}),
    ('02 Felt Bass', 30, ('Grip', 'Swell'), {
        'Instrument': 2, 'Bowing': 1, 'Position': .34, 'Attack': .045,
        'Damping': .52, 'Rosin': .14, 'Tape': .31, 'Vibrato': .11}),
    ('03 Ember Viola', 55, ('Bridge', 'Spread'), {
        'Instrument': 4, 'Bowing': 2, 'Attack': .052, 'Release': .29,
        'Pressure': .49, 'Rosin': .26, 'Tape': .22, 'Width': 1.28}),
    ('04 Silk Violin', 66, ('Vibrato', 'Spread'), {
        'Instrument': 5, 'Bowing': 1, 'Position': .33, 'Attack': .059,
        'Speed': .51, 'Rosin': .12, 'Width': 1.32, 'Chorus': .13}),
    ('05 Pulse Cello', 45, ('Grip', 'Vibrato'), {
        'Instrument': 3, 'Bowing': 3, 'Attack': .035, 'Release': .26,
        'Vib Rate': 6.1, 'Vibrato': .13, 'Tremolo': .57, 'Tape': .28}),
    ('06 Wide Arco', 43, ('Wood', 'Bridge'), {
        'Bowing': 1, 'Attack': .068, 'Release': .50, 'Sympathy': .58,
        'Width': 1.52, 'Chorus': .24, 'Tape': .12}),
    ('07 Spool', 57, ('Swell', 'Spread'), {
        'Bowing': 1, 'Attack': .12, 'Release': .46, 'Vibrato': .07,
        'Tape': .52, 'Wear': .78, 'Chorus': .27, 'Comp': .35, 'Width': 1.34}),
    ('08 Undertow', 45, ('Wood', 'Spread'), {
        'Attack': .026, 'Release': .24, 'Width': 1.42, 'Chorus': .16,
        'Comp': .68, 'Pump': .96, 'Division': 1, 'Tape': .18}),
    ('09 Twin Horn', 60, ('Grip', 'Swell'), {
        'Position': .22, 'Attack': .052, 'Speed': .6, 'Vibrato': .08,
        'Tape': .46, 'Rotor': .86, 'Comp': .45, 'Wear': .21}),
    ('10 Switchback', 34, ('Grip', 'Bridge'), {
        'Instrument': 2, 'Bowing': 3, 'Attack': .02, 'Release': .14,
        'Position': .16, 'Rosin': .32, 'Vibrato': .05, 'Tape': .76,
        'Division': 2, 'Pump': .83, 'Comp': .88, 'Rotor': .28}),
    ('11 Pizzicato', 50, ('Grip', 'Bridge'), {
        'Bowing': 4, 'Position': .34, 'Attack': .064, 'Release': .47,
        'Pressure': .49, 'Damping': .32, 'Vibrato': .07, 'Sympathy': .44}),
    ('12 Pizz Mute', 38, ('Swell', 'Wood'), {
        'Bowing': 5, 'Position': .23, 'Attack': .05, 'Release': .18,
        'Pressure': .55, 'Damping': .52, 'Rosin': .16, 'Vibrato': .03}),
]

# Physical studies: no inserts. Rate 13 = 8 Tracker steps, 14 = 6,
# 15 = 4, 16 = 3. The first patch is the unmodulated two-plane reference.
STRING = {'Stiffness': .65, 'Flex': .85, 'Tilt': .36}
BANK += [
    ('13 Two Planes', 50, ('Swell', 'Wood'), {**STRING, 'Instrument': 3}),
    ('14 Moth Wing', 45, ('Grip', 'Vibrato'), {
        **STRING, 'Instrument': 3, 'Bowing': 1, 'Vibrato': .09, 'Rosin': .12,
        'LFO 1 Rate': 0, 'LFO 1 Hz': .31, 'LFO 1 Retrig': 0,
        'LFO 1 > Tilt': .085, 'LFO 1 > Position': -.037,
        'LFO 2 Rate': 0, 'LFO 2 Hz': .43, 'LFO 2 > Stiffness': .11,
        'Env 1 Attack': .74, 'Env 1 > Vibrato': .23, 'Env 2 > Pressure': .06}),
    ('15 Glass Thread', 50, ('Bridge', 'Wood'), {
        **STRING, 'Instrument': 3, 'Point': .5, 'Finger': .025, 'Damping': .16,
        'Env 1 Attack': .55, 'Env 1 Sustain': .78, 'Env 1 > Finger': .26,
        'LFO 1 Wave': 4, 'LFO 1 Polarity': 0, 'LFO 1 Rate': 14,
        'LFO 1 > Point': -.37, 'LFO 2 > Flex': -.14, 'Env 2 > Rosin': -.115}),
    ('16 Paper Koto', 50, ('Grip', 'Bridge'), {
        **STRING, 'Instrument': 3, 'Bowing': 4, 'Attack': .023, 'Damping': .21,
        'Release': .55, 'Position': .19, 'Point': .25, 'Pressure': .66,
        'Env 1 Attack': .135, 'Env 1 > Finger': .36, 'Env 2 > Pitch': .075,
        'Env 2 Attack': .004, 'Env 2 Decay': .14, 'LFO 1 Wave': 5,
        'LFO 1 Retrig': 0, 'LFO 1 Rate': 11, 'LFO 1 > Position': .11,
        'LFO 1 > Point': .26, 'LFO 2 Rate': 16, 'LFO 2 > Tilt': .28}),
    ('17 Elastic Rail', 43, ('Grip', 'Swell'), {
        **STRING, 'Instrument': 3, 'Position': .31, 'Finger': .095, 'Damping': .23,
        'LFO 1 Wave': 1, 'LFO 1 Rate': 14, 'LFO 1 > Stiffness': .62,
        'LFO 1 > Point': -.37, 'LFO 1 > Flex': -.54, 'LFO 2 Rate': 15,
        'LFO 2 > Tilt': .32, 'LFO 2 > Pressure': .135, 'Env 2 > Speed': .23}),
    ('18 Breathing Box', 38, ('Swell', 'Wood'), {
        **STRING, 'Instrument': 2, 'Body': .82, 'Damping': .29, 'Speed': .64,
        'Env 1 Wave': 2, 'Env 1 Loop': 1, 'Env 1 Attack': .36, 'Env 1 Release': .64,
        'Env 1 > Size': .68, 'Size': .16, 'Env 1 > Speed': -.34,
        'LFO 1 Rate': 14, 'LFO 1 > Sympathy': .56, 'LFO 1 > Body': .32,
        'LFO 2 Rate': 16, 'LFO 2 > Rosin': .19, 'LFO 2 > Position': .09}),
    ('19 Fault Loom', 48, ('Grip', 'Bridge'), {
        **STRING, 'Instrument': 4, 'Pressure': .52, 'Damping': .24, 'Finger': .13,
        'LFO 1 Wave': 5, 'LFO 1 Rate': 12, 'LFO 1 > Point': .44,
        'LFO 1 > Tilt': .54, 'LFO 1 > Position': .20, 'LFO 1 > Rosin': .28,
        'LFO 2 Wave': 3, 'LFO 2 Rate': 16, 'LFO 2 > Finger': .135,
        'Env 2 Wave': 6, 'Env 2 Loop': 1, 'Env 2 Rate': 17,
        'Env 2 > Speed': .38, 'Env 2 > Volume': .19}),
    ('20 Octave Mill', 38, ('Swell', 'Bridge'), {
        **STRING, 'Instrument': 3, 'Vibrato': 0, 'Position': .21, 'Speed': .62,
        'LFO 1 Wave': 4, 'LFO 1 Rate': 15, 'LFO 1 Polarity': 0,
        'LFO 1 > Pitch': 1, 'LFO 1 > Stiffness': -.56, 'LFO 1 > Size': -.28,
        'LFO 2 Rate': 16, 'LFO 2 > Flex': .55, 'LFO 2 > Damping': .25,
        'Env 1 Wave': 4, 'Env 1 Loop': 1, 'Env 1 Rate': 14,
        'Env 1 > Pressure': .18, 'Env 1 > Position': .24, 'Env 2 > Rosin': .21}),
]

# Performance values are offsets in -100..100, not absolute MIDI CCs.
# performanceFx.cpp maps full scale to 127 CC steps, added to the base
# in mtAudioEngine.cpp. A bipolar macro has only 63 steps on either side.
PADS = {'Grip': (-23, 12, 29), 'Swell': (-34, 12, 29), 'Bridge': (-28, 12, 28),
        'Spread': (20, 48, 75), 'Vibrato': (16, 38, 65), 'Wood': (-20, 14, 30)}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def pad_values(meta, names, row):
    values = {}
    for macro in meta['macros'].values():
        name = macro['name']
        if name in names:
            centre = 63 if macro['bipolar'] else 0
            cc = int(centre + PADS[name][row] * 1.27)
            require(0 <= cc <= (126 if centre else 127), 'pad clips: ' + name)
            values[name] = 100 * (cc - centre) / (63 if centre else 127)
    require(set(values) == set(names), 'missing performance route')
    return values


def pad_card():
    rows = [
        'BOW | Tracker+ Performance FX', '',
        'Use a new project or a copy. Set Config > Project > Performance presets',
        'to Per Project. Load BOW in Synth 1. For another slot use S2 or S3.',
        'In Performance FX press Rec to edit. Select six free columns with',
        'Left/Right. Use Up/Down to choose the six assignments below.',
        'Hold each pad and turn the wheel to set the value. Leave the first',
        'row at zero. Press Rec again to finish. Save the project.', '',
        'Assignment      Control     Reset   Row 1   Row 2   Row 3',
    ]
    for i, (name, values) in enumerate(PADS.items(), start=1):
        rows.append(f'S1 macro {i}      {name:<10}      0' + ''.join(f'{v:+8d}' for v in values))
    rows += ['', 'These are Performance offsets, not MIDI CC values.',
             'Start on 01 Close Cello. Hold D2. Step Swell up the three rows,',
             'then bring in Spread and Vibrato. Tap the reset pad in each column',
             'to return to the underlying instrument or pattern value.']
    return '\n'.join(rows) + '\n'


def decode(data, meta):
    patch, tail = decode_patch(data)
    require(not tail and encode_patch(patch) == data, 'patch round trip')
    require(patch['instrumentTypeId'] == 713 and not any(s['filePath'] for s in patch['samples']),
            'wrong BOW identity or external samples')
    stored = [p['value'] for p in patch['params']]
    accepted, values, notes = firmware_deserialize(firmware_params(meta), stored, True)
    require(accepted and not notes and values == stored and values[-1] == 1, 'invalid patch controls')
    for i, route in meta['macros'].items():
        saved = patch['macros'][i]
        mods = saved['modifiers'][:saved['modifiersCount']]
        require(saved['name'] == route['name'] and saved['bipolar'] == route['bipolar'] and
                [(x['paramId'], x['amount']) for x in mods] == list(route['modifiers']),
                'patch lost route: ' + route['name'])
    return values[:-1]


def play(m, voice, base, note, names):
    m.audio('voice_reset', [voice])
    for pid, value in enumerate(base):
        m.set_param([voice], pid, value)
    plucked = base[PATCH_IDS['Bowing']] >= 4
    samples = array('f')
    # One long bow or a fresh pluck at each pad change.
    for blocks, pads in [(130, {}), (100, pad_values(m.metadata, names, 0)),
                         (180, pad_values(m.metadata, names, 1)),
                         (210, pad_values(m.metadata, names, 2)), (85, {})]:
        apply_macros(m, voice, pads, base=base)
        start = len(samples)
        if plucked or start == 0:
            m.note_on(voice, note, 98)
        for _ in range(blocks):
            left, right = m.render(voice)
            for l, r in zip(left, right):
                samples.extend((l, r))
        if plucked:
            require(max(map(abs, samples[start:start+8192])) > .01, 'missing pluck')
            m.note_off(voice, note)
        else:
            require(max(map(abs, samples[-4096:])) > .003, 'held note dropped out')
    if not plucked:
        m.note_off(voice, note)
    for _ in range(280):
        left, right = m.render(voice)
        for l, r in zip(left, right):
            samples.extend((l, r))
    require(not m.is_active(voice) and not any(samples[-256:]), 'release did not end')
    require(all(isfinite(x) and abs(x) <= .8 for x in samples), 'invalid output')
    return samples


def build(image):
    out = image.parent
    m = Machine(str(image), pre_alloc=4096)
    meta = m.create_metadata()
    require(m.header.type_id_play_tracker == 713 and m.header.patch_folder == 'BOW', 'expected BOW')
    require([meta['macros'][i]['name'] for i in range(6)] == list(PADS), 'wrong bank layout')
    schema = {'header': {'type_id_play_tracker': m.header.type_id_play_tracker},
              'params': [dict(p, id=i, name=PATCH_KEYS[i]) for i, p in sorted(meta['params'].items())],
              'macros': [dict(route, index=i) for i, route in meta['macros'].items()]}
    bank = out / 'Patches' / 'BOW'
    bank.mkdir(parents=True, exist_ok=True)
    voice = m.create_voice(0)
    m.set_tempo(120)
    m.apply_defaults([voice])
    files = []
    audio = array('h')
    for name, note, names, overrides in BANK:
        data = encode_patch(build_patch(schema, '', overrides))
        base = decode(data, meta)
        samples = play(m, voice, base, note, names)
        level = sqrt(sum(x*x for x in samples) / len(samples))
        print(f'{len(audio)/88200:5.2f}s {name}: {names}, RMS {level:.4f}, peak {max(map(abs, samples)):.4f}')
        audio.extend(round(32767*x) for x in samples)
        path = bank / (name + '.patch')
        path.write_bytes(data)
        files.append(path)
    m.destroy_voice(voice)
    require(not m.violations and not m.forbidden_calls, 'ARM runtime violation')
    with wave.open(str(out / 'bank.wav'), 'wb') as wav:
        wav.setparams((2, 2, 44100, 0, 'NONE', 'not compressed'))
        if sys.byteorder != 'little':
            audio.byteswap()
        wav.writeframes(audio.tobytes())
    card = pad_card()
    (out / 'Performance.txt').write_text(card, encoding='utf-8')
    with ZipFile(out / 'BOW-Performance.zip', 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr('Performance.txt', card)
        for path in [image, *files]:
            archive.write(path, 'System/Synths/' + path.relative_to(out).as_posix())
        for name in ('README.md', 'OctetViolins-LICENSE.txt'):
            archive.write(Path(__file__).with_name(name), name)
    print(f'PASS {len(files)} BOW patches, six macro routes each, packed ARM audition')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
