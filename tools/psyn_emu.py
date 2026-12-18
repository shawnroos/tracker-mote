#!/usr/bin/env python3
"""Loads a .psyn the way the Tracker CE firmware does and executes it.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

This is a desktop stand-in for the device: the plugin's real Cortex-M7
machine code runs in the Unicorn CPU emulator, and this script plays the
firmware's part.

  * load() is a line-by-line transcription of readValidatedPsynHeader() and
    ensurePluginLoaded() in synth/source/synths/PsynLoader.cpp (tracker-ce
    24e7d401): same header checks, same image layout, same relocation tags,
    entry point called before the .init_array constructors.
  * The host side of the C ABI (PsynHostApi, psyn_plugin.h) is implemented in
    Python: arena allocator, patch accessors, metadata builder, sample slot.
  * The plugin is driven like InstrumentImpl / PsynVoiceWrapper drive it:
    create_metadata, create_voice, voice_set_patch, voice_on_param_change for
    every parameter, MIDI events, 128-sample render blocks, voice_is_active.

What the emulator traps:
  * any access to unmapped memory (a missed relocation, a wild pointer, a
    jump to address 0, a stack overflow);
  * any write to the sample (mapped read-only), any read of the guard areas
    directly before or after the sample or the output buffers;
  * any write into the plugin's own .text/.rodata;
  * calls to host callbacks an audio engine must not make from the audio
    path (file I/O, allocation during render).

It does NOT model: real timing, caches, the SD card, the firmware's UI, or
concurrency between the UI thread and the audio interrupt.
"""

import argparse
import json
import math
import os
import struct
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mote_params  # noqa: E402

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
HEADER_FORMAT = "<IHHHH8s24s16sBBBBIIIIIIII8I"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
assert HEADER_SIZE == 128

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


class PluginFault(Exception):
    pass


class Header:
    def __init__(self, blob):
        if len(blob) < HEADER_SIZE:
            raise PluginFault("file shorter than the 128-byte header")
        f = struct.unpack_from(HEADER_FORMAT, blob, 0)
        (self.magic, self.api_version, self.flags, self.type_id_wave,
         self.type_id_play_tracker) = f[0:5]
        self.code_name = f[5].split(b"\0")[0].decode("ascii", "replace")
        self.display_name = f[6].split(b"\0")[0].decode("ascii", "replace")
        self.patch_folder = f[7].split(b"\0")[0].decode("ascii", "replace")
        (self.default_voices, self.max_voices, self.output_channels,
         self.renders_aux_sends) = f[8:12]
        (self.code_size, self.rodata_size, self.data_size, self.bss_size,
         self.entry_offset, self.init_array_offset, self.init_array_count,
         self.reloc_count) = f[12:20]
        self.reserved = f[20:28]

    @property
    def loaded_size(self):
        return self.code_size + self.rodata_size + self.data_size

    @property
    def total_mem_size(self):
        return self.loaded_size + self.bss_size


class Arena:
    """PsynLoader's ArenaAllocator: 32-byte block headers, 32-byte aligned
    payloads, first fit, zero-filled on alloc."""

    def __init__(self, uc, base, size):
        self.uc = uc
        self.base = base
        self.size = size
        self.blocks = {}      # payload address -> payload size
        self.free_list = [(base, size)]
        self.alloc_calls = 0
        self.free_calls = 0
        self.peak = 0

    def used(self):
        return sum(s + 32 for s in self.blocks.values())

    def alloc(self, size):
        if size == 0:
            return 0
        self.alloc_calls += 1
        aligned = (size + 31) & ~31
        need = aligned + 32
        for i, (addr, length) in enumerate(self.free_list):
            if length >= need:
                payload = addr + 32
                rest = length - need
                if rest > 0:
                    self.free_list[i] = (addr + need, rest)
                else:
                    del self.free_list[i]
                self.blocks[payload] = aligned
                self.uc.mem_write(payload, b"\0" * aligned)
                self.peak = max(self.peak, self.used())
                return payload
        return 0

    def free(self, payload):
        if payload == 0:
            return
        self.free_calls += 1
        size = self.blocks.pop(payload, None)
        if size is None:
            raise PluginFault("slot_free(0x%08x): not an allocated block" % payload)
        self.free_list.append((payload - 32, size + 32))
        self.free_list.sort()
        merged = []
        for addr, length in self.free_list:
            if merged and merged[-1][0] + merged[-1][1] == addr:
                merged[-1] = (merged[-1][0], merged[-1][1] + length)
            else:
                merged.append((addr, length))
        self.free_list = merged


