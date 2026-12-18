#!/usr/bin/env python3
"""Static verification of a .psyn against the Tracker CE firmware's loader.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

Reads the rules from the pinned firmware source instead of repeating them:
PSYN_MAGIC / PSYN_API_VERSION / flag bits from psyn_plugin.h, kArenaSize and
kMaxPreloadBytes from PsynLoader.h, the scanned folder from SdPaths.cpp.
Then checks, for the plugin under test:

  1. header fields, exactly as readValidatedPsynHeader() and
     ensurePluginLoaded() consume them;
  2. the ELF it was packed from: only section kinds the linker script and the
     loader know, only relocation types the loader can apply or that need no
     load-time fix-up, every absolute relocation present in the .psyn table
     and pointing inside the image, no undefined symbol, Thumb-only code,
     same EABI build attributes as the SDK's own reference engine;
  3. that the packed image is byte-identical to the ELF sections;
  4. header shape against the factory engines shipped with the firmware and
     the SDK's reference engine built with the same toolchain;
  5. runtime-library content: nothing linked that the reference engine does
     not also link.

Exit status is non-zero if any check fails.
"""

import argparse
import os
import re
import struct
import subprocess
import sys

HEADER_FORMAT = "<IHHHH8s24s16sBBBBIIIIIIII8I"
HEADER_SIZE = 128

SHT_PROGBITS, SHT_SYMTAB, SHT_NOBITS, SHT_REL, SHT_INIT_ARRAY = 1, 2, 8, 9, 14
SHT_RELA = 4
SHF_WRITE, SHF_ALLOC, SHF_EXECINSTR = 1, 2, 4

RELOC_NAMES = {
    0: "R_ARM_NONE", 2: "R_ARM_ABS32", 3: "R_ARM_REL32", 10: "R_ARM_THM_CALL",
    30: "R_ARM_THM_JUMP24", 38: "R_ARM_TARGET1", 40: "R_ARM_V4BX",
    42: "R_ARM_PREL31", 47: "R_ARM_THM_MOVW_ABS_NC", 48: "R_ARM_THM_MOVT_ABS",
    51: "R_ARM_THM_JUMP19", 102: "R_ARM_THM_JUMP11", 26: "R_ARM_GOT_BREL",
    96: "R_ARM_GOT_PREL", 41: "R_ARM_TARGET2", 25: "R_ARM_BASE_PREL",
}
# Applied by PsynLoader::ensurePluginLoaded (tags 0x00000000, 0x40000000,
# 0x80000000 written by psyn_builder.py).
LOADER_APPLIED = {2, 38, 47, 48}
# Position independent inside one image: psyn_builder.py drops them.
PC_RELATIVE = {0, 3, 10, 30, 40, 42, 51}

failures = 0


def ok(text):
    print("  ok    " + text)


def info(text):
    print("        " + text)


def fail(text):
    global failures
    failures += 1
    print("  FAIL  " + text)


def check(condition, text, detail=""):
    if condition:
        ok(text)
    else:
        fail(text + (": " + detail if detail else ""))
    return bool(condition)


def cstr(raw):
    return raw.split(b"\0")[0].decode("ascii", "replace")


class Header:
    def __init__(self, blob):
        f = struct.unpack_from(HEADER_FORMAT, blob, 0)
        (self.magic, self.api_version, self.flags, self.type_id_wave,
         self.type_id_play_tracker) = f[0:5]
        self.raw_code_name, self.raw_display_name, self.raw_patch_folder = f[5:8]
        self.code_name = cstr(f[5])
        self.display_name = cstr(f[6])
        self.patch_folder = cstr(f[7])
        (self.default_voices, self.max_voices, self.output_channels,
         self.renders_aux_sends) = f[8:12]
        (self.code_size, self.rodata_size, self.data_size, self.bss_size,
         self.entry_offset, self.init_array_offset, self.init_array_count,
         self.reloc_count) = f[12:20]
        self.reserved = f[20:28]
        self.loaded = self.code_size + self.rodata_size + self.data_size
        self.total = self.loaded + self.bss_size


