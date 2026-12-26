"""Run the actual ZIP payload at a non-link address, like mtEffectModular.cpp."""
from array import array
from math import cos, hypot, sin, tau
from struct import pack, unpack_from
import sys
import wave
from zipfile import ZipFile

from unicorn import (Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE,
                     UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC, arm_const as a)

from bank import ADDITIONS, CONTROLS, ORIGINALS, PRESETS
from factory import ORIGINAL_HASH, UPDATE_HASH, audition, check_layout, check_payloads
from build import OUT, ROOT

RATE = 44100
BASE, HEAP, STACK, API = 0x20210000, 0x30000000, 0x400000, 0x800000
EXTRA, END = API + 256, API + 512
LEFT, RIGHT, DEST_L, DEST_R, PTR = (0x1000000 + i * 65536 for i in range(5))
RW = UC_PROT_READ | UC_PROT_WRITE


def label(value):
    return value.split(b"\0")[0].decode()


class Plugin:
    def __init__(self, name, data, controls=None, *, brand="MOTE"):
        if controls is None:
            controls = CONTROLS[name]
        self.tail_slot = next((i for i, p in enumerate(controls) if p.label == "Tail"), None)
        header = unpack_from("<4sHH32s16sB3x7I", data)
        assert header[:3] == (b"PTFX", 1, 18) and header[5] == 12
        assert label(header[3]) == (f"{brand} {name}" if brand else name)
        assert label(header[4]) == brand
        self.scratch, offset, size, bss = header[6:10]
        self.entries = header[10:]
        assert 0 < self.scratch <= 384 * 1024 and self.scratch % 4096 == 0
        assert offset == 472 and len(data) == offset + size and size + bss <= 131072
        assert len(set(self.entries)) == 3 and all(0 <= addr < size for addr in self.entries)
        self.defaults = []
        code = data[offset:]
        for i, param in enumerate(controls):
            key, lo, hi, v, step, unit, kind = unpack_from("<8s4f6scx", data, 88 + 32 * i)
            assert (label(key), lo, hi, v, step) == (param.label, param.low, param.high, param.default, 1)
            if param.choices:
                pos, count = unpack_from("<HB", unit)
                items = code[pos:].split(b"\0")
                assert kind == b"l" and len(items) > count
                assert tuple(x.decode() for x in items[:count]) == param.choices
            else:
                assert kind == b"d" and label(unit) == param.unit
            self.defaults.append(v)
        self.name = name
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u.ctl_set_cpu_model(a.UC_CPU_ARM_CORTEX_M7)
        u.reg_write(a.UC_ARM_REG_C1_C0_2, 15 << 20)
        u.mem_map(BASE, (size + bss + 4095) & ~4095)
        u.mem_write(BASE, code)
        u.mem_map(HEAP, self.scratch, RW)
        u.mem_map(STACK, 8192, RW)
        u.mem_map(API, 4096, UC_PROT_READ | UC_PROT_EXEC)
        u.mem_write(API, pack("<I60xI", RATE, EXTRA | 1))
        u.mem_write(EXTRA, b"\x70\x47")  # BX LR
        u.hook_add(UC_HOOK_CODE, self.extra, begin=EXTRA, end=EXTRA)
        for addr in (LEFT, RIGHT, DEST_L, DEST_R):
            u.mem_map(addr, 16384, UC_PROT_READ if addr in (LEFT, RIGHT) else RW)
        u.mem_map(PTR, 4096, UC_PROT_READ)

    def extra(self, u, *_):
        assert u.reg_read(a.UC_ARM_REG_R0) == 0
        self.tail = u.reg_read(a.UC_ARM_REG_R1)

    def call(self, index, *args):
        u = self.u
        u.reg_write(a.UC_ARM_REG_SP, STACK + 8192)
        u.reg_write(a.UC_ARM_REG_LR, END | 1)
        for i, value in enumerate(args):
            u.reg_write(a.UC_ARM_REG_R0 + i, value)
        u.emu_start((BASE + self.entries[index]) | 1, END, timeout=4000000)
        assert u.reg_read(a.UC_ARM_REG_PC) == END and u.reg_read(a.UC_ARM_REG_SP) == STACK + 8192
        return u.reg_read(a.UC_ARM_REG_R0)

    def reset(self, values):
        self.u.mem_write(HEAP, bytes(self.scratch))
        self.tail = None
        self.call(0, HEAP, self.scratch, API)
        for i, val in enumerate(values):
            self.u.reg_write(a.UC_ARM_REG_S0, unpack_from("<I", pack("<f", val))[0])
            self.call(1, i)
        expected = 0 if self.tail_slot is None or values[3] == 0 else int(values[self.tail_slot] * RATE)
        assert self.tail == expected, (self.name, self.tail, expected)

    def render(self, values, source, block=8192, limit=None, right=None):
        channels = (source, source if right is None else right)
        assert len(channels[0]) == len(channels[1])
        self.reset(values)
        result = [array("h"), array("h")]
        for body, length in [(True, len(source)), (False, self.tail)]:
            if limit is not None:
                length = min(length, max(0, limit - len(result[0])))
            for start in range(0, length, block):
                count = min(length - start, block)
                # Right-align each chunk with an unmapped page after it.
                shift = 16384 - count * 2
                inputs = [0, 0]
                if body:
                    inputs = [LEFT + shift, RIGHT + shift]
                    for addr, channel in zip(inputs, channels):
                        self.u.mem_write(addr, channel[start:start + count].tobytes())
                outputs = [DEST_L + shift, DEST_R + shift]
                self.u.mem_write(PTR, pack("<4I", *inputs, *outputs))
                assert self.call(2, PTR, PTR + 8, count, 2) == count
                for dest, addr in zip(result, outputs):
                    dest.frombytes(self.u.mem_read(addr, count * 2))
        return result


