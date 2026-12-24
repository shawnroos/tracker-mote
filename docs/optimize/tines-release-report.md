# TINES: release and stationary controls, 24 December 2026

Two changes in `tines/engine.h` reduced full-phrase render and stereo post work on all 88 presets. The bank used **15.78% fewer packed ARM instructions** than the previous optimized build. Median peak savings were smaller at **1.55%**. Long releases benefit most. These counts do not measure elapsed time, cache misses, or remaining rack headroom on Tracker+.

## What changed

- `33dbe95` stops running the mechanical return noise generator and rail once contact has happened, knock is gone, and both return amplitude and rail motion are below 1e-10. Damper pressure and felt losses continue at sample rate. A new strike resets the rail and noise generator.
- `bb3bfc5` selects a fixed-control loop only when all six relevant ramps are stationary. If any of Bell, Tines, position, excursion, drive or level moves, the original sample ramps run. Neither path changes the sample rate, voice count, controls or patch format.

| Peak render + post per 128 frames | Last verified card | Before this round | Kept | Reduction this round |
|---|---:|---:|---:|---:|
| Dry dyad | 80,899 | 63,446 | 58,157 | 8.34% |
| Dry triad | 113,071 | 90,250 | 82,315 | 8.79% |
| Dry four notes | 145,243 | 117,054 | 106,473 | 9.04% |
| Wet triad | 146,918 | 131,634 | 123,696 | 6.03% |
| 12 Last Train | 146,835 | 131,549 | 123,632 | 6.02% |
| 82 Exit Choir | 113,223 | 96,166 | 94,762 | 1.46% |

The stretch goals of 53,000 dry dyad, 75,000 dry triad and 110,000 wet triad remain unmet. Last Train still has the highest preset peak at block 193. Including MIDI, controller changes and activity checks, its highest callback total is 126,387 at block 64. Live edits peak at 126,635 including callbacks, down from 134,552. These totals already include voice and post work. Do not add them together.

## Four trials

The score sums all render + post blocks through sleep for dry dyad, dry triad, wet triad, live edits, 03 Suitcase, 05 Pocket, 12 Last Train and 82 Exit Choir. Long phrases count more. A fresh build reproduced the original audit exactly on all eight scenes. The two baseline scores differed by zero. Each trial was measured once against the last kept state. The announced minimum saving was greater than 2% on the score with no test scene's render or callback peak more than 1% above the starting build. The decision tool's default absolute threshold of 0.02 instructions is weaker than that percentage rule.

| Trial | Expected saving | Score | Change vs last kept | Decision |
|---|---:|---:|---:|---|
| Start `ededeba` | — | 423,397,290 | — | Baseline |
| Mechanical return | 4–15% | 367,354,597 | −13.24% | Kept |
| Retire unforced overtone and tip | 2–10% | 331,735,043 | −9.70% | Reverted: dry triad peak rose to 94,204, above the limit |
| Stationary controls | 1–5% | 343,350,406 | −6.53% | Kept against trial 1 |
| Process pedals in separate passes | 0–3% | 336,753,815 | −1.92% | Deferred: under 2% despite lower peaks |

An independent replay of both packed images (one run per side, same machine) reproduced the complete per-block traces on these eight scenes. The **80,046,884 instruction reduction (18.91%)** cleared the zero baseline spread. All 62 channel comparisons against the previous optimized image passed, maximum absolute sample difference 9.32e-10 or less. No separately scored holdout. The bank check below includes 84 patches not used to choose the changes.

## Full bank and regressions

Over the 88 matched preset phrases, total work fell from 3,251,156,420 to 2,738,002,038. The median phrase saving was 9.23%, ranging from 1.91% on 55 Transformer to 26.83% on 82 Exit Choir. Exit Choir still ran for 2,203 blocks. Compared with the last verified card image the new bank total is 30.45% lower, with median peak reduction 21.37%.

All 88 render peaks, callback peaks and phrase totals improved over the previous optimized build. None of the 37,995 blocks with active voices required more render + post work. Of 2,816 post-only blocks, 2,080 cost up to three extra instructions. The wet effects path remains costly. The separate trial 4 image improved all 88 peaks again and saved 1.84% of aggregate bank work relative to trial 3. It reduced post peaks by up to 23.29%, but these savings are **not** included in the kept results.

The kept file grew 376 bytes to 67,944. Three-voice arena use rose 384 bytes to 86,304. Maximum observed audio stack stayed at 268 bytes. Ten callback replays matched their instruction totals. At dry block 133 unique 32-byte code/data lines changed from 174/180 to 174/185; wet block 132 from 223/204 to 227/208. Fewer instructions do not guarantee lower cache pressure.

## Verification and reproduction

- Baseline Human M1 `e48ba130612a8b450ed6b6b0083dcd4defe5e67ae1a8a1e38f4617e17984e77f`. Kept `12bceefca06215015c3d75e6604cad4762b15f6c93929f1f286abb1a3d2d8f29`. Rebuilt with ARM GCC 10.3, CE source `24e7d40`, `TINES_FLAGS=-DTINES_HUMAN_M1 M1=Human`. The deferred trial's local patch is `build/round3/exp4/trial.diff` against `bb3bfc5`.
- Last verified card `eb05baa4c6ba32103248fe8b146297dba88644875154360954b155ce29536b11`. The saved installation manifest matched the archived engine and all 88 patches. This was not a fresh card read. No card, firmware or shared-profiler changes.
- Unicorn, 44.1 kHz, 120 BPM. Default chords 48/55/64 then 50/57/65 at block 64, off at 128. Dry 1–4 voices, wet at 0.7, live effects on/off at 24/72 and 160/192 with Human and Bell changes, then 88 decoded patches with velocities 55/115/91 and middle-note pressure 0.6 at 20/84, released at 44/108. Continue through voice sleep and 32 consecutive quiet post blocks. No host mixing costs or other instruments included.
- Both final and deferred images passed 748/748 voice and post channel checks each against the card, with identical sleep timing, tail lengths, stereo block counts and metadata in 94 cases. Kept worst absolute sample −87.56 dBFS, 128-frame error RMS −106.09 dBFS, relative RMS −100.45 dB versus limits −80/−90/−70. Not bit-identical. An extra four-voice early lift, late retrigger, six changing modulation routes and pedal transitions passed on both images. The retained build also passed host ASan/UBSan, ARM smoke, five policy/packed tests and four live bypass recoveries.
- Local evidence: `build/round3/final/` contains `TINES.psyn`, `summary.json`, per-scene `candidate` traces with named columns, `paired.json`, `footprint.json` and separate `pedals-*` comparisons. `build/round3/{run,confirm,edges,results}.py` use the local `build/cpu-audit/audit.py` and `probe.py` plus the tracked `tines/triad_render.py` and `precision.py`. Logs: `.context/compound-engineering/ce-optimize/tines-release/experiment-log.yaml` and `build/round3/*.log`. Raw files are local, not part of the commit.
- Stopped at the four-trial cap after about 57 minutes including shared-machine waits and confirmation. Two kept, one reverted, one deferred. Not selected: 0; inconclusive, censored, errors and timeouts: 0. No workers, paid scoring or additional services ($0 incremental; interactive session price unknown).

Next check: matched live playback on hardware, with the same project and eight-voice allocation. Capture Config max/average before Stop and watch for dropouts. Neither an export nor the emulator establishes live safety.
