# Instructions for coding agents

Breakbeat is a Blood package. It turns a result of Blood's `verify` package into one web page that
plays the run. Read [CONTRIBUTING.md](CONTRIBUTING.md) first: its rules apply to you too, and this file
does not repeat them.

## Layout

- `breakbeat/`: the package.
  - `record.blood` runs the checker and turns its answer into a run.
  - `parts.blood` and `derive.blood` take a state apart into rows.
  - `page.blood` chooses the words and writes the page. `assets.blood` is its layout and player.
  - `theme.blood` has the name, the link, the colours and the fonts.
  - The tests are in `parts_tests.blood`, `record_tests.blood` and `truth_tests.blood`. The last one is
    about what a page may say of a model that someone else wrote.
- `last_seat/`: the model of the README's first page.
- `examples/`: three more models, each with a test.
- `docs/`: the front page, `index.html`, and the four pages that `build.sh` writes.
- `checks/`: the scripts that compare the README and the front page with the code, the browser checks, and
  the scan for secrets and private names.
- `workspace.blood` lists the packages, and pins no version of Blood. `package.lock` pins `verify`.

## Commands

CI runs these three, in this order:

```sh
blood pkg update
sh build.sh
sh checks/readme.sh
```

While you work, `blood check` and `blood test --all-reaching` are faster than the whole build.

## What agents get wrong here

- **Editing a page that the build writes.** To change `docs/last_seat.html`, `docs/two-workers.html`,
  `docs/airlock.html` or `docs/leak.html`, change the code or the model, then run `build.sh`.
- **Committing missing pages.** `build.sh` deletes those four pages when it starts, and a build that
  fails leaves them deleted. Fix the cause and build again.
- **Saying more than the checker did.** Only a full proof may become "Holds". When the checker stops at a
  limit or decides nothing, `record` fails with `NotPlayable`. Keep it so: do not turn an error into a
  page.
- **Making a check pass by making it weaker.** Do not delete an assertion, loosen a script in `checks/` or
  silence a lint. If a check is wrong, say why in the pull request.
- **Putting text from a model into the page as HTML.** Names and values can contain anything. They go
  through `script_json` or `html_text` in `page.blood`, and the player writes them with `textContent`.
- **Writing Blood from memory.** The language is new and changes often. `blood guide` prints the guide for
  the version that you have, `blood guide std` the standard library, and `blood guide testing` a part on
  `verify`.
- **Moving to another version of Blood on the way.** `blood pkg update` can change `package.lock`. The
  tested version is in the README, the front page and the changelog too. A move is a pull request of its own.
- **Claiming a check that did not run.** If you have no browsers for `checks/pages.py` or
  `checks/front.py`, write that in the pull request.

Keep the licence files and the copyright lines in `examples/airlock` and `examples/leak`: those models
come from the Blood project. Put no secret, private path or private address in a file or a commit message.
