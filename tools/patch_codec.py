#!/usr/bin/env python3
"""Reader/writer for Tracker CE synth .patch files.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

A .patch is one nanopb-encoded `polysynth.Patch` message (tracker-ce
synth/source/patch/Patch.proto), optionally followed by an end token and
embedded PCM. This module mirrors the message layout of the generated
descriptors (Patch.pb.h, Sequence.pb.h) and nanopb's encoding rules:

  SINGULAR  proto3 scalar/string: written only when non-zero / non-empty
  OPTIONAL  has_<field> flag: written whenever present, even if zero
  FIXARRAY  fixed_count array: every element is always written
            (sub-messages one by one, scalars packed)
  REPEATED  pointer array: one entry per element

`python3 patch_codec.py roundtrip <dir>` decodes and re-encodes every .patch
under <dir> and requires the result to be byte-identical. Run on the factory
patches shipped with the firmware, that is the proof the writer produces the
serializer's exact wire format.
"""

import os
import struct
import sys

END_TOKEN = struct.pack("<I", 0x5423526E)   # kProtobufEndToken

# (field number, name, label, type[, count]) - order as in the *_FIELDLIST macros.
SCHEMA = {
    "Param": [(1, "value", "OPTIONAL", "float")],
    "SampleFormat": [(1, "channels", "SINGULAR", "int32"),
                     (2, "sampleRate", "SINGULAR", "int32"),
                     (3, "samples", "SINGULAR", "int32"),
                     (4, "waveSize", "SINGULAR", "int32")],
    "Sample": [(1, "filePath", "SINGULAR", "string"),
               (2, "embbeddedSample", "OPTIONAL", "SampleFormat")],
    "ParamModifier": [(1, "paramId", "SINGULAR", "int32"),
                      (2, "amount", "SINGULAR", "float")],
    "Macro": [(1, "name", "SINGULAR", "string"),
              (2, "bipolar", "SINGULAR", "bool"),
              (3, "modifiersCount", "SINGULAR", "int32"),
              (4, "modifiers", "FIXARRAY", "ParamModifier", 6)],
    "ArpConfig": [(1, "style", "SINGULAR", "uenum"),
                  (2, "octaveRange", "SINGULAR", "int32")],
    "SeqConfig": [(1, "rootNote", "SINGULAR", "int32"),
                  (2, "scaleScheme", "SINGULAR", "fixed64")],
    "Config": [(1, "mode", "SINGULAR", "uenum"),
               (2, "arp", "OPTIONAL", "ArpConfig"),
               (3, "seq", "OPTIONAL", "SeqConfig")],
    "Step": [(1, "note", "SINGULAR", "int32"),
             (2, "chordScheme", "FIXARRAY", "fixed64", 2),
             (3, "length", "SINGULAR", "int32")],
    "Sequence": [(1, "stepCount", "SINGULAR", "int32"),
                 (2, "sequence", "FIXARRAY", "Step", 64),
                 (3, "rootNote", "SINGULAR", "int32"),
                 (4, "scaleScheme", "SINGULAR", "int32")],
    "Sequencer": [(1, "config", "OPTIONAL", "Config"),
                  (2, "sequence", "OPTIONAL", "Sequence")],
    "Patch": [(1, "instrumentTypeId", "SINGULAR", "int32"),
              (2, "instrumentTypeVersion", "SINGULAR", "int32"),
              (3, "patchMessageVersion", "SINGULAR", "int32"),
              (4, "reserved1", "SINGULAR", "int32"),
              (5, "reserved2", "SINGULAR", "int32"),
              (6, "params", "REPEATED", "Param"),
              (7, "samples", "FIXARRAY", "Sample", 4),
              (8, "macros", "FIXARRAY", "Macro", 8),
              (9, "sequencer", "OPTIONAL", "Sequencer")],
}

MAX_STRING = {"filePath": 256, "name": 32}   # (nanopb).max_length
SCALARS = ("int32", "uenum", "bool", "float", "fixed64", "string")


class PatchFormatError(Exception):
    pass


# ---- wire primitives -------------------------------------------------------
def write_varint(value):
    value &= 0xFFFFFFFFFFFFFFFF       # negative int32 is sign-extended to 64 bits
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def read_varint(data, pos):
    value = 0
    shift = 0
    while True:
        if pos >= len(data):
            raise PatchFormatError("truncated varint")
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return value, pos
        if shift > 70:
            raise PatchFormatError("varint too long")


def to_int32(value):
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value & 0x80000000 else value


def float_bits(value):
    return struct.pack("<f", value)


WIRE_TYPE = {"int32": 0, "uenum": 0, "bool": 0, "float": 5, "fixed64": 1, "string": 2}


def default_of(kind):
    if kind == "string":
        return ""
    if kind == "float":
        return 0.0
    if kind == "bool":
        return False
    return 0


