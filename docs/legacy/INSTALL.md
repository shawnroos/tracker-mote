> Archived for SKAN compatibility tests. For the current instrument, see the [SKAN guide](../../INSTALL.md).

# Mote: install on a Polyend Tracker+ or Tracker Mini

Mote is a granular sample synth engine for the Tracker's synth tracks. You load
a sample into its **Source** slot and play it as a texture: clouds, frozen
drones, time-stretched pads, sparse pitched grains.

**Version 0.2.2** reorganizes the engine without changing the controls or
patch format. It includes all 28 patches from 0.2.1. The 20 newest presets
play the samples that Tracker CE itself ships for its `OXIDE` engine;
see [Presets](#presets) for the list and for what they need on the card. If
you already have Mote on your card, go to
[Updating an existing installation](#updating-an-existing-installation).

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
| CE SD-card content | For the 20 presets: the 13 samples in `System/Synths/Samples/OXIDE/` that come with the Tracker CE SD-card content. A card set up for CE has them. Mote does not ship or change them. Without them the presets load but play Mote's built-in tone; see [Presets](#presets). |
| Space | About 1 MB. |

## What is in the zip

```
INSTALL.md                               this file
LICENSE.txt
CHECKSUMS.sha256
System/Synths/MOTE.psyn                  the engine (about 90 KB)
System/Synths/Samples/MOTE/Mote_Chord.wav    3 demo samples, mono 16-bit 44.1 kHz,
System/Synths/Samples/MOTE/Mote_Vox.wav      synthesized for this release
System/Synths/Samples/MOTE/Mote_Bells.wav
System/Synths/Patches/MOTE/Frozen Drone.patch    8 patches that each load one
System/Synths/Patches/MOTE/Reverse Haze.patch    of the demo samples. These five
System/Synths/Patches/MOTE/Scatter Cloud.patch   are the 0.1.0 files, unchanged.
System/Synths/Patches/MOTE/Sparse Stars.patch
System/Synths/Patches/MOTE/Vox Stretch.patch
System/Synths/Patches/MOTE/Pluck Bloom.patch     from 0.2.0, unchanged: these three
System/Synths/Patches/MOTE/Tempo Stutter.patch   use the LFOs and the modulation
System/Synths/Patches/MOTE/Tide Drift.patch      envelopes
System/Synths/Patches/MOTE/<20 more>.patch       new in 0.2.1: the presets listed
                                                 under "Presets". They load samples
                                                 from Samples/OXIDE/, which are not
                                                 in this zip
```

The zip uses `System/Synths`. On the card, use the existing `System/Synths`
or `.system/Synths` folder for every step, including updates and removal.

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

1. Back up the card, including the existing `Synths` folder.
2. Put the card in your computer (or use the Tracker's USB Storage mode).
3. Copy the files.

   **macOS or Linux, Terminal** (replace `/Volumes/TRACKER` with your card):

   ```sh
   unzip -n Mote-0.2.2.zip 'System/*' -d /Volumes/TRACKER
   ```

   `unzip` merges into the existing `System` folder; `-n` never overwrites a
   file that is already there. For a card that uses `.system`:

   ```sh
   unzip -n Mote-0.2.2.zip 'System/*' -d /tmp/mote
   cp -Rn /tmp/mote/System/Synths/. /Volumes/TRACKER/.system/Synths/
   ```

   (`cp -n` does not overwrite either.)

   **Windows or manual installation:** extract the zip on your computer.
   In Explorer, enable **View → Show → Hidden items** if necessary.
   Open the card's existing `System/Synths` or `.system/Synths` folder.
   From the extracted `System/Synths`, copy `Samples/MOTE` into its
   `Samples` folder and `Patches/MOTE` into its `Patches` folder. Skip
   existing files. Copy `MOTE.psyn` into `Synths` last. Do not copy the
   top-level `System` folder.

4. Check these paths on the card. Substitute `.system` for `System` if that
   is the folder your card uses:

   ```
   System/Synths/MOTE.psyn
   System/Synths/Samples/MOTE/Mote_Bells.wav  Mote_Chord.wav  Mote_Vox.wav
   System/Synths/Patches/MOTE/   (28 .patch files)
   System/Synths/Samples/OXIDE/  (already there: 13 .wav files of Tracker CE)
   ```

   `MOTE.psyn` must sit directly in `Synths`, next to `ACD.psyn`, `OXIDE.psyn`
   and the others, not in a subfolder.
5. If you copied with Finder or another file manager on a Mac, remove the
   hidden `._` files macOS adds on the card, or the Tracker lists every patch
   twice. Run only the command for the folder you used:

   - `System`: `dot_clean -m /Volumes/TRACKER/System/Synths/Patches/MOTE`
   - `.system`: `dot_clean -m /Volumes/TRACKER/.system/Synths/Patches/MOTE`

   The `unzip` commands above do not create these files.
6. Eject the card properly, put it in the Tracker, switch on.

## Updating an existing installation

From 0.2.1, only the engine changes. From 0.2.0, you also get the 20 presets.
From 0.1.0, you also get modulation and three more patches.
Everything in `Samples/MOTE` and `Patches/MOTE` may hold
your own work, including patches you saved over a factory name, so the
commands replace the engine and nothing else, and only *add* the samples and
patches that are not on the card yet.

**macOS or Linux, Terminal** (replace `/Volumes/TRACKER` with your card):

```sh
unzip -o Mote-0.2.2.zip 'System/Synths/MOTE.psyn' -d /Volumes/TRACKER
unzip -n Mote-0.2.2.zip 'System/Synths/Samples/*' 'System/Synths/Patches/*' -d /Volumes/TRACKER
```

The first line overwrites (`-o`) exactly one file, the engine. The second adds
the patches that are not on the card yet and skips (`-n`) every file that
already exists. Do not run `unzip -o` on the whole zip: it would overwrite any
patch you saved under the name of a factory patch. If you have a patch of your
own with the name of a new preset (the names are under "Presets"), it is kept
and that preset is not installed; rename yours first if you want both.

For a card that uses `.system`:

```sh
unzip -o Mote-0.2.2.zip 'System/*' -d /tmp/mote
cp /tmp/mote/System/Synths/MOTE.psyn /Volumes/TRACKER/.system/Synths/MOTE.psyn
cp -Rn /tmp/mote/System/Synths/Samples /tmp/mote/System/Synths/Patches /Volumes/TRACKER/.system/Synths/
```

**By hand, any system:** use the existing `System/Synths` or `.system/Synths`
folder. Replace only `MOTE.psyn` and copy missing patches into its
`Patches/MOTE/` folder: from 0.2.0 the 20 presets, from 0.1.0
also `Pluck Bloom.patch`, `Tempo Stutter.patch` and `Tide Drift.patch`. The
five 0.1.0 patches, the three 0.2.0 patches and the three samples are
byte-for-byte the files those versions installed; there is nothing to update.

What happens to things made with 0.1.0:

- **Patches and projects load as before.** Every 0.1.0 knob keeps its value
  and the new modulation is off, so they sound the same. Some knobs are on a
  different tile now (see "Parameters").
- **One setting is not carried over: Voice Sleep = Off.** A 0.1.0 patch or
  project that had Voice Sleep switched Off comes back with it On (the
  default). Switch it Off again and save. Nothing else is lost.
- **Going back to 0.1.0** after saving patches with 0.2.0: the 22 original
  knobs still load correctly in 0.1.0 and the modulation settings are ignored.
  Voice Sleep takes whatever LFO 1 Rate was: Off if that rate was below
  0.5 Hz, otherwise On. Check it after loading. The 20 presets are built on
  the modulation and are not worth loading in 0.1.0.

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

## Presets

Version 0.2.1 adds 20 presets in six families. Load them like any patch:
**Load**, then `Patches/MOTE`. Each sets its own six macros (M1 to M6 in the
Patch Editor), and each uses at least one LFO or modulation envelope.

**What they need.** The presets do not use Mote's demo samples. They play the
13 samples Tracker CE ships for its `OXIDE` engine, straight from
`System/Synths/Samples/OXIDE/` (for example `Tex_GlassShimmer.wav`). These
files are part of the Tracker CE SD-card content and are not in this zip;
Mote neither copies nor changes them. A sample is loaded once however many
patches and engines use it.

**If the samples are missing** (a card without the CE synth content, or with
that folder emptied): the preset still loads, with all its settings, but its
Source slot stays empty, so Mote plays its built-in tone through the preset's
grains. Nothing is damaged. In the patch browser the description of such a
patch should show the sample's name followed by `(Missing)`. Fix: copy `System/Synths/Samples/OXIDE/` from the
Tracker CE SD-card content to the card and load the preset again.

**Playing them.** MIDI note 60 (shown as C5 on the Tracker) plays the note
named C on every preset. A new synth instrument starts with Polyphony 2; set
it to 3 or 4 for chords. The tempo-synced presets follow the project tempo.

**Drones and pads**

| Preset | Sample | What it is |
| :--- | :--- | :--- |
| `Sub Cathedral` | Drone_SubFifth | Dark, slow drone of long grains that crosses between the octave below and the octave above every few seconds, like organ stops being drawn; the grain shape breathes and it thickens while held. |
| `Brass Horizon` | Drone_TapeBrass | Warm filtered brass pad that swells: an envelope lengthens and thickens the grains during the first seconds while a slow triangle walks through the sample. |
| `Analog Tide` | Pad_AnalogStrings | String pad that comes and goes like a tide: grain length swells and shrinks on a slow sine while the read position wanders at random. |
| `Choir Vault` | Pad_HollowChoir | Hollow choir with forward and reversed grains: an envelope carries the read position deeper into the sample, a random LFO thins and fills it. |

**Granular clouds and textures**

| Preset | Sample | What it is |
| :--- | :--- | :--- |
| `Glass Rain` | Tex_GlassShimmer | Short glass grains scattered over the whole sample, flipping between two octaves, with gusts of density at random. |
| `Dust Swarm` | Tex_TapeDustBed | A swarm of very short noisy grains whose density surges and collapses at random while the grain length slowly opens and closes. |
| `Metal Filings` | Tex_BowedMetal | Bowed-metal fragments, forward and reversed: each note starts as a dense, high burst that settles, then keeps jumping to new places in the sample. |

**Rhythmic, tempo-synced**

| Preset | Sample | What it is |
| :--- | :--- | :--- |
| `Pulse Reed` | Pad_HarmoniumReed | Harmonium that pumps in eighth notes: a falling saw bursts the grain density on every eighth, and a one-bar triangle moves through the reed. |
| `Gated Supersaw` | Basic_SuperSaw | Supersaw chopped into sixteenths by a square LFO on Density, while a two-bar saw sweeps the grains from hard-edged to smooth. |
| `Octave Stepper` | Drone_TapeBrass | Brass that alternates between the played note and the octave above on every eighth, picking a new place in the sample each quarter. |

**Pitched, playable**

| Preset | Sample | What it is |
| :--- | :--- | :--- |
| `Sine Bell` | Basic_Sine | Bell from a sine wave: long decaying grains an octave above and below the played note, with a dense strike at the start of each note. |
| `Triangle Keys` | Basic_Triangle | Mellow keys from a triangle wave: a grainy, bright onset that smooths out within a quarter of a second, and a light vibrato. |
| `Saw Pluck` | Basic_Saw | Short filtered saw pluck: hard-edged, dense grains at the pick that turn soft and sparse as the note dies away. |
| `Pluck To Drone` | Morph_PluckToDrone | The sample's own pluck, then its drone: while a note is held, a slow envelope carries the read position from the pluck into the drone within a few seconds. |

**Glitch and stutter**

| Preset | Sample | What it is |
| :--- | :--- | :--- |
| `Broken Tape` | Pad_AnalogStrings | A string tape that will not stay put: hard-cut grains, forward and backward, jump to a random place seven times a second under a wow of almost two semitones. |
| `Bit Stutter` | Morph_PluckToDrone | Buzzing stutter locked to the tempo: 30 ms slices repeat 32 times a second, the slice moves every eighth, and its length changes every sixteenth. |
| `Skip Disc` | Pad_HollowChoir | A skipping disc: an eighth-note saw replays the same short stretch of the choir over and over, and every half note the laser lands somewhere else. |

**Evolving soundscapes**

| Preset | Sample | What it is |
| :--- | :--- | :--- |
| `Slow Bloom` | Pad_AnalogStrings | Starts as a few separate dots of string and blooms into a full pad within a few seconds; a second envelope moves through the sample and a four-bar LFO keeps the grain length turning. |
| `Metal Weather` | Tex_BowedMetal | Bowed metal that changes like weather: a random LFO moves it between a few drops and a storm of grains, a very slow triangle crosses the sample, and the grains lengthen while a note is held. |
| `Rising Glass` | Tex_GlassShimmer | A cloud of glass that climbs: each new grain is pitched a little higher than the last until, after about six seconds, the cloud sits an octave up; it grows denser and smoother on the way. |

Six presets are saved with **Voice Sleep Off**: `Sub Cathedral`, `Analog
Tide`, `Choir Vault`, `Dust Swarm`, `Slow Bloom` and `Metal Weather`. Their
LFOs run free (they do not restart with each note), and with Voice Sleep On
the Tracker would freeze such an LFO during every rest; see "Free-running
LFOs and Voice Sleep" below. This costs very little CPU. In the other
fourteen, every LFO restarts with the note, so Voice Sleep stays On.

Nobody has heard these on a Tracker yet. They were tuned on the desktop
against measurements of the engine's output, with the same samples; expect to
adjust levels and macros to taste.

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

The Patch Editor shows nine tiles for Mote's sections and then the seven macro
tiles (M1 to M6 and Velocity): all sixteen places of the grid.

| Tile | Section | Parameters |
| :--- | :--- | :--- |
| Osc | Grain Oscillator | Source, Position, Pos Random, Scan, Direction |
| Grain | Grain | Size, Size Random, Density, Jitter, Texture, Pitch, Fine, Pitch Random |
| Filter | Filter | Cutoff, Resonance, Key Track |
| Amp Env | Amp Envelope | Amp Attack, Amp Decay, Amp Sustain, Amp Release |
| Voice | Voice | Trigger, Stereo Spread, Volume, Voice Sleep |
| LFO 1 | LFO 1 | Rate, Shape, Sync, Retrig, Dest, Depth |
| LFO 2 | LFO 2 | the same six |
| Env 1 | Mod Envelope 1 | Attack, Decay, Sustain, Release, then a depth for Position, Size, Texture, Pitch, Density |
| Env 2 | Mod Envelope 2 | the same nine |

Each "Random" knob now sits next to the knob it randomizes. Coming from 0.1.0:
Direction moved from Voice to Osc, Stereo Spread from the old Mod tile to
Voice, and the old Mod tile's other knobs to Osc and Grain.

**Osc** (where grains are read)

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Source | sample slot | The sample the grains are read from. |
| Position | 0 to 100 % | Where in the sample grains start. |
| Pos Random | 0 to 100 % | Scatters each grain's start position. 100 % uses the whole sample. |
| Scan | -200 to +200 % | Moves Position through the sample while a note is held. +100 % is normal playback speed (time-stretching when the note is transposed), 0 is "Frozen", negative runs backwards. It wraps at the ends. |
| Direction | Forward, Reverse, Both | Grain playback direction. Both picks at random per grain. |

**Grain** (what each grain is)

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Size | 8 ms to 4 s | Length of each grain. |
| Size Random | 0 to 100 % | Randomizes each grain's length. |
| Density | 0.25 to 120 Hz | Grains started per second. |
| Jitter | 0 to 100 % | 0 % starts grains at an even rate, 100 % at random intervals. |
| Texture | 0 to 100 | Grain envelope shape: Box (hard edges), Decay (percussive), Bell (smooth), Swell (reversed attack). |
| Pitch | -24 to +24 st | Transposition in semitones. |
| Fine | -100 to +100 ct | Fine tuning in cents. |
| Pitch Random | 0 to 24 st | Random detune per grain, up to two octaves either way. |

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
| Stereo Spread | 0 to 100 % | Random left/right placement per grain. |
| Volume | 0 to 200 % | Output level of the voice. |
| Voice Sleep | On, Off | Added by the firmware. On (default) lets silent voices use no CPU. See "Free-running LFOs and Voice Sleep" below. |

**Macros:** Position, Scatter, Cloud, Filter, Shimmer, Bloom on a new patch
and on the eight older patches. Each of the 20 presets has six of its own,
named for that sound.

In the Patch Editor, hold **Shift** to turn **Init** into **Randomize**. Mote's
randomizer leaves Pitch, Fine, Trigger, Volume and all the modulation settings
alone.

## Modulation

Five parameters can be modulated: **Position, Size, Texture, Pitch, Density**.
Every voice has its own two LFOs and two envelopes, so in a chord each note is
modulated separately.

**LFO 1, LFO 2** (each LFO goes to one destination)

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Rate | 0.02 to 40 Hz | Speed. With Sync on, the same knob steps through note lengths instead: 8 bars, 4 bars, 2 bars, 1 bar, 1/2., 1/2, 1/4., 1/2T, 1/4, 1/8., 1/4T, 1/8, 1/16., 1/8T, 1/16, 1/16T, 1/32 ("." dotted, "T" triplet). The default position is 1 Hz, or 1/4. |
| Shape | Sine, Triangle, Saw, Square, S&H, Smooth Rnd | S&H jumps to a new random value every cycle; Smooth Rnd glides between random values. |
| Sync | Free, Tempo | Tempo locks the rate to the project tempo. |
| Retrig | On note, Free run | On note: the cycle starts again with every note. Free run: it keeps going, whatever you play. |
| Dest | Off, Position, Size, Texture, Pitch, Density | What the LFO moves. Off (default) means the LFO does nothing. |
| Depth | -100 to +100 % | How far, in both directions. A negative depth turns the shape upside down. When Dest is Pitch the value reads in semitones: 100 % is +/-24 st. |

**Env 1, Env 2** (each envelope can go to all five at once)

| Parameter | Range | What it does |
| :--- | :--- | :--- |
| Attack, Decay, Sustain, Release | as the Amp envelope | An ADSR that starts with every note, independent of the Amp envelope. Defaults: 10 ms, 0.5 s, 0 %, 0.5 s (a decay shape). |
| Position, Size, Texture, Density | -100 to +100 % | How far the envelope pushes that parameter at its peak. 0 % (default) leaves it alone. |
| Pitch | -24 to +24 st | The same, in semitones. |

How the amounts add up: a depth is a share of the knob's own travel. +50 % on
Position moves it by half the sample; +50 % on Size or Density is the same as
turning that knob half-way further; on Pitch 100 % is 24 semitones. Everything
routed to one parameter is added to its knob value, and the result stops at
the ends of the knob's range. Macros and the Tracker's own FX move the knob
value first; the LFOs and envelopes are added on top.

A grain takes its Position, Size, Texture and Pitch at the moment it starts
and keeps them, so modulation is heard as each new grain being different, not
as a sound bending while it plays. For a smooth sweep use a high Density.

**Free-running LFOs and Voice Sleep.** With Voice Sleep On (the default) the
Tracker stops calling a synth part completely while it is silent, so a
free-running LFO pauses during silence and carries on from where it was when
the next note starts. If you want a free-running LFO to keep time through
rests, set **Voice Sleep** to Off on the Voice tile: Mote then keeps its LFOs
moving while silent, at very little CPU cost. An LFO with Retrig = On note is
not affected either way.

Three patches from 0.2.0 show the modulation: `Tide Drift` (two slow
free-running LFOs on Position and Texture), `Pluck Bloom` (one envelope on
Pitch, Density and Size at once, a second on Position) and `Tempo Stutter`
(two tempo-synced LFOs; change the project tempo and it follows). All 20
presets of 0.2.1 use it too; see "Presets".

## CPU

Each voice plays up to 12 grains at once. At high Density with long Size,
four voices cost about 1.2 times what eight voices of the stock `OXIDE` engine
cost (measured by instruction count in the emulator, not on a device). The
LFOs and envelopes add nothing measurable to that. If the audio crackles in a
busy project, lower Polyphony, Density or Size.

## Uninstall

Back up your patches and samples first. In the same `System/Synths` or
`.system/Synths` folder you used to install Mote, remove `MOTE.psyn`.
Remove `Samples/MOTE/` and `Patches/MOTE/` only if no other sounds or
projects need them.

Leave `Samples/OXIDE/` alone: those samples belong to Tracker CE
and its `OXIDE` engine. Projects that used Mote keep their notes; the synth
instrument falls back to another engine. Nothing else on the card is touched
by this package.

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

**A preset plays a plain tone instead of its sound**

Its sample was not found, so Mote plays its built-in tone. The presets need
the 13 Tracker CE samples in `System/Synths/Samples/OXIDE/` (on a `.system`
card: `.system/Synths/Samples/OXIDE/`); see "Presets". File and folder names
must be as CE ships them.

**Every patch is listed twice, once with a name starting with `._`**

macOS left its hidden companion files on the card. Use the command for
your card's `System` or `.system` folder in [Install, step 5](#install).

**Silence**

- Check Polyphony is at least 1 and the instrument's Gain and Volume are up.
- Amp Sustain at 0 % with a short Amp Decay gives a short blip only.
- Cutoff very low removes most of the sound.
- With Trigger set to Free and a low Density, the first grain can take up to
  1 / Density seconds to arrive.
- Loading another sample while a note is held mutes that note until the new
  sample has loaded.
- A WAV the firmware cannot read ("Invalid WAV file") leaves the slot empty.

**An LFO or envelope does nothing**

- An LFO needs both a **Dest** other than Off and a **Depth** other than 0.
- An envelope needs a depth on at least one target. With the default Sustain
  of 0 % its effect fades during the Decay time; raise Sustain to hold it.
- If the knob is already at the end of its range, modulation in that
  direction has nowhere to go.
- With a low Density there are few grains to hear the change on.

**A free-running LFO seems to restart or pause between phrases**: see
"Free-running LFOs and Voice Sleep" above.

**A patch from 0.1.0 has Voice Sleep On although I saved it Off**: expected,
see "Updating an existing installation".

**Crackling or the Tracker becomes sluggish** when Mote plays: lower Polyphony,
Density or Size, and please report it; CPU cost has only been estimated.

**The Tracker freezes or does not boot with Mote on the card**

Use a computer to move `MOTE.psyn` off the card from `System/Synths` or
`.system/Synths`, whichever you used. Then restart the Tracker. The firmware
loads engines from the card each time it starts.
Then please report what you did just before.

## Licence

MIT. See `LICENSE.txt`. The grain engine is adapted from open-source DSP code
by Émilie Gillet (MIT licence); Mote is not affiliated with or endorsed by its
original author or by Polyend.
