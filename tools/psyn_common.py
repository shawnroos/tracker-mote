import struct


HEADER_FORMAT = "<IHHHH8s24s16sBBBBIIIIIIII8I"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
assert HEADER_SIZE == 128


def has_voice_page(meta):
    """PsynLoader injects Voice Sleep only for a Voice page or subsection."""
    return any(section["name"] == "Voice" or section.get("short") == "Voice"
               or any(sub["name"] == "Voice" for sub in section.get("subsections", []))
               for layout in ("flat", "l23", "l33", "pages")
               for section in meta.get(layout, []))


def patch_metadata(machine):
    """Common input to patch writers, whether live or saved as emulator JSON."""
    meta, h = machine.metadata, machine.header
    return {
        "params": [{"id": pid, **p} for pid, p in sorted(meta["params"].items())],
        "pages": meta["flat"],
        "has_voice_sleep": has_voice_page(meta),
        "macros": [{"index": i, **mac} for i, mac in sorted(meta["macros"].items())],
        "sample_slots": meta["sample_slots"],
        "header": {"code_name": h.code_name, "type_id_play_tracker": h.type_id_play_tracker,
                   "flags": h.flags, "max_voices": h.max_voices},
    }


class PluginFault(Exception):
    pass


class Header:
    def __init__(self, blob):
        if len(blob) < HEADER_SIZE:
            raise PluginFault("file shorter than the 128-byte header")
        f = struct.unpack_from(HEADER_FORMAT, blob, 0)
        (self.magic, self.api_version, self.flags, self.type_id_wave,
         self.type_id_play_tracker) = f[0:5]
        self.raw_code_name, self.raw_display_name, self.raw_patch_folder = f[5:8]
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
