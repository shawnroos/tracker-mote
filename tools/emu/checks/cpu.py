import os
from emu.abi import ARENA_SIZE, BLOCK_SIZE, MIDI_PITCH_BEND, SAMPLE_RATE, UC_HOOK_BLOCK
from emu.machine import Machine
from emu.signal import lcg


def library_ranges(map_path):
    """[(start, end, 'libc_nano.a(lib_a-memmove.o)')] for every piece of code
    the linker took from a library archive rather than from the plugin."""
    import re
    text = open(map_path, encoding="utf-8", errors="replace").read()
    text = text.split("Linker script and memory map")[-1]
    ranges = []
    pattern = re.compile(
        r"^\s*(\.text\S*)\s*\n?\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)\s+(\S+\.a\([^)]+\))",
        re.M)
    for m in pattern.finditer(text):
        start, size = int(m.group(2), 16), int(m.group(3), 16)
        if size:
            ranges.append((start, start + size, os.path.basename(m.group(4))))
    return sorted(ranges)


def instructions_per_block(m, voices, blocks=8):
    m.instructions = 0
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + ARENA_SIZE)
    m.uc.ctl_flush_tb()   # already-translated code has no hook yet
    for _ in range(blocks):
        for voice in voices:
            m.render(voice)
    m.uc.hook_del(hook)
    m.uc.ctl_flush_tb()
    m.count_instructions = False
    return m.instructions / blocks


def check_libraries(m, report, voices, sample, map_path):
    pcm, channels, rate = sample
    meta = m.metadata
    if map_path:
        print("\n[11b] Which code runs on the audio path")
        ranges = library_ranges(map_path)
        m.coverage = {}
        hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                             end=m.arena_base + ARENA_SIZE)
        m.uc.ctl_flush_tb()
        m.apply_defaults(voices)
        cov_rng = lcg(77)
        for step in range(400):
            v = voices[step % len(voices)]
            kind = next(cov_rng) % 8
            if kind == 0:
                m.note_on(v, 36 + next(cov_rng) % 60, 1 + next(cov_rng) % 127)
            elif kind == 1:
                m.note_off(v, 36 + next(cov_rng) % 60)
            elif kind == 2:
                pid = next(cov_rng) % len(meta["params"])
                p = meta["params"][pid]
                m.set_param(voices, pid, p["min"] + (p["max"] - p["min"]) * (next(cov_rng) % 1000) / 999.0)
            elif kind == 3:
                m.midi(v, MIDI_PITCH_BEND, pitch_bend=(next(cov_rng) % 16384) - 8192)
            elif kind == 4 and step % 50 == 4:
                m.set_sample(None if step % 100 == 4 else pcm, channels=channels, rate=rate)
            elif kind == 5:
                m.set_tempo(40.0 + next(cov_rng) % 200)
            block = m.render(v)
            if m.api.get("voice_render_post_process"):
                m.post_process(voices[0], *block)
            if not m.is_active(v):
                m.tick_idle(v)
        m.uc.hook_del(hook)
        m.uc.ctl_flush_tb()
        coverage, m.coverage = m.coverage, None

        def libraries(offsets):
            found = set()
            for offset in offsets:
                for start, end, origin in ranges:
                    if start <= offset < end:
                        found.add(origin.split("(")[1].rstrip(")").replace("lib_a-", "").replace(".o", ""))
            return sorted(found)
        render_blocks = coverage.get("voice_render_audio", set()) | \
            coverage.get("voice_is_active", set()) | coverage.get("voice_tick_idle", set()) | \
            coverage.get("voice_render_post_process", set())
        report.check(len(render_blocks) > 100 and not libraries(render_blocks),
                     "voice_render_audio, voice_tick_idle and voice_is_active: %d distinct code blocks executed "
                     "over 400 randomized steps, none inside a runtime library (%d library "
                     "code ranges checked) - the render path calls no libc, libm or libgcc"
                     % (len(render_blocks), len(ranges)),
                     "library code executed: %s" % libraries(render_blocks))
        event_blocks = coverage.get("voice_on_midi_event", set()) | \
            coverage.get("voice_on_param_change", set())
        event_libs = libraries(event_blocks)
        pure = {"memcpy-stub", "memcmp", "memmove", "memset"}
        report.check(set(event_libs) <= pure,
                     "MIDI and parameter-change calls: %d code blocks; library code reached: %s "
                     "(pure memory routines used by the SDK's own optional<> and note-stack "
                     "types; no allocator, maths library or 64-bit/double helper)"
                     % (len(event_blocks), ", ".join(event_libs) or "none"),
                     "unexpected: %s" % sorted(set(event_libs) - pure))
        for voice in voices:
            m.plugin("voice_reset", [voice])
        m.set_sample(pcm, channels=channels, rate=rate, guard="after")
        m.apply_defaults(voices)


