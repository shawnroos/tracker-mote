import argparse
import struct
from collections import Counter
from hashlib import sha256
from pathlib import Path

from emu.firmware import firmware_deserialize, firmware_params, tile_labels
from emu.machine import Machine
from emu.signal import read_wav_pcm, stats
from patch_codec import decode_patch, encode_patch
from preset_audition import write_wav

if not __debug__:
    raise RuntimeError("SKAN verification requires Python assertions; disable -O or PYTHONOPTIMIZE")

root = Path(__file__).resolve().parents[1] / "build"
new = str(root / "SKAN.psyn")
old = str(root / "MOTE3.psyn")
assert (
    sha256(Path(old).read_bytes()).hexdigest()
    == "e52034b349b4e0277c41a678e086179fc3c903f1263ec577658948536985622b"
)
MODE = 19


def boot(path=new):
    m = Machine(path)
    h = m.header
    assert h.code_name == h.patch_folder == Path(path).stem and h.type_id_play_tracker == 78
    if path != old:
        assert h.code_name == h.display_name == "SKAN"
    assert not m.reloc_stats["skipped"]
    m.create_metadata()
    v = m.create_voice(0)
    m.apply_defaults([v])
    return m, v


def check(m):
    assert not m.violations and not m.forbidden_calls, (m.violations[:2], m.forbidden_calls[:2])


def change(m, v, i, val, refresh=True):
    m.patch_values[i] = val
    if refresh and m.metadata["params"][i]["invalidates_metadata"]:
        m.create_metadata()
    m.set_param([v], i, val)


def rows(m, tile=1):
    return [
        m.metadata["params"][i]["name"]
        for kind, i in m.metadata["flat"][tile]["elements"]
        if kind == 1
    ]


def render(m, v, count):
    n = m.arena.alloc_calls
    audio = [m.post_process(v, *m.render(v)) for _ in range(count)]
    assert m.arena.alloc_calls == n
    check(m)
    return audio


def layout():
    m, v = boot()
    meta = m.metadata
    assert meta["params"][MODE]["invalidates_metadata"]
    labels = [t[0] for t in tile_labels(meta["flat"])]
    assert labels == ["Eng", "Gr", "Tun", "Filter", "FX", "Mixer", "Env", "Lfo"]
    assert all(ok for _, _, ok in tile_labels(meta["flat"]))
    print("Grid:", labels)
    assert meta["flat"][0]["elements"][:2] == [(1, 19), (2, 0)]
    assert len(params(m)) == 118 and params(m)[117]["name"] == "Voice Sleep"

    def verify(sliced):
        sections = m.metadata["flat"]
        assert [len(s["elements"]) for s in sections] == (
            [2, 16, 10, 11, 6, 5, 8, 8] if sliced else [17, 26, 15, 11, 6, 10, 8, 8]
        )
        ids = [i for sec in sections for k, i in sec["elements"] if k == 1]
        assert len(ids) == len(set(ids)) and 56 not in ids and 117 not in ids
        names = [m.metadata["params"][i]["name"] for i in ids]
        targets = [f"{s['short']} {m.metadata['params'][i]['name']}"
                   for s in sections for k, i in s['elements'] if k == 1]
        assert len(set(targets)) == len(names) and max(map(len, targets)) < 24
        assert sum(" < " in n for n in names) == (32 if sliced else 60)
        assert rows(m, 5)[:5] == [
            "Volume",
            "^1Amp < Env 1",
            "^2Amp < Env 2",
            "~1Amp < Lfo 1",
            "~2Amp < Lfo 2",
        ]
        assert [i for k, i in sections[6]["elements"]] == [38, 39, 40, 41, 46, 47, 48, 49]
        assert [i for k, i in sections[7]["elements"]] == [22, 23, 24, 25, 30, 31, 32, 33]

    verify(False)

    def matches():
        assert [x for x in rows(m) if " < " not in x] == ["Slice", "Repeat", "Gate", "Direction"]
        verify(True)
        assert (
            m.format_param(2, 16) == "1/8"
            and m.format_param(0, 0.25) == "5 / 16"
            and m.format_param(1, 0.15) == "60 %"
        )

    change(m, v, MODE, 2, False)
    try:
        matches()
    except AssertionError:
        print("PASS negative control: stale Play tile detected when rebuild suppressed")
    else:
        raise AssertionError("stale rows passed")
    change(m, v, MODE, 2)
    matches()
    m.set_sample(*read_wav_pcm("build/skan-samples/SKAN_Chord.wav"))
    m.note_on(v, 60)
    used = m.arena.used()
    for i in range(96):
        mode = (1, 2, 0, 2)[i % 4]
        change(m, v, MODE, mode)
        assert m.arena.used() == used and m.metadata["macros"] == meta["macros"]
        assert (
            m.metadata["flat"][0]["elements"][:2] == [(1, 19), (2, 0)]
            and m.metadata["sample_slots"] == meta["sample_slots"]
        )
        assert [t[0] for t in tile_labels(m.metadata["flat"])] == labels
        if mode == 2:
            matches()
        else:
            verify(False)
            assert rows(m)[0] == "Position" and m.format_param(2, 16) == "16.0 Hz"
        if i < 3:
            print(m.format_param(MODE, mode), rows(m))
        assert stats(render(m, v, 2))["finite"]
    # A formatter last populated for a different part must still honor this part.
    slice_meta = m.metadata
    m.patch_values[MODE] = 1
    assert m.format_param(0, 0.25) == "25.0 %" and m.format_param(26, 1) == "Position"
    m.create_metadata()
    assert rows(m)[0] == "Position"
    m.metadata = slice_meta
    m.patch_values[MODE] = 2
    matches()
    assert m.format_param(26, 1) == "Slice"
    m.destroy_voice(v)
    check(m)
    print(
        "PASS 96 switches with note held; shared formatter; no persistent growth or audio allocations"
    )


