# Bob's page

Everything about building him, in one web page with four tabs:
- **3D:** the whole robot, every part its own piece. Turn it around, pick any part to see what it is, what it costs and when it goes in. Pull it apart, cut it open, move the joints, follow a wire, measure, look at parts that run into each other, see how loaded every spot of the frame is, and step through how it goes together.
- **Shopping:** what to buy, where and for how much, to tick off. By purpose or by shop.
- **Build:** the battery first, then the checks and every step.
- **Wiring:** the picture, and a label for both ends of every cable.

"Show in 3D" lights up what a line or a step is about, and each part in 3D leads back to its line and its step.

    cd hardware/viewer
    npm ci
    npm start            # asks the 3D model for everything, builds the page and serves it at http://localhost:8020

`npm run build` does the same without serving it. Both need [uv](https://docs.astral.sh/uv/) for [export.py](../model/export.py), which writes `robot.json`, `robot.glb`, `stress.json`, `sheet.json` and `wiring.webp`. What they hold is in [hardware/model/README.md](../model/README.md). For files that are there already: `node build.mjs <folder>`, then `node serve.mjs`.

The finished page is the folder `_out`: plain files that work from any web server, or by opening `index.html` in the folder. It asks nothing from any other site. `robot.js` holds `robot.json` and `robot.glb`, zipped: a page in a folder may run a script but not fetch a file, and some hosts don't hand out `.glb` files.

- **Fast:** list, steps and wiring are there at once. The 3D part, `app.js` and the robot's 6 MB, only loads when somebody opens 3D.
- **Links:** `#3d`, `#shopping`, `#build` and `#wiring` open a tab, `#buy-...`, `#step-...` and `#part-...` one thing on it. Only letters, digits and hyphens, because the host lets nothing else through.
- **Ticks:** they stay in the browser. On claude.ai they're also kept with the page, for each person alone, so that phone and computer show the same. `ticks.ts` says how.
- **On paper:** printing takes the open tab, with every step unfolded.

`?` on the 3D tab lists the keys.

## The stripes
A striped part is a guess. Thin stripes mean an estimate, wide ones a stand-in that isn't the real shape. The button above the part list shows only those.

## Stress
The Stress button colors the frame by how much of its strength each spot uses, from dark blue for nothing to dark red where it cracks, by our careful numbers. It shows the hardest moment of each spot, or only walking, getting up, falling or a blocked servo. Tap a part, and a ring marks its weakest spot. The arrows at Weakest go through the parts from the weakest on, and all else is gone until you zoom out or close the card. The slider takes him apart, because many of these parts are hidden inside.

- **Striped here means old:** the part has changed since it was calculated, or he pulls on it differently by now. Gray parts have no map yet, which doesn't mean that they are strong enough.
- **Where the numbers come from:** [`judge_frame.py`](../model/judge_frame.py) writes a map of each part when it judges it, and `export.py` puts them all into `stress.json`. The page only loads that when somebody opens the tool.
- **What to know:** the maps are made of boxes of 1.5 mm, and each shows the highest value in it and right beside it. So a red spot looks up to 1.5 mm bigger than it is, but none gets lost.

## Where things are
| File in `src/` | What it does |
|---|---|
| `page.ts`, `links.ts` | The tabs, the links inside the page, and when the 3D part gets loaded |
| `sheet.ts`, `shopping.ts` | Shopping, Build and Wiring: how they look, and what the list adds up to |
| `ticks.ts` | What is bought already |
| `app.ts` | Starts the 3D tab |
| `load.ts` | Gets the two files and makes one mesh per part |
| `robot.ts` | Puts every part and wire where it belongs, and moves it there smoothly |
| `pose.ts`, `apart.ts` | Joint angles, and how far each part moves when the robot comes apart |
| `look.ts`, `stage.ts` | Light, shadows, stripes, outlines |
| `cut.ts` | Fills the cut faces |
| `touch.ts` | What is under the pointer, gaps, and overlaps |
| `viewer.ts`, `state.ts`, `view.ts` | The open tool, undo, and the camera |
| `stress.ts` | How loaded each spot of the frame is, and its colors |
| `panels.ts`, `words.ts` | The part list, the card, the trays, and their words |

`npm test` checks the math and the words. `npm run look` opens the page in Chrome with a small made-up robot, tries every tool with mouse, finger and keyboard, and saves pictures in `test/_out`. `npm run look-real` opens it with the real one, and `node test/complete.mjs` looks for every row, step, warning and link on the finished page. `npm run build && node test/private.mjs` looks for anything in it that is nobody's business, because everybody can open it. With `CI=1` in front they leave the graphics card alone.
