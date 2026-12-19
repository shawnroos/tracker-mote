> Archived for SKAN compatibility tests. For the current instrument, see the [SKAN guide](../../INSTALL.md).

# Mote: report

## 0.3.0: Mote 3

This edition lives beside 0.2.2. The Tracker stores parameter values by
position. Reusing ID 77 would let old projects mistake the amp ADSR for
reverb controls. `MOTE3.psyn` uses ID 78, a new directory and 56 controls
(57 stored values including Voice Sleep). The old IDs and all 422 checked
factory patches have different counts. Keep the old engine for old songs.
The classic build still produces the exact 0.2.2 binary. See
[INSTALL-0.3.md](INSTALL-0.3.md) for installation and performance controls.

### What the effect does

The shared part processor follows Tracker CE's MIT-licensed
`ReverbModelMutable.h` at 24e7d401: four input allpasses feed two
cross-coupled, damped delay branches. Two overlapping moving read heads per
branch add an octave in the feedback loop. Freeze closes the input and
crossfades over 1,024 samples to fixed delays and allpasses. There is no
further pitch shifting or filtering while held. Only the dry path admits
new notes. Reset invalidates the delay lines without clearing a large buffer
on the audio thread.

The SDK creates the tank on voice zero only. `InstrumentImpl.cpp` mixes
voices before that callback and keeps calling it until 32 consecutive
quiet blocks. Allocation failure leaves the part dry. Reverb is shared
within a part, never between parts. Keep a nonzero Mix while holding a
wash; CE stops processing after silence and resumes on the next note.

### Evidence and limits

- `make test-space`: native ASan/UBSan. The impulse test compares two
  holds, one fed new notes and one silent. Wet output stayed equal within
  1e-6. Early and late RMS across about 24 seconds of hold were 0.00020659
  and 0.00020664. The tail decayed on thaw. Dry bypass was bit-exact.
- `make check-space`: the compiled 88,656-byte ARM image through the CE
  loader replica. All eight route positions independently changed a note.
  With 215.33 Hz input, the measured 430.66 Hz component rose from 0.0000208
  to 0.0110433 with Shimmer at maximum. The performance in
  `build/Shimmer-Freeze.wav` exercises idle voice zero, hold, another note
  and thaw. It reached CE's silence cutoff at block 3,252.
- ARM arena use: 228,640 bytes for the image, metadata and four voices,
  including one 119,284-byte tank. Stack peaks: voice 420 bytes, effect 196.
  No host allocation, file I/O, invalid memory access or runtime library
  call was observed on the tested render paths.
- 128-sample blocks: 34 emulated instructions for a clean bypass and 67,372
  for the active effect with shimmer. Four dense voices plus the effect
  used 484,530 instructions in the test scene. These are **not** CPU cycles.
  SDRAM latency, interrupt load, real-time headroom and sound on Tracker
  hardware have not been measured.
- Four mutation controls remove octave feedback, add loss in Hold, admit
  new notes in Hold or ignore the second route. Each triggered its intended
  assertion. The scratch build forces recompilation for each mutation.
- `host/out/space/New Sounds.wav` plays four seconds of each of the 16
  additions. Everyday starts at 0:00 and Experiments at 0:32. These are
  emulator renders, not device recordings. `host/out/space/index.html`
  pairs each CE-sample performance with a version without its non-Amp
  routes. The eight earlier starter sounds are covered by the packaged
  chord and common-note tests, not by the 36-performance level window.
- The 36 CE-sample performances ran from −23.8 to −18.6 dBFS gated RMS
  with a peak of 0.82. All 216 macro sweeps changed the rendered signal.
  On a common note across all 44 patches, the closest pair by the existing
  spectral metric was Reverse Haze / Tide Drift at 5.3 dB (threshold 2 dB).
  Of the 43 same-sample pairs the nearest differed by 4.8 knob ranges.
  These are signal checks, not a listening evaluation.
- Clean local clone of `3bd978d`, shared toolchain and pinned dependencies,
  no reused build outputs: `make check-space`, `make space-bank` and a
  separate package verification. SHA-256 of the resulting 926,070-byte
  archive: `8f5c703be65e4dee2cef35a035a104f369ddaa22a9ca972cf40e6f7a7f08cc1e`.
  Its 51 entries include one engine, 44 patches and three demo WAVs.
  No OXIDE WAVs are in the archive.

## 0.2.2: refactor

Baseline: `a6df8a5` (0.2.1). No new controls, patch format or samples.
The binary changed, so the new bundle is a separate patch release.

| Measurement | 0.2.1 | 0.2.2 |
|---|---:|---:|
| `src/mote.cpp` lines | 1,133 | 556 |
| `src/mote_engine.h` lines | 558 | 503 |
| `src/mote_params.h` lines | — | 301 |
| `tools/psyn_emu.py` lines | 2,461 | 107 |
| `host/test_mod.cpp` lines | 1,026 | 37 |
| `.text` bytes | 69,672 | 58,008 |
| `.rodata` bytes | 18,392 | 20,168 |
| Stack high-water including metadata, bytes | 3,992 | 3,736 |
| Render stack, mono / stereo / 3-channel / no sample, bytes | 340 / 372 / 384 / 340 | 340 / 372 / 384 / 340 |

The parameter descriptors put names, bounds, curve and formatter choices,
MIDI CCs and typed accessors in read-only data instead of repeated code.
The SDK still gets a stateless handler per index. The bounds come from the
same rows during modulation. The five-target loop expands at compile time:
a runtime loop changed the rounding of exponential controls under the SDK's
fast-math flags. The parity gate caught differences in 10 of 28 ARM renders.
The old plugin handler already clamped Pitch to ±24 before rounding, so the
engine's ±48 input path was reachable only by writing directly to native
`Params`. Such out-of-range writes now clamp at ±24 too. MIDI pitch bend
remains separate. A regression test covers ±48 host input and the float just
below the switch threshold, where adding 0.5 before truncation rounded up.

