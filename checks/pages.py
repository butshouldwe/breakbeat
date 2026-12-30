"""Opens each page in Chromium and WebKit at phone widths, and measures every step of every run.
Also: the link in the footer, the text of the run, the line about keys on a device with touch, the label
of the designs, and what is on the screen after each press.

Needs Playwright for Python. Run it after build.sh:
    python3 checks/pages.py [--shots] [PAGE.html ...]
--shots also writes a picture of each run to shots/, which git ignores.
"""
import json
import re
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from screen import SIZES, WINDOW_ERRORS, presses, window_errors

WIDTHS = (360, 375, 390, 430, 1280)

# Every text that is drawn must lie between the row names and the right edge, and inside its box.
MEASURE = r"""() => {
  const out = [], box = document.getElementById('scroll'), edge = box.getBoundingClientRect();
  const shown = e => { const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none'; };
  const ink = e => { const r = document.createRange(); r.selectNodeContents(e); return [...r.getClientRects()].filter(q => q.width > 0); };
  const name = document.querySelector('.corner').getBoundingClientRect().right;
  if (edge.left < -0.5 || edge.right > innerWidth + 0.5) out.push('the steps leave the page');
  if (document.documentElement.scrollWidth > innerWidth) out.push('the page scrolls sideways');
  const dock = document.querySelector('.dock').getBoundingClientRect();
  if (dock.left > edge.left || dock.right < edge.right) out.push('the steps show beside the controls');
  const second = document.querySelector('.fix h3'), row = document.querySelector('.name:not(.corner)');
  if (second && Math.abs(ink(second)[0].left - ink(row)[0].left) > 0.5) out.push('the second heading is not in line with the row names');
  let heads = 0, values = 0;
  for (const e of document.querySelectorAll('.head i, .head span, .head em, .bar span, .flag')) {
    if (!shown(e)) continue;
    const own = e.closest('.head, .bar, .flag').getBoundingClientRect();
    if (own.right <= name + 1 || own.left >= edge.right - 1) continue;   // a whole column out of view
    for (const r of ink(e)) {
      if (r.left < name - 0.5) out.push('under the row names: ' + e.textContent + ' ' + (name - r.left).toFixed(1));
      if (r.right > edge.right + 0.5) out.push('past the right edge: ' + e.textContent);
      if (r.right > own.right + 0.5 || r.left < own.left - 0.5 || r.bottom > own.bottom + 0.5 || r.top < own.top - 0.5) out.push('outside its box: ' + e.textContent);
    }
    e.closest('.head') ? heads++ : values++;
  }
  for (const e of document.querySelectorAll('.head')) {
    if (!shown(e)) continue;
    const r = e.getBoundingClientRect();
    if (r.right > name + 1 && r.left < name - 0.5) out.push('half a step under the row names: ' + e.textContent);
    if (r.left < edge.right - 1 && r.right > edge.right + 0.5) out.push('half a step at the right edge: ' + e.textContent);
  }
  for (const e of document.querySelectorAll('.name')) for (const r of ink(e)) if (r.right > name + 0.5) out.push('a row name leaves its column: ' + e.textContent);
  for (const b of document.querySelectorAll('button')) {
    const o = b.getBoundingClientRect();
    if (o.right > innerWidth) out.push('a button leaves the page: ' + b.textContent);
    if (o.height < 44) out.push('a low button: ' + b.textContent);
    for (const e of b.querySelectorAll('span, svg')) if (shown(e)) for (const r of [e.getBoundingClientRect()])
      if (r.width && (r.left < o.left || r.right > o.right || r.top < o.top || r.bottom > o.bottom)) out.push('a label leaves its button: ' + b.textContent);
  }
  const now = document.querySelector('.head.now').getBoundingClientRect();
  if (now.left < name - 0.5 || now.right > edge.right + 0.5) out.push('the present step is out of view');
  const gone = [...document.querySelector('.track').querySelectorAll('.head')].filter(e => e.getBoundingClientRect().right <= name + 1).length;
  const cue = document.querySelector('.corner').textContent;
  if (gone ? !cue.includes(gone + ' earlier') : cue !== '') out.push('wrong cue: ' + gone + ' / ' + cue);
  const flag = document.querySelector('.track .flag'), hit = [...document.querySelector('.track').querySelectorAll('.head.hit')].pop();
  if (flag && shown(flag)) {
    const f = flag.getBoundingClientRect(), h = hit.getBoundingClientRect();
    if (f.right < h.left || f.left > h.right || f.bottom > h.top + 0.5 || h.top - f.bottom > 12) out.push('the badge is not at the step that breaks');
  }
  return { out, heads, values, dock: dock.height, gone, first: document.querySelector('.say').textContent };
}"""


