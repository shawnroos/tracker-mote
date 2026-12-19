> Archived for SKAN compatibility tests. For the current instrument, see the [SKAN guide](../../INSTALL.md).

# Brief: Mote 0.2.0 — modulation sources, tile layout, review fixes

Mote 0.1.0 (see `BRIEF.md`, `REPORT.md`) is built and packaged. This brief adds modulation, regroups the Patch Editor tiles, and fixes the findings of the code review of `256b8c5..e116b73` (report: `/tmp/compound-engineering-501/ce-code-review/20261218-193351-f310d061/report.md`; if that file is gone, the findings are restated below). The user will install the result on a real Tracker+ / Tracker Mini, so every rule from `BRIEF.md` still holds: stock CE firmware ≥ 1.1.0 only, no firmware changes, nothing in the audio path that allocates or does I/O, a green check that cannot fail is not evidence.

## 1. Modulation sources (user decisions — do not change without asking)

**Two LFOs and two modulation envelopes, per voice.**

Modulation targets are the parameters that had a CV input on Beads (`beads/drivers/cv_adc.h`):

| Beads CV input | Mote target |
|---|---|
| TIME | Position |
| SIZE | Size |
| SHAPE | Texture |
| PITCH (V/Oct) | Pitch |
| DENSITY | Density |

(Beads' ASSIGN input routes to feedback / dry-wet / reverb, which Mote does not have — no target for it.)

**LFOs — one destination each.** Per LFO:
- Rate (free Hz, or tempo-synced divisions when Sync is on; tempo comes from `InstrumentVoiceContext::tempo`)
- Shape: Sine, Triangle, Saw, Square, Sample & Hold, Smooth Random
- Sync: Free / Tempo
- Retrigger: On note / Free-running (free-running phase must keep advancing while the voice idles — use `--has-voice-tick-idle 1` / `tickIdle()` and keep idle sleep correct, or document why not)
- Destination: Off, Position, Size, Texture, Pitch, Density
- Depth: bipolar

**Envelopes — universally available.** Each envelope is ADSR (retriggered on note-on, independent of the amp envelope) and has its **own bipolar depth knob for every target** (Position, Size, Texture, Pitch, Density), so one envelope can drive several targets at once.

**Combination rule.** Modulation is added to the parameter's knob value (after the firmware's macro modulation, which arrives as the param value) in normalised parameter space; sum of all sources then clamped to the parameter's range. Pitch depth should be expressed in semitones (state the range you choose, e.g. ±24 st at full depth). Compute modulation at control rate (once per block or per small sub-block), not per sample, unless a measured artifact (zipper noise on Pitch/Position) forces finer steps — measure it.

## 2. Parameter contract (fixes review #2)

- New parameters are **appended** after the existing 22 (`MoteParamId` values 0–21 never change). Make this an explicit rule in `src/mote.cpp` and README.
- The host-injected Voice Sleep param moves from index 22 to the new end. Check what the firmware does with Voice Sleep values in 0.1.0 patches (positional load, `PatchImpl.cpp` ~940, `PsynLoader.cpp` ~310) and handle it: either prove old patches load correctly with sensible defaults for every new param, or document precisely what an old patch loses.
- Add a golden `(id, name, min, max, default)` table check to `tools/psyn_emu.py` `check_metadata` so any renumber/reorder fails `make verify`.
- Prove backward compatibility: the 0.1.0 factory patches (from git history) load in the 0.2.0 engine in the emulator with every old knob landing on the same parameter and every new param at its default (i.e. modulation off).
- The "param count is unique vs factory engines" claim: re-check it for the new count and add a `psyn_check.py` check, or drop the claim.
- Check firmware limits that the bigger param count could hit (patch serializer, editor lists — `kMaxSynthParamStringsCount = 30` per section, CC maps, etc.).

## 3. Patch Editor tile layout

The Tracker Patch Editor grid is 4×4 = 16 tiles (`instrumentEditor.h` `kGridRowsCount/kGridColumnsCount`). Sections fill it first, then 7 macro tiles (6 user + Velocity); anything past 16 is dropped (`SynthPatchEditor.cpp` ~1420–1600). **Keep ≤ 9 sections so all macro tiles stay.** Icons/labels come from name substrings (Oscillator→Osc, Modulation→Mod, LFO→"LFO n", Envelope→"Env n", Amp Envelope→"Amp Env", Filter, Voice→gear; anything else → gear + `shortName`). One section must be named "Voice" (Voice Sleep injection, `PsynLoader.cpp` `hasVoiceSectionInLayout`).

