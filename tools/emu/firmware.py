import struct
from emu.abi import ARENA_SIZE, FLAG_RANDOMIZE, FLAG_TICK_IDLE, PLUGIN_API_FUNCTIONS, PSYN_API_VERSION, PSYN_MAGIC, UC_HOOK_MEM_WRITE
from psyn_common import HEADER_SIZE, PluginFault


# Tracker CE 24e7d401, PsynLoader.cpp:1955–2007 (header),
# 1185–1330 (allocation, relocation and startup).
def load(machine, apply_relocations=True):
    h = machine.header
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
    image_base = machine.arena.alloc(total)
    if image_base == 0:
        raise PluginFault("rejected: arena allocation failed")
    payload = machine.blob[HEADER_SIZE:HEADER_SIZE + loaded]
    if len(payload) != loaded:
        raise PluginFault("rejected: file truncated (image)")
    machine.uc.mem_write(image_base, payload)
    machine.uc.mem_write(image_base + loaded, b"\0" * h.bss_size)
    machine.image_base = image_base

    reloc_blob = machine.blob[HEADER_SIZE + loaded:
                           HEADER_SIZE + loaded + 4 * h.reloc_count]
    if len(reloc_blob) != 4 * h.reloc_count:
        raise PluginFault("rejected: file truncated (relocations)")
    words = list(struct.unpack("<%dI" % h.reloc_count, reloc_blob))
    machine.reloc_stats = {"abs32": 0, "movw": 0, "movt": 0, "skipped": 0}
    i = 0
    while i < len(words) and apply_relocations:
        word = words[i]
        i += 1
        tag = word & 0xC0000000
        offset = word & 0x3FFFFFFF
        if tag == 0:
            if offset + 4 <= loaded:
                value = machine.u32(image_base + offset)
                value = (value + image_base) & 0xFFFFFFFF
                machine.uc.mem_write(image_base + offset, struct.pack("<I", value))
                machine.reloc_stats["abs32"] += 1
            else:
                machine.reloc_stats["skipped"] += 1
        elif tag in (0x40000000, 0x80000000):
            if i >= len(words):
                raise PluginFault("rejected: MOVW/MOVT without target word")
            sym_offset = words[i]
            i += 1
            if offset + 4 <= loaded:
                target = (sym_offset + image_base) & 0xFFFFFFFF
                imm16 = (target & 0xFFFF) if tag == 0x40000000 else (target >> 16)
                _patch_movw_movt(machine, image_base + offset, imm16)
                machine.reloc_stats["movw" if tag == 0x40000000 else "movt"] += 1
            else:
                machine.reloc_stats["skipped"] += 1
        else:
            # The loader silently ignores tag 0xC0000000.
            machine.reloc_stats["skipped"] += 1

    # The firmware never writes to the code afterwards; neither may the plugin.
    machine.uc.hook_add(UC_HOOK_MEM_WRITE, machine._on_text_write, begin=image_base,
                     end=image_base + h.code_size + h.rodata_size - 1)

    # entryFn = (base + entry_offset) | 1, called BEFORE the constructors.
    api_ptr = machine.call(image_base + h.entry_offset, [machine.host_api])
    if api_ptr == 0:
        raise PluginFault("rejected: psyn_plugin_entry returned NULL")
    if not (image_base <= api_ptr < image_base + total):
        raise PluginFault("psyn_plugin_entry returned a pointer outside the image")

    machine.init_array = []
    if (h.init_array_count > 0 and
            h.init_array_offset + h.init_array_count * 4 <= loaded):
        for k in range(h.init_array_count):
            fn = machine.u32(image_base + h.init_array_offset + 4 * k)
            machine.init_array.append(fn)
            if fn != 0:
                machine.call(fn)

    # PsynPluginApi: the two optional trailing entries exist only when
    # the matching header flag is set.
    count = 17
    if h.flags & FLAG_TICK_IDLE or h.flags & FLAG_RANDOMIZE:
        count = 19
    for k, name in enumerate(PLUGIN_API_FUNCTIONS[:count]):
        machine.api[name] = machine.u32(api_ptr + 4 * k)
    if not (h.flags & FLAG_TICK_IDLE):
        machine.api_tick_idle_raw = machine.api.get("voice_tick_idle", 0)
        machine.api["voice_tick_idle"] = 0
    if not (h.flags & FLAG_RANDOMIZE):
        machine.api["randomize_patch"] = 0
    for name, address in machine.api.items():
        if address and not (image_base <= (address & ~1) < image_base + h.code_size):
            raise PluginFault("%s points outside .text: 0x%08x" % (name, address))
        if address and not (address & 1):
            raise PluginFault("%s lacks the Thumb bit: 0x%08x" % (name, address))

def _patch_movw_movt(machine, addr, imm16):
    hw1, hw2 = struct.unpack("<HH", machine.uc.mem_read(addr, 4))
    imm4 = (imm16 >> 12) & 0xF
    i_bit = (imm16 >> 11) & 1
    imm3 = (imm16 >> 8) & 7
    imm8 = imm16 & 0xFF
    hw1 = (hw1 & ~0x040F & 0xFFFF) | (i_bit << 10) | imm4
    hw2 = (hw2 & ~0x70FF & 0xFFFF) | (imm3 << 12) | imm8
    machine.uc.mem_write(addr, struct.pack("<HH", hw1, hw2))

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
    has_voice = any(sec["name"] == "Voice" or sec["short"] == "Voice"
                    or any(sub["name"] == "Voice" for sub in sec.get("subsections", []))
                    for layout in ("flat", "l23", "l33") for sec in meta.get(layout, []))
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


# SynthPatchEditor.cpp:1418–1510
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
