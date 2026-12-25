# BOW: output staging, chorus and tape cursor

`0c971e4` reduced the worst screened three-voice block from **450,390 to 428,274 packed ARM instructions** versus `d168571`. That saves 22,116 (4.91%) this round and 146,542 (25.49%) versus the archived card plugin. Broken Orbit still peaks at block 15. The final build improved all 80 preset peaks, attacks, note changes and releases against the start of the round, with bit-identical stereo and individual voice samples on the tested workloads.

These are instruction counts, not CPU or playback measurements. The shared rack saved 1.78% this round. Sampled rack cache fills rose and the three-voice arena grew by 480 bytes. Compare live playback on Tracker+ before inferring hardware headroom.

| Workload | Archived | Start | Output | Insert | Final |
|---|---:|---:|---:|---:|---:|
| Init, two voices | 246,681 | 204,912 | 197,760 | 197,760 | 197,760 |
| Init, three voices | 370,005 | 305,525 | 294,797 | 294,797 | 294,797 |
| Init, three including dispatch | 376,961 | 309,158 | 298,156 | 298,156 | 298,150 |
| Broken Orbit, Grip/Wood move | 574,816 | 450,390 | 438,474 | 433,530 | 428,274 |
| Broken Orbit, release | 528,466 | 408,036 | 399,241 | 394,297 | 389,041 |
| Saved Broken Orbit, three voices | 559,064 | 441,272 | 429,356 | 424,028 | 418,772 |
| Size move | 372,345 | 305,521 | 294,793 | 294,793 | 294,793 |
| Rack, Init | 791,195 | 749,756 | 742,413 | 742,413 | 742,413 |
| Rack, saved Broken Orbit | 914,062 | 838,434 | 830,538 | 826,986 | 823,482 |
| Three-voice arena, bytes | 138,400 | 137,728 | 137,856 | 138,176 | 138,208 |
| Stress stack watermark, bytes | 856 | 720 | 720 | 720 | 720 |

The matched rack holds archived B3K and TINES at three voices each and uses two BOW voices. It does not test three simultaneous triads. Its saved-preset peak including callbacks fell from 854,483 to 839,531. Sampled modeled cache fills went from 14,362 to 14,386 to 14,580 to 14,645. Solo saved-preset fills went from 6,911 to 6,926. Cumulative reductions: Init three voices 20.33%, rack saved preset 9.91%.

## What changed

The starting profile used byte-identical debug and packed ARM text. It reconciled 305,525 instructions on Init block 77 and 450,390 on Broken Orbit block 15. The sample loop recalculated the tone coefficient and formed three staging addresses per frame. The chorus-free insert still reset history age and bass per sample. Source-line attribution is approximate under optimization.

1. **Output staging, reverted.** Forecast 5,000–7,000. Advancing one frame pointer and deferring the fade calculation failed the packed Init audio check. No score. The first 1,280 samples per lane matched. Extending the trace through the note change exposed a rounding difference in the bow attack, not the fade.
2. **Ordered output staging, `2fdb855`.** Forecast 5,000–7,000. Saved 11,916 (2.65%), above forecast. All 80 improved. Compute tone rate at setup, stage tail in the frame slot later used for radiation and keep the sleep test per sample. Within a chunk tail can only fall. When the last value is at least .001 every fade clamps to one; otherwise use the original per-frame formula. No shortening or extra samples.
3. **Chorus-free insert, `f99f041`.** Forecast 4,600–6,100. Saved 4,944 (1.13%). At exactly zero chorus depth, the insert does not read fade values. Tape, width, tremolo and the history reset remain active as before. All 80 peaks, changes and releases improved. Attacks improved on 24, with 56 unchanged.
4. **Local tape cursor, reverted.** Forecast 3,800–5,300. Saved 3,024 (0.70%), 1,312 short of the minimum. Seven peaks improved and 73 stayed flat. Audio matched. The loop still selected the fourth interpolation address every sample.
5. **Bounded tape cursor, `0c971e4`.** Forecast 4,400–5,000. Saved 5,256 (1.21%) versus trial 3. Seven peaks improved, 73 stayed flat. For active Wear with starting lag ≥1.5 samples and at most 32 frames, lag can fall by at most about 0.48 samples. The fourth tap is always available. At shorter lags, on longer blocks or while fading to bypass, keep the guarded read and per-frame activity check.

### Why the first attempt failed

On lane 1 at block 64 frame 0, the attack multiplier changed from `0x3f908722` to `0x3f908723`. Seating and pickup first differed at frame 1, left PCM at 19 and plate output at 112. The tone coefficient matched throughout the 192-block Init trace. GCC 10.3 had replaced the separately rounded `6 * seat` then `48 * result` with `288 * seat`. The retained change preserves that first rounding and the original order of the damping FMA. The trace used diagnostic hooks only, never for qualification.

## Verification and stopping point

Each kept change cleared 1% twice versus the preceding verified build. Six baseline measurements and three final measurements had zero spread. Clean source archives plus the exact candidate diffs reproduced the packed binaries and all bank and full-tail measurement files. Replays without cache tracing matched work and stereo for three full tails and five matched scenes. The 20-block bank screen can miss later modulation peaks. Only Init and the fixed stress preset ran to sleep in the main benchmark. No independent holdout.

The tape comparison passed 262,144 scalar stereo frames, 2,016 wraps, 95,887 sub-sample lags and 36 resets under ASan/UBSan. Another 4,608 blocks covered eight initial lags and lengths 1, 7, 31, 32, 33 and 128. Packed Chorus and Wear transition tests each used two lanes for 580 blocks. Omitting re-entry in each negative control changed both lanes. The final Wear test compared directly to the round's starting plugin.

Assignment, low-memory refusal, metadata, patch compatibility, variable-length blocks, native tests, four-voice ARM smoke, bank WAV and ZIP checks passed. The ZIP has only the original 20 patches. No card writes, device tests or installation.

Through final confirmation: 81m 21s elapsed, including 25m waiting for load or the machine slot. Active time was 56m 21s of the hour. Three kept, one inconclusive, one measurement error. No censored, timed-out, deferred or unselected trials. One serial worker, no paid tools or judges ($0); session billing unavailable. The last change passed. There was insufficient active time to confirm another trial, not a performance plateau. Re-map block 15 before the next change.

Local evidence: `.context/compound-engineering/ce-optimize/bow-flow/experiment-log.yaml` and `build/bow-flow/` (`map15.log`, `trial1.log` through `trial5.log`, `trace.py`, `long.py`, `seat.py`, `insert.py`, `wear.py`, `taps5.cpp`, `pair2/`, `pair3/`, `pair5/`). Verified image: `build/bow-flow/t5/BOW.psyn`, 39,796 bytes, SHA-256 `89a6a19e342df2c29e46d0fc0ed11f6772bb74051088aef39777de457666e038`.
