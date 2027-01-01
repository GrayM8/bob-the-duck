"""The parts to buy as a table for a spreadsheet, one row for each thing in the cart.

    cd hardware/model && uv run ../build-page/sheet.py                   writes hardware/build-page/_out/sheet.csv
    cd hardware/model && uv run ../build-page/sheet.py --old mine.csv    keeps what is ticked as bought in an older table

The first rows hold the sums, as formulas, so the table has to start in the sheet's first cell. The power board is split into
its parts here, because each of them gets ordered by itself.
"""

import argparse
import csv
import io
import re
from pathlib import Path

import facts
from shopping import HERE, Robot, Row, board_parts, rows, totals

OUT = HERE / "_out" / "sheet.csv"
HEAD = ["Got it", "Part", "Qty", "Each (USD)", "Total (USD)", "Section", "Where to buy", "Notes"]
START = 9  # the first part's row in the sheet, below the sums and the head
LATER = "If needed"  # the section that isn't in the total
SITES = {"digikey.com": "DigiKey", "octopart.com": "DigiKey, by way of Octopart", "pololu.com": "Pololu", "waveshare.com": "Waveshare", "adafruit.com": "Adafruit", "jlcpcb.com": "JLCPCB", "homedepot.com": "Any hardware store"}
SOURCE = {"page": "Price read", "search": "Price from a web search,", "ours": "Price from our note of"}


def plain(text: str) -> str:
    """A cell holds no [words](link), but a spreadsheet finds the address by itself."""
    return re.sub(r"\[([^]]+)\]\(([^)]+)\)", r"\1 (\2)", text)



def linked(url: str, words: str) -> str:
    return f'=HYPERLINK("{url}","{words}")' if url and words else words


def line(name: str, many: float, each: float, section: str, shop: str, notes: list[str]) -> list:
    return [False, name, many, each, None, section, shop, " ".join(filter(None, notes))]


def shop_of(link: str) -> str:
    """The power board's list has links, and names no shop."""
    return next(shop for site, shop in SITES.items() if site in link)


def board_lines(section: str, spares: bool) -> list[list]:
    """Every part of the power board by itself."""
    found = []
    for many, bought in board_parts(spares):
        notes = ["Power board v3:", f"{bought.what}.", f"Or {bought.also}." if bought.also else "", f"Price: {bought.seen}."]
        found.append(line(f"{bought.maker} {bought.number}" + (", spare" if spares else ""), many, bought.price, section, linked(bought.link, shop_of(bought.link)), notes))
    return found


def lines(row: Row) -> list[list]:
    """One for each size of pack, so that number times price is exact."""
    section = LATER if row.optional else row.group
    if row.how == "list":
        return board_lines(section if row.optional else "Power board", row.optional)
    unit = f" {row.unit}" if row.unit else ""
    need = f"{row.need:.1f}" if row.unit == "m" else f"{max(row.need, 1):.0f}" if row.unit == "g" else f"{row.need:g}"
    source = "The price is a guess." if row.how == "guess" else f"{SOURCE[row.how]} {facts.short_day(row.read)}." if row.read else ""
    where = linked(row.link, row.shop or "No shop yet")
    found = []
    for n, size, price in row.packs or [(1, 1, 0)]:
        packed = f"Needed: {need}{unit}. One pack holds {size:,g}{unit}." if size > 1 else f"Needed: {need}{unit}." if n != row.need or len(row.packs) > 1 else ""
        name = row.name + ("" if len(row.packs) < 2 else f", pack of {size}" if size > 1 else ", single")
        code = f"Look for {row.code}." if row.code else ""
        found.append(line(name, n, price, section, where, [f"{row.flag}." if row.flag else "", row.why, packed, code, plain(row.note), source]))
    return found


def table(listed: list[Row], old: list[list[str]] = ()) -> list[list]:
    """All rows of the sheet. What `old` has ticked stays ticked, and what isn't on the list any more stays at the end."""
    said, days = totals(listed), [row.read for row in listed if row.read]
    parts = [one for row in listed if not row.optional for one in lines(row)]
    parts.append(line(f"Shipping from {said['shops']} shops", 1, said["ships"], "Shipping", "", ["Mostly a guess, at $7 a parcel."]))
    parts += [one for row in listed if row.optional for one in lines(row)]
    have = {one[1]: one for one in old if one and one[0].upper() == "TRUE"}
    for one in parts:
        one[0] = have.pop(one[1], None) is not None
    parts += [[True, name, one[2], one[3].replace("$", "").replace(",", ""), None, LATER, *one[6:8]] for name, one in have.items()]
    for number, one in enumerate(parts, START):
        one[4] = f"=C{number}*D{number}"
    end = START + len(parts) - 1
    cost, got, section = f"E{START}:E{end}", f"A{START}:A{end}", f"F{START}:F{end}"
    return [
        ["", f"{facts.state()}: parts list"],
        ["", f"US prices {facts.span(days).replace('between', 'read between')}, before tax. The total has the shipping in it."],
        ["", "Estimated total", "", "", f'=SUMIFS({cost},{section},"<>{LATER}")'],
        ["", "Bought so far", "", "", f"=SUMIFS({cost},{got},TRUE)"],
        ["", "Still to buy", "", "", f'=SUMIFS({cost},{got},FALSE,{section},"<>{LATER}")'],
        ["", f"{LATER} (not in the total)", "", "", f'=SUMIFS({cost},{section},"{LATER}")'],
        [],
        HEAD,
        *[["TRUE" if one[0] else "FALSE", *one[1:]] for one in parts],
    ]


def written(rows: list[list]) -> str:
    page = io.StringIO()
    csv.writer(page, lineterminator="\n").writerows([*row, *[""] * (len(HEAD) - len(row))] for row in rows)
    return page.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--old", type=Path, help="an older table, saved from the spreadsheet as CSV")
    given = parser.parse_args()
    before = list(csv.reader(given.old.read_text(encoding="utf-8-sig").splitlines())) if given.old else []
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(written(table(rows(Robot()), before)), encoding="utf-8", newline="")
    print(OUT)
