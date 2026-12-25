"""Build native RIFT patches and check the decoded controls in the packed ARM engine."""
from hashlib import sha256
from math import isfinite, sqrt
from pathlib import Path
import struct
import sys

from archives import write_archives

from emu.abi import ARENA_SIZE, MIDI_PITCH_BEND, UC_HOOK_BLOCK
from emu.machine import Machine
from emu.firmware import firmware_deserialize, firmware_params, tile_labels
from make_patches import build_patch, macro_amount
from patch_codec import decode_patch, encode_patch
from psyn_common import Header
from touch import GESTURES

# Same low note and starting Throat position in 18–21. Isolate the oscillator: no filter,
# sub, post effect, second layer, cross-modulation or external sync.
OSC_STUDY = {
    'A Table': 1, 'A Scan': .105, 'A Pan': -.14, 'B FX': 0, 'Balance': 0, 'Sub': 0,
    'A Filter': 0, 'B Filter': 0, 'A Res': 0, 'B Res': 0, 'A Drive': 0, 'B Drive': 0,
    'Cross': 0, 'B to A': 0, 'A to B': 0, 'Sync': 0, 'Combine': 0, 'Wet': 0,
    'Feedback': 0, 'Delay': 1,
    'Attack': .014, 'Sustain': .84, 'Release': .14, 'Volume': .49,
}

# Five matched studies: both oscillators feed A, B is bypassed. Only the
# filter model changes, so its behaviour is audible at identical gain.
FILTER_STUDY = {
    **OSC_STUDY, 'A Table': 8, 'A Scan': .31, 'A FX': 3, 'A Shape': .18, 'A Edge': .14,
    'B Table': 1, 'B Scan': .56, 'B FX': 2, 'B Tune': 7.06, 'B Shape': .39, 'B Edge': .08,
    'Balance': .27, 'B Pan': .28, 'Cross': 3, 'B to A': .033, 'A to B': .025,
    'Routing': 1, 'A Cut': .43, 'A Drive': .185, 'A Res': .68, 'A Slope': 1,
    'Attack': .006, 'Key Track': 0, 'Volume': .39,
}

