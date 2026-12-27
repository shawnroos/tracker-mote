# SKAN

**A granular sampler and beat slicer for Polyend Tracker+ and Tracker Mini.** Load a WAV from your card. Stretch a single syllable into a choir, slice a drum loop into sixteenths, or freeze a chord and play over it.

[**Listen to six presets**](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/room-and-shimmer.mp3) · [Build and install](#build-and-install) · [Upgrade from MOTE](INSTALL.md#upgrading-from-mote) · [Editor guide](INSTALL.md#editor)

[![Play the 24-second demo. Dub Stab, Cane Flute, Rosewood, Glass Canon, Undertow and Morse Choir each play for four seconds.](docs/audio/room-and-shimmer.png)](https://github.com/shawnroos/tracker-mote/releases/download/v0.3.1/room-and-shimmer.mp3)

The demo uses the original MOTE bank. SKAN keeps all 50 presets. At **0:12**, two tempo-synced LFOs set the rhythm and pitch of **Glass Canon**. At **0:16**, the low strings of **Undertow** play in reverse while the reverb climbs an octave.

## Build and install

SKAN requires [Tracker Community Edition](https://github.com/polyend/tracker-ce) 1.1.0 or later. It does not run on the original Tracker.

**SKAN 0.4.0 is available as source.** The [v0.3.1 download](https://github.com/shawnroos/tracker-mote/releases/tag/v0.3.1) contains the older MOTE instrument. For SKAN, check the [build requirements](REFERENCE.md#build) and run these commands from a full clone:

```sh
./dependencies.sh
make release
```

Open `dist/SKAN-0.4.0.zip`. Follow the [SD card guide](INSTALL.md#first-installation) to copy the samples and patches first, then `SKAN.psyn`.

> **Upgrading from MOTE?** SKAN and `MOTE3.psyn` share engine ID 78. Do not install both. [Back up your sounds and identify your old engine](INSTALL.md#upgrading-from-mote) before you replace it.

Eight presets use the three WAVs in the ZIP. The other 42 use the OXIDE samples on the Tracker CE card. If several presets play the same test tone, [check the sample paths](INSTALL.md#samples).

## Play the same WAV two ways

Open **Eng → Load WAV** and choose a sample. Play **C5** for the original pitch. Choose **Eng → Mode**, then open **Gr**. Its rows change with the mode.

| Mode | Try this |
| --- | --- |
| **Retrig** | Move **Position** to a vowel or the attack of a string. Increase **Size** for longer grains. Raise **Density** until the grains blend into a sustained note. |
| **Slicer** | Pick one of 16 equal slices. Set **Repeat** to 1/8, then 1/16. Shorten **Gate** for a stutter or reverse the slice with **Direction**. |

## Freeze a chord

1. Load **Ice Choir** and hold a chord for two or three seconds.
2. Set **FX → Freeze** to **Hold**. Release the keys.
3. Play a melody over the chord. Keep **FX → Mix** below 100% to hear the new notes.
4. Set **Freeze** to **Live** to let the chord fade.

Try the **Halo** macro to raise the reverb mix, decay and octave shimmer together.

## Add movement

Start at the control you want to change. Each of the 15 destinations has four depth controls: **Env 1**, **Env 2**, **Lfo 1** and **Lfo 2**. Each source has two sends. **Full** means both sends are in use.

Try this on **Dub Stab**:

1. Open **Mixer**. Turn `~1Amp < Lfo 1` down to **Off** to free one send.
2. Open **Tun**. Set `~1Pitch < Lfo 1` to **+1.2 st**.
3. Hold a note. Listen for the pitch and filter cutoff moving together.

**Mixer** holds the overall volume. **Env 1** shapes the amplitude by default. The **Env** and **Lfo** tiles each contain two sources. Look for `^` for envelopes and `~` for Lfos in the macro list. The number tells you which source.

## Source and credits

SKAN adapts the grain engine from [Mutable Instruments Beads](https://github.com/pichenettes/eurorack/tree/master/beads) and the stereo reverb from Tracker CE. It is an independent project under the [MIT license](LICENSE).

[Engineering reference](REFERENCE.md) · [Verification and limits](REPORT.md) · [Credits](REFERENCE.md#attribution)