`tools/emu/` separates the ABI, emulator, firmware replicas, signal helpers
and checks. Its largest module is 520 lines and largest function 123. The
checks run in the original order with three additional success lines: the
boundary list ends at the current count and both old Voice Sleep values
load as defaults at id 22. Id 52 is reserved for the next such test. The
native test runner shares fixtures across six headers in `host/mod/`.

The clean source clone of `3470892` reused the pinned dependencies and
Python environment, not build outputs. `make verify` printed 388 `ok` lines
and no failures. Its engine and archive matched the working checkout byte
for byte. Compared with the 0.2.1 archive, only `MOTE.psyn`, `INSTALL.md` and
the checksum list changed. The 28 patch files and three WAVs are unchanged.

- `dist/Mote-0.2.2.zip` (916,804 bytes, 35 entries): `03af453ced5a6293da44ae30bed3d1f5f18cf44a68e161582840fb042a1e54ca`
- `MOTE.psyn` (80,612 bytes): `bba9641537f58fc7ab0038c31741029726b4287482fc28cbe88fdafe86deba50`

`make same-behaviour BASE=a6df8a5` passed in the clean checkout. It compared
header settings, all 52 metadata rows, value sweeps (including sync and pitch
units), section layouts, macros and sample slots. The SDK bridge exports Flat
and 33. For 23, the test checks both sources assign Flat to 23; it cannot
read a separate 23 layout via the ABI. The native regression stream, reference
scenes, 12 demos and 28 four-note patch renders matched exactly before and
after, comparing each platform to itself. ARM and native are not expected to
match each other bit for bit.

`make mutants` caught all 76 deliberate defects after the unmodified controls
passed. The cases for parameter order, names and defaults now edit the spec
header. The clamp, zero-depth and non-finite cases target the shared application
and repair code. Lowering the Rate minimum to zero produced the expected
`FAIL Voice Sleep 0 at id 22` on the emulated plugin.

**Installation check, 18 December 2026:** on the connected Tracker+ card,
ID 77 was free and all 13 OXIDE files matched the CE references. The engine,
28 patches and three WAVs matched the zip after sync, reconnection and removal
of macOS `._` metadata files. No firmware changes. This verifies storage,
not device playback, CPU headroom or the on-device UI.

## 0.2.1: presets

The engine is byte-identical to 0.2.0. The 20 additional patches reference
all 13 OXIDE WAVs on the CE card. The firmware resolves paths relative to
Synths/Samples, not the plugin folder. See tools/check_patches.py for the
source checks and cross-folder replay. Without the files the built-in tone
plays. Sub Cathedral, Analog Tide, Choir Vault, Dust Swarm, Slow Bloom and
Metal Weather disable Voice Sleep to keep LFO phase across rests. Only those
six changed when the audition toggled the switch across a five-second rest.

The closest two patches scored 5.9 dB apart on the combined spectrum,
band fluctuation and loudness measure (minimum 2 dB). The closest pair
using the same sample differed by 3.1 total knob ranges (minimum 1).
A control copy at 90% volume scored 0.48 dB and was correctly flagged.

`make presets` writes host/out/presets/index.html, 20 audition WAVs and
their unmodulated twins. Gated RMS ranged from −23.4 to −18.6 dBFS, peak
0.83. The separate four-note stress test sums raw voices: Sine Bell reached
1.312, below the single-part unity-gain clipping threshold of 2 (CE
MixerImpl.cpp:150–151 applies −6 dB before clipping). Other parts or gain
changes can still overload the mix. No device or listening test was done.

The 0.2.0 and 0.1.0 reports below record those versions as tested.

# Mote 0.2.0

**The installable bundle is `dist/Mote-0.2.0.zip`** (905,571 bytes, SHA-256
`a12531170e333345cfff252e57e8360a0cef973d854a706bf7045d7b7fb2c563`; the
`MOTE.psyn` inside is 90,844 bytes, SHA-256
`949d5fed88bc78c1e8b9ea3d7284c84965ca4a2c7862289120658daa69707f12`). Like
0.1.0 it was built and checked on a desktop only. No Tracker was touched.