# Measurements use isolated probe notes, not a sequenced demo.
PATCHES = [
    ('01 Jaw Trap', 38, {}),
    ('02 Drill Press', 34, {'Cross': 2, 'A to B': -.17, 'Combine': 9, 'Sync': 2, 'Sync Set': .24,
        'A Table': 8, 'B Table': 5, 'B Tune': 19.15,
        'B to A': .49, 'Balance': .11, 'A FX': 2, 'A Shape': .62, 'A Edge': .32,
        'Wet': .3, 'A Slope': 1, 'A Res': .55}),
    ('03 Wire Bite', 46, {'Volume': .94, 'Cross': 3, 'A to B': .14, 'Combine': 2, 'Feedback': -.12, 'Delay': 17,
        'A Table': 6, 'B Table': 3, 'A FX': 1, 'A Shape': .4,
        'A Edge': .84, 'B Tune': 6.73, 'Wet': .73, 'Routing': 2, 'Sub': .1,
        'Sustain': .16, 'Decay': .09, 'Unison': 4}),
    ('04 Wrong Mouth', 42, {'Volume': .97, 'A Drive': .61, 'B Drive': .56,
        'A to B': -.43, 'Combine': 11, 'Wet': .43,
        'A Table': 1, 'B Table': 1, 'B Tune': -12, 'B FX': 0,
        'A FX': 0, 'B to A': .22,
        'A Filter': 2, 'A Res': .63, 'Unison': 5, 'Spread': .69}),
    ('05 Glass Wasp', 64, {'Cross': 1, 'Sync': 3, 'Sync Set': .90, 'Combine': 7, 'Wet': .32,
        'A Table': 3, 'B Table': 7, 'A FX': 1, 'B FX': 3,
        'A Shape': .28, 'B Edge': .31, 'B Tune': -5.25, 'A Edge': .61, 'B to A': -.27,
        'Unison': 2, 'Spread': .81, 'Sub': 0, 'Release': .24}),
    ('06 Ratchet', 40, {'Cross': 3, 'Sync': 5, 'Sync Set': .71, 'Combine': 8, 'Wet': .38,
        'A Table': 2, 'B Table': 6, 'A FX': 2, 'B FX': 2,
        'A Edge': .19, 'B Edge': .33,
        'B Filter': 3}),
    ('07 Heat Sink', 32, {'Volume': .36, 'Cross': 2, 'A to B': .11, 'Combine': 10, 'Sync': 1, 'Sync Set': 0,
        'A Table': 5, 'B Table': 9, 'B Tune': -12, 'B FX': 0,
        'A Shape': .72, 'A Edge': .29, 'B to A': .62, 'Wet': .47, 'Sub': .55,
        'Routing': 1, 'B Filter': 1, 'B Cut': .82}),
    ('08 Swarf', 53, {'Combine': 3, 'Wet': .69, 'Feedback': .74, 'Delay': 43, 'A to B': .45,
        'A Table': 4, 'B Table': 7, 'A FX': 0, 'B FX': 0,
        'B to A': .68, 'B Tune': 3.37, 'Unison': 3, 'Spread': .88, 'Sub': 0,
        'A Filter': 3, 'B Filter': 4, 'Sustain': .06, 'Decay': .082, 'Release': .042}),
    ('09 Split Tongue', 43, {'Cross': 1, 'Combine': 5, 'Wet': .57, 'A to B': -.28,
        'A Table': 9, 'B Table': 1, 'A FX': 0, 'B FX': 2,
        'A Pan': -.46, 'B Pan': .58, 'A Scan': .66, 'B Edge': .14, 'Balance': .57,
        'B Tune': 11.86, 'B Res': .58, 'A Cut': .38}),
    ('10 Broken Radar', 57, {'Cross': 2, 'Sync': 4, 'Sync Set': .27, 'Combine': 4, 'Wet': .58,
        'A Table': 7, 'B Table': 4, 'A FX': 1, 'B FX': 0,
        'B Tune': -23.7, 'Sub': .05,
        'A Filter': 4, 'Unison': 6, 'Spread': .86}),
    ('11 Clang Skin', 48, {'Volume': .96, 'Cross': 3, 'Feedback': -.21, 'Delay': 61,
        'A Table': 3, 'B Table': 2, 'A FX': 0, 'B FX': 1,
        'B Tune': 14.4, 'B Edge': .38,
        'Wet': .94, 'Decay': .115, 'Sustain': 0, 'Sub': .12, 'Release': .045, 'A Filter': 0}),
    ('12 Chain Saw', 39, {'Cross': 1, 'Combine': 6, 'Wet': .47, 'A to B': .15,
        'A Table': 8, 'B Table': 6, 'A FX': 2, 'B FX': 3,
        'Unison': 1, 'Copies': 1, 'Spread': .67, 'A Edge': .1, 'B Edge': .28,
        'B Tune': .19, 'A Res': .63, 'A Cut': .52, 'A Drive': .51}),
    # After the strike, one macro brings both phase paths, XOR and feedback into play.
    ('13 Fault Line', 57, {'Cross': 3, 'B to A': 0, 'A to B': 0, 'Feedback': 0, 'Delay': 5,
        'A FX': 0, 'B FX': 0, 'A Scan': .58, 'B Table': 7, 'B Tune': 13.7,
        'Balance': 0, 'Sub': 0, 'Combine': 2, 'Wet': 0, 'Sustain': 1,
        'A Filter': 0, 'B Filter': 0, 'Volume': .48}),
    # Feedback studies. Keep one host voice per key, without stacked unison.
    ('14 Low Throat', 36, {
        'A Table': 1, 'A Scan': .19, 'A FX': 0, 'B Table': 5, 'B Scan': .13,
        'B FX': 0, 'B Tune': .16, 'Balance': .27, 'Sub': .30, 'Sub Tone': .45,
        'Cross': 4, 'B to A': .17, 'A to B': -.08, 'Feedback': .094, 'Delay': 61,
        'Combine': 5, 'Wet': .22, 'A Cut': .365, 'A Res': .72, 'A Drive': .33,
        'B Filter': 1, 'B Cut': .30, 'B Res': .28, 'B Drive': .11,
        'Sustain': .83, 'Attack': .018, 'Release': .18, 'Volume': .46}),
    ('15 Chain Dog', 33, {
        'A Table': 8, 'A Scan': .26, 'A FX': 2, 'A Shape': .19, 'A Edge': .19,
        'B Table': 2, 'B Scan': .21, 'B Tune': -11.65, 'B FX': 0, 'Balance': .19,
        'Cross': 2, 'B to A': .24, 'A to B': -.07, 'Sync': 2, 'Sync Set': .34,
        'Combine': 10, 'Wet': .19, 'Feedback': -.062, 'Delay': 37, 'Sub': .40,
        'A Cut': .415, 'A Res': .67, 'A Drive': .25, 'A Slope': 1,
        'B Filter': 1, 'B Cut': .36, 'B Res': .44,
        'Attack': .006, 'Release': .095, 'Sustain': .72, 'Volume': .46}),
    ('16 Cavern', 38, {
        'A Table': 5, 'A Scan': .24, 'A FX': 0, 'B Table': 1, 'B Scan': .46,
        'B Tune': -.27, 'B FX': 0, 'Cross': 1, 'B to A': .08, 'A to B': -.052,
        'Combine': 1, 'Wet': .15, 'Feedback': .121, 'Delay': 52, 'Balance': .08,
        'Routing': 2, 'Sub': .28, 'A Cut': .292, 'A Res': .62, 'A Drive': .21,
        'B Filter': 2, 'B Cut': .39, 'B Res': .88, 'B Drive': .29,
        'Attack': .072, 'Sustain': .87, 'Release': .27, 'Volume': .45}),
    ('17 Hot Mic', 40, {
        'A Table': 0, 'A Scan': .35, 'A FX': 0, 'B Table': 3, 'B FX': 0,
        'B Scan': .18, 'B Tune': 12.23, 'Cross': 3, 'B to A': .045, 'A to B': .018,
        'Feedback': -.108, 'Delay': 23, 'Combine': 7, 'Wet': .15, 'Balance': .13,
        'Routing': 2, 'Sub': .29, 'A Cut': .34, 'A Res': .61, 'A Drive': .17,
        'B Filter': 2, 'B Cut': .445, 'B Res': .93, 'B Drive': .16, 'B Slope': 1,
        'Attack': .032, 'Sustain': .78, 'Release': .22, 'Volume': .39}),
    ('18 Half Rate', 36, {**OSC_STUDY, 'A FX': 1, 'A Shape': .12, 'A Edge': .25}),
    ('19 Torn Pulse', 36, {**OSC_STUDY, 'A FX': 2, 'A Shape': .17, 'A Edge': .075}),
    ('20 Buckle', 36, {**OSC_STUDY, 'A FX': 3, 'A Shape': .16, 'A Edge': .13}),
    ('21 Bite Back', 36, {**OSC_STUDY, 'A FX': 0, 'Feedback': .031}),
    # Two independently moving read heads. The classic oscillator's pulse
    # width breathes on L2, freeing the five M3 destinations for the sweep.
    ('22 Maw', 36, {**OSC_STUDY, 'A FX': 3, 'A Shape': .07, 'A Edge': .09,
        'B Table': 0, 'B Scan': .84, 'B FX': 2, 'B Shape': .41, 'B Edge': .06,
        'B Tune': -.09, 'Balance': .39, 'B Pan': .19}),
    # Dry reciprocal pairs. B is a modulator only, with no sub or filter.
    ('23 Rat King', 36, {**OSC_STUDY, 'A FX': 0, 'Cross': 1,
        'B Table': 9, 'B Scan': .08, 'B Tune': -12, 'B to A': .16, 'A to B': -.06}),
    ('24 Kickback', 36, {**OSC_STUDY, 'A FX': 0, 'Cross': 2,
        'B Table': 5, 'B Scan': .12, 'B Tune': .11, 'B to A': .12, 'A to B': -.09}),
    ('25 Splinter', 36, {**OSC_STUDY, 'A FX': 0, 'Cross': 3,
        'B Table': 9, 'B Scan': .05, 'B Tune': 7.02, 'B to A': .047, 'A to B': .026}),
    ('26 Rip Tide', 36, {**OSC_STUDY, 'A FX': 0, 'Cross': 4,
        'B Table': 2, 'B Scan': .42, 'B Tune': -11.87, 'B to A': .18, 'A to B': -.14}),
    ('27 Snap Jaw', 36, {**OSC_STUDY, 'A Scan': .36, 'A FX': 3, 'A Shape': .11, 'A Edge': .065}),
    ('28 Undertow', 36, {**OSC_STUDY, 'A FX': 0, 'Cross': 2,
        'B Table': 5, 'B Scan': .49, 'B Tune': .11, 'B to A': .14, 'A to B': -.04}),
    ('29 Loose Pins', 36, {**OSC_STUDY, 'A Scan': .35, 'A FX': 0, 'Cross': 3,
        'B Table': 9, 'B Scan': .05, 'B Tune': 7.02, 'B to A': .08, 'A to B': .03}),
    ('30 Overload', 36, {**FILTER_STUDY, 'A Filter': 5}),
    ('31 Wire Rack', 36, {**FILTER_STUDY, 'A Filter': 6}),
    ('32 Hollow Wire', 36, {**FILTER_STUDY, 'A Filter': 7}),
    ('33 Dictation', 36, {**FILTER_STUDY, 'A Filter': 8}),
    ('34 Phase Sink', 36, {**FILTER_STUDY, 'A Filter': 9}),
]

