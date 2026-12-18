# Mote 0.1.0: report

Mote is a granular sample synth engine for Polyend Tracker CE, packaged as
`MOTE.psyn` for the Tracker+ and Tracker Mini. This report covers what was
built, how it was verified, and what is still unknown.

**The installable bundle is `dist/Mote-0.1.0.zip`** (892,462 bytes, SHA-256
`75b848597fa83926cc3b4ff517d15fafe11958037342e7fa8baa0353a08399b5`; the
`MOTE.psyn` inside is 69,696 bytes, SHA-256
`266e8b1d0852cfcf053cd0a05683aa36799b77b7afb5852be47a6e49b0a164e7`). It was
built and checked on a desktop only. No Tracker was touched, so everything
about real hardware is unverified.

Three things to know before installing:

- **Nobody has heard it.** The renders are checked by numbers (level, peak,
  difference between settings, pitch), not by ear.
- **CPU cost is an estimate.** In the worst case (4 voices, grain pool
  saturated) Mote needs about 1.2 times the instructions that 8 voices of the
  firmware's own `OXIDE` engine need.
- **Two deliberate deviations from the brief and the SDK's defaults** need
  your sign-off: the build uses a downloaded GCC 10.3 instead of the installed
  15.3, and the Tracker type id in the header is fixed at 77 instead of 0.
  Both are explained under "Deviations".

## What was built

| Piece | Where |
| :--- | :--- |
| Plugin: `CustomSynthVoice` with one "Source" sample slot, 22 parameters on 5 pages, 6 macros, patch randomizer | `src/mote.cpp` |
| Voice engine, independent of the SDK: grain scheduler, 12-grain pool, low-pass filter, amp ADSR, limiter | `src/mote_engine.h` |
| Grain DSP adapted from Beads, each file with its MIT header and a list of changes | `src/dsp/` |
| Host harness: scene renderer, engine tests (ASan + UBSan), firmware patch decoder | `host/` |
| Static checker against the loader source | `tools/psyn_check.py` |
| Emulator: runs the ARM binary behind a replica of the firmware's loader | `tools/psyn_emu.py` |
| Patch reader/writer, patch generator, patch checker | `tools/patch_codec.py`, `make_patches.py`, `check_patches.py` |
| Demo samples (3) and factory patches (5), all generated | `tools/make_samples.py`, `tools/make_patches.py` |
| Release assembly | `tools/make_release.py`, `INSTALL.md` |

How the engine meets the brief's required behaviour:

