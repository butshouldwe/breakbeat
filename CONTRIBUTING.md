# Contributing

Bug reports, ideas and questions are welcome: open an issue with the form that fits. Report a security
problem privately, as [SECURITY.md](SECURITY.md) describes. Everyone who takes part follows the
[code of conduct](CODE_OF_CONDUCT.md).

To send a change, fork the repository, make a branch from `main`, and open a pull request to `main`. Keep
it to one concern. A maintainer reviews and merges it.

## Before you open a pull request

You need the newest Blood, Git, and Clang 16 or newer. `blood --version` shows the version that you have,
and `blood update` gets the newest one. On Windows, run Blood's installer again instead.
Commit your change, then run the same checks as CI:

```sh
blood pkg update
sh build.sh
sh checks/readme.sh
```

`blood pkg update` changes `package.lock` when Blood is newer than the lock. Leave that file out of a
change about something else.

`build.sh` writes the pages in `docs/`. When they change, commit them too. CI fails if a page in `docs/`
differs from the page that it builds.

`checks/readme.sh` runs the commands of the README's first page against your last commit.

If you change how a page looks, also run `python3 checks/pages.py`. It needs Playwright for Python with
Chromium and WebKit. CI does not run it.

`docs/index.html` is the front page, and it is written by hand. `build.sh` runs `checks/front.sh`, which
fails if a command, a piece of code or a colour there differs from its source. If you change the front
page or `docs/last_seat.html`, also run `python3 checks/front.py`, which measures the page in both
browsers. `python3 checks/preview.py` makes `docs/preview.png` again, the picture for link previews and
the README. CI runs neither.

`checks/scan.sh` is the scan for secrets and private names, described below. If you change it, also run
`sh checks/scan_tests.sh`, as CI does. It downloads the scanners.

## The scans of a pull request

Two scans look for secrets and private names. One reads each commit in the history of your branch: the
message, the file names and the content, also what a later commit deletes. The other reads the title, the
description, the comments and the reviews. A failure never prints what it found, so if you cannot tell what
is wrong, ask in the pull request, and a maintainer will help.

## Rules

- New behaviour comes with a test. A bug fix comes with a test that fails on the old code. Say in the
  pull request that you saw it fail. `build.sh` runs all the tests, and `blood test --all-reaching` runs
  only them.
- Every step, value, count and verdict on a page comes from the checker. Never type one in.
- Breakbeat uses only the standard library and `verify`. A page is one file and makes no network
  request by itself.
- The code blocks in the README are the files in this repository. Change both together. `build.sh`
  compares them.

## AI assistance

AI assistance is welcome. Tell us when you used it, with the box in the pull request. You own the change:
you understand it, and you can answer for each line. It gets the same review and the same checks as any
other change. [AGENTS.md](AGENTS.md) has instructions for a coding agent.

## Licence

Your contribution comes under the [MIT licence](LICENSE) of this repository. There is no contributor
licence agreement (CLA) to sign, and commits need no DCO sign-off.
