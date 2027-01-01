"""Everything the build sheet says, as plain facts: what to buy and from whom, the checks, the labels, and how Bob goes together.

    cd hardware/model && uv run export.py     writes them as sheet.json, beside robot.json, for the page in hardware/viewer/

Counts, plastic, wire lengths, build steps and versions come from the 3D model, the prices from parts.toml, and the checks from
docs/results.json, so nothing here has to be kept up to date by hand. Texts may hold [words](link) and **bold**, nothing else.
The fields are described in hardware/model/README.md.
"""

import io
import re
import sys
from datetime import date

import labels
import shopping
from shopping import MODEL, Robot, Row, load, rows, spent_at, totals

sys.path.append(str(MODEL.parents[1] / "docs"))
import results  # noqa: E402
import versions  # noqa: E402

import connections  # noqa: E402
import wiring  # noqa: E402
from robot import full_links, not_yet  # noqa: E402

REPO = "https://github.com/GrayM8/bob-the-duck"
MAIN = REPO + "/blob/main"
PDF = MAIN + "/hardware/build-page/cable_labels.pdf"
NFPA = "https://www.nfpa.org/-/media/Project/Storefront/Catalog/Files/Safety-tip-sheets/LithiumIonBatterySafetyTips.pdf?rev=2af71e80158942d99e59dcd8f96ab632"
FEMA = "https://www.usfa.fema.gov/prevention/home-fires/prevent-fires/batteries/"
EPA = "https://www.epa.gov/recycle/used-lithium-ion-batteries"
TOGETHER = "All together"
BENCHES = {"early": "Before you start", "body": "The body, on the bench", "leg": "Each leg, on the bench", "foot": "Each leg, on the bench", "head": "The neck, on the bench", "": TOGETHER}
SIDES = re.compile(r"\b(left|right)\b", re.IGNORECASE)
NUMBERS = ("No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight")

# Only written here: nothing else in the repo tells it
SAFETY = (
    ("Only this charger", "Use the 12.6 V charger from the list and put a label on it. Many power supplies have the same round plug: a 15 or 19 V one can set the battery on fire, and a plain 12 V one is no battery charger."),
    ("Charging", f"Switch him off first, or the charger can't tell when the battery is full. Stand him on something hard that can't burn, [never on a bed or couch]({NFPA}), and [not below freezing or above 104 °F]({FEMA}). Stay awake and near him. Unplug when its light turns green."),
    ("Stop using the battery", f"If it smells odd, gets too hot, leaks, makes noises, or changes shape or color. If it's safe, [move it away from anything that can burn and call 911]({NFPA}). Don't charge one that was crushed, pierced or wet. Never put it in the trash: [take it to a drop-off point]({EPA})."),
    ("The first time", f"The power board alone comes first, by [its checklist]({REPO}/tree/main/hardware/power-board-v3#before-the-battery-goes-on). Until the 5 volts in the head are measured, the battery only goes on through a car bulb. Never clip anything to the battery itself. When his power goes, he collapses, so hold him."),
)  # fmt: skip
CARE = (  # what to look at now and then
    ("The soles", "Every 20 hours of walking", "Change both as soon as one has a hole: below that come the ribs that soften his steps. They wear at the heels first. Two new ones take 1.5 hours to print and 13 g of TPU."),
    ("The cables at hips and knees", "Every 20 hours of walking", f"Switch him off and take the battery out. Then look and feel for kinks, soft spots and worn covers. [Why, and how long they should last]({MAIN}/hardware/model/bending_wire.md)"),
    ("The screws of back cage and hip carrier", "After 2 hours of walking, then every 50", "None may be loose."),
    ("Both hip brackets", "Every 50 hours of walking", f"Look for cracks, first in the hollow corner on top of the rear arm. Take the thigh covers off for that. [Where else to look]({MAIN}/hardware/body/README.md#how-a-hip-and-a-thigh-work)"),
)  # fmt: skip


def money(sum: float) -> str:
    return f"${sum:,.2f}"


def about(sum: float) -> str:
    return f"${sum:,.0f}"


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


def how_many(row: Row) -> tuple[str, str]:
    """What he needs and, where that isn't the same, what to buy: "36" and "one pack of 50"."""
    if not row.unit:
        need = f"{row.need:g}"
    elif row.unit == "g":
        need = f"{row.need:.0f} g" if row.need >= 1 else "under 1 g"
    else:
        need = f"{row.need:.1f} m"
    unit = f" {row.unit}" if row.unit else ""
    if any(size > 1 for _, size, _ in row.packs):
        return need, " and ".join(f"{'one pack' if n == 1 else f'{n} packs'} of {size:,}{unit}" if size > 1 else f"{n} single" for n, size, _ in reversed(row.packs))
    return need, f"{row.count}" if row.unit == "m" or row.count and row.count != row.need else ""


