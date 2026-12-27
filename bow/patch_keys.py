"""Stable BOW authoring keys, in serialized parameter order.

LCD row labels are page-local and may repeat. Never use them as patch keys.
"""

PATCH_KEYS = (
    'Pressure', 'Speed', 'Position', 'Rosin', 'Attack', 'Release', 'Vibrato', 'Vib Rate',
    'Size', 'Body', 'Damping', 'Volume', 'Instrument', 'String', 'Bowing', 'Sympathy',
    'Width', 'Chorus', 'Tape', 'Tremolo', 'Variation', 'Division', 'Pump', 'Comp', 'Wear',
    'Rotor', 'LFO 1 Retrig', 'LFO 1 Wave', 'LFO 1 Rate', 'LFO 1 Hz', 'LFO 1 Polarity',
    'LFO 2 Retrig', 'LFO 2 Wave', 'LFO 2 Rate', 'LFO 2 Hz', 'LFO 2 Polarity', 'Env 1 Wave',
    'Env 1 Loop', 'Env 1 Attack', 'Env 1 Decay', 'Env 1 Sustain', 'Env 1 Release',
    'Env 1 Duration', 'Env 1 Rate', 'Env 2 Wave', 'Env 2 Loop', 'Env 2 Attack',
    'Env 2 Decay', 'Env 2 Sustain', 'Env 2 Release', 'Env 2 Duration', 'Env 2 Rate', 'Pitch',
    'Stiffness', 'Flex', 'Tilt', 'Finger', 'Point',
    *(f'{source} > {target}'
      for target in ('Pressure', 'Speed', 'Position', 'Rosin', 'Vibrato',
                     'Vib Rate', 'Size', 'Body', 'Damping', 'Volume',
                     'Sympathy', 'Pitch', 'Stiffness', 'Flex', 'Tilt',
                     'Finger', 'Point')
      for source in ('Env 1', 'Env 2', 'LFO 1', 'LFO 2')),
)
PATCH_IDS = {key: i for i, key in enumerate(PATCH_KEYS)}
assert len(PATCH_IDS) == len(PATCH_KEYS) == 126