`make verify` passes: 222 checks, 0 failures, 0 compiler warnings, about one
minute. A fresh clone, `./dependencies.sh` and `make verify` produced a
byte-identical `MOTE.psyn` and a byte-identical zip (the clone fetched the
three source repositories from GitHub; the 150 MB toolchain archive was
copied in from this machine and passed the script's SHA-256 check). Separately,
`make mutants` applied 67 deliberate defects and the tests caught all 67.

Four things to know before installing:

- **Nobody has heard it, and nobody has seen the tiles.** As before, sound is
  checked by numbers and screens are derived from the firmware source.
- **Patches and projects from 0.1.0 load unchanged, with one exception:** a
  patch saved with Voice Sleep *Off* comes back with Voice Sleep *On*.
- **A free-running LFO pauses during silence unless Voice Sleep is Off.**
  That is how the firmware's idle sleep works, not a bug; see "Deviations".
- **Three choices in the modulation design are mine and need your sign-off**
  (the brief left them open): Size and Density depth follow the knob's own
  curve, the tempo divisions are a list of 17, and envelope defaults. They
  are listed under "Decisions for you".

## What changed

| Area | Change |
| :--- | :--- |
| Modulation | Two LFOs and two ADSR envelopes per voice. Targets: Position, Size, Texture, Pitch, Density (`src/mote_mod.h`, `src/mote_engine.h`). |
| Parameters | 30 appended (ids 22 to 51), 52 in total. Ids 0 to 21 untouched. The append-only rule is written at the enum in `src/mote.cpp` and in the README. |
| Tiles | Nine section tiles instead of five; each Random knob now sits with the knob it randomizes. |
| Plugin header | `HAS_VOICE_TICK_IDLE` is now set (flags `0x000f`): `tickIdle()` keeps free-running LFOs moving while a voice is idle. |
| Patches | The five 0.1.0 patches ship **unchanged** (same bytes). Three new ones use the modulation: Tide Drift, Pluck Bloom, Tempo Stutter. |
| Review fixes | Release zip is atomic; `dependencies.sh` recovers from interruption; `MOTE.psyn` rebuilds when the Makefile changes; update instructions no longer overwrite patches; host tests for the playing response. |
| New checks | Golden parameter table, tile labelling replay, 0.1.0 patches loaded by position, byte-for-byte comparison with the 0.1.0 engine, parameter-count uniqueness, mutation run. |

### How the modulation works

**LFO** (one destination each): Rate, Shape, Sync, Retrig, Dest, Depth.

- Rate is 0.02 to 40 Hz. With Sync = Tempo the same knob selects one of 17
  note lengths, slowest to fastest: 8, 4, 2 and 1 bars, 1/2., 1/2, 1/4., 1/2T,
  1/4, 1/8., 1/4T, 1/8, 1/16., 1/8T, 1/16, 1/16T, 1/32. The default knob
  position (1 Hz) is 1/4. Tempo comes from `InstrumentVoiceContext::tempo`.
- Shapes: Sine, Triangle, Saw, Square, Sample & Hold, Smooth Random. Output
  is -1 to +1.
- Retrig = On note restarts the cycle on every note that restarts the amp
  envelope (not on a legato step). Free run never restarts.
- Depth is bipolar, -100 to +100 %.

**Envelope** (all five targets at once): Attack, Decay, Sustain, Release, and
one bipolar depth per target. It restarts on every note, runs independently
of the amp envelope, and outputs 0 to 1.

**Combination rule, as the brief specifies.** Each source's contribution is
added to the knob value (which already contains the firmware's macro
modulation) in normalised parameter space; the sum of all sources is then
clamped once to the parameter's range.

| Target | Normalised space | Full depth (100 %) from a source at full scale |
| :--- | :--- | :--- |
| Position | linear 0 to 1 | the whole sample |
| Texture | linear 0 to 1 | the whole range |
| Size | the knob's travel (firmware `Curve::kExponential`) | the whole knob, 8 ms to 4 s |
| Density | the knob's travel (same curve) | the whole knob, 0.25 to 120 Hz |
| Pitch | semitones | **24 semitones**; the sum is clamped to the Pitch knob's -24 to +24 |

**Control rate: once per block, and the measurement behind it.** The brief
asked for control rate unless a measured artifact forces finer steps. Grains
take Position, Size, Texture and Pitch when they start and keep them, and the
grain clock takes Density once per block, so no sounding signal is stepped.
Measured on the built-in tone, 3 seconds, 40 grains per second
(`make test`, "control rate"; modulation computed every 128, 16 and 1
samples):

```
Pitch, sine 6 Hz, +/-12 st     high-frequency ratio 0.00300 / 0.00297 / 0.00298, largest kink 0.00327 / 0.00283 / 0.00302
Position, sine 6 Hz, +/-25 %   high-frequency ratio 0.00242 / 0.00300 / 0.00301, largest kink 0.00105 / 0.00085 / 0.00085
```

"High-frequency ratio" is the energy of the first difference over the energy
of the signal; "largest kink" is the largest second difference. A stepped
pitch would raise both at 128. Neither rises beyond the spread between 16 and
1, so modulation stays at once per block. The real cost is timing: a grain
gets a value up to 2.9 ms old.

## Tile list

The Patch Editor grid has 16 places. Sections fill it first, then the seven
macro tiles (M1 to M6 and Velocity). Mote has nine sections, so all sixteen
are used and no macro tile is dropped.

| # | Section name | Tile label | Icon | Rows |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Grain Oscillator | Osc | oscillator | Source, Position, Pos Random, Scan, Direction |
| 2 | Grain | Grain | gear | Size, Size Random, Density, Jitter, Texture, Pitch, Fine, Pitch Random |
| 3 | Filter | Filter | filter | Cutoff, Resonance, Key Track |
| 4 | Amp Envelope | Amp Env | envelope | Amp Attack, Amp Decay, Amp Sustain, Amp Release |
| 5 | Voice | Voice | gear | Trigger, Stereo Spread, Volume, Voice Sleep (added by the firmware) |
| 6 | LFO 1 | LFO 1 | LFO | LFO 1 Rate, Shape, Sync, Retrig, Dest, Depth |
| 7 | LFO 2 | LFO 2 | LFO | LFO 2 Rate, Shape, Sync, Retrig, Dest, Depth |
| 8 | Mod Envelope 1 | Env 1 | envelope | Env 1 Attack, Decay, Sustain, Release, Position, Size, Texture, Pitch, Density |
| 9 | Mod Envelope 2 | Env 2 | envelope | Env 2 Attack, Decay, Sustain, Release, Position, Size, Texture, Pitch, Density |
| 10 to 16 | | M1 to M6, Velocity | macro | |

How each label follows from `SynthPatchEditor.cpp` (lines 1424 to 1548). The
firmware tests the section name for substrings in a fixed order and takes the
first hit: Amp Envelope, Amplifier, Envelope, Filter, Voice, LFO, Modulation,
Oscillator, then drum names, then a gear with the section's short name.

- "Grain Oscillator" contains none of the first seven, then hits
  **Oscillator**: Osc.
- "Grain" hits nothing: gear, labelled with its short name "Grain".
- "Amp Envelope" hits the first test, before the plain Envelope test, so it
  does not consume an envelope number.
- "LFO 1" and "LFO 2" hit **LFO**; the number comes from the firmware's own
  counter (`lfoCount`), in order of appearance, not from the name.
- "Mod Envelope 1" and "Mod Envelope 2" hit **Envelope** (they do not contain
  "Amp Envelope", and "Mod Envelope" does not contain "Modulation"), numbered
  by `envCount`: Env 1, Env 2.
- One section is named exactly "Voice", which is what
  `PsynLoader.cpp:hasVoiceSectionInLayout` needs to add Voice Sleep.

The emulator replays this matching on the section names the binary reports
and compares the result with the table above:

```
ok    layout: 9 section tiles + 7 macro tiles = 16 of the 16 tiles in the Patch Editor grid (no macro tile is pushed out)
ok    layout: the 9 section tiles, as SynthPatchEditor.cpp labels them, are: Osc (osc), Grain (gear), Filter (filter), Amp Env (env), Voice (gear), LFO 1 (lfo), LFO 2 (lfo), Env 1 (env), Env 2 (env)
ok    layout: every parameter and sample slot appears exactly once on the Tracker pages
ok    layout: every section list, section name, parameter name and tile label fits the Patch Editor's buffers
```

Polyend Synth: `layout33` has five sections of 3x3 pages (Grain Oscillator
with pages Source, Grain, Voice; Filter; Amp Envelope; LFO with pages LFO 1,
LFO 2; Mod Envelope with pages Env 1, Env 2; at most 9 knobs per page).
`layout23` is the flat layout, as before. Neither is exercised beyond the
emulator's consistency check: Mote has no Polyend Synth type id.

## Backward compatibility

**The claim:** every patch and project saved with 0.1.0 loads in 0.2.0 with
each old knob on the same parameter at the same value and all modulation off.
The one exception is a Voice Sleep *Off* setting, which comes back *On*.

**Why it holds.** A patch stores values by position. The firmware appends its
Voice Sleep switch after the engine's own parameters, so a 0.1.0 patch holds
23 values: ids 0 to 21 and Voice Sleep at index 22. In 0.2.0 index 22 is a
Mote parameter and Voice Sleep moved to index 52. The firmware
(`PatchImpl::deserialize`, lines 925 to 975):

1. accepts the file because its type id (77) matches;
2. copies the first 23 values by index;
3. resets any of those outside its parameter's range to the default;
4. gives parameters 23 to 52 their defaults.

So the old Voice Sleep value lands on whatever is at index 22. I put
**LFO 1 Rate** there with range 0.02 to 40 Hz and default 1.0 for exactly this
reason. A stored 1 (Voice Sleep On, the default and what all five factory
patches hold) *is* the default rate. A stored 0 (Off) is below the range, so
step 3 resets it to the default. Either way every 0.2 parameter ends at its
default; step 4 puts the real Voice Sleep at On.

**Proof** (`make check`, section [12b], on the ARM binary, with a Python
transcription of the four steps above):

```
ok    5 patches from the 0.1.0 release in patches/0.1.0
ok    the firmware's parameter list for this build: 52 of Mote's + Voice Sleep at index 52 (it was at index 22 in 0.1.0)
      index 22 now holds 'LFO 1 Rate': range 0.0200043..40, default 1
ok    Frozen Drone.patch   23 values: indices 0-21 land on the same 22 parameters unchanged; stored Voice Sleep 1 at index 22 -> default LFO 1 Rate; all 30 new parameters and Voice Sleep at their defaults
      (the same line for Reverse Haze, Scatter Cloud, Sparse Stars, Vox Stretch)
ok    a 0.1.0 patch saved with Voice Sleep Off (0 at index 22): LFO 1 Rate: stored 0 is outside 0.0200043..40, reset to default 1. Voice Sleep itself comes back On - the one thing such a patch loses
ok    control: if index 22 had a range that includes 0, the stale Voice Sleep value would stick (so this check can fail)
ok    the five 0.1.0 patches, loaded by position, render bit-identically to the same 22 values on an otherwise default patch (modulation off)
```

Three more pieces of evidence:

- **Same sound.** `make test` builds one test program twice, against this
  engine and against the 0.1.0 engine taken from git (`e116b73`), plays 24
  randomized patches with notes, legato, releases and pitch bend through
  both, and compares the 1,536,000 output samples byte for byte. They are
  identical. In `make check`, the five 0.1.0 patches play at exactly the
  levels the 0.1.0 report recorded (rms 0.1247, 0.1146, 0.0584, 0.0196,
  0.0326).
- **Ids cannot drift unnoticed.** `tools/mote_params.py` holds the golden
  `(id, name, min, max, default)` table; the emulator compares it with what
  the binary reports. Swapping two ids, renaming a parameter or changing a
  default fails `make verify` (seven such mutants in `make mutants`, all
  caught; swapping the last two 0.1.0 ids does not even compile, a
  `static_assert` refuses).
- **Where the 0.1.0 patches come from.** They were build outputs and never
  committed, so "from git history" is indirect: `patches/0.1.0/` holds the
  five files extracted from `dist/Mote-0.1.0.zip`, whose SHA-256 matches the
  one the 0.1.0 report recorded in commit `e116b73`. Their individual
  SHA-256 values are pinned in `tools/make_patches.py`.

**The existing five patches were not re-saved.** The brief said to re-save
only if needed. It is not needed, so they ship as the same bytes; a card that
already has them gets nothing different. They take the 23-value path above
every time they load. The three new patches are in the 0.2 layout (53
values).

**Downgrade.** A patch saved by 0.2.0 and loaded by 0.1.0 keeps its 22
original knobs. 0.1.0 reads LFO 1 Rate as its Voice Sleep: Off if the rate
was below 0.5 Hz, otherwise On. Derived from the same code, not tested (it
would need the 0.1.0 binary in the emulator).

**Uniqueness of the parameter count.** Re-checked and now a check rather than
a claim (`tools/psyn_check.py`, section [F]). The firmware also accepts a
file whose parameter count equals the engine's, with or without Voice Sleep.

```
parameter counts stored in the 422 factory patches: ACD 29; CHIP 25; DIRT 33; FAT 25; OXIDE 30; PERC 84; PHZ 62; VAP 60; WTFM 63
ok    no factory patch stores 53 or 52 parameters (this engine's count with and without Voice Sleep), so none is accepted here by its parameter count
ok    no factory patch stores type id 77, so none is accepted here by its type id (ids in the factory patches: 1, 2, 4, 5, 6, 7, 8, 100)
ok    and a Mote patch (53 values, or 23 from 0.1.0) matches no factory engine's count, with or without its Voice Sleep
```

**Firmware limits for 52 parameters.**

| Limit | Where | Mote |
| :--- | :--- | :--- |
| Parameters per patch file | `Patch.pb.h`: `params` is a pointer field with a count, no fixed size | 53 values; PERC already stores 84 |
| Rows per section in the editor | `kMaxSynthParamStringsCount = 30` | largest section has 9 |
| Tiles | 4 x 4 grid | 9 + 7 = 16 |
| Section and parameter name length | `kMaxSynthListStringLen = 24` | longest is 16 |
| Tile label length | `kMaxSynthGridStringLen = 8` | longest is 7 ("Amp Env") |
| Element and macro-modifier ids | 16-bit in the plugin ABI | highest id 51 |
| Macro modifiers per macro | 6 in the patch file | default macros unchanged, at most 3 |
| MIDI CC map | one optional CC per parameter, 0 to 127 | 28 assigned, no duplicates; new ones use the SDK's LFO-rate and user-envelope numbers |
| Arena | 1,920 KB | 88,416 bytes, 4.5 % (was 3.5 %) |

## Verification

One command, `make verify`. The full log of the final run is
`build/verify.log`; the mutation run is `build/mutants.log`.

| Step | What it shows | Checks |
| :--- | :--- | ---: |
| `make test`, engine | As 0.1.0, plus velocity and Volume scaling, pitch bend, legato, Spread, Direction, Scan, and the direction of Cutoff, Resonance and Key Track | passed |
| `make test`, modulation | 12 groups, listed below | passed |
| `make test`, 0.1.0 comparison | This engine and the 0.1.0 engine render the same bytes | 1 |
| `make test`, `dependencies.sh` | Interrupted clone, commit-less directory, bad archive, interrupted extraction | 13 |
| `make render` | 12 scenes to `host/out/`, six of them modulation | passed |
| `make check`, static | Header, ELF, relocations, library content, parameter-count uniqueness | 57 |
| `make check`, emulator | The ARM binary behind the loader replica, including modulation and 0.1.0 patches | 96 |
| `make check`, patches | Format against the firmware's decoder; all 8 played in the emulator | 25 |
| `make release`, script tests | Failed releases leave nothing; the commands in `INSTALL.md` on mock cards | 18 |
| `make release` | Bundle and zip, re-verified from the zip | 12 |
| `make check-releases` | 23 firmware files the checks rely on, in tags v1.1.0 and v1.1.1 | all identical |
| `make mutants` | 67 deliberate defects | 67 caught |

`make check-releases` now also covers `instrumentEditor.h`, `PatchImpl.h`,
`Patch.pb.h` and `InstrumentImpl.h`. The tile labelling, the patch loading
and the idle-tick logic this report relies on are byte-identical in both
released firmware versions and the pinned commit.

### Modulation tests and what breaks them

Each line is a host test (`host/test_mod.cpp`, under ASan and UBSan), the
emulator check that covers the same thing on the ARM binary where there is
one, and the deliberate defect that was applied to show the test can fail.
Defects were applied to a scratch copy, one exact string each, by
`tools/mutants.py`; the working tree was never modified.

| Behaviour | Host test | On the ARM binary | Defect that was caught |
| :--- | :--- | :--- | :--- |
| LFO shapes | each shape against its waveform over 6 cycles; S&H steps once per cycle; Smooth Random never jumps | all 30 parameters change the output | sine not inverted in its second half; wrong triangle slope; unipolar saw; 25 % square; S&H gliding; Smooth Random jumping |
| LFO rates | cycles counted at 0.5, 1, 5, 20, 40 Hz; range clamps | | half speed |
| Tempo sync at two tempos | 5 divisions at 120 and 90 BPM, 12 cycles each; 8 bars at 120 and 240 | synced at 120 and 60 BPM renders exactly like free 2 Hz and 1 Hz | tempo ignored; Sync switch ignored; tempo not passed from the voice context |
| Retrigger and free-running | phase restarts on a note or does not; legato does not restart | a second note restarts one and not the other | retrigger disabled; free-run forced to retrigger |
| Phase advancing while idle | `TickIdle` advances a free-running LFO; the next note starts at the advanced phase | 86 `voice_tick_idle` calls change the following note; rendering an idle voice does the same; 86 ticks at 60 BPM equal 43 at 120 | idle advance removed; `tickIdle()` emptied |
| Routing | 4 sources x 5 targets: the routed target moves, the other four stay exactly on their knob, the audio changes; destination Off and invalid destinations move nothing | 20 routes each change the output | destination ignored; modulated Size and Density computed but not used |
| Depth sign | value against the expected formula, both signs, all five targets; pitch measured on the audio | Env to Pitch +12 / -12 st plays 525.0 / 130.5 Hz | LFO and envelope sign flipped; 12 instead of 24 st; knob-curve direction reversed |
| Envelope shape | attack, decay, sustain, release timing; retrigger; legato; independent of the amp envelope | Attack, Decay, Sustain, Release each change the output | note-off ignored; no retrigger; Sustain ignored; wrong attack time |
| Multi-target depths | five different depths from one envelope tracked over 200 blocks; two envelopes and an LFO sum | | one depth used for all targets |
| Sum clamping | sum of +/-4 on every target stops exactly at the range end; opposite sources cancel; clamp is on the sum | | Position and Pitch unclamped; each source clamped separately |
| Off = no modulation | three unrouted set-ups, 128,000 samples, `memcmp` equal; control that a 1 % depth does differ | 15,360 samples bit-identical | LFOs drawing from the grain random generator; unmodulated Size through the knob-curve round trip |
| NaN and extremes | every new parameter at NaN, infinities, 1e30 and 9999; 473 renders finite, targets in range | NaN, +inf, -inf on all 52 parameters of a sounding voice | NaN depth and NaN rate not replaced (UBSan stops the first two) |

The 67 break down as: 31 against the modulation host tests, 12 against the
engine host tests (11 for the review's testing gaps: velocity, Volume, pitch
bend, legato, Spread, Direction, Scan twice, Cutoff, Key Track, Resonance;
one NaN case), 14 run on the ARM binary in the emulator (parameter contract,
tiles, tick-idle, tempo, value strings), 1 against the static uniqueness
check, 5 against the release script and install commands, 4 against
`dependencies.sh`. A defect only counts as caught when the test fails with
the expected `FAIL` line; one that merely stops the code compiling does not,
except for the two id changes that a `static_assert` is meant to refuse.

Two things the mutation run corrected in my own tests, worth knowing because
both were green before: an emulator check compared pitch with an envelope
whose 10 ms attack had not finished when the first grain started, and four
checks in `tools/test_dependencies.sh` read `$?` after a command substitution
and so could not fail. Both are fixed.

### Demo scenes

`make render`, input `build/samples/Mote_Chord.wav`, 4 voices. Scenes 01 to
06 are unchanged from 0.1.0 (same numbers). "vs no mod" is the RMS of the
difference from the same scene with the modulation switched off, relative to
that scene's RMS. The ranges are what the first voice's targets covered.

```
scene                                peak      rms  vs no mod  description
07_lfo1_sine_position              0.3704   0.0510      1.325  LFO 1 sine 0.5 Hz -> Position +/-30 %
    Position moved over 0.200..0.800 (knob at 0.500..0.500)
08_lfo1_square_pitch_sync          0.3958   0.0975      1.187  LFO 1 square, tempo 1/4 at 120 BPM -> Pitch +/-7 st (built-in tone)
    Pitch    moved over -7.0..+7.0 st (knob at +0.0..+0.0 st)
09_lfo2_sh_density_lfo1_texture    0.3511   0.0350      1.296  LFO 2 S&H 4 Hz -> Density, LFO 1 smooth random -> Texture
    Texture  moved over 0.17..1.00 (knob at 0.66..0.66)
    Density  moved over 0.2..58.2 Hz (knob at 16.0..16.0 Hz)
10_env1_pitch_density_size         0.3061   0.0395      1.411  Env 1 (A 3 ms, D 400 ms) -> Pitch +12 st, Density, Size at once
    Size     moved over 27..120 ms (knob at 120..120 ms)
    Pitch    moved over +0.0..+12.0 st (knob at +0.0..+0.0 st)
    Density  moved over 8.0..53.5 Hz (knob at 8.0..8.0 Hz)
11_env2_position_sweep             0.2581   0.0468      2.078  Env 2 (A 2 s, S 100 %) -> Position +50 %
    Position moved over 0.100..0.600 (knob at 0.100..0.100)
12_all_sources                     0.4655   0.0718      1.388  both LFOs and both envelopes routed, 3 notes
    Position moved over 0.000..0.500 (knob at 0.250..0.250)
    Size     moved over 8..391 ms (knob at 150..150 ms)
    Texture  moved over 0.26..0.66 (knob at 0.66..0.66)
    Pitch    moved over +0.0..+6.0 st (knob at +0.0..+0.0 st)
    Density  moved over 16.0..44.9 Hz (knob at 16.0..16.0 Hz)
    08 measured on the audio: 390.3 Hz in the high half, 177.1 Hz in the low half = 13.68 semitones apart (expect 14)
```

A scene fails if it is silent or clips, if the modulation does not change the
audio, if a routed target does not move, or if an unrouted one does. The
"Density 0.2" in scene 09 is the knob's minimum, 0.25 Hz, printed to one
decimal.

### Section sizes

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

88,416 bytes, 4.5 % of the arena (0.1.0: 68,224). Each voice allocates 5,184
bytes (0.1.0: 4,960), so four voices bring Mote to about 110 KB, 5.6 %. The
growth is mostly the metadata, value formatters and handlers of 30 parameters.
Still within the range of the factory engines (75 to 155 KB). No new runtime
library function is linked.

### CPU

Same method as 0.1.0: instruction counts from the emulator per 128-sample
block, 8 blocks after 40 warm-up blocks, on the demo sample, mono, default
pitch. Budget: 1,741,497 cycles per block at 600 MHz.

| Scene | Instructions per sample per voice | Share of one core at 1 cycle per instruction | 0.1.0 |
| :--- | ---: | ---: | ---: |
| Default patch, 1 voice | 279 | 2.0 % | 277 |
| Default patch, 4 voices | 265 | 7.8 % | 263 |
| Default patch, both LFOs and both envelopes routed, 1 voice | 278 | 2.0 % | n/a |
| Density 120 Hz, Size 250 ms, filter on, 1 voice | 843 | 6.2 % | 806 |
| Same, 4 voices | 815 | 24.0 % | 832 |
| Same, 4 voices, both LFOs and both envelopes routed (worst case) | 822 | 24.2 % | n/a |
| OXIDE (SDK build), default patch, 8 voices | 345 | 20.3 % | 345 |

- **The modulation costs about 2 instructions per sample per voice**, under
  1 %: the default patch went from 277 to 279. It is computed once per block
  and contains no per-sample work.
- **The worst case is 1.19 times 8 OXIDE voices** (0.1.0: 1.20) and 24.2 % of
  a core at one cycle per instruction, 48.3 % at a pessimistic two.
- The dense-cloud rows moved by a few percent in both directions against
  0.1.0. With nothing routed the audio is byte-identical to 0.1.0, so this is
  not a change in the grain engine; the count depends on how many grains
  happen to be sounding in the 8 measured blocks, and an added scene shifted
  where those blocks fall.
- One `voice_tick_idle` call with both LFOs free-running: 88 instructions.
- Render-path stack: 340 bytes with a mono sample, 384 at most (0.1.0: 344
  and 384; OXIDE 296).

The limits of this number are unchanged from 0.1.0: it is not a cycle count,
it ignores cache misses on sample data, and it was taken at default pitch on
a mono sample.

## Review findings

| Finding | Fix | Evidence |
| :--- | :--- | :--- |
| **#3** `make_release.py` left a complete-looking zip after a failed check | Bundle and zip are built as `Mote-<version>.part/` and `.zip.part` and renamed only after the checks pass. On a failed check or an exception they are deleted, together with any bundle and zip of the same version from an earlier build. | `tools/test_release.py` forces a failed check (a patch naming a missing sample), an emulator error (a truncated `MOTE.psyn`) and an exception (a missing input); `dist/` is empty after each. A fourth run with real inputs succeeds. 3 defects caught. |
| **#1** interrupted `dependencies.sh` left an unrecoverable checkout | Clones are made in `<dir>.tmp` and renamed when complete. A commit-less directory from the old script is detected and redone if it holds nothing but `.git`; otherwise the script stops and says so. | `tools/test_dependencies.sh`, offline, against a local repository. |
| Toolchain archive failing its checksum never re-downloaded | The archive is deleted, with a message to run again. | Same script. |
| Interrupted extraction counted as complete | The toolchain counts as installed only with a `.complete` marker, written after the unpacked compiler has run. Extraction goes to `.tmp` first. | Same script. 4 defects caught. |
| **#2** parameter ids an unfrozen contract | Append-only rule, golden table, Voice Sleep handled as described under "Backward compatibility". | See there. |
| `MOTE.psyn` did not rebuild when header variables changed | It now depends on the `Makefile` and `VERSION`. | Changing `--has-voice-tick-idle` in the Makefile rebuilt it during this work. |
| `INSTALL.md` suggested `unzip -o` for updates | A separate "Updating from 0.1.0" section: `unzip -o` for `MOTE.psyn` only, `unzip -n` for samples and patches; `cp -n` for `.system` cards. | The commands are taken from `INSTALL.md` and run against mock cards holding a patch saved over a factory name, a patch named like a new factory patch, and a replaced sample. Every file except `MOTE.psyn` is byte-identical afterwards. 2 defects caught. |
| Testing gaps | Host tests for velocity, Volume, pitch bend, legato, Spread, Direction, Scan, and the direction of Cutoff, Resonance and Key Track. | The mutants the review said survived are now caught (11 in `make mutants`). |
| "Parameter count is unique" unchecked | Now a check in `psyn_check.py`. | Fails when given OXIDE's count. |
| Duplicated `HEADER_FORMAT` and `Report` | **Not done.** The brief made it optional. The three scripts each run standalone and the duplication is about 40 lines. | |

Not addressed, because the brief did not ask: the review's residual notes on
the `SdPaths` fallback root, worst-case pitch and stereo sources in the CPU
measurement, and the length of `psyn_emu.py` (now 2,424 lines).

## Deviations and decisions

### Deviations from the brief

1. **Free-running LFOs do not advance while a part sleeps.** The brief asked
   for free-running phase to keep advancing while the voice idles, "or
   document why not". Mote implements `tickIdle()` and is packaged with
   `--has-voice-tick-idle 1`, and the firmware calls it for idle voices, but
   only when the patch's Voice Sleep is Off (`InstrumentImpl.cpp`, lines 616
   to 632). With Voice Sleep On, which is the default, the firmware calls
   nothing for an idle voice. The plugin API offers no clock, so Mote cannot
   make up the gap afterwards. Result: with Voice Sleep On a free-running LFO
   pauses during silence and resumes from the same phase; with Voice Sleep
   Off it runs through. Idle sleep itself is unaffected: `isActive()` is
   unchanged and a tick does not wake the voice. `INSTALL.md` explains this
   to the user.