def f2u(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def u2f(value):
    return struct.unpack("<f", struct.pack("<I", value & 0xFFFFFFFF))[0]


class Machine:
    """One emulated device with one loaded plugin."""

    def __init__(self, path, arena_base=ARENA_BASE, apply_relocations=True,
                 verbose=False, pre_alloc=0):
        self.path = path
        self.verbose = verbose
        self.blob = open(path, "rb").read()
        self.header = Header(self.blob)
        self.violations = []
        self.forbidden_calls = []
        self.metadata = None
        self.patch_values = {}
        self.patch_sets = []
        self.sample = None
        self.sample_reads_ok = True
        self.count_instructions = False
        self.instructions = 0
        self.block_cache = {}
        self.coverage = None          # {call name: set of executed block offsets}
        self.audio_call = None
        self.audio_context = False    # inside a call the audio interrupt makes

        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        uc.ctl_set_cpu_model(A.UC_CPU_ARM_CORTEX_M7)
        self.uc = uc
        uc.mem_map(arena_base, (ARENA_SIZE + PAGE - 1) & ~(PAGE - 1), UC_PROT_ALL)
        uc.mem_map(HOST_BASE, HOST_SIZE, UC_PROT_READ | UC_PROT_WRITE)
        uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_READ | UC_PROT_WRITE)
        uc.mem_map(TRAMP_BASE, TRAMP_SIZE, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_write(STACK_BASE, b"\xA5" * STACK_SIZE)
        # Enable the FPU (CPACR CP10/CP11 full access), as the firmware does.
        uc.reg_write(A.UC_ARM_REG_C1_C0_2,
                     uc.reg_read(A.UC_ARM_REG_C1_C0_2) | (0xF << 20))

        self.arena = Arena(uc, arena_base, ARENA_SIZE)
        self.host_cursor = HOST_BASE + 0x100
        self.sample_mapping = None

        # Host callback trampolines: `bx lr` every 16 bytes.
        for i in range(len(HOST_API_FUNCTIONS)):
            uc.mem_write(TRAMP_BASE + 16 * i, b"\x70\x47")
        uc.mem_write(RETURN_ADDRESS, b"\x70\x47")
        uc.hook_add(UC_HOOK_CODE, self._on_trampoline, begin=TRAMP_BASE,
                    end=TRAMP_BASE + 16 * len(HOST_API_FUNCTIONS))
        uc.hook_add(UC_HOOK_MEM_UNMAPPED, self._on_unmapped)
        self.arena_base = arena_base
        self._sample_hook = None
        self.api_tick_idle_raw = 0

        # PsynHostApi table.
        self.host_api = self.host_alloc(12 + 4 * len(HOST_API_FUNCTIONS))
        table = struct.pack("<IfI", PSYN_API_VERSION, SAMPLE_RATE, BLOCK_SIZE)
        for i in range(len(HOST_API_FUNCTIONS)):
            table += struct.pack("<I", (TRAMP_BASE + 16 * i) | 1)
        uc.mem_write(self.host_api, table)

        self.host_patch = self.host_alloc(64)      # opaque tokens
        self.meta_builder = self.host_alloc(64)
        self.ctx = self.host_alloc(8)
        uc.mem_write(self.ctx, struct.pack("<ff", 120.0, 2.0))
        self.event = self.host_alloc(8)
        self.scratch = self.host_alloc(256)
        # Output buffers end exactly at the end of a page followed by an
        # unmapped page, so writing sample 129 faults.
        self.out_page = HOST_BASE + HOST_SIZE + PAGE
        uc.mem_map(self.out_page, 2 * PAGE, UC_PROT_READ | UC_PROT_WRITE)
        self.out_l = self.out_page + PAGE - 4 * BLOCK_SIZE
        self.out_r = self.out_page + 2 * PAGE - 4 * BLOCK_SIZE
        uc.hook_add(UC_HOOK_MEM_WRITE, self._on_out_guard_write,
                    begin=self.out_page, end=self.out_l - 1)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._on_out_guard_write,
                    begin=self.out_page + PAGE, end=self.out_r - 1)

        self.api = {}
        self.image_base = 0
        if pre_alloc:
            # Something else already lives in the arena: the image lands at
            # a different offset.
            self.arena.alloc(pre_alloc)
        self.load(apply_relocations)

    # ---- memory helpers ----------------------------------------------------
    def host_alloc(self, size):
        addr = self.host_cursor
        self.host_cursor = (addr + size + 7) & ~7
        if self.host_cursor > HOST_BASE + HOST_SIZE:
            raise PluginFault("host scratch region exhausted")
        return addr

    def read_cstr(self, addr, limit=256):
        if addr == 0:
            return None
        out = bytearray()
        while len(out) < limit:
            b = self.uc.mem_read(addr + len(out), 1)[0]
            if b == 0:
                break
            out.append(b)
        return out.decode("ascii", "replace")

    def u32(self, addr):
        return struct.unpack("<I", self.uc.mem_read(addr, 4))[0]

    # ---- hooks -------------------------------------------------------------
    def _on_unmapped(self, uc, access, address, size, value, user):
        pc = uc.reg_read(A.UC_ARM_REG_PC)
        self.violations.append(
            "unmapped memory access at 0x%08x (size %d) from pc=0x%08x "
            "(image offset 0x%x)" % (address, size, pc, pc - self.image_base))
        return False

    def _on_block(self, uc, address, size, user):
        if self.coverage is not None and self.audio_context:
            self.coverage.setdefault(self.audio_call, set()).add(address - self.image_base)
        if not self.count_instructions:
            return
        n = self.block_cache.get((address, size))
        if n is None:
            code = uc.mem_read(address, size)
            n = 0
            i = 0
            while i + 1 < len(code):
                hw = code[i] | (code[i + 1] << 8)
                i += 4 if (hw & 0xF800) in (0xE800, 0xF000, 0xF800) else 2
                n += 1
            self.block_cache[(address, size)] = n
        self.instructions += n

    def _on_out_guard_write(self, uc, access, address, size, value, user):
        self.violations.append(
            "write before an output buffer at 0x%08x" % address)

    def _on_sample_guard(self, uc, access, address, size, value, user):
        self.violations.append(
            "out-of-bounds sample read at 0x%08x (sample is 0x%08x..0x%08x)"
            % (address, self.sample["addr"],
               self.sample["addr"] + 2 * self.sample["words"]))

    def _on_text_write(self, uc, access, address, size, value, user):
        self.violations.append(
            "write into .text/.rodata at image offset 0x%x"
            % (address - self.image_base))

    def _on_trampoline(self, uc, address, size, user):
        index = (address - TRAMP_BASE) // 16
        if (address - TRAMP_BASE) % 16 != 0 or index >= len(HOST_API_FUNCTIONS):
            return
        name = HOST_API_FUNCTIONS[index]
        r = [uc.reg_read(reg) for reg in
             (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3)]
        sp = uc.reg_read(A.UC_ARM_REG_SP)
        result = getattr(self, "_host_" + name)(r, sp)
        if result is not None:
            uc.reg_write(A.UC_ARM_REG_R0, result & 0xFFFFFFFF)

    # ---- PsynHostApi implementation ----------------------------------------
    def _host_slot_alloc(self, r, sp):
        if self.audio_context:
            self.forbidden_calls.append("slot_alloc(%d) on the audio path" % r[0])
        addr = self.arena.alloc(r[0])
        return addr

    def _host_slot_free(self, r, sp):
        if self.audio_context:
            self.forbidden_calls.append("slot_free on the audio path")
        self.arena.free(r[0])
        return None

    def _get_param(self, r):
        if r[0] == 0 or r[2] == 0 or r[1] >= 0x80000000:
            return 0
        value = self.patch_values.get(r[1])
        if value is None:
            return 0
        self.uc.mem_write(r[2], struct.pack("<f", value))
        return 1

    def _host_patch_get_param_value(self, r, sp):
        return self._get_param(r)

    def _host_patch_get_param_final_value(self, r, sp):
        return self._get_param(r)

    def _host_patch_set_param_value(self, r, sp):
        value = u2f(self.uc.reg_read(A.UC_ARM_REG_S0))
        self.patch_sets.append((r[1], bool(r[2] & 0xFF), value, r[3]))
        if r[2] & 0xFF:
            self.patch_values[r[1]] = value
        return None

    def _host_patch_get_sample(self, r, sp):
        # hostPatchGetSample(): false when the slot is empty.
        if r[0] == 0 or r[2] == 0 or r[1] != 0 or self.sample is None:
            return 0
        s = self.sample
        ready = (1 if s["ready"] else 0)
        if s["ready"]:
            ready |= (max(1, min(127, s["base_pitch"])) & 0x7F) << 1
        self.uc.mem_write(r[2], struct.pack(
            "<IIBBHI", s["addr"], s["words"], s["channels"], ready, 0, s["rate"]))
        return 1

    def _host_meta_set_info(self, r, sp):
        max_voices = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        self.metadata["info"] = {
            "output_channels": r[1], "macros_affect_cc": bool(r[2] & 0xFF),
            "renders_aux_sends": bool(r[3] & 0xFF), "max_voices": max_voices}
        return None

    def _host_meta_set_param_count(self, r, sp):
        self.metadata["param_count"] = r[1]
        return None

    def _host_meta_set_param(self, r, sp):
        raw = self.uc.mem_read(r[2], 24)
        (name, default, lo, hi, has_default, curve, macro_op, is_enum, midi_cc,
         invalidates, _reserved) = struct.unpack("<IfffBBBBBBH", raw)
        self.metadata["params"][r[1]] = {
            "name": self.read_cstr(name), "default": default if has_default else None,
            "min": lo, "max": hi, "curve": curve, "macro_op": macro_op,
            "is_enum": bool(is_enum), "midi_cc": None if midi_cc == 0xFF else midi_cc,
            "invalidates_metadata": bool(invalidates)}
        return None

    def _host_meta_add_sample_slot(self, r, sp):
        name, path, kind, section, subsection, _ = struct.unpack(
            "<IIBBBB", self.uc.mem_read(r[1], 12))
        self.metadata["sample_slots"].append({
            "name": self.read_cstr(name), "default_path": self.read_cstr(path),
            "type": kind, "section": section, "subsection": subsection})
        return None

    def _elements(self, addr, count):
        out = []
        for i in range(max(0, count)):
            kind, _res, ident = struct.unpack("<BBh", self.uc.mem_read(addr + 4 * i, 4))
            out.append((kind, ident))
        return out

    def _host_meta_add_flat_section(self, r, sp):
        count = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        self.metadata["flat"].append({
            "name": self.read_cstr(r[1]), "short": self.read_cstr(r[2]),
            "elements": self._elements(r[3], count)})
        return None

    def _host_meta_add_33_section(self, r, sp):
        count = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        self.metadata["l33"].append({
            "name": self.read_cstr(r[1]), "short": self.read_cstr(r[2]),
            "elements": self._elements(r[3], count), "subsections": []})
        return len(self.metadata["l33"]) - 1

    def _host_meta_add_33_subsection(self, r, sp):
        count = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        index = struct.unpack("<i", struct.pack("<I", r[1]))[0]
        if 0 <= index < len(self.metadata["l33"]):
            self.metadata["l33"][index]["subsections"].append({
                "name": self.read_cstr(r[2]),
                "elements": self._elements(r[3], count)})
        return None

    def _host_meta_set_default_macro(self, r, sp):
        raw = self.uc.mem_read(r[2], 72)
        name, bipolar, count, _ = struct.unpack_from("<IBBH", raw, 0)
        mods = []
        for i in range(min(count, 8)):
            param_id, _r, amount = struct.unpack_from("<hHf", raw, 8 + 8 * i)
            mods.append((param_id, amount))
        self.metadata["macros"][r[1]] = {
            "name": self.read_cstr(name), "bipolar": bool(bipolar), "modifiers": mods}
        return None

    def _host_read_file(self, r, sp):
        self.forbidden_calls.append("read_file(%r)" % self.read_cstr(r[0]))
        return 0xFFFFFFFF

    def _host_write_file(self, r, sp):
        self.forbidden_calls.append("write_file(%r)" % self.read_cstr(r[0]))
        return 0xFFFFFFFF

    def _host_load_wav_file(self, r, sp):
        self.forbidden_calls.append("load_wav_file(%r)" % self.read_cstr(r[0]))
        return 0

    def _host_free_wav_file(self, r, sp):
        self.forbidden_calls.append("free_wav_file")
        return None

    # ---- calling into the plugin -------------------------------------------
    def call(self, address, ints=(), floats=(), stack=()):
        uc = self.uc
        regs = (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3)
        ints = list(ints)
        stack = ints[4:] + list(stack)
        for i in range(4):
            uc.reg_write(regs[i], (ints[i] if i < len(ints) else 0) & 0xFFFFFFFF)
        for i, value in enumerate(floats):
            uc.reg_write(A.UC_ARM_REG_S0 + i, f2u(value))
        sp = (STACK_BASE + STACK_SIZE - 16 - 4 * len(stack)) & ~7
        for i, value in enumerate(stack):
            uc.mem_write(sp + 4 * i, struct.pack("<I", value & 0xFFFFFFFF))
        uc.reg_write(A.UC_ARM_REG_SP, sp)
        uc.reg_write(A.UC_ARM_REG_LR, RETURN_ADDRESS | 1)
        try:
            uc.emu_start(address | 1, RETURN_ADDRESS, timeout=60 * 1000 * 1000)
        except UcError as e:
            pc = uc.reg_read(A.UC_ARM_REG_PC)
            detail = "; ".join(self.violations[-3:])
            raise PluginFault("CPU fault: %s at pc=0x%08x (image offset 0x%x). %s"
                              % (e, pc, pc - self.image_base, detail))
        if uc.reg_read(A.UC_ARM_REG_PC) != RETURN_ADDRESS:
            raise PluginFault("call did not return (pc=0x%08x)"
                              % uc.reg_read(A.UC_ARM_REG_PC))
        return uc.reg_read(A.UC_ARM_REG_R0)

    def plugin(self, name, ints=(), floats=(), stack=()):
        address = self.api.get(name, 0)
        if address == 0:
            raise PluginFault("plugin does not provide %s" % name)
        return self.call(address, ints, floats, stack)

    # ---- PsynLoader ---------------------------------------------------------
    def load(self, apply_relocations=True):
        h = self.header
        # readValidatedPsynHeader()
        if h.magic != PSYN_MAGIC:
            raise PluginFault("rejected: bad magic 0x%08x" % h.magic)
        if h.api_version != PSYN_API_VERSION:
            raise PluginFault("rejected: api_version %d" % h.api_version)
        if h.code_size == 0:
            raise PluginFault("rejected: code_size == 0")
        # ensurePluginLoaded()
        loaded = h.loaded_size
        total = h.total_mem_size
        if loaded == 0 or total > ARENA_SIZE:
            raise PluginFault("rejected: image of %d bytes exceeds the arena" % total)
        image_base = self.arena.alloc(total)
        if image_base == 0:
            raise PluginFault("rejected: arena allocation failed")
        payload = self.blob[HEADER_SIZE:HEADER_SIZE + loaded]
        if len(payload) != loaded:
            raise PluginFault("rejected: file truncated (image)")
        self.uc.mem_write(image_base, payload)
        self.uc.mem_write(image_base + loaded, b"\0" * h.bss_size)
        self.image_base = image_base

        reloc_blob = self.blob[HEADER_SIZE + loaded:
                               HEADER_SIZE + loaded + 4 * h.reloc_count]
        if len(reloc_blob) != 4 * h.reloc_count:
            raise PluginFault("rejected: file truncated (relocations)")
        words = list(struct.unpack("<%dI" % h.reloc_count, reloc_blob))
        self.reloc_stats = {"abs32": 0, "movw": 0, "movt": 0, "skipped": 0}
        i = 0
        while i < len(words) and apply_relocations:
            word = words[i]
            i += 1
            tag = word & 0xC0000000
            offset = word & 0x3FFFFFFF
            if tag == 0:
                if offset + 4 <= loaded:
                    value = self.u32(image_base + offset)
                    value = (value + image_base) & 0xFFFFFFFF
                    self.uc.mem_write(image_base + offset, struct.pack("<I", value))
                    self.reloc_stats["abs32"] += 1
                else:
                    self.reloc_stats["skipped"] += 1
            elif tag in (0x40000000, 0x80000000):
                if i >= len(words):
                    raise PluginFault("rejected: MOVW/MOVT without target word")
                sym_offset = words[i]
                i += 1
                if offset + 4 <= loaded:
                    target = (sym_offset + image_base) & 0xFFFFFFFF
                    imm16 = (target & 0xFFFF) if tag == 0x40000000 else (target >> 16)
                    self._patch_movw_movt(image_base + offset, imm16)
                    self.reloc_stats["movw" if tag == 0x40000000 else "movt"] += 1
                else:
                    self.reloc_stats["skipped"] += 1
            else:
                # The loader silently ignores tag 0xC0000000.
                self.reloc_stats["skipped"] += 1

        # The firmware never writes to the code afterwards; neither may the plugin.
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._on_text_write, begin=image_base,
                         end=image_base + h.code_size + h.rodata_size - 1)

        # entryFn = (base + entry_offset) | 1, called BEFORE the constructors.
        api_ptr = self.call(image_base + h.entry_offset, [self.host_api])
        if api_ptr == 0:
            raise PluginFault("rejected: psyn_plugin_entry returned NULL")
        if not (image_base <= api_ptr < image_base + total):
            raise PluginFault("psyn_plugin_entry returned a pointer outside the image")

        self.init_array = []
        if (h.init_array_count > 0 and
                h.init_array_offset + h.init_array_count * 4 <= loaded):
            for k in range(h.init_array_count):
                fn = self.u32(image_base + h.init_array_offset + 4 * k)
                self.init_array.append(fn)
                if fn != 0:
                    self.call(fn)

        # PsynPluginApi: the two optional trailing entries exist only when
        # the matching header flag is set.
        count = 17
        if h.flags & FLAG_TICK_IDLE or h.flags & FLAG_RANDOMIZE:
            count = 19
        for k, name in enumerate(PLUGIN_API_FUNCTIONS[:count]):
            self.api[name] = self.u32(api_ptr + 4 * k)
        if not (h.flags & FLAG_TICK_IDLE):
            self.api_tick_idle_raw = self.api.get("voice_tick_idle", 0)
            self.api["voice_tick_idle"] = 0
        if not (h.flags & FLAG_RANDOMIZE):
            self.api["randomize_patch"] = 0
        for name, address in self.api.items():
            if address and not (image_base <= (address & ~1) < image_base + h.code_size):
                raise PluginFault("%s points outside .text: 0x%08x" % (name, address))
            if address and not (address & 1):
                raise PluginFault("%s lacks the Thumb bit: 0x%08x" % (name, address))

    def _patch_movw_movt(self, addr, imm16):
        hw1, hw2 = struct.unpack("<HH", self.uc.mem_read(addr, 4))
        imm4 = (imm16 >> 12) & 0xF
        i_bit = (imm16 >> 11) & 1
        imm3 = (imm16 >> 8) & 7
        imm8 = imm16 & 0xFF
        hw1 = (hw1 & ~0x040F & 0xFFFF) | (i_bit << 10) | imm4
        hw2 = (hw2 & ~0x70FF & 0xFFFF) | (imm3 << 12) | imm8
        self.uc.mem_write(addr, struct.pack("<HH", hw1, hw2))

    # ---- firmware-style operations -----------------------------------------
    def create_metadata(self, host_patch=None):
        self.metadata = {"info": None, "param_count": None, "params": {},
                         "sample_slots": [], "flat": [], "l33": [], "macros": {}}
        patch = self.host_patch if host_patch is None else host_patch
        self.plugin("create_metadata", [patch, self.meta_builder])
        return self.metadata

    def format_param(self, param_id, value):
        self.uc.mem_write(self.scratch, b"\xEE" * 40)
        n = self.plugin("format_param", [self.host_patch, param_id, self.scratch, 32],
                        floats=[value])
        n = struct.unpack("<i", struct.pack("<I", n))[0]
        raw = bytes(self.uc.mem_read(self.scratch, 40))
        if raw[32:] != b"\xEE" * 8:
            self.violations.append("format_param(%d) wrote past its 32-byte buffer" % param_id)
        if n <= 0:
            return ""
        return raw[:min(n, 31)].split(b"\0")[0].decode("ascii", "replace")

    def create_voice(self, index):
        voice = self.plugin("create_voice", [index])
        if voice == 0:
            raise PluginFault("create_voice(%d) returned NULL" % index)
        self.plugin("voice_set_patch", [voice, self.host_patch])
        return voice

    def destroy_voice(self, voice):
        self.plugin("destroy_voice", [voice])

    def audio(self, name, ints=(), floats=(), stack=()):
        """A call the firmware makes from (or with) the audio interrupt."""
        self.audio_context = True
        self.audio_call = name
        try:
            return self.plugin(name, ints, floats, stack)
        finally:
            self.audio_context = False

    def set_param(self, voices, param_id, value):
        self.patch_values[param_id] = value
        for voice in voices:
            self.audio("voice_on_param_change", [voice, param_id, 1], floats=[value])

    def apply_defaults(self, voices):
        """InstrumentImpl::updateAllPatchParams()."""
        for param_id in sorted(self.metadata["params"]):
            p = self.metadata["params"][param_id]
            if p["default"] is not None:
                self.set_param(voices, param_id, p["default"])

    def midi(self, voice, kind, data1=0, data2=0, pitch_bend=0):
        self.uc.mem_write(self.event, struct.pack(
            "<BBBBhH", kind, 0, data1, data2, pitch_bend, 0))
        self.audio("voice_on_midi_event", [voice, self.ctx, self.event])

    def note_on(self, voice, note, velocity=100):
        self.midi(voice, MIDI_NOTE_ON, note, velocity)

    def note_off(self, voice, note):
        self.midi(voice, MIDI_NOTE_OFF, note, 0)

    def is_active(self, voice):
        return bool(self.audio("voice_is_active", [voice]) & 0xFF)

    def render(self, voice):
        """PsynVoiceWrapper::renderVoiceAudio(): one 128-sample block."""
        self.uc.mem_write(self.out_l, struct.pack("<f", float("nan")) * BLOCK_SIZE)
        self.uc.mem_write(self.out_r, struct.pack("<f", float("nan")) * BLOCK_SIZE)
        self.audio("voice_render_audio",
                   [voice, self.ctx, self.out_l, self.out_r], stack=[0, 0])
        left = struct.unpack("<%df" % BLOCK_SIZE, self.uc.mem_read(self.out_l, 4 * BLOCK_SIZE))
        right = struct.unpack("<%df" % BLOCK_SIZE, self.uc.mem_read(self.out_r, 4 * BLOCK_SIZE))
        return left, right

    def tick_idle(self, voice):
        """PsynVoiceWrapper::tickIdle(): what the firmware calls instead of a
        render for an idle voice when the patch's Voice Sleep is Off."""
        self.audio("voice_tick_idle", [voice, self.ctx])

    def set_tempo(self, bpm, bend_range=2.0):
        self.uc.mem_write(self.ctx, struct.pack("<ff", bpm, bend_range))

    def render_graph(self, voice, count=64):
        buf = self.host_alloc(4 * count)
        self.plugin("voice_render_graph", [voice, buf, count])
        return struct.unpack("<%df" % count, self.uc.mem_read(buf, 4 * count))

    def set_sample(self, pcm, channels=1, rate=44100, base_pitch=60, ready=True,
                   guard="after"):
        """Installs a sample in the read-only pool. `pcm` is bytes of int16.
        guard="after": the data ends at the end of the mapping (an overrun
        faults); guard="before": it starts at the start of the mapping."""
        if self.sample_mapping:
            self.uc.mem_unmap(*self.sample_mapping)
            self.sample_mapping = None
        if self._sample_hook is not None:
            self.uc.hook_del(self._sample_hook)
            self._sample_hook = None
        if pcm is None:
            self.sample = None
            return
        nbytes = len(pcm)
        size = max(PAGE, (nbytes + PAGE - 1) & ~(PAGE - 1))
        if size > SAMPLE_REGION - 2 * PAGE:
            raise PluginFault("sample too large for the emulated pool")
        base = SAMPLE_BASE + PAGE   # leave an unmapped page before
        self.uc.mem_map(base, size, UC_PROT_READ)
        self.sample_mapping = (base, size)
        addr = base + size - nbytes if guard == "after" else base
        addr &= ~1
        # mem_write ignores protections.
        self.uc.mem_write(addr, pcm)
        self.sample = {"addr": addr, "words": nbytes // 2, "channels": channels,
                       "rate": rate, "base_pitch": base_pitch, "ready": ready}
        # Reads inside the mapping but outside the data are out of bounds.
        if guard == "after" and addr > base:
            self._sample_hook = self.uc.hook_add(
                UC_HOOK_MEM_READ, self._on_sample_guard, begin=base, end=addr - 1)
        elif guard != "after" and addr + nbytes < base + size:
            self._sample_hook = self.uc.hook_add(
                UC_HOOK_MEM_READ, self._on_sample_guard,
                begin=addr + nbytes, end=base + size - 1)
        else:
            self._sample_hook = None

    def reset_stack_watermark(self):
        self.uc.mem_write(STACK_BASE, b"\xA5" * STACK_SIZE)

    def stack_high_water(self):
        data = bytes(self.uc.mem_read(STACK_BASE, STACK_SIZE))
        untouched = len(data) - len(data.lstrip(b"\xA5"))
        return STACK_SIZE - untouched


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.failures = 0
        self.lines = []

    def ok(self, text):
        print("  ok    " + text)

    def info(self, text):
        print("        " + text)

    def fail(self, text):
        self.failures += 1
        print("  FAIL  " + text)

    def check(self, condition, text, detail=""):
        if condition:
            self.ok(text)
        else:
            self.fail(text + (": " + detail if detail else ""))
        return condition


