#!/bin/sh
# Runs the commands of "Your first page" in README.md in an empty folder, and fails if the page
# differs from the one in this repository. The commands stay as they are, except for the address:
# it becomes a local copy of the current commit. Changes that are not committed are not tested.
set -eu
cd "$(dirname "$0")/.."
PAGE="$PWD/docs/last_seat.html"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
fail() { echo "checks/readme.sh: $1" >&2; exit 1; }

[ -z "$(git status --porcelain)" ] || echo "note: this folder has changes that are not committed, and they are not tested"

# The version in the README is the version of the package, and every install command is the same.
version=$(sed -n 's/^ *version: "\(.*\)"$/\1/p' breakbeat/package.blood)
install="blood pkg add github:butshouldwe/breakbeat@v$version --path breakbeat"
[ "$(grep 'pkg add github:' README.md | sed 's/^ *//' | sort -u)" = "$install" ] || fail "README.md must always say: $install"

git clone -q --bare . "$work/breakbeat.git"
git -C "$work/breakbeat.git" tag -f "v$version" "$(git rev-parse HEAD)" > /dev/null

# The shell blocks of the section, in order. The model is pasted where the README shows it.
sh checks/block.sh main.blood > "$work/main.blood"
awk -v paste="cp '$work/main.blood' main.blood" '
    /^## / { here = $0 == "## Your first page"; next }
    !here { next }
    /^```sh$/ { inside = 1; next }
    /^```blood$/ { print paste; next }
    /^```$/ { inside = 0; next }
    inside { print }
' README.md > "$work/as-written"
sed "s|github:butshouldwe/breakbeat@v$version|file://$work/breakbeat.git --tag v$version|" "$work/as-written" > "$work/commands"

mkdir "$work/empty"
(cd "$work/empty" && sh -eux "$work/commands") || fail "a command in README.md failed"
found=$(find "$work/empty" -name last_seat.html)
[ -n "$found" ] || fail "the commands in README.md wrote no last_seat.html"
cmp "$found" "$PAGE" || fail "the page from README.md differs from $PAGE"
echo "README.md: the commands work in an empty folder, and the page is the same"
