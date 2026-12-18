# Mote: install on a Polyend Tracker+ or Tracker Mini

Mote is a granular sample synth engine for the Tracker's synth tracks. You load
a sample into its **Source** slot and play it as a texture: clouds, frozen
drones, time-stretched pads, sparse pitched grains.

**Status: built and tested on a desktop only.** The plugin's ARM code has been
run in a CPU emulator behind a replica of the firmware's loader, but nobody has
loaded this build on a real Tracker yet. Back up your card first and read
"If something goes wrong" below.

## Requirements

| | |
| :--- | :--- |
| Device | **Tracker+** or **Tracker Mini**. The original Tracker cannot load `.psyn` engines. |
| Firmware | **Tracker CE 1.1.0 or newer.** 1.1.0 is the first release with SD-card synth plugins. Mote was built against CE source `24e7d401` (after 1.1.1). |
| SD card | A card that already boots CE 1.1.x with its synths, i.e. it has a `System` folder (or a hidden `.system` folder) holding `Synths`, `Fonts`, `Themes` and so on. |
| Space | About 1 MB. |

## What is in the zip

```
INSTALL.md                               this file
LICENSE.txt
CHECKSUMS.sha256
System/Synths/MOTE.psyn                  the engine (about 70 KB)
System/Synths/Samples/MOTE/Mote_Chord.wav    3 demo samples, mono 16-bit 44.1 kHz,
System/Synths/Samples/MOTE/Mote_Vox.wav      synthesized for this release
System/Synths/Samples/MOTE/Mote_Bells.wav
System/Synths/Patches/MOTE/Frozen Drone.patch    5 patches, each loads one of
System/Synths/Patches/MOTE/Reverse Haze.patch    the demo samples
System/Synths/Patches/MOTE/Scatter Cloud.patch
System/Synths/Patches/MOTE/Sparse Stars.patch
System/Synths/Patches/MOTE/Vox Stretch.patch
```

The zip is laid out like the card: its `System` folder goes on top of the
card's `System` folder.

## Two things to get right before copying

**1. Merge, never replace.** The card's `System` folder holds every other
synth, the fonts and the themes. If your file manager asks whether to
*replace* the `System` folder, say no. On macOS, Finder's "Replace" deletes
the existing folder. Use the commands below, or copy the three inner items by
hand.

**2. Check whether your card uses `System` or `.system`.** The firmware looks
for `/System` first and uses the hidden `/.system` only when `/System` does
not exist. If your card has only `.system`, copy Mote's files into
`.system/Synths/...` and do **not** create a `System` folder. A new `/System`
would win, and the Tracker would stop seeing everything in `.system` until you
delete it again.

## Install

