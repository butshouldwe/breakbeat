#!/bin/sh
# Compares docs/index.html with the files that it quotes, and fails if they differ:
#   - each <pre data-readme="LINE"> is the whole code block that follows LINE in README.md;
#   - the two <pre data-excerpt>, the model and the main, are together the whole of last_seat/main.blood;
#   - each other <code> is in README.md, and the colours are those of breakbeat/theme.blood;
#   - the version is the version of the package, and the tested version of Blood is the one in README.md;
#   - the tag to install, and the link to it, are those of that version.
# It needs only a shell and awk.
set -eu
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
fail() { echo "checks/front.sh: $1" >&2; exit 1; }
PAGE=docs/index.html

plain() { sed 's/<[^>]*>//g; s/&lt;/</g; s/&gt;/>/g; s/&quot;/"/g; s/&#39;/'"'"'/g; s/&amp;/\&/g'; }
# Whether the whole of the file $1 is one part of the file $2.
within() {
    awk 'FNR == NR { want = want $0 "\n"; next } { all = all $0 "\n" } END { exit !(want != "" && index(all, want)) }' "$1" "$2"
}

# The commands. A block in a list has spaces before each line of it.
grep -o '<pre data-readme="[^"]*"' "$PAGE" | sed 's/^[^"]*"//; s/"$//' > "$work/places"
[ "$(wc -l < "$work/places")" -eq 2 ] || fail "$PAGE must quote two blocks of commands from README.md"
while IFS= read -r place; do
    awk -v place="$place" '
        !on && index($0, "<pre data-readme=\"" place "\">") { on = 1; sub(/^.*<pre [^>]*>/, "") }
        on && /<\/pre>/ { exit }
        on { print }
    ' "$PAGE" | plain > "$work/page"
    awk -v place="$place" '
        !found { found = $0 == place; next }
        !on && /^ *```sh$/ { on = 1; next }
        on && /^ *```$/ { exit }
        on { sub(/^ +/, ""); print }
    ' README.md > "$work/readme"
    [ -s "$work/readme" ] || fail "README.md has no commands after: $place"
    diff "$work/page" "$work/readme" || fail "the commands in $PAGE differ from README.md, after: $place"
done < "$work/places"

# One empty line is between the model and the main.
awk '
    !on && /<pre data-excerpt>/ { on = 1; if (n++) print ""; sub(/^.*<pre data-excerpt>/, "") }
    on && /<\/pre>/ { on = 0 }
    on { print }
' "$PAGE" | plain > "$work/excerpts"
diff "$work/excerpts" last_seat/main.blood || fail "the model and the main in $PAGE differ from last_seat/main.blood"

grep -o '<code>[^<]*</code>' "$PAGE" | plain | sort -u > "$work/codes"
[ -s "$work/codes" ] || fail "found no code in $PAGE"
while IFS= read -r code; do
    grep -qF -- "$code" README.md || fail "README.md does not have this code: $code"
done < "$work/codes"

awk '/^"##/ { exit } on { print } /r##"/ { on = 1 }' breakbeat/theme.blood > "$work/theme"
within "$work/theme" "$PAGE" || fail "the colours and fonts in $PAGE differ from breakbeat/theme.blood"

version=$(sed -n 's/^ *version: "\(.*\)"$/\1/p' breakbeat/package.blood)
tested() {
    grep -o "Breakbeat [^ ]* is tested on Blood v[0-9.]*[0-9], on Linux only" "$1" ||
        fail "$1 must name the tested version of Blood and say ', on Linux only'"
}
page=$(tested "$PAGE")
readme=$(tested README.md)
[ "$page" = "$readme" ] || fail "$PAGE says \"$page\", and README.md says \"$readme\""
case $page in "Breakbeat $version is "*) ;; *) fail "$PAGE and README.md must name version $version" ;; esac
tag="from the <a href=\"https://github.com/butshouldwe/breakbeat/tree/v$version\">tag v$version</a>."
grep -qF "$tag" "$PAGE" || fail "$PAGE must say this, with the link: $tag"
echo "$PAGE: the commands, the code, the colours and the versions are the same"
