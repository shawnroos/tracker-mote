# TINES: lower peak cost with bounded audio differences

For the default three-note phrase, the packed Human M1 plugin at `5c83b2b` peaks at **90,911 ARM instructions per 128 frames**. That is 18,308 fewer (16.76%) than the bit-identical first round at `8e1e34a`, and 22,160 fewer (19.60%) than the original 113,071. There was no numerical target. The controls were not quantised. The engine still runs at 44.1 kHz.

| Default patch | Round one, 3 | Final, 3 | Final, 2 |
|---|---:|---:|---:|
| Attack (0) | 103,715 | 86,625 | 61,328 |
| Held (65) | 99,925 | 82,970 | 58,300 |
| Retrigger (64) | 105,045 | 87,821 | 62,084 |
| Release (133) | 109,219 | 90,911 | 63,592 |

Every block improved against round one, by at least 11,195 instructions for three notes and 9,997 for two. The two-note peak fell from 78,331 to 63,592 (18.82%). Including plugin MIDI and activity calls, final peaks are 90,941 and 63,781. These are Thumb instruction estimates in Unicorn, not Cortex-M7 cycles or measured hardware headroom. The stock eight-voice ceiling is unchanged: three voices here leave five for B3K and BOW combined.

**Effects matter.** In a separate post-run diagnostic with Chorus, Suitcase, Squeeze, Tape drive and Tremolo set to 0.7 and the same three notes, peak cost fell from 143,066 to 132,507 (7.38%). All 192 blocks improved. This is one configuration, not a worst-case bound. The dry result should not be used to budget a wet patch.

## What changed

All four trials ran serially on the same 192-block default triad. Each comparison is against the preceding retained build, not an isolated prediction of how the change would do alone.

| Change | Estimated saving | Measured peak before → after | Saved |
|---|---:|---:|---:|
| `812f5bc` Decide once per block if four pedal ramps are zero and the delay has flushed. Keep cabinet, clocks, lamp and envelope running. | ~7,600 | 109,219 → 101,654 | 7,565 |
| `4171041` Calculate stationary pickup weights once. Keep per-sample updates when Bell or Tines moves. | ~3,800 | 101,654 → 96,746 | 4,908 |
| `0f969cb` Check the key resonance once per block. Stop rotating it only after hammer separation and below −140 dB internal amplitude. | ~2,300 | 96,746 → 92,818 | 3,928 |
| `5c83b2b` Skip the unexcited return rail before contact and spent knock after attack. Preserve the noise sequence and contact sample. | ~3,000 | 92,818 → 90,911 | 1,907 |

The key change reduced the release peak to 91,205 but made retrigger 295 instructions heavier, moving the peak to retrigger. That ruled out a release-only fourth trial. Separating attack and return cut retrigger by 4,997 and release by 294. Release is again the peak: three voices at 27,319 plus 8,954 post. Before further DSP work, measure the actual combination on hardware and align the per-block instrument traces. Do not add unrelated maxima.

## Validation

Two unchanged baseline runs had zero spread. The absolute threshold was 0.02 instruction, so one whole instruction was distinguishable. Trial one used two reference runs and one candidate. Each later trial used one per side. Fresh rebuilds of `8e1e34a` and `5c83b2b` confirmed the overall reduction by measurement, one run each, clearing that spread. Both images, summary files and component traces matched their earlier runs. The baseline confirmation's stdout copy failed because its directory did not yet exist; the actual benchmark wrote a complete summary and traces, verified byte for byte. No performance holdout or per-case regression list was configured. Selection and reporting use the same phrase.

The frozen reference for sound is the original archived Human M1 image, not the previous candidate. The default triad and dyad ran for 448 blocks including release. Each of 24 bank settings ran for 192 blocks with staggered releases, note replacement, control edits and pedal changes. All **206 channel comparisons** passed. Metadata matched; default voices slept at the same blocks (278, 261, 249 for three). Host sanitizers and packed ARM checks passed for each kept build. No realtime allocations or forbidden calls were observed.

| Largest difference, main suite | Measured | Limit |
|---|---:|---:|
| Sample peak (07 Redline, right output, block 72) | −104.35 dBFS | −80 dBFS |
| 128-frame RMS | −117.93 dBFS | −90 dBFS |
| Whole channel RMS relative to reference | −110.58 dB | −70 dB |

These are small but **not bit-identical** differences, not proof of inaudibility. The separate wet test also passed the bounds. The earlier exact-match bank test is expected to fail here. Use the bounded comparison below, not the exact test, for this candidate. No card or firmware changes, hardware test or listening verdict.

Packed size 67,324 → 67,504 bytes. Three-voice arena 85,696 → 85,856 bytes, two-voice arena 79,456 → 79,616. Measured audio stack 212 → 260 bytes. Final image SHA-256: `200b6e477e3c3a3fb0830e5b201b729c6dc9a99eed9482553816e83470f804fd`.

## Reproduce and compare

With the same local SDK, GCC Arm 10.3, Python environment and pinned archive as [round one](tines-triad-report.md), run from the worktree root:

```sh
bash ~/.claude/tools/agent-slot/slot.sh heavy "cd '$PWD' && ~/projects/Tracker/.venv/bin/python -B tines/precision.py"
```

Require `audio_ok`, `realtime_ok` and `residual_ok` all equal to 1. `exact: 0` is expected. The saved benchmark is byte-identical to the one used for the trials. Its optional `--validate-old` mode only rechecks the old discarded effects fixture if present.

Local outputs in `build/precision/`: `TINES.psyn`, `detail-3.json`, `detail-2.json` and `summary.json`. Integration exports `blocks.json` and `blocks-2.json` contain the 192 render_post totals. Use `callbacks*.json` instead to include plugin MIDI and activity. `wet.json` is the extra diagnostic. `TINES-final-AB.wav` plays round one twice then final twice on default, then repeats on 07 Redline. Same gain, 24-bit stereo, 44.1 kHz. Round-one artifacts remain under `build/triad/`.

Stopped at four experiments: four kept. Not selected: 0. Reverted, inconclusive, censored, deferred, measurement errors and measurement timeouts: 0. One slot wait timed out before starting a build. About 7m19s active through trial four, 49m49s with slot waits, 1h27m through confirmation. No additional paid calls, workers or judge ($0); interactive session cost unknown. Ledger: `.context/compound-engineering/ce-optimize/tines-precision/experiment-log.yaml`.
