# TINES: three independent notes on Tracker CE

The Human M1 plugin now peaks at **109,219 ARM instructions per 128-frame block**, down from 113,071 (−3,852, **−3.41%**). The two-note comparison fell from 80,899 to 78,331 (−3.17%). Every measured block improved. There was no numeric target or reported crash.

These are Unicorn Cortex-M7 Thumb basic-block instruction estimates, not cycles, a hardware deadline test or proof that the three instruments fit together. The stock eight-voice limit leaves **five** for B3K and BOW if TINES uses three.

## Shared benchmark

| Phase (peak block) | Original 3 | Final 3 | Original 2 | Final 2 | Final 3 / 2 including MIDI and activity |
|---|---:|---:|---:|---:|---:|
| Attack (0) | 107,567 | 103,715 | 77,841 | 75,273 | 106,346 / 77,024 |
| Held (65) | 103,777 | 99,925 | 74,705 | 72,137 | 99,955 / 72,157 |
| Retrigger (64) | 107,277 | 105,045 | 77,605 | 76,117 | 107,677 / 77,798 |
| Release (133) | 113,071 | 109,219 | 80,899 | 78,331 | 109,249 / 78,351 |

Default patch, 44,100 Hz, 120 BPM, 128 frames, velocity 100. Start MIDI 48/55/64 on independent voices before block 0. Release all three before pressing 50/57/65 at block 64 so the SDK does not restore held keys. Release at 128 and render through 191. Two voices use the two lower notes. Held includes 1–63 and 65–127. First hold alone peaks at 99,917 / 72,129. Settled holds (9–63, 73–127) peak at 81,871 / 60,101. Full means: 92,625 / 67,274.

Counts include active renders plus one voice-zero stereo post pass after a float32 sum, excluding host costs. At block 133 the final split is 3 × 30,888 + 16,555. The third note adds 30,888 there. Align the three instruments' traces by block before considering any two-voice trade. If margin is still tight, profile the release loop on hardware. Do not shorten tails to meet an instruction target.

## Changes and evidence

- **Graph, e034496:** One pre-effects channel already contains the mono signal. Copy it instead of averaging two identical channels. Forecast up to ~3,000 fewer instructions. Measured 113,071 → 111,901 (−1,170) versus 82e4be2.
- **Retrigger, d3e611d:** Run the crossfade only while active and save the last output once per block. Forecast ~2,300 fewer; measured 111,901 → 109,219 (−2,682) versus e034496. About seven instructions per sample per voice rather than six. All 192 blocks improved, including the crossfade block. No change to hammer, resonator, damper or effects equations.
- **Not kept:** Buffer alias hints produced identical bytes. Specializing the idle effects loop got to 104,339 but changed voice samples, so it failed the exact-match gate. No effects edits remain.

The two initial forced builds had zero spread. Both retained reductions exceeded the absolute 0.02-instruction threshold (one whole instruction in practice). The graph comparison used two reference runs and one candidate; the next comparison used one per side. Fresh paired rebuilds of 82e4be2 and d3e611d confirmed the overall gain by measurement, one run each. Both images, summaries and all four count arrays matched their prior runs. No separate performance holdout: this benchmark selected and reported the gains. No per-case regression list was configured.

- Source 82e4be2 rebuilt exactly as the archived System/Synths/TINES.psyn (SHA-256 `eb05baa4c6ba32103248fe8b146297dba88644875154360954b155ce29536b11`). The graph-only image was `380a593c4b325b48e54d1beb817bb31d6e72017066e7674ed3d2f38f1ec09efc`. Final: `1fb941b3042cd872a1d9cc22cbb140960a2618cb9c9ffb19b44d57d53d1fafa6`.
- Default voice and stereo float samples and metadata matched the archive exactly. Finite, below full scale; peak / RMS 0.48035 / 0.15544 (three) and 0.37820 / 0.12935 (two). All pitches passed period checks. Voices slept by blocks 278 / 261 / 249 in an uncounted follow-up. No forbidden calls or audio allocations.
- All 24 source bank base settings produced identical voice and post audio and sampled graph traces in a separate 96-block three-voice probe, including middle-note release and replacement, live control edits, wet effects and selected Human settings. These are callback tests, not physical controls or a card load. Host ASan/UBSan tests and packed Human M1 smoke passed for both kept changes, including 98 params, legacy upgrade, 36 signed sends, pedals and four-voice behavior. No patch format, macro, type ID (711) or default/max voice count (4) change.
- Bytes: packed 67,244 → 67,324; RAM image 65,248 → 65,328; arena 85,600 → 85,696 for three, 79,360 → 79,456 for two. High water 85,696 / 81,600. Audio stack unchanged at 212 bytes.

## Reproduce locally at 8e1e34a

The commands below apply only to that revision. The [current benchmark](tines-precision-report.md) replaces both scripts with one renderer and an optional `--exact` check.

From the worktree root with the existing Tracker venv, GCC Arm 10.3, Downloads/tracker-ce-src SDK and pinned Factory-boot-20261222-203652/before.zip:

```sh
bash ~/.claude/tools/agent-slot/slot.sh heavy "cd '$PWD' && ~/projects/Tracker/.venv/bin/python -B tines/triad.py && ~/projects/Tracker/.venv/bin/python -B tines/triad_bank.py"
```

Check `matches_reference: 1` in the JSON. The bank comparison expects an image different from the archive. In `build/triad/`, use `blocks.json` (three) and `blocks-2.json` (two), each 192 integers. Use `callbacks*.json` **instead** if including MIDI and activity. See `detail*.json` for the components and `summary.json` for audio and memory.

Four-trial limit reached after 42m27s through the fourth decision, 55m37s including paired confirmation and machine waits. Two kept, one inconclusive, one rejected for audio mismatch. Not selected: 0; censored, deferred, errors and measured timeouts: 0. An initial slot wait timed out before any experiment ran. No workers, judge or paid service calls ($0 additional); interactive session cost unknown. Local log: `.context/compound-engineering/ce-optimize/tines-triad/experiment-log.yaml`.
