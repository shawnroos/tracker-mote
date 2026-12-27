"""Run from the SKAN checkout with Python 3. Uses the built ARM plugin."""

import tempfile
from pathlib import Path

from check_patches import decode
from emu.signal import read_wav_pcm, stats
from patch_codec import decode_patch, encode_patch
from preset_audition import Player, load_emulator
from test_modes import boot, change, load, new, old, params, render, rows, run_cases

ref = Path("build/skan-patches")


def row(m, name):
    if " > " in name:
        source, dest = name.split(" > ")
        mark = ("~" if source.startswith("LFO") else "^") + source[-1]
        suffix = " B" if dest.endswith(" B") else ""
        dest = dest.removesuffix(" B")
        stems = {"Pos Random": "Pos Rnd", "Size Random": "Size Rnd", "Pitch Random": "Rnd Pit",
                 "Stereo Spread": "Spread", "Resonance": "Res"}
        name = f"{mark}{stems.get(dest, dest)} < {source.replace('LFO', 'Lfo')}{suffix}"
    hits = [
        i
        for s in m.metadata["flat"]
        for k, i in s["elements"]
        if k == 1 and m.metadata["params"][i]["name"] == name
    ]
    assert len(hits) == 1, (name, hits)
    return hits[0]


def write(m, v, name, value):
    i = row(m, name)
    change(m, v, i, value)
    return m.format_param(i, m.patch_values[i])


def roundtrip():
    p, tail = decode_patch((ref / "Dub Stab.patch").read_bytes())
    m, v = boot()
    load(m, v, p)
    assert m.format_param(38, m.patch_values[38]) == "5 ms"
    assert m.format_param(46, m.patch_values[46]) == "6 ms"
    assert m.format_param(21, m.patch_values[21]) == "180 %"
    orig = dict(m.patch_values)
    assert write(m, v, "LFO 1 > Pitch", 0.05) == "Full"
    assert m.patch_values == orig and m.patch_sets == [(60, True, 0.0, 2)]
    assert write(m, v, "LFO 1 > Amp", 1e-7) == "Off"
    assert m.patch_values[29] == 0 and write(m, v, "LFO 1 > Pitch", 0.05) == "+1.2 st"
    assert write(m, v, "LFO 1 > Amp", 0.22) == "Full"
    assert write(m, v, "Env 1 > Fine", -0.4) == "-40 %"
    assert write(m, v, "Env 1 > Position", 0.1) == "Full"
    assert write(m, v, "Volume", 1.75) == "175 %"
    change(m, v, 19, 2)
    assert write(m, v, "Env 2 > Slice", 0.3) == "Full" and m.patch_values[53] == orig[53]
    change(m, v, 19, 1)
    assert write(m, v, "Env 2 > Texture", 0) == "Off"
    change(m, v, 19, 2)
    assert write(m, v, "Env 2 > Slice", 0.3) == "+30 %"
    assert write(m, v, "LFO 2 > Repeat", -0.16) == "-16 %"
    assert write(m, v, "LFO 2 > Gate", 0.6) == "+60 %"
    assert write(m, v, "LFO 2 > Cutoff", 0.6) == "Full"
    p["params"] = [{"value": m.patch_values[i]} for i in range(118)]
    binary = encode_patch(p, tail)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "trial.patch"
        f.write_bytes(binary)
        rc, fields = decode("build/host/patch_decode", str(f))
        assert rc == 0 and int(fields["params_count"]) == 118, (rc, fields.get("error"))
    saved, _ = decode_patch(binary)
    assert saved["macros"] == p["macros"] and saved["samples"] == p["samples"]
    player = Player(
        load_emulator(),
        new,
        binary,
        "build/skan-samples",
        "third_party/tracker-ce/sd-card/System/Synths/Samples",
    )
    assert not player.problems, player.problems
    assert (60, 4, "LFO 1") in list(player.sends())
    assert (43, 15, "Env 1") in list(player.sends())
    player.remove_modulation()
    assert player.values[43] == 1
    assert all(not player.values[i] for i in (27, 51, 60, 73, 76, 92, 102))
    n, w = boot()
    load(n, w, saved)
    assert row(n, "Env 2 > Slice") == 102 and row(n, "LFO 1 > Pitch") == 60
    pcm = read_wav_pcm("build/skan-samples/SKAN_Chord.wav")
    for a, b in [(m, v), (n, w)]:
        a.set_sample(*pcm)
        a.note_on(b, 60)
    x = render(m, v, 200)
    y = render(n, w, 200)
    assert x == y and stats(x)["rms"] > 0.0001
    print(
        "PASS Dub Stab: all four source limits, blocked legacy + new edits, float near zero, dormant send, Volume + mode, 118-value CE decode, macros + samples and 200-block exact save/reload"
    )


