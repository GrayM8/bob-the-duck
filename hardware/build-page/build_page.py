"""Makes the build sheet: what to buy, what to check and how Bob goes together, on one page.

    cd hardware/model && uv run ../build-page/build_page.py     writes hardware/build-page/_out/index.html

What it says comes from facts.py, which has it from the 3D model, parts.toml and docs/results.json. So nothing here has to be
kept up to date by hand, and the page itself isn't in the repo.
"""

import base64
import re
import sys
from datetime import date
from html import escape

import facts
from facts import NUMBERS, about, money, short_day
from shopping import HERE, Robot

OUT = HERE / "_out" / "index.html"


def rich(text: str) -> str:
    """Text from facts.py with its [links](...) and **bold** words."""
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(text))
    return re.sub(r"\[([^]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)


def link(url: str, words: str) -> str:
    return f'<a href="{escape(url)}">{words}</a>' if url else words


# ---------------------------------------------------------------- the list


def price(row: dict) -> str:
    if not row["cost"]:
        return "no price yet" if row["flag"] == "No price yet" else ""
    return money(row["cost"]) + (f'<span class="note">{money(row["each"])} each</span>' if row["each"] else "")


def where(row: dict) -> str:
    """The shop, the day of the price and where we got it from."""
    if row["how"] == "list":
        said = [link(row["link"], "Its own list")]
    elif row["how"] == "guess":
        said = [f"{escape(row['shop'] or 'No shop yet')} <span class='tag dash'>guess</span>"]
    elif row["how"]:
        source = {"page": "read", "search": "from a web search,", "ours": "our note of"}[row["how"]]
        said = [link(row["link"], escape(row["shop"])) + (f", {escape(row['code'])}" if row["code"] else ""), f'<span class="day">{source} {short_day(date.fromisoformat(row["read"]))}</span>']
    else:
        said = []
    if also := row["also"]:
        said.append(f'<span class="day">or {link(also["link"], escape(also["shop"]))}, {money(also["price"])}</span>')
    return "".join(said)


def list_row(row: dict) -> str:
    id, tags = row["id"], [tag for tag in (row["flag"], "optional" if row["optional"] else "") if tag]
    shop = row["shop"] or ("Several shops" if row["shops"] else "No shop yet")
    marks = "".join(f' <span class="tag">{escape(tag)}</span>' for tag in tags)
    note = f'<span class="note">{escape(row["note"])}</span>' if row["note"] else ""
    buy = f'<span class="note">buy {row["buy"]}</span>' if row["buy"] else ""
    return (
        f'<tr class="one" data-id="{id}" data-cost="{row["cost"]}" data-group="{escape(row["group"])}" data-shop="{escape(shop)}" data-buy="{escape(row["copy"])}"{" data-optional=1" if row["optional"] else ""}>'
        f'<td><input type="checkbox" id="{id}" aria-label="Bought: {escape(row["name"])}"></td>'
        f'<td class="what"><label for="{id}">{escape(row["name"])}</label>{marks}<span class="for">{escape(row["why"])}</span>{note}</td>'
        f'<td class="many">{row["many"]}{buy}</td><td class="cost n">{price(row)}</td><td class="where">{where(row)}</td></tr>'
    )


def the_list(said: dict) -> str:
    lines = []
    for group in said["groups"]:
        lines.append(f'<tr class="g"><td colspan="3">{escape(group["name"])}</td><td class="n">{money(group["cost"]) if group["cost"] else ""}</td><td></td></tr>')
        lines += [list_row(row) for row in said["rows"] if row["group"] == group["name"]]
    return "\n".join(lines)


def shop_row(shop: dict) -> str:
    notes = f'<span class="small"><br>{escape(" ".join(shop["notes"]))}</span>' if shop["notes"] else ""
    spent = money(shop["spent"]) if shop["spent"] else "no price yet" if shop["unknown"] else "see board"
    guess = " <span class='tag dash'>guess</span>" if shop["guess"] else ""
    return f'<tr><td>{escape(shop["name"])}{notes}</td><td class="n">{spent}</td><td class="n">{shop["words"]}{guess}</td></tr>'


# ---------------------------------------------------------------- the rest


def check(number: int, one: dict) -> str:
    return (
        f'<li><span class="no">{number}</span><div><h3>{escape(one["name"])}</h3><p>{escape(one["how"])}</p>'
        f'<p class="meta">It passes when {escape(one["goal"])}. {link(one["link"], "How to do it")}</p></div></li>'
    )


def the_steps(steps: list[dict]) -> str:
    said, bench = [], None
    for number, step in enumerate(steps, 1):
        if step["bench"] != bench:
            said += ["</ol>"] if bench is not None else []
            bench = step["bench"]
            said.append(f'<p class="bench">{escape(bench)}</p><ol class="build">')
        meta = " · ".join(filter(None, [step["alone"], f"Tool: {escape(step['tool'])}" if step["tool"] else "", escape(step["versions"])]))
        inside = (f"<p>{escape(step['more'])}</p>" if step["more"] else "") + (f'<p class="meta">Parts: {escape(", ".join(step["parts"]))}</p>' if step["parts"] else "")
        details = f"<details><summary>{'The rest of it' if step['more'] else 'The parts'}</summary>{inside}</details>" if inside else ""
        said.append(f'<li><span class="no">{number}</span><div><h3>{escape(step["title"])}</h3><p>{escape(step["start"])}</p>{f"""<p class="meta">{meta}</p>""" if meta else ""}{details}</div></li>')
    return "\n".join([*said, "</ol>"])


def the_wiring(wiring: dict) -> str:
    """The picture that wiring_picture.py draws."""
    data, _, _ = facts.picture()
    return f'<figure><img src="data:image/webp;base64,{base64.b64encode(data).decode()}" width="{wiring["width"]}" height="{wiring["height"]}" alt="{escape(wiring["alt"])}"></figure>'


def label_row(one: dict) -> str:
    return f'<tr><td class="no">{one["number"]}</td><td class="cable">{escape(one["cable"])}</td><td>{escape(one["ends"][0])}</td><td>{escape(one["ends"][1])}</td></tr>'


# ---------------------------------------------------------------- the page


def page(robot: Robot | None = None) -> str:
    said = facts.facts(robot)
    sums, checks, labels = said["sums"], said["checks"]["list"], said["labels"]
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
<p class="now">{escape(said["state"])}</p>
{"".join(f'<p class="lede">{rich(one)}</p>' for one in said["notes"])}
</div>
<dl class="figs">
<div><dt>Everything for one robot</dt><dd>{about(sums["robot"])}</dd></div>
<div><dt>Tools</dt><dd>{about(sums["tools"])}</dd></div>
<div><dt>Shipping from {sums["shops"]} shops</dt><dd>{about(sums["ships"])}</dd><dd class="note">{said["sums_notes"]["ships"]}</dd></div>
<div class="all"><dt>In all</dt><dd>{about(sums["all"])}</dd><dd class="note">{said["sums_notes"]["all"]}</dd></div>
</dl>
</div></header>

<main>
<section class="band" id="buy"><div class="wrap">
<h2>What to buy</h2>
<p class="sub">{said["prices"]}</p>
<div class="bar" data-script hidden>
<div class="btns"><button class="btn" data-by="group" aria-pressed="true">By purpose</button><button class="btn" data-by="shop" aria-pressed="false">By shop</button></div>
<div class="btns"><button class="btn" id="hide" aria-pressed="false">Hide bought</button><button class="btn" id="copy">Copy what's left</button></div>
</div>
<p class="left" id="left" data-script hidden></p>
<p id="said" role="status"></p>
<table class="list">
<thead><tr><th></th><th>What</th><th>How many</th><th class="n">Price</th><th>Shop</th></tr></thead>
<tbody>
{the_list(said)}
</tbody>
</table>
</div></section>

<section class="band zone" id="shops"><div class="wrap shops">
<h2>The shops</h2>
<p class="sub">{rich(said["shops_note"])}</p>
<table>
<thead><tr><th>Shop</th><th class="n">You spend</th><th class="n">Shipping</th></tr></thead>
<tbody>
{chr(10).join(map(shop_row, said["shops"]))}
</tbody>
</table>
</div></section>

<section class="band" id="safety"><div class="wrap">
<h2>The battery, before it comes near him</h2>
<div class="cards">
{chr(10).join(f'<div class="danger"><h3>{escape(one["title"])}</h3><p>{rich(one["text"])}</p></div>' for one in said["safety"])}
</div>
</div></section>

<section class="band zone" id="checks"><div class="wrap">
<h2>{NUMBERS[len(checks)]} checks</h2>
<p class="sub">{rich(said["checks"]["note"])}</p>
<ol class="build">
{chr(10).join(check(number, one) for number, one in enumerate(checks, 1))}
</ol>
</div></section>

<section class="band" id="wiring"><div class="wrap">
<h2>The wiring</h2>
<p class="sub">{rich(said["wiring"]["note"])}</p>
{the_wiring(said["wiring"])}
<p class="small">{link(said["wiring"]["full"], "The picture in full size")}</p>
</div></section>

<section class="band zone" id="labels"><div class="wrap">
<h2>Label both ends of every cable</h2>
<p class="sub">{rich(labels["note"])}</p>
<table class="labels">
<thead><tr><th></th><th>Cable</th><th>One end</th><th>Other end</th></tr></thead>
<tbody>
{chr(10).join(map(label_row, labels["list"]))}
</tbody>
</table>
{f'<p class="small">{escape(labels["missing"])}</p>' if labels["missing"] else ""}
</div></section>

<section class="band" id="build"><div class="wrap">
<h2>How he goes together</h2>
<p class="sub">{rich(said["steps"]["note"])}</p>
{the_steps(said["steps"]["list"])}
</div></section>

<section class="band zone" id="open"><div class="wrap">
<h2>Not known yet</h2>
<ul class="plain">
{chr(10).join(f"<li><b>{escape(one['ask'])}</b> {escape(one['why'])}</li>" for one in said["questions"])}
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