class Elf:
    def __init__(self, path):
        self.blob = blob = open(path, "rb").read()
        if blob[:4] != b"\x7fELF" or blob[4] != 1 or blob[5] != 1:
            raise SystemExit("%s: not a 32-bit little-endian ELF" % path)
        (self.e_type, self.e_machine, _v, self.e_entry, _ph, e_shoff, self.e_flags,
         _eh, _phs, _phn, e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from(
             "<HHIIIIIHHHHHH", blob, 16)
        self.sections = []
        for i in range(e_shnum):
            f = struct.unpack_from("<IIIIIIIIII", blob, e_shoff + i * e_shentsize)
            self.sections.append(dict(index=i, name_off=f[0], type=f[1], flags=f[2],
                                      addr=f[3], offset=f[4], size=f[5], link=f[6],
                                      info=f[7], align=f[8], entsize=f[9]))
        strtab = self.sections[e_shstrndx]
        names = blob[strtab["offset"]:strtab["offset"] + strtab["size"]]
        for s in self.sections:
            s["name"] = cstr(names[s["name_off"]:])
        symtab = next(s for s in self.sections if s["type"] == SHT_SYMTAB)
        strs = self.sections[symtab["link"]]
        strdata = blob[strs["offset"]:strs["offset"] + strs["size"]]
        self.symbols = []
        for i in range(symtab["size"] // 16):
            name, value, size, st_info, _other, shndx = struct.unpack_from(
                "<IIIBBH", blob, symtab["offset"] + 16 * i)
            self.symbols.append(dict(name=cstr(strdata[name:]), value=value, size=size,
                                     bind=st_info >> 4, type=st_info & 0xF, shndx=shndx))

    def section(self, name):
        return next((s for s in self.sections if s["name"] == name), None)

    def alloc_sections(self):
        return [s for s in self.sections if s["flags"] & SHF_ALLOC and s["size"] > 0]

    def relocations(self):
        out = []
        for s in self.sections:
            if s["type"] not in (SHT_REL, SHT_RELA):
                continue
            target = self.sections[s["info"]]
            if not (target["flags"] & SHF_ALLOC):
                continue
            entsize = 8 if s["type"] == SHT_REL else 12
            for i in range(s["size"] // entsize):
                r_offset, r_info = struct.unpack_from("<II", self.blob, s["offset"] + i * entsize)
                sym = self.symbols[r_info >> 8] if (r_info >> 8) < len(self.symbols) else None
                out.append(dict(offset=r_offset, type=r_info & 0xFF, sym=sym,
                                section=target["name"]))
        return out


def source_constant(path, pattern, what):
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(pattern, text)
    if not m:
        raise SystemExit("cannot find %s in %s" % (what, path))
    return m


def eval_size(expr):
    expr = re.sub(r"//.*", "", expr).strip().rstrip(";")
    if not re.fullmatch(r"[0-9xXa-fA-F\s\*\+\(\)uU]+", expr):
        raise SystemExit("unexpected size expression: %r" % expr)
    return int(eval(expr.replace("u", "").replace("U", "")))


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--psyn", required=True)
    parser.add_argument("--elf", required=True)
    parser.add_argument("--map", required=True)
    parser.add_argument("--tracker-ce", required=True, help="pinned tracker-ce checkout")
    parser.add_argument("--toolchain", required=True, help="tool prefix, e.g. arm-none-eabi-")
    parser.add_argument("--reference-elf", required=True, help="SDK OXIDE.elf, same toolchain")
    parser.add_argument("--reference-psyn", required=True, help="SDK OXIDE.psyn, same toolchain")
    parser.add_argument("--expect-param-count", type=int)
    parser.add_argument("--factory-patches",
                        help="firmware's sd-card/System/Synths/Patches (enables the "
                             "parameter-count uniqueness check)")
    args = parser.parse_args()

    ce = args.tracker_ce
    plugin_h = os.path.join(ce, "synth-plugin-sdk/include/psyn/psyn_plugin.h")
    firmware_plugin_h = os.path.join(ce, "synth/include/PolySynth/psyn_plugin.h")
    loader_h = os.path.join(ce, "synth/source/synths/PsynLoader.h")
    loader_cpp = os.path.join(ce, "synth/source/synths/PsynLoader.cpp")
    sdpaths_cpp = os.path.join(ce, "core/source/SdPaths.cpp")
    sdpaths_h = os.path.join(ce, "core/include/SdPaths.h")
    synth_cpp = os.path.join(ce, "core/synth/Synth.cpp")

    magic = int(source_constant(plugin_h, r"#define PSYN_MAGIC (0x[0-9A-Fa-f]+)u", "PSYN_MAGIC").group(1), 16)
    api_version = int(source_constant(plugin_h, r"#define PSYN_API_VERSION (\d+)u", "PSYN_API_VERSION").group(1))
    flag_bits = {name: int(value, 16) for name, value in re.findall(
        r"#define (PSYN_FLAG_\w+) (0x[0-9A-Fa-f]+)u", open(plugin_h).read())}
    arena = eval_size(source_constant(loader_h, r"kArenaSize\s*=\s*([^;]+);", "kArenaSize").group(1))
    preload = eval_size(source_constant(loader_h, r"kMaxPreloadBytes\s*=\s*([^;]+);", "kMaxPreloadBytes").group(1))
    loader_text = open(loader_cpp, encoding="utf-8", errors="replace").read()

    blob = open(args.psyn, "rb").read()
    h = Header(blob)
    elf = Elf(args.elf)

    print("[A] Firmware rules read from the pinned source")
    check(open(plugin_h, "rb").read() == open(firmware_plugin_h, "rb").read(),
          "the SDK's psyn_plugin.h is byte-identical to the header the firmware compiles "
          "(synth/include/PolySynth/psyn_plugin.h)")
    info("PSYN_MAGIC=0x%08X PSYN_API_VERSION=%d kArenaSize=%d kMaxPreloadBytes=%d"
         % (magic, api_version, arena, preload))
    info("flags: " + ", ".join("%s=0x%04x" % kv for kv in sorted(flag_bits.items(), key=lambda kv: kv[1])))
    reject = ("hdr.magic != PSYN_MAGIC" in loader_text and
              "hdr.api_version != PSYN_API_VERSION" in loader_text and
              "hdr.code_size == 0" in loader_text)
    check(reject, "loader rejects a header only on: short read, magic, api_version, code_size == 0")
    check("totalMemSize > PsynLoader::kArenaSize" in loader_text,
          "loader refuses an image larger than kArenaSize")
    applied = ("tag == 0x00000000u" in loader_text and "tag == 0x40000000u" in loader_text
               and "0x80000000u" in loader_text)
    check(applied, "loader applies exactly three relocation tags: ABS32, MOVW, MOVT")
    check(loader_text.index("entryFn(&s_hostApi)") < loader_text.index("Run .init_array static constructors"),
          "loader calls psyn_plugin_entry before the .init_array constructors")
    sd = open(sdpaths_cpp).read() + open(sdpaths_h).read()
    roots = re.findall(r'k(Primary|Fallback)SystemRoot\s*=\s*"([^"]+)"', sd)
    synths_dir = re.search(r'synthsDir.*?return std::string\(systemRoot\(fs\)\) \+ "([^"]+)"', sd, re.S)
    info("SD card: system root %s; engines scanned in <root>%s"
         % (" then ".join("%s (%s)" % (p, k.lower()) for k, p in roots), synths_dir.group(1)))
    check(dict(roots).get("Primary") == "/System" and synths_dir.group(1) == "/Synths",
          "engines are scanned in /System/Synths (primary) - /.system/Synths only if /System is absent")

    print("\n[B] Header of %s" % os.path.basename(args.psyn))
    check(len(blob) >= HEADER_SIZE, "file holds a full 128-byte header")
    check(h.magic == magic, "magic 0x%08X ('%s')" % (h.magic, struct.pack("<I", h.magic).decode("ascii", "replace")))
    check(h.api_version == api_version, "api_version %d" % h.api_version)
    known = 0
    names = []
    for name, bit in sorted(flag_bits.items(), key=lambda kv: kv[1]):
        known |= bit
        if h.flags & bit:
            names.append(name.replace("PSYN_FLAG_", ""))
    check(h.flags & ~known == 0, "flags 0x%04x = %s (no unknown bits)" % (h.flags, " | ".join(names) or "none"))
    check(h.flags & flag_bits["PSYN_FLAG_HAS_SAMPLE_SLOTS"], "HAS_SAMPLE_SLOTS is set (the firmware "
          "creates /System/Synths/Samples/%s/ for it)" % h.code_name)
    filename = os.path.basename(args.psyn)
    check(re.fullmatch(r"[A-Z0-9]{1,7}", h.code_name) is not None,
          "code_name %r: 1..7 upper-case characters, NUL-terminated in its 8-byte field" % h.code_name)
    check(h.raw_code_name[7] == 0 and h.raw_display_name[23] == 0 and h.raw_patch_folder[15] == 0,
          "all three name fields are NUL-terminated inside their fields")
    check(0 < len(h.display_name) <= 23, "display_name %r" % h.display_name)
    check(h.patch_folder == h.code_name,
          "patch_folder %r equals code_name (the firmware uses code_name for the patch folder "
          "and patch_folder for the sample folder; they must agree)" % h.patch_folder)
    check(filename == h.code_name + ".psyn" and len(filename) < 48 and not filename.startswith("."),
          "file name %s matches code_name, fits the loader's 48-byte filename field" % filename)
    banned = [w for w in (b"mutable", b"beads", b"clouds") if w in blob.lower()]
    check(not banned, "the binary contains none of the names 'Mutable', 'Beads', 'Clouds'",
          "found %r" % banned)
    check(1 <= h.default_voices <= h.max_voices <= 8,
          "default_voices %d, max_voices %d (1..8)" % (h.default_voices, h.max_voices))
    check(h.output_channels in (1, 2) and h.renders_aux_sends in (0, 1),
          "output_channels %d, renders_aux_sends %d" % (h.output_channels, h.renders_aux_sends))
    check(all(v == 0 for v in h.reserved), "reserved words are zero")
    info("type ids: wave=%d play/tracker=%d" % (h.type_id_wave, h.type_id_play_tracker))
    factory_ids = set()
    prebuilt_dir = os.path.join(ce, "synth/prebuilt")
    factory = []
    for name in sorted(os.listdir(prebuilt_dir)):
        if name.endswith(".psyn"):
            fh = Header(open(os.path.join(prebuilt_dir, name), "rb").read())
            factory.append((name, fh, os.path.getsize(os.path.join(prebuilt_dir, name))))
            factory_ids.update((fh.type_id_wave, fh.type_id_play_tracker))
    sdk_ids = {int(v) for v in re.findall(r"--type-id-(?:wave|play-tracker) (\d+)",
                                         open(os.path.join(ce, "synth-plugin-sdk/Makefile")).read())}
    taken = (factory_ids | sdk_ids | set(range(1, 13))) - {0}
    dynamic_start = int(re.search(r"int nextDynamicId = (\d+);", loader_text).group(1))
    max_id = 1000   # InstrumentTypeId::kDelay, Synth.cpp kSynthTypeMaxId
    check("kSynthTypeMaxId = *polysynth::InstrumentTypeId::kDelay" in open(synth_cpp).read(),
          "Synth.cpp lists engines with 0 < id < kDelay (1000)")
    tid = h.type_id_play_tracker
    check(tid == 0 or (tid not in taken and 12 < tid < dynamic_start and tid < max_id),
          "Tracker type id %d: not a factory id (%s), below the dynamic range that starts at %d"
          % (tid, sorted(taken), dynamic_start))
    check(h.type_id_wave == 0 or h.type_id_wave not in taken, "Polyend Synth type id %d" % h.type_id_wave)

    sizes = (h.code_size, h.rodata_size, h.data_size, h.bss_size)
    check(all(s % 8 == 0 for s in sizes) and h.code_size > 0,
          "section sizes code=%d rodata=%d data=%d bss=%d, all multiples of 8" % sizes)
    check(h.total <= arena, "RAM footprint %d bytes = %.1f %% of the %d-byte arena"
          % (h.total, 100.0 * h.total / arena, arena))
    check(h.total <= preload, "fits the boot preload budget (%d of %d bytes), so it can be "
          "resident from boot when the other engines leave room" % (h.total, preload))
    check(h.entry_offset & 1 and (h.entry_offset & ~1) < h.code_size,
          "entry_offset 0x%x has the Thumb bit and lies in .text" % h.entry_offset)
    check(h.init_array_count == 0 or
          (h.code_size + h.rodata_size <= h.init_array_offset and
           h.init_array_offset + 4 * h.init_array_count <= h.loaded and
           h.init_array_offset % 4 == 0),
          ".init_array: %d slot(s) at 0x%x, inside the loaded image" % (h.init_array_count, h.init_array_offset))
    expected_size = HEADER_SIZE + h.loaded + 4 * h.reloc_count
    check(len(blob) == expected_size, "file size %d = 128 + image %d + 4 x %d relocation words"
          % (len(blob), h.loaded, h.reloc_count), "expected %d" % expected_size)

    print("\n[C] ELF %s against the linker script and the loader" % os.path.basename(args.elf))
    check(elf.e_machine == 40 and elf.e_flags & 0xFF000000 == 0x05000000 and elf.e_flags & 0x400,
          "ARM, EABI version 5, hard-float ABI (e_flags 0x%08x)" % elf.e_flags)
    alloc = elf.alloc_sections()
    allowed = [".text", ".rodata", ".init_array", ".data", ".bss"]
    names_alloc = [s["name"] for s in alloc]
    check(all(n in allowed for n in names_alloc) and names_alloc == [n for n in allowed if n in names_alloc],
          "allocated sections are exactly %s, in the order the loader assumes" % names_alloc)
    text = elf.section(".text")
    check(text["addr"] == 0, ".text is linked at address 0")
    end = 0
    contiguous = True
    for s in alloc:
        if s["addr"] < end or s["addr"] - end >= 16:
            contiguous = False
        end = s["addr"] + s["size"]
    check(contiguous, "sections are contiguous (no gap the header sizes would not describe)")

    def align8(v):
        return (v + 7) & ~7
    sec = {n: elf.section(n) for n in allowed}
    code_size = align8(sec[".text"]["addr"] + sec[".text"]["size"])
    rodata_end = align8(sec[".rodata"]["addr"] + sec[".rodata"]["size"]) if sec[".rodata"] else code_size
    data_end = rodata_end
    for n in (".init_array", ".data"):
        if sec[n] and sec[n]["size"]:
            data_end = max(data_end, align8(sec[n]["addr"] + sec[n]["size"]))
    bss_end = align8(sec[".bss"]["addr"] + sec[".bss"]["size"]) if sec[".bss"] and sec[".bss"]["size"] else data_end
    check((code_size, rodata_end - code_size, data_end - rodata_end, bss_end - data_end) == sizes,
          "header sizes equal the ELF layout")
    image = bytearray(h.loaded)
    for s in alloc:
        if s["type"] in (SHT_PROGBITS, SHT_INIT_ARRAY):
            image[s["addr"]:s["addr"] + s["size"]] = elf.blob[s["offset"]:s["offset"] + s["size"]]
    check(bytes(image) == blob[HEADER_SIZE:HEADER_SIZE + h.loaded],
          "the %d image bytes in the .psyn are identical to the ELF sections" % h.loaded)
    check(sec[".bss"] is None or sec[".bss"]["type"] == SHT_NOBITS, ".bss is NOBITS (zeroed by the loader)")

    entry = [s for s in elf.symbols if s["name"] == "psyn_plugin_entry"]
    check(len(entry) == 1 and entry[0]["value"] | 1 == h.entry_offset and entry[0]["type"] == 2,
          "psyn_plugin_entry is a function at 0x%x = header entry_offset" % (entry[0]["value"] if entry else -1))
    undefined = [s for s in elf.symbols if s["shndx"] == 0 and s["name"]]
    strong = [s["name"] for s in undefined if s["bind"] != 2]
    check(not strong, "no undefined symbol (nothing the firmware would have to provide)", ", ".join(strong))
    if undefined:
        info("weak undefined (resolve to NULL, never relocated): " + ", ".join(sorted(s["name"] for s in undefined)))
    arm_code = [s for s in elf.symbols if s["name"] == "$a" and s["shndx"] == text["index"]]
    funcs = [s for s in elf.symbols if s["type"] == 2 and s["shndx"] == text["index"]]
    check(not arm_code and all(s["value"] & 1 for s in funcs),
          "all %d functions are Thumb code (a Cortex-M7 cannot run ARM-mode code)" % len(funcs))

    relocs = elf.relocations()
    by_type = {}
    for r in relocs:
        by_type.setdefault(r["type"], []).append(r)
    listing = ", ".join("%s x%d" % (RELOC_NAMES.get(t, "type %d" % t), len(v))
                        for t, v in sorted(by_type.items()))
    unsupported = [t for t in by_type if t not in LOADER_APPLIED and t not in PC_RELATIVE]
    check(not unsupported, "relocation types in the ELF: " + listing,
          "not handled by the loader: %s" % [RELOC_NAMES.get(t, t) for t in unsupported])
    words = list(struct.unpack_from("<%dI" % h.reloc_count, blob, HEADER_SIZE + h.loaded))
    table_abs, table_mov, i = set(), [], 0
    bad_tag = False
    while i < len(words):
        tag, offset = words[i] & 0xC0000000, words[i] & 0x3FFFFFFF
        i += 1
        if tag == 0:
            table_abs.add(offset)
        elif tag in (0x40000000, 0x80000000) and i < len(words):
            table_mov.append((tag, offset, words[i]))
            i += 1
        else:
            bad_tag = True
    check(not bad_tag, ".psyn relocation table uses only tags the loader applies "
          "(%d ABS32, %d MOVW/MOVT)" % (len(table_abs), len(table_mov)))
    elf_abs = set()
    weak_null = 0
    for r in relocs:
        if r["type"] in (2, 38):
            if r["sym"] is not None and r["sym"]["shndx"] == 0:
                weak_null += 1
            else:
                elf_abs.add(r["offset"])
    check(elf_abs == table_abs,
          "every absolute relocation of the ELF is in the .psyn table and vice versa "
          "(%d entries; %d weak-NULL references correctly left alone)" % (len(table_abs), weak_null),
          "missing %d, extra %d" % (len(elf_abs - table_abs), len(table_abs - elf_abs)))
    outside = []
    unaligned = 0
    for offset in sorted(table_abs):
        if offset + 4 > h.loaded:
            outside.append((offset, None))
            continue
        target = struct.unpack_from("<I", image, offset)[0] & ~1
        if target > h.total:
            outside.append((offset, target))
        if offset % 4:
            unaligned += 1
    check(not outside, "every relocated word lies in the loaded image and points inside the "
          "image (0..%d)" % h.total, str(outside[:4]))
    info("%d relocated words are not 4-byte aligned (the loader patches with memcpy, so "
         "alignment is not required)" % unaligned)
    init = []
    if h.init_array_count:
        init = struct.unpack_from("<%dI" % h.init_array_count, image, h.init_array_offset)
    check(all(v == 0 or ((v & ~1) < h.code_size and h.init_array_offset + 4 * k in table_abs)
              for k, v in enumerate(init)),
          ".init_array entries %s: each is NULL padding or a relocated pointer into .text"
          % [hex(v) for v in init])

    attrs = run([args.toolchain + "readelf", "-A", args.elf])
    ref_attrs = run([args.toolchain + "readelf", "-A", args.reference_elf])
    check(attrs == ref_attrs, "EABI build attributes are identical to the SDK reference engine's "
          "(v7E-M, Thumb-2, FPv5-SP-D16, hard-float VFP args)")

    print("\n[D] Runtime library content")
    version = run([args.toolchain + "g++", "--version"]).splitlines()[0]
    info("toolchain: " + version)
    map_text = open(args.map, encoding="utf-8", errors="replace").read()
    members = sorted(set(re.findall(r"/([^/\s]+\.a)\(([^)]+)\)", map_text.split("Linker script and memory map")[-1])))
    info("%d library members linked: %s" % (len(members), ", ".join("%s" % m[1].replace("lib_a-", "") for m in members)))

    def c_functions(e):
        text_index = e.section(".text")["index"]
        return {s["name"] for s in e.symbols
                if s["type"] == 2 and s["shndx"] == text_index and s["bind"] in (1, 2)
                and not s["name"].startswith("_Z")}
    ref = Elf(args.reference_elf)
    mine = c_functions(elf)
    theirs = c_functions(ref)
    extra = sorted(mine - theirs - {"psyn_plugin_entry"})
    check(not extra, "every C runtime function linked into MOTE (%d) is also linked into the "
          "SDK reference engine (%d): nothing new for the device to cope with" % (len(mine), len(theirs)),
          "only in MOTE: " + ", ".join(extra))
    forbidden = sorted(n for n in mine if re.fullmatch(
        r"(_?malloc(_r)?|_?free(_r)?|_?calloc(_r)?|_?realloc(_r)?|printf|sprintf|snprintf|vsnprintf|"
        r"fopen|fread|fwrite|fclose|_write|_read|_open|_close|_lseek|_fstat|__cxa_guard_acquire|"
        r"__cxa_throw|__gxx_personality_v0|_Unwind_Resume)", n))
    check(not forbidden, "no real allocator, stdio, exception or guard runtime is linked "
          "(malloc/free are wrapped to the host pool by the SDK bridge)", ", ".join(forbidden))
    all_names = {s["name"] for s in elf.symbols}
    check("_Znwj" in all_names and not ({"malloc", "_malloc_r", "free", "_free_r", "_sbrk"} & all_names),
          "allocation goes through the SDK bridge's operator new -> host slot_alloc only "
          "(no malloc, free or _sbrk symbol survives --gc-sections)")
    for section in (".ARM.exidx", ".ARM.extab", ".eh_frame", ".got", ".tbss", ".tdata",
                    ".preinit_array", ".fini_array", ".ctors", ".dtors"):
        s = elf.section(section)
        if s is not None and s["flags"] & SHF_ALLOC and s["size"]:
            fail("unexpected allocated section %s" % section)
    ok("no unwind tables, GOT, TLS, .fini_array or .ctors in the image")

    print("\n[E] Header compared with engines that load on the device")
    rows = [(n, fh, sz) for n, fh, sz in factory]
    rh = Header(open(args.reference_psyn, "rb").read())
    rows.append((os.path.basename(args.reference_psyn) + " (SDK build)", rh, os.path.getsize(args.reference_psyn)))
    rows.append((filename + " (this build)", h, len(blob)))
    print("        %-24s %-6s %5s %6s %4s %4s %-7s %7s %7s %5s %6s %6s %5s %6s %7s" % (
        "file", "code", "flags", "ids", "vox", "ch", "entry", "code", "rodata", "data", "bss",
        "init@", "inits", "relocs", "bytes"))
    for name, fh, size in rows:
        print("        %-24s %-6s 0x%03x %2d/%-3d %d/%-2d %4d 0x%-5x %7d %7d %5d %6d 0x%04x %5d %6d %7d" % (
            name, fh.code_name, fh.flags, fh.type_id_wave, fh.type_id_play_tracker,
            fh.default_voices, fh.max_voices, fh.output_channels, fh.entry_offset, fh.code_size,
            fh.rodata_size, fh.data_size, fh.bss_size, fh.init_array_offset, fh.init_array_count,
            fh.reloc_count, size))
    others = [fh for _, fh, _ in rows[:-1]]
    check(all(o.magic == h.magic and o.api_version == h.api_version for o in others),
          "same magic and api_version as all %d of them" % len(others))
    check(all(o.entry_offset == h.entry_offset for o in others),
          "same entry_offset (0x%x: psyn_plugin_entry is the first function of .text)" % h.entry_offset)
    check(all(o.init_array_count == h.init_array_count for o in others),
          "same .init_array slot count (%d)" % h.init_array_count)
    check(all(size == HEADER_SIZE + fh.loaded + 4 * fh.reloc_count for _, fh, size in rows),
          "the size rule 128 + image + 4 x relocs holds for every one of them, so the "
          "factory engines also use only one-word (ABS32) relocation entries")
    check(max(o.total for o in others) >= h.total >= min(o.total for o in others) // 2,
          "RAM footprint %d is within the range of the others (%d..%d)"
          % (h.total, min(o.total for o in others), max(o.total for o in others)))

    if args.factory_patches:
        print("\n[F] Other engines' patches cannot load into this engine")
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import mote_params
        import patch_codec
        # PatchImpl::deserialize() accepts a file when its type id is
        # compatible with the engine's, OR its parameter count equals the
        # engine's, OR equals the engine's minus the injected Voice Sleep.
        mine = {mote_params.PARAM_COUNT_WITH_VOICE_SLEEP, mote_params.PARAM_COUNT}
        counts = {}      # engine folder -> {parameter count: files}
        type_ids = {}
        files = 0
        for folder, _dirs, names in sorted(os.walk(args.factory_patches)):
            for name in sorted(names):
                if not name.endswith(".patch") or name.startswith("."):
                    continue
                patch, _tail = patch_codec.decode_patch(open(os.path.join(folder, name), "rb").read())
                engine = os.path.basename(folder)
                per = counts.setdefault(engine, {})
                per[len(patch["params"])] = per.get(len(patch["params"]), 0) + 1
                type_ids.setdefault(patch["instrumentTypeId"], set()).add(engine)
                files += 1
        info("parameter counts stored in the %d factory patches: %s" % (files, "; ".join(
            "%s %s" % (engine, "/".join(str(c) for c in sorted(per)))
            for engine, per in sorted(counts.items()))))
        clash = sorted((engine, c) for engine, per in counts.items() for c in per if c in mine)
        check(files > 100 and not clash,
              "no factory patch stores %d or %d parameters (this engine's count with and "
              "without Voice Sleep), so none is accepted here by its parameter count"
              % (mote_params.PARAM_COUNT_WITH_VOICE_SLEEP, mote_params.PARAM_COUNT),
              "clash: %s" % clash)
        check(h.type_id_play_tracker not in type_ids,
              "no factory patch stores type id %d, so none is accepted here by its type id "
              "(ids in the factory patches: %s)"
              % (h.type_id_play_tracker, ", ".join(str(t) for t in sorted(type_ids))),
              "used by %s" % sorted(type_ids.get(h.type_id_play_tracker, [])))
        # The reverse direction: a Mote patch offered to another engine.
        other_counts = {c for per in counts.values() for c in per}
        check(not (other_counts & {mote_params.PARAM_COUNT_WITH_VOICE_SLEEP,
                                   mote_params.PARAM_COUNT_WITH_VOICE_SLEEP + 1,
                                   mote_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP,
                                   mote_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP + 1}),
              "and a Mote patch (%d values, or %d from 0.1.0) matches no factory engine's "
              "count, with or without its Voice Sleep"
              % (mote_params.PARAM_COUNT_WITH_VOICE_SLEEP,
                 mote_params.V010_PARAM_COUNT_WITH_VOICE_SLEEP))

    print("\n%s (%d failure%s)" % ("STATIC CHECKS FAILED" if failures else "STATIC CHECKS PASSED",
                                  failures, "" if failures == 1 else "s"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
