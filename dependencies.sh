#!/bin/sh
# Fetches everything SKAN builds against, pinned:
#   third_party/tracker-ce   Polyend Tracker CE (SDK, loader source, factory
#                            engines and patches used as test baselines, and
#                            the 13 samples of its SD-card content in
#                            sd-card/System/Synths/Samples/OXIDE that SKAN's
#                            presets play; they are read from there for the
#                            tests and never copied into the SKAN bundle)
#   third_party/eurorack     Mutable Instruments eurorack (beads/ only)
#   third_party/stmlib       Mutable Instruments stmlib (dsp/, utils/)
#   third_party/toolchain    GNU Arm Embedded Toolchain 10.3-2021.10
#
# Sparse, shallow checkouts at fixed commits. An existing tree is never reset
# or updated: if it is at another commit the script stops.
#
# Safe to interrupt and run again. Every step builds under a temporary name
# (<dir>.tmp, <file>.part) and is renamed into place only when it is
# complete, so a directory or archive under its final name is always whole:
#   * an interrupted clone leaves <dir>.tmp, which the next run discards;
#   * a toolchain archive that fails its checksum is deleted, so the next
#     run downloads it again;
#   * the toolchain counts as installed only when the marker file
#     <toolchain>/.complete exists, which is written after the unpacked
#     compiler has run. An interrupted extraction leaves no marker.
# tools/test_dependencies.sh exercises each of these.
set -eu