# M3 at full travel: offsets in the editor's own units, not normalized depths.
# The four new studies share the same scan travel, with no filter destinations.
GROWL = {
    '14 Low Throat': {'Feedback': .224, 'A Cut': .18, 'A Res': .20, 'B to A': .43, 'A to B': -.19},
    '15 Chain Dog': {'Feedback': -.265, 'B to A': .40, 'A to B': -.14, 'Wet': .38, 'A Cut': .17},
    '16 Cavern': {'Feedback': .257, 'B Cut': .196, 'B Res': .11, 'A to B': -.12, 'B to A': .24},
    '17 Hot Mic': {'Feedback': -.243, 'B Cut': .237, 'B Res': .07, 'B to A': .13, 'Wet': .26},
    '18 Half Rate': {'A Scan': .745, 'A Shape': .50},
    '19 Torn Pulse': {'A Scan': .745, 'A Shape': .59, 'A Edge': .41},
    '20 Buckle': {'A Scan': .745, 'A Shape': .74, 'A Edge': .45},
    '21 Bite Back': {'A Scan': .745, 'Feedback': .169},
    '22 Maw': {'A Scan': .745, 'B Scan': -.71, 'A Shape': .75, 'A Edge': .41, 'B Edge': .35},
    '23 Rat King': {'A Scan': .56, 'B to A': .71, 'A to B': -.48},
    '24 Kickback': {'A Scan': .58, 'B to A': .78, 'A to B': -.56},
    '25 Splinter': {'A Scan': .52, 'B to A': .61, 'A to B': .32},
    '26 Rip Tide': {'A Scan': .49, 'B to A': .82, 'A to B': -.85},
    '27 Snap Jaw': {'A Scan': .51, 'A Shape': .54, 'A Edge': .40},
    '28 Undertow': {'A Scan': .51, 'B to A': .55, 'A to B': -.41},
    '29 Loose Pins': {'A Scan': .37, 'B to A': .61, 'A to B': .32},
}


