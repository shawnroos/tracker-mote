# SKAN 0.4.0: grains and shared reverb

## Latest: 439,031 render instructions (−17.64%)

`ff76125` uses a signed startup cursor for the two long reverb delays. The modulated taps now read adjacent samples from a single calculated address when both are valid and contiguous. During startup and at the wrap boundary each tap still checks its own position. Reset invalidates old samples without clearing the buffers.

| Packed ARM peak | Original | Before this pass | Retained |
|---|---:|---:|---:|
| Four voices + shared post | 533,057 | 444,519 | 439,031 |
| Same, including callbacks | 533,057 | 444,519 | 439,783 |
| Eight-voice SKAN + CHIP rack | 676,614 | 590,236 | 584,728 |
| Highest factory preset (Orbit Fifths) | 483,818 | 401,701 | 396,193 |
| Mean of 50 factory peaks | 249,283 | 209,645 | 206,187 |

The peak moved from release block 254 to note replacement at block 64: 394,653 voice + 44,378 post + 752 callback instructions. Block 254 is now just 20 render instructions below it. The rack improvement from the original is 13.58%. The primary replay still ran for 2,358 blocks. These are instruction counts, not live CPU measurements.

- **Trial 10, retained:** 439,031 twice (−1.23% from trial 9). All 55 scenes matched per voice, stereo, duration and callback work. Factory peaks improved for 42 patches, tied for eight, and remain below the original for all 50. Clean rebuild, legacy parity, packed checks and traced replays passed. Dense stack/arena: 392/244,160 bytes. Modeled fills rose slightly from trial 9 to 11,354 dense and 9,212 rack.
- **Trial 11, rejected:** avoiding settled Freeze calculations within the loop gave 435,730 (−0.75%), below the 1% minimum.
- **Trial 12, rejected:** choosing a separate loop for steady live input reached 432,388 twice but raised Beat Slicer's peak from 70,662 to 85,531. At block zero the bypassed post callback saved 11 while the voices cost 14,880 more. The new binary contained a separate BeatSlice sample helper absent from trial 10. The two misses ended this reverb pass; the restored source matches the clean trial 10 build.

**Freeze and reset verified.** The supplemental test compiled with both `SKAN_ROUTED` and `SKAN_DIRECT`, unlike the default host space test. Trials 5, 8, 9 and 10 passed the impulse, shimmer, sustained freeze and thaw checks and matched byte for byte across 3,600 variable-length calls (233,500 stereo frames) under ASan/UBSan. The packed 300-block score switched Freeze on/off at 81/120 and 212/238, took Mix to zero at 137 and 144, restarted at 141 and 145 and changed Shimmer at 182. All four builds matched per voice and in stereo; trial 10 peaked at 433,634.

Local evidence: `build/measure/{room-baseline2,t10,t11-retry,t12}.log`, `room-boundaries.cpp`, `tank-freeze.py`, `t10.asm`. Retained `build/measure/t10/SKAN.psyn` (101,788 bytes): `fa75c9de39df8259a7ba942cabc9b25c0456d2b79357418998917e5faf775ac3`.

## First reverb pass: 444,519 instructions (−16.61%)

Trial 8 (`707fe32`) read delay heads directly: 452,492 twice. Trial 9 (`aa6fbd4`) used a negative startup cursor on each allpass line: 444,519 twice. Combined gain 3.46% over trial 5. Voice work stayed at 393,352, post fell to 51,167. Rack 590,236 (−12.77% from original). Both improved 42 presets and tied eight; all 55 scenes matched audio, duration and callback counts. Clean rebuilds and parity passed. Final packed checks passed; modeled fills 11,210 dense and 9,060 rack. The initial direct freeze/reset attempts timed out before slot acquisition. The follow-up above closed that gap.

Evidence: `build/measure/t8.log`, `t9.log`. Trial 9 `build/measure/t9/SKAN.psyn`: `bc647f0516c9a145fcd63cf7aed577c578420b8bd2c229a524387bd7023e7b7e`.

## Earlier grain work