def buy_words(row: Row) -> str:
    """The row for somebody's own list, with what they should know before buying it."""
    packs = " and ".join(f"{n} x {size:,}{' ' + row.unit if row.unit else ''}" if size > 1 else str(n) for n, size, _ in row.packs)
    said = f"{packs} x {row.name}" if all(size == 1 for _, size, _ in row.packs) else f"{row.name}: {packs}"
    return f"{said} ({row.flag})" if row.flag else said


def row_facts(row: Row, robot: Robot) -> dict:
    need, buy = how_many(row)
    return {
        "id": slug(row.name),
        "group": row.group,
        "name": row.name,
        "why": row.why,
        "note": row.note,
        "flag": row.flag,
        "optional": row.optional,
        "many": need,
        "buy": buy,
        "cost": row.cost,
        "each": row.each if row.each and row.count > 1 else None,
        "how": row.how if row.read or row.how in ("guess", "list") else "",
        "shop": row.shop,
        "shops": list(row.shops),
        "code": row.code,
        "link": row.link,
        "read": row.read.isoformat() if row.read else None,
        "also": {"shop": row.also["shop"], "link": row.also["link"], "price": row.also["price"]} if row.also else None,
        "copy": buy_words(row),
        "parts": list(row.parts),
        "wires": list(row.wires),
        "with": robot.with_it(row),
    }


def groups(listed: list[Row]) -> list[dict]:
    """What each group costs. What is optional only counts where a group has nothing else."""
    found = []
    for name in dict.fromkeys(row.group for row in listed):
        same = [row for row in listed if row.group == name]
        found.append({"name": name, "cost": round(sum(row.cost for row in same if not row.optional) or sum(row.cost for row in same), 2)})
    return found


def shops(listed: list[Row]) -> list[dict]:
    """Where he comes from, the dearest first."""
    needed = [row for row in listed if not row.optional]
    bought, found = spent_at(needed), []
    unknown = {row.shop for row in needed if row.flag == "No price yet"}
    for shop in load()["shop"]:
        name = shop["name"]
        if name not in bought or shop.get("near"):
            continue
        ships = shopping.shipping({name: bought[name]})
        free = not ships and "free_from" in shop
        found.append({
            "name": name,
            "spent": bought[name],
            "unknown": name in unknown,
            "ships": ships,
            "words": "free" if free else "in the price" if not ships else money(ships),
            "guess": bool(ships) and shop.get("how") != "page",
            "notes": ([f"Free from ${shop['free_from']}."] if free else []) + ([shop["note"]] if "note" in shop else []),
        })  # fmt: skip
    return sorted(found, key=lambda one: -one["spent"])


# ---------------------------------------------------------------- what to check


def checks() -> list[dict]:
    """Those on real parts in docs/results.json, in their order."""
    return [test for test in results.load()["tests"].values() if test["group"] == results.BENCH]


# ---------------------------------------------------------------- the cables


def cables(robot) -> list[dict]:
    """The label for both ends of every cable, with its wire in robot.json. cut: how long to cut it, in mm. own: how long it is if it
    comes ready-made. cables.md says the same."""
    known, places, found = {wire.id: wire for wire in robot.wires}, {item.id: item for item in wiring.fit_into(robot.items)}, []
    for one, id in zip(labels.labels(robot), labels.wires(), strict=True):
        wire = known[id]
        ready = 150 if wire.part else round(wire.long) if wire.long else None  # a servo's own cable
        found.append({"number": one.number, "cable": one.cable, "ends": list(one.ends), "wire": id, "cut": None if ready else wiring.cut_length(wire, places), "own": ready})
    return found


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
    cut = re.match(r"(.+?[.!?])\s+(?=\[?[A-Z])(.*)", text, re.DOTALL)
    return (cut[1], cut[2]) if cut else (text, "")


def versions_of(adds: list[str]) -> str:
    """Such as "Legs v3.1, thigh cover v4.1", each once."""
    said = []
    for id in adds:
        for words in filter(None, versions.of(id).split(", ")):
            if words not in said:
                said.append(words)
    return ", ".join(said)


