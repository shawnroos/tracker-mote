# Can CUTS play over seven active synth voices?

**Hardware result: pending.** Test the installed engine first. Use live playback, not Export: the CE firmware bypasses the real-time overload guard when it renders offline.

## One pattern, two tests

Start a fresh project. Set **120 BPM, 16 steps, no swing**. Keep volume low. Turn off delay and reverb, and leave samples, step FX and automation out. Use the three synth slots in this order. Load the patches first and check **Polyphony** after loading. Reduce existing allocations before raising them if necessary. Leave note velocities at the default (100).

| Slot | Voices | First test | Second test |
|---|---:|---|---|
| S1 | 4 | B3K → Rock Chord | FAT → Baleful Pad |
| S2 | 3 | BOW → 01 Close Cello | PHZ → Billowy Pad |
| S3 | 1 | CUTS → 02 In the News | Same |

On CUTS set **Hands → Feel** and **Wear → Vinyl, Needle, Preamp** to **100%**. Leave the rest of that preset alone. Use these notes on eight separate tracks. The numbers in parentheses are MIDI note numbers. Step 1 means the first row.

| Step | T1 S1 | T2 S1 | T3 S1 | T4 S1 | T5 S2 | T6 S2 | T7 S2 | T8 S3 |
|---|---|---|---|---|---|---|---|---|
| 1 | C-4 (48) | G-4 (55) | C-5 (60) | E-5 (64) | G-3 (43) | D-4 (50) | B-4 (59) | A#5 (70) Crab |
| 5 | | | | | | | | A-5 (69) Two-click Orbit |
| 9 | | | | | | | | A-6 (81) Tear Flare |
| 13 | | | | | | | | F#5 (66) Chirp |

Leave all other cells empty. **No OFF steps.** The chord sustains under the scratches and all eight notes retrigger together at the loop boundary. Putting CUTS last exercises the part most exposed if the preceding parts exhaust the shared time budget.

1. Run tracks 1–7 alone for 30 seconds. If the backing breaks up, the setup already overloads without CUTS. Record this separately.
2. Start all eight tracks together. Loop for **two minutes** per setup (60 passes, 240 scratch attacks). Listen for missing attacks, breaks in the sustained chords, clicks or a complete audio hiccup, particularly when step 1 comes back. The silences *inside* a scratch are intentional.
3. A pass requires both backing controls clean and no audible dropouts or missing scratches in either full run. Note the firmware, engine version, patch set and time of any fault. If possible record the live master by USB or line out. Repeat a failing section with track 8 muted. If the signal clips, lower the mix and start again.

A pass is evidence for these patches, firmware, durations and mix settings, not a guarantee for every combination. The CE source at `24e7d401` gives all three parts 2,100 µs together and can skip the next 32 updates (about 93 ms) after an overrun. Check `core/libs/Audio/synth_PolySynth.cpp`, `core/synth/Synth.cpp` and `core/config/config.h`.

## Packed ARM preflight

From the worktree root, with the repository Python environment active and the gate available, run:

```sh
~/.claude/tools/agent-slot/slot.sh gate 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tools:cuts python cuts/eight_voices.py /Volumes/TRACKER_P/System/Synths --bars 4 > build/cuts/eight-final.json'
```

Create `build/cuts` first if needed. Add `--candidate path/to/CUTS.psyn` before the redirect for an exact CUTS output comparison. The test reads the installed `.psyn`, `.patch` and WAV files without writing to the card. It needs both sets of named patches. Use a new output filename to preserve an earlier run.

Each part runs in a separate emulator with the same event schedule. The test checks all eight plugin voices are active on every block, each voice and part produces signal each beat, samples are finite, and the plugins make no audio allocations or forbidden calls. It sums the instruction counts at matching block indices, including note events and per-part post-processing. It does not run CE's allocator, shared memory system, host mixer, system macro routing, timer or interrupts. Instruction counts are **not** cycles, CPU utilization or proof of dropout-free playback.

### Local result, 23 December 2026

Four bars (8 s), 2,757 blocks per setup. All voice and signal checks passed. The installed `322b7b9c` and optimized `331e7660` CUTS produced identical stereo float hashes. Negative controls rejected inactive CUTS, muted CUTS and misaligned timelines.

| Setup | CUTS | Mean instructions/block | P95 | Peak |
|---|---|---:|---:|---:|
| B3K + BOW | Installed | 845,366 | 854,343 | 1,090,065 |
| B3K + BOW | Optimized | 840,705 | 847,320 | 1,089,711 |
| FAT + PHZ | Installed | 399,366 | 410,100 | 451,080 |
| FAT + PHZ | Optimized | 394,705 | 403,279 | 450,726 |

All peaks occurred at block 690 (zero-based), the first full retrigger. With B3K + BOW, the installed CUTS used 57,935 of the 1,090,065 instructions in that block. The optimized engine saved 7.05% of CUTS' own mean on this pattern but only 0.55% of the B3K + BOW total and 1.17% of the FAT + PHZ total. Test the installed version before swapping engines.
