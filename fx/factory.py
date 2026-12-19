"""Frozen v1 compatibility checks and factory auditions, separate from the compiler."""
from hashlib import sha256
from math import sqrt
from struct import unpack_from

from bank import CONTROLS, PRESETS

# Independent of bank.py: PTFP saves positions, including numeric menu indices.
V1_SLOTS = {
    "Granular": "Size Density Pitch Mix Scatter Detune Reverse Width Shape Tail Seed Vary",
    "Slicer": "BPM Grid Pattern Mix Rolls Gate Pitch Reverse Chance Fade Seed Vary",
    "Delay": "Time Regen Tone Mix Bounce Pitch Drift Drive Width Tail Seed Vary",
    "Space": "Decay Tone Diffuse Mix PreDly Shimmer Width LowCut Freeze Tail Seed Vary",
}
V1_MENUS = {
    "Grid": ("1/8", "1/8T", "1/16", "1/16T", "1/32"),
    "Pattern": ("Repeat", "Stutter", "Rewind", "Shuffle"),
    "Freeze": ("Off", "End"),
}
# f18aaf7: sorted archive paths, NUL, 100-byte presets. Never regenerate on build.
ORIGINAL_HASH = "9d48fa155267d475501576d58bd90ebe8c8b12871cc02ba5e036728fb5073ab6"
UPDATE_HASH = "31f6140e583b14b215ff0ded0f24acdc55d131a8ba101a4ace9b911fc87a46fd"


# Full stereo ARM renders of the original 64 sounds on Morph_PluckToDrone.
# Order: title ascending, then all left PCM followed by all right PCM.
V1_AUDIO = {
    "Granular": "5c125360e9f15e79261fa2634c23c53ad04b27876cd28986e21e0a9af8808377",
    "Slicer": "48c8eca481d327f0553e1e74ec2b90a536e64fa0fc47c3c5a1d1da1c4028e72b",
    "Delay": "6faf7f024ea9e0fb86a9446ff7bd07635427fbf48dd60d5c20a36fd1708149ef",
    "Space": "4844e59a5a940461c60ebd8c4fe0b14926ce04d4d527566a8ffd25d37b90fded",
}


def check_layout():
    assert CONTROLS.keys() == V1_SLOTS.keys()
    for name, labels in V1_SLOTS.items():
        params = CONTROLS[name]
        assert [p.label for p in params] == labels.split(), f"{name}: v1 slot order changed"
        for p in params:
            assert p.choices == V1_MENUS.get(p.label, ()), f"{p.label}: v1 menu changed"


def check_payloads(z, group, expected):
    paths = sorted(f"System/Effects/Presets/MOTE {name}/{title}.ptp"
                   for name in group for title in group[name])
    actual = sha256(b"".join(k.encode() + b"\0" + z.read(k) for k in paths))
    assert actual.hexdigest() == expected, "v1 preset paths or values changed"


def fingerprint(left, right, frames):
    # Ignore tail length and overall gain: neither makes a new treatment.
    take = left[:frames:64] + right[:frames:64]
    norm = sqrt(sum(x * x for x in take))
    assert norm, "silent selection"
    return [x / norm for x in take]


def patch(name, data):
    assert len(data) == 100
    magic, version, key, count, mask, *v = unpack_from("<4sH42sBB2x12f", data)
    assert (magic, version, key.rstrip(b"\0"), count, mask) == (
        b"PTFP", 1, (name + ".ptfx").encode(), 12, 0)
    return v


def audition(z, fx, src):
    name = fx.name
    assert len({s.casefold() for s in PRESETS[name]}) == len(PRESETS[name])
    takes = {"dry": fingerprint(src, src, len(src))}
    closest = (float("inf"), "", "")
    audio = sha256()
    for title, params in sorted(PRESETS[name].items()):
        p = patch(name, z.read(f"System/Effects/Presets/MOTE {name}/{title}.ptp"))
        assert p == list(params)
        l, r = fx.render(p, src)
        audio.update(l)
        audio.update(r)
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
        yield title, l, r
    print(name, "closest level-matched difference:", closest)
    assert closest[0] > .08, closest
    assert audio.hexdigest() == V1_AUDIO[name], f"{name}: v1 audio changed"
