import struct
from emu.abi import A, ARENA_BASE, ARENA_SIZE, BLOCK_SIZE, HOST_API_FUNCTIONS, HOST_BASE, HOST_SIZE, MIDI_NOTE_OFF, MIDI_NOTE_ON, PAGE, PSYN_API_VERSION, RETURN_ADDRESS, SAMPLE_BASE, SAMPLE_RATE, SAMPLE_REGION, STACK_BASE, STACK_SIZE, TRAMP_BASE, TRAMP_SIZE, UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_UNMAPPED, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, UC_PROT_ALL, UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE, Uc, UcError, f2u, u2f
from emu.firmware import load
from psyn_common import Header, PluginFault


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


class Machine:
    """One emulated device with one loaded plugin."""

    def __init__(self, path, arena_base=ARENA_BASE, apply_relocations=True,
                 verbose=False, pre_alloc=0):
        self.path = path
        self.verbose = verbose
        with open(path, "rb") as image:
            self.blob = image.read()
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
        load(self, apply_relocations)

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

    # ---- firmware-style operations -----------------------------------------
    def create_metadata(self, host_patch=None):
        self.metadata = {"info": None, "param_count": None, "params": {},
                         "sample_slots": [], "flat": [], "l33": [], "macros": {}}
        patch = self.host_patch if host_patch is None else host_patch
        self.plugin("create_metadata", [patch, self.meta_builder])
        return self.metadata

    def param_ids(self):
        return {d["name"]: pid for pid, d in self.metadata["params"].items()}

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
            # The owner can correct the base during synchronous dispatch.
            self.notify_final([voice], param_id, self.patch_values[param_id])

    def notify_final(self, voices, param_id, value):
        """Dispatch a macro-adjusted value without changing the stored knob."""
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

    def post_process(self, voice, left, right):
        """CE invokes this once on voice zero after summing the whole part."""
        if not self.api.get("voice_render_post_process"):
            return left, right
        block = struct.Struct("<%df" % BLOCK_SIZE)
        self.uc.mem_write(self.out_l, block.pack(*left))
        self.uc.mem_write(self.out_r, block.pack(*right))
        self.audio("voice_render_post_process", [voice, self.ctx, self.out_l, self.out_r])
        return tuple(block.unpack(self.uc.mem_read(addr, block.size))
                     for addr in (self.out_l, self.out_r))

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
