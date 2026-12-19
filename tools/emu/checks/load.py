import os
from emu.abi import ARENA_BASE, FLAG_RANDOMIZE, FLAG_TICK_IDLE, PLUGIN_API_FUNCTIONS
from emu.machine import Machine
from emu.signal import stats


def run_generic(path, report, arena_base=ARENA_BASE, blocks=60):
    """Load + metadata + one voice + one note. Works for any .psyn; used on
    the SDK's OXIDE and the factory engines as a known-good baseline for the
    emulator itself."""
    m = Machine(path, arena_base=arena_base)
    h = m.header
    meta = m.create_metadata()
    voice = m.create_voice(0)
    m.apply_defaults([voice])
    m.note_on(voice, 60, 100)
    rendered = [m.render(voice) for _ in range(blocks)]
    # A mono engine only writes the left buffer.
    st = stats(rendered, mono=(h.output_channels == 1))
    active = m.is_active(voice)
    m.note_off(voice, 60)
    m.destroy_voice(voice)
    name = os.path.basename(path)
    report.check(not m.violations and st["finite"],
                 "%-10s loads at 0x%08x and runs: %d params, relocs abs32=%d movw=%d movt=%d, "
                 "init_array=%d, C-4 for %d blocks rms=%.4f peak=%.4f active=%s"
                 % (name, m.image_base, len(meta["params"]), m.reloc_stats["abs32"],
                    m.reloc_stats["movw"], m.reloc_stats["movt"], h.init_array_count,
                    blocks, st["rms"], st["peak"], active),
                 "; ".join(m.violations[:3]))
    return m, st


def check_teardown(m, report, voices, sample, reference, results):
    pcm, channels, rate = sample
    path, meta, h = m.path, m.metadata, m.header
    mr, reference_blocks = reference
    print("\n[12] Teardown, eviction and reload")
    before = len(m.violations)
    used_with_voices = m.arena.used()
    for voice in voices:
        m.destroy_voice(voice)
    after_destroy = m.arena.used()
    voices2 = [m.create_voice(i) for i in range(h.max_voices)]
    recreated = m.arena.used()
    for voice in voices2:
        m.destroy_voice(voice)
    report.check(recreated == used_with_voices and m.arena.used() == after_destroy,
                 "destroy_voice frees everything create_voice allocated (%d bytes with voices, "
                 "%d without; identical after a second create/destroy cycle)"
                 % (used_with_voices, after_destroy))
    report.check(not m.forbidden_calls,
                 "no host allocation or free during render, MIDI or parameter-change calls; "
                 "no file I/O callback used at all",
                 "; ".join(m.forbidden_calls[:3]))
    report.check(len(m.violations) == before, "no violation during teardown")

    # LRU eviction + reload: a fresh image at another address, then the
    # firmware's re-prime call create_metadata(nullptr, &dummyCtx).
    m2 = Machine(path, arena_base=0x90000000, pre_alloc=0x12345)
    m3 = Machine(path, arena_base=0x60000000)
    report.check(m2.image_base != m.image_base,
                 "second load at 0x%08x (first was 0x%08x)" % (m2.image_base, m.image_base))
    m2.create_metadata(host_patch=0)   # host_patch == NULL
    meta2 = m2.metadata
    report.check(len(meta2["params"]) == len(meta["params"]),
                 "re-prime after reload: create_metadata(NULL patch) works")
    v2 = m2.create_voice(0)            # voice created right after the re-prime
    m2.apply_defaults([v2])
    m2.set_sample(pcm, channels=channels, rate=rate, guard="after")
    m2.note_on(v2, 60, 100)
    st2 = stats([m2.render(v2) for _ in range(reference_blocks)])
    report.check(not m2.violations and abs(st2["rms"] - results["with_sample"]["rms"]) < 1e-6,
                 "relocated at a different address the plugin renders the same audio "
                 "(rms %.6f vs %.6f)" % (st2["rms"], results["with_sample"]["rms"]),
                 "; ".join(m2.violations[:3]))
    # Voice created before create_metadata was ever called on this image
    # (parameter changes are then ignored, but nothing may crash).
    v3 = m3.create_voice(0)
    m3.plugin("voice_on_param_change", [v3, 0, 1], floats=[0.5])
    m3.note_on(v3, 60, 100)
    st3 = stats([m3.render(v3) for _ in range(20)])
    report.check(not m3.violations and st3["finite"],
                 "a voice created before create_metadata still runs without a fault")

    all_violations = m.violations + mr.violations + m2.violations + m3.violations
    report.check(not all_violations, "total memory-safety violations: %d" % len(all_violations),
                 "; ".join(all_violations[:5]))


def check_load(path, report):
    print("\n[1] Load like PsynLoader::ensurePluginLoaded, at two different addresses")
    m = Machine(path)
    h = m.header
    report.check(True, "header accepted: magic=0x%08X api=%d flags=0x%04x code=%d rodata=%d "
                 "data=%d bss=%d relocs=%d" % (h.magic, h.api_version, h.flags, h.code_size,
                                              h.rodata_size, h.data_size, h.bss_size,
                                              h.reloc_count))
    report.check(m.reloc_stats["skipped"] == 0,
                 "relocations applied: %d ABS32, %d MOVW, %d MOVT, 0 skipped"
                 % (m.reloc_stats["abs32"], m.reloc_stats["movw"], m.reloc_stats["movt"]),
                 "%d skipped" % m.reloc_stats["skipped"])
    constructors = [fn for fn in m.init_array if fn != 0]
    report.check(all(m.image_base <= (fn & ~1) < m.image_base + h.code_size
                     for fn in constructors),
                 "entry point returned the API table; .init_array has %d slot(s): %d "
                 "constructor(s) inside .text ran, %d NULL padding slot(s) skipped as the "
                 "loader does" % (len(m.init_array), len(constructors),
                                  len(m.init_array) - len(constructors)))
    provided = [n for n in PLUGIN_API_FUNCTIONS if m.api.get(n)]
    absent = [n for n in PLUGIN_API_FUNCTIONS if not m.api.get(n)]
    report.info("API entries provided: %d; NULL: %s" % (len(provided), ", ".join(absent) or "none"))
    required = ["create_metadata", "format_param", "create_voice", "destroy_voice",
                "voice_set_patch", "voice_on_midi_event", "voice_on_param_change",
                "voice_render_audio", "voice_is_active", "voice_handles_note",
                "voice_handles_any_note", "voice_get_last_note",
                "voice_get_current_velocity", "voice_reset"]
    report.check(all(m.api.get(n) for n in required),
                 "all entry points the firmware calls are present")
    report.check(bool(m.api.get("randomize_patch")) == bool(h.flags & FLAG_RANDOMIZE),
                 "randomize_patch present <=> HAS_RANDOMIZE_PATCH flag")
    report.check(not (h.flags & FLAG_TICK_IDLE) and m.api_tick_idle_raw == 0
                 if not (h.flags & FLAG_TICK_IDLE) else bool(m.api.get("voice_tick_idle")),
                 "voice_tick_idle present <=> HAS_VOICE_TICK_IDLE flag (flag is %s)"
                 % ("set" if h.flags & FLAG_TICK_IDLE else "clear"))
    shared = h.code_name in ("SKAN", "MOTE3")
    report.check(bool(m.api.get("voice_render_post_process")) == shared,
                 "voice_render_post_process is present on SKAN and its routed predecessor")
    return m
