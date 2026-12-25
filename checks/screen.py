"""What a visitor has on the screen after a press, and the errors that a window reports by itself.

checks/pages.py and checks/front.py use this for a replay on its own page and for the one in the frame.
"""
# A phone, the same phone between the bars of its browser, the same phone on its side, and a laptop.
SIZES = {
    "390x844 touch": {"viewport": {"width": 390, "height": 844}, "has_touch": True, "is_mobile": True},
    "390x664 touch": {"viewport": {"width": 390, "height": 664}, "has_touch": True, "is_mobile": True},
    "844x390 touch": {"viewport": {"width": 844, "height": 390}, "has_touch": True, "is_mobile": True},
    "1280x800": {"viewport": {"width": 1280, "height": 800}},
}
BUTTONS, KEYS = ("play", "back", "next", "jump"), ("Space", "ArrowLeft", "ArrowRight", "End")

# "ResizeObserver loop" is such an error. It reaches the window, and not always the console.
WINDOW_ERRORS = "window.windowErrors = []; addEventListener('error', e => windowErrors.push(e.message));"

# Runs in the replay. Every place is counted from the top of the visitor's screen.
SEE = """() => {
  const frame = window.frameElement, view = frame ? parent : window, down = frame ? frame.getBoundingClientRect().top : 0;
  const place = e => { const r = e.getBoundingClientRect(); return [r.top + down, r.bottom + down]; };
  const dock = place(document.querySelector('.dock')), high = view.innerHeight;
  const charts = [...document.querySelectorAll('.track')].map(place);
  return {
    whole: charts.some(([top, bottom]) => top >= Math.max(0, dock[1]) - 1 && bottom <= high + 1),
    // A chart that does not fit shows from its top. In a frame, the 14 pixels above the chart stay.
    top: charts.some(([top, bottom]) => dock[1] - dock[0] + bottom - top > high - (frame ? 14 : 0) && top >= dock[1] - 1 && top <= dock[1] + 15),
    controls: dock[0] >= -1 && dock[1] <= high + 1,
    at: Math.round(view.scrollY), charts, dock, high, step: document.querySelector('#say small').textContent,
  };
}"""


def window_errors(tab):
    return [f"window error: {e}" for frame in tab.frames for e in frame.evaluate("window.windowErrors || []")]


def settle(tab, still=6):
    """Waits until the page did not move for some frames. Returns the places that it was at."""
    return tab.evaluate("""still => new Promise(done => {
      const places = [scrollY]; let same = -6;
      requestAnimationFrame(function look() {
        if (scrollY === places.at(-1)) same++; else { places.push(scrollY); same = 0; }
        same < still ? requestAnimationFrame(look) : done(places);
      });
    })""", still)


def presses(tab, replay, calm):
    """What is wrong after each press. `replay` is the frame that has the player."""
    # At the end of the page, a step can make the page one pixel shorter. That is not a move.
    far = lambda a, b: abs(a["at"] - b["at"]) > 1
    noise = []
    touch = tab.evaluate("matchMedia('(pointer: coarse)').matches")
    move = lambda y: (tab.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", y), settle(tab))
    # The worst place to press a button: the controls end where the screen ends, so no chart shows.
    move(0)
    was = replay.evaluate(SEE)
    low = max(0, was["dock"][1] - was["high"])
    ends = {"the top": 0, "the end": 10**6}
    cases = [(b, "the controls", low) for b in BUTTONS] + [(k, name, y) for k in KEYS for name, y in ends.items()]
    for press, name, y in cases:
        what = f"{press} from {name}"
        # Play starts again from the last step. The other presses start one step before it.
        plays = press in ("play", "Space")
        replay.evaluate("plays => { document.activeElement.blur(); document.getElementById('jump').click(); if (!plays) document.getElementById('back').click(); }", plays)
        settle(tab)
        move(y)
        before = replay.evaluate(SEE)
        if press in BUTTONS:
            button = replay.locator("#" + press)
            button.tap() if touch else button.click()
        else:
            replay.evaluate("key => document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))", " " if press == "Space" else press)
        step = replay.evaluate(SEE)["step"]
        places = settle(tab)
        after = replay.evaluate(SEE)
        if before["whole"] and far(before, after):
            noise.append(f"{what}: moves the page, and a whole chart was on the screen")
        if not after["whole"] and not after["top"]:
            noise.append(f"{what}: no whole chart on the screen: {after}")
        if not before["whole"] and not after["controls"]:
            noise.append(f"{what}: the controls are not on the screen: {after}")
        if far(before, after) and calm != (len(places) <= 2):
            noise.append(f"{what}: the page {'glides' if calm else 'jumps'}: {places}")
        if step == before["step"]:
            noise.append(f"{what}: the step stays the same")
        if plays and not calm:
            # Someone scrolls away while the run plays.
            for name, y in ends.items():
                move(y)
                here = replay.evaluate(SEE)
                tab.wait_for_timeout(1500)
                later = replay.evaluate(SEE)
                if far(here, later):
                    noise.append(f"{what}: a step that plays by itself moves the page back from {name}")
                if later["step"] == here["step"]:
                    noise.append(f"{what}: the run does not play")
    return noise
