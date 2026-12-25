# BOW: stereo output loop

No engine change. Both trials improved all 80 screened presets but missed the 1% minimum. The retained build remains `0c971e4` (source baseline `e2df655`): **428,274 → 428,274** packed ARM instructions, 0 saved this round, still 25.49% below the archived build's 574,816. These are emulator counts, not Tracker+ CPU measurements.

The fresh debug build reproduced the packed ARM text and accounted for all 294,797 instructions on Init block 77 and 428,274 on Broken Orbit block 15. The mixer stored the most recent dry stereo pair every frame, although only the final pair survives until the next note. The render loop separately checked the chunk and host buffer ends. Both trials targeted this work without changing the sample-level sleep test.

| Standalone trial vs 428,274 | Estimated saving | Peak | Saved | Short of 4,283 |
|---|---:|---:|---:|---:|
| Local carry, final pair only, unity fade path, one chunk end | 4,200–5,400 | 424,065 | 4,209 (0.983%) | 74 |
| Same approach, two-frame unrolling and fixed full-chunk length | 4,500–5,100 | 424,137 | 4,137 (0.966%) | 146 |

The first estimate held at its low end. The second missed: pairing cost 72 more instructions than the first variant. The peak stayed at block 15. Both matched stereo and individual voice hashes, improved peak, attack, change and release on every screen, and passed the Init and Broken Orbit full-tail comparisons. Each ran once. Neither qualified for a second run, rack testing or the remaining acceptance checks. Both were reverted. The agreed two-miss rule stopped this line of investigation, not the time limit.

A clean archive rebuild reproduced the retained binary and the complete bank and tail measurements byte for byte. Three earlier baseline measurements and the fresh replay had zero spread. The integrated decision found zero delta. No independent holdout, device test or card change. Short screens may miss later peaks. If work resumes, profile the bow contact and delay paths separately rather than assuming further mixer unrolling will pay off.

Through confirmation: 10m 13s elapsed, 2m 40s waiting, 7m 33s active. Two inconclusive, zero kept, no other outcomes. One serial worker, no paid tools or judges ($0); session billing unavailable.

Evidence: `.context/compound-engineering/ce-optimize/bow-core/experiment-log.yaml` and `build/bow-core/` (`map15.log`, `trial1.log`, `trial2.log`, `t1/changes.diff`, `t2/changes.diff`, `restored.log`, `restored/decision.json`). Verified image: `build/bow-flow/t5/BOW.psyn`, SHA-256 `89a6a19e342df2c29e46d0fc0ed11f6772bb74051088aef39777de457666e038`.