2. **The 0.1.0 patches come from the release zip, not from git.** They were
   never committed. See "Backward compatibility".
3. **One 0.1.0 setting is lost:** Voice Sleep Off. Documented precisely
   above, in the README and in `INSTALL.md`.
4. **`make mutants` is not part of `make verify`.** It takes about seven
   minutes against one. Its output for this build is `build/mutants.log`.
5. **Shift + Randomize leaves the modulation alone.** It randomizes the same
   18 parameters as 0.1.0.

### Decisions for you

Section 1 of the brief was implemented as written. These points it left open;
each is one constant or table to change.

| Decision | What I chose | Alternative |
| :--- | :--- | :--- |
| "Normalised space" for Size and Density | The knob's own travel, i.e. the firmware's exponential edit curve. 50 % depth equals half a turn of the knob. | A pure logarithmic (ratio) scale, where a given depth is always the same musical ratio. |
| Pitch depth | 24 semitones at 100 %, as the brief's example. | 12 or 48. |
| Tempo divisions | 17, from 8 bars to 1/32, with dotted and triplet values. | A shorter list without dotted values. |
| What the Rate knob shows when synced | The division name, read from the Sync parameter. A patch keeps one Rate value, so switching Sync changes its meaning (1 Hz becomes 1/4). | Two separate parameters, which would cost 2 ids. |
| Envelope defaults | Attack 10 ms, Decay 0.5 s, Sustain 0 %, Release 0.5 s: a decay shape. | Sustain 100 %. |
| LFO start phase on retrigger | Sine and Triangle start at 0 rising, Saw at -1, Square at +1. | |
| Envelope depth names | "Env 1 Pitch" and so on, without an arrow, in case the Tracker's font lacks one. | |
| Id 22 | LFO 1 Rate, with its range and default fixed by the Voice Sleep argument. Changing either breaks 0.1.0 patches; `make verify` refuses. | |