def stats(blocks, mono=False):
    peak = 0.0
    energy = 0.0
    n = 0
    finite = True
    for left, right in blocks:
        for v in (left if mono else left + right):
            if not math.isfinite(v):
                finite = False
                continue
            peak = max(peak, abs(v))
            energy += v * v
            n += 1
    return {"peak": peak, "rms": math.sqrt(energy / n) if n else 0.0, "finite": finite}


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


def read_wav_pcm(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit("%s: need 16-bit PCM" % path)
        return w.readframes(w.getnframes()), w.getnchannels(), w.getframerate()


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


# ---- firmware behaviour replayed in Python ---------------------------------
VOICE_SLEEP = {"name": "Voice Sleep", "default": 1.0, "min": 0.0, "max": 1.0,
               "is_enum": True}

# instrumentEditor.h
GRID_TILES = 4 * 4                 # kGridRowsCount * kGridColumnsCount
MAX_SECTION_PARAMS = 30            # kMaxSynthParamStringsCount
MAX_LIST_STRING = 24               # kMaxSynthListStringLen (with the NUL)
MAX_GRID_STRING = 8                # kMaxSynthGridStringLen (with the NUL)
MACRO_TILES = 7                    # 8 macros minus Pressure


def firmware_params(meta):
    """The parameter list as the firmware holds it: the plugin's own, then
    the Voice Sleep switch PsynLoader::injectVoiceSleepParameter() appends
    when a layout has a section called "Voice"."""
    params = [meta["params"][i] for i in sorted(meta["params"])]
    has_voice = any(sec["name"] == "Voice" or sec["short"] == "Voice" for sec in meta["flat"])
    return params + ([VOICE_SLEEP] if has_voice else [])


def firmware_deserialize(params, stored, same_type):
    """PatchImpl::deserialize() (tracker-ce 24e7d401, PatchImpl.cpp:925-975)
    for the parameter values. `params` is firmware_params(); `stored` is the
    patch file's list of values (None = no value). Returns (accepted,
    values, notes): values[i] is what parameter i ends up with."""
    count = len(params)
    if not same_type and len(stored) != count and len(stored) != count - 1:
        return False, [], ["rejected: other engine type and parameter count"]
    n = min(count, len(stored))
    values = [None] * count
    notes = []
    for i in range(n):                       # first loop: take the file's value
        values[i] = stored[i] if stored[i] is not None else params[i]["default"]
    for i in range(n):                       # second loop: range check
        v = values[i]
        # (value < min || value > max): a NaN passes, as on the device.
        if v is not None and (v < params[i]["min"] or v > params[i]["max"]):
            notes.append("%s: stored %g is outside %g..%g, reset to default %g"
                         % (params[i]["name"], v, params[i]["min"], params[i]["max"],
                            params[i]["default"]))
            values[i] = params[i]["default"]
    for i in range(n, count):                # third loop: not in the file
        values[i] = params[i]["default"]
    return True, values, notes


def tile_labels(sections):
    """cInstrumentEditor's section tiles (SynthPatchEditor.cpp:1424-1548):
    the first matching substring of the section name decides the icon and
    the label; LFO and Envelope tiles are numbered in order of appearance."""
    rules = [("Amp Envelope", "Amp Env", "env", None), ("Amplifier", "Amp", "env", None),
             ("Envelope", "Env", "env", "env"), ("Filter", "Filter", "filter", None),
             ("Voice", "Voice", "gear", None), ("LFO", "LFO", "lfo", "lfo"),
             ("Modulation", "Mod", "mod", None), ("Oscillator", "Osc", "osc", None),
             ("Shaper", "Shp", "shaper", None), ("Kick", "Kick", "kick", None),
             ("Tom", "Tom", "tom", None), ("Snare", "Snare", "snare", None),
             ("Hihat", "Hihat", "hihat", None), ("Cymbal", "Cymbal", "cymbal", None),
             ("Percussion", "Perc", "percussion", None), ("Mixer", "Mixer", "mixer", None),
             ("FX", "FX", "fx", None)]
    counters = {"env": 1, "lfo": 1}
    out = []
    for sec in sections:
        name = sec["name"] or ""
        for needle, label, icon, counter in rules:
            if needle in name:
                if counter:
                    label = "%s %d" % (label, counters[counter])
                    counters[counter] += 1
                break
        else:
            label, icon = (sec["short"] or name), "gear"
        # snprintf / polystrncpy into kMaxSynthGridStringLen bytes. The
        # third element says whether the label survived that.
        out.append((label[:MAX_GRID_STRING - 1], icon, len(label) <= MAX_GRID_STRING - 1))
    return out


def check_metadata(m, report, expect):
    meta = m.metadata
    h = m.header
    params = meta["params"]
    n = len(params)
    report.check(meta["param_count"] == n and sorted(params) == list(range(n)),
                 "metadata: %d parameters with contiguous ids" % n)
    if expect.get("param_count") is not None:
        report.check(n == expect["param_count"],
                     "metadata: parameter count is %d" % expect["param_count"], "got %d" % n)
    bad = []
    for pid, p in sorted(params.items()):
        if not p["name"] or len(p["name"]) > 18:
            bad.append("%d: name %r (1..18 chars)" % (pid, p["name"]))
        if not (math.isfinite(p["min"]) and math.isfinite(p["max"]) and p["min"] < p["max"]):
            bad.append("%d %s: range %r..%r" % (pid, p["name"], p["min"], p["max"]))
        if abs(p["min"]) > 65500 or abs(p["max"]) > 65500:
            bad.append("%d %s: range exceeds half-float storage" % (pid, p["name"]))
        if p["default"] is None or not (p["min"] <= p["default"] <= p["max"]):
            bad.append("%d %s: default %r outside %r..%r"
                       % (pid, p["name"], p["default"], p["min"], p["max"]))
        if p["curve"] in (1, 2) and p["min"] <= 0:
            bad.append("%d %s: exponential curve needs min > 0" % (pid, p["name"]))
        if p["curve"] > 3 or p["macro_op"] > 1:
            bad.append("%d %s: bad curve/macro_op" % (pid, p["name"]))
    report.check(not bad, "metadata: every parameter has a name <= 18 chars, a finite "
                 "range and a default inside it", "; ".join(bad))
    ccs = [p["midi_cc"] for p in params.values() if p["midi_cc"] is not None]
    report.check(len(ccs) == len(set(ccs)) and all(0 <= c < 128 for c in ccs),
                 "metadata: %d MIDI CC assignments, no duplicates" % len(ccs))

    info = meta["info"]
    report.check(info is not None and info["output_channels"] == h.output_channels,
                 "metadata: output channels (%s) match the header (%d)"
                 % (info and info["output_channels"], h.output_channels))

    slots = meta["sample_slots"]
    has_flag = bool(h.flags & FLAG_SAMPLE_SLOTS)
    report.check(bool(slots) == has_flag,
                 "metadata: %d sample slot(s), header HAS_SAMPLE_SLOTS=%d" % (len(slots), has_flag))
    for s in slots:
        report.info("sample slot %r type=%d default_path=%r" % (s["name"], s["type"], s["default_path"]))

    if expect.get("golden"):
        problems = mote_params.compare(params)
        report.check(not problems,
                     "parameter contract: all %d (id, name, min, max, default) rows match the "
                     "golden table in tools/mote_params.py (ids are append-only)"
                     % len(mote_params.GOLDEN_PARAMS), "; ".join(problems[:6]))

    flat = meta["flat"]
    report.check(1 <= len(flat) <= GRID_TILES - MACRO_TILES,
                 "layout: %d section tiles + %d macro tiles = %d of the %d tiles in the "
                 "Patch Editor grid (no macro tile is pushed out)"
                 % (len(flat), MACRO_TILES, len(flat) + MACRO_TILES, GRID_TILES),
                 "%d sections leave room for only %d macro tiles"
                 % (len(flat), GRID_TILES - len(flat)))
    seen = {}
    slot_seen = set()
    bad = []
    for sec in flat:
        if len(sec["elements"]) > 9:
            bad.append("%s has %d elements" % (sec["name"], len(sec["elements"])))
        for kind, ident in sec["elements"]:
            if kind == 1:
                if ident not in params:
                    bad.append("%s references unknown param %d" % (sec["name"], ident))
                seen[ident] = seen.get(ident, 0) + 1
            elif kind == 2:
                if not (0 <= ident < len(slots)):
                    bad.append("%s references unknown sample slot %d" % (sec["name"], ident))
                slot_seen.add(ident)
            elif kind != 0:
                bad.append("%s has element type %d" % (sec["name"], kind))
    missing = [params[p]["name"] for p in params if p not in seen]
    dup = [params[p]["name"] for p, c in seen.items() if c > 1]
    report.check(not bad and not missing and not dup and len(slot_seen) == len(slots),
                 "layout: every parameter and sample slot appears exactly once on the Tracker pages",
                 "; ".join(bad + ["missing: %s" % missing if missing else "",
                                  "duplicated: %s" % dup if dup else ""]))
    for sec in flat:
        names = []
        for kind, ident in sec["elements"]:
            names.append("[%s]" % slots[ident]["name"] if kind == 2 else params[ident]["name"])
        report.info("page %-18s (%s): %s" % (sec["name"], sec["short"], ", ".join(names)))
    has_voice = any(sec["name"] == "Voice" or sec["short"] == "Voice" for sec in flat)
    if h.flags & FLAG_IDLE_SLEEP:
        report.check(has_voice, "layout: a 'Voice' page exists, so the firmware can add "
                     "its Voice Sleep switch")
    # Lists and labels the Patch Editor builds, with its buffer sizes.
    bad = []
    for sec in flat:
        shown = len(sec["elements"]) + (1 if sec["name"] == "Voice" else 0)
        if shown > MAX_SECTION_PARAMS:
            bad.append("%s lists %d entries (the editor shows %d)"
                       % (sec["name"], shown, MAX_SECTION_PARAMS))
        if len(sec["name"]) > MAX_LIST_STRING - 1:
            bad.append("section name %r is cut at %d characters" % (sec["name"], MAX_LIST_STRING - 1))
    for pid, p in sorted(params.items()):
        if len(p["name"]) > MAX_LIST_STRING - 1:
            bad.append("parameter name %r is cut" % p["name"])
    labels = tile_labels(flat)
    for sec, (label, _icon, fits) in zip(flat, labels):
        if not fits:
            bad.append("tile label of %r is cut to %r" % (sec["name"], label))
    report.check(not bad, "layout: every section list, section name, parameter name and tile "
                 "label fits the Patch Editor's buffers", "; ".join(bad))
    if expect.get("tiles"):
        got = []
        for sec, (label, icon, _fits) in zip(flat, labels):
            names = ["[%s]" % slots[ident]["name"] if kind == 2 else params[ident]["name"]
                     for kind, ident in sec["elements"]]
            got.append((sec["name"], label, icon, names))
        want = [tuple(t) for t in expect["tiles"]]
        diffs = ["tile %d is %r, expected %r" % (i + 1, g, w)
                 for i, (g, w) in enumerate(zip(got, want)) if tuple(g) != tuple(w)]
        if len(got) != len(want):
            diffs.append("%d tiles, expected %d" % (len(got), len(want)))
        report.check(not diffs, "layout: the %d section tiles, as SynthPatchEditor.cpp labels "
                     "them, are: %s" % (len(got), ", ".join(
                         "%s (%s)" % (label, icon) for _n, label, icon, _e in got)),
                     "; ".join(diffs[:3]))

    bad = []
    for sec in meta["l33"]:
        for group in [sec] + sec["subsections"]:
            if len(group["elements"]) > 9:
                bad.append("%s: %d elements in a 3x3 page" % (group["name"], len(group["elements"])))
            for kind, ident in group["elements"]:
                if kind == 1 and ident not in params:
                    bad.append("unknown param %d" % ident)
    report.check(not bad, "layout: 3x3 layout (Polyend Synth) is consistent", "; ".join(bad))

    bad = []
    for index, macro in sorted(meta["macros"].items()):
        if not (0 <= index < 8):
            bad.append("macro index %d" % index)
        if macro["name"] is None or len(macro["name"]) > 20:
            bad.append("macro %d name %r" % (index, macro["name"]))
        if len(macro["modifiers"]) > 6:
            bad.append("macro %d has %d modifiers (patch files hold 6)"
                       % (index, len(macro["modifiers"])))
        for pid, amount in macro["modifiers"]:
            if pid not in params or not (-2.0 <= amount <= 2.0):
                bad.append("macro %d modifier (%d, %g)" % (index, pid, amount))
    report.check(not bad, "macros: %d default macros reference valid parameters"
                 % len(meta["macros"]), "; ".join(bad))


def flatten(blocks):
    return [v for left, right in blocks for v in left + right]


def relative_difference(a, b):
    energy = sum(v * v for v in a) or 1.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / energy)


