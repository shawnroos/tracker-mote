# TINES: strike and release headroom, 25 December 2026

Five changes reduced the sum of eight peak instruction counts from **745,738 to 658,400** (−87,338, **−11.71%**) against [round four](tines-peaks-report.md). Across all 88 presets, aggregate work fell **11.74%** this round and **42.07%** against the original archived card. These are packed ARM instructions in Unicorn, not Tracker timing or CPU percentages.

## Live workload

Each peak is for one 128-frame block at 44.1 kHz. Render + post includes each voice and one shared stereo pass. Callbacks also include dispatch and activity checks. Their maxima can occur at different times; do not add the two columns. Neither includes the host mixer or other parts.

| Scene | Original render + post | Round 4 | Round 5 | Round 4 → 5 callbacks |
|---|---:|---:|---:|---:|
| Dry dyad | 80,899 | 56,706 | 48,046 | 58,403 → 49,743 |
| Dry triad | 113,071 | 79,286 | 67,987 | 81,942 → 70,326 |
| Dry four notes | 145,243 | 101,916 | 88,302 | 105,539 → 90,962 |
| Wet triad | 146,918 | 117,187 | 105,092 | 119,843 → 107,330 |
| Live edits | 146,826 | 117,186 | 105,022 | 119,842 → 108,032 |
| 12 Last Train | 146,835 | 118,440 | 105,964 | 123,002 → 110,526 |
| 82 Exit Choir | 113,223 | 88,257 | 81,244 | 88,287 → 81,274 |

All three working goals (53,000 dry dyad, 75,000 dry triad, 110,000 wet triad) were met. Dry and wet triad rendering now peaks on release (blocks 133 and 132), but callbacks still peak at the chord change (64). Last Train remains the heaviest preset. For a rack test, compare both events with the other parts playing, and read Config max and average before Stop. The score below is a comparison across scenes, not a simultaneous rack estimate.

## Seven trials

Each row compares one addition against the latest retained build on dry dyad, dry triad, wet triad, live edits and patches 03, 05, 12 and 82. The forecast is the expected reduction in the sum of eight render + post peaks. The five retained gains fell inside their forecast ranges. Trial 7 compares with trial 5, not trial 6.

| Change | Expected | Before → after | Result |
|---|---:|---:|---|
| Local cabinet filter state | 2–6% | 745,738 → 730,092 | −2.10%, `f3d44ea` |
| Local key action history | 1–5% | 730,092 → 720,937 | −1.25%, `ff3c193` |
| Skip release mechanics during held strikes | 2–5% | 720,937 → 692,241 | −3.98%, `82a355c` |
| Local coupled resonators | 0–6% | 692,241 → 668,727 | −3.40%, `d8bf70d` |
| Local lamp and compressor envelope | 0.5–3% | 668,727 → 658,400 | −1.54%, `97f218f` |
| Local output gain, filter and crossfade | 1–4% | 658,400 → 761,540 | +15.67%, reverted |
| Local chorus clock and filter history | 1–3% | 658,400 → 740,523 | +12.47%, reverted |

Trial 3 increased aggregate phrase work by 0.065% against trial 2, still below the start. It moved the peak from strike to release. The resonator change that saved only 1.08% in round four then saved 3.40%. Trial 7 reduced wet post alone (44,178 → 38,274) but increased dry triad work to 80,579. The cause of the voice regression is unconfirmed. Both reverts passed audio and timing but failed the work limits. Stopped after two consecutive trials without a usable 1% gain, not because all possible approaches were exhausted.

## Checks and tradeoffs

- Two unchanged measurements agreed exactly. Each trial used one replay, a greater-than-1% improvement threshold against the latest winner, no more than 1% growth in any screening render or callback peak against round four, and no higher eight-phrase total than the start. Final eight-phrase total: 327,871,033 → 294,368,385 (−10.22%). A separate paired replay of the starting and final builds matched their original block traces. The 87,338 gain cleared both the zero observed spread and the 7,457.38 starting threshold. No separate statistical holdout was configured.
- All 88 preset peaks, callback peaks and phrase totals improved. No callback increased across 40,811 matched preset blocks. Aggregate work: 3,936,505,344 original → 2,583,756,518 round four → 2,280,400,727 final. The 84 presets outside selection showed 11.94% lower total work and an 11.48% lower peak sum.
- 94 cases matched timing, metadata and stereo block counts. All 748 channel comparisons passed against the original archive. Worst peak −87.56 dBFS, block RMS −101.49 dBFS, relative RMS −92.40 dB (limits −80/−90/−70). Not bit-identical. All 62 paired comparisons against round four passed. A separate ten-stream test covered short notes, late retriggers, return, six LFO routes and live pedal switching. Five policy and packed tests, host ASan/UBSan, ARM smoke and ten callback probes passed. Silence was rejected by the comparison check.
- Packed size rose 71,152 → 74,752 bytes, three-voice arena 89,504 → 93,120 bytes, maximum observed audio stack 268 → 460 bytes. Last Train block 64 touched 385 code and 260 data lines versus 382 and 255. These are observed footprints, not hardware stack limits or cache-miss measurements. No card, firmware or shared profiler changes.
- Starting revision `a096619`, Human M1 SHA-256 `ba047e985a4a1ace1665eceb3d40cbd36d87238bb8854a75e6cf36302e3e2645`. Rebuilt `97f218f` matched trial 5 byte for byte: `2da9505fafc003515ec4879dbb41f0d46fe2e70dc324b4c01b3b222ded43aac9`.
- Local evidence: `build/round5/{run,confirm,edges,results}.py`, `build/round5/final.log`, `build/round5/final/` and `.context/compound-engineering/ce-optimize/tines-headroom/experiment-log.yaml`. The runners depend on prior local archives. The seven measured trials took 259 seconds excluding queueing and qualification. The initial window expired during a queue wait; the user requested a retry before trial 5. Baseline and qualification each had one queue timeout before starting. No measured trial timed out, errored or needed a new dependency. No paid tools or scoring ($0 incremental; interactive session price unknown).
