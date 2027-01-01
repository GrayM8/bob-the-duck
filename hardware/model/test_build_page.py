"""The build sheet: does it count right, and does it hold everything? Its look is checked by hardware/build-page/check.py."""

import csv
import json
import re
import sys
from collections import Counter
from dataclasses import replace
from datetime import date
from html import escape
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent / "build-page"))  # at the end: it has a check.py too
import build_page  # noqa: E402
import facts  # noqa: E402
import prices  # noqa: E402
import sheet  # noqa: E402
import shopping  # noqa: E402


@pytest.fixture(scope="module")
def robot():
    return shopping.Robot()


@pytest.fixture(scope="module")
def listed(robot):
    return shopping.rows(robot)


@pytest.fixture(scope="module")
def said(robot):
    return json.loads(json.dumps(facts.facts(robot)))  # as the viewer gets it


@pytest.fixture(scope="module")
def page(robot):
    return build_page.page(robot)


def test_packs_are_the_cheapest_mix():
    packs = [[12, 3.11], [50, 8.40]]
    assert shopping.cheapest(20, packs) == [(2, 12, 3.11)]
    assert shopping.cheapest(60, packs) == [(1, 12, 3.11), (1, 50, 8.40)]
    assert shopping.cheapest(36, packs) == [(1, 50, 8.40)]
    assert shopping.cheapest(1, packs) == [(1, 12, 3.11)]


def test_the_list_counts_what_the_model_holds(robot, listed):
    need = {row.name: row.need for row in listed}
    assert need[next(name for name in need if "STS3215-C018, 12 V" in name)] == robot.count["sts3215"]
    printed = sum(item.part.grams for item in robot.model.items if item.part.kind == "printed")
    assert sum(row.need for row in listed if row.unit == "g") == pytest.approx(printed, abs=1), "some plastic is counted twice or not at all"


def test_both_servo_boards_are_paid_once(robot, listed):
    """One is on the power board's own list, the other on ours."""
    ours = next(row for row in listed if "Bus Servo Adapter" in row.name)
    theirs = sum(n - bought.spare for n, bought in shopping.board().price_list() if "Bus Servo Adapter" in bought.number)
    assert (ours.need, theirs) == (1, 1) and robot.count["servo_adapter"] == 2


def test_what_the_power_boards_list_has_is_paid_once(robot, listed):
    """Its battery wires are made of a plug and wire from our list. The servo adapter's plugs are on its list and not on ours."""
    board = next(row for row in listed if row.name.startswith("Power board v3"))
    theirs = [(n - bought.spare, bought) for n, bought in shopping.board().price_list()]
    left_out = [bought.what for _, bought in theirs if bought.what.startswith(("Shipping", "Battery wires"))]
    assert len(left_out) == 2 and board.cost == pytest.approx(sum(n * bought.price for n, bought in theirs if bought.what not in left_out), abs=0.01)
    model, cable, plug = robot.model, robot.made[0], next(item for item in robot.model.items if item.part.id == "blank_plug")
    more = replace(model, items=[*model.items, replace(plug, id="adapter_blank_plug")], wires=[*model.wires, replace(cable, id="adapter_cable", end="servo_adapter.servo 1")])
    assert (len(shopping.Robot(more).made), shopping.Robot(more).blanks) == (len(robot.made), robot.blanks)


def test_all_wires_are_counted_whatever_their_color(robot, listed):
    import wiring

    ours = [wire for wire in robot.wires if wire.gauge.endswith("22 AWG")]
    assert not {"battery_plus", "adapter_data"} & {wire.id for wire in ours}, "these come with the battery and with the power board"
    places = {item.id: item for item in wiring.fit_into(robot.model.items)}
    each = {wire.id: 3 if "servo data" in wire.carries else 2 if wire.gauge.startswith("2 x ") else 1 for wire in ours}
    assert len({wire.color for wire in ours}) > 1 and set(each.values()) == {1, 2, 3}
    assert robot.meters["22 AWG"] + robot.meters["22 AWG fine"] == pytest.approx(sum(each[wire.id] * wiring.cut_length(wire, places) for wire in ours) / 1000)
    assert next(row.need for row in listed if "22 AWG, by the meter" in row.name) >= robot.meters["22 AWG"] > 0
    assert next(row.need for row in listed if "168 thin strands" in row.name) >= robot.meters["22 AWG fine"] > 0
    robot.meters["30 AWG"] = 2.0
    try:
        assert [row.need for row in shopping.missing(robot) if row.name == "Wire, 30 AWG"] == [2.0]
    finally:
        del robot.meters["30 AWG"]


