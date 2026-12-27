#!/usr/bin/env python3
"""Plays SKAN's presets through the actual ARM plugin, checks them, and writes
an audition WAV per preset plus an index page.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

Everything here runs the ARM binary in the emulator of tools/psyn_emu.py,
loaded the way the firmware loads a patch (PatchImpl::deserialize replayed by
psyn_emu.firmware_deserialize), with the sample the patch names taken from
the pinned Tracker CE SD-card content. Nothing is rendered by a second
implementation.

For each of the 20 presets (tools/presets.py):

  audition   the preset's own short performance, up to 4 voices.
             Checked: finite, audible, below full scale, and within the
             loudness window shared by all presets.
  no-mod     the same performance with every LFO depth and envelope depth
             set to 0, and
  control    the no-mod performance again with the notes on other voices.
             Each voice seeds its grain random generator differently, so the
             control differs from no-mod only by grain randomness. The
             modulation must change the sound (per second and band: the
             level, and how much the level moves within the second) clearly
             more than that randomness does.
  macros     each of the six macros turned fully up must change the output.

Across all patches in the bundle (the presets and the 8 older patches), one
common performance (a single C-4 held for 4 s) gives each a fingerprint:
average spectrum, how much each band fluctuates, and the loudness contour.
No two may be closer than a threshold, and no two that use the same sample
may have nearly the same parameter values.

[controls] shows that each of these checks can fail: a preset with its
modulation removed, a preset copied under another name, a preset at a
quarter of its level, and a macro pointed at a switched-off LFO.

Output: <out>/NN Name.wav, <out>/no-mod/NN Name.wav, <out>/index.html, and
a JSON file with every measurement (REPORT.md quotes it). The jobs run in
parallel, one process per preset; the output does not depend on how many.
"""

import argparse
import cmath
import html
import json
import math
import multiprocessing
import os
import struct
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_codec  # noqa: E402
import presets as preset_data  # noqa: E402
from skan_params import SPACE_PATCH_COUNT
from emu.checks.patches import resolve_patch_sample

SAMPLE_RATE = 44100
BLOCK = 128

# ---- thresholds (REPORT.md states each) --------------------------------------
PEAK_MAX = 0.90              # audition mix, linear full scale = 1.0
LOUDNESS_MIN_DB = -24.0      # gated RMS of the audition, dBFS
LOUDNESS_MAX_DB = -18.0
MOD_MIN_DB = 2.0             # modulation vs no modulation, see spectral_change()
MOD_OVER_CONTROL = 1.5       # ... and at least this many times the control's
MACRO_MIN = 0.05             # relative RMS difference a full macro must make
FINGERPRINT_MIN_DB = 2.0     # two patches closer than this are near-duplicates
PARAM_MIN = 1.0              # same sample: knob ranges that must differ in total

STANDARD = {"seconds": 5.5, "notes": [(0.0, 4.0, 60, 100)]}
MACRO_TEST = {"seconds": 1.5, "notes": [(0.0, 1.0, 60, 100)]}


# ---------------------------------------------------------------------------
# Spectral measurements, in plain Python (the emulator's venv has no numpy)
# ---------------------------------------------------------------------------
FFT_SIZE = 2048
HOP = 2205                    # one frame per 50 ms
SEGMENT = 20                  # frames per segment: 1 s
_BITREV = None
_TWIDDLE = None
_WINDOW = None
_BANDS = None