def pulses():
    for bpm, density, division in [(120, 16, 8), (90, 32, 16), (125, 70, 32), (180, 4, 4)]:
        m, v = boot()
        for i, val in [(MODE, 2), (2, density), (1, 0.03), (0, 0), (15, 0), (12, 16000)]:
            change(m, v, i, val)
        m.set_tempo(bpm)
        m.set_sample(struct.pack("<h", 14500) * 320000)
        m.note_on(v, 60)
        period = 44100 * 240 / bpm / division
        y = [x for l, _ in render(m, v, int(5.2 * period / 128) + 1) for x in l]
        starts = [i for i, a in enumerate(y) if a != 0 and (i == 0 or y[i - 1] == 0)]
        assert len(starts) == 6 and all(
            abs(i - 1 - round(j * period)) <= 1 for j, i in enumerate(starts)
        ), (starts[:10], period)
        print(
            "PASS",
            bpm,
            "BPM 1/" + str(division),
            "sample intervals",
            [b - a for a, b in zip(starts, starts[1:])],
        )
    for guard in ["before", "after"]:
        m, v = boot()
        change(m, v, MODE, 2)
        m.note_on(v, 60)
        for j, size in enumerate([2, 3, 31, 32, 33, 8731, 64000]):
            m.set_sample(
                struct.pack("<hh", 5000, -5000) * size, channels=2, guard=guard, rate=48000
            )
            for direction in [0, 1, 2]:
                change(m, v, 20, direction)
                change(m, v, 0, float(j % 2))
                m.note_on(v, 60)
                assert stats(render(m, v, 6))["finite"]
        m.set_sample(None)
        assert stats(render(m, v, 4))["finite"]
    print("PASS short, stereo, swapped and removed sample guard tests")


def edges():
    # Finite zeroes pass the guard tests but are not a useful slice.
    m, v = boot()
    for i, val in [(MODE, 2), (0, 1), (15, 0), (12, 16000)]:
        change(m, v, i, val)
    for frames in (2, 31, 32, 33, 47, 48):
        m.set_sample(struct.pack("<h", 24000) * frames)
        m.note_on(v, 60)
        assert stats(render(m, v, 2))["peak"] > 0, frames
    # Only the remainder of a non-divisible WAV is audible. Reverse the
    # last region: it must include the tail, not stop at 16 * floor(n/16).
    change(m, v, 20, 1)
    m.set_sample(bytes(1600 * 2) + struct.pack("<h", 24000) * 15)
    m.note_on(v, 60)
    assert stats(render(m, v, 2))["peak"] > 0
    print("PASS short slices sound and uneven regions include the WAV tail")


def params(m):
    return firmware_params(m.metadata)


def load(m, v, patch):
    stored = [x["value"] for x in patch["params"]]
    ok, values, reset = firmware_deserialize(params(m), stored, patch["instrumentTypeId"] == 78)
    assert ok and not reset and values[: len(stored)] == stored
    # In a batch CE rebuilds metadata at invalidating writes, but dispatches
    # parameter callbacks only after it has filled the entire patch.
    m.patch_sets.clear()
    for i, value in enumerate(values):
        m.patch_values[i] = value
        if params(m)[i].get("invalidates_metadata"):
            m.create_metadata()
    for i in range(len(values) - 1):
        m.set_param([v], i, m.patch_values[i])
    assert m.patch_values[len(values) - 1] == stored[56], m.patch_sets
    assert m.patch_sets == (
        [(117, True, 0.0, 2)] if len(stored) == 57 and not stored[56] and len(values) > 57 else []
    )
    check(m)


def preset(path, patch, pcm, blocks=192):
    m, v = boot(path)
    load(m, v, patch)
    if path != old:
        visible = {i for s in m.metadata["flat"] for k, i in s["elements"] if k == 1}
        for a in (26, 28, 34, 36, 42, 44, 50, 52):
            if m.patch_values[a]:
                assert a + 1 in visible or m.patch_values[19] == 2
        for macro in patch["macros"]:
            for mod in macro["modifiers"][: macro["modifiersCount"]]:
                assert mod["paramId"] < 56 or len(patch["params"]) == 118
    m.set_sample(*pcm)
    m.note_on(v, 60)
    mix = render(m, v, blocks)
    assert stats(mix)["finite"] and stats(mix)["rms"] > 1e-6
    return mix


