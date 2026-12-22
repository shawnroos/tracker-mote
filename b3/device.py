"""Drive the packaged ARM plugin, summing the two internal buses as CE does."""
import math

from emu.abi import BLOCK_SIZE
from emu.machine import Machine

ZERO = (0.,) * BLOCK_SIZE


class Device(Machine):
    def __init__(self, image):
        super().__init__(str(image))
        self.stores = {}
        self.require_post()
        self.create_metadata()

    def require_post(self):
        if not self.api.get('voice_render_post_process'):
            raise ValueError("B3K requires post processing; raw buses are not stereo audio")

    def _get_param(self, r):
        if r[0] not in self.stores:
            return super()._get_param(r)
        saved = self.patch_values
        try:
            self.patch_values = self.stores[r[0]]
            return super()._get_param(r)
        finally:
            self.patch_values = saved


class Part:
    def __init__(self, device, handle=None, *, lanes=4):
        self.m = device
        self.handle = handle or device.host_alloc(64)
        self.values = device.stores[self.handle] = {}
        self.voices = []
        for index in range(lanes):
            voice = device.plugin('create_voice', [index])
            if not voice:
                raise RuntimeError('voice allocation failed')
            self.voices.append(voice)
            device.plugin('voice_set_patch', [voice, self.handle])
        for i, spec in device.metadata['params'].items():
            self.set(i, spec['default'])
        self.notes = {}

    def set(self, i, value):
        self.values[i] = value
        self.m.notify_final(self.voices, i, value)

    def load(self, patch):
        if patch['instrumentTypeId'] != self.m.header.type_id_play_tracker:
            raise ValueError('wrong patch type')
        n = self.m.metadata['param_count']
        if len(patch['params']) != n+1:
            raise ValueError('wrong patch length')
        self.reset()
        self.patch = patch
        for i in range(n):
            self.set(i, patch['params'][i]['value'])

    def macro(self, index, amount):
        # Reproduce CE's additive modifiers from saved base values, not
        # the previous modulation. Amount is normalized to -1..1 or 0..1.
        macro = self.patch['macros'][index]
        scale = amount * (.5 if macro['bipolar'] else 1.)
        for mod in macro['modifiers'][:macro['modifiersCount']]:
            i = mod['paramId']
            spec = self.m.metadata['params'][i]
            value = self.patch['params'][i]['value'] + scale * mod['amount'] * (spec['max'] - spec['min'])
            self.set(i, max(spec['min'], min(spec['max'], value)))

    def bars(self, registration):
        if len(registration) != 9 or set(registration) - set('012345678'):
            raise ValueError(registration)
        for i, value in enumerate(registration):
            self.set(i, int(value))

    def reset(self):
        for v in self.voices:
            self.m.audio('voice_reset', [v])
        self.notes.clear()

    def play(self, notes, velocity=100):
        # Keep common tones down. Rotate released slots; never steal a held
        # note in the listening examples. Native allocator tested in part.cpp.
        for note in list(self.notes):
            if note not in notes:
                self.m.note_off(self.notes.pop(note), note)
        for note in notes:
            if note not in self.notes:
                free = [v for v in self.voices if v not in self.notes.values()]
                v = next((v for v in free if not self.m.is_active(v)), free[0])
                self.notes[note] = v
                self.m.note_on(v, note, velocity)

    def dry(self):
        for i in (16, 17, 18):
            self.set(i, 0)

    def render(self):
        a, b = self.stereo()
        if a != b:
            raise ValueError('expected mono direct output')
        return a

    def stereo(self):
        left = right = ZERO
        for v in self.voices:
            if self.m.is_active(v):
                a, b = self.m.render(v)
                left = [x + y for x, y in zip(left, a)]
                right = [x + y for x, y in zip(right, b)]
        a, b = self.m.post_process(self.voices[0], left, right)
        if not all(math.isfinite(x) and abs(x) < 1 for ch in (a,b) for x in ch):
            raise ValueError('invalid stereo output')
        return a, b

    def close(self):
        for v in reversed(self.voices):
            self.m.destroy_voice(v)
        del self.m.stores[self.handle]
