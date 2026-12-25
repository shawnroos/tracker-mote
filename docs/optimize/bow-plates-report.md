# BOW: six bridge modes and bounded rotor phases

The peak fell from **416,700 to 397,155 packed ARM instructions** (−19,545, 4.69%) compared with `02203f7`, or 30.91% below the archived 574,816. The matched preset rack fell 1.60%. These are emulator counts, not Tracker+ timings. The wall budget ended the round with three gains, not a plateau.

| Retained change | Peak | Saved vs previous | Preset rack |
|---|---:|---:|---:|
| Start `02203f7` | 416,700 | — | 816,360 |
| `5d0b3fa` Keep the last three plates in registers | 407,166 | 9,534 (2.29%) | 809,970 |
| `aa39545` Extend to port, top and first plate | 401,403 | 5,763 (1.42%) | 806,128 |
| `9228285` Skip wrap checks inside safe spans | 397,155 | 4,248 (1.06%) | 803,296 |

Each candidate beat the previous best by at least 1% twice. A clean rebuild reproduced each image and measurements. The first two improved all 80 screened peaks, attacks, note changes and releases. The last improved four and tied 76 in each category. No independent holdout.

## What changed

- `bow/instrument.h`: The last three modes formerly used 24 instructions per iteration, including moves, pointer updates and a branch. Each now takes 14. The full ARM kernel keeps the packed port and top subtraction order, processes all six resonances and writes back all twelve state values. The floating-point reference matched 2,048 randomized packed cases at two alignments, including state, guards, top, port and both sums before the final port mix (`build/bow-plates/state.py`, `state.log`).
- `bow/motion.h`: The rotor still advances both phases and the beat every sample. For at most 32 frames with speed ≤1.01 and beat step ≤0.0016, the largest phase advance is below 0.011 and beat advance below 0.052. The fast path requires at least 0.02 and 0.06 headroom respectively. Near a wrap it uses the original checks. The required replay, release and timing tests passed. An additional randomized packed comparison (`rotor.py`) timed out in the slot queue twice without acquisition. **No result** for that check.

## Matched measurements

| Workload | Start | Final |
|---|---:|---:|
| Init, two voices | 190,748 | 180,606 |
| Init, three voices | 284,292 | 269,066 |
| Init, three including dispatch | 288,129 | 272,940 |
| Broken Orbit attack | 392,988 | 373,410 |
| Note replacement | 409,554 | 389,976 |
| Release | 379,435 | 360,513 |
| Saved Broken Orbit | 407,158 | 389,433 |
| Size move | 284,288 | 269,062 |
| Rack Init | 735,722 | 725,580 |
| Preset rack including callbacks | 832,409 | 819,345 |
| Three-voice arena, bytes | 137,920 | 138,528 |
| Stress stack, bytes | 608 | 616 |

44.1 kHz, 128 frames, notes 48/55/64. Grip +35 and Wood +40 at block 4, replace at 8, release at 16. Broken Orbit still peaked at block 15. The 20-block screen used the same 80 patches. Both Init voice counts reached sleep in 287 blocks and Broken Orbit in 252. The rack uses archived B3K ×3, TINES ×3 and BOW ×2, not three triads.

The pinned stereo and individual voice checks, five scenes with and without memory tracing, ten assignment resets, allocation refusal, metadata, short blocks, sanitizer tests, four-voice smoke and original 20-patch bank checks passed. See `build/bow-plates/trial{1,2,3}.log`, `pair3/` and `t3/`. The t2 diagnostic profile reconciled all 401,403 instructions at the peak.

## Hardware decision

Grouping six loads and two stores into two instructions saves six counts per mode without reducing the eight words transferred. Across 6 × 384 mode updates that accounts for 13,824 gross counts, against a net bridge gain of 15,297. The rotor path also increased modeled preset-rack cache fills from 14,056 to 14,587 (round start: 14,092). Compare `t2` and `t3` on matched Tracker+ playback before choosing by hardware cost. Run the outstanding randomized rotor check first.

Local `build/bow-plates/t3/BOW.psyn`: 40,100 bytes, SHA-256 `80051408b006f72f2f6e053e7e6e672c47ac821acb56bf39c6de979697e9695d`. No installation or firmware changes.
