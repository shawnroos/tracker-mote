---
title: Hammond B-3 and Leslie for Tracker+ - Plan
type: feat
date: 2026-12-21
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---
# Hammond B-3 and Leslie for Tracker+ - Plan

## Goal Capsule

**Objective:** Play a convincing B-3 on Tracker+. Hold a chord, pull out the high drawbars, then switch the Leslie to fast. The top should flare up while the low end takes a few seconds to catch up. Release the keys and play a clipped answer: the percussion should come back.

**Means:** A native, sample-free `.psyn` with one upper manual and a shared rotary cabinet per Tracker part (KTD1–KTD5).

**Authority:** The agreed scope below governs the instrument. Use the Hammond service manual for wiring, the pinned CE source for host behavior, and level-matched listening for voicing. Document deviations rather than calling estimates measurements.

**Execution:** One isolated `b3/` addition, one prospective PR. The implementer owns the build, evidence and handoff. Stop if the part state cannot be isolated or the four-note target fails on hardware. Shawn approves the sound and any installation or release separately. This document authorizes neither.

## Product Contract

### Summary

Model the upper B registration of a Hammond B-3 with nine live drawbars, key contacts, harmonic percussion, scanner vibrato/chorus and a driven Leslie 122-style cabinet. Make the dry instrument independently playable and judge it before adding the speaker.

### Problem Frame

A sustained organ sample can capture one registration at one speed. It cannot reproduce how shared pitches reinforce each other, how a legato phrase spends one percussion attack, or how changing rotor speed reshapes an already sounding chord. Those are the things a Tracker player needs to hear and control.

### Requirements

- **R1.** Play polyphonically across the 61-key manual, MIDI 36–96 inclusive, with the 8′ drawbar at concert pitch. Expose all nine drawbars, each 0–8. A change affects held keys without restarting them. Fold out-of-range Tracker notes by octaves into the manual before lookup, retaining original note identity for release.
- **R2.** Preserve wheel phase across overlapping notes. Offer adjustable contact click and pitched leakage. Strike velocity may affect contact timing, not sustained loudness by default. Expression swells the whole chord without another attack.
- **R3.** Offer percussion Off/On, Second/Third, Soft/Normal and Fast/Slow. Only a fresh press after all keys are up starts a new decay. With percussion on, silence the 1′ rank without changing its stored position. Normal reduces the manual level; Soft restores it.
- **R4.** Provide scanner Off, V1–V3 and C1–C3, separate from cabinet motion. Provide direct output, stopped cabinet, slow and fast. Speed changes and mid-ramp reversals must preserve rotor position. Drive acts on the chord, not each note separately.
- **R5.** Target four simultaneous notes in one part. Provide six usable macros, named native patches and reliable save/reload. Two parts playing the same patch must not share keys, percussion, drive or rotors.

### Scope Boundaries

Defer the lower manual, pedals, dual registrations, cabinet variants and exact component-by-component circuitry. Brake is a performance extension, not a claim about the original two-speed switch. No custom firmware, external effect slot, samples, separate editor, or change to SKAN. Do not promise unlimited organ polyphony or continuous rotor motion during host sleep.

### Success Criteria

Approve three comparisons in order: dry organ, scanner, then cabinet. A convincing wet patch cannot compensate for wrong foldback or a percussion envelope that fires on every note. A playable preview requires a real Tracker+ check; an ARM render alone is not one.

## Planning Contract

### High-Level Technical Design

```text
one part:   CE note lanes -> key contacts -> shared wheel identities
                                   |                       |
                 selected 4′ or 2⅔′ bus              nine drawbar gains
                                   |                       |
                         one percussion decay       scanner / bypass
                                   +-----------+-----------+
                                               |
                                   expression -> drive -> direct tap
                                               |
                                      ~800 Hz crossover
                                     /                 \
                             drum, slow response    horn, quick response
                                     \                 /
                                      stereo microphone mix
```

