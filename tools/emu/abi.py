import struct
import sys


try:
    from unicorn import (Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB,
                         UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_BLOCK,
                         UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE,
                         UC_HOOK_MEM_UNMAPPED, UC_PROT_READ, UC_PROT_WRITE,
                         UC_PROT_EXEC, UC_PROT_ALL)
    from unicorn import arm_const as A
except ImportError:  # pragma: no cover
    sys.exit("psyn_emu.py needs the 'unicorn' package. Run: make emu-deps")

# ---- psyn_plugin.h ---------------------------------------------------------
PSYN_MAGIC = 0x4E595350
PSYN_API_VERSION = 1
FLAG_SAMPLE_SLOTS = 0x0001
FLAG_IDLE_SLEEP = 0x0002
FLAG_TICK_IDLE = 0x0004
FLAG_RANDOMIZE = 0x0008
MIDI_NOTE_ON = 4
MIDI_NOTE_OFF = 5
MIDI_PITCH_BEND = 8

HOST_API_FUNCTIONS = [
    "slot_alloc", "slot_free",
    "patch_get_param_value", "patch_get_param_final_value",
    "patch_set_param_value", "patch_get_sample",
    "meta_set_info", "meta_set_param_count", "meta_set_param",
    "meta_add_sample_slot", "meta_add_flat_section", "meta_add_33_section",
    "meta_add_33_subsection", "meta_set_default_macro",
    "read_file", "write_file", "load_wav_file", "free_wav_file",
]
PLUGIN_API_FUNCTIONS = [
    "create_metadata", "format_param", "create_voice", "destroy_voice",
    "voice_set_patch", "voice_on_midi_event", "voice_on_param_change",
    "voice_render_audio", "voice_render_post_process", "voice_render_graph",
    "voice_is_active", "voice_handles_note", "voice_handles_any_note",
    "voice_get_last_note", "voice_get_current_velocity",
    "voice_clear_previous_notes", "voice_reset",
    "voice_tick_idle", "randomize_patch",
]

# ---- firmware constants ----------------------------------------------------
ARENA_SIZE = 3 * 640 * 1024       # PsynLoader::kArenaSize
MAX_PRELOAD = 1024 * 1024         # PsynLoader::kMaxPreloadBytes
SAMPLE_RATE = 44100.0             # kAudioSampleRate
BLOCK_SIZE = 128                  # kAudioBufferSize

# ---- emulated memory map ---------------------------------------------------
ARENA_BASE = 0x80000000           # external SDRAM, as on the i.MX RT
SAMPLE_BASE = 0x80400000          # sample pool (also SDRAM)
SAMPLE_REGION = 0x00800000
HOST_BASE = 0x20200000            # host-owned RAM (API table, buffers)
HOST_SIZE = 0x00040000
STACK_BASE = 0x20000000
STACK_SIZE = 0x00008000           # 32 KB
TRAMP_BASE = 0x00100000           # host callbacks ("firmware flash")
TRAMP_SIZE = 0x1000
RETURN_ADDRESS = TRAMP_BASE + 0x800
PAGE = 0x1000


def f2u(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def u2f(value):
    return struct.unpack("<f", struct.pack("<I", value & 0xFFFFFFFF))[0]


mote_targets = ["Position", "Size", "Texture", "Pitch", "Density"]