def estimate_frequency(samples, lo_hz, hi_hz):
    """Fundamental by autocorrelation peak, like host/test_util.h."""
    best, best_lag = -1.0, 1
    n = len(samples)
    for lag in range(int(SAMPLE_RATE / hi_hz), int(SAMPLE_RATE / lo_hz) + 1):
        acc = sum(samples[i] * samples[i + lag] for i in range(n - lag)) / (n - lag)
        if acc > best:
            best, best_lag = acc, lag
    return SAMPLE_RATE / best_lag


# The scene host/ref_render renders natively as "mod": every modulation
# source routed. Keep the two in step.
MOD_REFERENCE_SCENE = {
    "LFO 1 Rate": 3.0, "LFO 1 Dest": 1.0, "LFO 1 Depth": 0.3,
    "LFO 2 Rate": 5.0, "LFO 2 Shape": 5.0, "LFO 2 Sync": 1.0, "LFO 2 Retrig": 0.0,
    "LFO 2 Dest": 4.0, "LFO 2 Depth": 0.1,
    "Env 1 Attack": 0.05, "Env 1 Decay": 0.3, "Env 1 Sustain": 0.5,
    "Env 1 Size": 0.2, "Env 1 Density": -0.2,
    "Env 2 Decay": 0.2, "Env 2 Texture": 0.3,
}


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


