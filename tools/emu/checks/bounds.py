from emu.signal import lcg
import math
import struct
from emu.abi import MIDI_PITCH_BEND
from emu.machine import Machine
from emu.signal import stats


def check_bounds(channels, m, meta, path, pcm, rate, report, voices):
    print("\n[8] Bounds: awkward samples, extreme parameters, source swapped mid-note")
    before = len(m.violations)
    names = {d["name"]: pid for pid, d in meta["params"].items()}
    rng = lcg(1234)
    def noise(words):
        return b"".join(struct.pack("<h", (next(rng) >> 16) - 32768) for _ in range(words))
    worst_peak = 0.0
    renders = 0
    cases = []
    for words in (2, 3, 4, 5, 8, 17, 256, 257, 513, 1025, 4097, 30001):
        for ch in (1, 2):
            for guard in ("after", "before"):
                cases.append((words, ch, guard))
    for words, ch, guard in cases:
        m.set_sample(noise(words), channels=ch, rate=44100, guard=guard)
        for position, size, direction, pitch in ((0.0, 0.008, 0, 24.0), (1.0, 4.0, 1, -24.0),
                                                 (0.5, 4.0, 2, 24.0), (1.0, 0.008, 2, 0.0)):
            m.set_param(voices, names["Position"], position)
            m.set_param(voices, names["Size"], size)
            m.set_param(voices, names["Direction"], float(direction))
            m.set_param(voices, names["Pitch"], pitch)
            m.set_param(voices, names["Density"], 120.0)
            m.set_param(voices, names["Pos Random"], 1.0)
            m.set_param(voices, names["Size Random"], 1.0)
            m.set_param(voices, names["Pitch Random"], 1.0)
            m.set_param(voices, names["Scan"], 2.0)
            m.note_on(voices[2], 96, 127)
            st = stats([m.render(voices[2]) for _ in range(12)])
            worst_peak = max(worst_peak, st["peak"])
            renders += 1
            if not st["finite"]:
                m.violations.append("non-finite output with a %d-word %d-channel sample" % (words, ch))
            m.note_off(voices[2], 96)
            m.plugin("voice_reset", [voices[2]])
    report.check(len(m.violations) == before,
                 "%d renders over %d sample shapes (2..30001 words, mono/stereo, guard page "
                 "before/after) at extreme Position/Size/Pitch: no out-of-bounds read, "
                 "worst peak %.3f" % (renders, len(cases), worst_peak),
                 "; ".join(m.violations[before:before + 3]))

    before = len(m.violations)
    # Values outside the declared range and non-finite values, as a macro or
    # a corrupt patch could deliver them.
    m.set_sample(pcm, channels=channels, rate=rate, guard="after")
    m.note_on(voices[2], 60, 127)
    bad_values = (-1e30, -5.0, 2.0, 1e30, float("inf"), float("-inf"), float("nan"))
    finite = True
    peak = 0.0
    for value in bad_values:
        for pid in meta["params"]:
            m.set_param(voices, pid, value)
        st = stats([m.render(voices[2]) for _ in range(6)])
        peak = max(peak, st["peak"])
    m.apply_defaults(voices)
    m.plugin("voice_reset", [voices[2]])
    m.note_on(voices[2], 60, 127)
    st = stats([m.render(voices[2]) for _ in range(20)])
    report.check(len(m.violations) == before and st["finite"] and st["rms"] > 0.001,
                 "all parameters driven to -1e30 / 1e30 / inf / NaN: no fault, and the voice "
                 "recovers with defaults (rms=%.4f)" % st["rms"],
                 "; ".join(m.violations[before:before + 3]) or "finite=%s rms=%g" % (st["finite"], st["rms"]))
    m.note_off(voices[2], 60)
    m.plugin("voice_reset", [voices[2]])

    # NaN and infinity must not stick: with every parameter set to one of
    # them and nothing else changed, the voice has to keep playing.
    stuck = []
    for value in (float("nan"), float("inf"), float("-inf")):
        d = Machine(path)
        d.create_metadata()
        dv = d.create_voice(0)
        d.apply_defaults([dv])
        d.set_sample(pcm, channels=channels, rate=rate, guard="after")
        d.note_on(dv, 60, 100)
        good = stats([d.render(dv) for _ in range(60)])
        for pid in meta["params"]:
            d.set_param([dv], pid, value)
        d.midi(dv, MIDI_PITCH_BEND, pitch_bend=8191)
        after = stats([d.render(dv) for _ in range(120)][60:])
        # NaN has no meaningful clamp, so the engine must ignore it and keep
        # sounding. An infinity clamps to the end of its range (-inf means
        # Volume 0), so there only "finite and no fault" is required.
        silent = math.isnan(value) and after["rms"] < 0.25 * good["rms"]
        if d.violations or not after["finite"] or silent:
            stuck.append("%r: rms %.4f -> %.4f finite=%s %s"
                         % (value, good["rms"], after["rms"], after["finite"], d.violations[:1]))
    report.check(not stuck, "NaN / +inf / -inf written to all %d parameters of a sounding "
                 "voice: output stays finite, and with NaN it stays audible (NaN is "
                 "replaced by the default instead of sticking)" % len(meta["params"]),
                 "; ".join(stuck))

    before = len(m.violations)
    m.apply_defaults(voices)
    m.set_param(voices, names["Size"], 2.0)
    m.set_param(voices, names["Density"], 60.0)
    m.set_param(voices, names["Position"], 0.99)
    m.note_on(voices[3 % len(voices)], 60, 127)
    v = voices[3 % len(voices)]
    finite = True
    small = noise(300)
    for step in range(120):
        kind = next(rng) % 5
        if kind == 0:
            m.set_sample(pcm, channels=channels, rate=rate, guard="after")
        elif kind == 1:
            m.set_sample(small, channels=1, guard="after")
        elif kind == 2:
            m.set_sample(small, channels=2, guard="before")
        elif kind == 3:
            m.set_sample(None)
        else:
            m.set_sample(pcm, channels=1, rate=rate, ready=False)
        finite = finite and stats([m.render(v)])["finite"]
    report.check(len(m.violations) == before and finite,
                 "sample replaced, shortened, unloaded or marked not-ready on every one of "
                 "120 blocks while grains play: no fault",
                 "; ".join(m.violations[before:before + 3]))
    m.note_off(v, 60)
    m.plugin("voice_reset", [v])
    m.apply_defaults(voices)
    return names
