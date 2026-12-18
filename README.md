# Mote

A granular sample synth engine for **Polyend Tracker CE**, built as a loadable
`.psyn` plugin for the Tracker+ and Tracker Mini. Load a sample into the
**Source** slot of a synth track and play it as a texture: each voice runs its
own grain scheduler over the shared sample.

The grain engine is adapted from the granular processor of an open-source
Eurorack texture synthesizer (see [Attribution](#attribution)).

**Status:** version 0.1.0 builds, passes its host tests, and its ARM binary
runs in a CPU emulator behind a replica of the firmware's loader. **It has not
been run on a real Tracker.** See [`REPORT.md`](REPORT.md), section "Ready to
install?", for what was and was not verified.

To put it on a device, read [`INSTALL.md`](INSTALL.md). The installable bundle
is `dist/Mote-0.1.0.zip`, produced by `make release`.

## Build

Needs macOS with `git`, `make`, `python3`, `clang` and, on Apple Silicon,
Rosetta 2 (the pinned Arm toolchain is an x86_64 build). On Linux, install GNU
Arm Embedded 10.3-2021.10 yourself and pass `TOOLCHAIN=`.

```sh
./dependencies.sh     # pinned sources + GNU Arm Embedded 10.3-2021.10 (~150 MB download)
make                  # build/MOTE.psyn
make verify           # everything below, ending with dist/Mote-<version>.zip
```

| Target | What it does |
| :--- | :--- |
| `make` | Compiles `src/mote.cpp` with the SDK's own flags and packs `build/MOTE.psyn`. |
| `make test` | Host engine tests under AddressSanitizer and UBSan. |
| `make render` | Renders six scenes to `host/out/*.wav` and fails on silence, clipping, or a parameter without effect. |
| `make check` | Static checks against the firmware's loader source, then runs the plugin in the emulator, then builds and checks the factory patches. |
| `make release` | All of the above, then `dist/Mote-<version>/` and the zip, re-verified from the zip. |
| `make check-releases` | Confirms the firmware files the checks rely on are identical in the released firmware tags (needs network). |

### Toolchain

The SDK is written for **GNU Arm Embedded 10.3-2021.10**, the toolchain the
firmware's CI uses. The Arm GNU 15.3 installed on this machine does not compile
the SDK: under `-ffreestanding`, libstdc++ 13 and later no longer provide
`<vector>`, `<functional>` or `<memory>`, which the SDK headers need (the SDK's
own `OXIDE` fails the same way). `dependencies.sh` therefore downloads 10.3 and
checks its SHA-256. With it, `MOTE` and the SDK's reference engines build with
zero warnings.

### Section sizes

`arm-none-eabi-size` on `build/MOTE.elf`:

```
section            size    addr
.text             49976       0
.rodata           17712   49976
.init_array           8   67688
.data               104   67696
.bss                120   67800

   text	   data	    bss	    dec	    hex	filename
  67688	    112	    120	  67920	  10950	build/MOTE.elf
```

RAM footprint 67,920 bytes, 3.5 % of the firmware's 1,920 KB plugin arena
(`PsynLoader::kArenaSize`). 16 KB of `.rodata` is the built-in tone. Each voice
adds 4,960 bytes of arena at run time. For comparison, the SDK's `OXIDE` built
with the same toolchain is 48,848 bytes.

### Header fields

`build/MOTE.psyn` starts with this 128-byte `PsynHeader`:

```
00000000: 5053 594e 0100 0b00 0000 4d00 4d4f 5445  PSYN......M.MOTE
00000010: 0000 0000 4d6f 7465 0000 0000 0000 0000  ....Mote........
00000020: 0000 0000 0000 0000 0000 0000 4d4f 5445  ............MOTE
00000030: 0000 0000 0000 0000 0000 0000 0204 0200  ................
00000040: 38c3 0000 3045 0000 7000 0000 7800 0000  8...0E..p...x...
00000050: 0100 0000 6808 0100 0200 0000 6d01 0000  ....h.......m...
```

| Field | Value |
| :--- | :--- |
| magic, api_version | `PSYN`, 1 |
| flags | `0x000b` = HAS_SAMPLE_SLOTS, SUPPORTS_IDLE_SLEEP, HAS_RANDOMIZE_PATCH |
| type_id_wave, type_id_play_tracker | 0, **77** |
| code_name, display_name, patch_folder | `MOTE`, `Mote`, `MOTE` |
| default_voices, max_voices | 2, 4 |
| output_channels, renders_aux_sends | 2, 0 |
| code, rodata, data, bss | 49976, 17712, 112, 120 |
| entry_offset | `0x1` (first function of `.text`, Thumb) |
| init_array | 2 slots at `0x10868` (one constructor, one NULL pad) |
| reloc_count | 365, all `R_ARM_ABS32` |

**Why the Tracker type id is 77 and not 0.** The SDK recommends 0, which makes
the loader hand out ids from 100 upward in file-name order. The firmware's
`OXIDE` is also packed with 0, and saved projects find their engine by that
id. `MOTE.psyn` sorts before `OXIDE.psyn`, so with id 0 Mote would take 100,
OXIDE would move to 101, and existing projects that use OXIDE would open on
Mote. A fixed id outside the factory range (1 to 12) and below the dynamic
range (100 and up) avoids that and keeps Mote's own id stable when other
plugins are added. To go back to the SDK's default, set `TYPE_ID_TRACKER := 0`
in the `Makefile`.

`SUPPORTS_IDLE_SLEEP` is set because `isActive()` goes false when the amp
envelope finishes its release; the tests and the emulator both check that.
`HAS_VOICE_TICK_IDLE` is clear: Mote has no free-running state worth ticking.

## Parameters

22 parameters on five Patch Editor pages, plus the firmware's Voice Sleep
switch. `INSTALL.md` has the full guide.

| Page | Parameters |
| :--- | :--- |
| Grain Oscillator | Source (sample slot), Position, Size, Density, Pitch, Fine, Texture |
| Modulation | Pos Random, Size Random, Pitch Random, Jitter, Stereo Spread, Scan |
| Filter | Cutoff, Resonance, Key Track |
| Amp Envelope | Amp Attack, Amp Decay, Amp Sustain, Amp Release |
| Voice | Trigger (Free / Retrig), Direction (Forward / Reverse / Both), Volume |

Note to pitch: MIDI note 60 plays the sample at its original pitch, or the
note parsed from a `_<note><octave>` file-name suffix (the firmware's
`basePitch`). The sample's own rate is compensated against 44.1 kHz.

## Install

Short version: copy `MOTE.psyn` to `/System/Synths/` on the SD card; samples go
in `/System/Synths/Samples/MOTE/`; patches in `/System/Synths/Patches/MOTE/`.
The firmware scans `/System/Synths` first and uses `/.system/Synths` only when
the card has no `/System` folder (`core/source/SdPaths.cpp`). Read
[`INSTALL.md`](INSTALL.md) before copying: merging into the card's `System`
folder has two traps.

Requires Tracker CE 1.1.0 or newer on a Tracker+ or Tracker Mini.

## Layout

```
src/mote.cpp            the plugin: CustomSynthVoice, parameters, layout, macros
src/mote_engine.h       the voice engine, independent of the SDK
src/dsp/                grain DSP adapted from Beads, plus sample view and utilities
host/                   native harness: render scenes, engine tests, firmware patch decoder
tools/psyn_check.py     static checks against the loader source
tools/psyn_emu.py       runs the ARM binary in Unicorn behind a replica of PsynLoader
tools/patch_codec.py    .patch reader/writer, byte-exact on the 422 factory patches
tools/make_*.py         demo samples, built-in tone, factory patches, release bundle
third_party/            fetched by dependencies.sh, not committed
```

## Pinned sources

| Source | Commit | Used for |
| :--- | :--- | :--- |
| [polyend/tracker-ce](https://github.com/polyend/tracker-ce) | `24e7d401c815c6336936ddaae8dbd4f7a5e30388` | SDK headers, linker script, `psyn_builder.py`, loader and serializer source, factory engines and patches as test baselines |
| [pichenettes/eurorack](https://github.com/pichenettes/eurorack) (`beads/`) | `f4cfa7697095a28d292bff758beb51deb49b5a86` | source of the grain DSP in `src/dsp/` |
| [pichenettes/stmlib](https://github.com/pichenettes/stmlib) | `d18def816c51d1da0c108236928b2bbd25c17481` | `SmoothStep`, random number constants |
| GNU Arm Embedded Toolchain | 10.3-2021.10, macOS archive SHA-256 `fb613dacb25149f140f73fe9ff6c380bb43328e6bf813473986e9127e2bc283b` | compiler |

Nothing under `third_party/` is modified. The files Mote needs from Beads were
copied into `src/dsp/` with their MIT headers and a note of what changed.

## Known limits

- Not yet run on hardware. CPU cost is an instruction count from an emulator.
- 12 grains per voice. At high Density with long Size the scheduler shortens
  the oldest grains, as the original does at its own limit of 32.
- No anti-aliasing when grains are pitched far up (neither has the original).
- The firmware's sample store delivers mono, so Stereo Spread is the only
  source of width. The engine itself reads stereo data correctly.
- No filter envelope and no velocity sensitivity parameter (velocity scales
  level by a fixed curve; the firmware's Velocity macro can be assigned).
- A new patch has no sample: Mote plays a built-in tone until one is loaded.
- Installing any engine whose name sorts before others shifts the firmware's
  alphabetical model list. From the firmware source, a project part that still
  sits on an unsaved Init patch of OXIDE, PERC, PHZ, VAP or WTFM may open on
  the neighbouring model; parts with a saved patch are unaffected.

## Attribution

Mote's grain engine is derived from the granular DSP of **Beads**, a Eurorack
module by **Mutable Instruments**, Copyright 2017 Émilie Gillet, released under
the MIT License (`pichenettes/eurorack`, `beads/dsp/`). Utility code comes from
**stmlib**, Copyright 2012 Émilie Gillet, MIT License. Each file in `src/dsp/`
carries the original notice and lists its changes.

The plugin is built with the **Polyend Tracker CE** synth plugin SDK, Copyright
2020-2026 Polyend Sp. z o.o. and Polyend Tracker Community Edition
Contributors, MIT License; `src/mote.cpp` follows the structure of the SDK's
`OXIDE` reference engine.

Mote is an independent work. It is not affiliated with, endorsed by, or
supported by Mutable Instruments, Émilie Gillet or Polyend, and it does not use
their names in the plugin, its display strings or its folders.

## Licence

MIT. See [`LICENSE`](LICENSE).
