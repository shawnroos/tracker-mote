# SKAN · Tracker CE

For Tracker+ and Tracker Mini running Community Edition 1.1.0 or later. No firmware change is required.

## First installation

Back up the card. Put the Tracker in Disk Mode. Use the existing `System/Synths` folder. If your card uses only `.system/Synths`, use that instead. Do not create a second system folder.

Merge these files from the SKAN bundle into the existing folders. Copy the engine last. Never replace the whole System folder or overwrite a patch you have edited.

```text
System/Synths/
  Samples/SKAN/SKAN_Bells.wav
  Samples/SKAN/SKAN_Chord.wav
  Samples/SKAN/SKAN_Vox.wav
  Patches/SKAN/                 50 factory patches
  SKAN.psyn
```

Safely eject the drive, exit Disk Mode and restart. Select **SKAN** in the synth list. Load **Ice Choir**, then play a chord.

## Upgrading from MOTE

SKAN is the new name of the ID 78 instrument. Both the former public `MOTE3.psyn` and the single-name ID 78 trial use this ID. **Never load two ID 78 engines together.** A much older `MOTE.psyn` used ID 77. Keep that engine and its bank for songs that need them. A filename alone does not identify the version.

1. Save a backup of your engines, patches, sample folders, workspace and songs off the card. Check the old engine ID. Stop if you cannot identify it.
2. Copy SKAN’s new sample and patch folders. Keep the old WAVs at their original paths if any songs or personal patches still reference them. Copy personal ID 78 patches under unique names into the new patch folder. Do not copy ID 77 patches into SKAN.
3. Move only the old ID 78 engine off the card, then copy `SKAN.psyn`. Leave other engines alone. Eject and restart.
4. Test in a scratch project. Save new sounds under new names. Old engines cannot reproduce the new routing and slicer settings.

## Editor

| Tile | Controls |
| --- | --- |
| Engine | Mode, Load WAV, position and size randomness, jitter |
| Shp | Grain playback or Slice, Repeat, Gate and Direction |
| Osc | Pitch, Fine and grain pitch randomness |
| Filter | Cutoff, Resonance and Key Track |
| FX | Reverb Mix, Decay, Tone, Diffusion, Shimmer and Freeze |
| Mixer | Volume, amplitude modulation and grain stereo spread |
| Env 1 | Attack, Decay, Sustain and Release for **both** envelopes |
| LFO 1 | Rate, Shape, Sync and Retrig for **both** LFOs |

The numbers on Env 1 and LFO 1 are Tracker captions. Seven macro tiles follow the eight sections. One slot stays free. After changing Mode, move to Shp. Leave and reopen Engine if its grain rows still show.

### Grain and Beat Slicer

Grain Free and Grain Retrig use overlapping grains. Beat Slicer divides a sample into 16 regions and repeats the selected region relative to the start of a note. If the WAV has fewer than 48 frames, every slice plays the whole sample. Repeat ranges from 1/2 to 1/32. Gate shortens the slice, not the note’s amplitude envelope. Slice, Repeat and Gate share their settings with Position, Density and Size. A frozen reverb holds audio in memory only.

### Modulation

Find the destination first. Its four signed depths follow the main control. For example, change **Filter → Env 2 > Cutoff** and shape the movement under **Env 1 → Env 2 Attack**. Zero reads **Off** and releases the send. **Full** means both sends on that source are already in use. Clear one before assigning another. A grain-only assignment still occupies a send in Beat Slicer. If an older patch sends the same source to a destination twice, the second depth has a B suffix. Set both depths to zero to free both sends.

Try **Dub Stab**. LFO 1 already controls Cutoff and Amp. Turn **Mixer → LFO 1 > Amp** down to Off. Then increase **Osc → LFO 1 > Pitch** to +1.2 st. Cutoff keeps moving.

**Mixer → Volume** sets the overall output. **Env 1 > Amp** starts at +100% and uses one send. Without a positive envelope on Amp, notes use a short smoothed gate. Voice Sleep is on by default. The six presets that need continuous motion retain it. When assigning macros, choose the named modulation rows, not internal Reserved, Idle policy or legacy assignment fields.

## Samples

Use **Engine → Load WAV** to browse the card. Tracker CE converts stereo to mono and shares its 4 MB sample pool across engines. A missing sample can produce the built-in test tone.

Eight factory sounds use the SKAN WAVs. The other 42 reference WAVs in `System/Synths/Samples/OXIDE/`. Restore those WAVs from the Tracker CE card distribution if needed. They are not bundled with SKAN.
