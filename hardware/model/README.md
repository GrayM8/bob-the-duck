# The robot's one 3D model

Every part of the robot in its real shape and place: printed parts, boards, servos, wires, screws. The viewer, the simulation's weights, the clash checks, the CAD file and the print files all come from here, so no number lives in two places.

| File | What it holds |
|---|---|
| `core.py` | What a part, a place, a wire and a step are |
| `parts/` | One function per bought part, in its own frame, with its plugs and screw holes. `head_shell.py` holds where the parts in the head sit |
| `robot.py` | Which part goes where, the wires, and the steps to build it |
| `connections.py` | Every connection in the robot, from what to what, and the colors of the wires. A new cable starts here: a test fails if a connection has no wire in the model and gives no reason |
| `wiring.py` | The power wiring: what joins what and why, and where its loose parts sit. `robot.py` adds it to the robot |
| [`cables.md`](cables.md) | The list to cut and crimp from: every cable with its length, wire and plugs. `uv run wiring.py` writes it, and a test fails when it is out of date |
| `wiring.png` | The whole robot's wiring on one page. `wiring_picture.py` draws it, stops if a connection is missing, and a test fails when the picture is out of date |
| `screws.py` | Every screw in the frame, and how deep it sits. [How to get by with fewer kinds](FEWER_SCREWS.md), not done yet |
| [`bending_wire.md`](bending_wire.md) | Which wire the shops have for the cables that bend at every step, with prices and how far to trust them |
| `volumes.py` | Writes the volume of every printed frame part of the trunk into `parts/trunk.py`. Run it when one of their shapes has changed |
| `simulation.py` | The weights, sizes, places and printed shapes the simulation needs. `--write` puts them into `training/our_robot.toml` and `training/printed/` |
| `made_of.py` | What he is made of: the weight of every section, plastic and part, and every kind of screw with how many there are |
| `joints.py` | The joints: where they turn and how far, from `training/sim.py` |
| `shapes.py` | Turns shapes into triangles and remembers them, so only the first run is slow |
| `export.py` | Writes `robot.json`, `robot.glb`, `stress.json` and `sheet.json` for the viewer, and a STEP file for any CAD program |
| `design_rules.py` | The holes, gaps and walls every printed part uses, where each number comes from, and ready-made shapes for them |
| `fit_test.py` | One small print for each of the two hard plastics that shows which of those fit on your printer. [How to read it](FIT_TEST.md) |
| [`PRINTING.md`](PRINTING.md) | How every printed part goes onto the printer, in one table. `uv run printing.py` writes it, and with `--files` also a STEP file for each part, turned the right way up. A test fails when it is out of date |
| `thin_walls.py` | Walls and edges too thin to print: `uv run thin_walls.py nod_cheek`, or a STEP file with `--up 0,0,1` |
| `overhangs.py` | What hangs in the air while a part is printed, and which way up is best: `uv run overhangs.py head_tray --ways` |
| `layers.py` | What these three use: a part cut into layers as a slicer does it |
| `slicing.py` | Slices every part with a real slicer, [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer/releases), and looks for walls it leaves out and pieces that start in the air. The covers weigh in the model what it counts, so slice a cover that has changed. `--get` gets the program first. Our settings for each plastic are in `slicer/`, ready to import |
| `check.py` | Finds parts that overlap, are too close, or can't be reached |
| `close_parts.py` | Which parts may be closer than 1 mm, how close, and why. `check.py` reads it |
| `loads.py` | What pushes and bends every joint and shell part, as data. [What it means, wall sizes and which plastic](LOADS.md) |
| `frame_parts.py`, `strength.py` | What holds each frame part, and a check whether a new shape is strong enough |
| `print_ways.py` | Which way up makes a part strongest: `uv run print_ways.py left_hip_bracket`, after it is solved |
| `quick_strength.py` | Which of several shapes of a part is stronger? Under a minute to two each: `uv run quick_strength.py left_hip_bracket thicker.step rounder.step`, after one shape is solved in full |
| `stress_pictures.py` | Where is a part weakest, and which screw does it? Close-ups from outside and cut open: `uv run stress_pictures.py left_hip_bracket`, after it is solved. `judge_frame.py` draws them by itself |
| `stress_map.py`, `stress/` | How much of its strength every spot of a frame part uses, for the viewer. `judge_frame.py` writes these files by itself: commit them with the verdict |
| `plain_shapes.py` | How much a plain panel, a ribbed one or a bent corner holds, to choose sizes before drawing a part |
| `aluminum.py` | The hip bracket and the inner shin plate in aluminum, checked like the printed ones. We chose against both |
| `how_stiff.py` | How much a frame part gives when it is pushed and twisted where a servo is screwed to it |
| `judge_frame.py` | Is every frame part strong enough for the robot as it is now? One command |
| `worst_falls.py` | Which falls are the hardest for a part, and does it also hold them to the other side? `uv run worst_falls.py trunk_top_back`, after it is solved |
| `fetch_falls.py` | Where are the falls that every frame part is judged on? Gets them from the release falls-3 |
| `battery_bar.py` | Does the bar behind the battery hold when a fall throws the battery against it? |
| `head_falls.py`, `head_parts.py` | How often a fall cracks the head, and which cover goes first. With `--map` also where its plastic is never used, so where it could be lighter |
| `cover_shapes.py` | Writes the body's covers as STEP files, one by one and as a front and a back half, for `cover_strength.py` and `cover_break.py` |
| `cover_strength.py` | Do the mounts of the body's covers hold when he is lifted by them and when he falls? With `--hits` also how soft they are where the floor hits them, and where that push goes, and with `--round X Y Z` how much is to spare round one place |
| `cover_break.py` | How hard can the floor push on the covers of his back until they have broken through, and which part of the frame gets how much of it on the way? It starts where `cover_strength.py --hits` ends |
| `held.py` | Does something real hold every part: a screw, glue, a snap, or its neighbors on all sides? |
| `wire_check.py` | Finds wires that go through a part, in many poses. The wires that still do are listed in `test_wire_check.py`, and that list may only get shorter |
| `hip_cables.py` | Finds the ways of the cables through the hips again, after a change to the body cover, the hip blocks, the hip bracket or the thigh. With `--worst` it says how long they last if one is cut 3 mm too short or too long |
| `wire_life.py` | How many hours of walking, or looks to the side, until the copper in each cable breaks. `test_wire_life.py` fails when one stays under the goal. `steps.npz` holds how the joints move: `uv run record_joints.py` in `training/` writes it, after every new walk |
| `neck_cables.py` | The same for the wires through the neck and into the head, after a change to the neck, the front deck or the head's floor |
| `head_wires.py`, `head_cables.py` | Every wire that begins and ends in the head, and the ways that `uv run head_cables.py` finds for them. Run it again after a change to the head |
| `head_board.png`, `pin_guard.png` | How to solder the head's two little boards. `board_drawings.py` draws them from `parts/head_board.py` and `parts/pin_guard.py`, and a test checks both circuits |
| `bundle.py` | Where each wire lies in the flat bundle that goes up the neck, and its way in the tray that lets the head turn |
| `board_cables.py` | Finds the ways of the wires that lie still inside the body, one round the other, after a change to the power board, the covers or the frame |
| `build_order.py` | Do the building steps work in their order? Takes each one apart again: ways out, keys, plugs. `uv run build_order.py "Head deck"` for one step. `test_build_order.py` runs it on every change |
| `one_body.py`, `lead_wire.py`, `side_by_side.py` | What these use: how a wire finds its way, what shape a loose or flat one takes, and how several share a tight place while a joint turns |
| `cable_tries.py` | Tries several guides for one of those wires side by side, and tells which ones come close to each other. For when the way finder alone finds no good way |
| `tape.py` | The way of a ribbon that is bent and folded by hand, such as the color camera's: only straight bits, bends and square folds |
| `cut.py` | Draws a true-to-scale cut through the robot, or around one part, with overlaps in pink |
| `picture.py` | A picture of any parts and wires from any side, with others left out or half clear. For showing how something sits behind a cover |
| `find_room.py` | Finds the roomiest place for a part or a box of any size, with the parts you name taken out. `--plugs` also keeps the room free that plugs, cables and lenses need |
| `closest.py` | How close two parts come to each other over all angles of the joints between them: `uv run closest.py left_hip_bracket trunk_bottom` |
| `air_round.py` | How much air there is round one spot of a part, to everything that ever comes by, plugs and wires too, with slices in colors. Look there before you make a part thicker: `uv run air_round.py left_hip_bracket -- -48 50 2` |
| `seen_screws.py` | Which screws can be seen from outside in some pose, how much of each and how often, so that those get the right color: `uv run seen_screws.py "screw_m3x6_*"` |
| `swept_room.py` | Maps the room inside the body that legs and neck never reach, for designing new frame parts |
| `new_legs.py` | Our own lower legs and feet: which part goes where, their screws and the way of the ankles' wires |
| `feet_apart.py` | How close the two feet come to each other while he walks, is driven about and gets up in simulation |
| `leg_room.py` | Sweeps the leg past the body with every hip, knee and ankle angle combined, some 100,000 poses, and names everything closer than 3 mm |
| `pull_out.py` | Slides every part out the way `robot.py` says it comes off, and tells what stops it. Ends with an error if a part is stuck |
| `soft_stops.py` | How far the soft pads in hip and knee give way under the servo's push, and when solid parts meet behind them |