class Rack(Machine):
    # The shared emulator has one sample mapping. Expose it at either slot, never both.
    mapped_slot = 0

    def _host_patch_get_sample(self, r, sp):
        if r[1] != self.mapped_slot:
            return 0
        return super()._host_patch_get_sample([r[0], 0, r[2]], sp)


def editor(m, ce, *, voices=(2, 4)):
    h = m.header
    assert h.code_name == h.patch_folder == 'RIFT' and h.type_id_play_tracker == 717
    assert (h.default_voices, h.max_voices, h.output_channels) == (*voices, 2)
    assert h.flags & 1 and not m.reloc_stats['skipped']
    factory = list((ce/'synth/prebuilt').glob('*.psyn'))
    assert factory and all(Header(f.read_bytes()).type_id_play_tracker != 717 for f in factory)
    meta = m.create_metadata()
    assert meta['info']['max_voices'] == h.max_voices
    assert [s['name'] for s in meta['sample_slots']] == ['A WAV', 'B WAV']
    assert [t[0] for t in tile_labels(meta['flat'])] == [
        'Osc A', 'Osc B', 'Rift', 'Filter', 'Routes', 'Mixer', 'ENVs', 'Clocks', 'Voice']
    assert len(meta['l33']) == len(meta['flat'])
    controls = []
    for flat, grid in zip(meta['flat'], meta['l33']):
        assert flat['elements'] == grid['subsections'][0]['elements']
        assert len(flat['elements']) + (flat['name'] == 'Voice') <= 30
        controls += flat['elements']
    assert sorted(i for kind, i in controls if kind == 2) == [0, 1]
    params = meta['params']
    assert sorted(i for kind, i in controls if kind == 1) == list(range(len(params)))
    ids = m.param_ids()
    assert len(ids) == len(params) == 191 and ids['Rand Trig'] == 125
    assert ids['Smooth Trig']==165 and ids['R8 Depth']==190
    menus = {}
    for slot in range(1,9):
        src, dest, depth = [params[ids[f'R{slot} {field}']] for field in ('Source','Dest','Depth')]
        assert src['is_enum'] and dest['is_enum'] and not depth['is_enum']
        assert src['default']==depth['default']==0 and (depth['min'],depth['max'])==(-1,1)
        for param,total in [(src,10),(dest,34)]:
            assert param['max']==total-1
            labels=[m.format_param(ids[param['name']],j) for j in range(total)]
            assert len(set(labels))==total and all(0<len(label)<24 for label in labels)
            field = param['name'].split()[1]
            assert menus.setdefault(field,labels)==labels
    # The old file's final Voice Sleep value must never become a depth.
    defaults = [params[i]['default'] for i in range(125)]
    for sleep in (0, 1):
        ok, migrated, notes = firmware_deserialize(firmware_params(meta), defaults+[sleep], True)
        assert ok and not notes and migrated == defaults + [sleep] + [0]*39 + [1,1.5] + [0]*24 + [1]
        old = [params[i]['default'] for i in range(165)] + [sleep]
        ok, migrated, notes = firmware_deserialize(firmware_params(meta),old,True)
        assert ok and not notes and migrated == old + [1.5] + [0]*24 + [1]
    for name in ('VxE1', 'VxE2', 'Rand'):
        assert sum(k.startswith(name+' > ') for k in ids) == 13
    for i, spec in params.items():
        for x in ('min', 'default', 'max'):
            assert m.format_param(i, spec[x]), (i, spec, x)
    from tables import NAMES
    for side in 'AB':
        table = ids[side+' Table']
        assert params[table]['max'] == len(NAMES)-1
        assert tuple(m.format_param(table, i) for i in range(len(NAMES))) == NAMES
        model, cut, slope = [ids[side+' '+n] for n in ('Filter', 'Cut', 'Slope')]
        for i, label in enumerate(('Ladder','Comb+','Comb-','Vowel','Phaser'), 5):
            m.set_param([], model, i)
            assert m.format_param(model, i) == label
            if i == 8:
                assert [m.format_param(cut, j/4) for j in range(5)] == list('UOAEI')
                assert m.format_param(cut, .375) == 'O>A 50%'
            else:
                assert m.format_param(cut, .375).endswith(' Hz')
            assert m.format_param(slope, 1) == ('24 dB','Dark','Dark','3 bands','4 notches')[i-5]
        m.set_param([], model, params[model]['default'])
    print(f'PASS packed editor: {len(params)} parameters, 9 sections, two slots, both filter menus')
    return {'header': {'type_id_play_tracker': 717}, 'menus': menus,
            'params': [dict(p, id=i) for i, p in sorted(params.items())],
            'macros': [dict(mac, index=i) for i, mac in meta['macros'].items()]}


