# Building MOTE FX

From the repository root on macOS with Xcode command-line tools and Python 3:

```sh
./dependencies.sh
make emu-deps
.venv/bin/python fx/build.py
```

The FX build does not need a synth binary, a firmware image or a mounted SD card. It uses the pinned Tracker CE header (the same ABI, loader, process loop, editor and paths as CE v1.1.1), GNU Arm Embedded 10.3, Clang and Unicorn. Override the Arm tool prefix with TOOLCHAIN or the native compiler with HOST_CXX.

The build checks the temporary archive before replacing **dist/MOTE-FX.zip**. **build/fx/Seeded.wav** contains four excerpts from emulated ARM runs on CE's Morph_PluckToDrone sample: Broken Radio at 0:00, Loose Bolts at 0:03, Sunken Fifths at 0:05, Ghost Track at 0:08. The additions archive **dist/MOTE-FX-48-presets.zip** contains only the new preset paths. **build/fx/New-Presets.wav** pairs two new sounds per effect: Bass Bloom (0:00), Fireflies (0:03), Low Answer (0:06), Clock Gremlins (0:08), Cross Court (0:10), Fifth Lantern (0:13), Vocal Plate (0:16) and Orbiting Ice (0:19). Both demos stay local, outside the ZIPs.

## SLURRY add-on

With the same dependencies, run `.venv/bin/python fx/build_slurry.py` separately. This stages **dist/SLURRY.zip**, runs the native sanitizer suite and loads the staged binary and all presets in the ARM emulator before replacing the add-on ZIP. It leaves both four-effect archives alone. The standalone binary is in **build/fx/SLURRY/SLURRY.ptfx**.

**build/fx/SLURRY.wav** plays a one-second excerpt of the dry OXIDE pluck, then Shoegaze, Glass Sky, Suspended, Split Atom, Sea Legs and Inside Out from the ARM runs. See [SLURRY.md](SLURRY.md) for the control layout and installation. For device checks use Mix 0 for bypass (there is no Vary), compare Seed 0 and 1, and try a 16-voice stack. No preset requests extra frames.

## ABI and tests

- The loader cannot relocate absolute addresses. Link at two origins and reject different bytes. Store the three entry offsets, scratch size and trailing BSS size in the 472-byte PTFX v1 header. List offsets address strings within the loaded code. Target IMX only (Tracker+ and Mini).
- bank.py defines the twelve positional parameters per module. Preserve their order and meanings when changing presets. CE compares the preset's pluginFile with the effect basename, and finds its folder via display_name. The PTFP v1 header has two alignment bytes before its 12 floats.
- CE clears scratch, runs init, then replays all parameters before rendering. Tail length must also be advertised during editing. Input channel pointers are null for appended audio. The processors retain history in scratch, never in a host block.
- test.cpp runs the native entry points under ASan and UBSan. arm_test.py reads the ZIP independently of the compiler ELF, maps the binaries into a Cortex-M7 emulator, and calls the entry points with planar buffers, hard-float parameters and the host tail callback. It compares manual and seeded passes, block splits, bypass and reset. Signal probes check transposition, repeat timing, ping-pong and hold. It renders all 64 presets through their full tails and compares level-normalized stereo excerpts against the dry input and other presets in each effect.

## Compatibility gates

The v1 baseline is commit f18aaf7. factory.py checks the saved control positions and menu order independently of bank.py. It pins paths and bytes for the original 16 and the 48 additions separately, then compares full stereo ARM audio for each bank against the pinned compiler's renders. A change to a preset, compiler or DSP can move a digest: inspect the difference before accepting it. Do not regenerate baselines as part of a build.

Granular and Slicer fork their event streams at the v1 draw positions. Keep those positions and the order of the existing knob draws fixed. The stereo checks also send sound to one channel at a time. The short-grain checks cover reverse and upward shifts at full mix with no tail, including a one-frame attack.

The build stages both ZIPs. If the second rename fails, it rolls back the first. This does not protect against a power loss between renames.

## Device check

On a sample copy, load a preset, change Seed, preview twice and apply. Check the result and undo. Save and reload the preset, then try Vary 0. Check one mono and one stereo input, a partial selection, a short one-shot, a loop at the entered BPM, and a long frozen tail. Confirm the selected region, sample length, memory use and processing time on hardware. Emulation cannot verify the physical editor or its speed.
