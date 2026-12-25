#!/bin/sh
# Checks, tests and lints everything, then writes the example pages. Stops at the first failure.
set -eu
cd "$(dirname "$0")"
PAGES="docs/last_seat.html docs/two-workers.html docs/airlock.html docs/leak.html"
mkdir -p docs
rm -f $PAGES
trap 'code=$?; [ $code -eq 0 ] || rm -f $PAGES last_seat.html leak.html .readme-file; exit $code' EXIT

echo "== README"
readme() { sh checks/block.sh "$1" > .readme-file; diff .readme-file "$2" || { echo "README.md and $2 differ" >&2; exit 1; }; }
readme "main.blood" last_seat/main.blood
readme "examples/leak/main.blood" examples/leak/main.blood
rm -f .readme-file
sh checks/front.sh

echo "== check" && blood check
echo "== test" && blood test --all-reaching
echo "== lint" && blood lint
echo "== pages"
blood run last_seat.main
mv last_seat.html docs/last_seat.html
blood run two_workers.main -- docs/two-workers.html
blood run airlock.main -- docs/airlock.html
blood run leak.main
mv leak.html docs/leak.html
ls -l $PAGES