def patch(m, schema, changes, growl=None, gesture=None, pressure=None, tone=None, *, scan=None, bite=None):
    params, ids = schema['params'], m.param_ids()
    macros = {mac['index']: mac for mac in schema['macros']}
    if gesture:
        changes = {**changes, **gesture.settings(params)}
        macros[6] = dict(index=6, name='Velocity', bipolar=False)
    # CE applies system macro 6 per voice, separately from the synth's
    # amplitude sensitivity. Save velocity routes in the patch, not the DSP.
    for index, routes in [(0, scan), (1, bite), (2, growl), (3, tone),
                          (6, gesture.velocity if gesture else None), (7, pressure)]:
        if not routes:
            continue
        mods = []
        for name, change in routes.items():
            p = params[ids[name]]
            start = changes.get(name, p['default'])
            assert not p['is_enum'] and p['min'] <= start + change <= p['max'], (name, start, change)
            amount = macro_amount(p, change, macros[index]['bipolar'])
            if macros[index]['bipolar']:
                # Like stock Scan, low starting frames reach the left rail early.
                if index != 0 or name not in ('A Scan', 'B Scan'):
                    assert p['min'] <= start - change <= p['max']
                assert abs(amount) <= 1
            assert 0 < abs(amount) <= 2
            mods.append((p['id'], struct.unpack('<f', struct.pack('<f', amount))[0]))
        macros[index] = dict(macros[index], modifiers=mods)
    data = encode_patch(build_patch(dict(schema, macros=list(macros.values())), '', changes))
    saved, tail = decode_patch(data)
    assert not tail and encode_patch(saved) == data and saved['instrumentTypeId'] == 717
    for i in range(8):
        if i == 6 and not gesture:
            continue
        src, dest = macros[i], saved['macros'][i]
        mods = dest['modifiers'][:dest['modifiersCount']]
        assert 0 < len(mods) <= 5 and src['bipolar'] == dest['bipolar']
        assert [(d['paramId'], d['amount']) for d in mods] == list(src['modifiers'])
    stored = [p['value'] for p in saved['params']]
    ok, values, notes = firmware_deserialize(firmware_params(m.metadata), stored, True)
    assert ok and not notes and values == stored and values[-1] == 1
    return data, values[:-1]


