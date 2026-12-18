import math
import mote_params
import os
import struct
from emu.abi import BLOCK_SIZE, SAMPLE_RATE
from emu.machine import Machine
from emu.signal import read_wav_pcm, stats


def check_knobs(m, report, voices, sample):
    pcm, channels, rate = sample
    path, meta = m.path, m.metadata
    print("\n[7] Parameters change the sound (same note, same sample, one change each)")
    def render_scene(changes, note=60, nblocks=60):
        # A fresh device per scene: same voice index, so the same random
        # sequence. Any difference between two scenes is then caused by the
        # parameter change alone.
        d = Machine(path)
        d.create_metadata()
        dv = d.create_voice(0)
        d.apply_defaults([dv])
        for name, value in changes.items():
            pid = next(p for p, q in meta["params"].items() if q["name"] == name)
            d.set_param([dv], pid, value)
        d.set_sample(pcm, channels=channels, rate=rate, base_pitch=60, guard="after")
        d.note_on(dv, note, 100)
        out = [d.render(dv) for _ in range(nblocks)]
        if d.violations:
            m.violations.extend(d.violations)
        return out
    def flat(blocks):
        return [v for left, right in blocks for v in left + right]
    base = flat(render_scene({}))
    base_energy = sum(v * v for v in base) or 1.0
    again = flat(render_scene({}))
    report.check(max(abs(a - b) for a, b in zip(base, again)) == 0.0,
                 "the same scene rendered twice on a fresh device is bit-identical "
                 "(so the differences below come from the parameter alone)")
    tweaks = [
        ("Position", 0.75), ("Size", 0.02), ("Density", 80.0), ("Pitch", 7.0),
        ("Fine", 50.0), ("Texture", 0.0), ("Pos Random", 1.0), ("Size Random", 1.0),
        ("Pitch Random", 0.5), ("Jitter", 1.0), ("Stereo Spread", 0.0), ("Scan", 1.0),
        ("Cutoff", 500.0), ("Amp Attack", 1.5), ("Amp Sustain", 0.1),
        ("Trigger", 0.0), ("Direction", 1.0), ("Volume", 0.5)]
    weak = []
    for name, value in tweaks:
        if not any(d["name"] == name for d in meta["params"].values()):
            weak.append("no parameter named %r" % name)
            continue
        other = flat(render_scene({name: value}))
        diff = math.sqrt(sum((a - b) ** 2 for a, b in zip(base, other)) / base_energy)
        report.info("%-14s -> %-8g relative difference %.3f" % (name, value, diff))
        if not diff > 0.02:
            weak.append(name)
    for name, value, extra in (("Resonance", 0.95, {"Cutoff": 500.0}),
                               ("Key Track", 1.0, {"Cutoff": 500.0}),
                               ("Amp Decay", 0.05, {"Amp Sustain": 0.1}),):
        a = flat(render_scene(dict(extra), note=84))
        b = flat(render_scene(dict(extra, **{name: value}), note=84))
        ea = sum(v * v for v in a) or 1.0
        diff = math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / ea)
        report.info("%-14s -> %-8g relative difference %.3f (with %s)" % (name, value, diff, extra))
        if not diff > 0.02:
            weak.append(name)
    # Release only shows after note-off.
    def tail(release):
        m.apply_defaults(voices)
        pid = next(p for p, d in meta["params"].items() if d["name"] == "Amp Release")
        m.set_param(voices, pid, release)
        m.plugin("voice_reset", [voices[1]])
        m.note_on(voices[1], 60, 100)
        for _ in range(30):
            m.render(voices[1])
        m.note_off(voices[1], 60)
        n = 0
        while m.is_active(voices[1]) and n < 4000:
            m.render(voices[1])
            n += 1
        return n
    short, long_ = tail(0.05), tail(2.0)
    report.info("Amp Release    0.05 s -> idle after %d blocks; 2 s -> %d blocks" % (short, long_))
    if not long_ > 4 * short:
        weak.append("Amp Release")
    report.check(not weak, "all %d parameters of 0.1.0 measurably change the output "
                 "(the 30 modulation parameters are checked in [7b])"
                 % mote_params.V010_PARAM_COUNT, "no effect: " + ", ".join(weak))
    m.apply_defaults(voices)


