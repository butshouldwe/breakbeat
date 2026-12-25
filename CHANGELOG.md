# Changelog

This file lists the changes in each version of Breakbeat. The version is in `breakbeat/package.blood`.
Each release has the tag `v<version>`, and its release on GitHub gives the date.

## 0.1.0

The first release. It is tested on Blood v0.0.23, and CI runs the same checks on the newest release
each day.

- `record` checks a model with Blood's `verify` package and keeps the answer: a run that breaks a rule, a
  state with no way out, or a proof with the number of states checked.
- `record_promise` does the same for a promise about the future. A run that breaks one is shown with the
  loop that can repeat forever.
- `on_fix` plays the failing steps on a second design. The page marks each step that the second design
  refuses, and says what the checker found when it tried the whole second design.
- `page` puts one or more designs on one page, a single HTML file that makes no network request by itself.
  It plays step by step, with buttons or the keyboard, in light or dark. Each run can also be read as text.
- `@derive(breakbeat.Parts)` makes a row from each part of the state. You can also write `Parts` by hand.
- `Story`, with `record_told`, `record_promise_told` and `on_fix_told`, lets a model word its own steps.
- A model that `verify` folds is counted in groups of equivalent states, and the page says so.
- When the checker reaches a limit or decides nothing, `record` fails with `NotPlayable` and makes no page.
- There are four example models: the last seat, two workers, an airlock, and a container that never closes.

The README lists [what it cannot do](README.md#what-it-cannot-do).