def _prepare():
    global _BITREV, _TWIDDLE, _WINDOW, _BANDS
    n = FFT_SIZE
    bits = n.bit_length() - 1
    _BITREV = [int(format(i, "0%db" % bits)[::-1], 2) for i in range(n)]
    _TWIDDLE = [cmath.exp(-2j * math.pi * k / n) for k in range(n // 2)]
    _WINDOW = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / n) for i in range(n)]
    # 20 bands, equal on a log scale from 60 Hz to 16 kHz.
    edges = [60.0 * (16000.0 / 60.0) ** (i / 20.0) for i in range(21)]
    _BANDS = []
    for lo, hi in zip(edges, edges[1:]):
        a = max(1, int(math.ceil(lo * n / SAMPLE_RATE)))
        b = max(a + 1, int(math.ceil(hi * n / SAMPLE_RATE)))
        _BANDS.append((a, min(b, n // 2)))


def fft(frame):
    n = FFT_SIZE
    x = [frame[_BITREV[i]] for i in range(n)]
    size = 2
    while size <= n:
        half = size // 2
        step = n // size
        for start in range(0, n, size):
            k = 0
            for j in range(start, start + half):
                t = _TWIDDLE[k] * x[j + half]
                x[j + half] = x[j] - t
                x[j] = x[j] + t
                k += step
        size *= 2
    return x


def band_levels(left, right):
    """[[level in dB of each of 20 bands] per 50 ms frame] of the mono sum,
    and the level of each frame in dBFS. Floors at -90 dB."""
    if _BITREV is None:
        _prepare()
    frames = []
    energies = []
    total = len(left)
    # Hann window, one-sided spectrum: a full-scale sine reads 0 dB.
    scale = 2.0 * (2.0 / FFT_SIZE) ** 2 * 2.0
    for start in range(0, total - FFT_SIZE + 1, HOP):
        spectrum = fft([0.5 * (left[start + i] + right[start + i]) * _WINDOW[i]
                        for i in range(FFT_SIZE)])
        levels = []
        frame_power = 0.0
        for a, b in _BANDS:
            power = 0.0
            for k in range(a, b):
                c = spectrum[k]
                power += c.real * c.real + c.imag * c.imag
            power *= scale
            frame_power += power
            levels.append(max(-90.0, 10.0 * math.log10(power + 1e-12)))
        frames.append(levels)
        energies.append(max(-90.0, 10.0 * math.log10(frame_power + 1e-12)))
    return frames, energies


def segments(levels):
    """Per second and band: the mean level (power average, dB) and how much
    the level moves within that second (standard deviation of the 20 frame
    levels, dB). The first says what the sound is, the second whether it is
    steady, pulsing or gated. Levels are floored at -70 dB."""
    frames, energy = levels
    out = []
    for start in range(0, len(frames) - SEGMENT + 1, SEGMENT):
        chunk = frames[start:start + SEGMENT]
        loud = max(energy[start:start + SEGMENT])
        means, moves = [], []
        for k in range(len(chunk[0])):
            values = [max(f[k], -70.0) for f in chunk]
            power = sum(10.0 ** (v / 10.0) for v in values) / SEGMENT
            means.append(max(-70.0, 10.0 * math.log10(power)))
            centre = sum(values) / SEGMENT
            moves.append(math.sqrt(sum((v - centre) ** 2 for v in values) / SEGMENT))
        out.append((loud, means, moves))
    return out


def spectral_change(a, b):
    """How differently two renders of the same performance sound, in dB:
    per second and band, the difference of the mean level plus the
    difference of the level's movement within the second, averaged over the
    seconds in which either render sounds (a frame above -60 dBFS)."""
    total = 0.0
    count = 0
    for (loud_a, mean_a, move_a), (loud_b, mean_b, move_b) in zip(segments(a), segments(b)):
        if max(loud_a, loud_b) <= -60.0:
            continue
        for k in range(len(mean_a)):
            total += abs(mean_a[k] - mean_b[k]) + abs(move_a[k] - move_b[k])
            count += 1
    return total / count if count else 0.0


def fingerprint(levels):
    """What a patch sounds like on the standard performance, independent of
    its overall level: the average spectrum (mean removed), how much each
    band fluctuates from frame to frame, and the loudness contour relative
    to its loudest frame."""
    frames, energy = levels
    loud = max(energy)
    sounding = [f for f, e in zip(frames, energy) if e > loud - 40.0]
    bands = len(frames[0])
    mean = [sum(max(f[k], -70.0) for f in sounding) / len(sounding) for k in range(bands)]
    centre = sum(mean) / bands
    spread = [math.sqrt(sum((max(f[k], -70.0) - mean[k]) ** 2 for f in sounding) / len(sounding))
              for k in range(bands)]
    contour = [max(e - loud, -60.0) for e in energy]
    return {"spectrum": [m - centre for m in mean], "fluctuation": spread, "contour": contour}


def fingerprint_distance(a, b):
    def mad(x, y):
        return sum(abs(p - q) for p, q in zip(x, y)) / len(x)
    return (mad(a["spectrum"], b["spectrum"]) + mad(a["fluctuation"], b["fluctuation"])
            + mad(a["contour"], b["contour"]))


def level_stats(left, right):
    """Peak, plain RMS and gated RMS (100 ms frames within 20 dB of the
    loudest frame: the level of the sound while it sounds, so that a preset
    with rests in its audition is not rated quieter for them)."""
    peak = 0.0
    finite = True
    frame_energy = []
    acc = 0.0
    n = 0
    total = 0.0
    frame = 4410          # 100 ms
    for l, r in zip(left, right):
        if not (math.isfinite(l) and math.isfinite(r)):
            finite = False
            continue
        peak = max(peak, abs(l), abs(r))
        e = l * l + r * r
        acc += e
        total += e
        n += 1
        if n == frame:
            frame_energy.append(acc / (2.0 * frame))
            acc = 0.0
            n = 0
    loud = max(frame_energy) if frame_energy else 0.0
    kept = [e for e in frame_energy if e > loud * 0.01]
    gated = math.sqrt(sum(kept) / len(kept)) if kept else 0.0
    rms = math.sqrt(total / (2.0 * len(left))) if left else 0.0
    return {"peak": peak, "rms": rms, "gated_rms": gated, "finite": finite,
            "gated_db": 20.0 * math.log10(gated) if gated > 0 else -120.0}


def relative_difference(a, b):
    energy = sum(v * v for v in a) or 1.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / energy)


# ---------------------------------------------------------------------------
# The emulated device
# ---------------------------------------------------------------------------
def load_emulator():
    import importlib.util
    spec = importlib.util.spec_from_file_location("psyn_emu", os.path.join(HERE, "psyn_emu.py"))
    emu = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(emu)
    return emu


MOD_DEPTHS = (["LFO %d Depth" % i for i in (1, 2)] +
              ["Env %d %s" % (i, t) for i in (1, 2) for t in preset_data.TARGET_NAMES[1:]])


class Player:
    """One emulated Tracker synth part with a patch loaded."""

    def __init__(self, emu, psyn, patch_bytes, skan_samples, ce_samples):
        self.emu = emu
        m = emu.Machine(psyn)
        self.m = m
        meta = m.create_metadata()
        self.meta = meta
        self.voices = [m.create_voice(i) for i in range(m.header.max_voices)]
        m.apply_defaults(self.voices)
        self.params = emu.firmware_params(meta)
        self.ids = {d["name"]: pid for pid, d in meta["params"].items()}
        patch, _tail = patch_codec.decode_patch(patch_bytes)
        self.patch = patch
        stored = [p["value"] for p in patch["params"]]
        self.accepted, values, self.reset = emu.firmware_deserialize(
            self.params, stored, patch["instrumentTypeId"] == m.header.type_id_play_tracker)
        self.values = list(values)
        self.problems = []
        if not self.accepted:
            self.problems.append("the firmware would reject the patch")
            self.values = [p["default"] for p in self.params]
        if self.reset:
            self.problems.append("reset on load: %s" % "; ".join(self.reset))
        if m.header.code_name == "SKAN":
            m.patch_values.update(enumerate(self.values))
            self.meta = meta = m.create_metadata()
            self.ids = {d["name"]: pid for pid, d in meta["params"].items()}
        self.engine_count = len(meta["params"])
        for pid in range(self.engine_count):
            m.set_param(self.voices, pid, self.values[pid])
        # The firmware's own switch, after the engine's parameters.
        self.voice_sleep = len(self.values) <= self.engine_count or \
            self.values[self.engine_count] != 0.0
        if m.header.code_name == "SKAN":
            self.voice_sleep = bool(m.patch_values[self.engine_count])
        self.sample_path = patch["samples"][0]["filePath"]
        local = resolve_patch_sample(self.sample_path, m.header.code_name, skan_samples, ce_samples)
        if local is None:
            # What the device does: the slot stays empty, the tone plays.
            self.problems.append("sample %s not found" % self.sample_path)
        else:
            pcm, channels, rate = emu.read_wav_pcm(local)
            m.set_sample(pcm, channels=channels, rate=rate, guard="after")

    def set(self, name, value):
        pid = self.ids[name]
        p = self.meta["params"][pid]
        value = min(max(value, p["min"]), p["max"])
        self.values[pid] = value
        self.m.set_param(self.voices, pid, value)

    def sends(self):
        """Yield depth ID, target and source for legacy and extended saves."""
        for dest in (26, 28, 34, 36, 42, 44, 50, 52):
            if self.values[dest]:
                source = ("LFO 1", "LFO 2", "Env 1", "Env 2")[(dest - 26) // 8]
                yield dest + 1, int(self.values[dest]), source
        if self.m.header.code_name == "SKAN":
            for pid in range(57, self.engine_count):
                if self.values[pid]:
                    source, target = divmod(pid - 57, 15)
                    yield pid, target + 1, ("LFO 1", "LFO 2", "Env 1", "Env 2")[source]

    def remove_modulation(self):
        if self.m.header.code_name in ("SKAN", "MOTE3"):
            for pid, target, _ in self.sends():
                if target != 15:
                    self.values[pid] = 0.0
                    self.m.set_param(self.voices, pid, 0.0)
            return
        for name in MOD_DEPTHS:
            self.set(name, 0.0)

    def macro_full(self, index):
        """Turns user macro `index` fully up, as PatchImpl does: each
        modifier adds amount * (max - min) to its parameter (half that for a
        bipolar macro, whose value runs from -100 to +100 over a range of
        200), and the result is clamped to the parameter's range. Returns
        the parameters that actually moved."""
        macro = self.patch["macros"][index]
        scale = 0.5 if macro["bipolar"] else 1.0
        moved = []
        for mod in macro["modifiers"][:macro["modifiersCount"]]:
            pid = mod["paramId"]
            p = self.meta["params"][pid]
            before = self.values[pid]
            after = min(max(before + scale * mod["amount"] * (p["max"] - p["min"]), p["min"]),
                        p["max"])
            if after != before:
                moved.append(p["name"])
                self.values[pid] = after
                self.m.notify_final(self.voices, pid, after)
        return moved

    def perform(self, play, reverse_voices=False, voice_sleep=None):
        """Plays `play` (see tools/presets.py) and returns (left, right) as
        lists of floats. Notes take the first idle voice, as long as there
        is one; otherwise the voice that has played longest. An idle voice
        is not rendered (InstrumentImpl skips it); with Voice Sleep Off it
        gets voice_tick_idle instead, as on the device."""
        m = self.m
        if voice_sleep is None:
            voice_sleep = self.voice_sleep
        m.set_tempo(float(play.get("tempo", preset_data.DEFAULT_TEMPO)))
        order = list(reversed(self.voices)) if reverse_voices else list(self.voices)
        events = []
        for start, length, note, velocity in play["notes"]:
            events.append((start, 1, note, velocity))
            events.append((start + length, 0, note, 0))
        events.sort()
        sounding = {}            # note -> voice
        started = {}             # voice -> time of its last note-on
        left, right = [], []
        blocks = int(play["seconds"] * SAMPLE_RATE / BLOCK)
        cursor = 0
        for block in range(blocks):
            now = block * BLOCK / float(SAMPLE_RATE)
            while cursor < len(events) and events[cursor][0] <= now:
                _t, on, note, velocity = events[cursor]
                cursor += 1
                if on:
                    idle = [v for v in order if not m.is_active(v) and v not in sounding.values()]
                    voice = idle[0] if idle else min(order, key=lambda v: started.get(v, -1.0))
                    for other, v in list(sounding.items()):
                        if v == voice:
                            del sounding[other]
                    sounding[note] = voice
                    started[voice] = now
                    m.note_on(voice, note, velocity)
                elif note in sounding:
                    m.note_off(sounding.pop(note), note)
            mix_l = [0.0] * BLOCK
            mix_r = [0.0] * BLOCK
            for voice in order:
                if m.is_active(voice):
                    bl, br = m.render(voice)
                    mix_l = [a + b for a, b in zip(mix_l, bl)]
                    mix_r = [a + b for a, b in zip(mix_r, br)]
                elif not voice_sleep:
                    m.tick_idle(voice)
            mix_l, mix_r = m.post_process(self.voices[0], mix_l, mix_r)
            left.extend(mix_l)
            right.extend(mix_r)
        self.problems.extend(m.violations[:2])
        return left, right


def write_wav(path, left, right):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = bytearray()
    for l, r in zip(left, right):
        data += struct.pack("<hh", int(round(max(-1.0, min(1.0, l)) * 32767.0)),
                            int(round(max(-1.0, min(1.0, r)) * 32767.0)))
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(bytes(data))


# ---------------------------------------------------------------------------
# Jobs (one process each)
# ---------------------------------------------------------------------------
def job_standard(job):
    """Fingerprint of any patch on the standard performance."""
    emu = load_emulator()
    player = Player(emu, job["psyn"], job["patch_bytes"], job["samples"], job["ce_samples"])
    left, right = player.perform(STANDARD)
    stats = level_stats(left, right)
    return {"name": job["name"], "kind": "standard", "problems": player.problems,
            "stats": stats, "fingerprint": fingerprint(band_levels(left, right)),
            "values": player.values[:player.engine_count], "sample": player.sample_path}


def job_preset(job):
    """Audition, no-mod, control and macros of one preset."""
    emu = load_emulator()
    preset = job["preset"]

    def player():
        return Player(emu, job["psyn"], job["patch_bytes"], job["samples"], job["ce_samples"])

    out = {"name": job["name"], "kind": "preset", "problems": []}
    p = player()
    out["problems"] += p.problems
    out["voice_sleep"] = p.voice_sleep
    if p.m.header.code_name in ("SKAN", "MOTE3"):
        out["routes"] = ["%s to %s (%+.0f%%)" % (source, p.m.format_param(26, target),
                                                p.values[pid] * 100)
                         for pid, target, source in p.sends() if p.values[pid]]
        out["routes"].append("Reverb %.0f%%, shimmer %.0f%%" % (p.values[15]*100, p.values[54]*100))
    left, right = p.perform(preset["play"])
    out["stats"] = level_stats(left, right)
    if job.get("wav"):
        write_wav(job["wav"], left, right)
    if job.get("check_reverb"):
        dry = player()
        dry.set("Mix" if "Mix" in dry.ids else "Reverb Mix", 0.0)
        dry_l, dry_r = dry.perform(preset["play"])
        out["reverb_change"] = relative_difference(dry_l + dry_r, left + right)
        out["problems"].extend(dry.problems)
    with_mod = band_levels(left, right)

    p = player()
    p.remove_modulation()
    left0, right0 = p.perform(preset["play"])
    if job.get("wav_nomod"):
        write_wav(job["wav_nomod"], left0, right0)
    without = band_levels(left0, right0)
    out["mod_relative"] = relative_difference(left0 + right0, left + right)
    out["mod_db"] = spectral_change(with_mod, without)

    p = player()
    p.remove_modulation()
    left1, right1 = p.perform(preset["play"], reverse_voices=True)
    out["control_db"] = spectral_change(band_levels(left1, right1), without)

    # Macros, on a short single note.
    p = player()
    base_l, base_r = p.perform(MACRO_TEST)
    base = base_l + base_r
    out["macros"] = []
    for index in range(preset_data.USER_MACROS):
        p = player()
        moved = p.macro_full(index)
        l, r = p.perform(MACRO_TEST)
        out["macros"].append({"name": p.patch["macros"][index]["name"], "moved": moved,
                              "difference": relative_difference(base, l + r),
                              "finite": all(math.isfinite(v) for v in l + r)})
    return out


REST = {"seconds": 8.0, "notes": [(0.0, 1.0, 60, 100), (5.0, 2.0, 60, 100)]}
REST_SECOND_NOTE = int(5.0 * SAMPLE_RATE)


def job_rest(job):
    """A 1 s note, then a second one 5 s after the first began, once as the
    firmware treats a patch with Voice Sleep On (an idle voice is not called
    at all) and once with Voice Sleep Off (it gets voice_tick_idle). Returns
    how much the second note differs between the two. The second note takes
    the first voice that is idle: the one that played the first note if its
    release is over, otherwise one that has been idle from the start."""
    emu = load_emulator()
    renders = []
    for sleep in (True, False):
        player = Player(emu, job["psyn"], job["patch_bytes"], job["samples"], job["ce_samples"])
        left, right = player.perform(REST, voice_sleep=sleep)
        renders.append(left[REST_SECOND_NOTE:] + right[REST_SECOND_NOTE:])
    return {"name": job["name"], "kind": "rest", "stored_sleep": player.voice_sleep,
            "difference": relative_difference(renders[0], renders[1]),
            "problems": player.problems}


def run_job(job):
    try:
        if job["kind"] == "rest":
            return job_rest(job)
        return job_preset(job) if job["kind"] == "preset" else job_standard(job)
    except Exception as e:      # a PluginFault, or a broken patch
        return {"name": job["name"], "kind": job["kind"], "error": "%s: %s" % (type(e).__name__, e)}


# ---------------------------------------------------------------------------
# Index page
# ---------------------------------------------------------------------------
def write_index(path, presets, results, summary, binary):
    e = html.escape
    rows = []
    number = 0
    for family in dict.fromkeys(p["family"] for p in presets):
        rows.append("<h2>%s</h2>" % e(family))
        for preset in presets:
            if preset["family"] != family:
                continue
            number += 1
            r = results[preset["name"]]
            file_name = "%02d %s.wav" % (number, preset["name"])
            macros = "".join(
                "<li><b>M%d %s</b>%s: %s</li>"
                % (i + 1, e(label), " (bipolar)" if bipolar else "",
                   e(", ".join("%s %+g" % (k, v) for k, v in changes.items())))
                for i, (label, bipolar, changes) in enumerate(preset["macros"]))
            if "routes" in r:
                macros = "".join("<li><b>M%d %s</b>: %s</li>" %
                                 (i + 1, e(m["name"]), e(", ".join(m["moved"])))
                                 for i, m in enumerate(r["macros"]))
            sleep = "On" if preset["sleep"] else "Off: " + e(preset.get("sleep_why", ""))
            rows.append("""
<section>
<h3>%(n)02d. %(name)s</h3>
<p>%(about)s</p>
<p><audio controls preload="none" src="%(src)s"></audio>
 <span class="small">without modulation: </span><audio controls preload="none" src="no-mod/%(src)s"></audio></p>
<table>
<tr><th>Sample</th><td><code>%(sample)s</code></td></tr>
<tr><th>Modulation</th><td>%(routing)s</td></tr>
<tr><th>Macros</th><td><ul>%(macros)s</ul></td></tr>
<tr><th>Voice Sleep</th><td>%(sleep)s</td></tr>
<tr><th>Audition</th><td>%(seconds)g s at %(tempo)g BPM, notes %(notes)s</td></tr>
<tr><th>Measured</th><td>peak %(peak).2f, level %(db).1f dBFS (gated RMS %(rms).3f); the modulation changes
the sound by %(mod).1f dB (grain randomness alone: %(ctl).1f dB; see REPORT.md for the measure)</td></tr>
</table>
</section>""" % {
                "n": number, "name": e(preset["name"]), "about": e(preset["about"]),
                "src": e(file_name).replace(" ", "%20"), "sample": e(preset["sample"]),
                "routing": "<br>".join(e(line) for line in (r.get("routes") or preset_data.routing(preset))),
                "macros": macros, "sleep": sleep,
                "seconds": preset["play"]["seconds"],
                "tempo": preset["play"].get("tempo", preset_data.DEFAULT_TEMPO),
                "notes": e(", ".join(str(n[2]) for n in preset["play"]["notes"])),
                "peak": r["stats"]["peak"], "db": r["stats"]["gated_db"],
                "rms": r["stats"]["gated_rms"], "mod": r["mod_db"], "ctl": r["control_db"]})
    page = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>%(title)s presets: audition</title>
<style>
body { font: 15px/1.45 -apple-system, "Segoe UI", sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; color: #222; }
h2 { margin-top: 2.5rem; border-bottom: 1px solid #ccc; }
section { margin: 1.5rem 0; }
table { border-collapse: collapse; }
th { text-align: left; vertical-align: top; padding: 2px 12px 2px 0; white-space: nowrap; font-weight: 600; }
td { padding: 2px 0; }
ul { margin: 0; padding-left: 1.1rem; }
audio { height: 28px; vertical-align: middle; }
.small { color: #666; font-size: 13px; }
</style></head><body>
<h1>%(title)s presets: audition</h1>
<p>%(count)d presets, each played through the emulated <code>%(binary)s</code> (the ARM binary that ships)
with the Tracker CE sample it names. The second player of each preset is the same performance with
every LFO and envelope depth set to 0, to hear what the modulation does. Notes are MIDI numbers; 60
is the note the Tracker shows as C5. %(summary)s</p>
<p class="small">These files are what the engine computes, not a recording of a Tracker: the device's
own mixer, effects and output stage are not in them.</p>
%(rows)s
</body></html>
""" % {"binary": e(binary), "title": e(os.path.splitext(binary)[0]), "count": len(presets), "summary": e(summary), "rows": "\n".join(rows)}
    if any("routes" in r for r in results.values()):
        page = page.replace(
            "every LFO and envelope depth", "every non-amplitude modulation depth")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--psyn", required=True)
    parser.add_argument("--patches", required=True, help="directory of the bundle's .patch files")
    parser.add_argument("--samples", required=True, help="the bundle's own samples (SKAN/)")
    parser.add_argument("--ce-samples", required=True,
                        help="sd-card/System/Synths/Samples of the pinned tracker-ce")
    parser.add_argument("--out", required=True, help="directory for the WAVs and index.html")
    parser.add_argument("--json", required=True, help="write every measurement here")
    parser.add_argument("--jobs", type=int, default=0, help="processes (default: CPU count, max 8)")
    parser.add_argument("--only", help="only the presets whose name contains this, without "
                        "the cross-patch checks, the controls and the index (for tuning, "
                        "and for tools/mutants.py)")
    args = parser.parse_args()

    emu = load_emulator()
    report = emu.Report()
    space = os.path.basename(args.psyn) in ("SKAN.psyn", "MOTE3.psyn")
    presets = preset_data.PRESETS
    if space:
        import space_sounds
        presets = presets + space_sounds.PRESETS
    names = sorted(n[:-6] for n in os.listdir(args.patches) if n.endswith(".patch"))
    patch_bytes = {n: open(os.path.join(args.patches, n + ".patch"), "rb").read() for n in names}
    common = {"psyn": args.psyn, "samples": args.samples, "ce_samples": args.ce_samples}

    print("\n[14] Presets played through the plugin with the Tracker CE samples they name")
    missing = [p["name"] for p in presets if p["name"] not in patch_bytes]
    report.check(not missing and len(presets) == (SPACE_PATCH_COUNT - 8 if space else 20),
                 "%d presets defined, each with a .patch in the bundle (%d patches in all)"
                 % (len(presets), len(names)), "missing: %s" % missing)
    if missing:
        return finish(report)

    jobs = []
    number = 0
    for family in dict.fromkeys(p["family"] for p in presets):
        for preset in presets:
            if preset["family"] != family:
                continue
            number += 1
            if args.only and args.only.lower() not in preset["name"].lower():
                continue
            file_name = "%02d %s.wav" % (number, preset["name"])
            jobs.append(dict(common, kind="preset", name=preset["name"], preset=preset,
                             patch_bytes=patch_bytes[preset["name"]],
                             check_reverb=space and preset in space_sounds.ADDITIONS,
                             wav=os.path.join(args.out, file_name),
                             wav_nomod=os.path.join(args.out, "no-mod", file_name)))
    for name in ([] if args.only else names):
        jobs.append(dict(common, kind="standard", name=name, patch_bytes=patch_bytes[name]))

    # ---- what INSTALL.md says about a card without the CE samples, and why
    # ---- the free-running presets are saved with Voice Sleep Off -----------
    without_ce = os.path.join(os.path.dirname(os.path.abspath(args.json)), "no-ce-samples")
    os.makedirs(without_ce, exist_ok=True)
    extras = []
    if not args.only:
        extras.append(dict(common, kind="standard", name="no CE samples: Glass Rain",
                           patch_bytes=patch_bytes["Glass Rain"], ce_samples=without_ce))
        for preset in presets:
            extras.append(dict(common, kind="rest", name=preset["name"],
                               patch_bytes=patch_bytes[preset["name"]]))
    jobs += extras

    # ---- controls: inputs that must fail ----------------------------------
    victim = presets[0]
    patch, tail = patch_codec.decode_patch(patch_bytes[victim["name"]])
    quiet = json.loads(json.dumps(patch))
    quiet["params"][21]["value"] = patch["params"][21]["value"] * 0.25      # Volume
    jobs.append(dict(common, kind="preset", name="control: quiet", preset=victim,
                     patch_bytes=patch_codec.encode_patch(quiet, tail)))
    flat = json.loads(json.dumps(patch))
    depths = (27, 29, 35, 37, 45, 51, 53) if space else (
        (27, 33) + tuple(range(38, 43)) + tuple(range(47, 52)))
    for index in depths:
        flat["params"][index]["value"] = 0.0
    dead = flat["macros"][0]
    dead["modifiersCount"] = 1
    dead["modifiers"][0] = {"paramId": 27, "amount": 0.0}                    # nothing at all
    flat["params"][26]["value"] = 0.0                                        # LFO 1 Dest Off
    flat["macros"][1]["modifiersCount"] = 1
    flat["macros"][1]["modifiers"][0] = {"paramId": 27, "amount": 0.5}       # depth of an Off LFO
    jobs.append(dict(common, kind="preset", name="control: no modulation", preset=victim,
                     patch_bytes=patch_codec.encode_patch(flat, tail)))
    copy = json.loads(json.dumps(patch))
    copy["params"][21]["value"] = patch["params"][21]["value"] * 0.9
    jobs.append(dict(common, kind="standard", name="control: copy",
                     patch_bytes=patch_codec.encode_patch(copy, tail)))
    if args.only:
        jobs = [job for job in jobs if not job["name"].startswith("control:")]

    workers = args.jobs or min(8, os.cpu_count() or 1)
    with multiprocessing.Pool(workers) as pool:
        done = pool.map(run_job, jobs, chunksize=1)
    results = {(r["kind"], r["name"]): r for r in done}
    errors = [r for r in done if "error" in r]
    for r in errors:
        report.fail("%s: %s" % (r["name"], r["error"]))
    if errors:
        return finish(report)

    # ---- per preset --------------------------------------------------------
    print("        level: gated RMS of the audition. Modulation: the audition against the same "
          "performance with every\n        depth at 0; per second and each of 20 bands, the "
          "change of the mean level plus the change of the level's\n        movement within "
          "the second, averaged, in dB. Grain randomness: the same measure between two "
          "depth-0\n        performances that differ only in the grain random sequence.")
    by_preset = {}
    for family in dict.fromkeys(p["family"] for p in presets):
        for preset in presets:
            r = results.get(("preset", preset["name"]))
            if preset["family"] != family or r is None:
                continue
            by_preset[preset["name"]] = r
            if space and preset in space_sounds.ADDITIONS:
                amount = r["reverb_change"]
                report.check(amount >= .10, "%s: reverb vs dry relative difference %.3f"
                             % (preset["name"], amount))
            s = r["stats"]
            sound = (s["finite"] and not r["problems"] and s["gated_rms"] > 0.01)
            report.check(
                sound and s["peak"] < PEAK_MAX
                and LOUDNESS_MIN_DB <= s["gated_db"] <= LOUDNESS_MAX_DB,
                "%-15s %-22s peak %.2f  level %5.1f dBFS  (%g s, %d notes, Voice Sleep %s)"
                % (preset["name"], preset["sample"].split("/")[1][:-4], s["peak"], s["gated_db"],
                   preset["play"]["seconds"], len(preset["play"]["notes"]),
                   "On" if r["voice_sleep"] else "Off"),
                "; ".join(r["problems"]) or "outside peak < %.2f, %.0f..%.0f dBFS"
                % (PEAK_MAX, LOUDNESS_MIN_DB, LOUDNESS_MAX_DB))
            report.check(
                r["mod_db"] >= MOD_MIN_DB and r["mod_db"] >= MOD_OVER_CONTROL * r["control_db"],
                "    modulation changes the sound by %4.1f dB (grain randomness alone: %4.1f dB; "
                "sample-wise difference %.2f)" % (r["mod_db"], r["control_db"], r["mod_relative"]),
                "need >= %.1f dB and >= %.1f x the control" % (MOD_MIN_DB, MOD_OVER_CONTROL))
            weak = [m for m in r["macros"]
                    if m["difference"] < MACRO_MIN or not m["finite"] or not m["moved"]]
            report.check(
                not weak,
                "    6 macros, each changes the sound when fully up: %s"
                % ", ".join("%s %.2f" % (m["name"], m["difference"]) for m in r["macros"]),
                "no effect: %s" % ", ".join(m["name"] for m in weak))
    if by_preset:
        levels = [r["stats"]["gated_db"] for r in by_preset.values()]
        peaks = [r["stats"]["peak"] for r in by_preset.values()]
        rms = [r["stats"]["gated_rms"] for r in by_preset.values()]
        summary = ("Level across the %d presets: gated RMS %.3f to %.3f (%.1f to %.1f dBFS, a "
                   "spread of %.1f dB); highest peak %.2f."
                   % (len(levels), min(rms), max(rms), min(levels), max(levels),
                      max(levels) - min(levels), max(peaks)))
        report.info(summary)
    else:
        summary = ""

    if args.only:
        return finish(report)

    lost = results[("standard", "no CE samples: Glass Rain")]
    normal = results[("standard", "Glass Rain")]
    apart = fingerprint_distance(lost["fingerprint"], normal["fingerprint"])
    report.check(lost["problems"] == ["sample OXIDE/Tex_GlassShimmer.wav not found"]
                 and lost["stats"]["finite"] and lost["stats"]["gated_rms"] > 0.01
                 and apart > FINGERPRINT_MIN_DB,
                 "on a card without the CE samples, Glass Rain still loads; its slot stays "
                 "empty and the built-in tone plays through the preset (level %.1f dBFS, "
                 "%.1f dB from its real sound)" % (lost["stats"]["gated_db"], apart),
                 "; ".join(lost["problems"]))
    rests = [results[("rest", p["name"])] for p in presets]
    moved = [r for r in rests if r["difference"] > 0.05]
    report.check(sorted(r["name"] for r in moved) == sorted(p["name"] for p in presets
                                                            if not p["sleep"])
                 and all(not r["stored_sleep"] for r in moved),
                 "a second note, 5 s after a first one of 1 s, depends on Voice Sleep in "
                 "exactly the %d presets saved with it Off: %s. In the other %d it is "
                 "identical, sample for sample, whether the idle voice is ticked or not"
                 % (len(moved), ", ".join("%s %.2f" % (r["name"], r["difference"]) for r in moved),
                    len(rests) - len(moved)),
                 "differs in: %s" % ", ".join("%s %.3f" % (r["name"], r["difference"])
                                              for r in rests if r["difference"] > 0.0))
    report.check(all(r["difference"] == 0.0 for r in rests if r not in moved),
                 "(the %d differences are exactly 0)" % (len(rests) - len(moved)))

    # ---- near-duplicates ---------------------------------------------------
    print("\n[15] No two patches are near-duplicates (all %d: the presets and the older "
          "patches)" % len(names))
    standard = {n: results[("standard", n)] for n in names}
    silent = [n for n, r in standard.items() if r["stats"]["gated_rms"] <= 0.003 or r["problems"]]
    report.check(not silent, "every patch sounds on the common performance (one C-4, MIDI 60, "
                 "held 4 s)", "silent or faulty: %s" % silent)
    pairs = []
    spans = [(p["min"], p["max"], p["is_enum"])
             for _pid, p in sorted(plugin_params(emu, args.psyn).items())]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ra, rb = standard[a], standard[b]
            knobs = 0.0
            for (lo, hi, is_enum), x, y in zip(spans, ra["values"], rb["values"]):
                knobs += (1.0 if x != y else 0.0) if is_enum else abs(x - y) / (hi - lo)
            pairs.append((fingerprint_distance(ra["fingerprint"], rb["fingerprint"]), knobs,
                          ra["sample"] == rb["sample"], a, b))
    closest = min(pairs)
    report.check(closest[0] >= FINGERPRINT_MIN_DB,
                 "sound: the closest pair is %s / %s, %.1f dB apart (average spectrum + band "
                 "fluctuation + loudness contour; threshold %.1f dB)"
                 % (closest[3], closest[4], closest[0], FINGERPRINT_MIN_DB))
    new_names = {p["name"] for p in presets}
    closest_new = min(p for p in pairs if p[3] in new_names or p[4] in new_names)
    report.info("closest pair that includes a preset: %s / %s, %.1f dB apart, "
                "%.1f knob ranges, %s" % (closest_new[3], closest_new[4], closest_new[0],
                                         closest_new[1], "same sample" if closest_new[2]
                                         else "different samples"))
    same = [p for p in pairs if p[2]]
    nearest = min(same, key=lambda p: p[1])
    report.check(nearest[1] >= PARAM_MIN,
                 "parameters: of the %d pairs on the same sample, the closest is %s / %s: their "
                 "values differ by %.1f full knob ranges in total (threshold %.1f), and they "
                 "sound %.1f dB apart"
                 % (len(same), nearest[3], nearest[4], nearest[1], PARAM_MIN, nearest[0]))
    single = [standard[p["name"]]["stats"]["gated_db"] for p in presets]
    report.info("for reference, the presets on that single note: %.1f to %.1f dBFS"
                % (min(single), max(single)))
    for p in presets:
        by_preset[p["name"]]["single_note_db"] = standard[p["name"]]["stats"]["gated_db"]
    overall = min(pairs, key=lambda p: p[1])
    report.info("closest parameter values of any pair: %s / %s, %.1f knob ranges (%s)"
                % (overall[3], overall[4], overall[1],
                   "same sample" if overall[2] else "different samples"))

    # ---- controls ------------------------------------------------------------
    print("\n[controls] each check above must be able to fail")
    q = results[("preset", "control: quiet")]
    report.check(q["stats"]["gated_db"] < LOUDNESS_MIN_DB,
                 "%s at a quarter of its Volume: level %.1f dBFS, outside the window"
                 % (victim["name"], q["stats"]["gated_db"]))
    f = results[("preset", "control: no modulation")]
    report.check(f["mod_db"] < MOD_MIN_DB,
                 "%s with every depth at 0: modulation changes the sound by %.1f dB, below "
                 "%.1f" % (victim["name"], f["mod_db"], MOD_MIN_DB))
    report.check(not f["macros"][0]["moved"] and f["macros"][0]["difference"] < MACRO_MIN
                 and f["macros"][1]["moved"] and f["macros"][1]["difference"] < MACRO_MIN,
                 "a macro with amount 0, and a macro on the depth of a switched-off LFO: "
                 "difference %.2f and %.2f, both counted as no effect"
                 % (f["macros"][0]["difference"], f["macros"][1]["difference"]))
    c = results[("standard", "control: copy")]
    d = fingerprint_distance(c["fingerprint"], standard[victim["name"]]["fingerprint"])
    report.check(d < FINGERPRINT_MIN_DB,
                 "%s copied at 90 %% Volume: %.2f dB from the original, flagged as a "
                 "near-duplicate" % (victim["name"], d))

    os.makedirs(args.out, exist_ok=True)
    write_index(os.path.join(args.out, "index.html"), presets, by_preset, summary, os.path.basename(args.psyn))
    print("\n        %d audition WAVs, their no-modulation twins and index.html written to %s"
          % (len(by_preset), os.path.relpath(args.out)))
    with open(args.json, "w") as out:
        json.dump({
            "summary": summary,
            "presets": {n: {k: v for k, v in r.items() if k != "kind"}
                        for n, r in by_preset.items()},
            "closest_sound": closest, "closest_same_sample": nearest,
            "closest_with_preset": closest_new,
            "closest_params": overall,
            "rest": {r["name"]: r for r in rests},
        }, out, indent=1, sort_keys=True)
    return finish(report)


def plugin_params(emu, psyn):
    """{id: parameter metadata} as the plugin reports it."""
    m = emu.Machine(psyn)
    return m.create_metadata()["params"]


def finish(report):
    print("\n%s (%d failure%s)" % ("PRESET CHECKS FAILED" if report.failures
                                  else "PRESET CHECKS PASSED", report.failures,
                                  "" if report.failures == 1 else "s"))
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main())
