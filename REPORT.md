# SKAN 0.4.0 verification

The default build produces `SKAN.psyn` for Tracker CE, type ID 78. The verified image is 101,680 bytes. Its SHA-256 is `4c84e891df159d9942c85f17ece3937326ff02eb10195979b8edbd94c383b469`.

The installed two-mode predecessor and SKAN differed only at offsets 12–15, 20–23 and 44–47: the code name, display name and patch folder. No executable, sample or DSP changes were necessary for the rename.

## Checks

- **Bank:** 50 factory patches matched the 0.3.1 reference audio byte for byte over 192 stereo ARM blocks per sound. The release check extracted the ZIP, resolved eight bundled WAV references and 42 OXIDE references, and played each patch as a four-note chord.
- **Editor:** eight native section icons plus seven macro tiles. Tests exercised 96 mode changes on a held note. Suppressing the metadata rebuild made the stale-row control fail as expected.
- **Modulation:** all 60 source/destination combinations matched the former routing controls. Tests covered 54 existing depth modifiers, rejection of a third send, freeing a slot, changes across modes and a 118-value save decoded with CE's own decoder. Reload produced the same audio over 200 blocks.
- **Sleep:** the six continuous-phase sounds matched the old engine across rests; forcing sleep changed all six. The other 44 factory sounds default to sleep.
- **Slices:** repeat intervals measured 11,025, 7,350, 2,646 and 14,700 samples at 120 BPM (1/8), 90 BPM (1/16), 125 BPM (1/32) and 180 BPM (1/4). Short, stereo, swapped and removed samples passed guarded playback checks.

These results come from the ARM emulator and native tests. They do not establish the timing of physical screen updates or guarantee glitch-free mode switching on hardware. See [build instructions](REFERENCE.md#build) and the [historical verification report](docs/legacy/REPORT.md).
