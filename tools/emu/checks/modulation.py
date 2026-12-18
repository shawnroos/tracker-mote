import math
import mote_params
import os
import struct
from emu.abi import ARENA_SIZE, BLOCK_SIZE, UC_HOOK_BLOCK, mote_targets
from emu.machine import Machine
from emu.signal import estimate_frequency, flatten, relative_difference, stats


MOD_REFERENCE_SCENE = {
    "LFO 1 Rate": 3.0, "LFO 1 Dest": 1.0, "LFO 1 Depth": 0.3,
    "LFO 2 Rate": 5.0, "LFO 2 Shape": 5.0, "LFO 2 Sync": 1.0, "LFO 2 Retrig": 0.0,
    "LFO 2 Dest": 4.0, "LFO 2 Depth": 0.1,
    "Env 1 Attack": 0.05, "Env 1 Decay": 0.3, "Env 1 Sustain": 0.5,
    "Env 1 Size": 0.2, "Env 1 Density": -0.2,
    "Env 2 Decay": 0.2, "Env 2 Texture": 0.3,
}


def check_reference(mod_reference_path, play, report, results, violations):
    # 9. The ARM binary against the natively compiled engine, modulation on.
    if mod_reference_path and os.path.exists(mod_reference_path):
        out, _ = play(MOD_REFERENCE_SCENE, [("on", 60), ("render", 200)])
        emu = []
        for k in range(200):
            left = out[k * 256:k * 256 + 128]
            right = out[k * 256 + 128:k * 256 + 256]
            for i in range(BLOCK_SIZE):
                emu.append(left[i])
                emu.append(right[i])
        raw = open(mod_reference_path, "rb").read()
        ref = struct.unpack("<%df" % (len(raw) // 4), raw)
        n = min(len(ref), len(emu))
        ea = sum(a * a for a in ref[:n])
        eb = sum(b * b for b in emu[:n])
        dot = sum(a * b for a, b in zip(ref[:n], emu[:n]))
        corr = dot / math.sqrt(ea * eb) if ea > 0 and eb > 0 else 0.0
        ratio = math.sqrt(eb / ea) if ea > 0 else 0.0
        maxdiff = max(abs(a - b) for a, b in zip(ref[:n], emu[:n]))
        report.check(n == 2 * BLOCK_SIZE * 200 and len(ref) == n and corr > 0.98
                     and 0.97 < ratio < 1.03,
                     "ARM binary matches the natively compiled engine with every modulation "
                     "source routed: correlation %.6f, level ratio %.4f, max sample "
                     "difference %.2e over %d samples" % (corr, ratio, maxdiff, n))
        results["native_match_modulated"] = {"correlation": corr, "ratio": ratio,
                                             "max_diff": maxdiff}
    else:
        report.fail("no native reference render of the modulated scene (--mod-reference)")

    report.check(not violations, "no memory-safety violation or forbidden host call in the "
                 "modulation scenes", "; ".join(violations[:4]))


def check_controls(held, names, path, play, report):
    # 7. Each of the 30 modulation parameters does something. Scenes are
    #    built so the parameter under test matters.
    lfo_scene = {"Rate": 3.0, "Dest": 1.0, "Depth": 0.5}
    lfo_tweaks = [("Rate", 9.0, held), ("Shape", 3.0, held), ("Sync", 1.0, held),
                  ("Retrig", 0.0, [("tick", 60)] + held), ("Dest", 2.0, held),
                  ("Depth", -0.5, held)]
    env_scene = {"Attack": 0.05, "Decay": 0.3, "Sustain": 0.5, "Pitch": 0.3}
    released = [("on", 60), ("render", 30), ("off", 60), ("render", 60)]
    env_tweaks = [("Attack", 1.0, held), ("Decay", 0.02, held), ("Sustain", 1.0, held),
                  ("Release", 0.02, released), ("Position", 0.4, held), ("Size", 0.4, held),
                  ("Texture", 0.3, held), ("Pitch", -0.3, held), ("Density", 0.4, held)]
    weak = []
    tested = 0
    for prefix, scene, tweaks in (("LFO 1 ", lfo_scene, lfo_tweaks),
                                  ("LFO 2 ", lfo_scene, lfo_tweaks),
                                  ("Env 1 ", env_scene, env_tweaks),
                                  ("Env 2 ", env_scene, env_tweaks)):
        named = {prefix + k: v for k, v in scene.items()}
        for key, value, script in tweaks:
            extra = {"Amp Release": 2.0} if key == "Release" else {}
            a, _ = play(dict(named, **extra), script)
            b, _ = play(dict(named, **extra, **{prefix + key: value}), script)
            diff = relative_difference(a, b)
            tested += 1
            if not diff > 0.02:
                weak.append("%s%s (%.3f)" % (prefix, key, diff))
    report.check(not weak and tested == mote_params.PARAM_COUNT - mote_params.V010_PARAM_COUNT,
                 "all %d modulation parameters measurably change the output" % tested,
                 "no effect: " + ", ".join(weak))

    # 8. What the screen shows for the two parameters whose unit depends on
    #    another parameter.
    d = Machine(path)
    d.create_metadata()
    shown = {}
    d.patch_values[names["LFO 1 Sync"]] = 0.0
    shown["rate free"] = d.format_param(names["LFO 1 Rate"], 1.0)
    d.patch_values[names["LFO 1 Sync"]] = 1.0
    shown["rate synced"] = d.format_param(names["LFO 1 Rate"], 1.0)
    shown["rate synced max"] = d.format_param(names["LFO 1 Rate"], 40.0)
    shown["rate synced min"] = d.format_param(names["LFO 1 Rate"], 0.02)
    d.patch_values[names["LFO 2 Dest"]] = 4.0
    shown["depth pitch"] = d.format_param(names["LFO 2 Depth"], 0.5)
    d.patch_values[names["LFO 2 Dest"]] = 1.0
    shown["depth position"] = d.format_param(names["LFO 2 Depth"], 0.5)
    shown["env pitch"] = d.format_param(names["Env 2 Pitch"], -0.25)
    shown["env size"] = d.format_param(names["Env 1 Size"], 1.0)
    shown["dest"] = "/".join(d.format_param(names["LFO 1 Dest"], float(i)) for i in range(6))
    shown["shape"] = "/".join(d.format_param(names["LFO 1 Shape"], float(i)) for i in range(6))
    want = {"rate free": "1.00 Hz", "rate synced": "1/4", "rate synced max": "1/32",
            "rate synced min": "8 bars", "depth pitch": "+12.0 st", "depth position": "+50 %",
            "env pitch": "-6.0 st", "env size": "+100 %",
            "dest": "Off/Position/Size/Texture/Pitch/Density",
            "shape": "Sine/Triangle/Saw/Square/S&H/Smooth Rnd"}
    report.check(shown == want and not d.violations,
                 "value strings: Rate reads %r free and %r synced; a depth reads %r on Pitch "
                 "and %r elsewhere; destinations %s"
                 % (shown["rate free"], shown["rate synced"], shown["depth pitch"],
                    shown["depth position"], shown["dest"]),
                 "got %r" % {k: v for k, v in shown.items() if want[k] != v})


def check_idle_cost(free_run, names, path, report, results):
    # 6. What voice_tick_idle costs, and that it stays off the forbidden list.
    d = Machine(path)
    d.create_metadata()
    dv = d.create_voice(0)
    d.apply_defaults([dv])
    for name, value in free_run.items():
        d.set_param([dv], names[name], value)
    d.set_param([dv], names["LFO 2 Retrig"], 0.0)
    d.instructions = 0
    d.count_instructions = True
    hook = d.uc.hook_add(UC_HOOK_BLOCK, d._on_block, begin=d.arena_base,
                         end=d.arena_base + ARENA_SIZE)
    d.uc.ctl_flush_tb()
    for _ in range(64):
        d.tick_idle(dv)
    d.uc.hook_del(hook)
    d.uc.ctl_flush_tb()
    d.count_instructions = False
    per_tick = d.instructions / 64.0
    results["tick_idle_instructions"] = per_tick
    report.check(per_tick < 400 and not d.is_active(dv) and not d.violations
                 and not d.forbidden_calls,
                 "voice_tick_idle with both LFOs free-running: %.0f instructions per call, "
                 "the voice stays inactive (idle sleep is unaffected), no host call"
                 % per_tick, "; ".join(d.violations[:2] + d.forbidden_calls[:2]))


def check_phase(held, play, report):
    # 4. Tempo sync. A square LFO on Pitch: the render only depends on which
    #    block the LFO flips in, so two LFOs at the same rate render the same.
    square = {"LFO 1 Shape": 3.0, "LFO 1 Dest": 4.0, "LFO 1 Depth": 0.25}
    long_note = [("on", 60), ("render", 200)]
    def synced(bpm):
        return play(dict(square, **{"LFO 1 Sync": 1.0, "LFO 1 Rate": 1.0}),
                    [("tempo", bpm)] + long_note)[0]
    def free(hz, bpm=120.0):
        return play(dict(square, **{"LFO 1 Rate": hz}), [("tempo", bpm)] + long_note)[0]
    at_120, at_60, free_2, free_1 = synced(120.0), synced(60.0), free(2.0), free(1.0)
    report.check(at_120 == free_2 and at_60 == free_1 and at_120 != at_60,
                 "LFO Sync = Tempo, Rate at 1/4: at 120 BPM it renders exactly like a free "
                 "2 Hz LFO, at 60 BPM exactly like a free 1 Hz LFO (tempo taken from the "
                 "voice context)",
                 "120 BPM vs 2 Hz: %.3f, 60 BPM vs 1 Hz: %.3f, 120 vs 60 BPM: %.3f"
                 % (relative_difference(free_2, at_120), relative_difference(free_1, at_60),
                    relative_difference(at_120, at_60)))
    report.check(free(2.0, 60.0) == free_2 and free(2.0, 240.0) == free_2,
                 "LFO Sync = Free: the tempo does not change the render")

    # 5. Retrigger vs free-running, through silence. 86 blocks = 0.25 s: a
    #    quarter cycle of a 1 Hz LFO.
    sweep = {"LFO 1 Rate": 1.0, "LFO 1 Dest": 1.0, "LFO 1 Depth": 0.5, "Position": 0.5}
    free_run = dict(sweep, **{"LFO 1 Retrig": 0.0})
    direct, _ = play(free_run, held)
    ticked, dm = play(free_run, [("tick", 86)] + held)
    idled, _ = play(free_run, [("idle", 86)] + held)
    half_ticked, _ = play(free_run, [("tick", 43)] + held)
    report.check(direct != ticked and ticked != half_ticked,
                 "LFO Retrig = Free run: 86 voice_tick_idle calls (0.25 s of silence with "
                 "Voice Sleep off) move the LFO on, so the note that follows starts somewhere "
                 "else in the cycle (relative difference %.3f; after 43 ticks %.3f)"
                 % (relative_difference(direct, ticked), relative_difference(direct, half_ticked)))
    report.check(idled == ticked,
                 "rendering an idle voice advances the LFO exactly as voice_tick_idle does "
                 "(a host without tick-idle support gets the same result)")
    retrig_direct, _ = play(sweep, held)
    retrig_ticked, _ = play(sweep, [("tick", 86)] + held)
    report.check(retrig_direct == retrig_ticked,
                 "LFO Retrig = On note: silence before the note changes nothing, the cycle "
                 "starts with the note")
    twice, _ = play(sweep, [("on", 60), ("render", 40), ("off", 60), ("on", 62), ("render", 40)])
    twice_free, _ = play(free_run, [("on", 60), ("render", 40), ("off", 60), ("on", 62),
                                    ("render", 40)])
    report.check(twice != twice_free,
                 "a second note restarts a retriggered LFO and not a free-running one "
                 "(relative difference %.3f)" % relative_difference(twice, twice_free))
    # Synced and idle: the tick follows the tempo it is given.
    synced_free = dict(free_run, **{"LFO 1 Sync": 1.0})
    slow, _ = play(synced_free, [("tempo", 60.0), ("tick", 86), ("tempo", 120.0)] + held)
    fast, _ = play(synced_free, [("tempo", 120.0), ("tick", 43), ("tempo", 120.0)] + held)
    unticked, _ = play(synced_free, [("tempo", 120.0)] + held)
    # Not bit-identical: 86 half steps and 43 whole steps round differently.
    report.check(relative_difference(fast, slow) < 0.01 < relative_difference(fast, unticked),
                 "a tempo-synced free-running LFO ticks at the host tempo while idle: 86 "
                 "ticks at 60 BPM leave it where 43 ticks at 120 BPM do (relative difference "
                 "%.5f; against no ticks %.3f)"
                 % (relative_difference(fast, slow), relative_difference(fast, unticked)))
    return free_run


def check_routes(base, held, play, report):
    # 1. Nothing routed: the render is the 0.1.0 render, bit for bit.
    unrouted = {
        "LFO 1 Rate": 7.0, "LFO 1 Shape": 4.0, "LFO 1 Sync": 1.0, "LFO 1 Retrig": 0.0,
        "LFO 1 Depth": 1.0,                                   # Destination stays Off
        "LFO 2 Rate": 33.0, "LFO 2 Shape": 3.0, "LFO 2 Dest": 4.0,   # Depth stays 0
        "Env 1 Attack": 0.3, "Env 1 Decay": 1.0, "Env 1 Sustain": 0.9, "Env 1 Release": 3.0,
        "Env 2 Attack": 1.0, "Env 2 Sustain": 1.0,            # all depths stay 0
    }
    quiet, _ = play(unrouted, [("tempo", 97.0)] + held)
    report.check(quiet == base,
                 "nothing routed (LFOs running with Destination Off or Depth 0, envelopes "
                 "with all depths 0): %d samples bit-identical to the patch without modulation"
                 % len(base), "max difference %g" % max(abs(a - b) for a, b in zip(quiet, base)))

    # 2. Every source to every target changes the sound.
    weak = []
    table = []
    for source, make in (
            ("LFO 1", lambda t: {"LFO 1 Rate": 6.0, "LFO 1 Dest": t + 1.0, "LFO 1 Depth": 0.5}),
            ("LFO 2", lambda t: {"LFO 2 Rate": 6.0, "LFO 2 Dest": t + 1.0, "LFO 2 Depth": 0.5}),
            ("Env 1", lambda t: {"Env 1 Sustain": 1.0,
                                 "Env 1 " + mote_targets[t]: 0.5}),
            ("Env 2", lambda t: {"Env 2 Sustain": 1.0,
                                 "Env 2 " + mote_targets[t]: 0.5})):
        row = []
        for t in range(len(mote_targets)):
            other, _ = play(make(t), held)
            diff = relative_difference(base, other)
            row.append(diff)
            if not diff > 0.02:
                weak.append("%s -> %s (%.3f)" % (source, mote_targets[t], diff))
        table.append((source, row))
    for source, row in table:
        report.info("%-6s -> %s" % (source, "  ".join(
            "%s %.2f" % (mote_targets[t], row[t]) for t in range(len(row)))))
    report.check(not weak, "each of the 4 sources changes the sound through each of the 5 "
                 "targets (20 routes, relative difference from the unmodulated render above)",
                 ", ".join(weak))

    # 3. Depth sign, heard: an envelope holding Pitch an octave up or down.
    tone = {"Position": 0.5, "Pos Random": 0.0, "Jitter": 0.0, "Size": 0.08,
            "Density": 10.0, "Texture": 0.0, "Amp Attack": 0.002, "Env 1 Sustain": 1.0,
            "Env 1 Attack": 0.002}   # at its peak for the first grain
    measured = {}
    for depth in (0.5, -0.5, 0.0):
        out, _ = play(dict(tone, **{"Env 1 Pitch": depth}), [("on", 60), ("render", 16)],
                      use_sample=False)
        # flatten() lays each block out as 128 left then 128 right samples.
        left = [v for k in range(16) for v in out[k * 256:k * 256 + 128]][256:]
        expect = 261.63 * 2.0 ** (depth * 24.0 / 12.0)
        measured[depth] = (estimate_frequency(left, expect * 0.6, expect * 1.7), expect)
    cents = {d: 1200.0 * math.log2(f / e) for d, (f, e) in measured.items()}
    report.check(all(abs(c) < 35.0 for c in cents.values()),
                 "Env 1 -> Pitch on the built-in C-4 tone: depth +12 st plays %.1f Hz, -12 st "
                 "%.1f Hz, 0 %.1f Hz (expected 523.3 / 130.8 / 261.6)"
                 % (measured[0.5][0], measured[-0.5][0], measured[0.0][0]),
                 "off by %s cents" % {d: round(c) for d, c in cents.items()})


def run_modulation(path, report, meta, sample, mod_reference_path, results):
    """[7b] The two LFOs and two modulation envelopes, on the ARM binary."""
    print("\n[7b] Modulation: LFOs, envelopes, routing, tempo, idle ticking")
    pcm, channels, rate = sample
    names = {d["name"]: pid for pid, d in meta["params"].items()}
    violations = []

    def play(changes, script, use_sample=True):
        """A fresh device (same voice index, same random sequences), the
        given parameter changes, then a script of
        ("tempo", bpm) | ("tick", blocks) | ("idle", blocks) | ("on", note)
        | ("off", note) | ("render", blocks). Returns (blocks, machine)."""
        d = Machine(path)
        d.create_metadata()
        dv = d.create_voice(0)
        d.apply_defaults([dv])
        for name, value in changes.items():
            d.set_param([dv], names[name], value)
        if use_sample:
            d.set_sample(pcm, channels=channels, rate=rate, base_pitch=60, guard="after")
        out = []
        for op, arg in script:
            if op == "tempo":
                d.set_tempo(arg)
            elif op == "tick":
                for _ in range(arg):
                    if d.is_active(dv):
                        violations.append("tick_idle on an active voice in a test script")
                    d.tick_idle(dv)
            elif op == "idle":          # a host that renders idle voices
                for _ in range(arg):
                    if stats([d.render(dv)])["peak"] != 0.0:
                        violations.append("an idle voice did not render silence")
            elif op == "on":
                d.note_on(dv, arg, 100)
            elif op == "off":
                d.note_off(dv, arg)
            elif op == "render":
                out.extend(d.render(dv) for _ in range(arg))
        violations.extend(d.violations)
        violations.extend(d.forbidden_calls)
        return flatten(out), d

    held = [("on", 60), ("render", 60)]
    base, _ = play({}, held)

    check_routes(base, held, play, report)
    free_run = check_phase(held, play, report)
    check_idle_cost(free_run, names, path, report, results)
    check_controls(held, names, path, play, report)
    check_reference(mod_reference_path, play, report, results, violations)
