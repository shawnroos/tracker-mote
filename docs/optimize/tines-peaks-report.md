# TINES: peak processing, 24 December 2026

Round four reduced the eight-scene peak score by **5.73%** and total work across the 88 presets by **5.63%** versus round three. The main change for live testing is timing: the heaviest dry triad, wet triad and Last Train blocks now coincide with the chord change at block 64. Test simultaneous attacks on the other parts there as well as over the release.

## Results

Peak packed ARM instructions per 128-frame block, voice renders plus one shared stereo post pass. These are estimates from Unicorn, not time, cache misses or Tracker CPU percentages.

| Scene | Last verified card | Round 3 | Round 4 | Change this round |
|---|---:|---:|---:|---:|
| Dry dyad | 80,899 | 58,157 | 56,706 | −2.49% |
| Dry triad | 113,071 | 82,315 | 79,286 | −3.68% |
| Dry four notes | 145,243 | 106,473 | 101,916 | −4.28% |
| Wet triad | 146,918 | 123,696 | 117,187 | −5.26% |
| Live edits | 146,826 | 123,623 | 117,186 | −5.21% |
| 12 Last Train | 146,835 | 123,632 | 118,440 | −4.20% |
| 82 Exit Choir | 113,223 | 94,762 | 88,257 | −6.86% |

The 53,000 dry dyad, 75,000 dry triad and 110,000 wet triad targets remain unmet. Including MIDI, controller changes and activity checks, dry dyad peak barely moved (58,406 → 58,403), dry triad fell 82,345 → 81,942, wet triad 123,726 → 119,843, and Last Train 126,387 → 123,002. Use those callback totals **instead of** render + post for aligned rack analysis. Host mixing and sequencing are outside the counts.

## Four trials

The score adds the separate render + post peaks for dry dyad, dry triad, wet triad, live edits, 03 Suitcase, 05 Pocket, 12 Last Train and 82 Exit Choir. It compares versions, not simultaneous parts. This round prioritized peaks rather than weighting long tails most heavily. A change had to lower this score by more than 2% relative to the last kept state, keep every screening scene's render and callback peaks within 1% of round three or lower, and not increase total eight-phrase work over round three. Both kept changes also saved more than 2% each on total eight-phrase work.

| Trial | Expected peak saving | Score | Change vs last kept | Decision |
|---|---:|---:|---:|---|
| Start `f52b2d6` | — | 791,097 | — | Reproduced |
| Separate fork motion and mechanical sound via output scratch | 2–9% | 811,444 | +2.57% | Reverted: both peak and total work grew |
| Copy coupled modes into local block state | 0–6% | 782,553 | −1.08% | Inconclusive: below cutoff, +32 bytes stack despite 4.70% lower phrase cost |
| Skip finished strike work for the block | 1–6% | 766,199 | −3.15% | Kept `17d0673` |
| Separate effects passes, local tape history, idle lamp path | 2–4% | 745,738 | −2.67% | Kept `f7c2096` |

The voice selects the shorter path only after the hammer, key resonance and crossfade finish. Damper and pedal state still advance. The pedal change builds on the deferred round-three experiment: tape heads now stay local during the pass and a bypassed tremolo advances the lamp without touching audio. Five-effect wet post peak fell from 51,253 to 47,873. No sample-rate, parameter, voice-count or patch changes.

Two unchanged runs had zero spread. Each trial used one packed replay. A separate confirmation replayed the starting and final images once each and matched their per-block traces. The measured gain of 45,359 exceeded the starting 2% threshold of 15,821.94 instructions. Total eight-phrase work fell from 343,350,406 to 327,871,033 (−4.51%). The score uses the selection scenes, with no separately configured holdout. On the 84 presets not used for selection, peak sum fell 5.84% and aggregate work fell 5.72%.

## Bank check and limitations

- All 88 preset phrase totals fell (2,738,002,038 → 2,583,756,518 in aggregate). Median peak reduction 6.86%. Peaks fell on 79 patches. Nine rose by **two instructions each**: 33, 35, 36, 41, 48, 49, 57, 58 and 69. Across all 40,811 matched preset blocks, 6,306 rose by at most five instructions. Compared with the card, all 88 peaks fell and aggregate work fell 34.36%.
- Same schedule as [round three](tines-release-report.md), through voice sleep and the quiet post tail. Matched metadata, sleep timing, tail length and count of stereo blocks on 94 cases. All 748 voice and post channel comparisons against the last verified card passed. Worst sample −87.56 dBFS, 128-frame RMS −106.09 dBFS and relative RMS −100.46 dB, within −80/−90/−70. Not bit-identical. All 62 channels in the round-three comparison passed, maximum absolute difference 1.20e−7 or less. A four-voice early lift/late retrigger with six modulation routes and pedal edits passed another ten comparisons. Host ASan/UBSan, ARM smoke, five policy and packed tests, and live pedal recovery passed.
- The packed file grew 3,208 bytes to 71,152. Three-voice arena grew 3,200 bytes to 89,504. Maximum observed audio stack stayed at 268 bytes. Ten callback probes matched measured instructions. At Last Train block 64, distinct 32-byte code/data lines rose from 370/252 to 382/255. The extra footprint and small change in dry callback peak make live A/B important. No hardware or combined-rack pass claimed.
- Baseline Human M1 `12bceefca06215015c3d75e6604cad4762b15f6c93929f1f286abb1a3d2d8f29`. Rebuilt final `ba047e985a4a1ace1665eceb3d40cbd36d87238bb8854a75e6cf36302e3e2645` matched trial four exactly. The card reference is the archived image and manifest used in round three, not a fresh card read. No card, shared profiler or firmware changes.
- Local evidence: `build/round4/final/` (image, named per-scene traces, `summary.json`, `paired.json`, `footprint.json`), `build/round4/{run,confirm,edges,results}.py`, `build/round4/*.log` and `.context/compound-engineering/ce-optimize/tines-peaks/experiment-log.yaml`. As in round three, the local runners depend on earlier audit files; raw evidence is not committed.
- Stopped at four trials after about 41 minutes including machine waits and confirmation. Two kept, one reverted, one inconclusive. Not selected: 0. Deferred, censored, errors and timeouts: 0. No paid workers, research or scoring ($0 incremental; interactive session price unknown).
