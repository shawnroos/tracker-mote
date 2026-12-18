#!/bin/sh
# Pinned, sparse, shallow checkouts. Never reset or update an existing tree.
set -eu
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
fetch polyend/tracker-ce 24e7d401c815c6336936ddaae8dbd4f7a5e30388 synth-plugin-sdk docs synth/include synth/config util/include util/3rdparty
fetch pichenettes/eurorack f4cfa7697095a28d292bff758beb51deb49b5a86 beads
fetch pichenettes/stmlib d18def816c51d1da0c108236928b2bbd25c17481 dsp utils
