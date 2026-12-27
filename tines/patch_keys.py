"""Stable TINES authoring keys, in serialized parameter order.

LCD row labels are page-local and may repeat. Never use them as patch keys.
"""

PATCH_KEYS = (
    'Hardness', 'Dynamics', 'Key knock', 'Bell', 'Tone bar', 'Beat', 'Decay', 'Release',
    'Proximity', 'Offset', 'Drive', 'Treble', 'Tremolo', 'Speed', 'Stereo', 'Volume',
    'Damper grip', 'Key return', 'Suitcase', 'Preamp', 'Chop', 'Lamp grit', 'Chorus', 'Rate',
    'Depth', 'Delay', 'Dirt', 'Tape drive', 'Wear', 'Squeeze', 'Attack', 'Recovery', 'Human',
    'Env > tone', 'Env decay', 'LFO rate', 'LFO > pitch', 'LFO > tone', 'Tines',
    'Env 1 Shape', 'Env 1 Loop', 'Env 1 Attack', 'Env 1 Decay', 'Env 1 Sustain',
    'Env 1 Release', 'Env 2 Shape', 'Env 2 Loop', 'Env 2 Attack', 'Env 2 Decay',
    'Env 2 Sustain', 'Env 2 Release', 'LFO 1 Wave', 'LFO 1 Rate', 'LFO 1 Sync',
    'LFO 1 Polarity', 'LFO 1 Retrig', 'LFO 2 Wave', 'LFO 2 Rate', 'LFO 2 Sync',
    'LFO 2 Polarity', 'LFO 2 Retrig', 'Pitch range',
    *(f'{source} > {target}'
      for target in ('Tines', 'Bell', 'Decay', 'Proximity', 'Offset',
                     'Drive', 'Treble', 'Pitch', 'Level')
      for source in ('Env 1', 'Env 2', 'LFO 1', 'LFO 2')),
)
PATCH_IDS = {key: i for i, key in enumerate(PATCH_KEYS)}
assert len(PATCH_IDS) == len(PATCH_KEYS) == 98