THIRD_PARTY=${SKAN_THIRD_PARTY:-third_party}
GIT_BASE=${SKAN_GIT_BASE:-https://github.com}

# fetch <owner/repo> <commit> <sparse path>...
fetch() {
    repo=$1 sha=$2 dir=$THIRD_PARTY/${1#*/}
    shift 2
    # Left by a run that was interrupted before the rename below.
    rm -rf "$dir.tmp"
    if [ -d "$dir" ] && ! git -C "$dir" rev-parse -q --verify 'HEAD^{commit}' >/dev/null 2>&1; then
        # A directory without a commit: an earlier version of this script
        # was interrupted between `git init` and the checkout. Only a bare
        # shell (nothing but .git) is removed; anything else is not ours.
        if [ -z "$(ls -A "$dir" | grep -v '^\.git$' || true)" ]; then
            echo "Removing incomplete checkout $dir (no commit checked out)."
            rm -rf "$dir"
        else
            echo "$dir has no commit checked out but holds files; move it aside first." >&2
            exit 1
        fi
    fi
    if [ ! -e "$dir" ]; then
        git init -q "$dir.tmp"
        git -C "$dir.tmp" remote add origin "$GIT_BASE/$repo.git"
        git -C "$dir.tmp" sparse-checkout set "$@"
        git -C "$dir.tmp" fetch --depth=1 --filter=blob:none origin "$sha"
        git -C "$dir.tmp" checkout -q --detach FETCH_HEAD
        mv "$dir.tmp" "$dir"
    fi
    if [ "$(git -C "$dir" rev-parse HEAD)" != "$sha" ]; then
        echo "Expected $dir at $sha; move the existing directory aside first." >&2
        exit 1
    fi
}

# install_toolchain <name> <base url> <archive file> <sha256>
# Leaves <third_party>/toolchain/<name>/ with a .complete marker.
install_toolchain() {
    tc_name=$1 tc_url=$2 tc_file=$3 tc_sha256=$4
    tc_dir=$THIRD_PARTY/toolchain/$tc_name
    archive=$THIRD_PARTY/toolchain/$tc_file
    if [ -f "$tc_dir/.complete" ] && [ -x "$tc_dir/bin/arm-none-eabi-g++" ]; then
        return 0
    fi
    mkdir -p "$THIRD_PARTY/toolchain"
    rm -rf "$tc_dir.tmp" "$archive.part"
    if [ ! -f "$archive" ]; then
        echo "Downloading $tc_file (about 150 MB)..."
        curl -fsSL --retry 3 -o "$archive.part" "$tc_url/$tc_file"
        mv "$archive.part" "$archive"
    fi
    actual=$(shasum -a 256 "$archive" | cut -d' ' -f1)
    if [ "$actual" != "$tc_sha256" ]; then
        rm -f "$archive"
        echo "Checksum mismatch for $archive" >&2
        echo "  expected $tc_sha256" >&2
        echo "  actual   $actual" >&2
        echo "The archive has been deleted. Run this script again to download it afresh." >&2
        exit 1
    fi
    if [ -e "$tc_dir" ]; then
        echo "Removing incomplete toolchain directory $tc_dir (no .complete marker)."
        rm -rf "$tc_dir"
    fi
    mkdir -p "$tc_dir.tmp"
    tar -xjf "$archive" -C "$tc_dir.tmp" --strip-components=1
    # The marker goes in only after the unpacked compiler has run.
    "$tc_dir.tmp/bin/arm-none-eabi-g++" --version >/dev/null
    : > "$tc_dir.tmp/.complete"
    mv "$tc_dir.tmp" "$tc_dir"
}

main() {
    cd "$(dirname "$0")"
    mkdir -p "$THIRD_PARTY"

    # synth-plugin-sdk, docs: the SDK. synth: PolySynth headers, PsynLoader
    # and the patch serializer, factory .psyn. core: SD paths and the synth
    # host glue. sd-card/System/Synths: factory patches (format reference)
    # and Samples/OXIDE/*.wav, the samples SKAN's presets name.
    # util: nanopb, boost, enum_util.
    fetch polyend/tracker-ce 24e7d401c815c6336936ddaae8dbd4f7a5e30388 \
        synth-plugin-sdk docs synth core platforms/imx sd-card/System/Synths \
        util/include util/3rdparty
    # The sparse checkout is made with --filter=blob:none; make sure the
    # sample files really arrived (13 WAVs at the pinned commit).
    ce_wavs=$(ls "$THIRD_PARTY/tracker-ce/sd-card/System/Synths/Samples/OXIDE/"*.wav 2>/dev/null | wc -l | tr -d ' ')
    if [ "$ce_wavs" != 13 ]; then
        echo "Expected 13 samples in $THIRD_PARTY/tracker-ce/sd-card/System/Synths/Samples/OXIDE, found $ce_wavs." >&2
        exit 1
    fi
    fetch pichenettes/eurorack f4cfa7697095a28d292bff758beb51deb49b5a86 beads
    fetch pichenettes/stmlib d18def816c51d1da0c108236928b2bbd25c17481 dsp utils

    # The SDK targets GNU Arm Embedded 10.3-2021.10 (see tracker-ce README
    # and its CI). Newer GCCs do not compile the SDK headers under
    # -ffreestanding, so the exact toolchain is fetched instead of relying
    # on whatever is installed.
    TC_NAME=gcc-arm-none-eabi-10.3-2021.10
    TC_URL=https://developer.arm.com/-/media/Files/downloads/gnu-rm/10.3-2021.10
    case "$(uname -s)" in
        Darwin)
            # x86_64 binaries: on Apple Silicon they need Rosetta 2
            # (softwareupdate --install-rosetta).
            install_toolchain "$TC_NAME" "$TC_URL" "$TC_NAME-mac.tar.bz2" \
                fb613dacb25149f140f73fe9ff6c380bb43328e6bf813473986e9127e2bc283b
            ;;
        *)
            echo "No pinned toolchain download for $(uname -s)." >&2
            echo "Install GNU Arm Embedded 10.3-2021.10 and run: make TOOLCHAIN=/path/to/bin/arm-none-eabi-" >&2
            exit 0
            ;;
    esac
    "$THIRD_PARTY/toolchain/$TC_NAME/bin/arm-none-eabi-g++" --version | head -1
    echo "Dependencies ready. Next: make verify"
}

# tools/test_dependencies.sh sources this file to call the functions above
# against local stand-ins for the remote repositories and the archive.
if [ "${SKAN_DEPS_SOURCE_ONLY:-0}" != 1 ]; then
    main
fi