def new_message(type_name):
    """A message with every field at its default, as PatchPb{} is in C."""
    msg = {}
    for field in SCHEMA[type_name]:
        _number, name, label, kind = field[:4]
        if label == "REPEATED":
            msg[name] = []
        elif label == "FIXARRAY":
            count = field[4]
            msg[name] = [default_of(kind) if kind in SCALARS else new_message(kind)
                         for _ in range(count)]
        elif label == "OPTIONAL":
            msg[name] = None            # None == has_<field> is false
        else:
            msg[name] = default_of(kind)
    return msg


def encode_scalar(kind, value):
    if kind in ("int32", "uenum"):
        return write_varint(int(value))
    if kind == "bool":
        return write_varint(1 if value else 0)
    if kind == "float":
        return float_bits(value)
    if kind == "fixed64":
        return struct.pack("<Q", int(value) & 0xFFFFFFFFFFFFFFFF)
    if kind == "string":
        raw = value.encode("utf-8")
        return write_varint(len(raw)) + raw
    raise PatchFormatError("unknown scalar " + kind)


def is_default(kind, value):
    if kind == "float":
        return float_bits(value) == b"\0\0\0\0"   # nanopb compares bytes: -0.0 is written
    if kind == "string":
        return value == ""
    return not value


def encode_message(type_name, msg):
    out = bytearray()
    for field in SCHEMA[type_name]:
        number, name, label, kind = field[:4]
        value = msg[name]
        is_scalar = kind in SCALARS
        if name in MAX_STRING and is_scalar and len(value.encode("utf-8")) > MAX_STRING[name]:
            raise PatchFormatError("%s longer than %d bytes" % (name, MAX_STRING[name]))
        if label == "SINGULAR":
            if is_scalar:
                if not is_default(kind, value):
                    out += write_varint((number << 3) | WIRE_TYPE[kind]) + encode_scalar(kind, value)
            else:
                raise PatchFormatError("singular sub-message not used by this schema")
        elif label == "OPTIONAL":
            if value is None:
                continue
            if is_scalar:
                out += write_varint((number << 3) | WIRE_TYPE[kind]) + encode_scalar(kind, value)
            else:
                body = encode_message(kind, value)
                out += write_varint((number << 3) | 2) + write_varint(len(body)) + body
        elif label == "FIXARRAY":
            if len(value) != field[4]:
                raise PatchFormatError("%s needs exactly %d elements" % (name, field[4]))
            if is_scalar:           # packed
                body = b"".join(encode_scalar(kind, v) for v in value)
                out += write_varint((number << 3) | 2) + write_varint(len(body)) + body
            else:
                for element in value:
                    body = encode_message(kind, element)
                    out += write_varint((number << 3) | 2) + write_varint(len(body)) + body
        elif label == "REPEATED":
            for element in value:
                body = encode_message(kind, element)
                out += write_varint((number << 3) | 2) + write_varint(len(body)) + body
    for _number, raw in msg.get("_unknown", []):
        out += raw
    return bytes(out)


def decode_scalar(kind, data, pos, wire):
    if wire != WIRE_TYPE[kind]:
        raise PatchFormatError("wire type %d for a %s field" % (wire, kind))
    if kind in ("int32", "uenum"):
        value, pos = read_varint(data, pos)
        return (to_int32(value) if kind == "int32" else value), pos
    if kind == "bool":
        value, pos = read_varint(data, pos)
        return bool(value), pos
    if kind == "float":
        return struct.unpack_from("<f", data, pos)[0], pos + 4
    if kind == "fixed64":
        return struct.unpack_from("<Q", data, pos)[0], pos + 8
    length, pos = read_varint(data, pos)
    return data[pos:pos + length].decode("utf-8"), pos + length