`72e672d` reduced peak packed ARM work from **533,057 to 471,743 instructions** (−61,314, 11.50%) on a dense four-note cloud with shimmer. SKAN plus four SDK CHIP voices fell from **676,614 to 617,232** (−8.78%). These are emulator measurements, not CPU percentages or live Tracker+ timings.

## Follow-up: interpolation and stereo mixing

**Interpolation result: `558e97c` — 460,427 instructions**, 2.40% below the initial grain pass and 13.63% below the original 533,057. The SKAN + CHIP rack fell to 606,273 (10.40% below the original 676,614). Results below this section describe the earlier pass.

- **Trial 5 — retain.** The hot loop ran 5,614 times at the peak. FPv5 converts the cursor’s unsigned low half directly to a float with 16 fractional bits. This replaces four instructions with two without changing Hermite arithmetic. Both complete dense replays matched at block 254 (393,352 voice + 67,075 post), sleeping after 2,358 blocks. All 50 factory peaks improved over trial 2. Every lane, stereo digest, duration and per-block callback total matched across 55 scenes. Init and dry combined peaks fell to 77,430 and 395,439. Slice stayed at 71,486.
- **Trial 6 — reject.** Tying accumulators to loaded values saved two FP moves but cost pointer copies and adds. Dense rose to 471,743.
- **Trial 7 — reject.** Explicit store writeback reached 455,165 twice with matching audio but raised Round Sub’s peak by 15. Restored trial 5. Two mix misses ended the interpolation pass. The remaining active time could not cover a full reverb trial; reverb remains untested.

Clean SKAN and legacy rebuilds, packed loader, emulator, routing, parity, sample guards and host sanitizer checks passed. Traced work and audio matched untraced replays. Modeled fills fell versus trial 2 to 11,629 dense and 9,299 rack, still above the original. Hardware timing remains unknown. Evidence: `build/measure/{t5,t6,t7,t5-packed}.log` and `t5.asm`. Retained `build/measure/t5/SKAN.psyn` (102,044 bytes): `8945dfadebe855106ed82706d0502d6dae03fcabd3c55f45b0d65f568a6e86af`.

## Target and baseline

Among the available instrument branches, SKAN had a dense granular workload without a dedicated optimization pass. CUTS, STRUNG and BREATH had recent measured rounds. BOW, B3K, TINES and the shared profiler were already owned. This was not a common benchmark of every Tracker instrument.

The starting build from `6b4e29f` reproduced the [verified SKAN image](../../REPORT.md) byte for byte. The primary workload used 44.1 kHz, 128 frames, 120 BPM, four voices, `SKAN_Chord.wav`, the existing routed dense scene (120 Hz, 250 ms, cutoff 2 kHz, jitter 1, two LFOs and two envelopes), Reverb Mix 0.44 and Shimmer 0.32. Play 48/55/60/64 at velocity 100, replace with 50/57/62/65 at block 64, release at 112. Set Position to 0.27 and 0.64 at blocks 32 and 88. Count the whole release, including post-processing until 32 quiet blocks. Both images finished at 2,358 blocks.

The peak occurred at **block 254**, 142 blocks after release. The baseline voice renders used 465,982 instructions and the post callback used 67,075. The disassembly accounted for all 533,057; 415,349 were in mono grain rendering, including envelope work. The existing short voice-only CPU check misses this peak. Every replay sums voices in float32, calls shared post once per part and records separate MIDI, control and idle dispatch counts. The combined metric excludes note-ownership queries.

## Change and decisions

