#!/bin/sh
# Looks for secrets and private names. The privacy workflows run it, and it runs the same way by hand.
#     sh checks/scan.sh get TOOLS                        downloads the scanners into the folder TOOLS
#     sh checks/scan.sh commits TOOLS REPOSITORY COMMIT  scans COMMIT and its whole history
#     sh checks/scan.sh text TOOLS NUMBER HEAD           scans the text of a pull request or an issue
# PRIVACY_PATTERNS has the private names, one regular expression on each line. GITHUB_TOKEN is for a
# private repository, and for `text`. HEAD is the last commit of a pull request, and empty for an issue.
# It exits with 0 when it found nothing, 1 when it found something, and 2 when it could not look.
# It never prints what it found. checks/scan_tests.sh tests it.
set -eu
umask 077
stop() { echo "checks/scan.sh: $1" >&2; exit 2; }

CYPHER=https://raw.githubusercontent.com/butshouldwe/cypher/65aab78af3fe577b5f5f63ac3c21c41cafd16e8a/scripts
GITLEAKS=https://github.com/gitleaks/gitleaks/releases/download/v8.30.1

# get_file ADDRESS SHA256: a file that is already there is not downloaded again, but it is compared.
get_file() {
    file=$tools/${1##*/}
    same() { echo "$2  $file" | sha256sum --check --status 2>/dev/null; }
    same "$@" && return
    curl -fsSL --retry 3 -o "$file" "$1" || stop "cannot download $1"
    same "$@" || { rm -f "$file"; stop "another checksum than expected: $1"; }
}

get() {
    mkdir -p "$tools"
    get_file "$CYPHER/privacy_scan.py" 1ce82c9edd51aa5aa6aeed4ea42b5f06c46c32315a57f00b087000c5dd731daf
    get_file "$CYPHER/thread_check_run.py" 8d7687096a86bf1b2b3bbd8fcfad28438b5523099d8cebec9bd0432bc4db4aa7
    get_file "$GITLEAKS/gitleaks_8.30.1_linux_x64.tar.gz" 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
    tar -xzf "$file" -C "$tools" gitleaks || stop "cannot unpack gitleaks"
}

# Writes the entries of the name list to a file, without empty lines and comments. With no entry the file
# is empty. The programs that run after this do not get the list in their environment.
names() {
    printf '%s\n' "${PRIVACY_PATTERNS:-}" | LC_ALL=C grep -avE '^[[:space:]]*(#|$)' > "$work/names" || true
    unset PRIVACY_PATTERNS
}

commits() {
    names
    [ -s "$work/names" ] || stop "the list of private names has no entry"
    case $2 in '' | -* | *[!A-Za-z0-9._/-]*) stop "this is not the name of a commit" ;; esac

    # A new repository without files: nothing of the change runs, and its .gitattributes has no effect.
    export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
    git init --quiet --bare --template= "$work/repo"
    set -- "$1" "$2" -c http.followRedirects=false
    if [ -n "${GITHUB_TOKEN:-}" ]; then
        FETCH_AUTH="Authorization: Basic $(printf 'x-access-token:%s' "$GITHUB_TOKEN" | base64 -w 0)"
        export FETCH_AUTH
        set -- "$@" --config-env=http.extraHeader=FETCH_AUTH
    fi
    from=$1 commit=$2
    shift 2
    git --git-dir="$work/repo" "$@" fetch --quiet --no-tags -- "$from" "$commit:refs/scan" || stop "cannot fetch $commit"
    unset FETCH_AUTH GITHUB_TOKEN
    id=$(git --git-dir="$work/repo" rev-parse --quiet --verify 'refs/scan^{commit}') || stop "found no commit $commit"
    [ "$(git --git-dir="$work/repo" rev-parse --is-shallow-repository)" = false ] || stop "the history is not complete"

    # `env -i`: no GITLEAKS_* or GIT_* variable reaches a scanner.
    names_code=0
    env -i PATH="$PATH" HOME="$work" PRIVACY_PATTERNS_FILE="$work/names" \
        python3 -I -B "$tools/privacy_scan.py" --repo "$work/repo" --rev "$id" || names_code=$?

    # The default rules, and nothing that the change can add to. -m reads what a merge commit adds, and
    # --text a file that Git takes for binary. The report has the place, and not the text or the path.
    printf '[extend]\nuseDefault = true\n' > "$work/rules.toml"
    : > "$work/ignore"
    printf '%s\n' '{{range .}}HIT {{.RuleID}} commit={{.Commit}} line={{.StartLine}}{{"\n"}}{{end}}' > "$work/report"
    secrets_code=0
    env -i PATH="$PATH" HOME="$work" GIT_CONFIG_NOSYSTEM=1 "$tools/gitleaks" git --no-banner --no-color --redact \
        --ignore-gitleaks-allow --config "$work/rules.toml" --gitleaks-ignore-path "$work/ignore" --exit-code 3 \
        --report-format template --report-template "$work/report" --report-path "$work/found" \
        --log-opts="-m --text $id" "$work/repo" > "$work/said" 2>&1 || secrets_code=$?
    cat "$work/said"
    [ ! -s "$work/found" ] || cat "$work/found"

    if [ "$names_code" -eq 1 ] || [ "$secrets_code" -eq 3 ]; then exit 1; fi
    [ "$names_code" -eq 0 ] || stop "the scan for names did not finish"
    [ "$secrets_code" -eq 0 ] || stop "the scan for secrets did not finish"
    ! grep -q ' ERR ' "$work/said" || stop "the scan for secrets had an error"
    grep -qE ' [1-9][0-9]* commits scanned' "$work/said" || stop "the scan for secrets read no commit"
    echo "checks/scan.sh: found nothing in $id and its history"
}

# The helper fails when the list is empty. For a pull request, it also sets the status of the commit.
text() {
    names
    code=0
    PRIVACY_PATTERNS_FILE="$work/names" python3 -I -B "$tools/thread_check_run.py" --thread "$1" --pending-head "$2" || code=$?
    exit "$code"
}

case "${1:-} $#" in "get 2" | "commits 4" | "text 4") ;; *) stop "the first lines of this file say how to call it" ;; esac
do=$1 tools=$2
shift 2
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$do" "$@"
