"""What one robot takes: the list in parts.toml, with how many of each from the 3D model.

    cd hardware/model && uv run ../build-page/shopping.py     prints the list and its totals
"""

import importlib.util
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from fnmatch import fnmatchcase
from functools import cache
from itertools import product
from math import ceil
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW = "Not on the list yet"  # the group for what the model holds and parts.toml doesn't
MODEL, BOARD = HERE.parent / "model", HERE.parent / "power-board-v3"
sys.path.insert(0, str(MODEL))


@dataclass
class Row:
    """One line of the list, worked out."""

    group: str
    name: str
    why: str
    need: float = 0  # pieces, meters or grams
    unit: str = ""
    packs: list = field(default_factory=list)  # (how many packs, how many are in one, price of one)
    cost: float = 0
    guessed: float = 0  # how much of the cost is a guess
    shop: str = ""
    shops: list = field(default_factory=list)  # all of them, if its parts come from several
    code: str = ""  # what to look for on a page with many sizes
    link: str = ""
    optional: bool = False
    also: dict = field(default_factory=dict)
    read: date | None = None
    how: str = "guess"
    note: str = ""
    flag: str = ""  # what somebody should know before buying it
    parts: list = field(default_factory=list)  # the pieces of the 3D model that this pays for, by their ids
    wires: list = field(default_factory=list)  # and the wires it is for

    @property
    def count(self) -> int:
        return sum(n for n, _, _ in self.packs)

    @property
    def each(self) -> float | None:
        """The price of one, or nothing if packs of different size are mixed."""
        return self.packs[0][2] if len(self.packs) == 1 else None


@cache
def load() -> dict:
    return tomllib.loads((HERE / "parts.toml").read_text(encoding="utf-8"))