mote_targets = ["Position", "Size", "Texture", "Pitch", "Density"]


def run_legacy_patches(path, report, legacy_dir, sample_dir, results=None):
    """[12b] Patches saved by Mote 0.1.0 (22 parameters + Voice Sleep) loaded
    by this build the way the firmware loads them: by position."""
    import patch_codec
    print("\n[12b] Backward compatibility: Mote 0.1.0 patches in this build")
    names = sorted(n for n in os.listdir(legacy_dir) if n.endswith(".patch"))
    report.check(len(names) == 5, "%d patches from the 0.1.0 release in %s"
                 % (len(names), os.path.relpath(legacy_dir)))
    m = Machine(path)
    meta = m.create_metadata()
    params = firmware_params(meta)
    v010 = mote_params.V010_PARAM_COUNT
    report.check(len(params) == mote_params.PARAM_COUNT_WITH_VOICE_SLEEP
                 and params[-1]["name"] == "Voice Sleep",
                 "the firmware's parameter list for this build: %d of Mote's + Voice Sleep at "
                 "index %d (it was at index %d in 0.1.0)" % (len(params) - 1, len(params) - 1, v010))
    landing = params[v010]
    report.info("index %d now holds %r: range %g..%g, default %g"
                % (v010, landing["name"], landing["min"], landing["max"], landing["default"]))

    all_ok = True
    for name in names:
        patch, _tail = patch_codec.decode_patch(open(os.path.join(legacy_dir, name), "rb").read())
        stored = [p["value"] for p in patch["params"]]
        accepted, values, notes = firmware_deserialize(
            params, stored, patch["instrumentTypeId"] == m.header.type_id_play_tracker)
        problems = []
        if not accepted:
            problems.append("the firmware would reject it")
        if len(stored) != mote_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP:
            problems.append("%d stored values, expected %d" % (len(stored), v010 + 1))
        if accepted:
            # Every 0.1.0 knob lands on the same parameter with the same value.
            for i in range(v010):
                if values[i] != stored[i]:
                    problems.append("%s: stored %r, loaded %r" % (params[i]["name"], stored[i],
                                                                 values[i]))
                if params[i]["name"] != mote_params.GOLDEN_PARAMS[i][1]:
                    problems.append("index %d is now %s" % (i, params[i]["name"]))
            # Every 0.2 parameter, and Voice Sleep, at its default.
            for i in range(v010, len(params)):
                if values[i] != params[i]["default"]:
                    problems.append("%s loads as %r, default is %r"
                                    % (params[i]["name"], values[i], params[i]["default"]))
        all_ok = all_ok and not problems
        report.check(not problems,
                     "%-20s %d values: indices 0-%d land on the same 22 parameters unchanged; "
                     "stored Voice Sleep %g at index %d -> %s; all %d new parameters and Voice "
                     "Sleep at their defaults"
                     % (name, len(stored), v010 - 1, stored[v010], v010,
                        "default LFO 1 Rate" if not notes else notes[0],
                        len(params) - 1 - v010), "; ".join(problems[:4]))

    # The other value a 0.1.0 patch can hold at index 22: Voice Sleep Off.
    patch, _tail = patch_codec.decode_patch(open(os.path.join(legacy_dir, names[0]), "rb").read())
    stored = [p["value"] for p in patch["params"]]
    stored[v010] = 0.0
    _acc, values, notes = firmware_deserialize(params, stored, True)
    report.check(values[v010] == landing["default"] and values[-1] == 1.0 and len(notes) == 1,
                 "a 0.1.0 patch saved with Voice Sleep Off (0 at index %d): %s. "
                 "Voice Sleep itself comes back On - the one thing such a patch loses"
                 % (v010, notes[0] if notes else "?"))
    # Control: the argument depends on the range of the parameter at index
    # 22. With a parameter whose range includes 0 there, the stored 0 would
    # be taken as a real value.
    fake = list(params)
    fake[v010] = dict(landing, min=0.0, default=0.5)
    _acc, values, notes = firmware_deserialize(fake, stored, True)
    report.check(values[v010] == 0.0 and not notes,
                 "control: if index %d had a range that includes 0, the stale Voice Sleep "
                 "value would stick (so this check can fail)" % v010)

    # Heard: each 0.1.0 patch plays identically whether loaded by position
    # (as above) or with every new parameter pushed explicitly to default.
    worst = 0.0
    for name in names:
        patch, _tail = patch_codec.decode_patch(open(os.path.join(legacy_dir, name), "rb").read())
        stored = [p["value"] for p in patch["params"]]
        _acc, values, _notes = firmware_deserialize(params, stored, True)
        leaf = patch["samples"][0]["filePath"].partition("/")[2]
        pcm, channels, rate = read_wav_pcm(os.path.join(sample_dir, leaf))
        renders = []
        for use_loader in (True, False):
            d = Machine(path)
            d.create_metadata()
            dv = d.create_voice(0)
            d.apply_defaults([dv])
            if use_loader:
                for i in range(len(params) - 1):
                    d.set_param([dv], i, values[i])
            else:
                for i in range(v010):
                    d.set_param([dv], i, stored[i])
            d.set_sample(pcm, channels=channels, rate=rate, guard="after")
            d.note_on(dv, 60, 100)
            renders.append(flatten([d.render(dv) for _ in range(120)]))
            all_ok = all_ok and not d.violations
        worst = max(worst, max(abs(a - b) for a, b in zip(*renders)))
        all_ok = all_ok and stats_of(renders[0]) > 0.003
    report.check(worst == 0.0 and all_ok,
                 "the five 0.1.0 patches, loaded by position, render bit-identically to the "
                 "same 22 values on an otherwise default patch (modulation off)",
                 "max difference %g" % worst)