def extras(browser, page, touch):
    """What is wrong with the parts below the run. Nothing leaves: the one request to the web is stopped."""
    noise, asked = [], []
    options = {"has_touch": True, "is_mobile": True} if touch else {}
    context = browser.new_context(viewport={"width": 390 if touch else 1280, "height": 800}, reduced_motion="reduce", **options)
    context.route(lambda url: url.startswith("http"), lambda route: (asked.append(route.request.url), route.abort()))
    tab = context.new_page()
    tab.goto(page.resolve().as_uri())
    if tab.locator(".keys").is_visible() == touch:
        noise.append("the line about keys " + ("shows on a device with only touch" if touch else "is gone"))
    designs = tab.evaluate("JSON.parse(document.getElementById('data').textContent).designs")
    for d, design in enumerate(designs):
        tab.locator("#designs button").nth(d).click()
        if design["holds"]:
            # A proof does not say which rules the model has, so the page says only what the checker found.
            found = "promise in any run that the model counts as fair" if design["future"] else "rule"
            if f"The checker tried the whole design, and found no broken {found}." not in tab.locator("#verdict").inner_text():
                noise.append(f"design {d + 1}: the verdict does not say what the checker found")
            continue
        # The text stays open from one design to the next.
        tab.evaluate("document.getElementById('text').open = false")
        if design["detail"] in tab.locator("body").inner_text():
            noise.append(f"design {d + 1}: the checker's own line shows before anyone opens the text")
        if tab.locator("#text summary").evaluate("e => getComputedStyle(e).display") == "inline-block":
            noise.append("the text of the run has no triangle")
        tab.locator("#text summary").click()
        if design["detail"] not in tab.locator("#text").inner_text():
            noise.append(f"design {d + 1}: the text does not have the checker's own line")
    if asked:
        noise.append(f"the page makes a request by itself: {asked}")
    link = tab.locator("footer a")
    with context.expect_page() as opened:
        link.click()
    opened.value.wait_for_timeout(200)
    if asked != [link.get_attribute("href")] or tab.url != page.resolve().as_uri():
        noise.append(f"the footer link does not open its address in a new tab: {asked}")
    context.close()
    return noise


def label(browser, page):
    """The words above the designs, with all of them and with only one."""
    noise, source = [], page.read_text()
    alone = re.sub(r'(<script type="application/json" id="data">)(.*?)(</script>)', lambda m: m[1] + one_design(m[2]) + m[3], source, flags=re.S)
    with tempfile.TemporaryDirectory() as folder:
        for name, text, ask in (("all", source, True), ("one", alone, False)):
            file = Path(folder, name + ".html")
            file.write_text(text)
            tab = browser.new_page(viewport={"width": 390, "height": 844})
            tab.goto(file.as_uri())
            if tab.evaluate("document.body.innerText.includes('Pick a design')") != ask:
                noise.append(f"with {name} of the designs, the page " + ("does not say" if ask else "says") + " to pick one")
            tab.close()
    return noise


def one_design(data):
    page = json.loads(data)
    page["designs"] = page["designs"][:1]
    return json.dumps(page).replace("<", "\\u003c")


def main():
    args, shots = sys.argv[1:], None
    if args[:1] == ["--shots"]:
        shots = Path(__file__).resolve().parent.parent / "shots"
        shots.mkdir(parents=True, exist_ok=True)
        args = args[1:]
    docs = Path(__file__).resolve().parent.parent / "docs"
    pages = [Path(a) for a in args] or sorted(p for p in docs.glob("*.html") if p.name != "index.html")
    if not pages:
        print(f"No run pages found in {docs}. Run build.sh first.", file=sys.stderr)
        return 1
    bad = steps = 0
    with sync_playwright() as pw:
        for engine in (pw.chromium, pw.webkit):
            browser = engine.launch()
            for page in pages:
                for touch in (False, True):
                    noise = extras(browser, page, touch)
                    bad += len(noise)
                    print(engine.name, page.name, "touch" if touch else "mouse", "ok" if not noise else "BAD")
                    for n in noise:
                        print("   ", n)
                noise = label(browser, page)
                bad += len(noise)
                print(engine.name, page.name, "label", "ok" if not noise else "BAD", *noise)
                for name, options in SIZES.items():
                    for motion in ("no-preference", "reduce"):
                        tab = browser.new_context(reduced_motion=motion, **options).new_page()
                        tab.add_init_script(WINDOW_ERRORS)
                        tab.goto(page.resolve().as_uri())
                        noise = presses(tab, tab.main_frame, motion == "reduce") + window_errors(tab)
                        bad += len(noise)
                        print(engine.name, page.name, name, f"motion={motion} presses", "ok" if not noise else "BAD")
                        for n in noise[:8]:
                            print("   ", n)
                        tab.context.close()
                for width in WIDTHS:
                    tab = browser.new_page(viewport={"width": width, "height": 800}, reduced_motion="reduce")
                    noise = []
                    tab.on("console", lambda m: noise.append(m.text) if m.type == "error" else None)
                    tab.on("pageerror", lambda e: noise.append(str(e)))
                    tab.on("request", lambda r: None if r.url.startswith("file:") else noise.append("request " + r.url))
                    tab.goto(page.resolve().as_uri())
                    buttons, tallest, cells = tab.locator("#designs button"), 0, 0
                    for d in range(buttons.count()):
                        buttons.nth(d).click()
                        tab.mouse.move(0, 0)
                        if shots and engine is pw.chromium:
                            tab.screenshot(path=shots / f"{page.stem}-{width}-{d + 1}.png", full_page=True)
                        if not tab.locator("#run").is_visible():
                            if "A state is one combination" not in tab.locator("#dotsay").inner_text():
                                noise.append("the dots do not say what a state is")
                            continue
                        while True:
                            tab.wait_for_timeout(60)
                            got = tab.evaluate(MEASURE)
                            noise += [f"design {d + 1}, {got['first'][:14]}: {o}" for o in got["out"]]
                            tallest, steps, cells = max(tallest, got["dock"]), steps + 1, cells + got["heads"] + got["values"]
                            if tab.locator("#back").get_attribute("aria-disabled") == "true":
                                break
                            tab.locator("#back").click()
                    bad += len(noise)
                    print(engine.name, page.name, width, f"texts={cells} dock={tallest:.0f}px", "ok" if not noise else "BAD")
                    for n in noise[:8]:
                        print("   ", n)
                    tab.close()
            browser.close()
    if not steps:
        print("No steps measured.", file=sys.stderr)
        return 1
    print(f"{steps} steps measured, {bad} problems")
    return 1 if bad else 0


sys.exit(main())