`uv run export.py` writes everything into `_out/`. The first run takes about a minute, later ones a few seconds.

The head is drawn in [`../body/design/new_head.py`](../body/README.md), around the parts that `parts/head_shell.py` places. The first run after a change there takes half a minute longer.

`uv run export.py --step` also writes `robot.step`, with every part named and colored, for FreeCAD, Fusion and others.

`uv run check.py` looks for parts that don't fit, prints them worst first and adds them to `robot.json`. It takes about a minute. It moves every joint through its whole range, tries every plug, tries a screwdriver on every screw when its building step comes, and measures how sharply wires bend. If two parts overlap, it ends with an error, and GitHub doesn't let the change into main. Parts that are meant to touch are listed in `robot.py`, and so are the questions only a real part can answer.

## Rules for parts
- **Say where the shape comes from:** `maker file`, `maker drawing`, `measured`, `estimated` or `placeholder`. Never pass off a guess as fact. The viewer stripes estimates and placeholders.
- **Pick the best part first, then make room for it.** Never turn a part down because of the space the design keeps for it.
- **Model what matters for fit and for looking at:** the board, plugs, big chips, buttons, screw holes and anything tall. Give plugs and lenses the room they need (`rooms`).
- Put a part's origin at a point its drawing gives, usually the middle of the board's face or the shaft.