- **Trial 1 — reject.** Testing the two endpoints of the grain span reduced the dense peak to 471,919 twice. Audio matched but Round Sub's peak and four factory attacks increased by 524 instructions. Its first blocks use the fade path.
- **Trial 2 — retain.** In `src/dsp/sample_grain.h`, check both endpoints of a monotone mono read. An interior span can use the same Hermite polynomial with a relative signed 16.16 phase. Even at maximum speed, 128 increments span at most 8,192 source frames. In a fade, only the first frame and final two need clamped neighbours. Keep the original fade, crossing stop, interpolation order and state updates. Stereo and other strides retain the general path. The historical MOTE3 image rebuilt unchanged.
- **Trial 3 — reject.** Skipping envelope wrap checks away from transitions reached 457,108 twice but increased attacks for Pixel Harp, Saw Pluck and Sine Bell by 29, 72 and 160 instructions respectively. Reverted.
- **Trial 4 — reject.** After the wall-time extension, checking four envelope increments at a time reached 454,276 twice (−3.70% from trial 2). All 55 scenes matched in audio and duration. Despite improving 49 factory peaks, this raised Dust Swarm’s peak from 237,894 at block 64 to 237,973 at block 61. Attacks also rose for Broken Radio (+150), Gated Supersaw (+270) and Pluck To Drone (+41). Reverted and verified the source against the clean trial 2 rebuild. Trials 3 and 4 reached the two-consecutive-miss stop.

## Matched results

| Workload | Reference | Retained |
|---|---:|---:|
| Dense, peak including callbacks | 533,057 | 471,743 |
| Dense, first eight blocks, render + post | 267,084 | 241,851 |
| Dense, replacement block with callbacks | 532,207 | 470,375 |
| Dense, release event with callbacks | 453,792 | 402,558 |
| Dense, mean render + post through sleep | 152,685 | 141,329 |
| Dry cloud, four voices with callbacks | 468,622 | 406,790 |
| Init, two voices with callbacks | 90,710 | 79,486 |
| Beat Slicer, four voices with callbacks | 71,486 | 71,486 |
| SKAN ×4 + CHIP ×4, peak with callbacks | 676,614 | 617,232 |
| Factory bank, highest peak (Orbit Fifths) | 483,818 | 427,875 |
| Factory bank, mean of 50 peaks | 249,283 | 226,129 |
| Dense, stack / arena bytes | 392 / 244,032 | 392 / 244,480 |

Reference and retained primary runs each repeated identically. A clean archive rebuild matched the candidate image. The additional traced runs reproduced every work row and every per-voice and stereo digest for the dense and rack scores. The rack and Beat Slicer covered 144 blocks. Init and dry cloud reached sleep in 525 blocks each. The 50-patch comparison used the saved WAVs, four notes, replacement at 32 and lift at 56 over 72 blocks per patch, not complete tails for each preset. All 50 improved in peak, combined, attack, change and release work. Every lane and post-processed stereo hash matched. A separate comparison of the recorded MIDI, parameter and idle callback instruction totals found no difference on any of the 7,296 blocks across 55 scenes. Of those blocks, 175 had nonzero callback work.

The independent legacy parity check matched all 50 patches at 192 stereo blocks each. Packed loader and emulator checks, held mode switching, short and swapped samples, 60 routes, 54 macro targets, sleep, save/reload, notifications and native space tests passed. ASan/UBSan compared 21,168 grain configurations over five calls each, including two-frame inputs, reverse travel, extreme speed, partial blocks, fades and one to three channels. Output and final activity/remaining-sample measurements matched the original. No hardware test or independent performance holdout.

Modeled cache fills **rose** from 11,059 to 11,780 across 13 sampled dense blocks, and 8,916 to 9,400 across 10 sampled rack blocks. These are sparse observations with cold starts, not a cycle model. Compare live playback with identical samples and mix before drawing hardware conclusions.

## Local evidence

GNU Arm 10.3, CE `24e7d401`, profiler snapshot from `ff6f171` read via Git. Local evidence in `build/measure/`: `play.py`, `base.log`, `base.asm`, `t1.log`, `t2-retry.log`, `t2.asm`, `t3.log`, `t4.log` (time guard), `t4-resume.log`, `cache.log`, `packed.log`, `edges.cpp` and the matching JSON results. No firmware, card or release changes. The existing release SHA pin still refers to the original verification baseline, so the new image is for local evaluation only.

- Baseline `build/SKAN.psyn` (101,628 bytes): `3943daad533e08e4f5cea5e3e987993e3583b53a89ef129497242194e444647e`
- Retained `build/measure/t2/SKAN.psyn` (102,076 bytes): `9b9102d91512bd1007f7b16f5cdd9fe2cb2a1e2eed7fdce86d80bddda997e090`
