# B3K performance spike: which calculations need 44.1 kHz?

**Keep the audio at 44.1 kHz. First try scheduling key-contact changes and skipping unused scanner outputs.** The microphone geometry is a candidate for a slower control rate only if the sound-matching requirement changes. No DSP variant was implemented or selected in this spike.

Measured the pressure-fix build `64c4bd9`, SHA-256 `507faed1a74598568b8596a98980a7b7e33421b3581dc2a787101d3a9c266321`. The [triad report](b3k-triad-report.md) records the remaining MIDI limitation. No installation or firmware changes. BOW's pattern-loading problem is separate.

## Which blocks matter?

Emulated ARM instructions per 128 stereo frames. Two B3K host slots render three keys. Each run spans 192 blocks: notes 48/55/64, then 50/57/65 at block 64, all released at 128. Velocity 100, 120 BPM. Count voice rendering and the shared post pass only. This excludes note handling, host mixing, UI, effects and interrupts. These counts cannot establish a hardware deadline.

| B3K setting | B3K peak (block) | Rack peak (block) |
|---|---:|---:|
| Default | 383,093 (64) | 904,883 (64) |
| Hot Gospel | 595,418 (129) | **1,115,726 (0)** |
| Rock Chord | 514,845 (129) | 1,035,037 (0) |
| Prism | 517,381 (129) | 1,008,011 (130) |
| Bare Eight | 174,155 (64) | 696,076 (0) |

All 26 bank patches ran on the packed B3K. The bank scan added each B3K trace to the same optimized TINES and archived BOW traces by **block index**, not by adding unrelated peaks. The default and the worst case, Hot Gospel, also ran in the shared ARM arena. Hot Gospel reproduced all three individual traces and stereo hashes, held nine keys and made no real-time allocations. Block 0: 592,083 B3K + 103,715 TINES + 419,928 BOW. That's **23.3% above the default rack**. B3K alone was busiest one block after release. This is one score, not a worst-case bound across patterns, sustained tails or live edits.

## Where the instructions went

Approximate attribution from the optimized ARM instruction addresses and inline source lines. Compiler scheduling can move work across line boundaries. Each instruction is assigned once. These are amounts spent, **not** achievable savings.

| Work | Default, block 64 | Hot Gospel, block 0 |
|---|---:|---:|
| Contact state, click and ringing | 85,417 | 190,295 |
| Wheel waveforms, phase and leakage | 66,060 | 148,635 |
| Scanner circuit, taps and mixing | 80,725 | 80,727 |
| Rank mix and ramps | 18,432 | 41,472 |
| Rotor geometry and motion | 22,050 | 22,037 |
| Cabinet smoothing and control math | 11,780 | 11,762 |
| Microphone delay reads | 21,760 | 21,760 |

**First candidates under the exact-output rule:**

1. [Contacts](../../b3/manual.h#L42). Each strike already has integer close, bounce, reopening and lift times. Iterate spans between those events instead of testing every spring's schedule every sample. Keep the level, transient and ring recurrence at full rate. The default peak attributes about 24,799 instructions to `Contact::closed`, only part of the 85,417 above. Test short gates, delayed strikes, release and re-strikes. Include MIDI time so moving work onto note-on cannot pass as a saving.
2. [Scanner](../../b3/line.h#L45). Update all 18 reactive sections at full rate. [The reader](../../b3/scanner.h#L10) normally needs only two of the 19 output voltages. Avoid converting every node back to a ground-referenced tap. Preserve the previous mode and both circuits during a mode change. The output lines account for about 10,113 instructions before any replacement work. Earlier loop unrolling changed samples; do not assume equivalent algebra gives equivalent floats.
3. [Cabinet](../../b3/cabinet.h#L122). Hoist fixed width, balance, drive and mic coefficients only where the actual smoothed state would stay unchanged. A stationary rotor with fixed controls has constant delays, not constant audio: continue history reads, crossover, shading and reflections. A Stop command during braking is not stationary. Do not freeze Direct mode blindly: internal history and phase are needed when returning to Run.

With everything else held at default, Direct, Fast and zero leakage each cost the same **383,093** at block 64. Stop saved just 10 instructions. Switching the scanner off reduced that block to 302,392 but changed the sound. These are diagnostic control changes, not recommended patch edits. The motor speed commands, modulation clocks and wow/flutter speed updates already run once per block.

## How slowly could the mic geometry move?

Recorded the 12 fractional delay positions before conversion to integer indices in the packed ARM plugin, every sample for 57 blocks (7,296 frames). The hooked and unhooked audio hashes matched in each setting. Compared straight lines between measured positions to the actual intermediate positions, offline. This uses known endpoints, not a live predictor. Results are max position error in **samples**, not audio error or a listening test.

| Setting | Every 8 samples | Every 16 | Every 128 |
|---|---:|---:|---:|
| Stopped from startup, fixed controls | 0 | 0 | 0 |
| Slow | 0.000037 | 0.000068 | 0.000749 |
| Fast | 0.000331 | 0.000930 | 0.053531 |
| Fast, width stepped from 0.68 to 0 | 0.076922 | 0.082427 | 0.789742 |

At Fast, holding the delay constant for 16 frames instead of interpolating produced up to **0.320 samples** of error. An 8–16 frame control interval with interpolation and immediate full-rate fallback on edits is worth testing only in a separate sound-tolerance study. It is not bit-exact. Keep delay reads, rotor speed integration, waveform generation, filters, scanner feedback and nonlinear amplifier stages at audio rate.

## Local evidence

Under `build/triad/rate-profile/` in the B3K worktree:

- `symbols.sh`, `symbols.log`: GCC 10.3.1 debug-line build, verified equal .text, .rodata and .data to the release ELF. The emulator ran the release image itself.
- `costs.py`, `profile.json`, `lines-64.json`: per-address attribution at 17 blocks per setting. The default matched the validated rack's B3K counts for all 192 blocks and the stereo hash.
- `bank.py`, `bank.json`, `confirm-hot.py`, `hot-rack.json`: 4,992 bank blocks, 26 distinct audio hashes, worst-case shared-arena confirmation.
- `movement.py`, `movement.json`: register reads for this exact binary; addresses are not portable to another build.
