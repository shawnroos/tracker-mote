# SKAN

**Granular sampler and beat slicer for Polyend Tracker+ and Tracker Mini.** Stretch a syllable into a choir, turn a drum loop into a pitched rhythm, or freeze a chord and play over it.

[Install SKAN](INSTALL.md) · [Build from source](REFERENCE.md#build) · [Listen to six presets](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/room-and-shimmer.mp3) (24 seconds, original bank)

[![Four seconds each: Dub Stab, Cane Flute, Rosewood, Glass Canon, Undertow and Morse Choir.](docs/audio/room-and-shimmer.png)](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/room-and-shimmer.mp3)

Listen for the short reverb tail behind **Dub Stab**. At 0:12, two tempo-synced LFOs set the rhythm and pitch of **Glass Canon**. At 0:16, **Undertow** plays low strings in reverse as the reverb climbs an octave.

## Start with a chord

1. Load **Ice Choir** from the 50 factory presets. Hold a chord for two or three seconds.
2. Set **FX → Freeze** to **Hold**, then release the keys.
3. Play a melody over the chord. Keep **Reverb Mix** below 100% to hear the new notes.
4. Switch Freeze back to **Live** to let the chord fade.

Try the **Halo** macro to raise the mix, decay and octave shimmer together.

## Play your own WAV

Open **Engine → Load WAV** and choose a sample anywhere on your card. Play **C5** for the original pitch.

- **Grain Retrig:** Open **Shp**. Move **Position** to find a vowel or a string attack. Increase **Size** to hear more of each grain. Turn up **Density** to blend grains into a sustained sound.
- **Beat Slicer:** Set **Engine → Mode** and reopen **Shp**. Pick one of 16 slices and set **Repeat** to 1/8. Shorten **Gate** for a stutter. Change **Direction** to play backwards.

To add movement, open **Osc** and raise **LFO 1 > Fine**. Under **Mixer**, raise **LFO 1 > Stereo Spread**. Each of the two LFOs and two envelopes can reach two destinations at once. **Env 1** controls amplitude by default.

## Get SKAN

SKAN runs on [Tracker Community Edition](https://github.com/polyend/tracker-ce) 1.1.0 or later. It does not run on the original Tracker. Build the local package with `make release`. The [installation guide](INSTALL.md) explains how to upgrade without loading two copies of the same engine.

The bank uses three included WAVs and 13 OXIDE samples from the CE card. If several patches sound like the same test tone, [check the sample paths](INSTALL.md#samples).

SKAN adapts the grain engine from [Mutable Instruments Beads](https://github.com/pichenettes/eurorack/tree/master/beads) and the stereo reverb from Tracker CE. It is an independent project under the [MIT license](LICENSE).

[Editor and modulation](INSTALL.md#editor) · [Engineering reference](REFERENCE.md) · [Verification](REPORT.md) · [Credits](REFERENCE.md#attribution)
