# BOW: motion processing and the 1% stopping rule

Splitting compression, tape transport and rotor/pump processing into ordered passes over the existing stereo buffer saved **9,624 ARM instructions per peak block (1.86%)**. Broken Orbit remained the most expensive of 80 presets. Its peak fell 11.85% from the archived card build. Relative to the [previous pass](bow-body-report.md), 15 presets improved and 65 were unchanged at peak, attack, chord change and release. Switchback saved the most this pass (15,108). All 80 used less peak work than the archived build.

| Packed ARM peak per 128 frames | Archived card | Start (52f829c) | Final (ee25e32) |
|---|---:|---:|---:|
| Init, three voices | 370,005 | 338,373 | 338,373 |
| Broken Orbit, three voices with Grip and Wood | 574,816 | 516,351 | 506,727 |
| Broken Orbit, release through sleep | 528,466 | 469,498 | 459,874 |
| Saved Broken Orbit, three voices | 559,064 | 504,064 | 494,440 |
| Rack with BOW Init | 791,195 | 769,372 | 769,372 |
| Rack with saved Broken Orbit | 914,062 | 876,206 | 869,790 |

These are aligned rendering and post-processing instruction counts in Unicorn, not hardware timings. Including plugin callbacks, the final stress peak was 507,523 and the Broken Orbit rack peak was 887,285. The rack used the archived B3K and TINES with three slots each and BOW with two, not three triads.

## Decisions

The comparison for each trial was the latest verified engine. Each keep required at least 1% improvement twice and exact audio. There was no absolute target. Stop after two consecutive trials below 1% usable gain, including failures.

1. **Kept.** The motion split previously missed the 2% threshold. The expected saving of 9,000–10,000 on the new engine matched the measured 9,624, both alone and in the final rebuild. Wear can still finish fading to bypass within a chunk. The fixed wow step and ARM fused operations preserve the tested rounding.
2. **Reverted.** Stronger buffer alias annotations increased the maximum from 506,727 to 507,111. Five presets regressed despite exact audio.
3. **Reverted.** Skipping tap validity checks on a full tape ring reached 495,159 but changed stereo and individual voice hashes on Spool, Twin Horn, Liquid Wood, Fault Water, Peg Slip, Warped Hull and Broken Orbit. Eight attack peaks rose. The cause of the audio difference is unproven. The raw reduction is not a usable gain.

The stopping rule fired. The tape mismatch is a potential investigation, not evidence of a further exact saving. Cavity and bridge ideas remain untested in this pass.

## Verification

- Same 44.1 kHz bank screen and five 517-block scenes as the previous pass. Three notes at block 0, Grip and Wood at 4, chord change at 8 and release at 16. The 20-block screen can miss later peaks. Init and Broken Orbit also ran through sleep. No independent holdout: the same bank served for selection and reporting.
- Four baseline and three final measurements, including clean builds from git archives, matched within each version with zero spread. The measured improvement exceeded both that spread and the 1% cutoff. Stereo and per-voice hashes matched across versions. Disabling cache observation reproduced the traced work and stereo for the three full-tail runs and five matched scenes on both builds.
- Passed assignment, allocation failure, metadata and formatter checks, partial blocks, native sanitizer tests, packed ARM smoke, longer macro auditions, bank WAV and patch comparisons, and ZIP integrity. Stress stack fell from 768 to 756 bytes and three-voice arena use from 138,304 to 138,272 bytes. Sampled Broken Orbit rack cache fills fell from 14,728 to 14,566. Hardware timing and dropouts remain untested.
- Three trials: one kept, two failed gates. Not selected: 0. Inconclusive, deferred, censored, errors and timeouts: 0 each. Through clean confirmation: 33m 15s wall time from the first trial, including 10m 40s of slot/load waits. No paid tools, judges or agents ($0); session billing unavailable.

GCC 10.3-2021.10, CE 24e7d401, Unicorn 2.1.4. Local log: `.context/compound-engineering/ce-optimize/bow-next/experiment-log.yaml`. Clean comparison: `build/bow-next/pair.log`. Verified image: `build/bow-next/t1/BOW.psyn`, 39,940 bytes, SHA-256 `a8dfdbaf19aabeb4a1016b33060800b09afed0d4b146633da4c15a214e5b1834`. The adjacent ZIP includes only the original 20 patches. No card changes.
