# B3K: three independent keys in two Tracker CE voices

**Nine notes held in the shared ARM emulator. Not qualified on Tracker+.** Set the host allocations to B3K **2**, TINES **3**, BOW **3**. The plugin defaults did not change. Stock B3K loses one note at this allocation. The new B3K kept all three and reproduced the archived three-voice organ's stereo samples exactly on the tested material. No firmware or card changes.

## Nine-note rack with BOW 8675e8d

With B3K a6d8442 and TINES d3e611d unchanged, I rebuilt BOW from commit 8675e8d, not the other session's working files. The packed image matched SHA-256 `e8615f0137e8f78a2d442034fd8317064b126333805bdaff1be11d5f661afe38`. TINES stays on its bit-identical build. The newer precision variant is not part of these results.

| Peak per 128 frames | Archived BOW | BOW 8675e8d |
|---|---:|---:|
| Default rack, emulated ARM instructions | 868,390 | **856,915** |
| Hot Gospel rack, emulated ARM instructions | 1,042,033 | **1,030,558** |
| Plugin arena, bytes | 413,696 | **375,008** |

Both racks held all nine notes. Each engine matched its original stereo hash and all 192 aligned instruction counts from its reference run. At the chord change (block 64), BOW used 405,270 instructions instead of 416,745. Stack use stayed at 724 bytes. Neither rack allocated or freed memory during playback.

The isolated BOW runs also matched the archived two- and three-voice recordings byte for byte. Ten emulated assignment cases passed. Replaying the previous rack without the override reproduced its report and traces. The new image check rejected the archived BOW when supplied as the replacement.

To reproduce, add `--bow /path/to/BOW.psyn` to the [rack check](../../b3/tests/coexist.py) with `--pinned`, then repeat with `--hot`. Local results: `build/triad/review-fixes/bowrack.log` and `build/triad/review-fixes/bow-8675e8d/`.

**Keep BOW disabled on the card.** These tests do not establish why pattern loading failed on Tracker+, whether it now succeeds, or whether either rack meets the device deadline. The CE pressure-repeat limitation below still applies.

## Review fixes (a6d8442)

The [keyboard](../../b3/keyboard.h) owns up to four keys, including each key's contact state, strike order, modulation and pressure. Changing between two and three host slots changes the MIDI routes, not the chord. The two-slot organ still sums the third key last, before the shared cabinet.

The four [CE allocator regressions](../../b3/tests/routing.cpp) failed on 760dd2e and passed after the fix. Growing from two slots now keeps the third note and the pressure subscription on a surviving note. Shrinking from three keeps the strike order. Changing Pressure In during a chord sets the default for the next key. A new key does not inherit another key's live pressure.

**`make -C b3 check` passed.** The release test now verifies each preset's declared envelope separately from the three tape controls. Undertow still has a 410 ms release. All 26 patch files match the archive byte for byte. The [packed tests](../../b3/tests/packed.py) compare 4,992 bank blocks, 1,248 expression blocks, 512 live-edit blocks and 324 pressure blocks to frozen stereo recordings. A separate packed comparison matched an uninterrupted three-slot performance through growth, shrink and release. Both stress hashes matched. Direct SDK note-offs must release the pitch even when CE would have routed the event to another slot.

| Emulated ARM peak per 128 frames | Before review | After fixes |
|---|---:|---:|
| B3K default, three slots | 350,335 | 350,350 |
| B3K default, two slots | 350,977 | 350,985 |
| B3K Hot Gospel, two slots | 532,799 | 532,807 |
| Default rack, pinned TINES and archived BOW | 868,378 | 868,390 |
| Hot Gospel rack, same peers | 1,042,021 | 1,042,033 |
| Default rack, both peers archived | 871,679 | 871,691 |