1. **Sample source.** Grains read straight from `patch->getSample(0)`, read
   only. The slot is re-read at the start of every block and every tap is
   bounds-checked against that block's view. Mono, stereo and wider frames are
   handled; the sample's own rate is compensated against 44.1 kHz. With no
   sample, a built-in tone plays (as OXIDE's fallback does).
2. **Grain engine.** Ported from Beads: grain envelope and its shape control,
   the voice-stealing scheduler, 1/sqrt(n) level normalization, randomized
   position, size and pitch, and the trigger generator with sub-sample timing.
   Beads has no hard-coded rate constant: every time constant goes through
   `Init(sample_rate)`, which Beads calls with 48, 32 or 24 kHz depending on
   its quality setting. Mote calls it with 44.1 kHz. The one fixed-sample
   constant, the 256-sample fade near the buffer limits, was kept and shrinks
   for short samples. Grain count is bounded at 12 per voice.
3. **Note to pitch.** MIDI note 60, or the sample's `basePitch` when the file
   name carries a note suffix, plays at original pitch.
4. **Parameters.** Position, Size, Pitch, Fine, Density, Texture, Pos Random,
   Size Random, Pitch Random, Stereo Spread, amp ADSR, low-pass Cutoff and
   Resonance, Trigger (Free / Retrig). Added beyond the brief: Jitter, Scan,
   Key Track, Direction, Volume. Defaults make sound at once.
5. **Polyphony.** `--max-voices 4`, `--default-voices 2`.
6. **Memory.** No heap allocation and no file I/O in the audio path; this is
   checked on the running binary (see below).
7. **Idle sleep.** `--supports-idle-sleep 1`; `isActive()` going false after
   the release is tested natively and in the emulator.

## How it was verified

One command runs everything: `make verify` (about 30 seconds). The final run
printed 147 passed checks, 0 failures and 0 compiler warnings. A fresh clone
of the repository, `./dependencies.sh` and `make verify` produced a
byte-identical `MOTE.psyn`; the full log of the final run is
`build/verify.log`.

| Step | What it shows | Result |
| :--- | :--- | :--- |
| `make` | Builds with the SDK's own flags, linker script and packer | 0 errors, 0 warnings |
| `make test` | Engine under ASan + UBSan: no sample, out-of-range and non-finite parameters, 20 sample sizes x 8 channel counts, source swapped every block, 60,000-block fuzz, pitch accuracy, idle after release | passed |
| `make render` | Six scenes to `host/out/*.wav`: not silent, not clipping, each differs from the default, every parameter has a measurable effect, render is deterministic | passed |
| `make check`, static part | Header, ELF, relocations and library content against the loader source | 54 checks passed |
| `make check`, emulator part | The ARM binary loaded and run as the firmware would | 68 checks passed |
| `make check`, patches | Patch format proven against the firmware's files and decoder, each patch played in the emulator | 17 checks passed |
| `make release` | Bundle and zip built, then re-verified from the zip | 8 checks passed |
| `make check-releases` | Firmware files the checks rely on are identical in released firmware | identical in v1.1.0 and v1.1.1 |

### Render check

Input `build/samples/Mote_Chord.wav` (3.0 s, mono, 44.1 kHz), 4 voices, output
stereo 16-bit:

```
scene                      peak      rms  peak dBFS  description
01_default               0.2857   0.0437     -10.88  factory defaults, one held C-4
02_frozen_drone          0.4761   0.0685      -6.45  frozen position, long overlapping grains
03_scattered_cloud       0.4427   0.0778      -7.08  high density, scattered position and pitch
04_sparse_pitched_up     0.5048   0.0205      -5.94  sparse short grains an octave up
05_scan_filter           0.2714   0.0525     -11.33  scanning through the sample, low-pass at 900 Hz
06_free_mode_stabs       0.3630   0.0318      -8.80  free trigger mode, short notes
```

A scene fails below RMS 0.005 or at peak 0.999 and above. Changing any single
parameter moved the output by between 0.12 (Release) and 2.76 (Resonance)
relative to the default render's RMS; Volume 100 % to 50 % gives 0.499, which
is what it should be.

### Section sizes

```
section            size    addr
.text             50280       0
.rodata           17712   50280
.init_array           8   67992
.data               104   68000
.bss                120   68104

   text	   data	    bss	    dec	    hex	filename
  67992	    112	    120	  68224	  10a80	build/MOTE.elf
```

68,224 bytes of RAM, 3.5 % of the 1,920 KB plugin arena. Each voice allocates
4,960 bytes more, so 4 voices bring Mote to about 88 KB (4.5 %). The seven
factory engines range from 75 KB to 155 KB each.

### CPU estimate

Instruction counts from the emulator, per 128-sample block, averaged over 8
blocks after 40 warm-up blocks, on the demo sample. The budget is one block at
600 MHz: 1,741,497 cycles.

| Scene | Instructions per sample per voice | Share of one core at 1 cycle per instruction |
| :--- | ---: | ---: |
| Mote, default patch, 1 voice | 277 | 2.0 % |
| Mote, default patch, 4 voices | 263 | 7.7 % |
| Mote, Density 120 Hz, Size 250 ms, filter on, 1 voice | 806 | 5.9 % |
| Mote, same, 4 voices (worst case) | 832 | 24.5 % |
| OXIDE (SDK build), default patch, 8 voices | 345 | 20.3 % |

That is roughly 140 instructions per sample of fixed cost per voice plus about
58 per active grain. The per-sample loops contain no division or square root.

What this number is not: a cycle count. It ignores cache misses on sample data
in SDRAM and the cost of the rest of the firmware. At a pessimistic 2 cycles
per instruction the worst case is 49 % of a core. The comparison with OXIDE is
the more useful figure: the Tracker is known to run 8 OXIDE voices, and Mote's
worst case is 1.20 times that load, its default patch at 4 voices 0.38 times.

The grain pool was set to 12 per voice for this reason. Beads uses one pool of
32. With 16 per voice the first version measured 2.6 times the OXIDE load;
reworking the grain loop brought that to 1.7, and a pool of 12 to 1.2.

Render-path stack: 344 bytes with a mono sample (what the Tracker's sample
store delivers), 384 at most. OXIDE uses 296 on the same calls; the factory
engines 176 to 296.

## Deviations from the brief

1. **Toolchain: GCC 10.3, not the installed 15.3.** The brief expected the
   host toolchain to work as the SDK's fallback. It does not: the SDK's own
   `CHIP` and `OXIDE` fail to compile with Arm GNU 15.3, because under
   `-ffreestanding` its libstdc++ no longer provides `<vector>`, `<functional>`
   or `<memory>`. `dependencies.sh` now downloads GNU Arm Embedded 10.3-2021.10
   (the version the SDK names and the firmware's CI uses) and checks its
   SHA-256. Dropping `-ffreestanding` to keep 15.3 would have meant building
   with flags no shipped engine uses.
2. **Tracker type id 77, not 0.** The SDK says to pass 0 for community
   engines. With 0 the loader numbers such engines from 100 in file-name
   order. The firmware's OXIDE is also packed with 0, its factory patches
   store id 100, and projects find their engine by that id. `MOTE.psyn` sorts
   before `OXIDE.psyn`, so Mote would become 100 and OXIDE 101, and projects
   using OXIDE would open on Mote. A fixed id avoids this. 77 is outside the
   factory ids (1 to 12) and below the dynamic range; the loader takes the
   same code path it takes for the factory engines. This follows from reading
   `PsynLoader.cpp` and `Synth.cpp`; it has not been observed on a device.
   One line in the `Makefile` reverts it.
3. **Built-in tone instead of silence with no sample.** The brief allowed
   either. A new patch has an empty Source slot, and a tone confirms the engine
   runs before a sample is involved.
4. **Parameter set.** Five parameters were added (Jitter, Scan, Key Track,
   Direction, Volume) and there is no velocity sensitivity parameter. The total
   is 22 on purpose: the firmware accepts a patch whose parameter count matches
   the active engine, and 22 (23 with Voice Sleep) matches no factory engine.
5. **Grain pool of 12 per voice** instead of Beads' single pool of 32, for the
   CPU reason above.
6. **Host harness scope.** The native harness drives the engine core, not the
   SDK voice class: the SDK's C++ bridge replaces global `operator new` and
   defines libc stubs, which does not sit well in a desktop program. The
   bridge and the voice class are exercised in the emulator instead, as the
   real ARM binary.
7. **Third-party sources** are pinned sparse clones made by `dependencies.sh`,
   not git submodules (the brief allowed either). `eurorack` and `stmlib` are
   fetched for reference; the files Mote needs were copied into `src/dsp/`.
8. **Density tops out at 120 Hz** (Beads: 130.8 Hz), and Size is set in
   seconds rather than through Beads' knob law.

### Review of the earlier commit `3643ee6`

Kept: the pinned commit SHAs, the sparse shallow `fetch()` helper, `LICENSE`
with the Polyend and Émilie Gillet notices, the `.gitignore` base.

Fixed: `dependencies.sh` was not executable; its tracker-ce path list left out
the loader, the patch serializer, the factory engines, the factory patches and
the SD path code, all of which the addendum needs; the working tree's sparse
list had drifted from the script and named two paths that do not exist in the
repository; there was no toolchain pin.

## Ready to install?

**Yes, as a first hardware trial with a backed-up card.** The file should be
accepted by the loader and should play: that part is tested about as far as a
desktop allows. Whether it is comfortable on a real Tracker in a real project
is not known.

### Verified on the desktop

All of this comes from `make verify`; the lines quoted are from
`build/verify.log`.

**1. The header is what the loader checks for.** `tools/psyn_check.py` reads
the constants from the pinned firmware source rather than repeating them.

```
PSYN_MAGIC=0x4E595350 PSYN_API_VERSION=1 kArenaSize=1966080 kMaxPreloadBytes=1048576
ok    loader rejects a header only on: short read, magic, api_version, code_size == 0
ok    magic 0x4E595350 ('PSYN')
ok    api_version 1
ok    flags 0x000b = HAS_SAMPLE_SLOTS | SUPPORTS_IDLE_SLEEP | HAS_RANDOMIZE_PATCH (no unknown bits)
ok    RAM footprint 68224 bytes = 3.5 % of the 1966080-byte arena
ok    entry_offset 0x1 has the Thumb bit and lies in .text
ok    file size 69696 = 128 + image 68104 + 4 x 366 relocation words
```

**2. The image contains only what the loader can relocate.**

```
ok    allocated sections are exactly ['.text', '.rodata', '.init_array', '.data', '.bss'], in the order the loader assumes
ok    relocation types in the ELF: R_ARM_ABS32 x368, R_ARM_THM_CALL x529, R_ARM_THM_JUMP24 x18, R_ARM_TARGET1 x1
ok    every absolute relocation of the ELF is in the .psyn table and vice versa (366 entries; 3 weak-NULL references correctly left alone)
ok    every relocated word lies in the loaded image and points inside the image (0..68224)
ok    no undefined symbol (nothing the firmware would have to provide)
ok    all 256 functions are Thumb code (a Cortex-M7 cannot run ARM-mode code)
ok    .init_array entries ['0xae1d', '0x0']: each is NULL padding or a relocated pointer into .text
ok    EABI build attributes are identical to the SDK reference engine's (v7E-M, Thumb-2, FPv5-SP-D16, hard-float VFP args)
```

The loader applies ABS32, MOVW and MOVT; the call and jump relocations are
PC-relative and need no fix-up. The one static constructor is run by the
loader after the entry point, which the emulator reproduces.

**3. Nothing unexpected is linked in.**

```
ok    every C runtime function linked into MOTE (69) is also linked into the SDK reference engine (69): nothing new for the device to cope with
ok    no real allocator, stdio, exception or guard runtime is linked (malloc/free are wrapped to the host pool by the SDK bridge)
ok    no unwind tables, GOT, TLS, .fini_array or .ctors in the image
```

**4. The header has the same shape as engines that do load.** Compared with
the seven factory `.psyn` files and the SDK's OXIDE built with the same
toolchain: same magic, version, entry offset `0x1`, two `.init_array` slots,
and the same file-size rule.

**5. The real ARM code runs behind a replica of the loader.**
`tools/psyn_emu.py` transcribes `readValidatedPsynHeader()` and
`ensurePluginLoaded()` from `PsynLoader.cpp`, implements the host side of the
plugin ABI, and executes the plugin in the Unicorn Cortex-M7 emulator at an
SDRAM-like address. To show the emulator itself is faithful, it first runs
engines that are known to work on the device:

```
ok    ACD.psyn   loads at 0x80000020 and runs: 29 params, relocs abs32=459 ..., C-4 for 60 blocks rms=0.5534
ok    DIRT.psyn  ... ok    FAT.psyn  ... ok    PERC.psyn ... ok    PHZ.psyn ... ok    VAP.psyn ... ok    WTFM.psyn
ok    CHIP.psyn  loads at 0x80000020 and runs: 25 params ...
ok    OXIDE.psyn loads at 0x80000020 and runs: 29 params, relocs abs32=380 ..., C-4 for 60 blocks rms=0.1131
```

Then it proves its own checks can fail:

```
ok    bad magic -> caught (rejected: bad magic 0x4e5953af)
ok    api_version 2 -> caught (rejected: api_version 2)
ok    file truncated to half -> caught (rejected: file truncated (image))
ok    relocations not applied -> caught (CPU fault: Invalid memory write ...)
ok    entry_offset moved by 0x400 -> caught (CPU fault: Invalid memory write ...)
ok    a read 1 word before the sample -> caught by the guard hook
ok    a read 1 word after the sample -> caught (unmapped page)
```

And then Mote:

```
ok    relocations applied: 366 ABS32, 0 MOVW, 0 MOVT, 0 skipped
ok    entry point returned the API table; .init_array has 2 slot(s): 1 constructor(s) inside .text ran, 1 NULL padding slot(s) skipped as the loader does
ok    all entry points the firmware calls are present
ok    metadata: 22 parameters with contiguous ids
ok    layout: every parameter and sample slot appears exactly once on the Tracker pages
ok    layout: a 'Voice' page exists, so the firmware can add its Voice Sleep switch
ok    every value formats to 1..31 printable characters
ok    voice_is_active is false before any note (idle sleep is safe)
ok    note C-4 with an empty Source slot: audible, finite, not clipping (rms=0.0928 peak=0.3087)
ok    after note-off the voice goes inactive (343 blocks = 996 ms at the default 0.6 s release)
ok    note C-4 on the demo sample with default parameters: audible, finite, not clipping (rms=0.0542 peak=0.2829)
ok    ARM binary matches the natively compiled engine on the same scene: correlation 1.000000, level ratio 1.0000, max sample difference 4.47e-08 over 51200 samples
ok    all 22 parameters measurably change the output
```

The last but one line ties the two halves together: the binary that ships
computes the same audio as the engine the ASan tests exercise.

**6. No out-of-bounds read, on the ARM binary.** The sample is mapped
read-only and placed against an unmapped page, with a guard on the other side.

```
ok    192 renders over 48 sample shapes (2..30001 words, mono/stereo, guard page before/after) at extreme Position/Size/Pitch: no out-of-bounds read, worst peak 0.978
ok    all parameters driven to -1e30 / 1e30 / inf / NaN: no fault, and the voice recovers with defaults (rms=0.0535)
ok    NaN / +inf / -inf written to all 22 parameters of a sounding voice: output stays finite, and with NaN it stays audible (NaN is replaced by the default instead of sticking)
ok    sample replaced, shortened, unloaded or marked not-ready on every one of 120 blocks while grains play: no fault
ok    extreme notes, pitch bend, unknown event types, velocity 0, 12 held notes, voice_reset: no fault (last note 51)
ok    200 seeds: 18 parameters randomized, every value inside its declared range
```

**7. The audio path stays clean.**

```
ok    voice_render_audio and voice_is_active: 208 distinct code blocks executed over 400 randomized steps, none inside a runtime library - the render path calls no libc, libm or libgcc
ok    MIDI and parameter-change calls: 210 code blocks; library code reached: memcmp, memcpy-stub, memmove
ok    no host allocation or free during render, MIDI or parameter-change calls; no file I/O callback used at all
ok    destroy_voice frees everything create_voice allocated (88480 bytes with voices, 68640 without; identical after a second create/destroy cycle)
```

The three memory routines on the event path come from the SDK's own
`optional<>` and note-stack types, which OXIDE uses the same way.

**8. Reload works.** The firmware evicts idle engines when the arena fills and
reloads them later at a different address, then calls
`create_metadata(nullptr, ...)`.

```
ok    second load at 0x900123a0 (first was 0x80000020)
ok    re-prime after reload: create_metadata(NULL patch) works
ok    relocated at a different address the plugin renders the same audio (rms 0.054168 vs 0.054168)
```

**9. The factory patches are in the firmware's format.**
Three independent pieces of evidence:

```
422 of 422 factory patches decode and re-encode byte-identically
ok    accepts the factory patch OXIDE/Abyssmal Mouth.patch (sample OXIDE/Morph_PluckToDrone.wav|0)
ok    rejects a truncated patch (parent stream too short)
ok    rejects a patch with 3 instead of 4 sample entries (wrong size for fixed count field)
ok    Frozen Drone.patch   1768 bytes: type id 77, 23 params, sample MOTE/Mote_Chord.wav
ok    Frozen Drone.patch   type id 77, 23 params, sample MOTE/Mote_Chord.wav: 4-note chord for 1.2 s rms=0.1247 peak=0.6341 (sum of 4 voices)
```

The writer reproduces every patch shipped with the firmware byte for byte. The
decoder in the second block is nanopb plus the generated `Patch.pb.c` taken
from the firmware source, compiled natively. The last line is each patch
loaded into the plugin in the emulator with its sample and played. All five
patches pass all three.

**10. The path on the card.** From `core/source/SdPaths.cpp`: the firmware
uses `/System` if it exists, otherwise `/.system`, otherwise it creates
`/System`. Engines are scanned in `<root>/Synths`. So the answer to "which of
the two paths in the docs" is: `/System/Synths/` first, and `/.system/Synths/`
only on a card that has no `/System` folder. It does not scan both. The bundle
uses `System/`, and `INSTALL.md` covers the `.system` case.

**11. The minimum firmware.** `CHANGELOG.md`: `.psyn` plugins arrive in
**1.1.0** (2026-12-15). `make check-releases` shows the loader, the plugin ABI
header, the C++ bridge, the patch serializer, `SdPaths.cpp` and `Synth.cpp` are
byte-identical in tags v1.1.0 and v1.1.1 and in the pinned commit, so the
checks above hold for both released versions.

**12. The bundle that ships.** `make release` re-reads the zip: every file
matches its source by SHA-256, there are no macOS metadata entries, every
patch names a sample that is in the zip, and the `MOTE.psyn` extracted from
the zip loads and plays in the emulator. The install commands in `INSTALL.md`
were run against a mock card folder: they merge into an existing `System`
tree and leave its other files alone.

### Not verifiable without the device

- **Real CPU headroom.** Whether 4 voices at high Density leave room for a
  full project. The estimate says about 1.2 times 8 OXIDE voices.
- **Sound.** Nobody has listened to it. Grain clicks, level against other
  engines, and whether the defaults are pleasant are open.
- **Audio interrupt against UI thread.** The emulator runs one call at a time.
  On the device the UI changes parameters and swaps samples while the audio
  interrupt renders. Mote follows OXIDE's pattern here and keeps no shared
  mutable state of its own, but this cannot be shown on a desktop.
- **The audio interrupt's stack size.** Mote's render path needs 344 bytes
  against OXIDE's 296.
- **What the screens show.** Model list entry, tile labels, value strings and
  the Voice Sleep switch were derived from the firmware source, not seen.
- **The fixed type id** in practice, and the effect of one more engine on the
  alphabetical model list in existing projects (see README, "Known limits").
- **Hot reload** after a USB Storage session, and behaviour with a full arena.
- **Sample loading through the firmware**: its WAV reader, root note from the
  file name, the 4 MB pool. Mote only sees the result.
- **Timing accuracy** of the trigger clock against the sequencer, and pitch
  bend from the Tracker's own FX.

### On-device checklist (about 5 minutes)

Back up the card first. Stop at the first step that fails and note which one.

1. **Boot.** Install per `INSTALL.md`, power on. The Tracker boots normally
   and shows no SD content warning.
2. **Other engines intact.** Open an existing project that uses synths. It
   sounds as before.
3. **Listed.** Select a synth instrument; `MOTE` is in the **Model** list
   between `FAT` and `OXIDE`. Select it.
4. **Built-in tone.** Play a note with nothing loaded. A steady tone at the
   played pitch. Release it: the sound fades in under a second.
5. **Patch and sample.** **Load** the patch `Frozen Drone`. Play a chord of up
   to 4 notes (set **Polyphony** to 4): a sustained texture made from the
   chord sample.
6. **Pages.** **Edit**: five tiles (Osc, Mod, Filter, Amp Env, Voice). On Osc,
   the first row is **Source** and shows `Mote_Chord`. Turn **Position** and
   **Size**: the sound changes, values read like `42.0 %` and `450 ms`.
7. **Own sample.** Select **Source**, press **Load WAV**, pick any short WAV.
   "Sample loaded" appears and the next note plays it.
8. **Worst case.** Load `Scatter Cloud`, hold 4 notes, and start a pattern
   that is already busy. Listen for crackles and watch for a sluggish UI.
9. **Sleep.** Stop playing. After the release nothing sounds and the Tracker
   behaves normally with other instruments.
10. **Survives a restart.** Save the project, power off and on, reopen it. The
    Mote part comes back with its patch and sample.

If step 1 fails, remove `System/Synths/MOTE.psyn` from the card on a computer;
that undoes the install.

## Open items

- The demo samples are synthetic and plain. Real recordings would show the
  engine better.
- A device result for step 8 decides whether the grain pool can grow again or
  the worst case needs a lower ceiling.
- On Linux `dependencies.sh` does not fetch a toolchain; it prints how to pass
  one.