## Ready to install?

**Yes, on the same terms as 0.1.0: a hardware trial with a backed-up card.**
Everything in the 0.1.0 "Verified on the desktop" list was re-run for this
build and still holds. What 0.2.0 adds to each list:

### Verified on the desktop, new in 0.2.0

- The 52-parameter metadata, the nine tiles and their labels, against the
  firmware source.
- Modulation behaviour on the natively compiled engine and on the ARM binary,
  which agree with every source routed (correlation 1.000000, largest sample
  difference 6.65e-04 over 51,200 samples; unmodulated it is 4.47e-08).
- `voice_tick_idle`: present, matches its header flag, makes no host call,
  runs no library code, leaves the voice inactive.
- 0.1.0 patches loading by position, and the three new patches in the
  firmware's format, decoded by the firmware's own decoder and played.
- The install and update commands.

### Not verifiable without the device, new in 0.2.0

- **The tiles as drawn.** Labels and icons are derived from
  `SynthPatchEditor.cpp`. Whether nine section tiles plus seven macro tiles
  look right and navigate well has not been seen.
- **Value strings that depend on another parameter.** Rate showing "1/4" when
  Sync is on, and Depth showing semitones when Dest is Pitch, rely on the
  firmware passing the live patch to the formatter. The emulator does; the
  source says the device does (`PsynLoader.cpp`, line 628). If it showed a
  stale value, the display would lag until the row is redrawn, with no effect
  on sound.