1. Back up the card, or at least its `System/Synths` folder.
2. Put the card in your computer (or use the Tracker's USB Storage mode).
3. Copy the files.

   **macOS or Linux, Terminal** (replace `/Volumes/TRACKER` with your card):

   ```sh
   unzip -n Mote-0.1.0.zip 'System/*' -d /Volumes/TRACKER
   ```

   `unzip` merges into the existing `System` folder; `-n` never overwrites a
   file that is already there. For a card that uses `.system`:

   ```sh
   unzip -n Mote-0.1.0.zip 'System/*' -d /tmp/mote
   cp -R /tmp/mote/System/Synths/. /Volumes/TRACKER/.system/Synths/
   ```

   **Windows:** extract the zip, then drag the extracted `System` folder onto
   the card. Explorer asks to merge folders with the same name; confirm.

   **By hand, any system:** copy `MOTE.psyn` into the card's `System/Synths/`,
   the `MOTE` folder from `Samples` into `System/Synths/Samples/`, and the
   `MOTE` folder from `Patches` into `System/Synths/Patches/`.

4. Check the result on the card:

   ```
   System/Synths/MOTE.psyn
   System/Synths/Samples/MOTE/Mote_Bells.wav  Mote_Chord.wav  Mote_Vox.wav
   System/Synths/Patches/MOTE/   (5 .patch files)
   ```

   `MOTE.psyn` must sit directly in `Synths`, next to `ACD.psyn`, `OXIDE.psyn`
   and the others, not in a subfolder.
5. Eject the card properly, put it in the Tracker, switch on.

Updating later: delete the old `MOTE.psyn` first, or use `unzip -o`.

## First sound

The labels below are taken from the firmware's source; the screens themselves
have not been seen with Mote on them.

1. Select one of the three synth instruments (they come after the sample and
   MIDI instruments).
2. Open its instrument parameters. Set **Model** to `MOTE` (engines are listed
   alphabetically, so it sits between `FAT` and `OXIDE`).
3. Play a note. With nothing loaded in the Source slot, Mote plays a built-in
   tone through its grain engine (middle C, 261.6 Hz, on MIDI note 60). Hearing
   it means the engine loaded and runs.
4. Set **Polyphony** as you like: 1 to 4 voices.
5. Press **Load** and pick a patch from `Patches/MOTE`, for example
   `Frozen Drone`. The patch loads its sample; play a chord.

## Loading your own sample

1. In the instrument parameters press **Edit** to open the Patch Editor.
2. Open the first tile (**Osc**).
3. The first row is **Source**. Select it and press **Load WAV**. The browser
   opens in `System/Synths/Samples/MOTE/`; any `.wav` on the card can be
   chosen. Turning the jog wheel on the Source row steps through the files in
   that folder directly.

Samples: mono or stereo WAV, 8/16/24/32-bit PCM or 32-bit float, any sample
rate (Mote compensates for it). The firmware converts stereo to mono. All synth
engines share one 4 MB sample pool, about 47 seconds of mono audio in total,
so short samples are best: 1 to 10 seconds is plenty for granular work.

The played note transposes the grains: **MIDI note 60 plays the sample at its
original pitch.** The Tracker's screen shows that note as C5 (its note names
run one octave above the MIDI convention; the firmware relabels its drum
engine's "C4" as "C5" on the Tracker for the same reason).

To tell Mote a sample's own root note, end the file name with
`_<note><octave>` in the MIDI convention, where `C4` is note 60: for example
`Cello_A2.wav` for a sample that sounds the A below the C below middle C.

## Parameters

The Patch Editor shows five tiles for Mote's pages and six macro tiles below.

**Osc** (page "Grain Oscillator")

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Source | sample slot | The sample the grains are read from. |
| Position | 0 to 100 % | Where in the sample grains start. |
| Size | 8 ms to 4 s | Length of each grain. |
| Density | 0.25 to 120 Hz | Grains started per second. |
| Pitch | -24 to +24 st | Transposition in semitones. |
| Fine | -100 to +100 ct | Fine tuning in cents. |
| Texture | 0 to 100 | Grain envelope shape: Box (hard edges), Decay (percussive), Bell (smooth), Swell (reversed attack). |

**Mod** (page "Modulation")

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Pos Random | 0 to 100 % | Scatters each grain's start position. 100 % uses the whole sample. |
| Size Random | 0 to 100 % | Randomizes each grain's length. |
| Pitch Random | 0 to 24 st | Random detune per grain, up to two octaves either way. |
| Jitter | 0 to 100 % | 0 % starts grains at an even rate, 100 % at random intervals. |
| Stereo Spread | 0 to 100 % | Random left/right placement per grain. |
| Scan | -200 to +200 % | Moves Position through the sample while a note is held. +100 % is normal playback speed (time-stretching when the note is transposed), 0 is "Frozen", negative runs backwards. It wraps at the ends. |

**Filter**

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Cutoff | 40 Hz to 16 kHz | 12 dB/octave low-pass. Fully up shows "Off" and bypasses the filter. |
| Resonance | 0 to 100 % | Emphasis at the cutoff. |
| Key Track | 0 to 100 % | How much the cutoff follows the played note (centred on MIDI note 60). |

**Amp Env**: Amp Attack, Amp Decay, Amp Sustain, Amp Release.

**Voice**

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Trigger | Free, Retrig | Retrig: every note restarts the grain clock and the Scan position, so a grain sounds at once. Free: clock and scan keep running across notes. |
| Direction | Forward, Reverse, Both | Grain playback direction. Both picks at random per grain. |
| Volume | 0 to 200 % | Output level of the voice. |
| Voice Sleep | On, Off | Added by the firmware. On (default) lets silent voices use no CPU. |

**Macros:** Position, Scatter, Cloud, Filter, Shimmer, Bloom.

In the Patch Editor, hold **Shift** to turn **Init** into **Randomize**. Mote's
randomizer leaves Pitch, Fine, Trigger and Volume alone.

## CPU

Each voice plays up to 12 grains at once. At high Density with long Size,
four voices cost about 1.2 times what eight voices of the stock `OXIDE` engine
cost (measured by instruction count in the emulator, not on a device). If the
audio crackles in a busy project, lower Polyphony, Density or Size.

## Uninstall

Delete from the card:

```
System/Synths/MOTE.psyn
System/Synths/Samples/MOTE/
System/Synths/Patches/MOTE/
```

Projects that used Mote keep their notes; the synth instrument falls back to
another engine. Nothing else on the card is touched by this package.

## If something goes wrong

**`MOTE` is not in the Model list**

- The file must be at `System/Synths/MOTE.psyn` (or `.system/Synths/MOTE.psyn`
  on a card without a `System` folder), not in a subfolder, and not renamed.
- The firmware must be Tracker CE 1.1.0 or newer on a Tracker+ or Mini.
- Power the Tracker off and on.
- Compare the file with `CHECKSUMS.sha256` (`shasum -a 256 MOTE.psyn`). A card
  copy that was not ejected properly can be truncated.
- If the firmware warns that the SD content is missing or outdated, or all the
  other engines are gone too, the card has ended up with both `System` and
  `.system`: see point 2 above.

**The Source slot is empty**

A new (Init) patch has no sample: that is intended, and Mote plays its built-in
tone. Select Source and press **Load WAV**. If a factory patch shows its sample
as missing, the files in `System/Synths/Samples/MOTE/` were not copied.

**Silence**

- Check Polyphony is at least 1 and the instrument's Gain and Volume are up.
- Amp Sustain at 0 % with a short Amp Decay gives a short blip only.
- Cutoff very low removes most of the sound.
- With Trigger set to Free and a low Density, the first grain can take up to
  1 / Density seconds to arrive.
- Loading another sample while a note is held mutes that note until the new
  sample has loaded.
- A WAV the firmware cannot read ("Invalid WAV file") leaves the slot empty.

**Crackling or the Tracker becomes sluggish** when Mote plays: lower Polyphony,
Density or Size, and please report it; CPU cost has only been estimated.

**The Tracker freezes or does not boot with Mote on the card**

Remove the card, delete `System/Synths/MOTE.psyn` on a computer, and boot
again. Engines are loaded from the card at every boot and nothing is written
to the Tracker itself, so removing the file undoes the install completely.
Then please report what you did just before.

## Licence

MIT. See `LICENSE.txt`. The grain engine is adapted from open-source DSP code
by Émilie Gillet (MIT licence); Mote is not affiliated with or endorsed by its
original author or by Polyend.