def test_a_part_nobody_listed_shows_up(robot):
    part = next(part for part in robot.parts.values() if part.id == "sts3215")
    robot.count["surprise"], robot.parts["surprise"] = 3, replace(part, id="surprise", name="Surprise", price=2.5)
    try:
        found = [row for row in shopping.missing(robot) if row.group == shopping.NEW and row.name.startswith("Surprise")]
        assert [(row.need, row.cost) for row in found] == [(3, 7.5)]
    finally:
        del robot.count["surprise"], robot.parts["surprise"]


def test_the_sums_fit_together(listed):
    said = shopping.totals(listed)
    assert said["robot"] + said["tools"] == pytest.approx(sum(row.cost for row in listed if not row.optional), abs=0.01)
    assert said["all"] == pytest.approx(said["robot"] + said["tools"] + said["ships"], abs=0.01)
    assert 0 < said["ships"] < said["robot"]


def test_shipping_is_free_from_some_sum_on():
    assert shopping.shipping({"MatterHackers": 34.0}) == 7
    assert shopping.shipping({"MatterHackers": 35.0}) == 0


def test_every_row_says_where_and_when():
    data = shopping.load()
    shops, names = {shop["name"] for shop in data["shop"]}, Counter(part["name"] for part in data["part"])
    assert max(names.values()) == 1
    for part in data["part"]:
        name = part["name"]
        assert part.get("shop") is None or part["shop"] in shops, f"{name}: this shop isn't among the shops above"
        assert all(shop in shops for shop in part.get("shops", [])), name
        if "packs" in part:
            assert part["how"] in ("page", "search", "ours", "guess"), name
            assert part.get("link"), f"{name}: no row without a page where it can be bought"
            assert part["how"] == "guess" or part["read"] <= date.today(), f"{name}: a price needs its day"
        for url in filter(None, [part.get("link"), part.get("also", {}).get("link")]):
            assert "amazon." not in url and "amzn." not in url, f"{name}: nothing from Amazon"


