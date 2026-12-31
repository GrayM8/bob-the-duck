"""Makes the build sheet: what to buy, what to check and how Bob goes together, on one page.

    cd hardware/model && uv run ../build-page/build_page.py     writes hardware/build-page/_out/index.html

Counts, plastic, wire lengths, build steps and versions come from the 3D model, the prices from parts.toml, and the checks from
docs/results.json. So nothing here has to be kept up to date by hand, and the page itself isn't in the repo.
"""

import base64
import io
import re
import sys
from datetime import date
from html import escape
from pathlib import Path

import labels
import shopping
from shopping import HERE, MODEL, Robot, Row, load, rows, spent_at, totals

sys.path.insert(0, str(MODEL.parents[1] / "docs"))
import results  # noqa: E402
import versions  # noqa: E402

import connections  # noqa: E402
from robot import not_yet  # noqa: E402

OUT = HERE / "_out" / "index.html"
REPO = "https://github.com/GrayM8/bob-the-duck"
PDF = REPO + "/blob/main/hardware/build-page/cable_labels.pdf"
NFPA = "https://www.nfpa.org/-/media/Project/Storefront/Catalog/Files/Safety-tip-sheets/LithiumIonBatterySafetyTips.pdf?rev=2af71e80158942d99e59dcd8f96ab632"
FEMA = "https://www.usfa.fema.gov/prevention/home-fires/prevent-fires/batteries/"
EPA = "https://www.epa.gov/recycle/used-lithium-ion-batteries"
TOGETHER = "All together"
BENCHES = {"early": "Before you start", "body": "The body, on the bench", "leg": "Each leg, on the bench", "foot": "Each leg, on the bench", "head": "The neck, on the bench", "": TOGETHER}
SIDES = re.compile(r"\b(left|right)\b", re.IGNORECASE)


def money(sum: float) -> str:
    return f"${sum:,.2f}"


def about(sum: float) -> str:
    return f"${sum:,.0f}"


def link(url: str, words: str) -> str:
    return f'<a href="{escape(url)}">{words}</a>' if url else words


