#!/bin/sh
# Fetches everything Mote builds against, pinned:
#   third_party/tracker-ce   Polyend Tracker CE (SDK, loader source, factory
#                            engines and patches used as test baselines)
#   third_party/eurorack     Mutable Instruments eurorack (beads/ only)
#   third_party/stmlib       Mutable Instruments stmlib (dsp/, utils/)
#   third_party/toolchain    GNU Arm Embedded Toolchain 10.3-2021.10
#
# Sparse, shallow checkouts at fixed commits. An existing tree is never reset
# or updated: if it is at another commit the script stops.
set -eu
cd "$(dirname "$0")"
mkdir -p third_party

fetch() {
    repo=$1 sha=$2 dir=third_party/${1#*/}
    shift 2
    if [ ! -e "$dir" ]; then
        git init -q "$dir"
        git -C "$dir" remote add origin "https://github.com/$repo.git"
        git -C "$dir" sparse-checkout set "$@"
        git -C "$dir" fetch --depth=1 --filter=blob:none origin "$sha"
        git -C "$dir" checkout -q --detach FETCH_HEAD
    fi
    if [ "$(git -C "$dir" rev-parse HEAD)" != "$sha" ]; then
        echo "Expected $dir at $sha; move the existing directory aside first." >&2
        exit 1
    fi
}

# synth-plugin-sdk, docs: the SDK. synth: PolySynth headers, PsynLoader and
# the patch serializer, factory .psyn. core: SD paths and the synth host glue.
# sd-card/System/Synths: factory patches (format reference). util: nanopb,
# boost, enum_util.
fetch polyend/tracker-ce 24e7d401c815c6336936ddaae8dbd4f7a5e30388 \
    synth-plugin-sdk docs synth core platforms/imx sd-card/System/Synths \
    util/include util/3rdparty
fetch pichenettes/eurorack f4cfa7697095a28d292bff758beb51deb49b5a86 beads
fetch pichenettes/stmlib d18def816c51d1da0c108236928b2bbd25c17481 dsp utils

# The SDK targets GNU Arm Embedded 10.3-2021.10 (see tracker-ce README and its
# CI). Newer GCCs do not compile the SDK headers under -ffreestanding, so the
# exact toolchain is fetched instead of relying on whatever is installed.
TC_NAME=gcc-arm-none-eabi-10.3-2021.10
TC_DIR=third_party/toolchain/$TC_NAME
TC_URL=https://developer.arm.com/-/media/Files/downloads/gnu-rm/10.3-2021.10
if [ ! -x "$TC_DIR/bin/arm-none-eabi-g++" ]; then
    case "$(uname -s)" in
        Darwin)
            # x86_64 binaries: on Apple Silicon they need Rosetta 2
            # (softwareupdate --install-rosetta).
            tc_file=$TC_NAME-mac.tar.bz2
            tc_sha256=fb613dacb25149f140f73fe9ff6c380bb43328e6bf813473986e9127e2bc283b
            ;;
        *)
            echo "No pinned toolchain download for $(uname -s)." >&2
            echo "Install GNU Arm Embedded 10.3-2021.10 and run: make TOOLCHAIN=/path/to/bin/arm-none-eabi-" >&2
            exit 0
            ;;
    esac
    mkdir -p third_party/toolchain
    archive=third_party/toolchain/$tc_file
    if [ ! -f "$archive" ]; then
        echo "Downloading $tc_file (about 150 MB)..."
        curl -fsSL --retry 3 -o "$archive.part" "$TC_URL/$tc_file"
        mv "$archive.part" "$archive"
    fi
    actual=$(shasum -a 256 "$archive" | cut -d' ' -f1)
    if [ "$actual" != "$tc_sha256" ]; then
        echo "Checksum mismatch for $archive" >&2
        echo "  expected $tc_sha256" >&2
        echo "  actual   $actual" >&2
        exit 1
    fi
    mkdir -p "$TC_DIR"
    tar -xjf "$archive" -C "$TC_DIR" --strip-components=1
fi
"$TC_DIR/bin/arm-none-eabi-g++" --version | head -1
echo "Dependencies ready. Next: make verify"