def stats_of(samples):
    return math.sqrt(sum(v * v for v in samples) / max(1, len(samples)))


def run_mote(path, report, sample_path, reference_path=None, json_out=None,
             map_path=None, cpu_baseline=None, mod_reference_path=None,
             legacy_dir=None, sample_dir=None):
    results = {}
    h = Header(open(path, "rb").read())

    print("\n[1] Load like PsynLoader::ensurePluginLoaded, at two different addresses")
    m = Machine(path)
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
    report.check(m.api.get("voice_render_post_process", 0) == 0,
                 "voice_render_post_process is NULL (voice sleeps without a 32-block tail)")

    print("\n[2] create_metadata (what the Patch Editor will show)")
    meta = m.create_metadata()
    check_metadata(m, report, {"param_count": mote_params.PARAM_COUNT, "golden": True,
                               "tiles": mote_params.EXPECTED_TILES})
    results["params"] = [{"id": pid, **p} for pid, p in sorted(meta["params"].items())]
    results["pages"] = meta["flat"]
    results["macros"] = [{"index": i, **mac} for i, mac in sorted(meta["macros"].items())]
    results["sample_slots"] = meta["sample_slots"]
    results["header"] = {"code_name": h.code_name, "type_id_play_tracker": h.type_id_play_tracker,
                         "flags": h.flags, "max_voices": h.max_voices}

    print("\n[3] format_param for every parameter at min / default / max")
    bad = []
    for pid, p in sorted(meta["params"].items()):
        texts = [m.format_param(pid, v) for v in (p["min"], p["default"], p["max"])]
        report.info("%2d %-15s %-12s | %-12s | %-12s" % (pid, p["name"], *texts))
        for t in texts:
            if not t or len(t) > 31 or any(ord(c) < 32 or ord(c) > 126 for c in t):
                bad.append("%s -> %r" % (p["name"], t))
    report.check(not bad, "every value formats to 1..31 printable characters", "; ".join(bad))
    for v in (float("nan"), float("inf"), -1e30, 1e30):
        for pid in meta["params"]:
            m.format_param(pid, v)
    m.format_param(-1, 0.0)
    m.format_param(9999, 0.0)
    report.check(not m.violations, "format_param survives NaN / inf / huge values and bad ids",
                 "; ".join(m.violations[:3]))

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

    run_modulation(path, report, meta, (pcm, channels, rate), mod_reference_path, results)

    print("\n[8] Bounds: awkward samples, extreme parameters, source swapped mid-note")
    before = len(m.violations)
    names = {d["name"]: pid for pid, d in meta["params"].items()}
    def lcg(seed):
        state = seed
        while True:
            state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
            yield state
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
    scenes = [
        ("default patch, 1 voice", {}, 1),
        ("default patch, %d voices" % len(voices), {}, len(voices)),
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
        ("dense cloud (120 Hz, 250 ms, filter on), %d voices" % len(voices),
         {"Density": 120.0, "Size": 0.25, "Cutoff": 2000.0, "Jitter": 1.0}, len(voices)),
        # The same cloud with both LFOs and both envelopes routed. Density is
        # pushed up (it clamps at its maximum) and Size stays long, so the
        # grain pool is as full as it gets.
        ("dense cloud + 2 LFOs + 2 envelopes routed, %d voices" % len(voices),
         {"Density": 120.0, "Size": 0.25, "Cutoff": 2000.0, "Jitter": 1.0,
          "LFO 1 Rate": 5.0, "LFO 1 Dest": 1.0, "LFO 1 Depth": 0.3,
          "LFO 2 Rate": 9.0, "LFO 2 Shape": 5.0, "LFO 2 Sync": 1.0, "LFO 2 Dest": 4.0,
          "LFO 2 Depth": 0.05,
          "Env 1 Sustain": 1.0, "Env 1 Size": 0.2, "Env 1 Density": 1.0, "Env 1 Position": 0.1,
          "Env 1 Texture": 0.1, "Env 1 Pitch": 0.02,
          "Env 2 Sustain": 1.0, "Env 2 Texture": 0.2, "Env 2 Size": 0.1, "Env 2 Density": 0.5,
          "Env 2 Position": -0.1, "Env 2 Pitch": -0.02}, len(voices)),
    ]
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
    mote_stack = max(stacks.values())
    results["render_stack_bytes"] = stacks
    report.info("render-path stack: " + ", ".join("%s %d" % kv for kv in stacks.items()) + " bytes")
    if cpu_baseline:
        b = Machine(cpu_baseline)
        b.create_metadata()
        bv = [b.create_voice(0)]
        b.apply_defaults(bv)
        base_stack = render_stack(b, bv, lambda: None)
        results["render_stack_baseline"] = base_stack
        report.check(mote_stack <= 1.5 * base_stack,
                     "render-path stack peaks at %d bytes; the SDK's %s uses %d on the same "
                     "calls (limit 1.5 x)" % (mote_stack, b.header.code_name, base_stack))
    m.set_sample(pcm, channels=channels, rate=rate, guard="after")
    m.apply_defaults(voices)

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
            m.render(v)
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
            coverage.get("voice_is_active", set()) | coverage.get("voice_tick_idle", set())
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

    if legacy_dir and sample_dir:
        run_legacy_patches(path, report, legacy_dir, sample_dir, results)
    else:
        report.fail("no 0.1.0 patches given (--legacy-patch-dir and --sample-dir)")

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
    m2.metadata = meta2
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
    if json_out:
        with open(json_out, "w") as f:
            json.dump(results, f, indent=1, default=str)
    return results