def tone(n):
    return array("h", (int(12000 * sin(tau * 233 * i / RATE) * (1 - i / n)) for i in range(n)))


def check_seed(fx):
    src = tone(23041)
    p = fx.defaults[:]
    if fx.name != "Slicer":
        p[9] = 1
    p[10:] = [317, 71]
    a = fx.render(p, src)
    assert a == fx.render(p, src, block=3011), "Preview / Apply diverged"
    p[10] = 318
    b = fx.render(p, src)
    changed = sum(x != y for x, y in zip(a[0], b[0]))
    assert changed > 500, (fx.name, "seed ineffective", changed)
    p[11] = 0
    dry_seed = fx.render(p, src)
    p[10:] = [0, 71]
    assert dry_seed == fx.render(p, src), "Vary 0 must disable the seed"
    p[3] = 0
    assert fx.render(p, src) == [src, src] and fx.tail == 0
    hit = array("h", [-32768])
    assert fx.render(p, hit) == [hit, hit]
    p[3] = 100
    silent = fx.render(p, array("h", [0]) * 8193, limit=10000)
    assert not any(silent[0]) and not any(silent[1]), "history leaked between selections"
    print(f"OK {fx.name}: deterministic Preview/Apply, {changed} frames changed by seed, manual recall, bypass")


