import os
import struct
from emu.abi import HOST_BASE, HOST_SIZE, UC_PROT_ALL
from emu.machine import Machine
from psyn_common import PluginFault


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
