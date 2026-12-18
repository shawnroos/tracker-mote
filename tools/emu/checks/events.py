import math
import struct
from emu.abi import MIDI_PITCH_BEND
from emu.signal import stats


def check_events(m, report, voices, sample):
    pcm, channels, rate = sample
    meta = m.metadata
    print("\n[9] MIDI edge cases")
    before = len(m.violations)
    m.set_sample(pcm, channels=channels, rate=rate, guard="after")
    v = voices[0]
    for note in (0, 1, 12, 127, 126):
        m.note_on(v, note, 127)
        m.render(v)
    for note in (0, 1, 12, 127, 126, 55):   # 55 was never pressed
        m.note_off(v, note)
    for bend in (-8192, 8191, 0):
        m.midi(v, MIDI_PITCH_BEND, pitch_bend=bend)
        m.note_on(v, 60, 1)
        st = stats([m.render(v) for _ in range(4)])
        m.note_off(v, 60)
    for kind in range(0, 16):               # every event type, including unknown ones
        m.midi(v, kind, 60, 100)
    m.note_on(v, 60, 0)                      # velocity 0
    m.render(v)
    for n in range(12):                      # more held notes than the note stack holds
        m.note_on(v, 40 + n, 100)
    m.plugin("voice_clear_previous_notes", [v])
    last = struct.unpack("<i", struct.pack("<I", m.plugin("voice_get_last_note", [v])))[0]
    handles = m.plugin("voice_handles_any_note", [v]) & 0xFF
    m.plugin("voice_get_current_velocity", [v, m.scratch])
    for n in range(12):
        m.note_off(v, 40 + n)
    m.plugin("voice_reset", [v])
    report.check(len(m.violations) == before and last == 51 and handles == 1
                 and not m.is_active(v),
                 "extreme notes, pitch bend, unknown event types, velocity 0, 12 held notes, "
                 "voice_reset: no fault (last note %d)" % last,
                 "; ".join(m.violations[before:before + 3]))

    print("\n[10] Shift + Randomize Patch")
    before = len(m.violations)
    out_of_range = []
    touched = set()
    for seed in range(200):
        m.patch_sets = []
        m.plugin("randomize_patch", [m.host_patch, (seed * 2654435761 + 1) & 0xFFFFFFFF])
        for pid, has_value, value, source in m.patch_sets:
            touched.add(pid)
            p = meta["params"].get(pid)
            if p is None or not has_value or not math.isfinite(value) or \
                    not (p["min"] - 1e-6 <= value <= p["max"] + 1e-6):
                out_of_range.append((seed, pid, value))
    m.plugin("randomize_patch", [0, 1])       # NULL patch must be ignored
    report.check(not out_of_range and len(m.violations) == before and touched,
                 "200 seeds: %d parameters randomized, every value inside its declared range"
                 % len(touched), str(out_of_range[:3]))
    # A randomized patch must still make sound.
    quiet = 0
    for seed in range(12):
        m.patch_values = {}
        m.apply_defaults(voices)
        m.patch_sets = []
        m.plugin("randomize_patch", [m.host_patch, 1000 + seed])
        for pid, has_value, value, source in m.patch_sets:
            m.set_param(voices, pid, value)
        m.note_on(voices[0], 60, 100)
        st = stats([m.render(voices[0]) for _ in range(160)])
        m.note_off(voices[0], 60)
        m.plugin("voice_reset", [voices[0]])
        if not (st["finite"] and st["rms"] > 0.002 and st["peak"] < 0.999):
            quiet += 1
            report.info("seed %d: rms=%.4f peak=%.4f" % (1000 + seed, st["rms"], st["peak"]))
    report.check(quiet == 0, "12 randomized patches all render audible, unclipped sound")
    m.patch_values = {}
    m.apply_defaults(voices)
