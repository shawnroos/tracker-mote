> Archived for SKAN compatibility tests. For the current instrument, see the [SKAN guide](../../INSTALL.md).

# Brief: structural refactor after the thermo-nuclear review (no behaviour change)

Start only after the 20-preset work (`BRIEF-presets.md`) is committed and verified. This is a **pure refactor**: the shipped `MOTE.psyn` must behave identically. Resolve all five findings below.

## Proof of no behaviour change (do this first, keep it to the end)

Before touching code, capture from the current head:
1. the full metadata dump the emulator reads from `MOTE.psyn` (every param: id, name, min, max, default, curve, isEnum, CC; every formatted value string for a sweep of values per param, including the enum lists; layouts for layoutFlat/layout23/layout33; sample slots; macros; flags/header fields other than build-dependent ones);
2. the regression renders (the existing `regress_render` / ref scenes, every modulation demo scene and every factory + preset patch played in the emulator), as exact sample data.

After the refactor the dump must be **identical** and every render **byte-identical** on the ARM binary and natively. Add this as a permanent `make` target (e.g. `make same-behaviour BASE=<sha>`) so later refactors can reuse it. If anything differs, it is a bug in the refactor, not a reason to update the baseline. `make verify` and `make mutants` (all mutants still caught; adapt the mutant list to the new code shape so the same behaviours stay covered — say which mutants moved and why) must pass at the end.

## 1. One parameter table (blocker)

Today each parameter's facts are hand-written in up to four places: ~45 `helper.addParam` blocks in `src/mote.cpp` (min/max stated twice: metadata and handler clamp), `Params` defaults in `src/mote_engine.h`, `kSizeMin/kSizeMax/kDensityMin/kDensityMax` ("the same numbers as the parameter metadata"), and the hand-listed `Fix(...)` lines in `SanitizeParams`.

Replace with a single compile-time spec table (e.g. `src/mote_params.h`): one row per parameter with id, display name, min, max, default, curve, isEnum, MIDI CC, formatter kind (percent, ms/s time, Hz, semitones, cents, enum list with labels, custom where genuinely needed) and how the value reaches the engine (member pointer into `Params`, or a small typed setter for the few that transform the value, e.g. Pitch rounding, Direction/Trigger enums). LFO and envelope rows are generated from one row template per block (by offset), not written twice.

Then: `createMetadata` = loop over the table; one generic handler = clamp to the row's range and store; `Params` defaults and `SanitizeParams` derive from the table; modulation target ranges come from the table rows. `tools/mote_params.py` stays a separate hand-written frozen contract (it is the test oracle; do not generate it from the C++).

Target: `src/mote.cpp` well under 1,000 lines; adding a parameter = one table row (+ layout placement). Keep everything allocation-free in the audio path and keep stateless lambdas / function pointers where the SDK bridge requires them. Check `.text`/`.rodata` size and render-path stack before/after and report both; a size or stack increase must be explained.

## 2. Voice Sleep absorption: make it a checked invariant (blocker)

The firmware always stores Voice Sleep last. A 0.1.0 patch stores it at id 22, which is now LFO 1 Rate; that row's range (0.02–40, default 1) was chosen so a stored 0 or 1 becomes the default. 0.2.0 patches store Voice Sleep at id 52, so the same trap applies to whatever is appended first in any future version.

- State the rule in the append-only contract (`tools/mote_params.py` docstring, `src/mote.cpp` contract comment, README): *the first parameter appended in a new version must turn a stored 0 or 1 into its default (no change in sound).*
- Add a check to `make verify` that, for every version boundary in the golden table (22 for 0.1.0→0.2.0, and the current end for the next version), simulates a previous-version patch carrying Voice Sleep 0 and 1 through the firmware's deserialisation replica and asserts every newer parameter ends at its default. Show it fails if LFO 1 Rate's minimum is changed to 0.
- For the *next* boundary (id 52), the check should state clearly that no parameter exists there yet and what the next author must satisfy.

## 3. Split `tools/psyn_emu.py` (blocker)

2,424 lines mixing the CPU/memory model, firmware-logic replicas, numeric helpers and checks (`run_mote` 686 lines, `run_modulation` 285, `check_metadata` 148). Split into a package, for example:
- `tools/emu/machine.py` — Unicorn setup, host ABI, `Arena`, `Machine`, faults
- `tools/emu/firmware.py` — loader replica (`readValidatedPsynHeader` / `ensurePluginLoaded`), `firmware_deserialize`, `tile_labels`, each citing the firmware file and line range it mirrors
- `tools/emu/signal.py` — `stats`, `estimate_frequency`, WAV reading, etc.
- `tools/emu/checks/*.py` — one module per check area (static/load, metadata, render, bounds, modulation, legacy patches, presets/patches, self-test, CPU), each a plain function of `(machine or path, report, ...)`
- `tools/psyn_emu.py` — thin CLI that runs the check list (keep its command line unchanged so the Makefile and docs keep working)

No module over ~600 lines, no function over ~150. The printed check lines, their count and their order should stay the same (state any intentional difference). Dedupe the header format / `Report` shared with `psyn_check.py` and `check_patches.py` while you are there.

## 4. Modulation target application as a table

The five hand-unrolled blocks at the end of `Engine::ComputeModulation` (linear for Position/Texture, exponential-knob for Size/Density, semitones for Pitch, with an inconsistent ±48 vs ±24 Pitch clamp) become one loop over a five-row target table {Params member, curve kind, spec row}. The output must stay bit-identical; the ±48/±24 inconsistency must disappear without changing output (prove the ±48 path was unreachable, or report if it was not).

## 5. Split `host/test_mod.cpp`

1,026 lines. Split by area (LFO shapes & sync, envelopes, routing/summing/clamping, legacy-patch compatibility), sharing fixtures via `host/test_util.h`. Same tests, same count, same assertions.

## Done

- All five resolved; `make same-behaviour`, `make verify`, `make mutants` pass; clean-clone rebuild gives a byte-identical `MOTE.psyn` to the pre-refactor build (if the toolchain makes the binary differ only because code moved, explain and rely on the behaviour proof — state which).
- Release: do **not** bump the version or rebuild the zip unless `MOTE.psyn` changed; if it changed only in layout of code (same behaviour), ship it as the next patch version and say so.
- REPORT.md: a short "Refactor" section with before/after line counts, sizes, stack, and the proof.
- Small commits, files staged by name, no push. End with a short summary and the REPORT.md path.