def check_stack(m, report, voices, sample, cpu_baseline, results):
    pcm, channels, rate = sample
    names = m.param_ids()
    # Stack used by the calls the audio interrupt makes, against the same
    # measurement on the known-good baseline engine.
    def render_stack(machine, vlist, prepare):
        prepare()
        for voice in vlist:
            machine.note_on(voice, 60, 110)
        machine.reset_stack_watermark()
        for _ in range(150):
            for voice in vlist:
                machine.render(voice)
        for voice in vlist:
            machine.note_off(voice, 60)
        used = machine.stack_high_water()
        for voice in vlist:
            machine.plugin("voice_reset", [voice])
        return used
    dense = {"Density": 120.0, "Size": 0.25, "Cutoff": 2000.0, "Jitter": 1.0,
             "Size Random": 1.0, "Direction": 2.0}
    def prepare_with(sample_bytes, sample_channels):
        def prepare():
            m.apply_defaults(voices)
            for name, value in dense.items():
                m.set_param(voices, names[name], value)
            m.set_sample(sample_bytes, channels=sample_channels, rate=rate, guard="after")
        return prepare
    stereo_pcm = b"".join(pcm[i:i + 2] * 2 for i in range(0, min(len(pcm), 40000), 2))
    stacks = {
        "mono sample": render_stack(m, voices[:1], prepare_with(pcm, 1)),
        "stereo sample": render_stack(m, voices[:1], prepare_with(stereo_pcm, 2)),
        "3-channel sample": render_stack(m, voices[:1], prepare_with(stereo_pcm[:39996], 3)),
        "no sample": render_stack(m, voices[:1], prepare_with(None, 1)),
    }
    skan_stack = max(stacks.values())
    results["render_stack_bytes"] = stacks
    report.info("render-path stack: " + ", ".join("%s %d" % kv for kv in stacks.items()) + " bytes")
    if cpu_baseline:
        b = Machine(cpu_baseline)
        b.create_metadata()
        bv = [b.create_voice(0)]
        b.apply_defaults(bv)
        base_stack = render_stack(b, bv, lambda: None)
        results["render_stack_baseline"] = base_stack
        report.check(skan_stack <= 1.5 * base_stack,
                     "render-path stack peaks at %d bytes; the SDK's %s uses %d on the same "
                     "calls (limit 1.5 x)" % (skan_stack, b.header.code_name, base_stack))
    m.set_sample(pcm, channels=channels, rate=rate, guard="after")
    m.apply_defaults(voices)


def classic_scenes(count):
    return [
        ("default patch, 1 voice", {}, 1),
        ("default patch, %d voices" % count, {}, count),
        # Routed so that the grain load stays that of the default patch: the
        # difference from the first line is the cost of the modulation.
        ("default patch + 2 LFOs + 2 envelopes routed, 1 voice",
         {"LFO 1 Rate": 5.0, "LFO 1 Dest": 1.0, "LFO 1 Depth": 0.3,
          "LFO 2 Rate": 9.0, "LFO 2 Shape": 5.0, "LFO 2 Sync": 1.0, "LFO 2 Dest": 3.0,
          "LFO 2 Depth": 0.2,
          "Env 1 Sustain": 1.0, "Env 1 Position": 0.1, "Env 1 Texture": 0.1,
          "Env 2 Sustain": 1.0, "Env 2 Position": -0.1, "Env 2 Texture": -0.1}, 1),
        ("dense cloud (120 Hz, 250 ms, filter on), 1 voice",
         {"Density": 120.0, "Size": 0.25, "Cutoff": 2000.0, "Jitter": 1.0}, 1),
        ("dense cloud (120 Hz, 250 ms, filter on), %d voices" % count,
         {"Density": 120.0, "Size": 0.25, "Cutoff": 2000.0, "Jitter": 1.0}, count),
        # The same cloud with both LFOs and both envelopes routed. Density is
        # pushed up (it clamps at its maximum) and Size stays long, so the
        # grain pool is as full as it gets.
        ("dense cloud + 2 LFOs + 2 envelopes routed, %d voices" % count,
         {"Density": 120.0, "Size": 0.25, "Cutoff": 2000.0, "Jitter": 1.0,
          "LFO 1 Rate": 5.0, "LFO 1 Dest": 1.0, "LFO 1 Depth": 0.3,
          "LFO 2 Rate": 9.0, "LFO 2 Shape": 5.0, "LFO 2 Sync": 1.0, "LFO 2 Dest": 4.0,
          "LFO 2 Depth": 0.05,
          "Env 1 Sustain": 1.0, "Env 1 Size": 0.2, "Env 1 Density": 1.0, "Env 1 Position": 0.1,
          "Env 1 Texture": 0.1, "Env 1 Pitch": 0.02,
          "Env 2 Sustain": 1.0, "Env 2 Texture": 0.2, "Env 2 Size": 0.1, "Env 2 Density": 0.5,
          "Env 2 Position": -0.1, "Env 2 Pitch": -0.02}, count),
    ]