def slug(words: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-")


def day(one: date) -> str:
    return f"{one:%B} {one.day}, {one.year}"


def short_day(one: date) -> str:
    return f"{one:%b} {one.day}"


def span(days: list[date]) -> str:
    """ "on December 30, 2026", or "between December 29, 2026 and January 3, 2027"."""
    return f"on {day(days[0])}" if len(set(days)) == 1 else f"between {day(min(days))} and {day(max(days))}"


# ---------------------------------------------------------------- the list


def how_many(row: Row) -> str:
    """ "14", or "36" and "1 pack of 50" below it."""
    if not row.unit:
        need = f"{row.need:g}"
    elif row.unit == "g":
        need = f"{row.need:.0f} g" if row.need >= 1 else "under 1 g"
    else:
        need = f"{row.need:.1f} m"
    unit = f" {row.unit}" if row.unit else ""
    packs = [f"{'one pack' if n == 1 else f'{n} packs'} of {size:,}{unit}" if size > 1 else f"{n} single" for n, size, _ in reversed(row.packs)]
    if any(size > 1 for _, size, _ in row.packs):
        return f'{need}<span class="note">buy {" and ".join(packs)}</span>'
    if row.unit == "m" or row.count and row.count != row.need:
        return f'{need}<span class="note">buy {row.count}</span>'
    return need


def price(row: Row) -> str:
    if not row.cost:
        return "no price yet" if row.flag == "No price yet" else ""
    single = row.each and row.count > 1
    return money(row.cost) + (f'<span class="note">{money(row.each)} each</span>' if single else "")


def where(row: Row) -> str:
    """The shop, the day of the price and where we got it from."""
    if row.how == "list":
        said = [link(row.link, "Its own list")]
    elif row.how == "guess":
        said = [f"{escape(row.shop or 'No shop yet')} <span class='tag dash'>guess</span>"]
    elif row.read:
        source = {"page": "read", "search": "from a web search,", "ours": "our note of"}[row.how]
        said = [link(row.link, escape(row.shop)) + (f", {escape(row.code)}" if row.code else ""), f'<span class="day">{source} {short_day(row.read)}</span>']
    else:
        said = []
    if row.also:
        said.append(f'<span class="day">or {link(row.also["link"], escape(row.also["shop"]))}, {money(row.also["price"])}</span>')
    return "".join(said)


def buy_words(row: Row) -> str:
    packs = " and ".join(f"{n} x {size:,}{' ' + row.unit if row.unit else ''}" if size > 1 else str(n) for n, size, _ in row.packs)
    said = f"{packs} x {row.name}" if all(size == 1 for _, size, _ in row.packs) else f"{row.name}: {packs}"
    return f"{said} ({row.flag})" if row.flag else said


def list_row(row: Row) -> str:
    id, tags = slug(row.name), [tag for tag in (row.flag, "optional" if row.optional else "") if tag]
    shop = row.shop or ("Several shops" if row.shops else "No shop yet")
    marks = "".join(f' <span class="tag">{escape(tag)}</span>' for tag in tags)
    note = f'<span class="note">{escape(row.note)}</span>' if row.note else ""
    return (
        f'<tr class="one" data-id="{id}" data-cost="{row.cost}" data-group="{escape(row.group)}" data-shop="{escape(shop)}" data-buy="{escape(buy_words(row))}"{" data-optional=1" if row.optional else ""}>'
        f'<td><input type="checkbox" id="{id}" aria-label="Bought: {escape(row.name)}"></td>'
        f'<td class="what"><label for="{id}">{escape(row.name)}</label>{marks}<span class="for">{escape(row.why)}</span>{note}</td>'
        f'<td class="many">{how_many(row)}</td><td class="cost n">{price(row)}</td><td class="where">{where(row)}</td></tr>'
    )


def the_list(listed: list[Row]) -> str:
    said, group = [], None
    for row in listed:
        if row.group != group:
            group = row.group
            same = [one for one in listed if one.group == group]
            cost = sum(one.cost for one in same if not one.optional) or sum(one.cost for one in same)  # as page.js does it
            said.append(f'<tr class="g"><td colspan="3">{escape(group)}</td><td class="n">{money(cost) if cost else ""}</td><td></td></tr>')
        said.append(list_row(row))
    return "\n".join(said)


def the_shops(listed: list[Row]) -> str:
    needed = [row for row in listed if not row.optional]
    bought, found = spent_at(needed), []
    unknown = {row.shop for row in needed if row.flag == "No price yet"}
    for shop in load()["shop"]:
        name = shop["name"]
        if name not in bought or shop.get("near"):
            continue
        spent, ships = bought[name], shopping.shipping({name: bought[name]})
        words = "free" if not ships and "free_from" in shop else "in the price" if not ships else money(ships)
        guess = "" if shop.get("how") == "page" or not ships else " <span class='tag dash'>guess</span>"
        notes = [f"Free from ${shop['free_from']}."] if not ships and "free_from" in shop else []
        notes += [shop["note"]] if "note" in shop else []
        found.append((spent, f'<tr><td>{escape(name)}{f"""<span class="small"><br>{escape(" ".join(notes))}</span>""" if notes else ""}</td><td class="n">{money(spent) if spent else "no price yet" if name in unknown else "see board"}</td><td class="n">{words}{guess}</td></tr>'))
    return "\n".join(row for _, row in sorted(found, key=lambda one: -one[0]))


# ---------------------------------------------------------------- what to check


NUMBERS = ("No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight")


def checks() -> list[dict]:
    """Those on real parts in docs/results.json, in their order."""
    return [test for test in results.load()["tests"].values() if test["group"] == results.BENCH]


def the_checks() -> str:
    said = [
        f'<li><span class="no">{number}</span><div><h3>{escape(one["name"])}</h3><p>{escape(one["how"])}</p>'
        f'<p class="meta">It passes when {escape(one["goal"])}. {link(f"{REPO}/blob/main/{one["from"]}", "How to do it")}</p></div></li>'
        for number, one in enumerate(checks(), 1)
    ]
    return "\n".join(said)


# ---------------------------------------------------------------- how he goes together


def once(steps: list) -> list[tuple[str, object, list[str]]]:
    """The steps, with left and right told together where only the side differs: title, step, and the parts of both."""
    plain = lambda words: SIDES.sub("*", words)
    order, by = [], {}
    for step in steps:
        key = plain(step.title), plain(step.text), step.tool
        if key not in by:
            by[key] = [step, [], 0]
            order.append(key)
        by[key][1].extend(step.adds)
        by[key][2] += 1
    found = []
    for key in order:
        step, adds, times = by[key]
        title = step.title if times == 1 else SIDES.sub("", step.title).strip()
        found.append((title[0].upper() + title[1:] + (", twice" if times == 2 else ""), step, adds))
    return found


def first_words(text: str) -> tuple[str, str]:
    """The first sentence, and everything after it."""
    cut = re.match(r"(.+?[.!?])\s+(?=[A-Z])(.*)", text, re.DOTALL)
    return (cut[1], cut[2]) if cut else (text, "")


def versions_of(adds: list[str]) -> str:
    """Such as "Legs v3.1, thigh cover v4.1", each once."""
    said = []
    for id in adds:
        for words in filter(None, versions.of(id).split(", ")):
            if words not in said:
                said.append(words)
    return ", ".join(said)


def the_steps(robot) -> str:
    items, said, bench = {item.id: item for item in robot.items}, [], None
    for number, (title, step, adds) in enumerate(once(robot.steps), 1):
        early = bench in (None, BENCHES["early"]) and all(id in items and items[id].part.id.startswith("insert") for id in adds)
        place = "early" if early else SIDES.sub("", step.bench).strip()
        now = TOGETHER if bench == TOGETHER else BENCHES.get(place, f"{place.capitalize()}, on the bench")
        if now != bench:
            said += ["</ol>"] if bench is not None else []
            bench = now
            said.append(f'<p class="bench">{escape(bench)}</p><ol class="build">')
        start, more = first_words(step.text)
        new = versions_of(adds)
        shown = [items[id] for id in adds if id in items and items[id].part.kind in ("printed", "bought")]
        parts = list(dict.fromkeys(item.part.name for item in shown if not item.part.id.startswith("insert_")))
        alone = "On the bench" if bench == TOGETHER and step.bench else ""
        meta = " · ".join(filter(None, [alone, f"Tool: {escape(step.tool[0].lower() + step.tool[1:])}" if step.tool else "", escape(new)]))
        inside = (f"<p>{escape(more)}</p>" if more else "") + (f'<p class="meta">Parts: {escape(", ".join(parts))}</p>' if parts else "")
        details = f"<details><summary>{'The rest of it' if more else 'The parts'}</summary>{inside}</details>" if inside else ""
        said.append(f'<li><span class="no">{number}</span><div><h3>{escape(title)}</h3><p>{escape(start)}</p>{f"""<p class="meta">{meta}</p>""" if meta else ""}{details}</div></li>')
    return "\n".join([*said, "</ol>"])


def the_wiring() -> str:
    """The picture that wiring_picture.py draws, small enough to carry along."""
    from PIL import Image

    picture = Image.open(MODEL / "wiring.png").convert("RGB")
    saved = io.BytesIO()
    picture.save(saved, "WEBP", quality=70, method=6)
    data = base64.b64encode(saved.getvalue()).decode()
    return f'<figure><img src="data:image/webp;base64,{data}" width="{picture.width}" height="{picture.height}" alt="Bob\'s wiring: battery, power board, legs, neck and head"></figure>'


def the_labels(robot) -> str:
    return "\n".join(f'<tr><td class="no">{one.number}</td><td class="cable">{escape(one.cable)}</td><td>{escape(one.ends[0])}</td><td>{escape(one.ends[1])}</td></tr>' for one in labels.labels(robot))


def the_questions(robot) -> str:
    return "\n".join(f"<li><b>{escape(one.ask)}</b> {escape(one.why)}</li>" for one in robot.questions.values())


# ---------------------------------------------------------------- the page


def state() -> str:
    """Which robot this is about: his newest version, and whether a part of him has got a new one since."""
    data = versions.load()
    robots = versions.robots(data)
    if not robots:
        return "Bob before his first version"
    same = not versions.differences(robots[-1]["parts"], versions.parts_in_use(data))
    return f"Bob {robots[-1]['version']}" + ("" if same else " with later changes")


def missing_labels() -> str:
    left = sum(bool(one.open) for one in connections.ALL)
    return f"{left} more cables, most of them in the head, get their labels when they are drawn." if left else ""


def coming() -> str:
    """What the list can't be sure of yet, as long as the 3D model misses cables."""
    return "The head's USB cables, ribbons and small wires are still being worked out. What the list has for them is a draft and may change by a few dollars. " if any(one.open for one in connections.ALL) else ""


def page(robot: Robot | None = None) -> str:
    robot = robot or Robot()
    listed = rows(robot)
    said = totals(listed)
    days = [row.read for row in listed if row.read]
    css, js = (HERE / "fonts.css").read_text(encoding="utf-8") + (HERE / "page.css").read_text(encoding="utf-8"), (HERE / "page.js").read_text(encoding="utf-8")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bob the Duck build sheet</title>
<meta name="claude:search" content="Build sheet for Bob the Duck, a small two-legged companion robot: every part to buy with count, price, shop link and the day the price was read, the shops with shipping, four checks on the real parts, labels for both ends of every cable, the build steps with the version of each part, a wiring picture and battery safety. Also called a parts list or bill of materials.">
<link rel="icon" href="data:,">
<style>
{css}</style>
</head>
<body>
<header class="band strip"><div class="wrap head">
<div>
<h1>Bob the Duck build sheet</h1>
<p class="now">{escape(state())}</p>
<p class="lede">Nothing has to be bought yet. It's one order, and {NUMBERS[len(checks())].lower()} short checks come with putting him together.</p>
<p class="lede">{coming()}The list and the steps come from his 3D model.</p>
{f'<p class="lede"><b>Don&#39;t print these yet:</b> {escape(waiting)}</p>' if (waiting := not_yet(robot.model.items)) else ""}
</div>
<dl class="figs">
<div><dt>Everything for one robot</dt><dd>{about(said["robot"])}</dd></div>
<div><dt>Tools</dt><dd>{about(said["tools"])}</dd></div>
<div><dt>Shipping from {said["shops"]} shops</dt><dd>{about(said["ships"])}</dd><dd class="note">Mostly a guess, at $7 a parcel</dd></div>
<div class="all"><dt>In all</dt><dd>{about(said["all"])}</dd><dd class="note">Without tax. {about(said["guessed"])} of it are guesses, shipping aside. Spares and extras would be {about(said["optional"])} more.</dd></div>
</dl>
</div></header>

<main>
<section class="band" id="buy"><div class="wrap">
<h2>What to buy</h2>
<p class="sub">Prices in US dollars, read {span(days)}. Those from a web search can be older than that. A guess is marked as one. Look at the price again before you order.</p>
<div class="bar" data-script hidden>
<div class="btns"><button class="btn" data-by="group" aria-pressed="true">By purpose</button><button class="btn" data-by="shop" aria-pressed="false">By shop</button></div>
<div class="btns"><button class="btn" id="hide" aria-pressed="false">Hide bought</button><button class="btn" id="copy">Copy what's left</button></div>
</div>
<p class="left" id="left" data-script hidden></p>
<p id="said" role="status"></p>
<table class="list">
<thead><tr><th></th><th>What</th><th>How many</th><th class="n">Price</th><th>Shop</th></tr></thead>
<tbody>
{the_list(listed)}
</tbody>
</table>
</div></section>

<section class="band zone" id="shops"><div class="wrap shops">
<h2>The shops</h2>
<p class="sub">Few on purpose: every shop ships its own parcel. {link(REPO + "/blob/main/hardware/power-board-v3/prices.md", "The power board has its own list")}, and its parts come from these shops too.</p>
<table>
<thead><tr><th>Shop</th><th class="n">You spend</th><th class="n">Shipping</th></tr></thead>
<tbody>
{the_shops(listed)}
</tbody>
</table>
</div></section>

<section class="band" id="safety"><div class="wrap">
<h2>The battery, before it comes near him</h2>
<div class="cards">
<div class="danger"><h3>Only this charger</h3><p>Use the 12.6 V charger from the list and put a label on it. Many power supplies have the same round plug: a 15 or 19 V one can set the battery on fire, and a plain 12 V one is no battery charger.</p></div>
<div class="danger"><h3>Charging</h3><p>Switch him off first, or the charger can't tell when the battery is full. Stand him on something hard that can't burn, {link(NFPA, "never on a bed or couch")}, and {link(FEMA, "not below freezing or above 104 °F")}. Stay awake and near him. Unplug when its light turns green.</p></div>
<div class="danger"><h3>Stop using the battery</h3><p>If it smells odd, gets too hot, leaks, makes noises, or changes shape or color. If it's safe, {link(NFPA, "move it away from anything that can burn and call 911")}. Don't charge one that was crushed, pierced or wet. Never put it in the trash: {link(EPA, "take it to a drop-off point")}.</p></div>
<div class="danger"><h3>The first time</h3><p>The power board alone comes first, by {link(REPO + "/tree/main/hardware/power-board-v3#before-the-battery-goes-on", "its checklist")}. Until the 5 volts in the head are measured, the battery only goes on through a car bulb. Never clip anything to the battery itself. When his power goes, he collapses, so hold him.</p></div>
</div>
</div></section>

<section class="band zone" id="checks"><div class="wrap">
<h2>{NUMBERS[len(checks())]} checks</h2>
<p class="sub">Only what is strictly necessary. Everything else he shows in use.</p>
<ol class="build">
{the_checks()}
</ol>
</div></section>

<section class="band" id="wiring"><div class="wrap">
<h2>The wiring</h2>
<p class="sub">Drawn from the same 3D model. The colors only tell the wires apart: which ones the real wires get is not decided yet.</p>
{the_wiring()}
<p class="small">{link(REPO + "/blob/main/hardware/model/wiring.png", "The picture in full size")}</p>
</div></section>

<section class="band zone" id="labels"><div class="wrap">
<h2>Label both ends of every cable</h2>
<p class="sub">Do it before a cable goes in. All servo sockets look alike, and the program can't notice two cables that are swapped. {link(PDF, "Print the labels at actual size")}, or write them by hand: each end gets the cable's number and where it goes. J1 to J12 are on the power board, and right and left are his own. {link(REPO + "/blob/main/hardware/model/cables.md", "How long to cut each cable")}</p>
<table class="labels">
<thead><tr><th></th><th>Cable</th><th>One end</th><th>Other end</th></tr></thead>
<tbody>
{the_labels(robot.model)}
</tbody>
</table>
{f'<p class="small">{missing_labels()}</p>' if missing_labels() else ""}
</div></section>

<section class="band" id="build"><div class="wrap">
<h2>How he goes together</h2>
<p class="sub">Make and {link("#labels", "label the cables")} first. Then in this order, or something will be in the way. Each step names the versions of its parts. {link(REPO + "/blob/main/docs/versions.md", "What changed in each version")}</p>
{the_steps(robot.model)}
</div></section>

<section class="band zone" id="open"><div class="wrap">
<h2>Not known yet</h2>
<ul class="plain">
{the_questions(robot.model)}
</ul>
</div></section>
</main>
<script>
{js}</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    made = page()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(made, encoding="utf-8", newline="\n")
    print(f"{OUT}: {len(made) / 1000:.0f} kB")