def steps(robot) -> list[dict]:
    items, found, bench, ids = {item.id: item for item in robot.items}, [], None, set()
    for title, step, adds in once(robot.steps):
        early = bench in (None, BENCHES["early"]) and all(id in items and items[id].part.id.startswith("insert") for id in adds)
        place = "early" if early else SIDES.sub("", step.bench).strip()
        bench = TOGETHER if bench == TOGETHER else BENCHES.get(place, f"{place.capitalize()}, on the bench")
        start, more = first_words(step.text)
        shown = [items[id] for id in adds if id in items and items[id].part.kind in ("printed", "bought")]
        id = next(name for name in (slug(title), *(f"{slug(title)}-{n}" for n in range(2, 99))) if name not in ids)
        ids.add(id)
        found.append({
            "id": id,
            "title": title,
            "bench": bench,
            "start": start,
            "more": more,
            "tool": step.tool[:1].lower() + step.tool[1:],
            "alone": "On the bench" if bench == TOGETHER and step.bench else "",
            "versions": versions_of(adds),
            "parts": list(dict.fromkeys(item.part.name for item in shown if not item.part.id.startswith("insert_"))),
            "adds": list(adds),
        })  # fmt: skip
    return found


# ---------------------------------------------------------------- everything


def state() -> str:
    """Which robot this is about: his newest version, and whether a part of him has got a new one since."""
    data = versions.load()
    robots = versions.robots(data)
    if not robots:
        return "Bob before his first version"
    same = not versions.differences(robots[-1]["parts"], versions.parts_in_use(data))
    return f"Bob {robots[-1]['version']}" + ("" if same else " with later changes")


def notes(robot) -> list[str]:
    """The lines at the top."""
    # As long as the 3D model misses cables, the list can't be sure of them
    coming = "The head's USB cables, ribbons and small wires are still being worked out. What the list has for them is a draft and may change by a few dollars. " if any(one.open for one in connections.ALL) else ""
    said = [f"Nothing has to be bought yet. It's one order, and {NUMBERS[len(checks())].lower()} short checks come with putting him together.", f"{coming}The list and the steps come from his 3D model."]
    if waiting := not_yet(robot.items):
        said.append("**Don't print these yet:** " + full_links(waiting))
    return said


def picture() -> tuple[bytes, int, int]:
    """The wiring as wiring_picture.py draws it, small enough to carry along: a WebP, and its width and height."""
    from PIL import Image

    drawn, saved = Image.open(MODEL / "wiring.png").convert("RGB"), io.BytesIO()
    drawn.save(saved, "WEBP", quality=70, method=6)
    return saved.getvalue(), drawn.width, drawn.height


def facts(robot: Robot | None = None) -> dict:
    from PIL import Image

    robot = robot or Robot()
    listed, model = rows(robot), robot.model
    said = totals(listed)
    left = sum(bool(one.open) for one in connections.ALL)
    wide, high = Image.open(MODEL / "wiring.png").size
    return {
        "state": state(),
        "notes": notes(model),
        "sums": said,
        "sums_notes": {"ships": "Mostly a guess, at $7 a parcel", "all": f"Without tax. {about(said['guessed'])} of it are guesses, shipping aside. Spares and extras would be {about(said['optional'])} more."},
        "prices": f"Prices in US dollars, read {span([row.read for row in listed if row.read])}. Those from a web search can be older than that. A guess is marked as one. Look at the price again before you order.",
        "rows": [row_facts(row, robot) for row in listed],
        "groups": groups(listed),
        "shops": shops(listed),
        "shops_note": f"Few on purpose: every shop ships its own parcel. [The power board has its own list]({MAIN}/hardware/power-board-v3/prices.md), and its parts come from these shops too.",
        "safety": [{"title": title, "text": text} for title, text in SAFETY],
        "checks": {
            "note": "Only what is strictly necessary. Everything else he shows in use.",
            "list": [{"name": one["name"], "how": one["how"], "goal": one["goal"], "link": f"{MAIN}/{one['from']}"} for one in checks()],
        },
        "care": {
            "note": "He counts his hours of walking himself, and says on his page when it is 20 again.",
            "list": [{"name": name, "when": when, "how": how} for name, when, how in CARE],
        },
        "wiring": {
            "note": "Drawn from the same 3D model. The colors only tell the wires apart: which ones the real wires get is not decided yet.",
            "alt": "Bob's wiring: battery, power board, legs, neck and head",
            "width": wide,
            "height": high,
            "full": f"{MAIN}/hardware/model/wiring.png",
        },
        "labels": {
            "note": f"Do it before a cable goes in. All servo sockets look alike, and the program can't notice two cables that are swapped. [Print the labels at actual size]({PDF}), or write them by hand: each end gets the cable's number and where it goes. J1 to J12 are on the power board, and right and left are his own. [How long to cut each cable]({MAIN}/hardware/model/cables.md)",
            "missing": f"{left} more cables, most of them in the head, get their labels when they are drawn." if left else "",
            "list": cables(model),
        },
        "steps": {
            "note": f"Make and [label the cables](#labels) first. Then in this order, or something will be in the way. Each step names the versions of its parts. [What changed in each version]({MAIN}/docs/versions.md)",
            "list": steps(model),
        },
        "questions": [{"ask": one.ask, "why": one.why} for one in model.questions.values()],
    }