# MixerImpl::renderAudioBuffer (tracker-ce 24e7d401, MixerImpl.cpp:150) ends
# with saturateHardClip(buffer, -6 dB): the summed parts are halved and then
# clamped to +/-1, so a part at 0 dB gain clips when its voices sum to 2.0.
# A part's default gain is -9 dB (core/synth/Synth.h: kGainDefault), which
# puts that point at 5.6.
CHORD_PEAK_MAX = 2.0


def resolve_patch_sample(sample_path, code_name, sample_dir, ce_samples):
    """The local file for the sample a patch names. The firmware opens
    /System/Synths/Samples/<sample_path> whatever engine loads the patch
    (one FileSystemAdapter rooted there serves every engine; Synth.cpp
    162-166, PatchImpl::loadSample). The bundle's own folder is
    `sample_dir`; any other folder must exist in `ce_samples`, the
    Samples directory of the Tracker CE SD-card content."""
    folder, _, leaf = sample_path.partition("/")
    if not folder or not leaf or "/" in leaf or ".." in sample_path:
        return None
    if folder == code_name:
        local = os.path.join(sample_dir, leaf)
    elif ce_samples:
        local = os.path.join(ce_samples, folder, leaf)
    else:
        return None
    return local if os.path.isfile(local) else None


def run_patches(path, report, patch_dir, sample_dir, ce_samples=None):
    """Loads every factory patch into the real plugin the way
    PatchImpl::deserialize() does (all parameters, then the sample named in
    the patch) and plays it."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import patch_codec
    print("\n[13] Factory patches played through the plugin")
    names = sorted(n for n in os.listdir(patch_dir) if n.endswith(".patch"))
    report.check(len(names) == mote_params.FACTORY_PATCH_COUNT,
                 "%d factory patches found" % len(names),
                 "expected %d" % mote_params.FACTORY_PATCH_COUNT)
    renders = {}
    modulated = 0
    for name in names:
        patch, _tail = patch_codec.decode_patch(open(os.path.join(patch_dir, name), "rb").read())
        m = Machine(path)
        meta = m.create_metadata()
        names_by = {d["name"]: pid for pid, d in meta["params"].items()}
        h = m.header
        voices = [m.create_voice(i) for i in range(h.max_voices)]
        m.apply_defaults(voices)
        params = firmware_params(meta)
        stored = [p["value"] for p in patch["params"]]
        legacy = len(stored) == mote_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP
        accepted, values, reset = firmware_deserialize(
            params, stored, patch["instrumentTypeId"] == h.type_id_play_tracker)
        if legacy:
            # A 0.1.0 file: its Voice Sleep value sits on LFO 1 Rate. "On"
            # (1) is that parameter's default; nothing may be reset.
            reset = reset + ([] if stored[-1] == 1.0 else ["Voice Sleep was not On"])
        for pid in range(len(meta["params"]) if accepted else 0):
            m.set_param(voices, pid, values[pid])
        routed = accepted and (
            any(values[names_by["LFO %d Dest" % i]] > 0 and values[names_by["LFO %d Depth" % i]] != 0
                for i in (1, 2)) or
            any(values[names_by["Env %d %s" % (i, t)]] != 0 for i in (1, 2) for t in mote_targets))
        sample_path = patch["samples"][0]["filePath"]
        local = resolve_patch_sample(sample_path, h.code_name, sample_dir, ce_samples)
        okay = (accepted and patch["instrumentTypeId"] == h.type_id_play_tracker
                and local is not None and not reset
                and len(stored) in (len(params), mote_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP)
                and routed == (not legacy))
        modulated += 1 if routed else 0
        if local is not None:
            pcm, channels, rate = read_wav_pcm(local)
            m.set_sample(pcm, channels=channels, rate=rate, guard="after")
        chord = (48, 55, 60, 64)[:len(voices)]
        for voice, note in zip(voices, chord):
            m.note_on(voice, note, 100)
        mix = []
        for _ in range(400):
            left = [0.0] * BLOCK_SIZE
            right = [0.0] * BLOCK_SIZE
            for voice in voices:
                bl, br = m.render(voice)
                left = [a + b for a, b in zip(left, bl)]
                right = [a + b for a, b in zip(right, br)]
            mix.append((tuple(left), tuple(right)))
        st = stats(mix)
        renders[name] = [v for left, right in mix for v in left + right]
        # Four voices at velocity 100, all starting in the same block: the
        # loudest a patch gets. Each voice is soft-limited below 0.98 by the
        # engine; their sum may pass 1.0, as one voice of most factory
        # engines does (see [0]). CHORD_PEAK_MAX is where the firmware's
        # synth mixer clips a part whose gain is at 0 dB.
        report.check(okay and not m.violations and st["finite"] and st["rms"] > 0.003
                     and st["peak"] < CHORD_PEAK_MAX,
                     "%-20s type id %d, %d params (%s), sample %s: 4-note chord for 1.2 s "
                     "rms=%.4f peak=%.4f (sum of %d voices)"
                     % (name, patch["instrumentTypeId"], len(patch["params"]),
                        "0.1.0 file, no modulation" if legacy else "0.2 file, modulation routed",
                        sample_path, st["rms"], st["peak"], len(voices)),
                     "; ".join(m.violations[:2]) or "reset=%s sample found=%s peak=%.3f"
                     % (reset, local is not None, st["peak"]))
    keys = sorted(renders)
    distinct = True
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = renders[keys[i]], renders[keys[j]]
            energy = sum(v * v for v in a) or 1.0
            if math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / energy) < 0.2:
                distinct = False
    report.check(distinct, "the patches sound different from one another")
    report.check(modulated == len(names) - 5 and modulated >= 3,
                 "%d patches use the modulation, %d are the 0.1.0 patches"
                 % (modulated, len(names) - modulated))


def run_self_test(path, report):
    """The checks above are only worth something if they can fail."""
    print("\n[self-test] deliberately broken inputs must be caught")
    blob = bytearray(open(path, "rb").read())
    tmp = path + ".selftest"

    def expect_fault(label, mutate=None, **kwargs):
        data = bytearray(blob)
        if mutate:
            mutate(data)
        with open(tmp, "wb") as f:
            f.write(data)
        try:
            m = Machine(tmp, **kwargs)
            m.create_metadata()
            v = m.create_voice(0)
            m.apply_defaults([v])
            m.note_on(v, 60, 100)
            for _ in range(4):
                m.render(v)
            caught = bool(m.violations)
            why = "; ".join(m.violations[:1])
        except PluginFault as e:
            caught = True
            why = str(e)
        report.check(caught, "%s -> caught (%s)" % (label, why[:110]))

    def bad_magic(d):
        d[0] ^= 0xFF

    def bad_version(d):
        d[4] = 2

    def truncate(d):
        del d[len(d) // 2:]

    def wrong_entry(d):
        struct.pack_into("<I", d, 0x50, struct.unpack_from("<I", d, 0x50)[0] + 0x400)

    expect_fault("bad magic", bad_magic)
    expect_fault("api_version 2", bad_version)
    expect_fault("file truncated to half", truncate)
    expect_fault("relocations not applied", apply_relocations=False)
    expect_fault("entry_offset moved by 0x400", wrong_entry)
    try:
        os.remove(tmp)
    except OSError:
        pass

    # A sample read one frame too far must trip the guard.
    m = Machine(path)
    pcm = b"\x10\x00" * 64
    m.set_sample(pcm, guard="after")
    m.uc.mem_write(m.scratch, b"\0" * 8)
    hits = len(m.violations)
    # Execute `ldrsh r0, [r0, #0]; bx lr` on the last word + 2 (unmapped) and
    # on the guard area before the data.
    code = m.host_alloc(8)
    m.uc.mem_write(code, bytes.fromhex("b0f90000") + b"\x70\x47")
    m.uc.mem_protect(HOST_BASE, HOST_SIZE, UC_PROT_ALL)
    m.call(code, [m.sample["addr"] - 2])
    report.check(len(m.violations) == hits + 1,
                 "a read 1 word before the sample -> caught by the guard hook")
    try:
        m.call(code, [m.sample["addr"] + len(pcm)])
        caught = False
    except PluginFault:
        caught = True
    report.check(caught, "a read 1 word after the sample -> caught (unmapped page)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("psyn", help="plugin under test (MOTE.psyn)")
    parser.add_argument("--sample", help="16-bit WAV to load into the sample slot")
    parser.add_argument("--reference", help="native float32 stereo render of scene [6]")
    parser.add_argument("--mod-reference", help="native float32 stereo render of the "
                        "modulated scene of [7b]")
    parser.add_argument("--legacy-patch-dir", help="patches saved by Mote 0.1.0")
    parser.add_argument("--baseline", action="append", default=[],
                        help="known-good .psyn to run first (repeatable)")
    parser.add_argument("--json", help="write measurements to this file")
    parser.add_argument("--map", help="linker map of the plugin (enables the audio-path "
                        "library check)")
    parser.add_argument("--cpu-baseline", help="known-good .psyn to compare CPU cost with")
    parser.add_argument("--patch-dir", help="factory .patch files to play through the plugin")
    parser.add_argument("--sample-dir", help="directory of the bundle's own samples")
    parser.add_argument("--ce-samples", help="sd-card/System/Synths/Samples of the pinned "
                        "tracker-ce: where patches that name another folder find their sample")
    parser.add_argument("--patches-only", action="store_true",
                        help="only play the patches in --patch-dir through the plugin")
    args = parser.parse_args()

    report = Report()
    print("Emulated device: Cortex-M7 (Thumb-2, FPv5), .psyn arena of %d bytes at 0x%08X"
          % (ARENA_SIZE, ARENA_BASE))

    if args.baseline:
        print("\n[0] Emulator baseline: engines that are known to work on the device")
        for path in args.baseline:
            try:
                run_generic(path, report)
            except PluginFault as e:
                report.fail("%s: %s" % (os.path.basename(path), e))

    try:
        if args.patches_only:
            if not (args.patch_dir and args.sample_dir):
                parser.error("--patches-only needs --patch-dir and --sample-dir")
            run_patches(args.psyn, report, args.patch_dir, args.sample_dir, args.ce_samples)
        elif os.path.basename(args.psyn).upper().startswith("MOTE") and args.sample:
            run_self_test(args.psyn, report)
            run_mote(args.psyn, report, args.sample, args.reference, args.json,
                     args.map, args.cpu_baseline, args.mod_reference,
                     args.legacy_patch_dir, args.sample_dir)
            if args.patch_dir and args.sample_dir:
                run_patches(args.psyn, report, args.patch_dir, args.sample_dir, args.ce_samples)
        else:
            run_generic(args.psyn, report)
    except PluginFault as e:
        report.fail("plugin fault: %s" % e)

    print("\n%s (%d failure%s)" % (
        "EMULATION CHECKS FAILED" if report.failures else "EMULATION CHECKS PASSED",
        report.failures, "" if report.failures == 1 else "s"))
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main())
