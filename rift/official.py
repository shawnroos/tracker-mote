"""Build the numbered RIFT bank against an existing Mono HQ image."""
from pathlib import Path
import sys

from archives import write_archives
import bank
import movement
import performance


# Stable release order. A later vote must not renumber a saved patch or song.
PICKS = (
    '04 Wrong Mouth', '18 Half Rate', '26 Rip Tide',
    '29 Loose Pins', '30 Overload', '33 Dictation',
)
ENGINE = 'System/Synths/RIFT.psyn'
FULL = 'RIFT-07-64.zip'
PATCHES = 'RIFT-07-64-Patches.zip'
ADDITIONS = 'RIFT-07-59-64.zip'


def promoted_name(number, reference):
    return f'{number:02d} {reference[3:]}'


def guide():
    lines = [
        '# RIFT 0.7 · Mono HQ · 64 presets', '',
        'Back up the existing RIFT engine and patches. Copy System to the card root.',
        'Keep one RIFT.psyn. If 01–58 and Mono HQ 0.7 are already installed, only copy 59–64.',
        'Older reference files use different numbers. The six selections here do not replace those files.', '',
        performance.guide(), '## 55–58 · Routes', '',
        'Sequence M3 with Tracker step FX. Try 0, 10, 25, 80, 100, 40, 5, 0% on eighth notes.', '',
    ]
    for study in movement.STUDIES:
        lines.append(f'- {study.name}: {study.description}')
    lines += ['', '## 59–64 · Reference favourites', '',
              'These keep the original Scan, Bite, Rift, Tone, Motion and Skew macros.',
              'Velocity and pressure remain active. The eight assignable slots are free.', '']
    for number, ref in enumerate(PICKS, 59):
        lines.append(f'- {promoted_name(number, ref)} (R{ref[:2]}): {bank.GESTURES[ref].description}')
    return '\n'.join(lines)+'\n'


def build(image, ce):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    m = bank.Rack(str(image), pre_alloc=4096)
    schema = bank.editor(m, ce, voices=(1, 1))
    files = performance.patches(m, schema)
    for study in movement.STUDIES:
        files[performance.FOLDER+study.name+'.patch'] = movement.encode(m, schema, study)[0]

    # Use the same gestures as the reference bank, not the Performance remaps.
    settings = {name: params for name, _, params in bank.PATCHES}
    additions = {}
    for number, ref in enumerate(PICKS, 59):
        name = promoted_name(number, ref)
        additions[performance.FOLDER+name+'.patch'] = bank.patch(
            m, schema, settings[ref], bank.GROWL.get(ref), bank.GESTURES[ref])[0]
    files.update(additions)
    assert [Path(f).name[:3] for f in files] == [f'{n:02d} ' for n in range(1, 65)]
    assert len(set(files.values())) == 64
    write_archives(image.parent, {
        ADDITIONS: additions,
        PATCHES: files,
        FULL: {ENGINE: image.read_bytes(), **files, 'README.md': guide().encode()},
    })
    return m, schema


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