def routed_scenes(code_name, count):
    # Routed engines have two sends per source, not the classic depth
    # matrix. Keep the same baseline and grain load for comparisons.
    routed = {"LFO 1 Rate": 5.0, "LFO 2 Rate": 9.0, "LFO 2 Shape": 5.0,
              "LFO 2 Sync": 1.0, "Env 1 Sustain": 1.0, "Env 2 Sustain": 1.0}
    for source, target, dest, amount in (("LFO 1", "Position", 1, .3),
                                         ("LFO 2", "Texture", 3, .2),
                                         ("Env 1", "Position", 1, .1),
                                         ("Env 2", "Texture", 3, -.1)):
        if code_name == "SKAN":
            routed[f"{source} > {target}"] = amount
        else:
            slot = "B" if source == "Env 1" else "A"
            routed[f"{source} Dest {slot}"] = dest
            routed[f"{source} Depth {slot}"] = amount
    dense = {"Density": 120.0, "Size": .25, "Cutoff": 2000.0, "Jitter": 1.0}
    scenes = [("default patch, 1 voice", {}, 1),
              ("default patch, all voices", {}, count),
              ("two LFOs and two envelopes, 1 voice", routed, 1),
              ("dense cloud with modulation, all voices", {**dense, **routed}, count)]
    if code_name == "SKAN":
        scenes.append(("Beat Slicer, all voices", {"Mode": 2, **routed}, count))
    return scenes


def check_cpu(m, report, voices, sample, cpu_baseline, results):
    pcm, channels, rate = sample
    names = m.param_ids()
    print("\n[11] CPU and stack")
    m.set_sample(pcm, channels=channels, rate=rate, guard="after")
    def measure(changes, nvoices, warm=40, measure_blocks=8):
        m.apply_defaults(voices)
        for name, value in changes.items():
            m.set_param(voices, names[name], value)
        for i in range(nvoices):
            m.plugin("voice_reset", [voices[i]])
            m.note_on(voices[i], 48 + 7 * i, 110)
        for _ in range(warm):
            for i in range(nvoices):
                m.render(voices[i])
        per_block = instructions_per_block(m, voices[:nvoices], measure_blocks)
        for i in range(nvoices):
            m.note_off(voices[i], 48 + 7 * i)
            m.plugin("voice_reset", [voices[i]])
        return per_block
    budget = BLOCK_SIZE / SAMPLE_RATE * 600e6   # CPU cycles per block at 600 MHz
    cpu = {}
    code = m.header.code_name
    scenes = classic_scenes(len(voices)) if code == "MOTE" else routed_scenes(code, len(voices))
    for label, changes, nvoices in scenes:
        per_block = measure(changes, nvoices)
        cpu[label] = per_block
        report.info("%-56s %8.0f instr/block = %6.1f instr/sample/voice = %4.1f %% of a "
                    "600 MHz core at 1 cycle/instr"
                    % (label, per_block, per_block / BLOCK_SIZE / nvoices,
                       100.0 * per_block / budget))
    worst = max(cpu.values())
    results["cpu_budget_cycles_per_block"] = budget
    if cpu_baseline:
        b = Machine(cpu_baseline)
        b.create_metadata()
        bv = [b.create_voice(i) for i in range(b.header.max_voices)]
        b.apply_defaults(bv)
        for i, voice in enumerate(bv):
            b.note_on(voice, 48 + 5 * i, 110)
        for _ in range(40):
            for voice in bv:
                b.render(voice)
        base = instructions_per_block(b, bv)
        label = "%s default patch, %d voices (its maximum)" % (b.header.code_name, len(bv))
        report.info("%-56s %8.0f instr/block = %6.1f instr/sample/voice = %4.1f %% of a "
                    "600 MHz core at 1 cycle/instr"
                    % (label[:56], base, base / BLOCK_SIZE / len(bv), 100.0 * base / budget))
        results["cpu_baseline"] = {"engine": b.header.code_name, "voices": len(bv),
                                   "instructions_per_block": base}
        report.check(worst <= 1.5 * base,
                     "worst case (%d voices, saturated grain pool) costs %.2f x what %d voices "
                     "of the SDK's %s cost (limit 1.5 x)"
                     % (len(voices), worst / base, len(bv), b.header.code_name))
    report.check(worst * 2.0 < 0.6 * budget,
                 "worst case uses %.1f %% of one 600 MHz core at 1 cycle per instruction, "
                 "%.1f %% at a pessimistic 2" % (100.0 * worst / budget, 200.0 * worst / budget))
    results["cpu_instructions_per_block"] = cpu
    high_water = m.stack_high_water()
    report.check(high_water < 8192,
                 "peak stack use across everything above (including create_metadata on the "
                 "UI side): %d bytes" % high_water)
    results["stack_high_water"] = high_water
