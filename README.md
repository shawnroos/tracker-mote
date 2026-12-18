# Mote

A granular sample synth for **Tracker+ and Tracker Mini** running Tracker CE 1.1.0 or later. Choose **Samples → Load WAV** to browse the card. Two LFOs and two envelopes each have two routes, with 15 destinations. Env 1 starts on Amp. The stereo reverb can shift its feedback up an octave and hold a chord while you play over it.

**0.3.1:** [Installation and playing guide](INSTALL-0.3.md) · [Verification](REPORT.md) · `dist/Mote-0.3.1.zip`. Install **Mote 3** (`MOTE3.psyn`, ID 78) **beside** the original Mote (ID 77), not over it. The new engine has its own positional patch format. Leave the old engine installed for older songs.

The 50-patch bank includes **Dub Stab**, **Cane Flute**, **Rosewood**, **Glass Canon**, **Undertow** and **Morse Choir**. Each uses Tracker's OXIDE samples with a different reverb setting. The engine and all 44 earlier patches are unchanged. For an existing Mote 3 installation use only `dist/Mote-0.3.1-patches.zip`. Listen to the six additions in `host/out/space/Room and Shimmer.wav`.

The grain engine derives from Emilie Gillet's MIT-licensed granular processor. The reverb adapts the Mutable reverb topology from Tracker CE's `ReverbModelMutable.h` (Emilie Gillet, Polyverb adaptation by Wojciech Jakóbczyk), with new octave feedback and a lossless hold mode. The emulator exercises the actual ARM plugin. Hardware listening and CPU headroom remain unverified.

### Classic Mote

**0.2.2:** smaller engine, same controls and patch format. The release
checks pin the new binary. Compare it with the previous release using
`make same-behaviour BASE=a6df8a5` (use only a trusted base: this builds it).