def decode_message(type_name, data):
    msg = new_message(type_name)
    fields = {f[0]: f for f in SCHEMA[type_name]}
    seen_fixed = {}
    pos = 0
    while pos < len(data):
        key, pos = read_varint(data, pos)
        number, wire = key >> 3, key & 7
        if number not in fields:
            # nanopb skips fields it does not know (older firmware wrote a
            # field 10 into some factory patches). Keep the raw bytes so a
            # re-encode stays byte-identical.
            start = pos
            if wire == 0:
                _v, pos = read_varint(data, pos)
            elif wire == 1:
                pos += 8
            elif wire == 5:
                pos += 4
            elif wire == 2:
                length, pos = read_varint(data, pos)
                pos += length
            else:
                raise PatchFormatError("%s: field %d has wire type %d" % (type_name, number, wire))
            if pos > len(data):
                raise PatchFormatError("%s: truncated unknown field %d" % (type_name, number))
            msg.setdefault("_unknown", []).append((number, write_varint(key) + data[start:pos]))
            continue
        field = fields[number]
        _n, name, label, kind = field[:4]
        is_scalar = kind in SCALARS
        if label in ("SINGULAR", "OPTIONAL") and is_scalar:
            msg[name], pos = decode_scalar(kind, data, pos, wire)
            continue
        if wire != 2:
            raise PatchFormatError("%s.%s: expected a length-delimited field" % (type_name, name))
        length, pos = read_varint(data, pos)
        body = data[pos:pos + length]
        if len(body) != length:
            raise PatchFormatError("%s.%s: truncated" % (type_name, name))
        pos += length
        if label == "OPTIONAL":
            msg[name] = decode_message(kind, body)
        elif label == "REPEATED":
            msg[name].append(decode_message(kind, body))
        elif label == "FIXARRAY":
            if is_scalar:
                values = []
                p = 0
                while p < len(body):
                    v, p = decode_scalar(kind, body, p, WIRE_TYPE[kind])
                    values.append(v)
                if len(values) != field[4]:
                    raise PatchFormatError("%s.%s: wrong size for fixed count field" % (type_name, name))
                msg[name] = values
            else:
                index = seen_fixed.get(name, 0)
                if index >= field[4]:
                    raise PatchFormatError("%s.%s: too many elements" % (type_name, name))
                msg[name][index] = decode_message(kind, body)
                seen_fixed[name] = index + 1
    for field in SCHEMA[type_name]:
        _n, name, label, kind = field[:4]
        if label == "FIXARRAY" and kind not in SCALARS and name in seen_fixed \
                and seen_fixed[name] != field[4]:
            # nanopb: "wrong size for fixed count field"
            raise PatchFormatError("%s.%s: %d of %d elements" % (type_name, name, seen_fixed[name], field[4]))
    return msg


def split_embedded(data):
    """Returns (protobuf bytes, trailing bytes starting at the end token)."""
    # The firmware's reader stops at the first position where the next four
    # bytes equal the token while pb_decode asks for a new field tag. A
    # scan for the token is enough for files without embedded samples.
    index = data.find(END_TOKEN)
    if index < 0:
        return data, b""
    try:
        decode_message("Patch", data[:index])
        return data[:index], data[index:]
    except (PatchFormatError, struct.error, UnicodeDecodeError):
        return data, b""


def decode_patch(data):
    body, tail = split_embedded(data)
    return decode_message("Patch", body), tail


def encode_patch(patch, tail=b""):
    return encode_message("Patch", patch) + tail


def default_sequencer():
    """What PatchImpl::serialize() writes when the patch has no sequence."""
    seq = new_message("Sequencer")
    seq["config"] = new_message("Config")
    seq["config"]["mode"] = 0                       # polysynth_SeqMode_Off
    seq["config"]["arp"] = new_message("ArpConfig")
    seq["config"]["arp"]["style"] = 3               # polysynth_ArpStyle_Random
    seq["config"]["arp"]["octaveRange"] = 1
    seq["config"]["seq"] = new_message("SeqConfig")
    seq["sequence"] = new_message("Sequence")
    return seq


def roundtrip(root):
    total = 0
    bad = []
    engines = {}
    for folder, _dirs, files in sorted(os.walk(root)):
        for name in sorted(files):
            if not name.endswith(".patch") or name.startswith("."):
                continue
            path = os.path.join(folder, name)
            data = open(path, "rb").read()
            total += 1
            try:
                patch, tail = decode_patch(data)
                again = encode_patch(patch, tail)
            except (PatchFormatError, struct.error, UnicodeDecodeError) as e:
                bad.append("%s: %s" % (path, e))
                continue
            if again != data:
                bad.append("%s: re-encoded bytes differ" % path)
            engine = os.path.basename(folder)
            entry = engines.setdefault(engine, {"files": 0, "params": set(), "ids": set()})
            entry["files"] += 1
            entry["params"].add(len(patch["params"]))
            entry["ids"].add(patch["instrumentTypeId"])
            for number, _raw in patch.get("_unknown", []):
                entry.setdefault("unknown", set()).add(number)
    for engine, entry in sorted(engines.items()):
        extra = ""
        if entry.get("unknown"):
            extra = ", unknown field(s) %s kept verbatim" % sorted(entry["unknown"])
        print("  %-6s %3d patches, type id %s, %s parameters%s" % (
            engine, entry["files"], sorted(entry["ids"]), sorted(entry["params"]), extra))
    for line in bad[:10]:
        print("  FAIL  " + line)
    print("%d of %d factory patches decode and re-encode byte-identically"
          % (total - len(bad), total))
    return 0 if total > 0 and not bad else 1


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "roundtrip":
        return roundtrip(sys.argv[2])
    if len(sys.argv) == 3 and sys.argv[1] == "dump":
        import json
        patch, tail = decode_patch(open(sys.argv[2], "rb").read())
        patch["sequencer"] = "(omitted)" if patch["sequencer"] else None
        print(json.dumps(patch, indent=1))
        print("trailing bytes: %d" % len(tail))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
