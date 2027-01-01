# The build sheet

**[Bob's page](../viewer/) shows all of this now, beside the 3D model.** `facts.py` tells it what to show. The older page that is made here, with `build_page.py`, goes away soon.

What to buy, what to check and how Bob goes together, on one page. Nobody keeps it up to date by hand: counts, plastic, wire lengths, build steps and versions come from the [3D model](../model/), prices from `parts.toml`, and the checks from [docs/results.json](../../docs/results.md#to-do-on-the-real-parts). So the finished page isn't in the repo. Make it like this:

```
cd hardware/model
uv run ../build-page/build_page.py        # writes hardware/build-page/_out/index.html
```

| File | What it does |
|---|---|
| `parts.toml` | What to buy: where, for how much, and on which day somebody looked. Also the shops |
| `shopping.py` | Works out how many of each, the cheapest packs, shipping and the sums. On its own it prints them as text |
| `prices.py` | `python prices.py` looks at the shops' pages again and says what has changed, `--write` puts that into `parts.toml`. Some shops don't let programs read their prices. Those keep their old day |
| `facts.py` | Everything that Bob's page says about it, as data. `export.py` of the 3D model runs it |
| `build_page.py`, `page.css`, `page.js` | The older page |
| `sheet.py` | The same list as a table for a spreadsheet, with the power board's parts one by one. Each release has it as `shopping-list.csv` |
| `labels.py`, `cable_labels.pdf` | A label for both ends of every cable, to print at actual size. A test fails when the sheet is out of date |
| `check.py` | `uv run check.py` tries the finished page on small and big screens and takes pictures. Run it after changing how the page looks |
| `fonts.py`, `fonts.css` | The page's two fonts, cut down to the letters it uses. `check.py` says when one is missing |

**A new part in the 3D model** shows up on the page by itself, under "Not on the list yet", until it has a row in `parts.toml`. So does a new cable in [connections.py](../model/connections.py), and a test fails when a cable on the list belongs to no connection any more. Nothing gets bought at Amazon, and a part comes from a shop we use already if it can: each shop ships its own parcel.
