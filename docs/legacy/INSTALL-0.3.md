> Archived for SKAN compatibility tests. For the current instrument, see the [SKAN guide](../../INSTALL.md).

# Mote 3 • Tracker+ / Tracker Mini

Mote 3 is the instrument in Mote 0.3.1. It needs Tracker Community Edition 1.1.0 or later. It does not run on the original Tracker. No firmware changes are needed on a compatible CE installation.

## Already using Mote 3?

The engine and all 44 earlier patches are unchanged. Extract `Mote-0.3.1-patches.zip` to a temporary folder. Copy only the six new files into your existing `System/Synths/Patches/MOTE3` folder (or the equivalent under `.system`). Skip any name already in use. Do not replace the folder or reinstall the engine.

- **Dub Stab**: Play offbeat chords. The filter closes quickly while the room rings out.
- **Cane Flute**: A breathy attack with a light plate tail. Turn Breath to lengthen the attack noise.
- **Rosewood**: A hollow mallet with short, bright reflections.
- **Glass Canon**: Hold one note. Two tempo-synced LFOs build a pattern under octave shimmer.
- **Undertow**: Low reverse strings with a bright, sustained wash. Engage Freeze after the pitch falls.
- **Morse Choir**: Short vocal pulses over a continuous tail. Turn Signal to bring the rhythm forward.

Each starts with reverb on and Freeze set to Live. Use Halo to raise the mix, decay and shimmer together.

## First installation

1. Back up the card. Connect in disk mode. Find the existing `System/Synths` folder (some cards use `.system/Synths`). Use the one your other engines use. Do not create a second system folder.
2. Extract `Mote-0.3.1.zip` **to a temporary folder**, not directly onto the card. Compare the extracted files with `CHECKSUMS.sha256`.
3. In the extracted `System/Synths`, copy `Samples/MOTE3` and `Patches/MOTE3` into the matching folders on the card. Copy `MOTE3.psyn` into `Synths` last. Do not replace the system, synth, patch or sample folders. Stop if those MOTE3 files already exist or another third-party engine uses Tracker type ID 78.
4. Safely eject the card and restart the Tracker. Choose **Mote 3** on a synth track. Try **Pocket Bass**, **Felt Piano** or **Ice Choir**. Start with one part and the default two voices. The effect is shared across voices, but every additional part uses its own memory and processing time.

Keep `MOTE.psyn` (ID 77) and its folders for older songs. This is a separate engine, not a replacement. The control order changed. Do not rename or move patches between engines. The new bank includes new versions of all 28 old factory sounds. To uninstall, first save any custom sounds and check that songs no longer need Mote 3. Remove only `MOTE3.psyn`, `Patches/MOTE3` and `Samples/MOTE3`.

## Play your samples

Go to **Patch Editor → Samples → Load WAV**. Use the parent folder entry to reach the card root, then open your own sample folder. The three included WAVs are starting points. Save the patch and keep the WAV where it is. The sample path is a reference, not an embedded copy.

The CE browser accepts PCM WAVs (8/16/24/32-bit) or 32-bit float WAVs. Stereo is converted to mono. The shared 4 MB sample pool holds about 47 seconds of mono at 44.1 kHz across engines. MIDI 60 (C5 on Tracker) plays the original pitch.

42 patches use the 13 WAVs in `Samples/OXIDE` supplied with Tracker CE. The archive doesn't redistribute those WAVs. If many presets play the same test tone, check the OXIDE folder or select a WAV manually.

## Freeze a chord

1. Load **Ice Choir**. Hold a chord for two or three seconds so the octave builds.
2. Open **Reverb** and change **Freeze** from **Live** to **Hold**. Release the chord. Play a melody. Its dry sound stays separate from the held chord.
3. Return to **Live** to let the tail decay and admit new notes. Reduce **Decay** for a faster exit. If you freeze an empty reverb, it holds silence. If Mix is at 100%, only the held sound is audible.

**Reverb Mix** crossfades between the original part and the stereo effect. **Shimmer** feeds an octave up into the tail. Try 15–30% on keys, 60–90% for bright clouds. **Decay** sets feedback, **Tone** sets brightness, and **Diffusion** sets how densely reflections blend. Freeze holds the sound already in the tank, rather than adding octaves indefinitely. It is not a recording saved with the patch. Reset clears the tank. With Freeze off, turning Mix down to zero clears and bypasses the effect.

## Shape a sound

**Env 1 → Dest A** starts at **Amp**, depth +100%. Its attack, decay, sustain and release shape the note. Each of the two envelopes and two LFOs has two destinations, A and B, with separate signed depths. Off disables a route. Positive envelope depths on Amp shape the gate, negative depths duck it. If neither envelope positively drives Amp, notes use a short fade at each edge. An LFO on Amp adds tremolo. A positive envelope releases after note-off; Freeze can continue after the voice stops.

Try **Env 1 B → Cutoff** with the base cutoff below maximum. Set **LFO 1 A → Fine** to +8% and **B → Stereo Spread** to +20%. The full list is Position, Size, Texture, Pitch, Density, Fine, Pos Random, Size Random, Pitch Random, Jitter, Stereo Spread, Scan, Cutoff, Resonance and Amp. Pitch depth is ±24 semitones, Fine is ±100 cents. Set Voice Sleep Off for free-running LFOs to keep moving during silence.

## Other Mote 3 sounds

- **Everyday:** Round Sub, Pocket Bass, Felt Piano, Drawbars, String Section, Soft Brass, Ribbon Lead, Nylon Pick.
- **Experiments:** Ice Choir, Clockwork Rain, Rust Cathedral, Broken Radio, Orbit Fifths, Tape Reverse, Pixel Harp, Low Gravity.

These are synthesized interpretations, not acoustic sample libraries. All start with Freeze off. The six performance macros include a character control for each new sound, plus Shade, Rush, Unison, Swell and Halo. Halo raises the wet mix, decay and octave feedback together.
