# BOW: block 13 and cavity addressing

**No retained change.** The peak stayed at 472,411 packed ARM instructions (0 saved, 0%). The verified `46091c5` engine still uses 17.82% fewer peak instructions than the archived card build. These are emulator counts, not Tracker+ CPU timings.

## What the new peak costs

The debug build reproduced the packed ARM text. The map accounted for all 472,411 instructions at Broken Orbit block 13 and all 310,334 at Init block 77. On Broken Orbit the two cavity reads accounted for about 20,994 instructions, the rest of `Cavity::process` for 13,128 and `Mode::advance` across filters for 50,750. Optimized source attribution is approximate. These totals are not potential savings.

## Trials against `fd05cb4`

The minimum was 4,725 fewer instructions (1%) twice with exact stereo and per-voice samples. Both changes were reverted.

1. **Group the bridge and cavity state ahead of the histories.** Forecast: 4,000–7,000. The screen matched audio and improved all 80 presets, including attack, change and release. Peak fell to 468,361, saving 4,050 (0.86%), **675 short**. Init fell to 306,276. The result did not qualify for repeat or rack checks.
2. **Combine that layout with paired histories and one wrap copy.** Forecast: 5,000–6,500. The isolated native cavity matched 262,144 frames across four bodies and 512 ring cycles under ASan/UBSan. Breaking the wrap copy changed 259,583 frames. The packed plugin failed Init audio, so there is no usable score.

## Where the second trial diverged

GCC kept `BodyFilter::load` in the sample loop in trial 1, but emitted a separate call in trial 2 (`0x566a` to `0xc80`). Read-only register traces compared the two packed trials over 1,280 samples per Init voice. The plate output differed at samples 1, 69 and 83 respectively, before either cavity return differed. Left PCM first differed at 203, 95 and 106. The tone coefficient matched throughout. This narrows the search to the bridge calculation; it does not prove which operation changed. A future test could hold inlining fixed while changing the ring layout. Its benefit is unknown.

## Confirmation

Three baseline runs had zero spread. A fresh build from `fd05cb4` after restoration matched the 38,592-byte plugin and the complete bank and tail measurement directory byte for byte. No regression in the restored build. No independent holdout, hardware measurements or card changes.

Stopped after two consecutive misses. Kept: 0. Inconclusive: 1. Measurement errors: 1. Not selected, censored, deferred and timed out: 0 each. Through confirmation: 17m 15s elapsed, 9m 50s waiting. No paid tools, agents or judges ($0); session billing unavailable.

Local evidence: `.context/compound-engineering/ce-optimize/bow-peak/experiment-log.yaml` and `build/bow-peak/` (`map13.log`, `trial1.log`, `trial2.log`, `cavity.cpp`, `trace.py`, `restored.log`). Verified image: `build/bow-lines/t6/BOW.psyn`, SHA-256 `f898dac18d99ef2c41780299dbc18fbd857659be76edb417d06055f806ab4a64`.
