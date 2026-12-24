# BOW: peak work across 80 presets

The highest three-voice peak fell from **574,816 to 543,208 instructions per 128 frames** (31,608 fewer, **5.50%**). Broken Orbit was the most expensive preset on both builds. In the short screen, every preset used fewer instructions at its peak, attack, chord change and release. Every recorded voice and stereo mix matched bit for bit.

These are packed ARM instruction counts from Unicorn 2.1.4, not CPU percentages or timing on a Tracker+. The last verified card build was `342c1039`. No card files changed in this run.

## What changed

The string, bridge and resonators still advance in the same order. Each voice already stages up to 32 output frames. Instead of repeatedly writing intermediate stereo samples back to the output buffers, the engine now runs the insert and motion stages in separate passes over the filled portion. It still records the pre-insert sample for transitions. Neither pass feeds the physical model.

| Trial | Three-voice peak | Decision |
|---|---:|---|
| 1. Stage motion, `5453e69` | 555,736 | Kept. Saved 19,080 (3.32%) vs. `81a022a`, within the forecast of 11,520–23,040. |
| 2. Stage insert | 544,324 | Rejected. Pulse Cello and Mains Hum changed. |
| 3. Stage insert with ordered tremolo, `3617542` | 543,208 | Kept. Saved 12,528 (2.25%) vs. trial 1, within the revised forecast of 11,000–13,000. |
| 4. Split motion into three more passes | 533,584 | Not selected. Exact in the screen but only 1.77% better than trial 3. No confirmation or rack test. |

Each trial ran against the last retained build. The keep rule required **more than 2%** incremental improvement twice, exact audio and no Init or rack peak regression. The generic comparison script's absolute threshold alone would have accepted trial 4. The stricter percentage rule governs. No absolute performance target was specified.

Trial 2 passed a six-preset spot check. Both failures in the full bank used tremolo. With GCC 10.3 fast math, moving the controls out of the loop changed where the compiler multiplied by 0.46. Trial 3 explicitly rounds the scaled depth before the fused gain calculation and keeps the packed phase advance fused. Future output changes should include both tremolo presets, not just the heaviest patch.

## Original versus final

| Workload | Original | Final |
|---|---:|---:|
| Init, two voices | 246,681 | 243,577 |
| Init, three voices | 370,005 | 365,349 |
| Broken Orbit, three voices with macro changes | 574,816 | 543,208 |
| Same, including control and MIDI dispatch | 575,612 | 544,004 |
| Same, release peak through sleep | 528,466 | 496,858 |
| Three BOW voices, saved Broken Orbit, no edits | 559,064 | 530,912 |
| Rack, BOW Init | 791,195 | 788,091 |
| Rack, BOW Broken Orbit | 914,062 | 895,294 |

Counts are voice plus post work in the same block unless otherwise noted. The rack used the archived card B3K (`ab01d09e`) and TINES (`eb05baa4`) at three voices each and BOW at two. This used all eight slots. It did **not** test three simultaneous triads. Rack peaks including other callbacks fell from 808,921 to 805,817 and 931,067 to 912,659 respectively.

Three-voice arena use fell from 138,400 to 138,368 bytes. The measured audio stack watermark went from 856 to 816 bytes on Init and **856 to 896 bytes on Broken Orbit**. Rack stack remained 3,256 bytes. Modeled cache fills varied: across the sampled rack windows, combined instruction and data fills rose from 13,282 to 13,376 on Init and fell from 14,626 to 14,569 on Broken Orbit. These simulations do not establish hardware headroom.

## Evidence and limits

- Screen: 44.1 kHz, MIDI velocity 100, notes 48/55/64, Grip +35 and Wood +40 at block 4, replace with 50/57/65 at block 8, release at block 16. All 80 archived patch hashes matched the Dec 23 card inventory. Each screen lasted 20 blocks; slow modulation could peak later. Init and Broken Orbit also ran through sleep. The rack score used the saved sounds at 120 BPM with four rows per chord and four rows of release, without the macro move.
- Both retained builds passed two identical full runs. Clean rebuilds of the original and final commits reproduced the respective packed files and all six measurement files. The original-to-final comparison has three matching runs on each side, zero baseline spread and a measured gain above the threshold. No independent holdout: selection and reporting used the same bank.
- Passed all five pinned solo/rack scenes with exact per-part stereo hashes, including a live Size move. Also passed native ASan/UBSan, variable-length block comparisons, constrained allocation and selection, packed ARM smoke and assignment, metadata and formatter checks, 20 longer macro auditions, bank WAV and patch byte comparisons, ZIP integrity and embedded plugin identity.
- Next check: time matched playback on the device. Compare three runs per scene, with the same firmware and readout window. Check dropouts and whole-audio max/average before Stop. A new cost breakdown would be needed before predicting further savings.

## Build and run record

GCC 10.3-2021.10, CE `24e7d401`. Original `81a022a`, 40,084 bytes, SHA-256 `342c1039e5fc0258cf4d39124c91fbbce54ebad21c60c2f8d6723f024bac575b`. Final `3617542`, 40,044 bytes, SHA-256 `ac9ccd9a54eb402a9adfc13c5d112683552969cb4448f762d11c75990843f12d`. Same BOW ID 713, stereo, default two and maximum four voices.

Stopped at four trials: two kept, one failed audio equivalence, one not selected. No inconclusive, censored, deferred, errored or timed-out trials. About 52 minutes through confirmation, including about 21 minutes in the shared queue and load waits. No paid tools, workers or judges ($0 in dispatched costs); session billing unavailable.

Local evidence: `.context/compound-engineering/ce-optimize/bow-live/experiment-log.yaml`, `build/bow-live/pair/`, `build/bow-live/t3/verify.log`, and `build/bow-live/t3/rack/`. The verified plugin is `build/bow-live/t3/BOW.psyn`. The adjacent performance ZIP contains the original 20 patches, not the separate 60-preset expansion.