def load(m, voices, values):
    for v in voices:
        m.audio('voice_reset', [v])
    for i, x in enumerate(values):
        m.set_param(voices, i, x)


def macro(m, voices, index, amount):
    mac = m.metadata['macros'][index]
    for i, depth in mac['modifiers']:
        p = m.metadata['params'][i]
        delta = amount * depth * (p['max']-p['min']) / (2 if mac['bipolar'] else 1)
        m.notify_final(voices, i, min(p['max'], max(p['min'], m.patch_values[i]+delta)))


def macro_values(params, values, macros, positions, velocity, pressure, *, clamp=True):
    """Resolve a complete CE pose, including controls returning to their saved value."""
    assert len(positions) == 6
    final = {}
    for mac, amount in zip(macros, (*positions, velocity / 127, pressure), strict=True):
        assert (-1 if mac['bipolar'] else 0) <= amount <= 1
        for route in mac['modifiers'][:mac['modifiersCount']]:
            i = route['paramId']
            p = params[i]
            delta = amount * route['amount'] * (p['max'] - p['min']) / (2 if mac['bipolar'] else 1)
            final[i] = final.get(i, values[i]) + delta
    # Renders may interpolate unclamped endpoints. Never clip individual sends.
    if clamp:
        for i, value in final.items():
            final[i] = min(params[i]['max'], max(params[i]['min'], value))
    return final


def performance_values(params, values, macros, velocity, rift=0, pressure=0, *, scan=0, bite=0):
    return macro_values(params, values, macros, (scan, bite, rift, 0, 0, 0), velocity, pressure)


def perform(m, voice, values, macros, velocity, rift=0, pressure=0, *, scan=0, bite=0):
    final = performance_values(m.metadata['params'], values, macros, velocity, rift, pressure, scan=scan, bite=bite)
    for i, value in final.items():
        m.notify_final([voice], i, value)


def check_touch(m, voices, values, macros, key, name, gesture, *, check_rift, check_ride=False):
    # Simultaneous identical MIDI velocity, different macro 6. Bypass amplitude
    # as an explanation and prove changing one voice doesn't leak into another.
    def attack(amounts, controls=values, **knobs):
        load(m, voices, controls)
        for voice, amount in zip(voices, amounts):
            perform(m, voice, controls, macros, amount, **knobs)
            m.note_on(voice, key, 100)
        return [[s for _ in range(16) for s in m.render(v)[0]] for v in voices]
    a, b = attack([38, 38])
    c, d = attack([38, 120])
    assert a == c and max(abs(x-y) for x, y in zip(b, d)) > .0001, name
    if check_rift:
        _, extreme = attack([38, 120], rift=1)
        assert max(abs(x-y) for x,y in zip(d, extreme)) > .001, (name, 'M3')
    if check_ride:
        for knobs in [dict(scan=1), dict(bite=1), dict(scan=1, bite=1, rift=1)]:
            _, changed = attack([38, 120], **knobs)
            assert max(abs(x-y) for x,y in zip(d, changed)) > .001, (name, knobs)
    # Exercise actual ARM parameter handlers above the SDK's reflection
    # range. A correct label alone doesn't prove the voice sees the send.
    for route in gesture.expression:
        i = m.param_ids()[route]
        assert i >= 126 and values[i] != 0
        altered = values.copy()
        altered[i] = 0
        _, without = attack([38, 120], altered)
        assert max(abs(x-y) for x,y in zip(d, without)) > 1e-5, (name, route)
    for voice in voices:
        m.note_off(voice, key)


