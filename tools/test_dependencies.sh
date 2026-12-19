#!/bin/sh
# Tests the recovery behaviour of ./dependencies.sh without the network.
# Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
#
# Sources dependencies.sh (SKAN_DEPS_SOURCE_ONLY=1) and calls its fetch() and
# install_toolchain() against a local git repository and a small local
# archive, in a scratch directory. Each case first sets up the state an
# interrupted or failed run leaves behind, then runs the function again and
# checks what is on disk.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
WORK=$(mktemp -d "${TMPDIR:-/tmp}/skan-deps-test.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
failures=0

ok()   { echo "  ok    $1"; }
fail() { echo "  FAIL  $1"; failures=$((failures + 1)); }
check() { if eval "$1"; then ok "$2"; else fail "$2"; fi; }

# ---- a local stand-in for the remote repository ---------------------------
REMOTE=$WORK/remote
mkdir -p "$REMOTE/owner/repo.git"
(
    cd "$REMOTE/owner/repo.git"
    git init -q .
    git config user.email test@example.invalid
    git config user.name test
    git config uploadpack.allowFilter true
    git config uploadpack.allowAnySHA1InWant true
    mkdir wanted other
    echo one > wanted/a.txt
    echo two > other/b.txt
    git add wanted/a.txt other/b.txt
    git commit -q -m first
    echo three > wanted/c.txt
    git add wanted/c.txt
    git commit -q -m second
) || { echo "cannot create the test repository"; exit 2; }
SHA_FIRST=$(git -C "$REMOTE/owner/repo.git" rev-parse HEAD~1)
SHA_SECOND=$(git -C "$REMOTE/owner/repo.git" rev-parse HEAD)

# Runs fetch() in a subshell: run_fetch <third_party dir> <git base> <sha>
run_fetch() {
    (
        SKAN_DEPS_SOURCE_ONLY=1 SKAN_THIRD_PARTY=$1 SKAN_GIT_BASE=$2
        export SKAN_DEPS_SOURCE_ONLY SKAN_THIRD_PARTY SKAN_GIT_BASE
        . "$ROOT/dependencies.sh"
        mkdir -p "$THIRD_PARTY"
        fetch owner/repo "$3" wanted
    ) >"$WORK/out.log" 2>&1
}

echo "[dependencies] git checkouts"
TP=$WORK/tp1
run_fetch "$TP" "file://$REMOTE" "$SHA_SECOND"; rc=$?
check '[ $rc -eq 0 ] && [ -f "$TP/repo/wanted/c.txt" ] && [ ! -e "$TP/repo/other" ] && [ ! -e "$TP/repo.tmp" ]' \
    "a clean run checks out the pinned commit, sparse (control: the test repository works)"
run_fetch "$TP" "file://$WORK/nowhere" "$SHA_SECOND"; rc=$?
check '[ $rc -eq 0 ]' "a second run does nothing and needs no network"

# The fetch fails part-way (here: the remote is unreachable).
TP=$WORK/tp2
run_fetch "$TP" "file://$WORK/nowhere" "$SHA_SECOND"; rc=$?
check '[ $rc -ne 0 ] && [ ! -e "$TP/repo" ]' \
    "a fetch that fails leaves no third_party/repo (only repo.tmp: $(ls "$TP" | tr '\n' ' '))"
run_fetch "$TP" "file://$REMOTE" "$SHA_SECOND"; rc=$?
check '[ $rc -eq 0 ] && [ -f "$TP/repo/wanted/c.txt" ] && [ ! -e "$TP/repo.tmp" ] && [ "$(git -C "$TP/repo" rev-parse HEAD)" = "$SHA_SECOND" ]' \
    "the next run discards repo.tmp and completes the checkout"

# What the previous version of the script left when interrupted: a
# directory under the final name with `git init` done and nothing fetched.
TP=$WORK/tp3
mkdir -p "$TP"
git init -q "$TP/repo"
git -C "$TP/repo" remote add origin "file://$REMOTE/owner/repo.git"
run_fetch "$TP" "file://$REMOTE" "$SHA_SECOND"; rc=$?
check '[ $rc -eq 0 ] && [ "$(git -C "$TP/repo" rev-parse HEAD 2>/dev/null)" = "$SHA_SECOND" ] && [ -f "$TP/repo/wanted/a.txt" ]' \
    "a half-initialised checkout (git init, no commit) is detected and redone"

# The same, but somebody put files there: do not delete them.
TP=$WORK/tp4
mkdir -p "$TP"
git init -q "$TP/repo"
echo mine > "$TP/repo/notes.txt"
run_fetch "$TP" "file://$REMOTE" "$SHA_SECOND"; rc=$?
check '[ $rc -ne 0 ] && [ "$(cat "$TP/repo/notes.txt")" = mine ] && grep -q "move it aside" "$WORK/out.log"' \
    "a commit-less directory that holds files is left alone, with a message"

# A complete checkout at another commit is never touched.
TP=$WORK/tp5
run_fetch "$TP" "file://$REMOTE" "$SHA_FIRST"; rc=$?
run_fetch "$TP" "file://$REMOTE" "$SHA_SECOND"; rc=$?
check '[ $rc -ne 0 ] && [ "$(git -C "$TP/repo" rev-parse HEAD)" = "$SHA_FIRST" ] && grep -q "Expected" "$WORK/out.log"' \
    "a checkout at a different commit stops the script and is not modified"

# ---- a local stand-in for the toolchain archive ---------------------------
make_archive() {  # make_archive <file> <exit status of the fake compiler>
    rm -rf "$WORK/pack"
    mkdir -p "$WORK/pack/fake-tc/bin"
    printf '#!/bin/sh\necho "fake arm-none-eabi-g++ 10.3"\nexit %s\n' "$2" \
        > "$WORK/pack/fake-tc/bin/arm-none-eabi-g++"
    chmod +x "$WORK/pack/fake-tc/bin/arm-none-eabi-g++"
    echo payload > "$WORK/pack/fake-tc/lib.txt"
    tar -cjf "$1" -C "$WORK/pack" fake-tc
}
mkdir -p "$WORK/dl" "$WORK/dl-broken"
make_archive "$WORK/dl/tc.tar.bz2" 0
make_archive "$WORK/dl-broken/tc.tar.bz2" 1
GOOD_SHA=$(shasum -a 256 "$WORK/dl/tc.tar.bz2" | cut -d' ' -f1)
BROKEN_SHA=$(shasum -a 256 "$WORK/dl-broken/tc.tar.bz2" | cut -d' ' -f1)

# run_tc <third_party dir> <download dir> <sha256>
run_tc() {
    (
        SKAN_DEPS_SOURCE_ONLY=1 SKAN_THIRD_PARTY=$1
        export SKAN_DEPS_SOURCE_ONLY SKAN_THIRD_PARTY
        . "$ROOT/dependencies.sh"
        install_toolchain tc "file://$2" tc.tar.bz2 "$3"
    ) >"$WORK/out.log" 2>&1
}

echo "[dependencies] toolchain archive"
TP=$WORK/tc1
run_tc "$TP" "$WORK/dl" "$GOOD_SHA"; rc=$?
check '[ $rc -eq 0 ] && [ -f "$TP/toolchain/tc/.complete" ] && [ -x "$TP/toolchain/tc/bin/arm-none-eabi-g++" ] && [ ! -e "$TP/toolchain/tc.tmp" ]' \
    "a clean run downloads, verifies, unpacks and marks the toolchain complete (control)"
rm -f "$TP/toolchain/tc.tar.bz2"
run_tc "$TP" "$WORK/nowhere" "$GOOD_SHA"; rc=$?
check '[ $rc -eq 0 ]' "a complete toolchain is not downloaded or unpacked again"

# A damaged archive under the final name (a truncated download kept by an
# older script, or a bad mirror).
TP=$WORK/tc2
mkdir -p "$TP/toolchain"
head -c 100 "$WORK/dl/tc.tar.bz2" > "$TP/toolchain/tc.tar.bz2"
run_tc "$TP" "$WORK/dl" "$GOOD_SHA"; rc=$?
check '[ $rc -ne 0 ] && [ ! -e "$TP/toolchain/tc.tar.bz2" ] && [ ! -e "$TP/toolchain/tc" ] && grep -q "has been deleted" "$WORK/out.log"' \
    "an archive that fails its checksum stops the script and is deleted"
run_tc "$TP" "$WORK/dl" "$GOOD_SHA"; rc=$?
check '[ $rc -eq 0 ] && [ -f "$TP/toolchain/tc/.complete" ]' \
    "the next run downloads the archive again and installs it"

# An interrupted extraction as the older script left it: the directory
# exists under its final name, the compiler binary is there, the rest is not.
TP=$WORK/tc3
mkdir -p "$TP/toolchain/tc/bin" "$TP/toolchain/tc.tmp/bin"
printf '#!/bin/sh\necho half\n' > "$TP/toolchain/tc/bin/arm-none-eabi-g++"
chmod +x "$TP/toolchain/tc/bin/arm-none-eabi-g++"
run_tc "$TP" "$WORK/dl" "$GOOD_SHA"; rc=$?
check '[ $rc -eq 0 ] && [ -f "$TP/toolchain/tc/.complete" ] && [ -f "$TP/toolchain/tc/lib.txt" ] && [ ! -e "$TP/toolchain/tc.tmp" ]' \
    "a toolchain directory without the .complete marker is unpacked again in full"

# The unpacked compiler does not run: no marker, nothing under the final name.
TP=$WORK/tc4
run_tc "$TP" "$WORK/dl-broken" "$BROKEN_SHA"; rc=$?
check '[ $rc -ne 0 ] && [ ! -e "$TP/toolchain/tc" ]' \
    "a toolchain whose compiler does not run is not installed"

echo "$([ "$failures" -eq 0 ] && echo "DEPENDENCY SCRIPT TESTS PASSED" || echo "DEPENDENCY SCRIPT TESTS FAILED") ($failures failures)"
[ "$failures" -eq 0 ]