@cache
def board():
    """Power board v3's own list of parts."""
    spec = importlib.util.spec_from_file_location("power_board_v3", BOARD / "design.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look themselves up there
    spec.loader.exec_module(module)
    return module


def board_parts(spares: bool) -> list:
    """How many of each part we buy for the power board, or how many spares."""
    ours = ("Shipping", "Battery wires")  # our own list has the shipping, and the plug and the wire that these are made of
    listed = [(bought.spare if spares else n - bought.spare, bought) for n, bought in board().price_list() if not bought.what.startswith(ours)]
    return [(n, bought) for n, bought in listed if n]


def cables(part: dict) -> list:
    """The connections that a row of parts.toml is for."""
    from connections import ALL

    return [one for one in ALL if any(fnmatchcase(one.id, name) for name in part.get("cable", []))]


def cheapest(need: float, packs: list) -> list:
    """Which packs hold at least `need` for the least money."""
    packs = [tuple(pack) for pack in packs]
    most = [ceil(need / size) for size, _ in packs]
    mixes = (mix for mix in product(*(range(n + 1) for n in most)) if sum(n * size for n, (size, _) in zip(mix, packs)) >= need - 1e-9)
    best = min(mixes, key=lambda mix: (sum(n * price for n, (_, price) in zip(mix, packs)), sum(mix)))
    return [(n, size, price) for n, (size, price) in zip(best, packs) if n]


class Robot:
    """How many of what the 3D model holds."""

    def __init__(self, model=None):
        import shapes
        import wiring
        from robot import robot

        self.model = model or robot()
        self.parts = {item.part.id: item.part for item in self.model.items}
        self.count = Counter(item.part.id for item in self.model.items)
        self.color = lambda part: shapes.build(part).bodies[0].color
        self.meters = Counter()  # by thickness, every wire of a cable by itself
        self.made = [wire for wire in self.model.wires if wiring.made_here(wire)]  # servo cables we make
        self.blanks = sum(item.part.id == "blank_plug" and "adapter" not in item.id for item in self.model.items)  # the servo adapter's plugs are on the power board's list
        places = {item.id: item for item in wiring.fit_into(self.model.items)}
        ready = {wire for part in load()["part"] if part.get("ready") for one in cables(part) for wire in one.wires}  # they come with something, such as the battery
        self.wires = [wire for wire in self.model.wires if not wire.part and wire.id not in ready]
        for wire in self.wires:
            if wire.gauge.endswith("AWG"):
                self.meters[wiring.kind(wire)] += wiring.many(wire) * wiring.cut_length(wire, places) / 1000
        self.made_of = lambda thick: [wire.id for wire in self.wires if wiring.kind(wire) == thick]

    def matching(self, names: list[str]) -> list[str]:
        return [id for id in self.count if any(fnmatchcase(id, name) for name in names)]

    def items(self, ids: list[str]) -> list[str]:
        """Every piece of the robot that is one of these parts: "left_hip_yaw_servo" and 13 more for "sts3215"."""
        return [item.id for item in self.model.items if item.part.id in ids]

    def with_it(self, row: Row) -> list[str]:
        """The pieces that come with what a row buys, such as a servo's horns, by the lists `with` and `paid` of parts.toml."""
        bought = {item.part.id for item in self.model.items if item.id in row.parts}
        found = [id for one in load()["with"] if one["of"] in bought for id in self.items(self.matching(one["model"]))]
        return found + ([id for part in load()["part"] for id in part.get("paid", [])] if "power_board" in bought else [])

    def printed(self, kinds: list[str], color: str | None) -> list:
        """All printed pieces of these plastics and this color."""
        some = [item for item in self.model.items if item.part.kind == "printed" and any(fnmatchcase(item.part.material, kind) for kind in kinds)]
        return [item for item in some if color is None or self.color(item.part) == color]

    def grams(self, kinds: list[str], color: str | None) -> float:
        """What they weigh, each once: nothing gets printed ahead."""
        return sum(item.part.grams for item in self.printed(kinds, color))


def worked_out(part: dict, robot: Robot, row: Row):
    """The rows whose number or price comes from somewhere else than a count of parts."""
    if part["work"] == "servo_plugs":
        row.need = 2 * len(robot.made) + robot.blanks
    elif part["work"] == "servo_contacts":
        row.need = 6 * len(robot.made) + robot.blanks
    elif part["work"] in ("board", "board_spares"):
        listed = board_parts(spares=part["work"] == "board_spares")
        cost = sum(n * bought.price for n, bought in listed)
        row.need, row.packs, row.cost = 1, [(1, 1, round(cost, 2))], round(cost, 2)
        row.guessed = round(sum(n * bought.price for n, bought in listed if "guess" in bought.seen), 2)
        row.how, row.shops = "list", part["shops"]


def rows(robot: Robot) -> list[Row]:
    found = []
    for part in load()["part"]:
        row = Row(part["group"], part["name"], part["for"], shop=part.get("shop", ""), code=part.get("code", ""), link=part.get("link", ""), also=part.get("also", {}), read=part.get("read"), how=part.get("how", ""), note=part.get("note", ""), flag=part.get("flag", ""), optional=part.get("optional", part["group"] == "Spares"))
        ids = robot.matching(part.get("model", []))
        row.parts = [id for id in robot.items(ids) if id not in part.get("paid", [])]
        row.wires = [wire for one in cables(part) for wire in one.wires]
        row.need = sum(robot.count[id] for id in ids) - len(part.get("paid", []))
        if part.get("once"):
            row.need = min(row.need, 1)
        if "model" in part and not ids:
            if "count" not in part:
                continue  # this robot has none
            row.flag = "Not in the 3D model yet"
        if not ids:
            row.need = part.get("count", 0)
        if "wire" in part:
            row.need, row.unit = robot.meters[part["wire"]["thick"]] + part["wire"]["more"], "m"
        if "plastic" in part:
            row.need, row.unit = robot.grams(part["plastic"], part.get("color")), "g"
            row.parts = [item.id for item in robot.printed(part["plastic"], part.get("color"))]
        if "work" in part:
            worked_out(part, robot, row)
        if not row.packs and row.need:
            row.packs = cheapest(row.need * (1 + part.get("reserve", 0)), part["packs"])
            row.cost = round(sum(n * price for n, _, price in row.packs), 2)
            row.guessed = row.cost if row.how == "guess" else 0
        if row.need:
            found.append(row)
    return found + missing(robot)


def missing(robot: Robot) -> list[Row]:
    """What the model holds and the list doesn't, with the price the model knows, so that nothing gets lost."""
    from connections import ALL

    paid = [name for part in load()["part"] for name in part.get("model", [])]
    found = []
    for one in load()["with"]:
        need, there = sum(robot.count[id] for id in robot.matching(one["model"][:1])), one["each"] * robot.count[one["of"]]
        if need > there:
            found.append(Row(NEW, robot.parts[robot.matching(one["model"])[0]].name, f"Only {there} come with other parts, and {need} are needed.", need - there, flag="No price yet", parts=robot.items(robot.matching(one["model"])[:1])))
        paid += one["model"]
    for id, n in sorted(robot.count.items()):
        part = robot.parts[id]
        if part.kind in ("bought", "screw") and not any(fnmatchcase(id, name) for name in paid):
            price = part.price or 0
            found.append(Row(NEW, part.name + (f": {part.maker}" if part.maker else ""), part.purpose, n, packs=[(n, 1, price)], cost=round(n * price, 2), guessed=round(n * price, 2), link=part.link, flag="New in the 3D model" if price else "No price yet", parts=robot.items([id])))
    for plastic in sorted({part.material for part in robot.parts.values() if part.kind == "printed"}):
        if not any(fnmatchcase(plastic, kind) for part in load()["part"] for kind in part.get("plastic", [])):
            found.append(Row(NEW, f"Plastic: {plastic}", "Some printed parts are made of it.", robot.grams([plastic], None), "g", flag="No price yet", parts=[item.id for item in robot.printed([plastic], None)]))
    bought = {part["wire"]["thick"] for part in load()["part"] if "wire" in part}
    for thick in sorted(robot.meters.keys() - bought):
        found.append(Row(NEW, f"Wire, {thick}", "The 3D model has wires this thick.", robot.meters[thick], "m", flag="No price yet", wires=robot.made_of(thick)))
    known = {one.id for part in load()["part"] for one in cables(part)}
    found += [Row(NEW, f"Cable: {one.start} to {one.end}", "It's among his connections, and no row of the list is for it.", 1, flag="No price yet") for one in ALL if one.id not in known]
    return found


def shipping(bought: dict[str, float]) -> float:
    """What the parcels cost, from what we spend at each shop."""
    known = {shop["name"]: shop for shop in load()["shop"]}
    return round(sum(known[name]["ships"] for name, spent in bought.items() if spent < known[name].get("free_from", 1e9)), 2)


def spent_at(listed: list[Row]) -> dict[str, float]:
    """How much we spend at each shop. The power board's parts come from several, and count as nothing here."""
    spent = Counter()
    for row in listed:
        for shop in row.shops or [row.shop]:
            spent[shop] += 0 if row.shops else row.cost
    return {shop: round(cost, 2) for shop, cost in spent.items() if shop}


def totals(listed: list[Row]) -> dict:
    """The sums. What is optional has one of its own and is in no other."""
    needed = [row for row in listed if not row.optional]
    robot, tools = [row for row in needed if row.group != "Tools"], [row for row in needed if row.group == "Tools"]
    add = lambda some, what: round(sum(getattr(row, what) for row in some), 2)
    spent = spent_at(needed)
    near = {shop["name"] for shop in load()["shop"] if shop.get("near")}
    said = {"robot": add(robot, "cost"), "tools": add(tools, "cost"), "ships": shipping(spent), "guessed": add(needed, "guessed"), "optional": add([row for row in listed if row.optional], "cost")}
    return said | {"shops": len(spent.keys() - near), "all": round(said["robot"] + said["tools"] + said["ships"], 2)}


def amount(row: Row) -> str:
    """ "14", or "60, 2 bags" where they come in packs."""
    if row.unit == "g":
        need = f"{row.need:.0f} g"
    elif row.unit == "m":
        need = f"{row.need:.1f} m"
    else:
        need = f"{row.need:g}"
    if any(size > 1 for _, size, _ in row.packs):
        unit = f" {row.unit}" if row.unit else ""
        need += ": " + " and ".join(f"{n} x {size}{unit}" for n, size, _ in row.packs)
    elif row.unit == "m" or row.count and row.count != row.need:
        need += f", buy {row.count}"
    return need


def text(listed: list[Row]) -> str:
    lines, group = [], None
    for row in listed:
        if row.group != group:
            group = row.group
            lines += ["", f"### {group}: ${sum(r.cost for r in listed if r.group == group):.2f}", "", "| What | How many | Each | Together | From, day |", "|---|---|---|---|---|"]
        each = "" if row.each is None else f"{row.each:.2f}"
        day = {"guess": "guess", "list": "the power board's own list", "": ""}.get(row.how, f"{row.shop}, {row.read:%b %d}{ {'search': ' (search)', 'ours': ' (our list)'}.get(row.how, '')}" if row.read else "")
        name = f"[{row.name}]({row.link})" if row.link else row.name
        flag = ", ".join(filter(None, [row.flag, "optional" if row.optional else ""]))
        lines.append(f"| {name}{f' ({flag})' if flag else ''} | {amount(row)} | {each} | {row.cost:.2f} | {day} |")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    everything = rows(Robot())
    print(text(everything))
    print("\nSpent at:", spent_at(everything))
    print()
    print(totals(everything))
