# The trunk frame

Our own frame for the robot's body. Six printed parts hold the hip servos, the neck servo, the battery and the power board, and carry the legs. The numbers they were designed from are in [FRAME.md](../design/FRAME.md).

The `.obj` files in this folder are something else: the community parts that the robot has today. The new parts replace four of them once the owner has said yes. Until then they are in the 3D model behind a switch: `uv run export.py --frame new` in [`hardware/model/`](../../model/).

| Part | File | What it does | Print it in | Weight |
|---|---|---|---|---|
| Hip carrier, `trunk_bottom` | `trunk_bottom.py` | Holds the two bearings the legs hang from | Carbon fiber nylon (PA612-CF) | 46 g |
| Front deck, `trunk_top_front` | `trunk_top_front.py` | Holds both hip turn servos and the neck servo | ASA | 70 g |
| Neck plate, `neck_plate` | `trunk_top_front.py` | Closes the neck servo's pocket and ties its two posts together | ASA | 6 g |
| Back cage, `trunk_top_back` | `trunk_top_back.py` | Carries the battery cradle, the motion sensor and the power board, and shields the board from below | **ASA only** | 38 g |
| Battery cradle, `battery_cradle` | `battery_cradle.py` | Battery, charging jack and power switch | ASA | 51 g |
| Battery bar, `battery_bar` | `battery_cradle.py` | A fork behind the battery that keeps it in | ASA | 7 g |

**Never print the back cage in a carbon plastic.** Carbon fiber conducts, and the power board sits on it.

## Commands

    uv run ../frame/trunk_bottom.py     # in hardware/model: draws a part into _out/ here, as STEP, which slicers open directly
    uv run pictures.py                  # the frame put together and taken apart, as pictures in _out/
    uv run check_cradle.py              # battery, wires, jack, switch and power board fit
    uv run check_frame.py trunk_bottom=../frame/_out/trunk_bottom.step@+z     # in hardware/body/design

`check_frame.py` takes the direction that points up on the printer after the `@`: `+z` for the hip carrier, `+x` for the front deck and the back cage.

## Printing

0.4 mm nozzle, 0.2 mm layers, closed and warm printer, **5 walls**. No supports anywhere. With 5 walls every wall up to 4.5 mm is solid. The strength was worked out that way, so don't use fewer.

| Part | Stands on | Watch out for |
|---|---|---|
| Hip carrier | Its foot, with the bearing rings down | Dry the nylon first. Use a brim |
| Front deck | Its back face, 77 mm tall | Use a brim: it is tall on narrow walls |
| Neck plate | Its front face | |
| Back cage | Its back end, 67 mm tall | Use a brim |
| Battery cradle | Its back plate, 94 mm tall | Use a brim |
| Battery bar | Its back face | |

Print one bearing seat of the hip carrier first (the lowest 12 mm). The bearing has to go in by thumb. If it doesn't, change the hole compensation of the printer, not the part.

## Screws

| Screw | How many | Where |
|---|---|---|
| M3 x 16, socket head | 8 | Hip carrier 4, battery cradle 4 |
| M3 x 10, socket head | 7 | Cage to deck 2, power board 4, battery bar 1 |
| 2 x 6 self-tapping, from the servos' boxes | 20 | Each hip turn servo 6, neck servo 2, neck plate 6 |
| M2.5 x 6, socket head | 4 | Motion sensor |

The M3 screws go into 15 brass inserts (M3 x 5.7): 4 in the front deck, 6 in the back cage, 5 in the battery cradle. All are pressed in from an outside face.

No hip servo has two kinds of screws, on purpose. The two holes at the front of its upper side stay empty: the servo's raised cover slides past there, so those holes could never be whole.

## Putting it together

The full list of steps comes with the 3D model. In short:

1. Inserts in. Cage onto the deck from behind, two screws.
2. Hip turn servos in from the front, with only the toothed horn on. Six screws each. The second, free horn stays in the box.
3. Neck servo in from above, one screw from each side, then the neck plate with six.
4. Hip blocks onto the horns from below, bearings into the carrier, carrier up from below, four screws.
5. Motion sensor, battery cradle, power board.

To change something later:

- **A hip turn servo:** take the hip block off its horn, undo six screws, and it slides out forward.
- **The neck servo:** take the neck off its horns, then the neck plate and two screws. It comes out upward, and the hips stay on.
- **The battery:** one screw, pull the bar out to the robot's left, slide the battery out backward.
- **A bearing:** push it up from below with a finger. It isn't pressed or glued in. Nothing can creep loose, and with the leg on, the hip block above keeps it in. If one ever gets loose, wrap it with one turn of thin polyimide tape.
