# STRUNG: keep the waveform, skip the byte loop

The packed plugin used **3.25% fewer instructions per block on average** over the 16-preset bank. All 32 performance peaks fell by 9,012 instructions. Sound, graph samples and patch data matched. These are emulated ARM instruction counts, not cycle counts or a claim about live Tracker+ playback.

## What changed

CE reuses the direct and force buffers. Each lane needs a private snapshot of its last direct block for the graph. The old `std::copy_n` compiled to a tail branch at `0x89e6` to nano `memmove` at `0x9154`. The non-overlap path copied one byte at a time. The original packed trace counted 2,571 instructions per 512-byte snapshot, or 10,284 for four lanes. Weighted across the selection performances, eliminating the helper entirely would save at most 3.75 index points before replacement work.

In [Lane::render](../../strung/plugin.cpp), 16 fixed-size copies of eight floats compile to inline word loads and stores. The snapshot still has all 128 samples. No output pointer escapes, and no work moved to the graph reader. The DSP, shared post, editor, SDK, allocation policy and patches are unchanged. The packed image and four-lane arena each grew by 32 bytes.

## Original vs final

| Four-lane bank, 128 frames per block | Original | Final | Reduction |
|---|---:|---:|---:|
| Mean render + post | 275,000.43 | 266,050.37 | 3.25% |
| 95th percentile | 301,965 | 292,953 | 2.98% |
| Peak, Bird Relay live, block 160 | 318,419 | 309,407 | 2.83% |
| Selection cost index | 100 | 96.712 | 3.288 points |
| Held-out cost index | 100 | 96.769 | 3.231 points |
| Packed bytes | 45,800 | 45,832 | −32 bytes |
| Arena peak, bytes | 198,560 | 198,592 | −32 bytes |
| Stack watermark, bytes | 400 | 392 | 8 bytes |

The whole-bank mean uses all 6,144 aligned blocks. **6,104 improved, 40 tied, none regressed.** Shared post counts matched on every block. The selection peak including in-score MIDI, live parameter changes and activity calls fell from 318,595 to 309,583. That separate check excludes initialization, explicit resets, display requests and firmware work outside the plugin.

The index is the equal-weight mean of each performance's total render + post cost divided by its own original total, times 100. Selection used presets 01, 02, 05, 06, 07, 08, 15 and 16. The other eight were held out. Each played held and live for 192 blocks, including release, with four independent lanes. Preserve preset order within model pairs: `StringBed::reset` retains the previous instrument. Skipping the preceding Shamisen removed 2,347 instructions from Ghost Frets' first post block without changing stereo. An unscored Shamisen lead-in before 03 restored the original transition. All frozen counts matched the full-bank run.

## Trial decisions

Two unchanged builds returned index 100 with zero spread. The rule was to retain at least 1% improvement over the current best, with no failed checks. A rejection counts as zero. The final confirmation rebuilt the original and winner independently and measured each once on selection and once on holdout. Both instrumented comparisons cleared the threshold and zero spread. The 3% goal was met; the stop was two consecutive misses.

| Trial | Reference | Selection index | Decision |
|---|---|---:|---|
| Inline snapshot | `c4c7a37` | 96.712 | Kept as `80cca75`. The measured 3.288-point standalone improvement was within the forecast of 3–3.6 points. The integrated confirmation reproduced it. |
| Non-aliasing output pointers | `80cca75` | 96.712 | No change. GCC emitted a byte-identical plugin. |
| Save only final lane endpoints | `80cca75` | 97.074 | 0.37% worse. GCC spilled both output pointers to the stack in the sample loop. The peak rose by 998 to 310,405. |

Neither follow-up cleared 1%, so neither went to holdout. The remaining snapshot loop accounts for roughly 0.5% of the new selection mean, below the threshold even before accounting for any replacement. No further trial ran.

## Verification and reproducibility

- Four lanes, activity, direct and force streams, final stereo, metadata and labels, all 16 decoded patches, callback and graph work, allocation and per-performance peaks: zero failing cases in either final comparison.
- 25,984 scored graph requests per image, with guarded output after reuse of the audio buffers. A separate replay without counting hooks matched 1,700 more graph requests and 161 blocks per side, including lengths 0–257, 511, 512 and 1,024, staggered notes, cancellation, stale lifts, single-lane resets, sleep and restart.
- Native ASan/UBSan checks, packed smoke, ten lifecycle tests including ten contact histories, patch decoding and the original stereo reference passed. The checks rejected the known early-lift mutant, 12 corrupt score records, a blank nonzero waveform and a damaged guard. No goldens were regenerated.
- Toolchain: GNU Arm Embedded 10.3-2021.10, CE `24e7d401c815c6336936ddaae8dbd4f7a5e30388`. Rebuild each revision separately. With `DEPS` set to the prepared Tracker checkout, use the same bank and compare the aligned voice/post traces:

```sh
make -B -j1 -C strung DEPS="$DEPS" all
make -j1 -C strung DEPS="$DEPS" check
PYTHONPATH=tools "$DEPS/.venv/bin/python" -B strung/measure.py \
  build/strung/STRUNG.psyn build/strung/unstrung/Unstrung.zip \
  --profile build/strung/blocks.json
```

| Revision | Packed SHA-256 |
|---|---|
| `c4c7a37fa49e` (matched card at baseline) | `021d4ba4dfa46a38ca9e7b92f5da7d389eca0932f4b9e42da1f466a9f46355d5` |
| `80cca75b9b05` | `4dcd18735adb64a5b0497bc4a50f63dec8c4eb20275c715d4471757169293f50` |

Run `strung-graph-20261224T121419Z`: one kept, two inconclusive under the 1% rule, zero not selected, degenerate, censored, deferred, errors or timeouts. The trial loop ran for 28m 37s, including slot waits; final checks finished 37m 47s after loop start. Estimated incremental spend $0 (local only, no external workers or judges). No push, installation or physical test.

Local evidence in the profiler checkout (`optimize/b3k-triad`): `.context/compound-engineering/ce-optimize/strung-graph/experiment-log.yaml` and adjacent `score.py`; `build/perf/strung-graph/` contains trial diffs, scores, paired decisions, `qualify1.log`, `confirm.log`, `edges.json` and `bank-delta.json`. Those local artifacts do not travel with this report.
