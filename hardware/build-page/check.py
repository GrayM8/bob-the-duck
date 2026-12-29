# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["brotli==1.2.0", "fonttools==4.63.0", "playwright==1.66.0"]
# ///
"""Looks for mistakes on the build page and takes pictures of it, as on a phone and on a desktop.

    uv run check.py                 # needs Chrome, or once: uv run --with playwright playwright install chromium

It checks that nothing sticks out or overlaps, that every number has a part in the drawing, that
the totals written in the page are right, that links, ticks and the keyboard work, that the page
asks nothing of other sites, and that its fonts have every letter it uses. Pictures go to _out/.
"""

import base64
import io
import re
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from playwright.sync_api import Browser, Error, Page, sync_playwright

HERE = Path(__file__).parent
PAGE, OUT = HERE / "index.html", HERE / "_out"
TOTALS = ("fTotal", "fLeft", "fCount", "fBought", "hCount", "undSum", "sum")
SCREENS = {"phone": (375, 812), "desktop": (1280, 900)}

STICKS_OUT = """() => {
  const wide = document.documentElement.clientWidth;
  return [...document.querySelectorAll('body *')].filter(e => {
    const r = e.getBoundingClientRect();
    return r.width && r.right > wide + 1 && !e.closest('svg');
  }).map(e => 'sticks out on the right: ' + e.tagName + ' ' + e.textContent.slice(0, 40));
}"""

# In the power diagram: words outside the drawing, over each other, or too tight in their box.
POWER = """() => {
  const found = [], frame = document.querySelector('#pow').getBoundingClientRect();
  const words = [...document.querySelectorAll('#pow text')].map(e => [e.textContent, e.getBoundingClientRect()]);
  const boxes = [...document.querySelectorAll('#pow .bx')].map(e => e.getBoundingClientRect());
  words.forEach(([a, r], i) => {
    if (r.left < frame.left || r.right > frame.right) found.push('outside the power diagram: ' + a);
    for (const [b, s] of words.slice(i + 1))
      if (r.left < s.right - 1 && s.left < r.right - 1 && r.top < s.bottom - 3 && s.top < r.bottom - 3)
        found.push('over each other in the power diagram: ' + a + ' / ' + b);
    const x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
    const box = boxes.find(b => x > b.left && x < b.right && y > b.top && y < b.bottom);
    if (box && (r.left < box.left + 4 || r.right > box.right - 4 || r.top < box.top || r.bottom > box.bottom))
      found.push('too tight in the power diagram: ' + a);
  });
  return found;
}"""

BADGES = """() => {
  const found = [], spots = [...document.querySelectorAll('.badge')].map(e =>
    [e.dataset.c, e.querySelector('circle').getBoundingClientRect()]);
  spots.forEach(([a, r], i) => spots.slice(i + 1).forEach(([b, s]) => {
    if (Math.hypot(r.left - s.left, r.top - s.top) < r.width) found.push(`numbers ${a} and ${b} touch`);
  }));
  const drawn = new Set([...document.querySelectorAll('#duck g:not([hidden]) > [data-c]:not(.badge)')].map(e => e.dataset.c));
  for (const [number] of spots) if (!drawn.has(number)) found.push(`number ${number} has no part in this view`);
  return found;
}"""

ONCE = """() => {
  const found = [], seen = new Set();
  for (const e of document.querySelectorAll('[id]')) {
    if (seen.has(e.id)) found.push('two things have the id ' + e.id);
    seen.add(e.id);
  }
  for (const a of document.querySelectorAll('a[href^="#"]'))
    if (!document.querySelector(a.getAttribute('href'))) found.push('a link goes nowhere: ' + a.textContent);
  for (const box of document.querySelectorAll('#bom input'))
    if (box.labels.length !== 1) found.push('a checkbox without a name: ' + box.id);
  return found;
}"""


def open_browser(playwright) -> Browser:
    for options in ({}, {"channel": "chrome"}):
        try:
            return playwright.chromium.launch(**options)
        except Error:
            continue
    sys.exit("No browser found. Install Chrome, or run: uv run --with playwright playwright install chromium")


