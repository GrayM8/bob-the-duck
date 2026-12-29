# See Bob in 3D

A web page with the whole robot, every part its own piece. Turn it around, pick any part to see what it is, pull it apart, cut it open, move the joints, follow a wire, measure, look at parts that run into each other, and step through how it goes together.

    cd hardware/viewer
    npm ci
    npm start            # builds it and serves it at http://localhost:8020

It shows `robot.json` and `robot.glb` from `hardware/model/_out`, so run `hardware/model/export.py` first. For files from somewhere else: `node build.mjs <folder>`, then `node serve.mjs`. What the two files hold is in [hardware/model/README.md](../model/README.md).

The finished page is the folder `_out`: plain files that work from any web server, or by opening `index.html` in the folder. It asks nothing from any other site. `robot.js` holds the same data again for opening it from a folder, and a web server doesn't need it.

`?` on the page lists the keys.

## The stripes
A striped part is a guess. Thin stripes mean an estimate, wide ones a stand-in that isn't the real shape. The button above the part list shows only those.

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
| `panels.ts`, `words.ts` | The part list, the card, the trays, and their words |

`npm test` checks the math and the words. `npm run look` opens the page in Chrome with a small made-up robot, tries every tool with mouse, finger and keyboard, and saves pictures in `test/_out`. `npm run look-real` opens it with the real one.
