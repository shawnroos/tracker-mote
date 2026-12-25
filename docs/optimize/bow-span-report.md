# BOW: ringing strings and moving cavity taps

The busiest three-voice render fell from **397,155 to 387,460 packed ARM instructions** versus `d838190` (−9,695, 2.44%). That is 32.59% below the archived 574,816. The matched preset rack fell 8,010 instructions (1.00%). These are emulator counts, not Tracker+ timings.

| Local revision | Peak | Saved from previous | Matched preset rack |
|---|---:|---:|---:|
| Start `d838190` | 397,155 | — | 803,296 |
| Ringing string `de5ace0` | 392,471 | 4,684 (1.18%) | 798,620 |
| Cavity `de41665` | 387,460 | 5,011 (1.28%) | 795,286 |

## Retry and changes

The [previous round](bow-plates-report.md) left a rotor check open. It passed twice: 4,096 packed comparisons, 1,517 blocks with actual wraps, and two negative controls. The profiler initially ran out of disk space after the rotor test. The retry passed both, with identical ARM text and all 397,155 instructions accounted for at block 15 (`build/bow-span/retry.log`).

- **Ringing string.** In 256 of 384 peak frames, the selected string was still vibrating. The old loop calculated both driven and undriven updates for two filters. Dispatching once per chunk avoids that work while advancing all four states. Playing string zero reverses the first pair of products in the original packed sum; the new code preserves that rounding. A separate 4,096-case comparison covered each string, partial chunks, either or both state values at zero, nonzero states, frame outputs and eight negative controls (`ringing1.log`).
- **Cavity.** The ARM path reads the two moving delays together and writes both reflections as a pair. It preserves the interpolation order, per-sample feedback and mirrored ring boundary. Unlike the earlier staging trials, it does not move the cavity outside the sample loop. Grouped loads and stores still transfer multiple words. The optional isolated randomized cavity test (`cavity.py`) timed out waiting for a slot, so there is no result for that test. The full packed replays and existing cavity checks passed.

## Matched results

| Workload | Start | Final |
|---|---:|---:|
| Init two voices | 180,606 | 175,500 |
| Init three voices | 269,066 | 262,285 |
| Init three with dispatch | 272,940 | 267,897 |
| Broken Orbit attack | 373,410 | 368,367 |
| Note replacement | 389,976 | 380,273 |
| Release | 360,513 | 350,828 |
| Saved Broken Orbit | 389,433 | 379,748 |
| Size move | 269,062 | 262,725 |
| Rack Init | 725,580 | 720,474 |
| Preset rack with callbacks | 819,345 | 811,335 |
| Three-voice arena, bytes | 138,528 | 139,712 |
| Stress stack, bytes | 616 | 528 |
| Modeled preset rack cache fills | 14,587 | 14,825 |

Both candidates cleared 1% twice against the immediately preceding build and matched a third clean build. All 80 screened presets improved in peak, attack, change and release counts. The highest render moved from block 15 to 13 of Broken Orbit (44.1 kHz, 128 frames, notes 48/55/64, Grip +35 and Wood +40 at block 4, replacement at 8, release at 16). Init reached sleep in 287 blocks at both voice counts; Broken Orbit took 252. The rack uses archived B3K ×3, TINES ×3, BOW ×2. No independent holdout.

Stereo and per-voice samples matched. Five scenes passed with and without memory tracing. Assignment, allocation refusal, metadata, short blocks, sanitizers, four-voice smoke and original 20-patch bank validation passed. See `build/bow-span/trial{1,2}.log` and `pair2/`. The wall budget ended the round after two gains, not a plateau. Next: run the supplemental cavity test and compare matched hardware playback when authorized, particularly given the increase in modeled rack fills.

Local artifact: `build/bow-span/t2/BOW.psyn`, 41,312 bytes. SHA-256 `1264de2d02c34d5a50b878466b7748994a06e9e76d9121c8bdf32726ad1d1082`. No installation or firmware changes.
