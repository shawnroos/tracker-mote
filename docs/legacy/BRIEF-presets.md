> Archived for SKAN compatibility tests. For the current instrument, see the [SKAN guide](../../INSTALL.md).

# Brief: 20 Mote factory presets (after 0.2.0)

Start only after Mote 0.2.0 (`BRIEF-0.2.md`) is merged and verified; presets use the 0.2.0 parameter set, including the LFOs and modulation envelopes.

## Sources: the samples Tracker CE ships

Use the 13 samples in the Tracker CE SD-card content, `sd-card/System/Synths/Samples/OXIDE/` in the pinned tracker-ce repo (MIT, installed on the user's card under `/System/Synths/Samples/OXIDE/`):

Basic_Saw, Basic_Sine, Basic_SuperSaw, Basic_Triangle, Drone_SubFifth, Drone_TapeBrass, Morph_PluckToDrone, Pad_AnalogStrings, Pad_HarmoniumReed, Pad_HollowChoir, Tex_BowedMetal, Tex_GlassShimmer, Tex_TapeDustBed.

- Presets **reference them in place** (e.g. `OXIDE/Tex_GlassShimmer.wav`), the way factory OXIDE patches do; do not copy them into the Mote bundle. Prove from the firmware source (patch sample-path resolution, `SdPaths`, `Synth.cpp`/sample store) that a Mote patch can reference a sample in another engine's sample folder, and test it in the emulator / patch decoder. If cross-folder references are impossible, stop and report before copying anything.
- Fetch the WAVs (sparse checkout `sd-card/System/Synths/Samples/OXIDE` at the pinned SHA, recorded in `dependencies.sh`) so the emulator can play every preset with its real sample.
- Pick the samples by fit; not every sample needs a preset, some can carry several. The Mote demo samples (`MOTE/Mote_*.wav`) may be used for at most 3 presets.
- INSTALL.md: say the presets need the CE SD-card content installed (`/System/Synths/Samples/OXIDE/`), and what happens if it is missing (Mote's built-in tone plays).

## The 20 presets

Spread across these families (roughly 3–4 each), each with a distinct, descriptive name (check the firmware's name length / character limits):

1. Drones and pads
2. Granular clouds and textures
3. Rhythmic, tempo-synced LFO patches
4. Pitched, playable sounds (keys, plucks, bells)
5. Glitch / stutter
6. Evolving soundscapes driven by the envelopes and LFOs

Rules:
- Every preset uses at least one modulation source (LFO or mod envelope) audibly.
- Every preset sets its 6 user macros to something meaningful for that sound (names ≤ the firmware limit, max 6 modifiers each per `Patch.proto`).
- Sensible levels: no clipping, consistent loudness across presets (state the RMS range).
- Keep the existing 0.2.0 factory patches; total in `Patches/MOTE/` is 20 new + existing (or replace the old ones if they duplicate a new preset — say which).

## Verification

- Every patch decodes with the firmware's own nanopb decoder and round-trips byte-identically through `tools/patch_codec.py`.
- Every patch loads and plays in the emulator with its real OXIDE sample: audible, finite, not clipping; its routed modulation measurably moves the output (compare to the same patch with modulation depths zeroed).
- No two presets are near-duplicates (compare parameter vectors and rendered spectra; state the check).
- Render a short audition WAV per preset to `host/out/presets/` (for the user to listen to on the desktop) and an HTML or markdown index listing name, family, sample, modulation routing, macros.

## Release

- Ship as `dist/Mote-0.2.1.zip` (decided: keep the verified 0.2.0 artifact untouched; 0.2.1 = 0.2.0 engine, byte-identical `MOTE.psyn`, plus presets). Free-running LFOs pause while the voice sleeps unless the patch's Voice Sleep is Off: any preset whose sound depends on a free-running LFO must set Voice Sleep Off (or use Retrigger) — say which and why. `make verify` / `make release` pass from a clean clone. INSTALL.md gets a preset list with a one-line description each. REPORT.md gets a presets section.
- Small commits, files staged by name, no push.
