"""Opens docs/index.html in Chromium and WebKit, from disk and from a local server, and measures it.

At each width, in light and dark: no text is cut, nothing scrolls sideways, `--path breakbeat` is on
one line, the replay in the frame is not cut, and no request leaves. Also: the same with scroll bars that
take room, what the first screen shows and what a press on the replay leaves on the screen, the page
without JavaScript, the keyboard path, reduced motion, and the names of the replays that it links to.

Needs Playwright for Python. Run it from the repository, after build.sh:
    python3 checks/front.py [--shots]
--shots also writes pictures to shots/, which git ignores.
"""
import functools
import http.server
import re
import sys
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from screen import SIZES, WINDOW_ERRORS, presses, window_errors

DOCS = Path("docs").resolve()
WIDTHS = (360, 375, 390, 430, 768, 1000, 1280)

MEASURE = r"""() => {
  const out = [], root = document.documentElement;
  if (root.scrollWidth > root.clientWidth) out.push('the page scrolls sideways: ' + (root.scrollWidth - root.clientWidth));
  for (const s of document.querySelectorAll('summary')) if (getComputedStyle(s).display !== 'list-item') out.push('no triangle: ' + s.textContent);
  let texts = 0;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walk.nextNode());) {
    const own = node.parentElement;
    if (!node.data.trim() || own.closest('script, style, noscript') || !own.checkVisibility()) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    texts++;
    for (const r of range.getClientRects()) {
      if (!r.width) continue;
      if (r.left < -0.5 || r.right > innerWidth + 0.5) out.push('leaves the page: ' + node.data.trim());
      const box = own.closest('pre, summary, a, li, h1, h2, p').getBoundingClientRect();
      if (r.left < box.left - 0.5 || r.right > box.right + 0.5) out.push('leaves its box: ' + node.data.trim());
    }
  }
  for (const e of document.querySelectorAll('body *')) {
    if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible') out.push('scrolls or cuts sideways: ' + e.tagName);
  }
  // An option that breaks over two lines gets copied wrong.
  const block = [...document.querySelectorAll('pre')].find(p => p.textContent.includes('--path breakbeat'));
  if (!block) out.push('no command has: --path breakbeat');
  else {
    const range = document.createRange(), from = block.textContent.indexOf('--path breakbeat'), to = from + '--path breakbeat'.length;
    const parts = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    for (let node, at = 0; (node = parts.nextNode()); at += node.length) {
      if (from >= at && from < at + node.length) range.setStart(node, from - at);
      if (to > at && to <= at + node.length) range.setEnd(node, to - at);
    }
    if (new Set([...range.getClientRects()].map(r => Math.round(r.top))).size !== 1) out.push('breaks over two lines: ' + range);
  }
  return { out, texts };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def bottom(frame, selector):
    return frame.evaluate("s => document.querySelector(s).getBoundingClientRect().bottom", selector)


def main():
    shots = Path("shots") if sys.argv[1:] == ["--shots"] else None
    if shots:
        shots.mkdir(exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=DOCS))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    served = f"http://127.0.0.1:{server.server_port}/"
    bad = 0

    def report(name, noise):
        nonlocal bad
        bad += len(noise)
        print(name, "ok" if not noise else "BAD")
        for n in noise[:8]:
            print("   ", n)

    with sync_playwright() as pw:
        # Playwright hides the scroll bars of Chromium. A mouse on Linux or Windows shows them.
        for engine, name, options in ((pw.chromium, "chromium", {}), (pw.chromium, "chromium with scroll bars", {"ignore_default_args": ["--hide-scrollbars"]}), (pw.webkit, "webkit", {})):
            browser = engine.launch(**options)
            bars = bool(options)

            def visit(url, noise, width=1280, height=800, **options):
                tab = browser.new_context(viewport={"width": width, "height": height}, **options).new_page()
                home = served if url == served else DOCS.as_uri() + "/"
                tab.on("console", lambda m: noise.append(m.text) if m.type == "error" else None)
                tab.on("pageerror", lambda e: noise.append(str(e)))
                tab.on("request", lambda r: None if r.url in (url, home + "last_seat.html", "data:,") else noise.append("request " + r.url))
                tab.add_init_script(WINDOW_ERRORS)
                tab.goto(url)
                tab.wait_for_timeout(200)
                return tab

            for url in ((DOCS / "index.html").as_uri(), served):
                source = "server" if url == served else "disk"
                for width in WIDTHS:
                    for scheme in ("light", "dark"):
                        noise = []
                        height = 844 if width < 768 else 800
                        tab = visit(url, noise, width, height, color_scheme=scheme, reduced_motion="reduce")
                        if bars and tab.evaluate("innerWidth - document.documentElement.clientWidth") <= 0:
                            noise.append("this browser shows no scroll bar, so nothing is tested")
                        if shots and source == "server" and name == "chromium":
                            tab.screenshot(path=shots / f"index-{width}-{scheme}.png")
                            tab.screenshot(path=shots / f"index-{width}-{scheme}-full.png", full_page=True)
                        frame, box = tab.frames[1], tab.locator("#replay").bounding_box()
                        if width == 1280 and box["y"] + bottom(frame, ".track") > height:
                            noise.append("the failing run is not in the first screen")
                        # A phone lays its scroll bar over the page.
                        if (width == 1280 or width == 390 and not bars) and box["y"] + bottom(frame, "#play") > height:
                            noise.append("Play is not in the first screen")
                        # Every design fits, also with the text of the run open when the frame can grow.
                        for d in range(frame.locator("#designs button").count()):
                            frame.locator("#designs button").nth(d).click()
                            if source == "server" and frame.locator("#text").is_visible():
                                frame.locator("#text summary").click()
                            # The frame grows when the browser paints next. On a busy computer that can take a while.
                            for wait in (80, 400, 2500):
                                tab.wait_for_timeout(wait)
                                inside = frame.evaluate("[document.body.getBoundingClientRect().height, innerHeight, document.documentElement.scrollWidth - innerWidth]")
                                if inside[0] <= inside[1] + 1:
                                    break
                            if inside[0] > inside[1] + 1 or inside[2] > 0:
                                noise.append(f"the frame cuts design {d + 1}: {inside}")
                        frame.locator("#designs button").first.click()
                        if frame.locator("#text").is_visible():
                            frame.locator("#text summary").click()
                        tab.wait_for_timeout(80)
                        noise += window_errors(tab)
                        for summary in tab.locator("summary").all():
                            summary.click()
                        got = tab.evaluate(MEASURE)
                        noise += got["out"]
                        if tab.context.cookies() or tab.evaluate("document.getAnimations().length"):
                            noise.append("a cookie, or something moves")
                        tab.context.close()
                        report(f"{name} {source} {width} {scheme} texts={got['texts']}", noise)

            for size, options in SIZES.items():
                for motion in ("no-preference", "reduce"):
                    noise = []
                    sizes = dict(options, width=options["viewport"]["width"], height=options["viewport"]["height"])
                    del sizes["viewport"]
                    tab = visit(served, noise, reduced_motion=motion, **sizes)
                    noise += presses(tab, tab.frames[1], motion == "reduce") + window_errors(tab)
                    tab.context.close()
                    report(f"{name} {size} motion={motion} presses", noise)

            noise = []
            tab = visit(served, noise, java_script_enabled=False)
            text = tab.locator("body").inner_text()
            for need in ("Breakbeat plays", "blood pkg add github:", "blood run", "pre-alpha"):
                if need not in text:
                    noise.append("without JavaScript the page does not say: " + need)
            if tab.locator("#replay").bounding_box()["height"] > 200:
                noise.append("without JavaScript the frame is a large empty box")
            tab.context.close()
            report(f"{name} without JavaScript", noise)

            noise = []
            tab = visit(served, noise, reduced_motion="reduce")
            frame = tab.frames[1]
            named = re.search("Press “(.*?)”", tab.locator(".intro").inner_text())
            if not named or named[1] != frame.locator("#play").inner_text():
                noise.append("the words about Play differ from the button")
            was = frame.locator("#say").inner_text()
            tab.wait_for_timeout(1600)
            if frame.locator("#say").inner_text() != was:
                noise.append("the replay moves before anyone presses Play")
            # WebKit moves to links with Alt+Tab.
            key, stops = "Alt+Tab" if engine is pw.webkit else "Tab", []
            for _ in range(30):
                tab.keyboard.press(key)
                here = tab.evaluate("(() => { const e = document.activeElement; return e === document.body ? '' : e.id || e.textContent.trim(); })()")
                if here == "replay":
                    here = "replay " + frame.evaluate("document.activeElement.id || document.activeElement.textContent.trim()")
                    if here == "replay play" and here not in stops:
                        tab.keyboard.press("Enter")
                        tab.wait_for_timeout(1500)
                        if not re.match("Step 1 ", frame.locator("#say").inner_text()):
                            noise.append("Enter on Play does not play the run")
                elif here and tab.evaluate("getComputedStyle(document.activeElement).outlineStyle") == "none":
                    noise.append("no focus ring on: " + here)
                if here and here not in stops:
                    stops.append(here)
            want = ["replay play", *tab.locator("body > * a, summary").all_inner_texts()]
            noise += ["Tab does not reach: " + w for w in want if w.strip() not in stops]
            for link in tab.locator(".more a").all():
                name = re.search("<title>(.*?)</title>", (DOCS / link.get_attribute("href")).read_text())[1]
                if link.inner_text() != name:
                    noise.append(f"a link says {link.inner_text()}, and the page is called {name}")
            tab.context.close()
            report(f"{name} keyboard, reduced motion and names", noise)
            browser.close()
    print(f"{bad} problems")
    return 1 if bad else 0


sys.exit(main())