def parity():
    sleeps = Counter()
    files = sorted((root / "skan-patches").glob("*.patch"))
    assert len(files) == 50
    for file in files:
        patch, tail = decode_patch(file.read_bytes())
        ref = patch["samples"][0]["filePath"]
        base = (
            root / "skan-samples"
            if ref.startswith("SKAN/")
            else Path("third_party/tracker-ce/sd-card/System/Synths/Samples/OXIDE")
        )
        pcm = read_wav_pcm(str(base / Path(ref).name))
        original, _ = decode_patch((root / "space-patches" / file.name).read_bytes())
        a = preset(old, original, pcm)
        b = preset(new, patch, pcm)
        assert a == b, (file.name, stats(a), stats(b))
        sleeps[patch["params"][56]["value"]] += 1
    patch["params"][MODE]["value"] = 2
    loaded, _ = decode_patch(encode_patch(patch, tail))
    assert preset(new, loaded, pcm) != a
    print(
        "PASS 50 factory stereo ARM comparisons each 192 blocks, sleep",
        sleeps,
        "+ saved slice patch",
    )


def demo():
    m, v = boot()
    m.set_sample(*read_wav_pcm("build/skan-samples/SKAN_Bells.wav"))
    m.set_tempo(120)
    for i, x in [
        (15, 0.19),
        (16, 0.65),
        (54, 0.25),
        (0, 0),
        (2, 16),
        (1, 0.185),
        (6, 0),
        (11, 1),
        (38, 0.006),
        (41, 0.12),
    ]:
        change(m, v, i, x)
    m.note_on(v, 60)
    n = 0
    audio = []
    for step in range(24):
        if step == 8:
            change(m, v, MODE, 2)
        if step >= 8:
            change(m, v, 0, [0, 4, 8, 12, 0, 5, 3, 10][step % 8] / 16)
        if step == 16:
            change(m, v, 2, 36)
        if step == 20:
            change(m, v, 20, 1)
        target = round((step + 1) * 11025 / 128)
        audio.extend(render(m, v, target - n))
        n = target
    m.note_off(v, 60)
    audio.extend(render(m, v, 400))
    print("Demo segments", [stats(audio[k * 689 : (k + 1) * 689]) for k in range(3)])
    assert all(stats(audio[k * 689 : (k + 1) * 689])["rms"] > 0.001 for k in range(3))
    gain = 0.85 / stats(audio)["peak"]
    lr = [
        [
            x * gain * min(1, (len(audio) - i) / 75)
            for i, block in enumerate(audio)
            for x in block[c]
        ]
        for c in range(2)
    ]
    write_wav(str(root / "SKAN-switch.wav"), *lr)


def switching_cost():
    from emu.abi import ARENA_SIZE, UC_HOOK_BLOCK

    m, v = boot()
    voices = [v] + [m.create_voice(i) for i in range(1, 4)]
    m.apply_defaults(voices)
    m.set_sample(*read_wav_pcm("build/skan-samples/SKAN_Vox.wav"))
    for i, voice in enumerate(voices):
        m.note_on(voice, 60 + 3 * i)
    m.count_instructions = True
    hook = m.uc.hook_add(
        UC_HOOK_BLOCK, m._on_block, begin=m.arena_base, end=m.arena_base + ARENA_SIZE
    )
    m.uc.ctl_flush_tb()
    for mode in (2, 1):
        m.instructions = 0
        m.reset_stack_watermark()
        start = (m.arena.alloc_calls, m.arena.free_calls, m.arena.used())
        m.patch_values[MODE] = mode
        m.create_metadata()
        m.set_param(voices, MODE, mode)
        assert start[2] == m.arena.used()
        print(
            "mode",
            mode,
            "plugin-side switch instructions",
            m.instructions,
            "alloc/free",
            m.arena.alloc_calls - start[0],
            m.arena.free_calls - start[1],
            "stack",
            m.stack_high_water(),
        )
        m.instructions = 0
        m.reset_stack_watermark()
        before = m.arena.alloc_calls
        for _ in range(6):
            blocks = [m.render(voice) for voice in voices]
            out = m.post_process(
                v, *[tuple(map(sum, zip(*(x[c] for x in blocks)))) for c in range(2)]
            )
            assert stats([out])["finite"]
        assert m.arena.alloc_calls == before
        print(
            "four voices plus post instructions/block",
            m.instructions // 6,
            "stack",
            m.stack_high_water(),
        )
        check(m)
    m.uc.hook_del(hook)
    for voice in voices:
        m.destroy_voice(voice)


def run_cases(*cases):
    available = {case.__name__: case for case in cases}
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", nargs="*", metavar="CASE", help=", ".join(available))
    for name in parser.parse_args().cases or available:
        if name not in available:
            parser.error("unknown check: " + name)
        available[name]()


if __name__ == "__main__":
    run_cases(layout, pulses, edges, switching_cost, parity, demo)
