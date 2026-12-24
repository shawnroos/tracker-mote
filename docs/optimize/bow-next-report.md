# BOW: motion, tape and bridge processing

The highest peak across 80 presets fell from **516,351 to 490,344 ARM instructions per 128 frames**. That saves 26,007 (5.04%) from the [previous pass](bow-body-report.md) and 84,472 (14.70%) from the archived card build. Broken Orbit remained the most expensive preset. Every preset improved at peak, attack, chord change and release. All tested stereo and individual voice samples matched.

| Peak work | Archived card | Start (52f829c) | Motion (ee25e32) | Tape (9fdb099) | Bridge (ea165ca) |
|---|---:|---:|---:|---:|---:|
| Init, two voices | 246,681 | 225,593 | 225,593 | 225,583 | 218,575 |
| Init, three voices | 370,005 | 338,373 | 338,373 | 338,358 | 327,846 |
| Broken Orbit, three voices, Grip and Wood | 574,816 | 516,351 | 506,727 | 501,240 | 490,344 |
| Same, release through sleep | 528,466 | 469,498 | 459,874 | 454,387 | 442,723 |
| Saved Broken Orbit, three voices | 559,064 | 504,064 | 494,440 | 488,953 | 478,057 |
| Rack with BOW Init | 791,195 | 769,372 | 769,372 | 769,362 | 762,535 |
| Rack with saved Broken Orbit | 914,062 | 876,206 | 869,790 | 867,095 | 860,031 |

These are aligned render and post-processing instruction counts in Unicorn, not Tracker+ CPU timings. Including plugin callbacks, the final stress peak was 491,140 and the Broken Orbit rack peak was 877,999. The archived B3K and TINES used three slots each and BOW two. This is not a nine-note test.

## Decisions

Each keep required at least 1% improvement twice over the latest verified engine and exact audio. No absolute target. Two consecutive trials below 1% usable gain stop the loop, including failures.

1. **Kept.** Separate compression, tape and rotor/pump passes saved 9,624 (1.86%), within the 9,000–10,000 estimate. The code reuses the existing stereo buffers and preserves mid-chunk bypass. Fifteen peaks improved, 65 were unchanged.
2. **Reverted.** Stronger buffer alias annotations raised the maximum by 384 instructions. Five presets regressed despite exact audio.
3. **Reverted.** Specializing the full tape ring reached 495,159 but changed stereo and voice hashes on Spool, Twin Horn, Liquid Wood, Fault Water, Peg Slip, Warped Hull and Broken Orbit. Eight attack peaks rose. The loop stopped here and resumed on request.
4. **Inconclusive.** Preserving the original ARM interpolation order and clearing the ring on first use restored exact output. The 5,016 saving (0.990%) missed the cutoff by 52. Reverted.
5. **Kept.** Combining that tape change with moving scalar motion state ahead of the 1 KiB ring saved 5,487 (1.08%) against trial 1, below the 6,000–9,000 estimate. The scalar fields now fit ARM floating-point load/store offsets. No ring clear for unused tape.
6. **Measurement error.** Preventing unrolling of the four same-drive bridge modes changed Init audio. Reverted before scoring.
7. **Kept.** Keeping just the last three modes in a loop and preserving the packed accumulation order saved 10,896 (2.17%) against trial 5, above the 5,000–9,000 estimate. All six coupled modes still feed the string on every sample.

### Why the tape samples changed

The retained and rejected engines read identical taps and fractions throughout the first warm block on Broken Orbit and Spool. GCC changed the order of the fused operations in the cubic interpolator. The coefficients differed at frame 0. The first interpolated outputs differed by one float step at frames 3 and 5 respectively (zero-based). Replaying both arithmetic orders reproduced every observed interpolator output across 512 channel samples. Explicit ARM fused operations now preserve the original rounding. See local `build/bow-next/tape-probe.py` and `tape-probe.log`.

The bridge had a similar ordering constraint. The unrolled build combined plate 2 with the top, accumulated plates 3–5 and added the port last. The first compact loop mixed the port first. Trial 7 restored the original sum order without delaying feedback.

## Verification and limits

- Same 44.1 kHz screen and five 517-block scenes as the previous pass. Three notes at block 0, Grip and Wood at 4, chord change at 8 and release at 16. The 20-block screen can miss later peaks. Init and Broken Orbit also ran through sleep. Selection and reporting used the same bank, with no independent holdout.
- Five baseline and three final measurements, including clean builds from git archives, matched within each version with zero spread. The measured gain exceeded the spread and the 1% threshold. Disabling cache observation reproduced the traced work and stereo for the three full-tail runs and five scenes on both builds.
- In a separate packed test, Wear switched on, off and back on during a sustained note with Rotor active. Both lanes matched for 260 blocks including release. Omitting re-entry changed both lanes, confirming the test exercised the transition.
- Passed assignment, allocation failure, metadata and formatter checks, partial blocks, native sanitizer tests, packed ARM smoke, longer macro auditions, bank WAV and patch comparisons, and ZIP integrity. Stress stack fell from 768 to 644 bytes and three-voice arena use from 138,304 to 137,280 bytes. Sampled Broken Orbit rack cache fills fell from 14,728 to 13,641. No hardware timing or dropout claim.
- Seven trials: three kept, two failed gates, one inconclusive, one measurement error. Not selected: 0. Deferred, censored and timed out: 0 each. Through final confirmation: 65m 56s elapsed, including 11m 40s waiting for slots and load. The remaining active budget could not cover another verified keep. No paid tools, agents or judges ($0); session billing unavailable. Cavity delay work remains untested. Its earlier cost estimate predates the bridge change.

GCC 10.3-2021.10, CE 24e7d401, Unicorn 2.1.4. Local log: `.context/compound-engineering/ce-optimize/bow-next/experiment-log.yaml`. Clean comparison: `build/bow-next/pair7.log`. Verified image: `build/bow-next/t7/BOW.psyn`, 38,956 bytes, SHA-256 `b824704cf3d58556fb6853c64836da85253fe933dfe60daff9e09a34368d33bd`. The adjacent ZIP includes only the original 20 patches. No card changes.
