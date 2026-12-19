> Archived for SKAN compatibility tests. For the current instrument, see the [SKAN guide](../../INSTALL.md).

# Brief: granular sample synth for Polyend Tracker CE (Beads DSP → `.psyn`)

## Goal

Build a loadable Tracker CE synth engine (`.psyn`) where the user loads a sample into a sample slot and plays/tweaks it as a granular texture synth. The grain engine is ported from Mutable Instruments **Beads** (MIT). Target: Tracker+ and Tracker Mini (IMX, Cortex-M7 @ 600 MHz). The original Tracker (MK66) cannot load `.psyn` — out of scope.

Working name: code name `MOTE`, display name `Mote`. **Do not** use the names "Mutable Instruments", "Beads" or "Clouds" in the plugin name, display strings or patch folder (MI derivative-work guideline). Credit them in LICENSE/README attribution only.

## Sources (read these first)

- Tracker CE: https://github.com/polyend/tracker-ce (MIT + wholesale-clone restriction that does not apply to plugins). Key files:
  - `synth-plugin-sdk/README.md`, `docs/custom_synth_sdk.md`, `docs/memory_map.md` §4
  - `synth-plugin-sdk/engines/oxide.cpp` — **the template**: C++20 `CustomSynthVoice` with one `SampleSlot`, cubic interpolation, ADSRs, multi-page layout
  - `synth-plugin-sdk/Makefile`, `tools/psyn_builder.py`, `tools/psyn.ld`
- Beads: https://github.com/pichenettes/eurorack/tree/master/beads (MIT). DSP in `beads/dsp/` (`granular_player.h`, `grain.h`, `grain_envelope.h`, `granular_processor.h`, `randomized_parameter.h`, `processor.cc`), tables in `beads/resources.*`. Depends on `stmlib` (git submodule → https://github.com/pichenettes/stmlib, MIT).
- Clouds (`eurorack/clouds/dsp/`) may be consulted for reference but Beads is the base.

## Project layout (in `~/projects/Tracker`, currently empty except this brief)

