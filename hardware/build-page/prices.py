"""Reads the prices in parts.toml again from the shops' own pages.

    python prices.py               says what has changed since the day in parts.toml
    python prices.py --write       also writes the new prices and today's date into it
    python prices.py URL ...       only shows what a page says

It asks each page once, says that it is a program, and keeps to what the site allows programs to read (robots.txt).
Where a shop doesn't answer programs, the old price stays, with the day it was read. Look those up by hand now and then.
"""

import argparse
import html
import json
import re
import sys
import time
import tomllib
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

LIST = Path(__file__).parent / "parts.toml"
NAME = "bob-price-check/1.0 (reads public prices for one parts list)"
rules: dict[str, urllib.robotparser.RobotFileParser | None] = {}


def get(url: str) -> str:
    asked = urllib.request.Request(url, headers={"User-Agent": NAME, "Accept": "text/html,application/json", "Accept-Language": "en-US"})
    with urllib.request.urlopen(asked, timeout=30) as answer:
        return answer.read(4_000_000).decode("utf-8", "replace")


def allowed(url: str) -> bool:
    site = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    if site not in rules:
        rules[site] = urllib.robotparser.RobotFileParser()
        try:
            rules[site].parse(get(site + "/robots.txt").splitlines())
        except urllib.error.HTTPError as wrong:
            if wrong.code in (401, 403, 429) or wrong.code >= 500:  # it doesn't want programs at all
                rules[site].disallow_all = True
            else:
                rules[site].allow_all = True
    return rules[site].can_fetch(NAME, url)


def offers(found) -> list[tuple[str, float, str]]:
    """Name, price and stock of everything a page offers in dollars, from the data that shops put there for search engines."""
    said = []
    if isinstance(found, list):
        return [one for each in found for one in offers(each)]
    if not isinstance(found, dict):
        return []
    for key, inside in found.items():
        if key != "offers":
            said += offers(inside)
    for offer in found.get("offers") if isinstance(found.get("offers"), list) else [found.get("offers")]:
        if isinstance(offer, dict):
            if isinstance(offer.get("offers"), list):
                said += offers({"name": found.get("name"), "offers": offer["offers"]})
                continue
            detail = offer.get("priceSpecification") or {}
            detail = detail[0] if isinstance(detail, list) and detail else detail
            price = offer.get("price", offer.get("lowPrice", detail.get("price") if isinstance(detail, dict) else None))
            money = offer.get("priceCurrency") or (detail.get("priceCurrency") if isinstance(detail, dict) else None)
            if price not in (None, "") and money in (None, "USD"):
                stock = str(offer.get("availability", "")).rsplit("/", 1)[-1]
                said.append((str(offer.get("name") or offer.get("sku") or found.get("name") or ""), float(str(price).replace(",", "")), stock))
    return said


def read(url: str) -> list[tuple[str, float, str]]:
    page = get(url)
    said = []
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.DOTALL | re.IGNORECASE):
        try:
            said += offers(json.loads(html.unescape(block) if "&quot;" in block else block, strict=False))
        except ValueError:
            continue
    if not said:
        for pattern in (r'<meta[^>]+(?:product:price:amount|og:price:amount|itemprop="price")[^>]+content="([\d.,]+)"', r'<meta[^>]+content="([\d.,]+)"[^>]+(?:product:price:amount|og:price:amount|itemprop="price")', r'itemprop="price"[^>]*content="([\d.,]+)"'):
            said += [("", float(price.replace(",", "")), "") for price in re.findall(pattern, page)[:1]]
            if said:
                break
    return list(dict.fromkeys(said))


def ask(url: str) -> tuple[list, str]:
    """What a page offers, or why it can't be read."""
    try:
        if not allowed(url):
            return [], "its robots.txt says no"
        said = read(url)
        return said, "" if said else "no price in the page"
    except urllib.error.HTTPError as wrong:
        return [], f"answers {wrong.code}"
    except (OSError, ValueError) as wrong:
        return [], f"{type(wrong).__name__}"


def in_table(page: str, code: str) -> float | None:
    """The price in the same row as this code, on pages that sell many sizes in one table."""
    found = re.search(rf">\s*{re.escape(code)}\s*<(?:(?!</tr>).)*?\$\s*([\d.,]+)", page, re.DOTALL | re.IGNORECASE)
    return float(found[1].replace(",", "")) if found else None


def together(page: str, codes: str, size: str = "") -> float | None:
    """The same for a row of the list that is several things, such as four keys: what they cost in all."""
    each = [in_table(page, code + size) for code in codes.split(", ")]
    return round(sum(each), 2) if all(each) else None


def now(part: dict, pages: dict) -> tuple[list[float] | None, str]:
    """Today's price of each pack, or why nobody can tell."""
    url, packs = part["link"], part["packs"]
    if "code" in part and part["shop"] == "RTL Fasteners":
        try:
            if url not in pages:
                pages[url] = get(url) if allowed(url) else ""
                time.sleep(1)
        except (OSError, ValueError) as wrong:
            return None, type(wrong).__name__
        found = [together(pages[url], part["code"], f"-{size}" if i else "") for i, (size, _) in enumerate(packs)]
        return (found, "") if all(found) else (None, "its code isn't in the table")
    if len(packs) > 1:
        return None, "several packs, look by hand"
    if url not in pages:
        pages[url] = ask(url)
        time.sleep(1)
    said, why = pages[url]
    if why:
        return None, why
    found = {price for _, price, _ in said}
    sold_out = all(stock not in ("InStock", "") for _, _, stock in said)
    if packs[0][1] in found or len(found) == 1:
        return [packs[0][1] if packs[0][1] in found else found.pop()], "sold out" if sold_out else ""
    return None, f"offers {', '.join(f'{price:.2f}' for price in sorted(found))}, look by hand"


def write(text: str, part: dict, found: list[float], today: date) -> str:
    """The list with this part's new price and day."""
    start = text.index(f'name = "{part["name"]}"')
    end = text.find("[[part]]", start)
    block = text[start : end if end > 0 else len(text)]
    packs = ", ".join(f"[{size}, {price:.2f}]" for (size, _), price in zip(part["packs"], found))
    new = re.sub(r"(?m)^packs = .*$", f"packs = [{packs}]", block, count=1)
    new = re.sub(r"(?m)^read = .*$", f"read = {today}", new, count=1)
    new = re.sub(r"(?m)^how = .*$", 'how = "page"', new, count=1)
    return text.replace(block, new, 1)


def look_again(save: bool):
    text, pages, today = LIST.read_text(encoding="utf-8"), {}, date.today()
    unread = 0
    for part in tomllib.loads(text)["part"]:
        if "link" not in part or "packs" not in part or "read" not in part or part.get("shop") == "Any hardware store":
            continue
        found, why = now(part, pages)
        old = [price for _, price in part["packs"]]
        if found is None:
            unread += 1
            print(f"  kept     {part['name']}: {why}, so the price of {part['read']} stays")
            continue
        if found != old:
            print(f"  CHANGED  {part['name']}: {old} is now {found}{f', {why}' if why else ''}")
        elif why:
            print(f"  {why:8} {part['name']}")
        text = write(text, part, found, today)
    print(f"{unread} prices can't be read by a program.")
    if save:
        LIST.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote the others into {LIST.name}, with today's date.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("urls", nargs="*")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not args.urls:
        return look_again(args.write)
    for url in args.urls:
        said, why = ask(url)
        print(url, "|", why)
        for name, price, stock in said[:12]:
            print(f"    {price:8.2f}  {stock:12}  {name[:100]}")
        time.sleep(1)


if __name__ == "__main__":
    main()
