# Breakbeat

[![BloodPkg](https://bloodpkg.org/badge/butshouldwe/breakbeat.svg)](https://bloodpkg.org/pkg/butshouldwe/breakbeat/)

Blood's `verify` package walks every state of a model and finds a run that breaks a rule. It
reports that run as text. Breakbeat turns the same result into one web page that plays the run step
by step.

[![A replay of two buyers and one free seat, stopped at step 4. Ann has a ticket, Bob pays too, and the step is marked in red: "last seat: sold twice".](docs/preview.png)](https://butshouldwe.com/breakbeat/)

[Play this run in your browser](https://butshouldwe.com/breakbeat/).

- Rows are the parts of the state, columns are the steps. A value that does not change is one bar.
- The step that breaks the rule is marked, with the name of the rule.
- The same steps can play on a second model, the fix. Each step that it refuses is marked.
- A design with a full proof shows "Holds", the number of states checked, and that the checker found no
  broken rule or promise.
- Each run can also be read as text, with the checker's own line.

Breakbeat 0.1.0 is tested on Blood v0.0.26, on Linux only. We have not tried it on macOS
or Windows yet. CI runs the same checks on the newest release each day.
Blood is pre-alpha, so a later release can break this package.
Breakbeat uses only the standard library and `verify`.

Breakbeat is maintained, and it is pre-1.0, so a new version can change how you call it.
[CHANGELOG.md](CHANGELOG.md) lists the changes, and [CONTRIBUTING.md](CONTRIBUTING.md) says how to help.

## Your first page

This example starts with an empty folder and ends with a page. Two buyers look at the last free
seat, and both pay for it. You need the newest [Blood](https://github.com/anomalyco/blood), Git, and
Clang 16 or newer. `blood --version` shows the version that you have, and `blood update` gets the newest
one. On Windows, run Blood's installer again instead.

**1. Make a package, and add Breakbeat.**

```sh
blood new last_seat
cd last_seat
blood pkg add github:butshouldwe/breakbeat@v0.1.0 --path breakbeat
blood pkg add verify
```

The first `blood pkg add` can take some minutes, because it gets Blood's package repository.

**2. Paste this model** over everything in `main.blood`:

```blood
/// Two buyers, one seat left. The rule: the seat is never sold twice.
namespace last_seat

@derive(Copy, Eq, Hash, breakbeat.Parts)
enum Buyer { Waiting, SawFreeSeat, HasTicket }

/// Each field is a row on the page.
@derive(Copy, Eq, Hash, breakbeat.Parts)
struct State { ann: Buyer, bob: Buyer, tickets_sold: u64 }

@derive(Copy, Eq)
enum Action { AnnLooks, BobLooks, AnnPays, BobPays }

/// The model. `check_on_pay` is the fix: look again at the moment of payment.
@derive(Copy)
struct Shop { check_on_pay: bool }

/// The names of the steps.
impl verify.Named<Action> for Shop {
    fn action_name(_m: Self, a: Action) -> str {
        match a {
            .AnnLooks => "Ann looks",
            .BobLooks => "Bob looks",
            .AnnPays => "Ann pays",
            .BobPays => "Bob pays",
        }
    }
}

/// The state after `a`, or `None` when `a` is not allowed in `s`.
fn next(m: Shop, s: State, a: Action) -> Option<State> {
    let ann = a is .AnnLooks | .AnnPays
    let buyer = if ann { s.ann } else { s.bob }
    if a is .AnnLooks | .BobLooks {
        if buyer != Buyer.Waiting || s.tickets_sold > 0 { return .None }
        return .Some(if ann { State { ann: .SawFreeSeat, ..s } } else { State { bob: .SawFreeSeat, ..s } })
    }
    if buyer != Buyer.SawFreeSeat { return .None }
    if m.check_on_pay && s.tickets_sold > 0 { return .None }
    let sold = State { tickets_sold: s.tickets_sold + 1, ..s }
    .Some(if ann { State { ann: .HasTicket, ..sold } } else { State { bob: .HasTicket, ..sold } })
}

impl verify.Model<State, Action> for Shop {
    fn init(_m: Self, mut out: Vec<State>) {
        out.push(State { ann: .Waiting, bob: .Waiting, tickets_sold: 0 })
    }
    fn actions(m: Self, s: State, mut out: Vec<Action>) {
        let all: [Action; 4] = [.AnnLooks, .BobLooks, .AnnPays, .BobPays]
        for a in all {
            if next(m, s, a) is .Some(_) { out.push(a) }
        }
    }
    fn step(m: Self, s: State, a: Action) -> Option<State> { next(m, s, a) }
    fn check(_m: Self, s: State, mut broken: Vec<verify.FailureId>) {
        // The page shows both parts: "last seat: sold twice".
        if s.tickets_sold > 1 { broken.push(verify.FailureId.invariant("last seat", verify.FailureKind.Custom("sold twice"))) }
    }
}

pub fn main() -> u8 needs { std.sys.Fs, std.sys.Stdio } {
    try {
        // `record` checks a design, and keeps the answer together with the design.
        let bad = breakbeat.record(verify.spec<Shop, State, Action>(Shop { check_on_pay: false }), .{ name: "tickets" })?
        let fix = breakbeat.record(verify.spec<Shop, State, Action>(Shop { check_on_pay: true }), .{ name: "tickets" })?
        let p = breakbeat.page("The last seat", "Two buyers, one seat left. The rule: the seat is never sold twice.")
        // `on_fix` plays the failing steps on the second design too.
        p.add("Pay without a second look", "Each buyer looks first and pays later.", bad.on_fix("Check again on payment", fix)?)
        p.add("Check again on payment", "A payment goes through only while the seat is free.", fix)
        std.sys.write_text("last_seat.html", p.html())?
        0
    } catch {
        breakbeat.NotPlayable { kind, why } => {
            std.sys.Stdio.eprintln("no page: ${kind}: ${why}")
            1
        },
        std.sys.IoError { path, .. } => {
            std.sys.Stdio.eprintln("cannot write ${path}")
            1
        },
    }
}
```

**3. Run it.**

```sh
blood run
```

The page is `last_seat.html`, next to `main.blood`. Open it in a browser. `blood run` writes to the
folder that you run it in, at the path that `main` gives to `write_text`.

The same package is in this repository, in `last_seat/`. `sh checks/readme.sh` runs the commands above
in an empty folder, and fails if the page differs from the one in this repository.

## Add it to a model that you have

No model yet? Start with [Your first page](#your-first-page). If you have a model:

1. Get the newest Blood: `blood --version` shows the version that you have, and `blood update` gets the
   newest one. On Windows, run Blood's installer again instead. If Blood says that
   `package.blood` pins an older version, delete the `toolchain` line in that file.
   Then run these commands in the folder of your package. Skip the last one if the package
   already has `verify`, in `deps` or in `test_deps`.

   ```sh
   blood pkg add github:butshouldwe/breakbeat@v0.1.0 --path breakbeat
   blood pkg add verify
   ```

2. Add `breakbeat.Parts` to the `@derive(...)` line of your state, and of each type inside it. The type of
   your actions needs `Eq`.
3. Implement `verify.Named` for the model, if it does not have it. It names the steps.
4. Write a `main` like the one above.

**One button for each design.** Call `p.add` once for each design. The first one opens first.

**The second design.** `on_fix` plays the failing steps on another design with the same actions. It
takes what `record` gave for that design. As in the checker, a step is possible only when `actions` lists
it in that state and `step` allows it. Otherwise the second design refuses it.

What the page says about the whole second design is the checker's answer for the same model that the
second track plays. Labels are only names on the page.

A proof covers only the rules that this model checks. Breakbeat cannot compare the rules of two models.
So write one model with a switch, as in the examples: then both designs have the same `check`. If the
second design is another model and does not check the rule that broke, its proof says nothing about that
rule. The page notices this only when the rows of the failing run end with the same values there.

**The name of a rule.** The page shows both parts of the `FailureId`: `invariant("last seat",
Custom("sold twice"))` becomes "last seat: sold twice".

**A state with no way out.** Pass `deadlock: true` to `record`, for both designs. The page says
whether the second design is stuck there too.

**Better words.** Each step says the action and what changed. To write your own, implement
`breakbeat.Story` for the model, and call `record_told` (or `record_promise_told`) and `on_fix_told`.
`sentence` gives the sentence. `step_name` is optional, and gives a short heading when the name of an
action does not say what it does in this state. Return `.None` to keep the default.
`examples/airlock/main.blood` has both.

**Better values.** To word a value yourself, implement `breakbeat.Parts` by hand and return
`Cell.Text`, as in `examples/two_workers/model.blood`. If your words are the same for two different values,
the page cannot show that change, and the sentence says "no row changes". Inside a larger value, such as a
list, a text has quotes when it is empty or holds a character of the layout, such as a comma or a bracket.

**Another name or look.** The display name, its link, the colours and the fonts are all in
`breakbeat/theme.blood`. To change them, copy the `breakbeat` folder into your workspace, and depend on
that copy.

## Play a loop that never ends

Some rules are promises, such as "the service always comes back to zero held containers". A run
breaks a promise with a loop that can repeat forever. The model states its promises in
`verify.Temporal`. Call `record_promise` in place of `record`, for each design. It walks every state,
then checks the promises on that walk.

**The `name` that you pass is the promise that the page shows.** The checker reports only the kind of
promise, so the page adds, for example, "it stops happening".

`examples/leak/main.blood`:

```blood
/// Writes the page for a promise about the future: the service keeps returning to zero held containers.
namespace leak

/// The page shows this name as the promise.
const PROMISE: str = "held returns to zero"

priv fn run_of(fixed: bool) -> breakbeat.Run<LeakModel, LeakState, LeakAct> fails { breakbeat.NotPlayable } {
    breakbeat.record_promise(verify.spec<LeakModel, LeakState, LeakAct>(LeakModel { fixed }), .{ name: PROMISE })?
}

pub fn main() -> u8 needs { std.sys.Fs, std.sys.Stdio } {
    try {
        let fix = run_of(true)?
        let p = breakbeat.page("A container that never closes", "A service opens and closes containers. The promise: it always comes back to zero held containers. After \"rot\", the handle that closes the container no longer works.")
        p.add("Need a live handle", "Once the handle fails, the only choice is to idle forever.", run_of(false)?.on_fix("Allow close anyway", fix)?)
        p.add("Allow close anyway", "Close stays possible after rot, and an action that stays possible must run in the end.", fix)
        std.sys.write_text("leak.html", p.html())?
        0
    } catch {
        breakbeat.NotPlayable { kind, why } => {
            std.sys.Stdio.eprintln("no page: ${kind}: ${why}")
            1
        },
        std.sys.IoError { path, .. } => {
            std.sys.Stdio.eprintln("cannot write ${path}")
            1
        },
    }
}
```

For a loop, the page names each action that the second design allows inside the loop and the failing
design does not. Here that is `close`.

## Fold a model

When parts of a model are interchangeable, `verify` can check one state for each group of equivalent
states. Implement `verify.Symmetric` for the model, then add `.fold()` where you make the spec, before
you use it:

```blood
let spec = verify.spec<MyModel, MyState, MyAction>(MyModel { n: 7 }).fold()
```

Give this spec to `record`. The page then says "44 groups of equivalent
states checked", because the count is the number of groups. The model without `fold` has more states,
and the page does not know how many. `verify` cannot prove a promise on a folded model.

## What it cannot do

- It shows a full proof or a run of actions. When the checker stops at a limit (`Bounded`) or decides
  nothing (`Unknown`), `record` fails with `NotPlayable`, which names the kind. So `on_fix` needs a
  second design that the checker can finish. The same error covers a model with no starting state
  (`InitNone`), two fairness laws that share a bit (`DuplicateLawBit`), and a run that the model does
  not repeat (`Mismatch`). `on_fix` also fails with `Mismatch` when a replayed step breaks a rule on a
  design that has a proof.
- When `canonical` of a folded model is wrong, the checker does not say from which starting state. If more
  than one can take the steps, `record` fails with `SymmetryNonIdempotent` or `SymmetryUnsound`. Record the
  model with one starting state to see the run.
- `record_promise` checks a promise only after a walk that saw every state and broke no rule. Otherwise it
  fails with what the walk found: `Violated` for a broken rule, `Deadlock` for a state with no way out, or
  the limit (`Bounded`). To play that run, call `record`.
- It runs the checker itself, with `try_explore` and `try_liveness`. It does not take a verdict from
  you, and it does not play a random campaign or a test against real code.
- A proof covers only the rules that this model checks, and a model without `check` has none. "Holds" means
  that the checker tried the whole design and found no broken rule. Breakbeat cannot compare the rules of
  two models, so for a second design use the same model with a switch.
- A proof does not record whether the checker looked for dead ends. The page says so when it compares
  a dead end.
- It lists the possible actions of a design by name. When two actions have the same name, a loop can fail
  to name an action that only the second design allows.
- `Parts` covers numbers up to 64 bits, `bool`, `str`, `Option`, `Box`, `Vec`, `Set`, `Map`, tuples of
  2 or 3, and arrays of 1 to 8 or 16 items. For another type, write the one function by hand.
- The page needs JavaScript. It makes no network request by itself. Runs of up to 120 steps are
  tested.

## Build the examples

A new copy of this repository needs `verify` first. That can take some minutes:

```sh
blood pkg update
sh build.sh
```

`build.sh` checks, tests and lints everything, then writes these pages to `docs/`: `last_seat.html`,
`two-workers.html`, `airlock.html` and `leak.html`. It stops at the first failure and then leaves no
page.

`python3 checks/pages.py` then opens each page in Chromium and WebKit. It measures that no text is cut at
any step on a phone, and that a press on the player leaves a whole chart on the screen.
`python3 checks/front.py` does the same for the front page. Both need Playwright for Python, and together
they take some minutes. `build.sh` does not run them.

## The two-worker example, in plain words

Two workers, 1 and 2, share one job and one record. **The rule: the two workers are never both
Running.**

### The state

| Part | Values | At the start |
| --- | --- | --- |
| Worker 1, worker 2 | Idle, Ready (it looked and saw a free job), Running | Idle |
| Record | free, claimed by W, timed out with W still on it (W is 1 or 2) | free |
| Copy 1, copy 2 | none, or a value of the record plus a mark: current or out of date | none |

There is one starting state. Copy 1 belongs to worker 1, and copy 2 to worker 2.

**Writing the record** always does two things: it sets the record, and it marks every copy that
exists as out of date. This is so even when the new value equals the old one.

### The three checks

Each check is a switch. All three on is the fix. Each broken design has one switch off.

1. **One step:** look and claim are one step.
2. **Wait for stop:** a timed-out claim becomes free only when its worker has stopped.
3. **Unchanged:** a copy is written back only if the record was not written since it was read.

### The actions

Each action is for one worker W, except the time-out. An action that is not allowed changes nothing.
Parts that are not named stay as they are.

| Action | Allowed when | What it changes |
| --- | --- | --- |
| W looks | W is Idle and the record is free. This is the same with check 1 on or off | W becomes Ready |
| W starts, check 1 on | W is not Running and the record is free | W becomes Running. Write the record: claimed by W |
| W starts, check 1 off | W is Ready (the record does not matter) | The same |
| W stops | W is Running | W becomes Idle. If the record is claimed by W, or timed out with W still on it, write the record: free. Otherwise the record is not written |
| The claim times out | The record is claimed by some worker V | If check 2 is on and V is Running, write the record: timed out with V still on it. Otherwise write the record: free |
| W reads the record | Always | W's copy becomes the present value of the record, marked current. This replaces an older copy |
| W writes its copy back | W has a copy. If check 3 is on, the copy must also be current. Checks 1 and 2 do not affect this action | Write the record: the value in the copy, exactly as it was read. Then W's copy becomes none |

Two states are the same when all five parts are equal, the marks included. The checker looks at every
state that these actions can reach, and stops at the first state that breaks the rule.

## Licence

Breakbeat is under the [MIT licence](LICENSE). The models in `examples/airlock` and `examples/leak` are
copies from the Blood project, Copyright (c) 2026 Anomaly, under the MIT licence in the same folders.

[CONTRIBUTING.md](CONTRIBUTING.md) says how to send a change. [SECURITY.md](SECURITY.md) says how to
report a security problem.
