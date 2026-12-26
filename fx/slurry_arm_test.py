"""Read back the add-on ZIP and run its Thumb code on an emulated Cortex-M7."""
from array import array
from cmath import exp
from math import dist, sin, tau
import sys
import wave
from zipfile import ZipFile

from arm_test import Plugin, RATE, excerpt, tone, write_demo
from build import ROOT
from factory import fingerprint, patch
from slurry_bank import MODELS, PARAMS, PRESETS

PREFIX = "System/Effects/Presets/SLURRY/"
BINARY = "System/Effects/SLURRY.ptfx"
DEMO = ("Shoegaze", "Glass Sky", "Suspended", "Split Atom", "Sea Legs", "Inside Out")


def check_layout():
    assert [p.label for p in PARAMS] == (
        "Model Voices Amount Mix Shape Blend Width Stack Drift Spread Tone Seed".split())
    assert MODELS == tuple(
        "Classic Super Analog Sync Hyper Ensemble Shimmer Dimension Swarm Cloud Scatter Noise Haze".split())
    assert PARAMS[4].choices == tuple("Native Linear Exp Inverse Super Random Pairs Cluster".split())
    assert PARAMS[7].choices == ("Off", "Oct Up", "Oct Down", "Octaves", "Fifth", "Fourth",
                                 "Power", "Major", "Minor", "Sus2", "Sus4", "Major7",
                                 "Minor7", "Fifths", "Sub", "Deep Sub")
    assert {p[0] for p in PRESETS.values()} == set(range(len(MODELS)))


def lifecycle(fx):
    left = tone(23041)
    right = array("h", reversed(left))
    zero = array("h", [0]) * len(left)
    p = list(PRESETS["Inside Out"])
    first = fx.render(p, left, right=right)
    assert first == fx.render(p, left, block=1531, right=right)
    p[-1] += 1
    assert first != fx.render(p, left, right=right)
    assert fx.render(p, zero) == [zero, zero]
    p[3] = 0
    assert fx.render(p, left, right=right) == [left, right]
    p = list(PRESETS["Power Grid"])
    p[3], p[6] = 100, 100
    l, r = fx.render(p, zero, right=left)
    assert not any(l) and max(map(abs, r[6000:])) > 300
    l, r = fx.render(p, left, right=zero)
    assert not any(r) and max(map(abs, l[6000:])) > 300
    p[6] = 0
    l, r = fx.render(p, left)
    assert l == r
    p[6] = 100
    l, r = fx.render(p, left)
    assert l != r
    for m in range(len(MODELS)):
        p[0] = m
        hit = array("h", [-32768])
        assert fx.render(p, hit) == [hit, hit]
    print("OK ARM: seed, chunking, bypass, reset, one-frame attacks, stereo and mono width")


def band(samples, hz):
    # Decimate a pure-tone probe. Use a band, not a single bin: these
    # models deliberately detune and move around the requested octave.
    energy = 0
    for f in range(hz - 20, hz + 21, 2):
        rot = complex(0, tau * f * 4 / RATE)
        step = exp(rot)
        acc = 0j
        for x in samples[::4]:
            acc = acc * step + x
        energy += abs(acc) ** 2
    return energy


def pitch(fx):
    note = array("h", (int(7200 * sin(tau * 330 * i / RATE)) for i in range(RATE)))
    for title, target in [("Shoegaze", 330), ("Glass Sky", 660), ("Suspended", 165)]:
        l, r = fx.render(PRESETS[title], note)
        power = [sum(band(ch[24000:], f) for ch in (l, r)) for f in (165, 330, 660)]
        low, root, high = power
        if target == 330:
            assert root > 40 * (low + high)
        elif target == 660:
            assert high > max(.05 * root, 20 * low)
        else:
            assert low > max(.01 * root, 10 * high)
        print(f"OK {title}: expected band {target} Hz, lower/root/upper", [round(p/root, 4) for p in power])
    p = list(PRESETS["Wide Saw"])
    p[1:8] = [2, 0, 100, 1, 100, 100, 1]  # only the upper-octave companion
    l, _ = fx.render(p, note[:22050])
    assert band(l[7000:], 660) > 40 * band(l[7000:], 330)


def audition(z, fx):
    path = ROOT / "third_party/tracker-ce/sd-card/System/Synths/Samples/OXIDE/Morph_PluckToDrone.wav"
    with wave.open(str(path)) as f:
        assert f.getparams()[:3] == (1, 2, RATE)
        src = array("h", f.readframes(RATE))
    takes = {"dry": fingerprint(src, src, len(src))}
    clips = {}
    for title, params in PRESETS.items():
        values = patch("SLURRY", z.read(PREFIX + title + ".ptp"))
        assert values == list(params)
        l, r = fx.render(values, src)
        assert len(l) == len(r) == len(src) and fx.tail == 0
        peak = max(max(map(abs, l)), max(map(abs, r)))
        assert 100 < peak < 32767 and l != r
        take = fingerprint(l, r, len(src))
        gap, near = min((dist(take, ref), name) for name, ref in takes.items())
        assert gap > .06, (title, near, gap)
        takes[title] = take
        if title in DEMO:
            clips[title] = l, r
        print(f"OK {title}: peak {peak}, nearest difference {gap:.3f}")
    demo = array("h")
    excerpt(demo, src, src)
    for title in DEMO:
        excerpt(demo, *clips[title])
    write_demo("SLURRY.wav", demo)


if __name__ == "__main__":
    if not __debug__ or sys.byteorder != "little":
        raise RuntimeError("Run without -O on a little-endian host")
    check_layout()
    with ZipFile(sys.argv[1]) as z:
        expected = {BINARY, "LICENSE", "SLURRY.md"}
        expected.update(PREFIX + title + ".ptp" for title in PRESETS)
        assert sorted(z.namelist()) == sorted(expected) and z.testzip() is None
        fx = Plugin("SLURRY", z.read(BINARY), PARAMS, brand="")
        lifecycle(fx)
        pitch(fx)
        audition(z, fx)
        print(f"OK ARM: {len(PRESETS)} presets from ZIP, no added frames, distinct after level matching")
