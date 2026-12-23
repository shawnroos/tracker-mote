# CUTS: packed ARM render cost

**6.03% fewer instructions per active mono block on the selection workload, 5.49% fewer on reserved recordings.** The four experiments did not reach the 20% minimum or the 50% stretch goal. The two retained changes are local to `optimize/cuts-dsp`. They have not been installed on a Tracker+.

## Original vs final

The test counts ARM instructions in Unicorn, not cycles. It includes MIDI events, parameter notifications, active checks, synthesis and part post-processing. It excludes loading, the mixer, UI and other parts. The results cannot establish device headroom, polyphony or dropouts.

| Workload | Blocks | Mean before → after | P95 before → after | Peak before → after |
|---|---:|---:|---:|---:|
| Selection mono | 8,766 | 54,135 → 50,869 | 74,471 → 67,864 | 77,485 → 70,566 |
| Dry subset | 1,675 | 33,560 → 32,107 | 48,155 → 44,243 | 50,108 → 46,133 |
| Wear subset | 7,091 | 58,995 → 55,300 | 74,777 → 68,012 | 77,485 → 70,566 |
| Stereo controls | 878 | 62,834 → 58,993 | 81,499 → 75,262 | 83,007 → 76,842 |
| Reserved mono | 9,551 | 48,201 → 45,556 | 73,753 → 66,860 | 77,203 → 70,023 |
| Reserved dry subset | 3,191 | 30,802 → 28,957 | 48,667 → 44,844 | 50,151 → 46,133 |
| Reserved Wear subset | 6,360 | 56,930 → 53,884 | 74,198 → 67,285 | 77,203 → 70,023 |
| Reserved stereo controls | 828 | 66,671 → 61,938 | 96,403 → 84,878 | 97,343 → 86,437 |

The exact mean savings were 3,266.55 and 2,644.95 instructions per 128-frame mono block. Stereo controls do not enter the primary mean. The peak and dry/Wear gates apply to whole groups. **Seven individual performances cost more**, by 1.60–1.79% on average. These were selection 01/60 tap, 19/70 tap, 19/62 hold, 13/73 hold, and reserved 25/60 tap, 16/60 hold, 05/66 stereo hold (preset/MIDI). The largest increase in an individual peak was 1.67%. No case changed its audio or duration.

## What changed

| Trial | Selection comparison | Decision |
|---|---|---|
| 1. Direct mono neighbour reads and shared scuff arithmetic | Original → 97.42% of original cost | Rejected. Dry mean rose 7.28% and its peak rose 7.78%. The compiler moved interpolation into a separate function. |
| 2. Plan positions and amplitudes in runs between transport events | Original → 95.68% | Rejected. 23 of 51 stereo float hashes changed. |
| 3. Resolve the marked crossing and stroke origin once per note and skip one-way dispatch for round trips | Original → `dd4cf41`, 100 → 95.74% | Kept. The 4.26 percentage point gain fits the 2–6 point forecast. Reserved cost: 96.02% of original. |
| 4. Cache the vinyl scuff location for the current 2,048-frame source cell | `dd4cf41` → `5493e15`, 95.74 → 93.97% | Kept. The added 1.78 points fell just below the 2–5 point forecast. Reserved cost: 96.02 → 94.51%. No PCM is cached. |

Trial 4 was tested on top of trial 3, not independently against the original. Both retained comparisons passed a separate reserved run. Each comparison used one measurement per side, with a 0.02 percentage point threshold and zero observed spread across two identical original runs. A fresh, direct original-to-final measurement on both workloads reproduced the earlier results exactly and cleared both bounds. These are deterministic counts, not a statistical estimate of live performance.

The original paired replay, switching off Wear for the same 39 wet performances, attributed 36.30% of the full mono count to Wear. Gesture code accounted for 26.83% in an 18-case profile. These are **before** measurements. Reprofile before deciding whether more changes are worth the risk. Another 7,560 instructions per selection block would need to go to reach 20%. Small changes to compiler inlining alone affected unrelated paths.

## Verification

- Fresh builds of `0c408b9` (benchmark plus unchanged `fba8012` DSP) and `5493e15`, GNU Arm 10.3. The original image matched the installed bank's engine. No sample, patch, macro, SDK or firmware changes.
- `cuts/cost.py`: each split exercises 48 mono performances and three stereo controls. The 16 reserved presets use different gestures per preset, tempo, velocity and release times. All 102 pairs matched on both float32 channels and active lifetime, across 20,023 active blocks. Zero missing cases, audio allocations or host violations. The harness rejected silence and shortened lifetime.
- `make -C cuts check demo orbit` passed on the final image. All six original demos and all 32 revised factory routines matched byte for byte. These checks do not cover every possible WAV and control sequence.
- File: 84,836 → 84,204 bytes. Builder RAM footprint: 83,152 → 82,640 bytes. Separately, the allocation at voice creation grew from 3,100 to 3,120 bytes (ARM disassembly of `createVoice`). No new allocation in the render path.

To reproduce, set `CUTS_BANK` to the revised ZIP, build each revision with `make -C cuts DEPS=/absolute/path/to/Tracker all`, then run `PYTHONPATH=cuts:tools python cuts/cost.py build/cuts/CUTS.psyn selection` and repeat with `confirmation` using the repository Python environment. Use the normal gated build slot.

| Artifact | SHA-256 |
|---|---|
| Revised CUTS-32.zip | `4a76ee807c6d28b1e09cb030bb2ce66b7bc69e7625bfafa4b115167ea9ea2640` |
| Original CUTS.psyn | `322b7b9cf9d66aeeaa767491e59398b4349abe796365ab47e4e5a2c76ced990b` |
| Final CUTS.psyn | `331e766079943ac05a13523a325a452f2d63fbd6e289e0d2ae59397484cfe99a` |

## Run record

Stopped at the approved four-experiment cap. The loop recorded 46m 28s across four serial trials, including slot waits. Final verification finished 1h 07m after the loop started. Kept: 2. Rejected by gates: 2. Not selected: 0. Inconclusive, censored, deferred, errors and timeouts: 0 each. Local hard scoring only. Estimated incremental service and judge spend: $0. Host session billing was unavailable.

Local ledger: `.context/compound-engineering/ce-optimize/cuts-dsp/experiment-log.yaml`. Final check log: `build/cuts/cost-final.log`. Both are outside Git.
