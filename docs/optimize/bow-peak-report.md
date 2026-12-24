# BOW: cavity, tape and rotor

`fd6d3ca` reduced the worst three-voice block from **472,411 to 450,390 packed ARM instructions** versus `fd05cb4`. That saves 22,021 (4.66%) for the round and 21.65% versus the archived card build (574,816). The tape and rotor changes alone saved 16,842 (3.60%) versus the previously verified cavity build. These are emulator counts, not Tracker+ CPU or cycle measurements.

| Workload | Start | Cavity | Tape | Rotor (final) |
|---|---:|---:|---:|---:|
| Init, two voices | 208,118 | 204,912 | 204,912 | 204,912 |
| Init, three voices | 310,334 | 305,525 | 305,525 | 305,525 |
| Init, three including dispatch | 314,032 | 309,158 | 309,158 | 309,158 |
| Broken Orbit, Grip/Wood move | 472,411 | 467,232 | 456,246 | 450,390 |
| Broken Orbit, release | 430,049 | 424,878 | 413,892 | 408,036 |
| Saved Broken Orbit, three voices | 463,303 | 458,114 | 447,128 | 441,272 |
| Size move | 310,330 | 305,521 | 305,521 | 305,521 |
| Rack, Init | 753,027 | 749,756 | 749,756 | 749,756 |
| Rack, saved Broken Orbit | 853,172 | 849,662 | 842,338 | 838,434 |
| Three-voice arena, bytes | 136,928 | 136,832 | 137,504 | 137,728 |
| Stress stack watermark, bytes | 728 | 720 | 720 | 720 |

The rack uses archived B3K/TINES/BOW with 3/3/2 voices, changing only BOW. Including callbacks, its saved-preset peak fell from 869,209 to 854,483. Sampled modeled cache fills on that scene went from 14,365 to 13,919 to 14,164 to 14,362. Solo saved-preset fills rose from 6,177 to 6,911. The final three-voice arena costs 800 more bytes than at the start. Check live timing before assuming extra playback headroom.

## Cavity: block 13

The debug build reproduced the packed ARM text. The map accounted for all 472,411 instructions at Broken Orbit block 13 and all 310,334 at Init block 77. The two cavity reads accounted for about 20,994 instructions and the rest of `Cavity::process` for 13,128. Optimized source attribution is approximate, not a savings estimate.

1. **Group bridge and cavity state ahead of the histories.** Forecast: 4,000–7,000. Peak fell to 468,361, saving 4,050 (0.86%), 675 short of the 1% minimum. Audio matched and all 80 presets improved. Reverted.
2. **Pair the histories and mirror the ring boundary.** Forecast: 5,000–6,500. The isolated native cavity matched 262,144 frames across four bodies and 512 ring cycles under ASan/UBSan. Breaking the wrap copy changed 259,583 frames. The packed plugin failed Init audio. No score. Reverted at the two-miss stop.
3. **Keep the paired layout and force `BodyFilter::load` inline (`ec0c8db`).** On request, tested the same layout with just the compiler directive added. Forecast: 5,000–6,500. Exact audio returned and peak fell to 467,232, saving 5,179 (1.10%) against the starting build. This measures the combined change, not inlining alone. All 80 presets improved.

Trial 2 emitted a separate call (`0x566a` to `0xc80`). Read-only register traces compared trials 1 and 2 over 1,280 samples per Init voice. Plate output differed at samples 1, 69 and 83 respectively, before either cavity return differed. Left PCM first differed at 203, 95 and 106. Trial 3 disassembly confirmed the call disappeared. The exact operation that rounded differently in trial 2 remains unidentified.

## Tape and rotor: block 15

After trial 3 the peak moved to block 15. The new map reconciled all 467,232 instructions there and 305,525 at Init block 77. It attributed 10,752 instructions to forming and reading the four stereo taps and 22,404 to `Motion::finish`.

4. **Share a wrapped window for four taps.** Forecast: 4,800–6,500. Mirroring the first three frames after the ring and priming once per chunk saved 4,002 (0.86%), 671 short. Seven presets improved, eight rose by up to 168 instructions, and 65 were unchanged. Reverted.
5. **Separate steady Wear from the fade to bypass (`19a5563`).** Keep the shared tap window, but only check for bypass mid-chunk when Wear is fading out. Forecast: 5,000–7,000. Actual: 467,232 → 456,246, saving 10,986 (2.35%), above forecast. Fifteen presets improved and 65 stayed flat.
6. **Select the rotor path once per stereo chunk (`fd6d3ca`).** A dedicated loop keeps the active rotor separate from the dry path. Forecast: 4,600–6,000. Actual: 456,246 → 450,390, saving 5,856 (1.28%), within forecast. Fifteen presets improved and 65 stayed flat. The minimum was 4,563.

The sanitized tape comparison matched 262,144 stereo frames, including 2,016 wraps, 95,887 sub-sample delays and 36 resets. A packed test moved Wear through on, off, near-zero and re-entry with Rotor active, then released. Both lanes matched the cavity build across 260 blocks. Omitting re-entry in a negative control changed both lanes.

## Confirmation and limits

Seven baseline runs and three final runs had zero spread. Each retained change cleared the 1% threshold twice against the preceding verified build. Clean builds from the baseline archive and final source (archive plus the exact committed patch) reproduced both packed plugins and complete measurement directories byte for byte. All 80 presets matched stereo and per-voice samples. Across the full round, all 80 improved peak, attack, change and release. Cache-untraced replays matched the three full tails and five matched scenes. No independent holdout: the same bank guided selection and reporting. Short screens may miss later modulation peaks.

Assignment, constrained allocation and refusal, metadata, serialized patches, partial blocks, native tests, packed four-voice smoke, bank WAV and ZIP checks passed. The ZIP contains only the original 20 patches. No installation, device timings or card changes.

The last two trials succeeded. Time remaining could not cover another verified trial. This is not a plateau. Block 15 remains the peak, but its cost breakdown predates the tape and rotor changes. Re-profile before estimating further savings.

Through confirmation: 113m 04s elapsed, including 23m 50s of load and slot waits and 30m 30s between confirmations and resumption. Kept: 3. Inconclusive: 2. Measurement errors: 1. Not selected, censored, deferred and timed out: 0 each. No paid tools, agents or judges ($0); session billing unavailable.

Local ledger: `.context/compound-engineering/ce-optimize/bow-peak/experiment-log.yaml`. Evidence: `build/bow-peak/` (`map13.log`, `map15.log`, `trial1.log` through `trial6.log`, `cavity.cpp`, `trace.py`, `restored.log`, `inline2.asm`, `inline3.asm`, `taps.cpp`, `wear.py`, `pair3/`, `pair5/`, `pair6/`). Verified image: `build/bow-peak/t6/BOW.psyn`, 39,296 bytes, SHA-256 `27885e2c978b38f9d7df6620b28e9631dfa21e6b11b9ab12e4f5bf5c2b7f1c87`.