def test_the_page_holds_everything(robot, listed, page):
    assert "Nothing has to be bought yet" in page
    assert facts.checks() and all(escape(one["name"]) in page for one in facts.checks())
    assert page.count('<tr class="one"') == len(listed)
    assert all(escape(f"({row.flag})") in page for row in listed if row.flag), "whoever copies the list has to see the warnings, too"
    ids = re.findall(r'\sid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    told = [adds for _, _, some in facts.once(robot.model.steps) for adds in some]
    assert sorted(told) == sorted(id for step in robot.model.steps for id in step.adds)
    assert page.count('<span class="no">') == len(facts.once(robot.model.steps)) + len(facts.checks())


def test_every_piece_of_him_is_paid_for(robot, said):
    """So that the viewer can say of any piece what it costs, and show any row in 3D."""
    pieces, wires = {item.id: item for item in robot.model.items}, {wire.id for wire in robot.model.wires}
    pays = Counter(id for row in said["rows"] for id in row["parts"] + row["with"])
    assert not pays.keys() - pieces.keys() and not {id for row in said["rows"] for id in row["wires"]} - wires
    assert [id for id in pieces if id not in pays] == ["body_wiring"], "that one only stands in for the wires' weight"
    assert {id for id, rows in pays.items() if rows > 1} == {"computer"}, "it comes in two rows, with its cooler"
    screws = [row for row in said["rows"] if row["parts"] and all(pieces[id].part.kind == "screw" for id in row["parts"])]
    assert len(screws) > 10 and not [row["name"] for row in screws if row["many"] != str(len(row["parts"]))]


def test_what_links_lead_to_is_there_once(said):
    """A link into the page names a row, a step or a wire, so no two may have the same name."""
    for ids in ([row["id"] for row in said["rows"]], [step["id"] for step in said["steps"]["list"]]):
        assert len(set(ids)) == len(ids) and all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", id) for id in ids)


def test_all_steps_are_told(robot, said):
    told = [id for step in said["steps"]["list"] for id in step["adds"]]
    assert sorted(told) == sorted(id for step in robot.model.steps for id in step.adds)
    assert said["groups"] and {row["group"] for row in said["rows"]} == {group["name"] for group in said["groups"]}


def test_the_texts_hold_nothing_but_links_and_bold_words(said):
    def texts(one):
        if isinstance(one, str):
            yield one
        elif isinstance(one, (dict, list)):
            for part in one.values() if isinstance(one, dict) else one:
                yield from texts(part)

    anchors = {"buy", "shops", "safety", "checks", "wiring", "labels", "build", "open"}
    for text in texts(said):
        for url in re.findall(r"\]\(([^)]*)\)", text):
            assert url.startswith("https://") or url[:1] == "#" and url[1:] in anchors, f"{url} leads nowhere from the page"
        plain = re.sub(r"\[[^]]+\]\([^)\s]+\)", "", re.sub(r"\*\*(.+?)\*\*", r"\1", text))
        assert not re.search(r"\]\(|\*\*|</?[a-z]+>", plain), text


def test_no_text_names_a_file_without_a_link(said):
    """Who reads the page doesn't have the repo in front of them. Only a command to type stands there as it is, in bold."""
    told = [words for row in said["rows"] for words in (row["why"], row["note"])] + [step[key] for step in said["steps"]["list"] for key in ("start", "more")]
    told += [one[key] for one in said["checks"]["list"] for key in ("how", "goal")] + [one["text"] for one in said["safety"]] + said["notes"]
    for text in told:
        rest = re.sub(r"\*\*uv run [^*]+\*\*", "", re.sub(r"\]\([^)]+\)", "]", text))
        assert not re.search(r"`|\buv run\b|README|\b[\w/-]+\.(py|md|toml|json|png|csv|step|stl)\b", rest), text


def test_links_into_the_repo_lead_somewhere(said):
    """Each file is there, and each heading."""
    repo = build_page.HERE.parents[1]
    links = set(re.findall(rf"{facts.REPO}/(?:blob|tree)/main/([^)\"\\\s]+)", json.dumps(said, ensure_ascii=False)))
    assert len(links) > 10
    for name, _, heading in (link.partition("#") for link in links):
        assert (repo / name).exists(), name
        if heading:
            page = repo / name / "README.md" if (repo / name).is_dir() else repo / name
            found = re.findall(r"^#+ (.+)$", page.read_text(encoding="utf-8"), re.MULTILINE)
            titles = {re.sub(r"[^\w\- ]", "", one.lower()).replace(" ", "-") for one in found}
            assert heading in titles, f"{name} has no heading #{heading}"


def test_the_lengths_are_those_of_the_cable_list(said):
    """Nobody may cut a cable that comes ready-made."""
    import wiring

    lines = [[cell.strip() for cell in line.split("|")[1:-1]] for line in wiring.CABLES.read_text(encoding="utf-8").splitlines() if line.startswith("|")]
    size = {line[0]: line[4] for line in lines if len(line) == 7}
    for one in said["labels"]["list"]:
        assert (one["cut"] is None) != (one["own"] is None), one["cable"]
        assert size[one["cable"]] == (f"{one['cut']} mm" if one["cut"] else "not cut, 150 mm" if size[one["cable"]].startswith("not") else f"its own, about {one['own']} mm"), one["cable"]


def test_the_page_asks_nothing_of_other_sites(page):
    assert not re.search(r"<(?:script|link|img|iframe|source)\b[^>]*(?:src|href)=\"(?!data:)", page)
    assert not re.search(r"url\((?!data:)", page)


def test_left_and_right_are_told_once():
    class Step:
        def __init__(self, title, text, *adds):
            self.title, self.text, self.tool, self.adds, self.bench = title, text, "", adds, ""

    steps = [Step("Left foot", "Screw it on.", "a"), Step("Deck", "Lay it down.", "b"), Step("Right foot", "Screw it on.", "c")]
    assert [(title, adds) for title, _, adds in facts.once(steps)] == [("Foot, twice", ["a", "c"]), ("Deck", ["b"])]


def test_prices_find_a_size_in_a_table():
    table = '<tr><td><a href="x">F2004</a></td><td>12pcs</td><td>$3.97</td></tr><tr><td><a href="x">F2004-50</a></td><td>\n$11.21</td></tr><tr><td>F2008</td><td>sold out</td></tr><tr><td>$9</td></tr>'
    assert prices.in_table(table, "F2004") == 3.97
    assert prices.in_table(table, "F2004-50") == 11.21
    assert prices.in_table(table, "F2008") is None
    assert prices.together(table, "F2004") == 3.97 and prices.together(table, "F2004, F2004-50") == 15.18
    assert prices.together(table, "F2004, F2008") is None  # not a sum with something missing


def test_a_new_price_is_written_with_its_day():
    text = '[[part]]\nname = "A"\npacks = [[1, 2.00]]\nread = 2026-12-29\nhow = "search"\n\n[[part]]\nname = "B"\npacks = [[1, 2.00]]\nread = 2026-12-29\nhow = "page"\n'
    new = prices.write(text, {"name": "A", "packs": [[1, 2.0]]}, [2.5], date(2026, 12, 30))
    assert new == text.replace('[[1, 2.00]]\nread = 2026-12-29\nhow = "search"', '[[1, 2.50]]\nread = 2026-12-30\nhow = "page"')


def test_every_cable_has_two_labels(robot, page):
    """Two cables may only share a label where they share a pin or a clip."""
    import labels

    some = labels.labels(robot.model)
    assert [one.number for one in some] == list(range(1, len(robot.model.wires) + 1))
    servo = [end for one in some for end in one.ends if "servo, " in end and end.endswith(" socket") and "servo socket" not in end or end[:2] in ("J3", "J4", "J5", "J6", "J7")]
    assert len(set(servo)) == len(servo) == 2 * 14, "two servo cables have the same label"
    assert {"J4, left knee", "Left knee servo, rear socket"} == set(next(one.ends for one in some if one.cable == "Cable to the left knee"))
    assert all(escape(end) in page for one in some for end in one.ends)
    assert f"({labels.mark(some)})".encode() in labels.SHEET.read_bytes(), "run `uv run ../build-page/labels.py` and commit cable_labels.pdf"


def test_every_connection_has_its_cable_on_the_list(robot):
    """And every cable on the list has a connection, or an older version's cables stay on it."""
    from connections import ALL, BY_ID

    data = shopping.load()["part"]
    bought = {one.id for part in data for one in shopping.cables(part)}
    assert not [one.id for one in ALL if one.id not in bought], "parts.toml has no row for these: give one to `cable`"
    for part in data:
        name, mine = part["name"], shopping.cables(part)
        for id in part.get("cable", []):
            assert any(shopping.fnmatchcase(one, id) for one in BY_ID), f"{name}: there is no connection {id} in connections.py"
        if part["group"] == "Wires and plugs" or "cable" in name.lower() and part["group"] != "Tools":
            assert bool(mine) != part.get("everywhere", False), f"{name}: which connections is it for?"
        if "cable" in name.lower() and mine:
            assert part.get("count", 0) <= len(mine), f"{name}: more cables than connections"


def test_each_wire_is_bought_for_the_connections_made_of_it(robot):
    import wiring
    from connections import ALL

    of = {wire: one.id for one in ALL for wire in one.wires}
    made, ours = {}, {of[wire.id] for wire in robot.wires}
    for wire in robot.wires:
        made.setdefault(wiring.kind(wire), set()).add(of[wire.id])
    for part in shopping.load()["part"]:
        if "wire" in part:
            assert {one.id for one in shopping.cables(part)} & ours == made.get(part["wire"]["thick"], set()), part["name"]


def test_a_connection_nobody_listed_shows_up(robot, monkeypatch):
    import connections

    monkeypatch.setattr(connections, "ALL", [*connections.ALL, connections.Connection("new", "Computer", "Tail light", "signal", open="Just an idea.")])
    assert [row.name for row in shopping.missing(robot) if row.name.startswith("Cable")] == ["Cable: Computer to Tail light"]


def test_the_table_for_a_spreadsheet_costs_the_same(listed):
    bought = ["TRUE", listed[0].name + ", single", "4", "$15.99", "$63.96", "Servos", "WowRobo", ""]
    gone = ["TRUE", "A part of an older robot", "2", "$1,000.50", "$2,001.00", "Servos", "Its shop", "Its note"]
    rows = list(csv.reader(sheet.written(sheet.table(listed, [bought, gone])).splitlines()))
    assert all(len(row) == len(sheet.HEAD) for row in rows) and rows[sheet.START - 2] == sheet.HEAD
    parts, said = rows[sheet.START - 1 :], shopping.totals(listed)
    assert [row[4] for row in parts] == [f"=C{number}*D{number}" for number in range(sheet.START, sheet.START + len(parts))]
    cost = lambda some: pytest.approx(sum(float(row[2]) * float(row[3]) for row in some), abs=0.01)
    later = [row for row in parts if row[5] == sheet.LATER]
    assert said["all"] == cost(row for row in parts if row not in later) and said["optional"] == cost(later[:-1])
    assert [row[1] for row in parts if row[0] == "TRUE"] == [bought[1], gone[1]] and parts[-1][2:4] == ["2", "1000.50"]
    assert f"E{sheet.START}:E{sheet.START + len(parts) - 1}" in rows[2][4], "the sum leaves out some rows"


def test_every_line_of_the_spreadsheet_leads_to_a_shop(listed):
    parts = [row for row in sheet.table(listed)[sheet.START - 1 :] if row[5] != "Shipping"]
    assert not [row[1] for row in parts if "HYPERLINK" not in row[6]]
