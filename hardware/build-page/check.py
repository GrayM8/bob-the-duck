# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["brotli==1.2.0", "fonttools==4.63.0", "playwright==1.66.0"]
# ///
"""Looks for mistakes on the finished build page and takes pictures of it, as on a phone and on a desktop.

    uv run check.py                 # after build_page.py. Needs Chrome, or once: uv run --with playwright playwright install chromium

It checks that nothing sticks out, that the ticks, the sorting and copying work, that the page asks nothing of other
sites, and that its fonts have every letter it uses. Pictures go to _out/.
"""

import base64
import io
import re
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from playwright.sync_api import Browser, Error, sync_playwright

OUT = Path(__file__).parent / "_out"
PAGE = OUT / "index.html"
SCREENS = {"phone": (375, 812), "tablet": (700, 900), "desktop": (1280, 900)}

STICKS_OUT = """() => {
  const wide = document.documentElement.clientWidth;
  return [...document.querySelectorAll('body *')].filter(e => {
    const r = e.getBoundingClientRect();
    return r.width && r.right > wide + 1;
  }).map(e => 'sticks out on the right: ' + e.tagName + ' ' + e.textContent.slice(0, 40));
}"""

ONCE = """() => {
  const found = [], seen = new Set();
  for (const e of document.querySelectorAll('[id]')) {
    if (seen.has(e.id)) found.push('two things have the id ' + e.id);
    seen.add(e.id);
  }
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
    page, found = browser.new_page(viewport={"width": wide, "height": high}, color_scheme="dark" if dark else "light", reduced_motion="reduce"), []
    page.on("pageerror", lambda error: found.append(f"error: {error}"))
    page.on("console", lambda said: found.append(f"error: {said.text}") if said.type == "error" else None)
    page.on("request", lambda ask: None if ask.url.startswith(("file:", "data:")) else found.append(f"asks {ask.url}"))
    page.goto(PAGE.as_uri())
    page.evaluate("document.fonts.ready")
    if page.evaluate("[...document.fonts].some(f => f.status !== 'loaded')"):
        found.append("a font didn't load")
    page.screenshot(path=OUT / f"{name}-{'dark' if dark else 'light'}.png", full_page=True)
    found += page.evaluate(STICKS_OUT)
    page.click("[data-by=shop]")
    found += [f"{problem} (by shop)" for problem in page.evaluate(STICKS_OUT)]
    for one in page.locator("summary").all():
        one.click()
    found += [f"{problem} (with everything open)" for problem in page.evaluate(STICKS_OUT)]
    page.close()
    return found


def use(browser: Browser) -> list[str]:
    """Everything that can be done."""
    page, found = browser.new_page(viewport={"width": 1280, "height": 900}), []

    def expect(what: str, true: bool):
        if not true:
            found.append(what)

    page.goto(PAGE.as_uri())
    found += page.evaluate(ONCE)
    names = "[...document.querySelectorAll('.list label')].map(e => e.textContent)"
    before, left = page.evaluate(names), page.inner_text("#left")
    page.locator(".list input").first.check()
    ticked = page.inner_text("#left")
    expect("a tick doesn't change what is left to buy", ticked != left)
    page.reload()
    expect("ticks are gone after a reload", page.inner_text("#left") == ticked)
    page.click("#hide")
    expect("the bought part isn't hidden", not page.locator(".list input").first.is_visible())
    page.click("#hide")
    page.click("[data-by=shop]")
    expect("sorting by shop does nothing", page.evaluate(names) != before)
    expect("sorting by shop loses parts", sorted(page.evaluate(names)) == sorted(before))
    page.click("[data-by=group]")
    expect("sorting back mixes up the list", page.evaluate(names) == before)
    page.click("#copy")
    page.wait_for_function("document.getElementById('said').textContent")
    page.locator(".list input").first.uncheck()
    expect("taking a tick away doesn't bring the part back", page.inner_text("#left") == left)
    page.close()
    return found


def missing_letters(browser: Browser) -> list[str]:
    """Letters that the fonts inside the page don't have."""
    page, found = browser.new_page(), []
    page.goto(PAGE.as_uri())
    used = set(page.evaluate("document.body.textContent")) - set("\n\t")
    page.close()
    for name, data in re.findall(r'font-family:"([^"]+)"[^}]*?base64,([^)]+)\)', PAGE.read_text(encoding="utf-8")):
        has = TTFont(io.BytesIO(base64.b64decode(data))).getBestCmap()
        if without := sorted(letter for letter in used if ord(letter) not in has):
            found.append(f"{name} doesn't have {' '.join(without)} in it: run fonts.py")
    return found


def main():
    if not PAGE.exists():
        sys.exit("There is no page yet: run build_page.py first.")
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
