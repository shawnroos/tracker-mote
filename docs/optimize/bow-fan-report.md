# BOW: four parallel candidates

`d515991` → `6ba7373`: **422,892 → 416,700** packed ARM instructions at the highest screened three-voice peak. The reduction of 6,192 (1.46%) cleared the 1% minimum twice. The new count is 27.51% below the archived plugin's 574,816. The matched rack fell 0.50%. These are instruction counts, not measurements of Tracker+ CPU time.

## One batch, four independent builds

Four subagents edited isolated source snapshots. I measured their packed plugins serially against the same baseline, not against one another. Broken Orbit with Grip +35 and Wood +40 peaked at block 15. All trials retained the original model and polyphony.

| Candidate | Forecast saving | Measured peak | Decision |
|---|---:|---:|---|
| Paired coefficient and state transfers for three bridge modes | 4,608 gross | 426,015 | Rejected. Exact audio but 3,123 more instructions. All 80 peaks rose. |
| Hand-scheduled eight-frame radiation | ~6,200 | 416,700 | Kept. Saved 6,192, in line with forecast. All 80 peaks fell. |
| Stereo cubic tape window | 3,400–5,000 | 423,252 | Rejected. Exact audio but seven peaks rose, 73 were unchanged. GCC already shared the fractional lag. |
| Reuse adjacent string taps when integer lag stays fixed | 5,000–9,000 if all three qualify | No score | Packed Init audio differed. The cause and span eligibility were not established. |

Only the radiation change entered the working source. The final two trials produced no usable gain. No additional trials were run.

## Why the count fell

`bow/instrument.h` uses the ARMv7E-M FMA kernel for eight-frame groups. Short remainders and host builds retain the C++ loop. Compile-time checks pin the field offsets and sizes used by the assembly. The guarded integration build reproduced the screened plugin byte for byte.

The emitted kernel goes from 1,145 to 1,016 executed instructions per call, 48 calls per 128-frame triad block. The arithmetic counts are unchanged: 416 fused multiply-adds, 208 multiplies, 224 adds and eight subtracts per call. One `vldmia` replaces five scalar loads per mode. This accounts for **4,992 of the 6,192** instructions saved, but the same five words must still be transferred. Register and pointer handling account for the remaining net change. A matched hardware comparison is the most useful next check: a multi-register load and a scalar load do not have the same timing.

## Results and verification

| Workload | Before | After |
|---|---:|---:|
| Init, two voices | 194,876 | 190,748 |
| Init, three voices | 290,484 | 284,292 |
| Init, three including dispatch | 294,321 | 288,129 |
| Broken Orbit attack | 399,180 | 392,988 |
| Note replacement | 415,746 | 409,554 |
| Release peak | 385,627 | 379,435 |
| Saved Broken Orbit | 413,350 | 407,158 |
| Size move | 290,480 | 284,288 |
| Rack Init | 739,850 | 735,722 |
| Rack Broken Orbit | 820,488 | 816,360 |
| Rack including callbacks | 836,537 | 832,409 |
| Three-voice arena, bytes | 137,984 | 137,920 |
| Stress stack watermark, bytes | 608 | 608 |
| Plugin, bytes | 39,556 | 39,516 |

All 80 presets matched stereo and individual voice hashes. Every screened attack, change, release and peak improved. Four prior reference runs, a fresh reference rebuild and three candidate measurements showed zero spread within each version. The integrated original/final archive comparison reproduced both plugins and full measurement directories. Init at two and three voices ran to sleep in 287 blocks, Broken Orbit in 252. The short bank screens cover 20 blocks each. No independent holdout: selection and reporting use the same sample.

A separate packed-kernel comparison used 1,024 randomized inputs at both four-byte and eight-byte alignment. All 26 mode states, eight sum/spread pairs, untouched fields, guard regions and preserved registers matched. Two one-bit mutations of the comparison data failed as expected. Assignment, memory refusal, metadata, patch compatibility, partial blocks, sanitizers, four-voice smoke, WAV and ZIP checks passed. The packaged bank has the original 20 presets.

The three full tails and five matched scenes passed again without memory tracing. Modeled cache fills in the preset rack fell from 14,172 to 14,092, while the saved BOW preset alone rose from 6,822 to 6,835. The rack uses archived B3K ×3, TINES ×3 and BOW ×2. No hardware timing, installation or card change.

## Local evidence

- `build/bow-fan/t2/BOW.psyn` — SHA-256 `8c50cdba8c6c7a544cd75a14ac0fc36ddc84327e9d750d89a5f6b7db56f59e7b`
- `build/bow-fan/` — `screen.log`, `t1`–`t4` results, `kernel.py`, `accept.log`, `pair2/`, `t2/integration.diff`
- `.context/compound-engineering/ce-optimize/bow-fan/experiment-log.yaml` — one keep, two regressions, one failed audio measurement. Through confirmation: 49m 49s elapsed, 22m 59s active, 2m 40s waiting for load and 24m 10s queued. No paid tools or judges. Session and child billing unavailable.