def measure(m, voices, values, key, macros):
    load(m, voices, values)
    lanes = [[] for _ in voices]
    costs = []
    for block in range(180):
        m.instructions = 0
        for lane, v in enumerate(voices):
            pitch = key + lane*5
            if block in (32, 64):
                m.note_off(v, pitch + (2 if block == 64 else 0))
            if block in (0, 32):
                velocity = 102 if block == 0 else 86
                perform(m, v, values, macros, velocity, .76 if block else 0)
                m.note_on(v, pitch + (2 if block else 0), velocity)
            if block == 16:
                perform(m, v, values, macros, 102, .76)
        if block == 40:
            perform(m, voices[0], values, macros, 86, .76, .65)
        if block == 48:
            for v in voices:
                m.midi(v, MIDI_PITCH_BEND, pitch_bend=3072)
        active = [m.is_active(v) for v in voices]
        if block < 64:
            assert all(active)
        if not any(active):
            break
        for i, v in enumerate(voices):
            if active[i]:
                l, r = m.render(v)
                assert all(isfinite(s) and abs(s) < 1 for s in l+r)
                lanes[i].extend(zip(l, r))
        costs.append(m.instructions)
    assert not any(active) and block > 65, (block, active)
    assert len({tuple(lane) for lane in lanes}) == len(voices)
    for lane in lanes:
        assert max(abs(l-r) for l,r in lane) > .001
        assert max(abs(l) for l,r in lane) > .01
        assert max(abs(l) for l,r in lane[64*128:]) > .00001 or values[m.param_ids()['Sustain']] == 0
    for v in voices:
        assert not any(m.render(v)[0])
    rms = sqrt(sum(l*l+r*r for l,r in lanes[0]) / (2*len(lanes[0])))
    return max(costs), costs.index(max(costs)), rms, tuple(lanes[0][:16*128])


def check_expression(m, voice, defaults):
    # Compare the exact same strike after reset, with one source changed at a time.
    def probe(index=None, velocity=99):
        load(m, [voice], defaults)
        m.note_on(voice, 41, velocity)
        for _ in range(4):
            m.render(voice)
        if index is not None:
            macro(m, [voice], index, .8)
        return [s for _ in range(6) for ch in m.render(voice) for s in ch]
    reference = probe()
    assert probe() == reference, 'probe must be repeatable'
    for index in (0, 1, 2, 3, 4, 5, 7):
        other = probe(index)
        assert max(abs(a-b) for a,b in zip(reference,other)) > .01, index
    quiet = probe(velocity=25)
    assert sum(s*s for s in quiet) < .5*sum(s*s for s in reference)
    print('PASS six macro sweeps, pressure mapping and velocity against matched resets')


def check_fault_line(m, voice, values, macros):
    # Let the strike decay first. Keep both scan LFOs running while moving M3.
    load(m, [voice], values)
    perform(m, voice, values, macros, 102)
    m.note_on(voice, 57, 102)
    for _ in range(120):
        m.render(voice)
    def periodicity(amount):
        perform(m, voice, values, macros, 102, rift=amount)
        for _ in range(8):
            m.render(voice)
        x = [s for _ in range(32) for s in m.render(voice)[0]]
        energy = sum(a*a for a in x[:3500])
        assert energy > 1
        def corr(lag):
            y = x[lag:lag+3500]
            return sum(a*b for a,b in zip(x,y)) / sqrt(energy*sum(b*b for b in y))
        return max(corr(lag) for lag in range(150,451))
    scores = [periodicity(amount) for amount in (0,1,0)]
    print('Fault Line ARM peak correlation, M3 0/100/0:', *(round(s,3) for s in scores), flush=True)
    assert scores[0] > .95 and scores[1] < .5 and scores[2] > .95
    m.note_off(voice, 57)