- **Real tempo.** That `tempo` in the voice context follows the project
  tempo, including tempo changes while a note sounds.
- **When the firmware calls `tickIdle`.** Read from `InstrumentImpl.cpp`, not
  observed.
- **0.1.0 projects.** Patches inside a project use the same loader, but only
  `.patch` files were tested.
- **How the modulation sounds.** Per-grain modulation is a design property
  (see README, "Known limits"). Whether a pitch LFO at low Density is
  musically useful is a listening question.

### On-device checklist for 0.2.0 (about 10 minutes)

Back up the card first. Steps 1 to 5 are the 0.1.0 checklist condensed;
6 to 16 are new. Stop at the first step that fails and note which one.

1. **Boot.** Install or update per `INSTALL.md`, power on. Normal boot, no SD
   content warning.
2. **Other engines intact.** A project that uses other synths sounds as
   before.
3. **Listed.** `MOTE` is in the **Model** list between `FAT` and `OXIDE`.
4. **Built-in tone.** A note with nothing loaded gives a steady tone; it
   fades in under a second after release.
5. **An old patch.** Load `Frozen Drone`, play a chord of up to 4 notes: a
   sustained texture, as in 0.1.0. If you had 0.1.0 installed, load a patch or
   project you saved with it and check it sounds the same.