**0.2.1:** added 20 [presets](#presets) to the 0.2.0 engine.

**New in 0.2.0:** modulation (two LFOs, two envelopes), the Patch Editor tiles
regrouped into nine, and a frozen [parameter contract](#patch-compatibility):
patches and projects saved with 0.1.0 load unchanged.

## Build

Needs macOS with `git`, `make`, `python3`, `clang` and, on Apple Silicon,
Rosetta 2 (the pinned Arm toolchain is an x86_64 build). On Linux, install GNU
Arm Embedded 10.3-2021.10 yourself and pass `TOOLCHAIN=`.

```sh
./dependencies.sh     # pinned sources + GNU Arm Embedded 10.3-2021.10 (~150 MB download)
make                  # build/MOTE3.psyn and the classic reference build/MOTE.psyn
make verify           # everything below, ending with dist/Mote-<version>.zip
```

| Target | What it does |
| :--- | :--- |
| `make` | Compiles both engines using the SDK flags. |
| `make check-space` | Tests the new engine under sanitizers and exercises the ARM plugin, including a freeze performance in `build/Shimmer-Freeze.wav`. |
| `make space-presets` | Builds the 50-patch bank and renders 42 CE-sample performances and their comparison WAVs to `host/out/space/index.html`. |
| `make test` | Host engine and modulation tests under AddressSanitizer and UBSan; a byte-for-byte comparison with the 0.1.0 engine taken from git; the offline tests of `dependencies.sh`. |
| `make render` | Renders twelve scenes to `host/out/*.wav` (six of them show the modulation) and fails on silence, clipping, a parameter without effect, or a routed target that does not move. |
| `make check` | Static checks against the firmware's loader source, then runs the plugin in the emulator (including 0.1.0 patches loaded by position), then builds and checks the 28 factory patches, then `make presets`. |
| `make presets` | Plays the 20 presets through the ARM binary with the Tracker CE samples they name and checks level, modulation, macros and near-duplicates. Writes an audition WAV per preset, a twin without modulation, and `index.html` to `host/out/presets/`. About a minute on 8 cores. |
| `make release` | Both engines’ tests, the classic installation command tests, then the Mote 3 release: `dist/Mote-<version>/` and the zip, re-verified from the zip. The zip gets its name only after it has passed. |
| `make mutants` | Applies 80 deliberate defects, one at a time, to a scratch copy and requires the tests to catch each. Takes several minutes; not part of `make verify`. |
| `make check-releases` | Confirms the firmware files the checks rely on are identical in the released firmware tags (needs network). |

The detailed engine tables and historical comparisons below refer to **classic** Mote unless otherwise noted. The Mote 3 host contract is in `src/mote3_controls.h`; `tools/check_space.py` independently checks it.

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
.text             69672       0
.rodata           18392   69672
.init_array           8   88064
.data               104   88072
.bss                240   88176

   text	   data	    bss	    dec	    hex	filename
  88064	    112	    240	  88416	  15960	build/MOTE.elf
```

RAM footprint 88,416 bytes, 4.5 % of the firmware's 1,920 KB plugin arena
(`PsynLoader::kArenaSize`). 16 KB of `.rodata` is the built-in tone. Each voice
adds 5,184 bytes of arena at run time. For comparison, the SDK's `OXIDE` built
with the same toolchain is 48,848 bytes, and the seven factory engines are
75 KB to 155 KB. (0.1.0 was 68,224 bytes and 4,960 per voice; the growth is
the 30 new parameters' metadata, formatters and handlers.)

### Header fields

`build/MOTE.psyn` starts with this 128-byte `PsynHeader`:

```
00000000: 5053 594e 0100 0f00 0000 4d00 4d4f 5445  PSYN......M.MOTE
00000010: 0000 0000 4d6f 7465 0000 0000 0000 0000  ....Mote........
00000020: 0000 0000 0000 0000 0000 0000 4d4f 5445  ............MOTE
00000030: 0000 0000 0000 0000 0000 0000 0204 0200  ................
00000040: 2810 0100 d847 0000 7000 0000 f000 0000  (....G..p.......
00000050: 0100 0000 0058 0100 0200 0000 7b02 0000  .....X......{...
```

| Field | Value |
| :--- | :--- |
| magic, api_version | `PSYN`, 1 |
| flags | `0x000f` = HAS_SAMPLE_SLOTS, SUPPORTS_IDLE_SLEEP, HAS_VOICE_TICK_IDLE, HAS_RANDOMIZE_PATCH |
| type_id_wave, type_id_play_tracker | 0, **77** |
| code_name, display_name, patch_folder | `MOTE`, `Mote`, `MOTE` |
| default_voices, max_voices | 2, 4 |
| output_channels, renders_aux_sends | 2, 0 |
| code, rodata, data, bss | 69672, 18392, 112, 240 |
| entry_offset | `0x1` (first function of `.text`, Thumb) |
| init_array | 2 slots at `0x15800` (one constructor, one NULL pad) |
| reloc_count | 635, all `R_ARM_ABS32` |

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
`HAS_VOICE_TICK_IDLE` is set since 0.2.0: `tickIdle()` keeps free-running LFOs
moving while a voice is idle. The firmware calls it only when the patch's
Voice Sleep is Off; with Voice Sleep On (the default) an idle part is not
called at all, so a free-running LFO pauses during silence and resumes from
the same phase. The plugin API has no clock to make up for the gap. One
`tickIdle()` call costs 88 instructions.

## Parameters

52 parameters on nine Patch Editor tiles, plus the firmware's Voice Sleep
switch. Nine section tiles and the seven macro tiles fill the editor's 4x4
grid exactly. `INSTALL.md` has the full guide.

| Tile | Section name | Parameters |
| :--- | :--- | :--- |
| Osc | Grain Oscillator | Source (sample slot), Position, Pos Random, Scan, Direction |
| Grain | Grain | Size, Size Random, Density, Jitter, Texture, Pitch, Fine, Pitch Random |
| Filter | Filter | Cutoff, Resonance, Key Track |
| Amp Env | Amp Envelope | Amp Attack, Amp Decay, Amp Sustain, Amp Release |
| Voice | Voice | Trigger (Free / Retrig), Stereo Spread, Volume, (Voice Sleep) |
| LFO 1, LFO 2 | LFO 1, LFO 2 | Rate, Shape, Sync, Retrig, Dest, Depth |
| Env 1, Env 2 | Mod Envelope 1, Mod Envelope 2 | Attack, Decay, Sustain, Release, and a depth each for Position, Size, Texture, Pitch, Density |

The tile labels and icons are what the firmware derives from the section
names (`SynthPatchEditor.cpp`); the emulator replays that derivation and
`make verify` fails if a name stops producing the tile above.

Note to pitch: MIDI note 60 plays the sample at its original pitch, or the
note parsed from a `_<note><octave>` file-name suffix (the firmware's
`basePitch`). The sample's own rate is compensated against 44.1 kHz.

### Modulation

Two LFOs and two ADSR envelopes per voice. Targets are the five parameters
that have a CV input on the hardware the grain engine comes from: Position,
Size, Texture, Pitch, Density.

- **LFO** (one destination each): Rate 0.02 to 40 Hz, or 17 tempo divisions
  from 8 bars to 1/32 when Sync is on (tempo from the voice context); Shape
  Sine, Triangle, Saw, Square, Sample & Hold, Smooth Random; Retrigger on note
  or free-running; Destination Off or one target; bipolar Depth.
- **Envelope** (all targets at once): ADSR, restarted by every note,
  independent of the amp envelope, with its own bipolar depth for each of the
  five targets.
- **How it combines.** Each source's contribution is added to the knob value
  (which already includes the firmware's macro modulation) in normalised
  parameter space, and the sum is clamped to the knob's range. For Position
  and Texture that space is the linear 0 to 1 range. For Size and Density it
  is the knob's own travel, the firmware's exponential edit curve, so a depth
  of 50 % is half a turn of the knob. For Pitch a depth of 100 % is 24
  semitones, and the sum is clamped to the Pitch knob's -24 to +24.
- **Control rate.** Modulation is worked out once per 128-sample block
  (2.9 ms). Grains take Position, Size, Texture and Pitch when they start and
  keep them, and the grain clock takes Density once per block, so there is no
  continuous signal for a coarse control rate to step. Measured on a tone with
  a 6 Hz, +/-12 semitone pitch LFO: high-frequency content and the largest
  waveform kink are the same whether modulation is computed every 128, 16 or
  1 samples (`make test`, "control rate"). The cost is timing: a grain gets a
  value up to 2.9 ms old.
- **Nothing routed, nothing changed.** With every destination Off and every
  depth 0, 0.2.0 renders byte for byte what 0.1.0 rendered (`make test`
  compares it with the 0.1.0 engine from git).

### Patch compatibility

A `.patch` file, and a patch saved inside a project, hold parameter values by
position only; the firmware loads them by index. Mote therefore treats its
parameter list as a contract:

> **Ids are append-only.** An id is never renumbered, reordered, removed or
> given another meaning, range or default. New parameters go at the end, with
> a default that leaves an old patch sounding as it did. Which tile a
> parameter is shown on may change freely.

The first row appended in each version must turn **both** stored Voice
Sleep values (0 and 1) into its default. The next such row is id 52.
Record the new end in `tools/mote_params.py` without deleting older ends.

Ids 0 to 21 are 0.1.0; ids 22 to 51 were appended in 0.2.0. The contract is
written at the enum in `src/mote.cpp` and enforced by `make verify`: the
golden `(id, name, min, max, default)` table in `tools/mote_params.py` is
compared with what the running plugin reports.

**What happens to a 0.1.0 patch.** It holds 23 values: the 22 parameters and,
last, the firmware's Voice Sleep switch, which the firmware always appends
after the engine's own parameters (index 22 then, index 52 now). The firmware
loads the first 23 by position (`PatchImpl::deserialize`), resets any value
outside its parameter's range to the default, and gives every parameter the
file does not cover its default. So:

- indices 0 to 21 land on the same 22 parameters, unchanged;
- index 22, the old Voice Sleep value, lands on **LFO 1 Rate**. That
  parameter was given the range 0.02 to 40 Hz and the default 1.0 for this
  reason: a stored 1 (Voice Sleep On, the default) *is* the default rate, and
  a stored 0 (Off) is out of range and is reset to the default;
- indices 23 to 52, the rest of the modulation and the real Voice Sleep, take
  their defaults: modulation off, Voice Sleep On.

The one thing lost is a Voice Sleep **Off** setting, which comes back On.
`make check` proves this on the five 0.1.0 factory patches (kept in
`patches/0.1.0/`, and shipped unchanged in 0.2.0) and on the Off case.

The other direction: a 0.2.0 patch loaded by 0.1.0 keeps its 22 original
knobs; 0.1.0 reads LFO 1 Rate as its Voice Sleep (Off below 0.5 Hz, else On).

Other engines' patches cannot load into Mote, and Mote's cannot load into
them: the firmware accepts a file when the type id matches or the parameter
count equals the engine's (with or without Voice Sleep). Mote's id is 77 and
its counts are 53 and 52 (23 and 22 for 0.1.0 files); `tools/psyn_check.py`
checks all 422 factory patches for a clash on every build (their counts are
25, 29, 30, 33, 60, 62, 63 and 84).

**Firmware limits checked for 52 parameters.** Patch files store parameters
in a growable list (`Patch.pb.h`: a pointer field, no fixed count). The Patch
Editor lists at most 30 entries per section (`kMaxSynthParamStringsCount`);
Mote's largest section has 9. Section and parameter names fit the 23
characters the editor copies, tile labels the 7. Element and macro-modifier
ids travel as 16-bit integers. MIDI CCs are optional per parameter; the new
ones use the SDK's LFO-rate and user-envelope numbers (54, 55, 46 to 53) and
no CC is used twice.

## Presets

`tools/presets.py` defines 20 presets in six families (drones and pads,
granular clouds, tempo-synced, pitched, glitch, evolving). Each uses at least
one LFO or modulation envelope and sets its own six macros.

They do not use Mote's demo samples. Each names one of the 13 samples that
Tracker CE ships for its `OXIDE` engine, in place: a patch stores
`OXIDE/Tex_GlassShimmer.wav`, relative to `/System/Synths/Samples/`, and the
firmware opens that path whatever engine loads the patch (one sample store
and one pool serve all engines; `REPORT.md`, "Presets", walks through the
source). Nothing of Tracker CE is copied into the bundle. On a card without
those samples a preset loads with an empty Source slot and Mote plays its
built-in tone.

The samples come with the pinned tracker-ce checkout
(`third_party/tracker-ce/sd-card/System/Synths/Samples/OXIDE/`), so the
emulator plays every preset with its real sample. A preset whose LFO runs
free is saved with Voice Sleep Off; `tools/check_patches.py` enforces that in
both directions. `INSTALL.md` lists the presets; the list is checked against
`tools/presets.py`.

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
src/mote.cpp            the plugin: CustomSynthVoice, formatters, layout, macros
src/mote_params.h       parameter IDs, spec table, defaults and setters
src/mote_engine.h       the voice engine, independent of the SDK
src/mote_mod.h          LFOs, modulation envelopes, the knob-curve mapping
src/dsp/                grain DSP adapted from Beads, plus sample view and utilities
host/                   native harness: render scenes, engine and modulation tests,
                        0.1.0 regression render, firmware patch decoder
patches/0.1.0/          the five patches of Mote 0.1.0, as shipped (fixtures, and shipped again)
tools/mote_params.py    the parameter contract: golden table and expected tiles
tools/psyn_check.py     static checks against the loader source
tools/psyn_emu.py       emulator CLI
tools/emu/              ARM machine, firmware replicas, signal helpers and checks
tools/patch_codec.py    .patch reader/writer, byte-exact on the 422 factory patches
tools/presets.py        the 20 presets of 0.2.1: parameters, macros, audition
tools/preset_audition.py  plays and checks the presets in the emulator; audition WAVs and index
tools/check_patches.py  the patches against the firmware's decoder; samples in another
                        engine's folder; the preset rules
tools/make_*.py         demo samples, built-in tone, factory patches, release bundle
tools/test_*.py|sh      tests of the release script, the install commands, dependencies.sh
tools/mutants.py        deliberate defects the tests must catch
third_party/            fetched by dependencies.sh, not committed
```

## Pinned sources

| Source | Commit | Used for |
| :--- | :--- | :--- |
| [polyend/tracker-ce](https://github.com/polyend/tracker-ce) | `24e7d401c815c6336936ddaae8dbd4f7a5e30388` | SDK headers, linker script, `psyn_builder.py`, loader and serializer source, factory engines and patches as test baselines, and the 13 `OXIDE` samples the presets play (read in place for the tests, not redistributed) |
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
- The filter is not a modulation target (only the five listed above are).
- Modulation is per grain: a grain keeps the Position, Size, Texture and Pitch
  it started with. A pitch LFO is heard as successive grains at different
  pitches, not as vibrato inside a grain.
- LFOs and envelopes are per voice. Free-running LFOs of different voices
  stay in step only while all voices are ticked alike, which the firmware
  does with Voice Sleep Off. With Voice Sleep On they pause while their voice
  is idle (see "Header fields").
- A 0.1.0 patch saved with Voice Sleep Off loads with Voice Sleep On.
- A new patch has no sample: Mote plays a built-in tone until one is loaded.
- The 20 presets depend on the Tracker CE samples in `Samples/OXIDE/`. If a
  later CE release renames or replaces them, the presets fall back to the
  built-in tone or sound different. `make check-releases` compares the 13
  files with the released tags.
- The presets were tuned by measurement, not by ear.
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