The [rack check](../../b3/tests/coexist.py) rejected a binary with the third key muted despite correct note ownership. All three intact racks held nine notes, matched the per-engine stereo references and matched all 192 aligned cost samples against the separate engine traces. The pinned racks used 413,696 of 1,966,080 arena bytes (+23,200), 724 stack bytes and zero real-time allocations. These are instruction counts, not hardware cycles.

Run `PYTHONPATH=b3:tools python b3/tests/coexist.py build/b3/B3K.psyn PEERS.zip OUT` with the archived peer images. Use `--pinned` for an archive containing TINES d3e611d instead, and add `--hot` for Hot Gospel. The separate `build/b3/routing --strict-repeat` test still fails on the [CE cache case](#pressure-follow-up-before-the-second-round). CE cannot deliver a pressure update through a slot it has destroyed, either. Hardware timing and BOW pattern loading remain unverified. Nothing installed.

B3K SHA-256: `bd998216e7a6eaa24fcc74ad8626fa8b141226aaff1d89100efff2448c9cf954`. Local evidence: `build/triad/review-fixes/{red.log,final.log,final/}`. The following sections record earlier builds.

## Second round: contacts and scanner (df02401)

**All 26 B3K presets used fewer peak instructions on this score.** The audio stayed at 44.1 kHz. The shared tests used the same TINES (d3e611d) and archived BOW in both runs. They do not test the other sessions' later changes.

| Peak per 128 frames | Before (b0c7a71) | After | Saved |
|---|---:|---:|---:|
| B3K, three slots, default (selection metric) | 382,455 | 350,335 | 32,120 (8.40%) |
| B3K, two slots, default | 383,093 | 350,977 | 32,116 (8.38%) |
| B3K, two slots, Hot Gospel | 595,418 | 532,799 | 62,619 (10.52%) |
| Nine notes, default | 904,883 | **868,378** | 36,505 (4.03%) |
| Nine notes, Hot Gospel | 1,115,726 | **1,042,021** | 73,705 (6.61%) |
| Nine notes, default with both peers from the archive | 908,078 | 871,679 | 36,399 (4.01%) |

These are emulated ARM instructions for voice renders and shared post-processing, not hardware cycles. The original three-slot card image needed 441,844 instructions on the same default score. Compared with that image the cumulative reduction is 91,509 (20.71%). The original two-slot image could not play this score.

Both B3K two-slot peaks now fall at release (block 128). Both nine-note peaks with the pinned peers fall at the chord change (block 64). The default rack used 346,588 B3K + 105,045 TINES + 416,745 BOW instructions there. Hot Gospel used 520,231 B3K with the same peers. Both racks held all nine notes, matched each engine's reference stereo hash and all 192 cost samples, used 390,496 arena bytes and 724 stack bytes, and made no real-time allocations. The extra space vs b0c7a71 was 64 arena bytes and 8 stack bytes. Even counting B3K MIDI, ownership and activity callbacks, the two-slot default peak fell from 393,125 to 356,620 and Hot Gospel from 603,172 to 534,297.

### Three serial experiments

The [profile](b3k-rate-profile.md) attributed costs on the original **two-slot block 64**. They were rough upper bounds, not forecasts of savings at a different peak. The following contributions come from the **three-slot** score, each against its immediate predecessor.

1. **Keep 659afae.** The contact path cost about 85,417 instructions in the profile. [Spring intervals](../../b3/manual.h) change only at make, break, bounce or lift. Keep the click, level and ringing filters running every sample. Measured 382,455 → 355,450 (−27,005; two baseline runs, one candidate).
2. **Keep df02401.** Scanner voltage conversion cost about 10,113. [Calculate voltages on read](../../b3/line.h) without dropping any of the 18 reactive sections or either circuit during a mode transition. Measured 355,450 → 350,335 (−5,115; one run per side).
3. **Reject the cabinet cache.** It measured 342,325 and matched the default and Hot Gospel recordings. A live-control comparison first differed at block 33 starting in Run. Keep that comparison as a requirement for future changes. No cache or rotor interpolation is in the build.

Two unchanged runs had zero spread. Both improvements cleared the absolute threshold of 0.02 instructions. Rebuilding and measuring the starting revision and winner once each reproduced their binaries, scores and hashes. No independent holdout: the same 192-block performance selected and confirmed the changes. There was no numeric speed target. The shared rack results are separate measurements, one per configuration. Shared post-processing still used 197,404 instructions at the three-slot peak; any further savings are unknown.

### Verification and limits

- The 26 patch files matched the archive byte for byte. All 4,992 bank blocks matched the pre-round stereo hashes, with no preset peak regressions. The separate archived three-slot comparison matched 1,248 blocks. Live control transitions matched 512 blocks against the pre-round build, starting both stopped and running. The first rack check mistakenly used Jazz Trio as the default audio reference. Their costs match but their volume differs. The complete rerun checked each against its own frozen recording.
- Stress audio hashes matched. Four-voice and two-part peaks fell from 767,451 to 672,003 and 1,216,867 to 1,079,526 respectively. Native allocator and sanitizer tests, modulation, 324 packed pressure blocks and 36 interleaved chord changes passed.
- **Two existing failures reproduced.** CE can suppress an identical pressure value after a third key joins (below). The release test still rejects Undertow's declared 410 ms tail. The separate declared-value check passed. This is not a green `make check`. BOW pattern loading and hardware deadlines remain unverified. Nothing installed.
- Second-round B3K SHA-256: `c7f07e9995881323fe7174a0f86386ab84821ac5f63cb513c0dcfc73154088a3`. Local evidence: `build/triad/round2/` contains `final.log`, `confirmation.json`, `bank.json`, `default-rack.json`, `hot-rack.json`, `edges.py`, `gate3.log`, `visibility.log` and `release.log`. Ledger: `.context/compound-engineering/ce-optimize/b3k-triad/round2/experiment-log.yaml`.
- Stopped at three experiments: two kept, one reverted. Not selected, inconclusive, censored, deferred, errors and timeouts: zero each. Experiment loop: 27 min 53 s elapsed, 7 min 3 s active. Including setup, slot waits and confirmation: about 60 min elapsed. No judge, new dependencies or paid services; estimated incremental cost $0, excluding unmetered interactive usage.

## Pressure follow-up (before the second round)

The original benchmark set Pressure In directly. CE's MIDI path missed pressure on the last held key in four of six release orders. On Tracker all events use source 0. CE removes all instances of that source from the slot receiving a note-off. B3K now routes intermediate releases away from the last subscribed slot, reserves it even when another slot renders its sound, and stores pressure on each key. A delivered pressure change reaches all held keys in the same part, not released tails. This follows CE's source-wide dispatch, not independent MIDI pressure channels. The plugin cannot see events CE suppresses on every slot.

**Do not install as a fully equivalent replacement.** A stricter native test found a sequence where the last sentence matters. Hold 48 and 55, send pressure 127, add 64, release 48 and 55, then send 127 to 64. With three voices, 64 has a fresh pressure cache and receives the change. With two, CE invokes the macro setter on the surviving subscriber, but its cached value is already 127. No parameter update reaches B3K. Without that repeat the two recordings match; with it they differ. The fixture models [CE's per-slot threshold](../../b3/tests/part.cpp) from `PatchImpl_perf.cpp:107–145`. See `build/triad/pressure/visibility.{cpp,log}` (strict assertion fails). Giving the third key the current pressure at note-on would change the no-repeat recording. No such change was made.

- [Native CE regression](../../b3/tests/part.cpp): all six release orders, repeated pressure, CC123, re-attack and a silent subscriber. The fixture uses CE's allocator with a test patch that models the bank's pressure mapping and change threshold. The original reproducer now has **0/6 misses**, **0/3 two-key differences**, and 36/36 interleaved chord changes pass. Separate ASan/UBSan checks covered multiple parts, stale offs, re-strike, resize, reset and patch reassignment.
- Packed against the archived three-slot organ: 324 stereo blocks matched with pressure changes, repeats and 410 ms release tails. The 26-patch comparison (1,248 blocks), stress hashes and rack stereo hashes still match. The known Undertow test discrepancy below remains.
- **Pressure-fix baseline** SHA-256 `507faed1a74598568b8596a98980a7b7e33421b3581dc2a787101d3a9c266321`. Three-slot peak 382,455; two-slot triad 383,093; nine notes with stock peers 908,078; with optimized TINES and archived BOW **904,883** at block 64. Arena 390,432 bytes, stack 716 bytes, zero real-time allocations. Stress peaks: 767,451 (4) and 1,216,867 (2 × 2). Instruction counts, not cycles. No hardware run or installation.
- Local evidence: `build/triad/pressure/validation.log`, `three/`, `stock-peers/`, `rack/` and `build/triad/host-followup/probe.log` (before). Figures and hashes below describe the **earlier optimization trials**, not the pressure fix.

For the 26-preset workload and lower-rate analysis see [B3K rate profile](b3k-rate-profile.md).

## What changed

With exactly two host voices, B3K keeps a third key with its own contacts, strike velocity, modulation state and release. MIDI ownership can move when CE reuses a slot. Audio order stays fixed: the plugin adds the third manual and percussion buses after CE sums the first two and before the single cabinet pass. The fourth distinct held note takes the oldest held key when all three are occupied. One, three and four host voices still use one key per voice.

Two-slot parts now sustain an overlapping third note instead of stealing on the third attack. Patterns that relied on two-note stealing need explicit note-offs. Independent notes do not create a third host automation lane. Check live pressure after partial releases on hardware.

## First round: packed ARM measurements (44fe7fd)

Peak plugin render plus post instructions per 128 frames. Mono/stereo host mixing, MIDI dispatch, activity queries, host effects, UI and interrupts are outside this metric. Each row is a measured maximum of aligned blocks, not a sum of separate peaks.

| Workload | Held at once | Peak | Block |
|---|---:|---:|---:|
| Original B3K, three host slots | 3 | 441,844 | 64 |
| Final B3K, three host slots (scored) | 3 | 382,458 | 64 |
| Final B3K, two slots (in rack) | 3 | 383,096 | 64 |
| Original rack, 2+3+3, asked for nine | 8 | 907,360 | 0 |
| Final B3K, original TINES and BOW | 9 | 908,081 | 0 |
| Final B3K, optimized TINES, original BOW | 9 | 904,886 | 64 |

B3K's scored peak fell **59,386 instructions (13.44%)**. The real two-slot path costs 638 more than the scored three-slot render at block 64. In the last row, B3K contributed 383,096, TINES 105,045 and BOW 416,745. The rack used 389,504 of 1,966,080 emulator arena bytes, with a 716-byte measured stack watermark and zero real-time allocations. The original rack played one fewer note, so it is not a like-for-like speed comparison. There was no numerical speed target.

### Experiments and confirmation

- **e4df134, standalone vs a208e6f** (386891e engine plus test fixtures): expected 45,000–60,000 fewer instructions; observed 441,844 → 384,890 (−56,954). The scanner now uses a static tap table. GCC 10.3 previously copied 108 bytes per sample. This comparison includes the new key routing. Two reference samples, one candidate.
- **44fe7fd, standalone vs e4df134**: expected 2,300–2,500 fewer; observed 384,890 → 382,458 (−2,432). The scanner's fixed capacitor history gain is calculated at compile time. One sample per side.
- **Integrated, original vs 44fe7fd**: the original rebuilt byte-identically to the archived image. One measured run per side confirmed the overall result. Both individual gains and the total cleared the 0.02-instruction absolute threshold and the zero-instruction spread from two unchanged baseline runs. No independent holdout or per-case regression set: the same fixed performance selected and confirmed the changes.
- Unrolling the scanner solve and specializing the contact loops each failed the exact stereo assertion before scoring. Neither change is present.

At the final isolated peak, voices cost 179,986 and shared post-processing 202,472 instructions. Further DSP changes should be guided by device timing, especially for busy patches. The four-voice stress peak fell from the documented 826,925 to 767,439. **Two two-slot B3K parts increased from 1,093,796 to 1,216,795** under the replacement/tape stress sequence; overlaps can now sound six keys instead of four. The stress checks passed, but their per-lane ownership assertions alone cannot prove how many keys remain in the entire part.

### First-round sound and routing checks

- Default patches, 44.1 kHz, 120 BPM, 192 × 128 frames. MIDI 48/55/64 at velocity 100, all off then 50/57/65 at block 64, all off at 128. Six pitches verified in isolation. Stock B3K in the rack held 55/64 and then 57/65. The final rack held both complete chords. All three instruments' individual stereo hashes matched their full three-note references. The test did not measure clipping at the device's master output.
- CE InstrumentImpl native allocator with a fixture patch and ASan/UBSan: unequal velocities, six release orders, All Notes Off, reset and idle. Packed tests covered re-strike, fourth-key steal, stale note-off, sleep, part isolation and eight modulation routes.
- All 26 patch files matched the original build byte for byte. Two-slot vs archived three-slot B3K matched across 1,248 additional stereo blocks with unequal velocities, macro moves, pressure input and varied release order.
- **The release test failed** on both first-round builds. [release.py:135](../../b3/tests/release.py#L135) requires zero Bloom and Release on every non-tape patch, but [Undertow](../../b3/presets.py#L87) declares 410 ms Release. A separate check using the declared values passed the bank, nanopb, macro, reload and legacy checks. At that point the tracked assertion and patch data had not changed, and `make check` was not green.

### First-round evidence and next check

- [Triad fixture](../../b3/tests/triad.py) and [shared rack with stock peers](../../b3/tests/coexist.py). Use `--stock` only with the original B3K negative control. The second rack test used the same fixture with the expected TINES hash pinned to d3e611d, comparing all 192 TINES and BOW blocks to their separate traces.
- Local evidence under `build/triad/`: `confirmed.json`, `confirm-4/trial-rack/`, `run-4/validation.log`, `run-4/release.log`, `original-release.log`, `host.cpp`, `compat.py` and `integration.py`. Original traces remain at the top level; final B3K trace is `run-4/triad/candidate/blocks.json`.
- B3K SHA-256: original `ab01d09e69fc7e68ecc1f870dfd39135b658f1f9fe5312b97c9b0a8aa49f17a9`; final `833a1cb4baa482cd070a1086260c34b14d4e6d3bb403936f770311a59087c6bc`.
- Rack peers: TINES `1fb941b3042cd872a1d9cc22cbb140960a2618cb9c9ffb19b44d57d53d1fafa6`; BOW `919c81316261cafce605b9164671d87a2d86c38b57ac67af6244da091a18ee4f`.
- Four-experiment cap reached: 2 kept, 2 measurement errors (audio mismatch), 0 not selected, reverted after scoring, inconclusive, censored, deferred or timed out. Loop: 1 h 15 min 33 s elapsed, 17 min 53 s active excluding recorded slot waits. No paid dispatches or judges; estimated incremental spend $0, excluding unmetered interactive usage. Local ledger: `.context/compound-engineering/ce-optimize/b3k-triad/experiment-log.yaml`.

**Keep BOW disabled pending a separate loading diagnosis.** The reported failure to load a pattern is not yet localized. The emulator did not exercise project loading or the device UI. Once loading is safe to test, check real-time playback through chord changes, tails, live controls and the full mix. CE's shared 2,100 µs guard can skip 32 updates. Instruction counts are not cycles or evidence that the hardware meets that deadline.