```text
CE block: events -> render each active lane -> sum L/R -> voice 0 post -> stereo
internal buses before post: L = manual, R = unattenuated percussion source
part life: bind -> play -> release contacts -> drain filters -> sleep -> resume
percussion: armed -> first down -> decaying -> spent while held -> all up -> recharge
rotor command: stopped / slow / fast -> slew from current speed -> hold target
```

### Key Technical Decisions

**KTD1. One instrument per part.** The pinned [CE render loop](https://github.com/polyend/tracker-ce/blob/24e7d401c815c6336936ddaae8dbd4f7a5e30388/synth/source/instrument/InstrumentImpl.cpp#L596-L714) adds both channels before calling voice zero, even when another voice alone is active. Use that callback to turn the two internal mono buses into final stereo exactly once. Keep the scanner on the manual bus only. Never publish a build where the callback is missing: that would expose the raw percussion bus.

Voice zero owns the part clock, gate and effects, not the musical first note. Connect sibling voices through a fixed-capacity binding keyed by the live host patch identity, never filename, plugin ID, proxy address or voice index alone. CE creates a patch per part (`core/synth/Synth.cpp:184–201`); the bridge gives each voice its own proxy of that patch (`synth-plugin-sdk/include/psyn/psyn_cpp_bridge.h:459–468,580–600,795–799`). Prove identity and lifetime in U1 before depending on them. Clear membership on rebind, shrink, reset and teardown; reject ambiguous bindings silently in audio and flag them in the harness. No allocations, I/O or logging in render.

```text
same part, same block: read one phase origin -> render all lanes -> advance once
new lane while held:    replace lane key atomically -> no false all-up edge
real last key up:       clear held bit immediately -> release click may still sound
reset / patch change:   discard old lanes, charge and tails -> fresh, armed part
```

Use a one-entry held-note stack per polyphonic lane so a stolen note cannot reappear when its replacement ends. Check the actual CE allocator, not just direct note callbacks. Count held lanes by events, never by nonzero samples: all drawbars can be at zero. Track real off/on order within one block; immediate re-presses can have less than full charge. Advance state through rendered tails. CE stops post-processing after 32 consecutive quiet blocks (about 93 ms; `synth/source/instrument/InstrumentImpl.h:113–114`). Finish recharging within that quiet window so the first note after a long rest gets full percussion. Freeze wheel and motor phase during skipped blocks, then resume from the saved phase. No fake wall clock or always-on noise to defeat sleep.

**KTD2. Model the generator, not nine harmonic oscillators per note.** Use a 91-entry wheel specification with phase origins and fixed-point increments. Evaluate only referenced wheels from the same part clock; share or cache identical reads when profiling justifies it. Do not reset phase on key-down. Use the [gear and tooth table](https://www.goodeveca.net/RotorOrgan/ToneWheelSpec.html): nominal frequency is 20 revolutions/s × gear ratio × teeth. Wheels 85–91 have 192 teeth and different gearing. Wheel 85 is about 4189.09 Hz, not exactly twice wheel 73.

| Drawbar | 16′ | 5⅓′ | 8′ | 4′ | 2⅔′ | 2′ | 1⅗′ | 1⅓′ | 1′ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Semitones from 8′ | −12 | +7 | 0 | +12 | +19 | +24 | +28 | +31 | +36 |
| Bottom C wheel | 13 | 20 | 13 | 25 | 32 | 37 | 41 | 44 | 49 |
| Top C wheel | 61 | 80 | 73 | 85 | 80 | 85 | 89 | 80 | 85 |

Start the 8′ rank at wheel 13. Raise results below 13 by an octave; subtract octaves while above 91. [Foldback and leakage](https://electricdruid.net/technical-aspects-of-the-hammond-organ/) explain why the bottom octave does not use pedal wheels 1–12 and why top C triples two pitches. Add repeated taps coherently; do not deduplicate their gains. Start with 0 silent and roughly 3 dB per nonzero step as a **voicing estimate**. Smooth edits, not the key attack. Use fixed headroom rather than dividing by the number of active drawbars or keys.

**KTD3. Generate clicks from switching.** Stagger and briefly bounce nine gates over the moving wheel signals. Seed variation by key and strike for repeatable renders. Model release separately, with a smaller transient. [Moro et al.](https://pubmed.ncbi.nlm.nih.gov/29195432/) studied contact timing and touch at onset; release settings are a listening decision. Start leakage with a quiet contribution from the physically paired wheel where verified, gated by sounding contacts, not broadband hiss or an idle bed. Compare against the simpler [Pekonen et al. model and demos](https://research.spa.aalto.fi/publications/papers/dafx11-hammond/), which use an extra enveloped sinusoid for click. Keep the contact model if it makes articulation follow registration convincingly.

**KTD4. Follow the actual buses.** The [Hammond service manual](https://civade.com/AudioPro/Hammond/Hammond_service_manual_A_A-100_BA_BC_BCV_BV_B2_B3_C_CV_C2_C2_text.pdf) describes the percussion path on printed pp. 1-17 and 2-37–38. Tap the selected rank *before* drawbar gain, retain the normal pitched drawbar path, and apply one decaying gain to the sum. Later notes join the remaining decay. Mix after scanner and before expression. Enabling percussion while held must not invent a new strike.

Use the manual's 412 rpm scanner (about 6.87 Hz), not the Leslie speed. Fit a short dispersive delay network to [Werner, Dunkel & Germain, Table 2 and Figs. 9–11](https://dafx16.vut.cz/dafxpapers/38-DAFx-16_paper_54-PN.pdf). Scan nine positions forward and back in 16 steps, interpolating adjacent tap outputs. The depth maps differ in spacing as well as width:

```text
V1/C1: 1 2 3 4  5  6  7  8  9     V = scanned signal
V2/C2: 1 2 3 5  7  9 11 12 13     C = direct plus scanned signal
V3/C3: 1 2 4 7 10 13 16 18 19     Off = direct signal
```

**KTD5. One amplifier, two moving sources.** Start with a gain-compensated soft saturation stage and a complementary split near 800 Hz. Model separate changing path lengths with interpolated delays, directional level and treble shading for each microphone. The [122A measurements](https://doi.org/10.1155/2008/849696) support coupled frequency and amplitude motion, not a stereo pan alone. Check that summing to mono retains movement. Direct bypasses the cabinet; Stop keeps its coloration and brakes both rotors.

| Initial motor targets | Slow | Fast | Speed up | Slow down |
|---|---:|---:|---:|---:|
| Horn | 46 rpm | 405 rpm | 0.9 s | 1.0 s |
| Drum | 38 rpm | 395 rpm | 5.5 s | 4.8 s |

These are [one owner's measured 122XB values](https://groups.google.com/g/alt.music.hammond-organ/c/eTiqh_4QsvE), not a vintage 122 specification. Treat times as approximate 95% travel targets for the first listening pass. Integrate speed into phase. On reversal, change the target without resetting speed or phase.

**KTD6. Budget for the whole song.** CE at `24e7d401` uses 128 frames at 44.1 kHz, about 2.90 ms for the **entire** audio block. Eight synth voices are shared across parts (`core/config/config.h:29`, `core/synth/Synth.cpp:779–806`). Start at four default and maximum for B3K. Prefer reducing interpolation and inactive wheel work over changing gate behavior. If memory is tight, shorten the cabinet paths within the measured sound target before compromising part isolation.

## Implementation Units

All `b3/` paths below are new. Use the pin in `dependencies.sh`, GNU Arm Embedded 10.3-2021.10 and the SDK flag extraction in `tools/sdk_flags.mk`. Keep build products out of the source tree under `build/b3/`.

### U1. Prove the shared instrument boundary

**Goal:** Establish part ownership and callback order before voicing. **Requirements:** R2–R5. **Dependencies:** None.

**Files:** `b3/Makefile`, `b3/plugin.cpp`, `b3/part.h`, `b3/tests/part.cpp`, `b3/tests/arm.py`.

**Approach:** Build a minimal two-bus probe using `src/skan.cpp:193–232` as the post-process example. Exercise the pinned `InstrumentImpl` allocator on host and the packaged bridge with `tools/emu/machine.py`. Extend the harness locally to use distinct simultaneous host patch handles **and separate parameter stores**: `Machine.create_voice` currently binds every voice to `self.host_patch`. Verify `PsynLoader.cpp:1705–1713` forwards the same host handle to sibling proxies and a different one to the other part.

**Test scenarios:** (1) Hold only lane 2 and verify one post call, correct sums and one clock advance. (2) Interleave identical patches on two parts, then replace one patch and recycle its address. (3) Steal the oldest of four notes, release it late, shrink voices, then reset. (4) Break the post hook and confirm the harness rejects the binary.

**Verification:** Trace lane, patch, held mask and post count against the expected sequence. Block later integration on any cross-part state or stale owner.

### U2. Make the dry organ speak

**Goal:** Approve one dry keyboard before effects. **Requirements:** R1–R3. **Dependencies:** U1.

**Files:** `b3/wheels.h`, `b3/manual.h`, `b3/part.h`, `b3/plugin.cpp`, `b3/tests/manual.cpp`, `b3/tests/wiring.csv`, `b3/audition.py`.

**Approach:** Implement KTD2–KTD4 through percussion, initially bypassing the scanner. Transcribe an independent wiring fixture from the manual's frequency chart and cross-check the secondary table. Render isolated ranks, repeated notes and chord phrases.

**Test scenarios:** (1) Check all 549 key/rank cells, including top and bottom C, wheel 46 at 440 Hz and double foldback. (2) Verify two keys sharing a wheel reinforce in phase across a block boundary. (3) Compare `008000000`, `888000000` and `888888888` at fixed gain, with click and leakage isolated. (4) With drawbars closed, play staccato then overlapping thirds; check the single decay, recharge, Soft/Normal compensation and 1′ restoration. (5) Sweep velocity and edit held drawbars; no sustained velocity scaling or new strike. (6) Compare a short all-up gap to a full tail followed by simulated sleep. The latter must restore the initial attack level. (7) Play MIDI 24 and 36 together, then release each separately: both sound the bottom C but neither release kills the other lane.

**Verification:** Save annotated dry renders, frequency and envelope measurements. Deliberately replace shared percussion with per-key triggering and show that the legato check fails.

### U3. Add the scanner and Leslie

**Goal:** Make motion audible without masking articulation. **Requirements:** R3–R5. **Dependencies:** U2.

**Files:** `b3/scanner.h`, `b3/cabinet.h`, `b3/part.h`, `b3/tests/motion.cpp`, `b3/audition.py`.

**Approach:** Add KTD4 and KTD5 in series. Expose diagnostic taps in the host harness only. Compare the same performance after each stage. Smooth mode transitions; keep delay history bounded and clear it on reset.

**Test scenarios:** (1) Feed 1760 Hz through V1–V3 and compare depth ordering and waveform, then verify the dry component in C1–C3. Isolated percussion must not acquire scanner sidebands. (2) Probe 200, 800 and 2000 Hz through the cab for modulation, crossover cancellation and mono loss. (3) Hold a chord through slow → fast → slow, reverse halfway, brake, resume, then bypass. (4) Force maximum drive with all ranks, then silence and wake.

**Verification:** Capture rotor speeds and stereo/mono audio. Check settled rates within 1% and ramp times within 10% of the selected model, not as proof of historical accuracy. Reject clipping, runaway tails, discontinuous speed or loss of the fundamental in mono.

### U4. Map the controls and voice the bank

**Goal:** Make the organ performable from patterns. **Requirements:** R1–R5. **Dependencies:** U3.

**Files:** `b3/controls.h`, `b3/plugin.cpp`, `b3/presets.py`, `b3/tests/patches.py`, `b3/README.md`.

**Approach:** Use native sections Drawbars, Contacts, Percussion, Scanner, Cabinet and Amplifier. Map M1 speed, M2 expression, M3 drive, M4 upper drawbars, M5 click, M6 leakage. Let M1 switch slow/fast without crossing Stop; keep brake and bypass explicit. Store all six assignments in each patch via `tools/patch_codec.py`. Keep velocity off master gain. Start with these listening anchors, then voice variations by ear:

| Patch | Registration | Percussion | Scanner | Cabinet |
|---|---|---|---|---|
| Bare Eight | `008000000` | Off | Off | Direct |
| Jazz Trio | `888000000` | Third, soft, fast | C3 | Slow |
| Gospel Swell | `888800008` | Off | C3 | Slow to fast |
| Rock Chord | `888888888` | Off | Off | Fast, driven |
| Glass Answer | `008400000` | Second, normal, slow | V1 | Stopped |

**Test scenarios:** (1) Save, decode with `host/patch_decode.c`, reload, and compare audio and assignments. (2) Check parameter movement and return to base for all six macros. Listen to M1 with the cabinet engaged, M4 with headroom on upper drawbars, and M5 on fresh strikes. A held note cannot reveal a change to its attack. (3) Reload a percussion patch with 1′ stored at 8, disable percussion and hear the rank return. (4) Check the native tile grid, values, speed switch and labels on device.

**Verification:** Every patch must load independently, match its documented settings and respond to the intended controls. Never substitute SKAN's parameter schema or type ID.

### U5. Prove the packaged build on Tracker+

**Goal:** Establish the safe performance limit. **Requirements:** R1–R5. **Dependencies:** U4.

**Files:** `b3/Makefile`, `b3/release.py`, `b3/tests/arm.py`, `b3/tests/release.py`, `b3/README.md`.

**Approach:** Choose a fixed, unused Tracker type ID after checking loader and installed-engine inventories; automatic numbering can shift other engines. Package only `B3K.psyn` and its own native patch folder. Test the extracted archive. Use `tools/emu/checks/cpu.py` as an instruction-count reference, not a hardware timer.

**Test scenarios:** (1) Reject conflicting IDs, wrong patch types, missing callbacks and unintended archive paths. (2) Replay U2–U4 fixtures on the ARM artifact, including four-note full registration, steals, fast rotation, drive and moving macros. (3) Compare against two simultaneous two-voice B3K parts. (4) On an approved test card, save and reopen a project, cycle patches and run the stress pattern with sample tracks and stock effects.

**Verification:** Record artifact hash, firmware, peak allocation, per-block instruction distribution and hardware CPU peaks. Use CE's developer profiler where available (`third_party/tracker-ce/docs/memory_map.md`). Target under 80% peak total audio CPU and no dropouts over five minutes in the documented test song. If it fails, profile the worst blocks and repeat; do not silently lower polyphony.

## Verification Contract

Add `make -C b3 test`, `make -C b3 audition`, `make -C b3 verify-arm` and `make -C b3 verify-release`. These are proposed targets, not existing commands. Require nonzero fixture counts and a failing negative control for each gate. Run host checks with sanitizers. Keep original and loudness-matched WAVs; never normalize away a gain or clipping defect.

For the listening handoff, record the same short phrase dry, with C3 only, and through the complete cabinet. Include clipped and legato thirds, top-octave playing, a held drawbar sweep and a long speed transition. Compare with a documented real B-3 registration at matched level when available. Label research synthesizer demos as simulations, not original-organ recordings. Without a matched reference, report subjective approval separately from measured behavior.

## Definition of Done

Each unit passes its named checks. The extracted build and patches reproduce the approved sound, two instances stay isolated, and hardware results meet U5. Record any audible compromises, listening decisions and the safe voice count. Remove temporary probes and abandoned DSP paths. Leave other instruments, user patches and firmware untouched. Until device and listening checks are complete, describe the result as a prototype.