def look(browser: Browser, name: str, dark: bool) -> list[str]:
    """Everything that can be seen, on one kind of screen."""
    wide, high = SCREENS[name]
    context = browser.new_context(
        viewport={"width": wide, "height": high},
        color_scheme="dark" if dark else "light",
        reduced_motion="reduce",
    )
    page, found = context.new_page(), []
    page.on("pageerror", lambda error: found.append(f"error: {error}"))
    page.on("console", lambda said: found.append(f"error: {said.text}") if said.type == "error" else None)
    page.on("request", lambda ask: None if ask.url.startswith(("file:", "data:")) else found.append(f"asks {ask.url}"))
    page.goto(PAGE.as_uri())
    page.evaluate("document.fonts.ready")
    if page.evaluate("[...document.fonts].some(f => f.status !== 'loaded')"):
        found.append("a font didn't load")
    picture = f"{name}-{'dark' if dark else 'light'}"
    page.screenshot(path=OUT / f"{picture}.png", full_page=True)
    found += page.evaluate(STICKS_OUT) + page.evaluate(POWER) + page.evaluate(BADGES)
    page.click("#views [data-v=s]")
    page.locator(".fig-duck").screenshot(path=OUT / f"{picture}-side.png")
    found += [f"{problem} (side view)" for problem in page.evaluate(BADGES)]
    context.close()
    return found


def use(browser: Browser) -> list[str]:
    """Everything that can be done, with the mouse and with the keyboard."""
    page, found = browser.new_page(viewport={"width": 1280, "height": 900}), []

    def expect(what: str, true: bool):
        if not true:
            found.append(what)

    def text(name: str) -> str:
        return re.sub(r"\s+", " ", page.inner_html(f"#{name}")).strip()

    page.goto(PAGE.as_uri())
    found += page.evaluate(ONCE)
    written = PAGE.read_text(encoding="utf-8")
    for name in TOTALS:
        start = re.search(rf'<(\w+)[^>]*\bid="{name}"[^>]*>', written)
        # The browser may write the same thing a bit differently, so compare it the browser's way.
        before = page.evaluate(
            "html => { const e = document.createElement('div'); e.innerHTML = html; return e.innerHTML; }",
            inner(written, start.end(), start[1]),
        )
        expect(f'the page\'s text for "{name}" is old, it should be: {text(name)}', before == text(name))

    badge = tab_to(page, ".badge")
    expect("the keyboard can't get to the numbers in the drawing", badge is not None)
    if badge:
        for key, state in (("Enter", "true"), ("Space", "false")):
            page.keyboard.press(key)
            now = page.evaluate("document.activeElement.getAttribute('aria-pressed')")
            expect(f"{key} doesn't work on the numbers in the drawing", now == state)

    left = text("fLeft")
    first = page.locator("#bom input").first
    first.check()
    ticked = text("fLeft")
    expect("a tick doesn't change what is left to buy", ticked != left)
    page.reload()
    expect("ticks are gone after a reload", text("fLeft") == ticked)
    page.click("#hide")
    expect("the bought part isn't hidden", page.locator("#bom input:checked").count() == 0)
    page.click("#clear")
    page.click("#clear")
    expect("ticks can't be cleared", text("fLeft") == left)
    page.close()
    return found


def inner(source: str, start: int, tag: str) -> str:
    """What is inside the element that opens just before `start`."""
    deep = 1
    for each in re.compile(rf"<(/?){tag}\b[^>]*>").finditer(source, start):
        deep += -1 if each[1] else 1
        if not deep:
            return source[start : each.start()].strip()
    raise ValueError(f"<{tag}> is never closed")


def tab_to(page: Page, wanted: str) -> str | None:
    for _ in range(80):
        page.keyboard.press("Tab")
        if page.evaluate("wanted => document.activeElement.matches(wanted)", wanted):
            return page.evaluate("document.activeElement.getAttribute('aria-label')")
    return None


def missing_letters(browser: Browser) -> list[str]:
    """Letters that the fonts inside the page don't have."""
    page = browser.new_page()
    page.goto(PAGE.as_uri())
    used = set(page.evaluate("document.body.innerText")) - set("\n\t")
    page.close()
    found = []
    source = PAGE.read_text(encoding="utf-8")
    for name, data in re.findall(r'font-family:"([^"]+)"[^}]*?base64,([^)]+)\)', source):
        has = TTFont(io.BytesIO(base64.b64decode(data))).getBestCmap()
        if without := sorted(letter for letter in used if ord(letter) not in has):
            found.append(f"{name} doesn't have {' '.join(without)} in it: run fonts.py")
    return found


def main():
    OUT.mkdir(exist_ok=True)
    problems = []
    with sync_playwright() as playwright:
        browser = open_browser(playwright)
        for name in SCREENS:
            for dark in (False, True):
                where = f"{name}, {'dark' if dark else 'light'}"
                problems += [f"{where}: {problem}" for problem in look(browser, name, dark)]
        problems += use(browser) + missing_letters(browser)
        browser.close()
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(problems) or "Everything is fine.")
    print(f"Pictures are in {OUT}")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
