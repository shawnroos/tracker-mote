# BOW: block 13 and cavity addressing

**`ec0c8db` reduced the three-voice peak from 472,411 to 467,232 packed ARM instructions.** That saves 5,179 (1.10%) versus `46091c5` and 18.72% versus the archived card build (574,816). The worst block moved from 13 to 15. These are emulator counts, not Tracker+ CPU timings.

| Workload | Before | After |
|---|---:|---:|
| Init, two voices | 208,118 | 204,912 |
| Init, three voices | 310,334 | 305,525 |
| Init, three including dispatch | 314,032 | 309,158 |
| Broken Orbit, Grip/Wood move | 472,411 | 467,232 |
| Broken Orbit, release | 430,049 | 424,878 |
| Saved Broken Orbit, three voices | 463,303 | 458,114 |
| Size move | 310,330 | 305,521 |
| Rack, Init | 753,027 | 749,756 |
| Rack, saved Broken Orbit | 853,172 | 849,662 |
| Three-voice arena, bytes | 136,928 | 136,832 |
| Stress stack watermark, bytes | 728 | 720 |

The archived rack uses B3K/TINES/BOW with 3/3/2 voices, changing only BOW. Including callbacks, its saved-preset peak fell from 869,209 to 865,711. Sampled modeled cache fills fell from 14,365 to 13,919 on the rack, but rose from 6,177 to 6,845 on the solo saved preset. Check both on hardware before assuming cycle savings.

## What the starting peak cost

The debug build reproduced the packed ARM text. The map accounted for all 472,411 instructions at Broken Orbit block 13 and all 310,334 at Init block 77. On Broken Orbit the two cavity reads accounted for about 20,994 instructions, the rest of `Cavity::process` for 13,128 and `Mode::advance` across filters for 50,750. Optimized source attribution is approximate. These totals are not potential savings.

## Trials against `fd05cb4`

The minimum was 4,725 fewer instructions (1%) twice with exact stereo and per-voice samples. Trials 1 and 2 were reverted under the two-miss rule. The user then requested the inlining test.

1. **Group the bridge and cavity state ahead of the histories.** Forecast: 4,000–7,000. The screen matched audio and improved all 80 presets, including attack, change and release. Peak fell to 468,361, saving 4,050 (0.86%), **675 short**. Init fell to 306,276. The result did not qualify for repeat or rack checks.
2. **Combine that layout with paired histories and one wrap copy.** Forecast: 5,000–6,500. The isolated native cavity matched 262,144 frames across four bodies and 512 ring cycles under ASan/UBSan. Breaking the wrap copy changed 259,583 frames. The packed plugin failed Init audio, so there is no usable score.

3. **Keep the paired layout and force `BodyFilter::load` inline.** Forecast: 5,000–6,500. The compiler directive was the only functional source change from trial 2. The resulting build restored exact audio and saved 5,179 instructions against the baseline, within the forecast and 454 above the minimum. This is the measured saving for the combined change, not for inlining alone.

## Why inlining mattered

GCC kept `BodyFilter::load` in the sample loop in trial 1, but emitted a separate call in trial 2 (`0x566a` to `0xc80`). Read-only register traces compared the two packed trials over 1,280 samples per Init voice. The plate output differed at samples 1, 69 and 83 respectively, before either cavity return differed. Left PCM first differed at 203, 95 and 106. The tone coefficient matched throughout. Trial 3 disassembly confirmed that the separate call disappeared. The exact operation that rounded differently in trial 2 remains unidentified. The new worst block has not been profiled for further savings.

## Confirmation

Five baseline runs and three final runs had zero spread. Clean builds from the baseline archive and the final source (archive plus the exact committed patch) reproduced both packed plugins and complete measurement directories byte for byte. All 80 presets improved peak, attack, note change and release with identical stereo and per-voice samples. The three full-tail tests and five matched scenes also agreed with their traced results when cache observation was off. The bank used for selection was also used for reporting; no independent holdout.

The retained build repeated the sanitized wrap test and its negative control. Assignment, constrained allocation, metadata, serialized patches, partial blocks, native tests, packed four-voice smoke, bank WAV and ZIP checks passed. The ZIP includes only the original 20 patches. No installation, hardware timing or card changes.

The requested inlining test completed successfully. Kept: 1. Inconclusive: 1. Measurement errors: 1. Not selected, censored, deferred and timed out: 0 each. Through confirmation: 33m 16s elapsed, 9m 50s waiting. No paid tools, agents or judges ($0); session billing unavailable.

Local evidence: `.context/compound-engineering/ce-optimize/bow-peak/experiment-log.yaml` and `build/bow-peak/` (`map13.log`, `trial1.log`, `trial2.log`, `trial3.log`, `cavity.cpp`, `trace.py`, `restored.log`, `inline2.asm`, `inline3.asm`, `pair3/`). Verified image: `build/bow-peak/t3/BOW.psyn`, 38,400 bytes, SHA-256 `787e0cc59d1e6543d8b8bed28d2b6398e5a857df1926a4979ca11fb8814735b7`.
