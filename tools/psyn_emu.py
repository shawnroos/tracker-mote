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
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emu.abi import ARENA_BASE, ARENA_SIZE
from emu.checks.load import run_generic
from emu.checks.patches import run_patches
from emu.checks.self_test import run_self_test
from emu.checks.suite import run_sample_suite
from emu.firmware import firmware_deserialize, firmware_params
from emu.machine import Machine
from emu.signal import read_wav_pcm
from psyn_common import PluginFault, Report


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("psyn", help="plugin under test (SKAN.psyn)")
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

    if args.patches_only and args.sample:
        parser.error("use --sample or --patches-only, not both")
    if not args.sample and any((args.json, args.map, args.cpu_baseline, args.reference,
                                args.mod_reference, args.legacy_patch_dir)):
        parser.error("measurements and reference comparisons require --sample")
    if args.patch_dir and not (args.sample_dir and (args.patches_only or args.sample)):
        parser.error("--patch-dir requires --sample-dir and either --patches-only or --sample")
    for path in (args.sample, args.reference, args.mod_reference, args.map, args.cpu_baseline):
        if path and not os.path.isfile(path):
            parser.error("input not found: " + path)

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
        elif args.sample:
            run_self_test(args.psyn, report)
            run_sample_suite(args.psyn, report, args.sample, args.reference, args.json,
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
