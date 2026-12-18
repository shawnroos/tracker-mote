#!/bin/sh
# Compares the firmware files Mote's verification relies on between the
# pinned tracker-ce commit and the released firmware tags.
#
# Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
#
# `make check` verifies MOTE.psyn against the loader source at the pinned
# commit. A device runs a released firmware. If the loader, the plugin ABI
# header, the C++ bridge, the patch serializer and the SD path code are
# byte-identical in a release, everything `make check` shows holds for that
# release too. The same goes for the sample path resolution Mote's presets
# rely on, and for the 13 samples in Samples/OXIDE they name: a card set up
# from a release has the samples the presets were tuned on only if these are
# the same files. Needs network access; fetches only the files it compares.
#
# Usage: tools/compare_releases.sh [tag...]      (default: v1.1.0 v1.1.1)
set -eu
cd "$(dirname "$0")/.."
PIN=third_party/tracker-ce
SCRATCH=build/ce-tags
TAGS=${*:-"v1.1.0 v1.1.1"}
FILES="
synth/include/PolySynth/psyn_plugin.h
synth-plugin-sdk/include/psyn/psyn_plugin.h
synth-plugin-sdk/include/psyn/psyn_cpp_bridge.h
synth-plugin-sdk/tools/psyn_builder.py
synth-plugin-sdk/tools/psyn.ld
synth-plugin-sdk/Makefile
synth/source/synths/PsynLoader.cpp
synth/source/synths/PsynLoader.h
synth/include/PolySynth/Patch.h
synth/include/PolySynth/sdk/SynthVoiceSDK.h
synth/include/PolySynth/sdk/InstrumentVoice.h
synth/source/patch/Patch.proto
synth/source/patch/Patch.pb.c
synth/source/patch/PatchImpl.cpp
synth/source/sample/SampleStoreImpl.cpp
synth/source/instrument/InstrumentImpl.cpp
core/source/SdPaths.cpp
core/synth/Synth.cpp
core/interface/instrumentEditor/SynthPatchEditor.cpp
core/interface/instrumentEditor/instrumentEditor.h
synth/source/patch/PatchImpl.h
synth/source/patch/Patch.pb.h
synth/source/instrument/InstrumentImpl.h
synth/source/sample/SamplePool.cpp
synth/source/sample/SampleFileIO.cpp
core/synth/FileSystemAdapter.cpp
sd-card/System/Synths/Samples/OXIDE/Basic_Saw.wav
sd-card/System/Synths/Samples/OXIDE/Basic_Sine.wav
sd-card/System/Synths/Samples/OXIDE/Basic_SuperSaw.wav
sd-card/System/Synths/Samples/OXIDE/Basic_Triangle.wav
sd-card/System/Synths/Samples/OXIDE/Drone_SubFifth.wav
sd-card/System/Synths/Samples/OXIDE/Drone_TapeBrass.wav
sd-card/System/Synths/Samples/OXIDE/Morph_PluckToDrone.wav
sd-card/System/Synths/Samples/OXIDE/Pad_AnalogStrings.wav
sd-card/System/Synths/Samples/OXIDE/Pad_HarmoniumReed.wav
sd-card/System/Synths/Samples/OXIDE/Pad_HollowChoir.wav
sd-card/System/Synths/Samples/OXIDE/Tex_BowedMetal.wav
sd-card/System/Synths/Samples/OXIDE/Tex_GlassShimmer.wav
sd-card/System/Synths/Samples/OXIDE/Tex_TapeDustBed.wav
"
mkdir -p "$SCRATCH"
if [ ! -d "$SCRATCH/.git" ]; then
    git init -q "$SCRATCH"
    git -C "$SCRATCH" remote add origin https://github.com/polyend/tracker-ce.git
fi
echo "pinned: $(git -C "$PIN" rev-parse HEAD)"
status=0
for tag in $TAGS; do
    git -C "$SCRATCH" fetch -q --depth=1 --filter=blob:none origin tag "$tag"
    echo "$tag ($(git -C "$SCRATCH" rev-parse "$tag^{commit}"))"
    for f in $FILES; do
        if ! git -C "$SCRATCH" show "$tag:$f" > "$SCRATCH/file.tmp" 2>/dev/null; then
            echo "  missing    $f"
            status=1
        elif cmp -s "$SCRATCH/file.tmp" "$PIN/$f"; then
            echo "  identical  $f"
        else
            echo "  DIFFERENT  $f"
            status=1
        fi
    done
done
rm -f "$SCRATCH/file.tmp"
if [ "$status" -eq 0 ]; then
    echo "All compared files are identical to the pinned commit."
else
    echo "Some files differ: re-run make check against that release's source."
fi
exit "$status"