def check_sample(m, report, results, sample_path, reference_path):
    path = m.path
    print("\n[6] Sample loaded: %s" % os.path.basename(sample_path))
    pcm, channels, rate = read_wav_pcm(sample_path)
    # A fresh device, so this scene is exactly: load, metadata, voice 0,
    # defaults, sample, note C-4 at velocity 100, 200 blocks. host/ref_render
    # renders the same scene with the natively compiled engine.
    mr = Machine(path)
    mr.create_metadata()
    vr = mr.create_voice(0)
    mr.apply_defaults([vr])
    mr.set_sample(pcm, channels=channels, rate=rate, base_pitch=60, guard="after")
    mr.note_on(vr, 60, 100)
    reference_blocks = 200
    with_sample = [mr.render(vr) for _ in range(reference_blocks)]
    st = stats(with_sample)
    report.check(not mr.violations and st["finite"] and st["rms"] > 0.005 and st["peak"] < 0.999,
                 "note C-4 on the demo sample with default parameters: audible, finite, "
                 "not clipping (rms=%.4f peak=%.4f)" % (st["rms"], st["peak"]),
                 "; ".join(mr.violations[:3]))
    results["with_sample"] = st
    m.set_sample(pcm, channels=channels, rate=rate, base_pitch=60, guard="after")

    if reference_path and os.path.exists(reference_path):
        raw = open(reference_path, "rb").read()
        ref = struct.unpack("<%df" % (len(raw) // 4), raw)
        emu = []
        for left, right in with_sample:
            for i in range(BLOCK_SIZE):
                emu.append(left[i])
                emu.append(right[i])
        n = min(len(ref), len(emu))
        dot = sum(a * b for a, b in zip(ref[:n], emu[:n]))
        ea = sum(a * a for a in ref[:n])
        eb = sum(b * b for b in emu[:n])
        corr = dot / math.sqrt(ea * eb) if ea > 0 and eb > 0 else 0.0
        maxdiff = max(abs(a - b) for a, b in zip(ref[:n], emu[:n]))
        ratio = math.sqrt(eb / ea) if ea > 0 else 0.0
        report.check(n == 2 * BLOCK_SIZE * reference_blocks and corr > 0.98 and 0.97 < ratio < 1.03,
                     "ARM binary matches the natively compiled engine on the same scene: "
                     "correlation %.6f, level ratio %.4f, max sample difference %.2e over %d samples"
                     % (corr, ratio, maxdiff, n))
        results["native_match"] = {"correlation": corr, "ratio": ratio, "max_diff": maxdiff}
    else:
        report.info("(no native reference render given; skipping the cross-check)")
    return (pcm, channels, rate), (mr, reference_blocks)


def check_voices(m, report, results):
    h = m.header
    print("\n[4] Voices: create %d (header max), assign patch, push defaults" % h.max_voices)
    used_before_voices = m.arena.used()
    voices = [m.create_voice(i) for i in range(h.max_voices)]
    per_voice = (m.arena.used() - used_before_voices) // max(1, len(voices))
    results["arena_bytes_per_voice"] = per_voice
    m.apply_defaults(voices)
    report.check(len(set(voices)) == len(voices), "%d voices created" % len(voices))
    report.info("arena in use: %d bytes (image %d + voices and metadata tables); "
                "about %d bytes per voice" % (m.arena.used(), h.total_mem_size, per_voice))
    report.check(all(not m.is_active(v) for v in voices),
                 "voice_is_active is false before any note (idle sleep is safe)")
    silent = stats([m.render(voices[0]) for _ in range(3)])
    report.check(silent["finite"] and silent["peak"] == 0.0,
                 "an idle voice renders exact silence (and overwrites the buffer)")

    print("\n[5] No sample loaded: built-in tone")
    m.set_sample(None)
    m.note_on(voices[0], 60, 100)
    tone = [m.render(voices[0]) for _ in range(120)]
    st = stats(tone)
    report.check(st["finite"] and st["rms"] > 0.01 and st["peak"] < 0.999,
                 "note C-4 with an empty Source slot: audible, finite, not clipping "
                 "(rms=%.4f peak=%.4f)" % (st["rms"], st["peak"]))
    report.check(m.is_active(voices[0]), "voice_is_active is true while the note is held")
    graph = m.render_graph(voices[0])
    report.check(all(math.isfinite(v) and -1.0 <= v <= 1.0 for v in graph)
                 and any(abs(v) > 1e-4 for v in graph),
                 "voice_render_graph returns a bounded, non-flat scope trace")
    m.note_off(voices[0], 60)
    blocks_to_idle = 0
    while m.is_active(voices[0]) and blocks_to_idle < 3000:
        m.render(voices[0])
        blocks_to_idle += 1
    report.check(not m.is_active(voices[0]),
                 "after note-off the voice goes inactive (%d blocks = %.0f ms at the default "
                 "0.6 s release)" % (blocks_to_idle, blocks_to_idle * BLOCK_SIZE * 1000 / SAMPLE_RATE))
    results["no_sample"] = st
    return voices