6. **Tiles.** Press **Edit**. Expect 16 tiles: Osc, Grain, Filter, Amp Env,
   Voice, LFO 1, LFO 2, Env 1, Env 2, then M1 to M6 and Velocity. Note any
   missing macro tile, any label that is cut off, and any tile showing a gear
   where an LFO or envelope icon is expected.
7. **Tile contents.** Osc: Source, Position, Pos Random, Scan, Direction.
   Grain: 8 rows starting with Size. Voice: Trigger, Stereo Spread, Volume,
   Voice Sleep. LFO 1: 6 rows. Env 1: 9 rows.
8. **Old patch, modulation off.** Still on `Frozen Drone`: LFO 1 shows
   Rate `1.00 Hz`, Dest `Off`, Depth `+0 %`; Env 1's five depths read `+0 %`
   (Pitch `+0.0 st`); Voice Sleep reads `On`.
9. **LFO to Position.** On LFO 1 set Dest to `Position`, Depth to about
   `+30 %`, Rate to about `0.50 Hz`. Hold a note: the texture moves through
   the sample and back every two seconds.
10. **Depth in semitones.** Set LFO 1 Dest to `Pitch`: the Depth row now
    reads in `st`. Set Shape to `Square` and Depth to about `+7 st`: the
    pitch alternates between two notes a ninth apart.
