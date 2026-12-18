# Mote

**A granular sample synth for Polyend Tracker+ and Tracker Mini.** Load a WAV from your SD card, stretch one syllable into a choir, then freeze the chord and play over it.

[**Download Mote 0.3.1**](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/Mote-0.3.1.zip) · [Installation guide](INSTALL-0.3.md#first-installation) · [**Listen to six presets**](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/room-and-shimmer.mp3) (24-second MP3, ARM emulator)

[![Six presets, four seconds each: Dub Stab at 0:00, Cane Flute at 0:04, Rosewood at 0:08, Glass Canon at 0:12, Undertow at 0:16 and Morse Choir at 0:20. Download the MP3.](docs/audio/room-and-shimmer.png)](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/room-and-shimmer.mp3)

Listen for the short reverb tail behind **Dub Stab**. At 0:12, two tempo-synced LFOs set the rhythm and pitch of **Glass Canon**. At 0:16, **Undertow** plays low strings in reverse as the reverb climbs an octave.

## Start with a chord

1. Load **Ice Choir** from the 50 factory presets. Hold a chord for two or three seconds.
2. Set **Reverb → Freeze** to **Hold**, then release the keys.
3. Play a melody over the chord. The new notes stay dry while the chord hangs underneath.
4. Switch back to **Live** to let the chord fade.

Keep **Mix** below 100% to hear the new notes. Try the **Halo** macro to raise the reverb mix, decay and octave shimmer together.

## Make a sound from your own WAV

Open **Patch Editor → Samples → Load WAV**. Choose a sample anywhere on the card. Play **C5** to hear it at its original pitch.

Mote plays short, overlapping fragments of the sample called *grains*. Use **Position** to find a vowel or the attack of a string. Increase **Size** to hear more of each grain. Turn up **Density** to blend the grains into a sustained note.

For a moving stereo pad, send **LFO 1** to **Fine** at +8% and **Stereo Spread** at +20%. Mote has two LFOs and two envelopes. Assign each to two of [15 destinations](INSTALL-0.3.md#shape-a-sound) for up to eight simultaneous routes. **Env 1** shapes the volume by default.

## Install on Tracker CE

Mote needs **[Tracker Community Edition](https://github.com/polyend/tracker-ce) 1.1.0 or later**. It runs as a plug-in on Tracker+ and Tracker Mini, not on the original Tracker.

- **First install:** [Follow the SD card guide](INSTALL-0.3.md#first-installation). Copy the samples and patches first, then `MOTE3.psyn`. Restart and select **Mote 3**.
- **Already on 0.3.0?** [Download just the six presets in the demo](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/Mote-0.3.1-patches.zip). [Keep your current engine and patches](INSTALL-0.3.md#already-using-mote-3).
- **Older songs:** Keep classic Mote and its folders if your songs use them. The two engines use different patch formats.

The download includes three WAVs. **42 presets use the OXIDE samples that ship with Tracker CE.** If several presets play the same test tone, [check the sample paths](INSTALL-0.3.md#play-your-samples).

## Source and credits

Mote adapts the grain engine from [Mutable Instruments Beads](https://github.com/pichenettes/eurorack/tree/master/beads) and the stereo reverb from Tracker CE. This independent project uses the [MIT license](LICENSE).

[Build from source](REFERENCE.md#build) · [Engine reference](REFERENCE.md#mote-3) · [Test results and limits](REPORT.md) · [Credits](REFERENCE.md#attribution)