def check_stereo(fx):
    # A duplicated mono source can't catch an effect reading the wrong channel.
    src = tone(RATE // 2)
    zero = array("h", [0]) * len(src)
    p = fx.defaults[:]
    p[3] = 100
    if fx.name == "Delay":
        p[0], p[4], p[8] = 80, 0, 100  # no cross-feed, original width
    if fx.name != "Slicer":
        p[9] = 0
    left, right = fx.render(p, zero, right=src)
    assert max(map(abs, right)) > 100, f"{fx.name}: right input lost"
    if fx.name == "Space":
        # The tank sums both inputs before decorrelating its stereo return.
        swapped = fx.render(p, src, right=zero)
        assert left != right
        # The wet mix subtracts the input in float before PCM conversion.
        assert all(abs(x - y) <= 1 for a, b in zip((left, right), swapped) for x, y in zip(a, b))
    else:
        assert not any(left), f"{fx.name}: unexpected right-to-left bleed"
        left, right = fx.render(p, src, right=zero)
        assert max(map(abs, left)) > 100 and not any(right), fx.name
    print("OK", fx.name, "asymmetric stereo")


def check_dsp(fx):
    p = fx.defaults[:]
    p[3] = 100
    if fx.name == "Delay":
        p[:3] = [250, 50, 100]
        p[4:10] = [100, 0, 0, 0, 100, 1]
        l, r = fx.render(p, array("h", [16000]))
        assert next(i for i, v in enumerate(l) if v) == 11025
        assert next(i for i, v in enumerate(r) if v) == 22050
    if fx.name == "Slicer":
        p[:3] = [120, 0, 0]
        p[4:10] = [1, 100, 0, 0, 100, 1]
        src = array("h", [0]) * 22050
        src[200] = 15324
        l, _ = fx.render(p, src)
        assert l[11225] == 15324 and len(l) == 22050
    if fx.name == "Granular":
        for pitch, reverse in [(0, 100), (12, 0)]:
            short = [120, 10, pitch, 100, 0, 0, reverse, 0, 65, 0, 0, 0]
            attack = fx.render(short, tone(2000))[0]
            assert max(map(abs, attack)) > 100, "short grain erased the selection"
            hit = array("h", [15000])
            assert fx.render(short, hit) == [hit, hit]
        p[:3] = [150, 24, 12]
        p[4:10] = [0, 0, 0, 0, 75, 0]
        for tail in (0, 1):
            p[9] = tail
            l, _ = fx.render(p, tone(RATE), limit=RATE)
            # With no tail the initial fade preserves the attack. Check the
            # rest for an octave; with a tail check the entire original note.
            body = l if tail else l[round(p[0] * RATE / 1000):]
            def component(hz):
                return hypot(*(sum(x * wave_fn(tau * i * hz / RATE) for i, x in enumerate(body))
                               for wave_fn in (sin, cos)))
            assert component(466) > 3 * component(233), ("octave", tail)
        p[2], p[9] = 0, 2
        cloud, _ = fx.render(p, tone(2205))
        assert max(map(abs, cloud[RATE:])) > 100 and cloud[-1] == 0
    if fx.name == "Space":
        p[0] = 35
        p[4:6] = [50, 0]
        p[8:10] = [1, 3]
        src = tone(2205)
        frozen = fx.render(p, src)[0]
        p[8] = 0
        thawed = fx.render(p, src)[0]
        hold = max(map(abs, frozen[-12000:]))
        assert hold > 50 and hold > 5 * max(map(abs, thawed[-12000:]))
        assert frozen[-1] == 0
    print("OK", fx.name, "signal probe")


def excerpt(demo, left, right):
    n = min(len(left), RATE * 3)
    for i in range(n):
        fade = min(1, i / 128, (n - 1 - i) / 2205)
        demo.extend((int(left[i] * fade), int(right[i] * fade)))


def write_demo(filename, demo):
    with wave.open(str(OUT / filename), "wb") as f:
        f.setparams((2, 2, RATE, 0, "NONE", "NONE"))
        f.writeframes(demo.tobytes())


DEMOS = {
    "Seeded.wav": ("Broken Radio", "Loose Bolts", "Sunken Fifths", "Ghost Track"),
    "New-Presets.wav": ("Bass Bloom", "Fireflies", "Low Answer", "Clock Gremlins",
                        "Cross Court", "Fifth Lantern", "Vocal Plate", "Orbiting Ice"),
}


def check_archive(z):
    check_layout()
    check_payloads(z, ORIGINALS, ORIGINAL_HASH)
    check_payloads(z, ADDITIONS, UPDATE_HASH)
    source = ROOT / "third_party/tracker-ce/sd-card/System/Synths/Samples/OXIDE/Morph_PluckToDrone.wav"
    with wave.open(str(source)) as f:
        assert f.getparams()[:3] == (1, 2, RATE)
        src = array("h", f.readframes(RATE * 2))
    clips = {title: array("h") for titles in DEMOS.values() for title in titles}
    for name in CONTROLS:
        fx = Plugin(name, z.read(f"System/Effects/MOTE/{name}.ptfx"))
        check_seed(fx)
        check_dsp(fx)
        check_stereo(fx)
        for title, left, right in audition(z, fx, src):
            if title in clips:
                excerpt(clips[title], left, right)
    for filename, titles in DEMOS.items():
        demo = array("h")
        for title in titles:
            assert clips[title], f"missing demo sound {title}"
            demo.extend(clips[title])
        write_demo(filename, demo)


if __name__ == "__main__":
    if not __debug__ or sys.byteorder != 'little':
        raise RuntimeError('Run without -O on a little-endian host')
    with ZipFile(sys.argv[1]) as z:
        expected = {"LICENSE", "MOTE FX.md"}
        for name, bank in PRESETS.items():
            expected.add(f"System/Effects/MOTE/{name}.ptfx")
            expected.update(f"System/Effects/Presets/MOTE {name}/{t}.ptp" for t in bank)
        assert sorted(z.namelist()) == sorted(expected) and z.testzip() is None
        check_archive(z)
