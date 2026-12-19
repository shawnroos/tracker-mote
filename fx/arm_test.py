"""Run the actual ZIP payload at a non-link address, like mtEffectModular.cpp."""
from array import array
from math import sin, sqrt, tau
from pathlib import Path
from struct import pack, unpack_from
import sys
import wave
from zipfile import ZipFile

from unicorn import (Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE,
                     UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC, arm_const as a)

from bank import ADDITIONS, CONTROLS, ORIGINALS, PRESETS
from build import OUT, ROOT

RATE = 44100
BASE, HEAP, STACK, API = 0x20210000, 0x30000000, 0x400000, 0x800000
EXTRA, END = API + 256, API + 512
LEFT, RIGHT, DEST_L, DEST_R, PTR = (0x1000000 + i * 65536 for i in range(5))
RW = UC_PROT_READ | UC_PROT_WRITE


def label(value):
    return value.split(b"\0")[0].decode()


class Plugin:
    def __init__(self, name, data):
        header = unpack_from("<4sHH32s16sB3x7I", data)
        assert header[:3] == (b"PTFX", 1, 18) and header[5] == 12
        assert label(header[3]) == "MOTE " + name
        self.scratch, offset, size, bss = header[6:10]
        self.entries = header[10:]
        assert 0 < self.scratch <= 384 * 1024 and self.scratch % 4096 == 0
        assert offset == 472 and len(data) == offset + size and size + bss <= 131072
        assert len(set(self.entries)) == 3 and all(0 <= addr < size for addr in self.entries)
        self.defaults = []
        code = data[offset:]
        for i, param in enumerate(CONTROLS[name]):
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
        expected = 0 if self.name == "Slicer" or values[3] == 0 else int(values[9] * RATE)
        assert self.tail == expected, (self.name, self.tail, expected)

    def render(self, values, source, block=8192, limit=None):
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
                    for addr in inputs:
                        self.u.mem_write(addr, source[start:start + count].tobytes())
                outputs = [DEST_L + shift, DEST_R + shift]
                self.u.mem_write(PTR, pack("<4I", *inputs, *outputs))
                assert self.call(2, PTR, PTR + 8, count, 2) == count
                for dest, addr in zip(result, outputs):
                    dest.frombytes(self.u.mem_read(addr, count * 2))
        return result


def patch(name, data):
    assert len(data) == 100
    magic, version, key, count, mask, *v = unpack_from("<4sH42sBB2x12f", data)
    assert (magic, version, label(key), count, mask) == (b"PTFP", 1, name + ".ptfx", 12, 0)
    return v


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
        p[:3] = [150, 24, 12]
        p[4:10] = [0, 0, 0, 0, 75, 0]
        l, _ = fx.render(p, tone(RATE))
        # Look for the transposed partial, not just some change in level.
        def component(hz):
            return abs(sum(x * sin(tau * i * hz / RATE) for i, x in enumerate(l)))
        assert component(466) > 3 * component(233)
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


def fingerprint(left, right, frames):
    # Ignore tail length and overall gain: neither makes a new treatment.
    take = left[:frames:64] + right[:frames:64]
    norm = sqrt(sum(x * x for x in take))
    assert norm, "silent selection"
    return [x / norm for x in take]


def audition(z):
    source = ROOT / "third_party/tracker-ce/sd-card/System/Synths/Samples/OXIDE/Morph_PluckToDrone.wav"
    with wave.open(str(source)) as f:
        assert f.getparams()[:3] == (1, 2, RATE)
        src = array("h", f.readframes(RATE * 2))
    demo = array("h")
    highlights = array("h")
    featured = {"Bass Bloom", "Fireflies", "Low Answer", "Clock Gremlins",
                "Cross Court", "Fifth Lantern", "Vocal Plate", "Orbiting Ice"}
    for name in CONTROLS:
        assert len(ADDITIONS[name]) == 12 and len(PRESETS[name]) == 16
        assert len({s.casefold() for s in PRESETS[name]}) == 16
        fx = Plugin(name, z.read(f"System/Effects/MOTE/{name}.ptfx"))
        check_seed(fx)
        check_dsp(fx)
        takes = {"dry": fingerprint(src, src, len(src))}
        closest = (float("inf"), "", "")
        for title, params in PRESETS[name].items():
            p = patch(name, z.read(f"System/Effects/Presets/MOTE {name}/{title}.ptp"))
            assert p == list(params)
            l, r = fx.render(p, src)
            assert len(l) == len(r) == len(src) + fx.tail
            if fx.tail:
                assert l[-1] == r[-1] == 0, (title, "abrupt tail")
            peak = max(max(map(abs, l)), max(map(abs, r)))
            assert 80 < peak < 32767 and l[:len(src)] != src and r[:len(src)] != src, (title, peak)
            take = fingerprint(l, r, len(src))
            for other, ref in takes.items():
                distance = sqrt(sum((a - b) ** 2 for a, b in zip(take, ref)))
                closest = min(closest, (distance, title, other))
            takes[title] = take
            print(f"OK {title}: peak {peak}")
            if title in ORIGINALS[name] and p[10]:
                excerpt(demo, l, r)
            if title in featured:
                excerpt(highlights, l, r)
        print(name, "closest level-matched difference:", closest)
        assert closest[0] > .08, closest
    assert len(highlights) == 22 * RATE * 2
    write_demo("Seeded.wav", demo)
    write_demo("New-Presets.wav", highlights)


if __name__ == "__main__":
    if not __debug__ or sys.byteorder != 'little':
        raise RuntimeError('Run without -O on a little-endian host')
    with ZipFile(sys.argv[1]) as z:
        assert len(z.namelist()) == 70 and z.testzip() is None
        audition(z)