11. **Tempo sync.** Set Sync to `Tempo`: the Rate row now reads a note length
    (`1/4` if untouched). Start a pattern; the alternation follows the beat.
    Change the project tempo: it follows.
12. **Retrigger.** With Retrig `On note`, play repeated notes: each starts on
    the same (high) pitch. Set Retrig to `Free run`: notes start wherever the
    LFO is.
13. **Voice Sleep and free-running.** Still on `Free run`, play a note, wait
    three seconds in silence, play again, and listen to where the LFO is.
    Then set Voice Sleep to `Off` on the Voice tile and repeat. Expected:
    with Voice Sleep On the LFO carries on from where it stopped; with Off it
    has moved on during the silence.
14. **Envelope to several targets.** Load `Pluck Bloom` and play single
    notes: each starts as a higher, denser burst and settles within half a
    second. On Env 1, Pitch reads `+6.0 st`.
15. **New patches.** Load `Tide Drift` (slow drift, two LFOs) and
    `Tempo Stutter` (rhythmic, follows the tempo). Hold 4 notes on each.
16. **Worst case and restart.** Load `Scatter Cloud`, route both LFOs
    anywhere, hold 4 notes over a busy pattern; listen for crackles. Save the
    project, power off and on, reopen: the Mote part returns with its patch,
    sample and modulation settings.

If step 1 fails, remove `MOTE.psyn` or restore the 0.1.0 file in the
`System/Synths` or `.system/Synths` folder you updated.

## Open items for 0.2.0

- The device results for steps 6, 10, 11 and 13 are the ones most likely to
  differ from what the source suggests.
- `BRIEF-presets.md` appeared in the project folder while this work was in
  progress. It is not part of this brief; I did not read past its first lines
  and did not commit it.
- A 0.2.0 patch loaded by 0.1.0 was reasoned about, not run.

---

# Mote 0.1.0 (the earlier report, as written)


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

If step 1 fails, remove `MOTE.psyn` from the `System/Synths` or
`.system/Synths` folder where you installed it.

## Open items

- The demo samples are synthetic and plain. Real recordings would show the
  engine better.
- A device result for step 8 decides whether the grain pool can grow again or
  the worst case needs a lower ceiling.
- On Linux `dependencies.sh` does not fetch a toolchain; it prints how to pass
  one.