## What the viewer reads
`stress.json` holds the maps from `stress/` with the parts they belong to, and says which of them are out of date: see `for_viewer()` in `stress_map.py`. The viewer only loads it when somebody opens its Stress tool.

`robot.glb` has one node per item, named by its id, in the robot frame in millimeters with the robot at rest. The node's own place, turn and scale count: its points are stored as whole numbers to keep the file small (`KHR_mesh_quantization`, which three.js reads by itself). Items of the same part share one mesh, and each visible piece of a part has its own material. In `robot.json`, `box`, `pull` and `ports` are in the robot frame at rest too:

```jsonc
{
  "units": "mm",
  "bodies": [{"id": "head", "parent": "neck_yaw", "joint": {"name": "head_roll", "at": [0, 0, 0], "axis": [1, 0, 0], "min": -30, "max": 30, "stand": 0}}],  // joint is null for the trunk
  "parts": [{
    "id": "left_eye", "name": "Eye screen", "area": "head", "body": "head", "layer": "electronics", "kind": "bought",
    "purpose": "...", "material": "", "version": "Head v4.1", "maker": "...", "grams": 8,
    "shape": {"truth": "maker file", "link": "...", "tolerance": 0.2, "note": "..."},
    "box": [[0, 0, 0], [1, 1, 1]], "pull": [1, 0, 0], "order": 3, "held_by": ["..."], "decided": true,
    "ports": [{"name": "power", "at": [0, 0, 0], "out": [1, 0, 0], "plug": "SH1.0 12-pin", "pins": ["GND", "5 V"]}]
  }],
  "wires": [{"id": "...", "name": "...", "from": "left_eye.power", "to": "regulator.out", "path": [["head", 0, 0, 0]], "d": 1.5, "flat": null, "color": "#222222", "carries": "5 V", "gauge": "22 AWG", "length": 140, "decided": true}],
  "clashes": [{"a": "camera", "b": "head_roll_servo", "gap": -1.2, "at": [0, 0, 0], "ok": false, "note": "", "pose": {"head_roll": 30}}],  // worst first; below 0 they overlap; "pose" is left out if they clash at rest
  "questions": [{"ask": "...", "why": "...", "part": "free_horn", "pairs": [["left_foot_shell", "left_ankle_free_horn", 0.7, "..."]]}]  // what only a real part can tell, and the pairs that depend on it, with their gap as drawn and a note
}
```
**`sheet.json` is the build sheet:** what to buy and from whom, the checks, the labels, the wiring picture and how he goes together. [`facts.py`](../build-page/facts.py) writes it. Texts in it may hold `[words](link)` and `**bold**`, nothing else, and links to `#labels`, `#shops` and so on stay on the page. `wiring.webp` is its picture.