def legacy_depths():
    # ID 78 allowed A and B to point at the same destination. Both knobs
    # must remain editable, even when four extra rows fill the Shp tile.
    patch, _ = decode_patch((ref / "Dub Stab.patch").read_bytes())
    for group in range(4):
        first = 26 + group * 8
        for i, value in enumerate((4, 0.004, 4, -0.25)):
            patch["params"][first + i]["value"] = value
    m, v = boot()
    load(m, v, patch)
    for group, source in enumerate(("LFO 1", "LFO 2", "Env 1", "Env 2")):
        a = row(m, source + " > Pitch")
        b = row(m, source + " > Pitch B")
        assert (a, b) == (27 + group * 8, 29 + group * 8)
        assert m.format_param(a, m.patch_values[a]) == "+0.1 st"
        assert write(m, v, source + " > Cutoff", 0.3) == "Full"
        assert write(m, v, source + " > Pitch B", 0) == "Off"
        assert write(m, v, source + " > Cutoff", 0.3) == "+30 %"
    for target in (1, 11):
        for group in range(4):
            first = 26 + group * 8
            patch["params"][first]["value"] = patch["params"][first + 2]["value"] = target
        load(m, v, patch)
        assert max(len(s["elements"]) for s in m.metadata["flat"]) <= 30
        assert max(len(name) for i in range(8) for name in rows(m, i)) < 24
    assert len(rows(m, 5)) == 14
    print("PASS legacy duplicate A/B assignments, fine pitch, full and released slots")


def routes():
    targets = [
        "Position",
        "Size",
        "Texture",
        "Pitch",
        "Density",
        "Fine",
        "Pos Random",
        "Size Random",
        "Pitch Random",
        "Jitter",
        "Stereo Spread",
        "Scan",
        "Cutoff",
        "Resonance",
        "Amp",
    ]
    count = 0
    for group, source in enumerate(("LFO 1", "LFO 2", "Env 1", "Env 2")):
        for dest, name in enumerate(targets, 1):
            val = -0.41 if dest % 2 == 0 else 0.39
            audio = []
            for path in (old, new):
                m, v = boot(path)
                m.set_sample(*read_wav_pcm("build/skan-samples/SKAN_Bells.wav"))
                for i, x in [
                    (0, 0.24),
                    (1, 0.069),
                    (2, 48),
                    (5, 0.6),
                    (6, 0.34),
                    (7, 0.28),
                    (8, 0.24),
                    (9, 0.34),
                    (10, 0.31),
                    (11, 0.2),
                    (12, 1300),
                    (13, 0.6),
                    (22, 6),
                    (30, 3),
                    (15, 0),
                ]:
                    change(m, v, i, x)
                if path == new:
                    assert write(m, v, source + " > " + name, val) != "Full"
                else:
                    slot = 26 + 8 * group + (2 if group == 2 and dest != 15 else 0)
                    change(m, v, slot, dest)
                    change(m, v, slot + 1, val)
                m.note_on(v, 60)
                audio.append(render(m, v, 84))
            assert audio[0] == audio[1], (source, name)
            count += 1
    print("PASS", count, "source/destination controls match independent A/B routing on ARM")


def hold(path, p, force_sleep=False):
    m, v = boot(path)
    load(m, v, p)
    m.set_sample(*read_wav_pcm("build/skan-samples/SKAN_Chord.wav"))
    m.note_on(v, 60)
    render(m, v, 65)
    m.note_off(v, 60)
    # Longest factory release is 4.5s; the exponential reaches the voice's
    # 0.0001 silence threshold after ~1.85 x the knob time.
    for _ in range(4000):
        if not m.is_active(v):
            break
        m.render(v)
    assert not m.is_active(v)
    if not force_sleep and not m.patch_values[len(params(m)) - 1]:
        for _ in range(207):
            m.tick_idle(v)
    m.note_on(v, 60)
    return render(m, v, 100)


def sleep():
    names = []
    for f in ref.glob("*.patch"):
        p, _ = decode_patch(f.read_bytes())
        if p["params"][56]["value"]:
            continue
        a = hold(old, p)
        b = hold(new, p)
        c = hold(new, p, True)
        assert a == b and b != c, (f.name, a == b, b != c)
        names.append(f.stem)
    assert len(names) == 6
    print("PASS idle phase across rests; forced sleep differs on all six:", sorted(names))


def macros():
    tested = 0
    for f in ref.glob("*.patch"):
        p, _ = decode_patch(f.read_bytes())
        mods = [
            mod
            for macro in p["macros"]
            for mod in macro["modifiers"][: macro["modifiersCount"]]
            if mod["paramId"] in (27, 29, 35, 37, 43, 45, 51, 53)
        ]
        if not mods:
            continue
        both = []
        for path in (old, new):
            m, v = boot(path)
            load(m, v, p)
            m.set_sample(*read_wav_pcm("build/skan-samples/SKAN_Bells.wav"))
            for mod in mods:
                i = mod["paramId"]
                val = max(-1, min(1, m.patch_values[i] + mod["amount"] * 0.8))
                base = m.patch_values[i]
                m.notify_final([v], i, val)
                assert m.patch_values[i] == base
            m.note_on(v, 60)
            both.append(render(m, v, 55))
        assert both[0] == both[1], f.name
        tested += len(mods)
    assert tested == 54, tested
    print("PASS", tested, "original macro depth targets with host final values applied")


if __name__ == "__main__":
    run_cases(roundtrip, legacy_depths, routes, sleep, macros)
