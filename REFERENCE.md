# SKAN engineering reference

## Build

Use a full clone with Git, make, Python 3 and Clang. On Apple Silicon the pinned x86_64 compiler needs Rosetta 2. On Linux supply GNU Arm Embedded 10.3-2021.10 with `TOOLCHAIN=`.

```sh
./dependencies.sh
make                  # build/SKAN.psyn
make check            # ARM, native, bank and editor checks
make release          # dist/SKAN-0.4.0.zip, validated after extraction
make verify           # also run the historical regression and preset suites
```

Run `make skan-presets` for the 42 CE-sample performances and modulation comparisons in `host/out/skan/index.html`. The historical engines produced as test inputs are not installation candidates. Use only the files in the SKAN bundle.

## Engine and saved sounds

The [Tracker adapter](src/skan.cpp) exposes **SKAN** as its code name, display name and patch folder. The fixed Tracker type ID is **78**. The 0.3 bank remains loadable by position, not by the filename. The original ID 77 format is separate.

| IDs | Contract |
| --- | --- |
| 0–21 | Grain, filter, reverb and voice controls. Mode at 19 extends the former Trigger choices with Beat Slicer (2). |
| 22–53 | Two LFOs and two envelopes. Each group retains its four settings and two destination/depth pairs. |
| 54–55 | Shimmer and Freeze |
| 56 | Saved sleep policy. Old Off settings keep free-running LFOs active during rests. |
| 57–116 | Four banks of 15 zero-default depths for new destinations |
| 117 | Firmware sleep switch, injected from the 3×3 Voice subsection, absent from the Tracker grid |

The [editor](src/skan_editor.h) maps an existing destination to its original depth ID so macro assignments survive. [Direct routing](src/direct_controls.h) limits each source to two sends. The default Env 1 amplitude route uses one. A source at capacity rejects a third assignment. Depth rows are ordered Env 1, Env 2, LFO 1, LFO 2. If both legacy sends share a target, the second appears directly below the first with a B suffix.

[Beat Slicer](src/dsp/beat_slice.h) reads a shared sample without allocating. Mode invalidates metadata. The editor caches the selected rows, so navigate to another tile to refresh them. The [shared stereo effect](src/dsp/skan_reverb.h) runs once per part after summation. Freeze closes the input to the tank but leaves the dry path playable.

[Bank generation](tools/skan_bank.py) maps the original three WAV filenames and eight references into SKAN. The factory bank ships the 57-value source format; new saves have 118 values. See [installation and migration](INSTALL.md) and [test coverage](REPORT.md).

## Pinned sources

| Source | Commit | Used for |
| :--- | :--- | :--- |
| [polyend/tracker-ce](https://github.com/polyend/tracker-ce) | `24e7d401c815c6336936ddaae8dbd4f7a5e30388` | SDK headers, linker script, `psyn_builder.py`, loader and serializer source, factory engines and patches as test baselines, and the 13 `OXIDE` samples the presets play (read in place for the tests, not redistributed) |
| [pichenettes/eurorack](https://github.com/pichenettes/eurorack) (`beads/`) | `f4cfa7697095a28d292bff758beb51deb49b5a86` | source of the grain DSP in `src/dsp/` |
| [pichenettes/stmlib](https://github.com/pichenettes/stmlib) | `d18def816c51d1da0c108236928b2bbd25c17481` | `SmoothStep`, random number constants |
| GNU Arm Embedded Toolchain | 10.3-2021.10, macOS archive SHA-256 `fb613dacb25149f140f73fe9ff6c380bb43328e6bf813473986e9127e2bc283b` | compiler |

Nothing under `third_party/` is modified. The files SKAN needs from Beads were
copied into `src/dsp/` with their MIT headers and a note of what changed.

## Attribution

SKAN's grain engine is derived from the granular DSP of **Beads**, a Eurorack
module by **Mutable Instruments**, Copyright 2017 Émilie Gillet, released under
the MIT License (`pichenettes/eurorack`, `beads/dsp/`). Utility code comes from
**stmlib**, Copyright 2012 Émilie Gillet, MIT License. Each adapted file in `src/dsp/`
carries the original notice and lists its changes.

The plugin is built with the **Polyend Tracker CE** synth plugin SDK, Copyright
2020-2026 Polyend Sp. z o.o. and Polyend Tracker Community Edition
Contributors, MIT License; `src/skan.cpp` follows the structure of the SDK's
`OXIDE` reference engine.

The stereo reverb adapts Tracker CE’s `ReverbModelMutable.h` by Émilie Gillet, with the Polyverb adaptation by Wojciech Jakóbczyk. SKAN adds octave feedback and Freeze.

SKAN is an independent work. It is not affiliated with, endorsed by, or
supported by Mutable Instruments, Émilie Gillet or Polyend, and it does not use
their names in the plugin, its display strings or its folders.

See the [MIT license](LICENSE).

[268 more lines in file. Use offset=85 to continue.]