- `git init` the project. Bring in tracker-ce, eurorack (beads only is fine) and stmlib as **git submodules or pinned shallow clones under `third_party/`**, with the exact commit SHAs recorded in README. Do not modify third-party trees; copy-and-adapt the Beads DSP files you need into `src/dsp/` with their original MIT headers kept and a note on what changed.
- `src/mote.cpp` — the voice/engine.
- `Makefile` — builds `build/MOTE.psyn` using the SDK's flags/linker script/`psyn_builder.py` (reuse the SDK Makefile's CXXFLAGS/LDFLAGS; point include paths at the tracker-ce checkout). Toolchain on this machine: `/opt/homebrew/bin/arm-none-eabi-g++` 15.3 (SDK expects 10.3 bundled `agt/`; host toolchain is the fallback it already supports — note any issues).
- `host/` — a desktop test harness (native clang/g++) that compiles the same DSP + voice code against a minimal stub of the SDK types if feasible (or the DSP core alone if the SDK headers won't build natively), loads a WAV, plays notes with given params, and writes an output WAV.
- `LICENSE` (MIT, with Polyend and Émilie Gillet / Mutable Instruments copyright notices preserved), `README.md` (what it is, build, install, parameters, attribution, pinned SHAs, known limits).

## Required behaviour

1. **Sample source**: one `SampleSlot` ("Source"). The grain engine reads grains **directly from the loaded sample** (read-only, from `patch->getSample(0)`), not from a live-recorded circular buffer. Handle mono/stereo, the sample's own rate vs `sdk::kSampleRate` (44.1 kHz), int16 vs whatever the SDK `Sample` format is, and the "no sample loaded" case (silence or a safe fallback like OXIDE's). Bounds-check every read.
2. **Grain engine**: adapt Beads' granular player: grain scheduling, grain envelope shape, randomisation of position/size/pitch, voice stealing of grains. Fix all sample-rate-dependent constants for 44.1 kHz (Beads assumes its own fixed rate — find it and convert). Keep grain count bounded for CPU.
3. **Note → pitch**: the played note transposes the grains relative to a root (C-4 / sample's `basePitch` if the SDK provides it).
4. **Parameters** (mapped onto Tracker pages like OXIDE does): Position, Size, Pitch (fine/semitone offset), Density, Texture (envelope shape), Time/Position Random, Size Random, Pitch Random, Stereo Spread, Feedback-free Dry/Wet is not needed (it's a source synth) — instead an Amp ADSR, and a simple filter (LP cutoff/res, can reuse OXIDE's filter or a simpler SVF). Trigger mode: free-running "Density" grains vs. grains retriggered on note-on. Choose sensible defaults that make sound immediately on a loaded sample.
5. **Polyphony**: start with `--max-voices 4`, `--default-voices 2`. Each voice runs its own grain scheduler reading the shared sample. If CPU estimate suggests otherwise, document it.
6. **Memory**: no heap allocation in the audio path; no SD/FatFs I/O in `renderVoiceAudio()`. Keep `.text+.rodata+.data+.bss` small (the arena is 1.9 MB shared by all engines; report final section sizes from `arm-none-eabi-size`).
7. `--supports-idle-sleep 1` only if `isActive()` truly goes false when silent.

## Definition of done

- `make` from a clean checkout produces `build/MOTE.psyn` with zero errors; warnings either fixed or explained. Paste the `arm-none-eabi-size` output into README.
- `python3 tools/psyn_builder.py` header fields are correct (inspect the produced header: magic, code name, flags incl. `HAS_SAMPLE_SLOTS`).
- Host harness renders at least 3 WAVs from a test sample (generate one if none: e.g. a short synthesized chord or spoken-ish noise burst) with different parameter settings (e.g. frozen-position drone, scattered high-density cloud, pitched-up sparse grains), output under `host/out/`. Verify they are **not silent and not clipping** (print peak/RMS) and that changing parameters measurably changes the output. A green build that renders silence is a failure.
- A test proving the no-sample case and out-of-range Position/Size don't read out of bounds (e.g. ASan build of the host harness).
- README "Install" section: copy `MOTE.psyn` to `/System/Synths/` on the SD card; samples go in `/System/Synths/Samples/MOTE/`.
- Everything committed in small, logical commits (`git add <files>` by name, never `git add -A`). No push (no remote).
- Final report written to `~/projects/Tracker/REPORT.md`: what was built, how it was verified, section sizes, CPU estimate (cycles or ops per sample per voice, rough is fine), deviations from this brief, and what still needs hardware testing.

## Addendum: ship it to a device (owner: Fable)

A previous worker made one commit (`3643ee6`: `dependencies.sh` pinning tracker-ce, beads and stmlib sparse checkouts, LICENSE, .gitignore). Review it, keep what is right, fix what is not, then carry the work all the way to an **installable release**, on top of everything in the Definition of done above:

1. **Binary compatibility with the real loader.** The `.psyn` must be loadable by the firmware's actual loader, not just produced by `psyn_builder.py`. Fetch the loader source (`synth/source/synths/PsynLoader.*` and whatever it depends on in tracker-ce, at the pinned SHA) and verify against it: header magic/version/flags, ABI version, required exported entry points, relocation types used by your ELF (only types the loader handles), section sizes within `PsynLoader::kArenaSize`, alignment, and that no unresolved/forbidden symbols are pulled in (e.g. libc calls the host API does not provide, `__aeabi_*` helpers, static constructors the loader does not run). If practical, build a host-side harness that runs the loader's header parsing + relocation logic over `MOTE.psyn` (compiled natively, with hardware bits stubbed) and confirms it accepts the file. Also compare header fields against a factory prebuilt (`synth/prebuilt/*.psyn`) and the SDK's own `OXIDE.psyn` built with the same toolchain. If the host toolchain (GCC 15.3) vs the SDK's expected 10.3 is a risk, say so and prefer whichever the loader evidence supports.
2. **Release bundle.** Produce `dist/Mote-<version>/` and a matching `dist/Mote-<version>.zip` laid out as the **SD-card root**, so the user unzips it onto the card:
   - `System/Synths/MOTE.psyn` (check the exact path the CE firmware scans — the docs mention both `/System/Synths/` and `/.system/Synths/` on Tracker CE; resolve it from the firmware source and use the right one; if the firmware checks both, say so)
   - `System/Synths/Samples/MOTE/` with 2–3 small, license-clean demo samples you generate yourself (16-bit WAV)
   - `System/Synths/Patches/MOTE/` with 3–5 factory `.patch` files whose format you verify against the firmware/SDK patch serializer (only include them if you can prove the format; otherwise omit and say why)
   - `INSTALL.md`: requirements (Tracker+ or Tracker Mini on Tracker CE firmware, the minimum CE version that has `.psyn` support — find it in CHANGELOG), step-by-step install, how to pick the engine on a synth track and load a sample into the Source slot, parameter page guide, uninstall, and troubleshooting (engine not listed, sample slot empty, silence).
3. **`make release`** reproduces the bundle and zip from a clean checkout after `./dependencies.sh`.
4. **REPORT.md** gains a section "Ready to install?" listing exactly what was verified on the desktop (with commands and outputs) and what can only be checked on the device, plus a short on-device test checklist the user can follow in 5 minutes.

The user will install this on real hardware. Treat "it builds" as nowhere near done: anything that would make the firmware reject or crash on the file is the main risk to retire.

## Out of scope / do not

- Do not flash or touch any hardware. Hardware verification is explicitly unverified — say so in REPORT.md.
- Do not modify the tracker-ce firmware itself.
- Do not port Beads' reverb, delay mode, CV/UI code, or Clouds' spectral/looping modes.
- If the SDK headers make a native host build impractical, do not spend hours on it: test the DSP core natively and document the gap.
