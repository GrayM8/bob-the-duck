# The robot's one 3D model

Every part of the robot in its real shape and place: printed parts, boards, servos, wires, screws. The viewer, the simulation's weights, the clash checks, the CAD file and the print files all come from here, so no number lives in two places.

| File | What it holds |
|---|---|
| `core.py` | What a part, a place, a wire and a step are |
| `parts/` | One function per bought part, in its own frame, with its plugs and screw holes |
| `robot.py` | Which part goes where, the wires, and the steps to build it |
| `export.py` | Writes `robot.json` and `robot.glb` for the viewer, and a STEP file for any CAD program |
| `check.py` | Finds parts that overlap, are too close, or can't be reached |

## Rules for parts
- **Say where the shape comes from:** `maker file`, `maker drawing`, `measured`, `estimated` or `placeholder`. Never pass off a guess as fact. The viewer stripes estimates and placeholders.
- **Pick the best part first, then make room for it.** Never turn a part down because of the space the design keeps for it.
- **Model what matters for fit and for looking at:** the board, plugs, big chips, buttons, screw holes and anything tall. Give plugs and lenses the room they need (`rooms`).
- Put a part's origin at a point its drawing gives, usually the middle of the board's face or the shaft.

## What the viewer reads
`robot.glb` has one node per item, named by its id, in the robot frame in millimeters with the robot at rest. `robot.json`:

```jsonc
{
  "units": "mm",
  "bodies": [{"id": "head", "parent": "neck_yaw", "joint": {"name": "head_roll", "at": [0, 0, 0], "axis": [1, 0, 0], "min": -30, "max": 30}}],  // joint is null for the trunk
  "parts": [{
    "id": "left_eye", "name": "Eye screen", "area": "head", "body": "head", "layer": "electronics", "kind": "bought",
    "purpose": "...", "material": "", "maker": "...", "grams": 8, "price": 18.99, "link": "...",
    "shape": {"truth": "maker file", "link": "...", "tolerance": 0.2, "note": "..."},
    "box": [[0, 0, 0], [1, 1, 1]], "pull": [1, 0, 0], "order": 3, "held_by": ["..."], "decided": true,
    "ports": [{"name": "power", "at": [0, 0, 0], "out": [1, 0, 0], "plug": "SH1.0 12-pin", "pins": ["GND", "5 V"]}]
  }],
  "wires": [{"id": "...", "name": "...", "from": "left_eye.power", "to": "regulator.out", "path": [["head", 0, 0, 0]], "d": 1.5, "flat": null, "color": "#222222", "carries": "5 V", "gauge": "22 AWG", "length": 140, "price": null, "link": ""}],
  "clashes": [{"a": "camera", "b": "head_roll_servo", "gap": -1.2, "at": [0, 0, 0], "ok": false, "note": ""}],  // below 0 they overlap
  "steps": [{"title": "...", "text": "...", "tool": "...", "adds": ["..."]}]
}
```
Joint angles are in degrees. Every wire point names the body it moves with.
