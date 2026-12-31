# See Bob in 3D

A web page with the whole robot, every part its own piece. Turn it around, pick any part to see what it is, pull it apart, cut it open, move the joints, follow a wire, measure, look at parts that run into each other, and see how loaded every spot of the frame is, and step through how it goes together.

    cd hardware/viewer
    npm ci
    npm start            # builds it and serves it at http://localhost:8020

It shows `robot.json` and `robot.glb` from `hardware/model/_out`, so run `hardware/model/export.py` first. For files from somewhere else: `node build.mjs <folder>`, then `node serve.mjs`. What the two files hold is in [hardware/model/README.md](../model/README.md).

The finished page is the folder `_out`: plain files that work from any web server, or by opening `index.html` in the folder. It asks nothing from any other site. `robot.js` holds the same data again for opening it from a folder, and a web server doesn't need it.

`?` on the page lists the keys.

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
| `load.ts` | Gets the two files and makes one mesh per part |
| `robot.ts` | Puts every part and wire where it belongs, and moves it there smoothly |
| `pose.ts`, `apart.ts` | Joint angles, and how far each part moves when the robot comes apart |
| `look.ts`, `stage.ts` | Light, shadows, stripes, outlines |
| `cut.ts` | Fills the cut faces |
| `touch.ts` | What is under the pointer, gaps, and overlaps |
| `viewer.ts`, `state.ts`, `view.ts` | The open tool, undo, and the camera |
| `stress.ts` | How loaded each spot of the frame is, and its colors |
| `panels.ts`, `words.ts` | The part list, the card, the trays, and their words |

`npm test` checks the math and the words. `npm run look` opens the page in Chrome with a small made-up robot, tries every tool with mouse, finger and keyboard, and saves pictures in `test/_out`. `npm run look-real` opens it with the real one.