def check_slots(m, voice, defaults):
    for slot in (0, 1):
        m.mapped_slot = slot
        values = defaults.copy()
        ids = m.param_ids()
        values[ids['AB'[slot]+' Table']] = 10
        values[ids['Balance']] = slot
        values[ids['Motion']] = values[ids['Sub']] = 0
        values[ids['Cross']] = values[ids['Wet']] = values[ids['Feedback']] = 0
        def read(data):
            m.set_sample(data)
            load(m, [voice], values)
            m.note_on(voice, 41)
            return m.render(voice)
        empty = read(None)
        assert read(bytes(2048)) == empty  # a single frame is invalid
        assert read(bytes(4096)) != empty
        # A valid silent file must yield silence with no hidden layer leaking.
        assert not any(read(bytes(4096))[0])
        pattern = struct.pack('<2048h', *(32*(i%1024)-16384 for i in range(2048)))
        result = read(pattern)
        assert result != empty and any(result[0])
        m.set_sample(None)
        assert m.render(voice) != result
    print('PASS both ARM slot paths, fallback, replacement and removal')


def run(image, ce, collection=None):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    m = Rack(str(image), pre_alloc=4096)
    schema = editor(m, ce)
    m.set_tempo(getattr(collection, 'TEMPO', 120))
    voices = [m.create_voice(i) for i in range(4)]
    m.apply_defaults(voices)
    m.reset_stack_watermark()
    allocated = m.arena.alloc_calls, m.arena.free_calls
    files = {}
    seen = set()
    fault = None
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base, end=m.arena_base+ARENA_SIZE-1)
    m.uc.ctl_flush_tb()
    if collection:
        collection.validate()
        entries = collection.SOUNDS
    else:
        assert set(GESTURES) == {name for name, _, _ in PATCHES}
        from themes import Sound
        entries = [Sound('Reference', name, key, changes, GESTURES[name], GROWL.get(name))
                   for name, key, changes in PATCHES]
    for sound in entries:
        name, key, changes = sound.name, sound.key, sound.settings
        data, values = patch(m, schema, changes, sound.rift, sound.gesture, sound.pressure, sound.tone,
                             scan=sound.scan, bite=sound.bite)
        files['System/Synths/Patches/RIFT/'+name+'.patch'] = data
        macros = decode_patch(data)[0]['macros']
        check_touch(m, voices[:2], values, macros, key, name, sound.gesture, check_rift=bool(collection),
                    check_ride=bool(sound.scan or sound.bite))
        if name == '13 Fault Line':
            fault = values, macros
        peak, block, rms, prefix = measure(m, voices[:1], values, key, macros)
        assert .012 < rms < .17 and prefix not in seen, (name, rms)
        seen.add(prefix)
        print(f'{name}: RMS {rms:.4f}, single peak {peak:,} @ {block}', flush=True)
        if not changes or changes.get('Copies') == 1:
            for n in (3, 4):
                peak, block, _, _ = measure(m, voices[:n], values, key, macros)
                print(f'  {n} voices: {peak:,} @ {block}', flush=True)
    print(f'PASS {len(seen)} independent velocity timbre mappings at fixed amplitude')
    m.uc.hook_del(hook)
    m.count_instructions = False
    m.uc.ctl_flush_tb()
    defaults = patch(m, schema, {})[1]
    if not collection:
        assert fault is not None
        check_fault_line(m, voices[0], *fault)
    check_expression(m, voices[0], defaults)
    check_slots(m, voices[0], defaults)
    assert not m.violations and not m.forbidden_calls, (m.violations,m.forbidden_calls)
    assert allocated == (m.arena.alloc_calls, m.arena.free_calls)
    print(f'PASS packed ARM: {len(seen)} patches; stack {m.stack_high_water()} B, arena peak {m.arena.peak} B')
    for v in voices:
        m.destroy_voice(v)
    files['System/Synths/RIFT.psyn'] = image.read_bytes()
    if collection:
        files['README.md'] = collection.guide().encode()
        archive = image.with_name(collection.ARCHIVE)
    else:
        files['README.md'] = Path(__file__).with_name('README.md').read_bytes()
        archive = image.with_suffix('.zip')
    write_archives(archive.parent, {archive.name: files})
    print(f'PASS {archive} | engine SHA256 {sha256(image.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    collection = None
    if sys.argv[3:] == ['--themes']:
        import themes as collection
    elif sys.argv[3:] == ['--classics']:
        import classics as collection
    elif sys.argv[3:] == ['--dubstep']:
        import dubstep as collection
    elif sys.argv[3:] == ['--chamber']:
        import chamber as collection
    elif len(sys.argv) != 3:
        sys.exit('usage: bank.py IMAGE CE [--themes | --classics | --dubstep | --chamber]')
    run(Path(sys.argv[1]), Path(sys.argv[2]), collection)
