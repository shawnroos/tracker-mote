"""Build the ID 78 reference bank used by SKAN. Never rewrite a user's patches."""
from pathlib import Path
import patch_codec as codec
import space_sounds
from skan_params import SPACE_PATCH_COUNT
from make_patches import build_patch
from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine

# Mix, decay, tone, shimmer. Zero mix on tight rhythmic sounds is intentional.
SPACES = {
    'Sub Cathedral': (.31, .90, .53, .38), 'Brass Horizon': (.19, .70, .56, .16),
    'Analog Tide': (.23, .81, .55, .29), 'Choir Vault': (.38, .93, .66, .65),
    'Slow Bloom': (.32, .96, .60, .52), 'Triangle Keys': (.14, .54, .63, .18),
    'Pluck To Drone': (.20, .73, .52, .34), 'Metal Filings': (.11, .51, .48, .19),
    'Rising Glass': (.36, .90, .70, .76), 'Saw Pluck': (.09, .46, .45, .08),
    'Pluck Bloom': (.27, .79, .62, .48), 'Sine Bell': (.33, .87, .75, .68),
    'Metal Weather': (.24, .84, .47, .39), 'Dust Swarm': (.16, .67, .58, .32),
    'Frozen Drone': (.42, .97, .64, .63), 'Glass Rain': (.28, .84, .74, .66),
    'Reverse Haze': (.29, .86, .54, .41), 'Scatter Cloud': (.17, .69, .52, .35),
    'Tide Drift': (.25, .83, .60, .26), 'Vox Stretch': (.30, .82, .61, .54),
    'Sparse Stars': (.40, .94, .73, .81), 'Broken Tape': (.09, .5, .34, .04),
}
# Env 1 B follows the amplitude contour. Env 2 A/B share one original
# modulation contour. Select targets by musical role, not by array order.
# Each entry is (original envelope number, original destination number).
CONTOURS = {
    'Brass Horizon': ((1, 3), (1, 2), (1, 5)),
    'Triangle Keys': ((1, 2), (1, 3), (1, 5)),
    'Slow Bloom': ((2, 1), (1, 2), (1, 5)),
    'Pluck Bloom': ((2, 1), (1, 4), (1, 5)),
    'Pluck To Drone': ((2, 3), (1, 1), (2, 5)),
    'Rising Glass': ((2, 3), (1, 4), (1, 5)),
    'Saw Pluck': ((1, 3), (2, 4), (1, 5)),
}
# Second LFO sends: small amounts of motion around the original base sound.
SECOND = {'Analog Tide': (1, 13, -.07), 'Choir Vault': (1, 12, .18),
          'Dust Swarm': (1, 7, .13), 'Metal Weather': (1, 13, -.09),
          'Sub Cathedral': (1, 6, .06), 'Slow Bloom': (1, 12, .16)}


def revoice(name, patch, old, new):
    row = firmware_params(new)
    ok, values, notes = firmware_deserialize(firmware_params(old),
        [p['value'] for p in patch['params']], patch['instrumentTypeId'] == 77)
    if not ok or notes or patch['instrumentTypeId'] != 77:
        raise ValueError((name, notes))
    out = [p['default'] for p in row]
    mapping = {i: i for i in (*range(15), 19, 20, 21)}
    mapping.update({15 + i: 38 + i for i in range(4)})
    for base, dest in [(22, 22), (28, 30)]:
        mapping.update({base + i: dest + i for i in range(6)})
    if name in SECOND:
        lfo, target, depth = SECOND[name]
        offset = 28 + 8 * (lfo - 1)
        out[offset:offset+2] = target, depth
    # Legacy envelope: ADSR occupies four rows; five depth knobs follow it.
    active = [(env, t) for env in (1, 2) for t in range(1, 6)
              if values[37 + 9 * (env - 1) + t]]
    chosen = CONTOURS.get(name, active)
    if len(chosen) > 3 or any(route not in active for route in chosen):
        raise ValueError((name, chosen, active))
    sends = [44, 50, 52] if len(chosen) == 3 else [50, 52]
    for (env, target), slot in zip(chosen, sends):
        out[slot] = target
        mapping[37 + 9 * (env - 1) + target] = slot + 1
    if chosen:
        main = chosen[-2 if len(chosen) == 3 else 0][0]
        for env in set(e for e, _ in chosen):
            for i in range(4):
                mapping[34 + 9 * (env - 1) + i] = (46 if env == main else 38) + i
    for src, dest in mapping.items():
        if src >= 34 and 38 <= dest <= 41:
            continue  # Redirect old secondary time macros without replacing amp ADSR.
        out[dest] = values[src]
    if name in SPACES:
        out[15], out[16], out[17], out[54] = SPACES[name]
    if name == 'Sine Bell':
        out[21], out[15], out[39] = 1.95, .22, 3.1
    if name == 'Triangle Keys':
        out[21] = 1.56
    if name == 'Pluck To Drone':
        out[21] = .95
    if name == 'Sparse Stars':
        out[21], out[15], out[2] = 1.45, .29, 5.
    out[-1] = values[-1]
    for macro in patch['macros']:
        for mod in macro['modifiers'][:macro['modifiersCount']]:
            mod['paramId'] = mapping[mod['paramId']]
        if macro['name'] == 'Shimmer':
            macro['modifiersCount'] = 2
            for mod, pid, amount in zip(macro['modifiers'], [54, 15], [.75, .30]):
                mod.update(paramId=pid, amount=amount)
    patch['instrumentTypeId'] = 78
    sample = patch['samples'][0]
    sample['filePath'] = sample['filePath'].replace('MOTE/', 'MOTE3/')
    patch['params'] = [dict(codec.new_message('Param'), value=v) for v in out]
    return patch


def build(build_dir):
    root = Path(build_dir)
    old, new = (Machine(str(root / (code + '.psyn'))).create_metadata()
                for code in ('MOTE', 'MOTE3'))
    target = root / 'space-patches'
    target.mkdir(exist_ok=True)
    names = set()
    for path in sorted((root / 'patches').glob('*.patch')):
        patch, tail = codec.decode_patch(path.read_bytes())
        result = revoice(path.stem, patch, old, new)
        (target / path.name).write_bytes(codec.encode_patch(result, tail))
        names.add(path.stem)
    if len(names) != 28 or not (SPACES.keys() | CONTOURS.keys() | SECOND.keys()) <= names:
        raise ValueError('Unexpected source bank')
    meta = {'header': {'type_id_play_tracker': 78},
            'params': [dict(p, id=i) for i, p in new['params'].items()]}
    for preset in space_sounds.PRESETS:
        name = preset['name']
        if name in names or len(name) > 31:
            raise ValueError(name)
        patch = build_patch(meta, preset['sample'], preset['params'], preset['macros'], preset['sleep'])
        (target / (name + '.patch')).write_bytes(codec.encode_patch(patch))
        names.add(name)
    if len(names) != SPACE_PATCH_COUNT or {p.stem for p in target.glob('*.patch')} != names:
        raise ValueError('Unexpected extra files in space-patches')
    print(f'ok {len(names)} Mote 3 patches including {len(space_sounds.ADDITIONS)} new sounds')


if __name__ == '__main__':
    import sys
    build(sys.argv[1])
