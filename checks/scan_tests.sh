#!/bin/sh
# Tests checks/scan.sh: it makes small repositories with a made-up name or key in them, and fails if a
# scan does not find it, prints it, or says "clean" when it could not look.
#     sh checks/scan_tests.sh [TOOLS]
# TOOLS is a folder for the scanners. Without it, they are downloaded each time.
set -eu
cd "$(dirname "$0")"
SCAN=$PWD/scan.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
TOOLS=${1:-$work/tools}
export HOME="$work" GIT_CONFIG_NOSYSTEM=1
unset GITHUB_TOKEN PRIVACY_PATTERNS
git config --global user.name test
git config --global user.email test@example.com
git config --global init.defaultBranch main

# Both are made up here. No file has the key, because then a scan of this repository would find it.
NAME=quimbleforth
KEY=glpat-$(LC_ALL=C tr -dc 'a-z0-9' < /dev/urandom | head -c 20)
bad=0

# expect CODE WHAT COMMAND...: the command exits with CODE, and prints neither the name nor the key.
expect() {
    want=$1 what=$2 code=0
    shift 2
    "$@" > "$work/said" 2>&1 || code=$?
    if [ "$code" -ne "$want" ]; then
        echo "BAD  $what: exit code $code, not $want"
    elif grep -qiaF -e "$NAME" -e "$KEY" "$work/said"; then
        echo "BAD  $what: the output has what the scan found"
    else
        echo "ok   $what"
        return
    fi
    sed "s/$NAME/(name)/Ig; s/$KEY/(key)/g; s/^/     /" "$work/said"
    bad=$((bad + 1))
}
scan() { PRIVACY_PATTERNS=$NAME sh "$SCAN" commits "$TOOLS" "$@"; }
commit() { git add -A && git commit -qm "$1"; }

git init -q "$work/hub"
cd "$work/hub"
echo one > a.txt; commit one
echo two > a.txt; commit two
branch() { git checkout -q main && git checkout -qb "$1"; }

branch key-deleted;  echo "k = \"$KEY\"" > b.txt; commit add; rm b.txt; commit remove
branch name-deleted; echo "by $NAME" > b.txt; commit add; rm b.txt; commit remove
branch name-message; echo b > b.txt; commit "thanks $NAME"
branch name-path;    echo b > "$NAME.txt"; commit add
branch side;         echo b > b.txt; commit side
branch key-merge;    echo c > c.txt; commit other
git merge -q --no-commit side > /dev/null 2>&1; echo "k = \"$KEY\"" > d.txt; commit merge; rm d.txt; commit remove
branch key-allowed;  echo "k = \"$KEY\" # gitleaks:allow" > b.txt
printf '[[rules]]\nid = "none"\nregex = "nothing-has-this"\n' > .gitleaks.toml; commit add
echo "$(git rev-parse HEAD):b.txt:gitlab-pat:1" > .gitleaksignore; commit ignore
branch key-hidden;   echo '* -diff' > .gitattributes; echo "k = \"$KEY\"" > b.txt; commit add
branch key-binary;   printf '\000\nk = "%s"\n' "$KEY" > b.dat; commit add
git checkout -q --orphan empty; git rm -rqf .; git commit -q --allow-empty -m empty
git checkout -q main

expect 0 "get the scanners" sh "$SCAN" get "$TOOLS"
expect 0 "nothing planted" scan . main
expect 0 "a commit by its id" scan "file://$PWD" "$(git rev-parse main)"
for ref in key-deleted name-deleted name-message name-path key-merge key-allowed key-hidden key-binary; do
    expect 1 "$ref" scan . "$ref"
done
expect 1 "a GITLEAKS_* variable" env GITLEAKS_CONFIG_TOML='[[rules]]
id = "none"
regex = "nothing-has-this"' PRIVACY_PATTERNS="$NAME" sh "$SCAN" commits "$TOOLS" . key-deleted

# A scan that cannot look must not pass.
expect 2 "no name list" sh "$SCAN" commits "$TOOLS" . main
for list in '' '

  ' '# a comment
  # and another'; do
    expect 2 "a name list with no entry" env PRIVACY_PATTERNS="$list" sh "$SCAN" commits "$TOOLS" . main
    expect 2 "a name list with no entry, for text" env PRIVACY_PATTERNS="$list" \
        GITHUB_REPOSITORY=none/none GITHUB_TOKEN=none sh "$SCAN" text "$TOOLS" 1 ''
done
expect 2 "a ref that does not exist" scan . no-such-ref
expect 2 "a commit that does not exist" scan . 1234567890123456789012345678901234567890
expect 2 "an empty ref" scan . ''
expect 2 "0 commits scanned" scan . empty
git clone -q --depth=1 "file://$PWD" "$work/shallow"
expect 2 "a shallow repository" scan "$work/shallow" main
sed 's/ fetch / fetch --depth=1 /' "$SCAN" > "$work/shallow.sh"
! cmp -s "$SCAN" "$work/shallow.sh" || { echo "BAD  found no fetch in scan.sh"; bad=$((bad + 1)); }
expect 2 "a fetch of only the last commit" env PRIVACY_PATTERNS="$NAME" sh "$work/shallow.sh" commits "$TOOLS" "file://$PWD" name-deleted

# A `curl` that brings other files.
mkdir "$work/bin"
printf '#!/bin/sh\nwhile [ "$1" != -o ]; do shift; done\necho changed > "$2"\n' > "$work/bin/curl"
chmod +x "$work/bin/curl"
expect 2 "a download with another checksum" env PATH="$work/bin:$PATH" sh "$SCAN" get "$work/other"
grep -q "another checksum than expected: .*/privacy_scan.py" "$work/said" || { echo "BAD  the changed file was not refused"; bad=$((bad + 1)); }

echo "$bad problems"
[ "$bad" -eq 0 ]
