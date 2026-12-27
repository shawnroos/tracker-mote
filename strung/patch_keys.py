"""Stable STRUNG authoring keys, in serialized parameter order.

LCD row labels are page-local and may repeat. Never use them as patch keys.
"""

PATCH_KEYS = (
    'Instrument', 'Pluck position', 'Hardness', 'Pick noise', 'Finger press', 'Start bend',
    'Settle', 'Sawari', 'Other strings', 'Detune', 'Body', 'Decay', 'Release', 'Volume',
    'Stroke', 'Yuri', 'Touch', 'String size', 'Body size', 'String/body', 'Body decay',
    'Choir decay', 'Humanize', 'Room', 'Source', 'Destination', 'Mod depth', 'Mod rate',
    'Vibration', 'Beat rate', 'Damping', 'Mute point', 'Amp mode', 'Tail', 'Brightness',
    'Env 1 Wave', 'Env 1 Loop', 'Env 1 Attack', 'Env 1 Decay', 'Env 1 Sustain',
    'Env 1 Release', 'Env 2 Wave', 'Env 2 Loop', 'Env 2 Attack', 'Env 2 Decay',
    'Env 2 Sustain', 'Env 2 Release', 'LFO 1 Wave', 'LFO 1 Rate', 'LFO 1 Speed',
    'LFO 1 Polarity', 'LFO 1 Retrig', 'LFO 1 Warp X', 'LFO 1 Warp Y', 'LFO 2 Wave',
    'LFO 2 Rate', 'LFO 2 Speed', 'LFO 2 Polarity', 'LFO 2 Retrig', 'LFO 2 Warp X',
    'LFO 2 Warp Y',
    *(f'{source} > {target}'
      for target in ('Sawari', 'Press', 'Decay', 'Yuri', 'Level',
                     'Vibration', 'Damping', 'Beat rate', 'Mute point', 'Brightness',
                     'Trigger', 'Tail', 'Position', 'Hardness', 'String size',
                     'Pick noise')
      for source in ('Env 1', 'Env 2', 'LFO 1', 'LFO 2')),
)
PATCH_IDS = {key: i for i, key in enumerate(PATCH_KEYS)}
assert len(PATCH_IDS) == len(PATCH_KEYS) == 125