```jsonc
{
  "state": "Bob v0.2.0 with later changes",
  "notes": ["..."],  // the lines at the top. What shouldn't be printed yet is one of them
  "sums": {"robot": 1284.96, "tools": 179.54, "ships": 118.99, "shops": 20, "all": 1583.49, "guessed": 12, "optional": 55.04},
  "sums_notes": {"ships": "...", "all": "..."}, "prices": "Prices in US dollars, read ...",
  "rows": [{
    "id": "m3-x-8-round-head-screw", "group": "Screws and small metal parts", "name": "...", "why": "...", "note": "...",
    "flag": "No price yet", "optional": false,  // flag: what to know before buying it
    "many": "84", "buy": "2 packs of 50", "cost": 16.8, "each": 8.4,  // buy is "" and each null where they'd only repeat something
    "how": "page",  // where the price is from: "page", "search", "ours" (our older note), "guess", "list" (it has a list of its own), or ""
    "shop": "...", "shops": [], "code": "BH3008", "link": "...", "read": "2026-12-30",
    "also": {"shop": "...", "link": "...", "price": 1.5},  // a second shop, or null
    "copy": "2 x 50 x M3 x 8 round-head screw",  // the row for somebody's own list
    "parts": ["left_hip_bracket_screw_1"], "wires": [], "with": []  // ids from robot.json: what it pays for, what it's for, what comes with it
  }],
  "groups": [{"name": "Servos", "cost": 226.03}],
  "shops": [{"name": "...", "spent": 203.86, "unknown": false, "ships": 7, "words": "$7.00", "guess": true, "notes": ["..."]}],  // unknown: something from there has no price yet
  "shops_note": "...",
  "safety": [{"title": "...", "text": "..."}],
  "checks": {"note": "...", "list": [{"name": "...", "how": "...", "goal": "...", "link": "..."}]},
  "wiring": {"note": "...", "alt": "...", "width": 2400, "height": 1600, "full": "..."},
  "labels": {"note": "...", "missing": "", "list": [{"number": 1, "cable": "...", "ends": ["J4, left knee", "Left knee servo, rear socket"], "wire": "left_knee_cable", "cut": 460, "own": null}]},  // mm: to cut it to, or how long a ready-made one is
  "steps": {"note": "...", "list": [{"id": "...", "title": "...", "bench": "Each leg, on the bench", "start": "...", "more": "...", "tool": "2 mm hex key", "alone": "", "versions": "Legs v3.1", "parts": ["..."], "adds": ["..."]}]},  // left and right told once
  "questions": [{"ask": "...", "why": "..."}]  // what only a real part can tell
}
```

Joint angles are in degrees. `stand` is a joint's angle when Bob stands (`STAND` in `training/sim.py`); the viewer opens in that pose, or straight-legged where it is missing. `"sample": true` at the top marks made-up data, and the viewer then says so in a banner. Every wire point names the body it moves with. A clash's `at` is where to look, with the joints turned as in its `pose`. `ok` clashes are meant to be, such as a screw in its thread.