Target layout (9 tiles), randoms grouped with the knob they randomise:

| Tile (section name → label) | Elements |
|---|---|
| "Grain Oscillator" → Osc | Source slot, Position, Position Random, Scan, Direction |
| "Grain" (gear, shortName "Grain") | Size, Size Random, Density, Jitter, Texture, Pitch, Fine, Pitch Random |
| "Filter" | Cutoff, Resonance, Key Track |
| "Amp Envelope" → Amp Env | Attack, Decay, Sustain, Release |
| "Voice" | Trigger, Spread, Volume (+ Voice Sleep, injected) |
| "LFO 1" | its 6 params |
| "LFO 2" | its 6 params |
| "Mod Envelope 1" → Env 1 | A, D, S, R, 5 target depths |
| "Mod Envelope 2" → Env 2 | A, D, S, R, 5 target depths |

Verify the labels/icons each name produces against `SynthPatchEditor.cpp`'s matching order (e.g. "Mod Envelope" must not hit the "Modulation" branch; "Grain Oscillator" must not hit another branch first; LFO numbering comes from `lfoCount`, Env numbering from `envCount` and the Amp Envelope check runs first) and state the resulting tile list in REPORT.md. Update `layout33`/`layout23` sensibly for the Polyend Synth (keep `layout23 = layoutFlat` if valid). Keep the emulator check that every param and the sample slot appears exactly once.

## 4. Review fixes

- **#3 (P2)** `tools/make_release.py`: write the zip to a `.part` path, verify, `os.replace` only on success; remove partial output on failure. Prove it with a test that forces a check failure.
- **#1 (P2)** `dependencies.sh`: an interrupted first fetch must not leave an unrecoverable dir (temp dir + rename, or detect a HEAD-less dir and redo). Also: a toolchain archive that fails its checksum must be deleted so a re-run re-downloads; an interrupted extraction must not count as complete.
- **P3** `Makefile`: `MOTE.psyn` must rebuild when header variables in the Makefile change.
- **INSTALL.md**: the update instructions must not overwrite user-saved patches in `Patches/MOTE` (currently suggests `unzip -o`).
- **Testing gaps**: add host tests for velocity scaling, pitch bend, legato, Spread panning, Direction reverse, Scan travel, and direction (not just change) of Cutoff and Key Track.
- Optional, only if cheap: deduplicate `HEADER_FORMAT`/`Report` across `psyn_check.py`, `psyn_emu.py`, `check_patches.py`.

## 5. Definition of done

- `VERSION` = 0.2.0; `make verify` passes from a clean clone after `./dependencies.sh`; `dist/Mote-0.2.0.zip` built by `make release`.
- New host + emulator tests for the modulation system, each shown to fail when the behaviour it pins is broken (mutate, watch it fail, restore — in a scratch copy or by exact-string reversal, never `git checkout` over uncommitted work): LFO shapes/rates (incl. tempo sync at two tempos), retrigger vs free-running (incl. phase advancing during idle), destination routing (each target moves only when routed), depth sign, envelope multi-target depths, sum clamping, Off destination = bit-identical to no modulation, NaN/extreme values on every new param.
- Rendered demo scenes showing each LFO and envelope routing (peak/RMS + measured effect), added to `host/out/`.
- CPU re-measured in the emulator: default patch and a worst case with both LFOs and both envelopes routed, 4 voices, high density. Compare to 0.1.0 and to 8 OXIDE voices as before.
- 2–3 new factory patches that use the modulation (verified by the patch decoder and played in the emulator), keeping the existing 5 (re-saved in the 0.2 format only if needed — say which).
- REPORT.md: new section for 0.2.0 (what changed, verification, CPU, tile list, backward-compat proof, deviations), on-device checklist extended with modulation and tile steps.
- Small logical commits, files staged by name. No push.
- End your reply with a short summary, the zip path and the REPORT.md path.
