# The trunk frame and the neck

Our own frame for the robot's body, and the links between the servos in his neck. The body's frame holds the hip servos, the neck servo, the battery and the power board, and carries the legs. The neck's links hold the head. The numbers they were designed from are in [FRAME.md](../design/FRAME.md).

| Part | File | What it does | Print it in | Weight |
|---|---|---|---|---|
| Hip carrier, `trunk_bottom` | `trunk_bottom.py` | Holds the two bearings the legs hang from | Carbon nylon | 46 g |
| Front deck, `trunk_top_front` | `trunk_top_front.py` | Holds both hip turn servos and the neck servo | Carbon nylon | 67 g |
| Neck plate, `neck_plate` | `trunk_top_front.py` | Closes the neck servo's pocket and ties its two posts together | Carbon nylon | 6 g |
| Servo board's holder, `adapter_holder` | `adapter_holder.py` | Carries the servo board upright in front of the neck plate | **ASA only** | 3 g |
| Back cage, `trunk_top_back` | `trunk_top_back.py` | Carries the battery cradle, the motion sensor and the power board, and shields the board from below | **ASA only** | 49 g |
| Battery cradle, `battery_cradle` | `battery_cradle.py` | Battery, charging jack and power button | **ASA only** | 52 g |
| Power button, `button_key`, `button_housing` and `light_bar` | `power_button.py` | The key, what guides it, and the bead in the slit of light | ASA, the bead in clear PETG | 5 g |
| Battery bar, `battery_bar` | `battery_cradle.py` | A fork behind the battery that keeps it in | Carbon nylon | 7 g |
| Nod and turn link, `neck_head_link` | `neck_links.py` | A post that carries the whole head, on a box round the nod servo | Carbon nylon | 37 g |
| Nod cheek, `nod_cheek` | `neck_links.py` | Its right side. Comes off for the nod servo | Carbon nylon | 4 g |
| Turn and tilt link, `head_neck_link` | `neck_links.py` | Holds the turn servo in front and the tilt servo's horn | Carbon nylon | 16 g |
| Head yoke, `head_yoke` | `neck_links.py` | A ring round the post to the bearing at the back of the head | Carbon nylon | 20 g |
| Wire tray, `wire_tray` | `neck_links.py` | The head's wires lie in it in a flat loop | **ASA only** | 7 g |

Carbon nylon is PA612-CF. **Never print the back cage, the cradle, the servo board's holder or the wire tray in it.** Carbon fiber conducts: the first three carry circuit boards, and the head's wires lie in the fourth. The battery's two wires pass through the bar: pull a braided sleeve over them there, so nothing can rub through. The carbon parts stay at least 5 mm from the power board and 3 mm from the two boards in the head, in every pose. A test checks that.

## Commands

    uv run ../frame/trunk_bottom.py     # in hardware/model: draws a part into _out/ here, as STEP, which slicers open directly
    uv run pictures.py                  # the frame put together and taken apart, as pictures in _out/
    uv run check_cradle.py              # battery, wires, jack, power button and power board fit
    uv run check_frame.py trunk_bottom=../frame/_out/trunk_bottom.step@+z     # in hardware/body/design
    uv run ../frame/bolted.py           # in hardware/model: joins the parts that are screwed together, for strength.py

`check_frame.py` takes the direction that points up on the printer after the `@`: `+z` for the hip carrier, `+x` for the front deck and the back cage.

## Printing

0.4 mm nozzle, 0.2 mm layers, closed and warm printer, **5 walls and 100 % infill for every part here**. The strength was worked out that way: with the usual 40 % infill, the thick spots at the servos' screws would be too weak. Dry the nylon first, and leave it at 100 °C for 16 hours after printing.

| Part | Stands on | Watch out for |
|---|---|---|
| Hip carrier | Its foot, with the bearing rings down | Use a brim |
| Front deck | Its back face, 77 mm tall | Use a brim: it is tall on narrow walls |
| Neck plate | Its front face | |
| Servo board's holder | Its back | |
| Back cage | Its back end, 67 mm tall | Use a brim |
| Battery cradle | Its back plate, 94 mm tall | Use a brim |
| Battery bar | Its back face | |
| Nod and turn link | Its left cheek, on its side | The post and both arms hang beside the cheek, so it needs supports under them |
| Nod cheek | Its outer face | |
| Turn and tilt link | Its two narrow flat strips at the lower right, tilted by 45 degrees | **Not flat on its round face.** "Place on face" in the slicer finds the two strips. They are only 2 and 4 mm wide, so use a wide brim. Tilted like this it needs no supports |
| Head yoke | Its flat top | |
| Wire tray | Its floor | Supports in the wide window, or the strip above it sags |

Print one bearing seat of the hip carrier first (the lowest 12 mm). The bearing has to go in by thumb. If it doesn't, change the hole compensation of the printer, not the part. The pin of the head yoke has to go into its bearing the same way.

## Screws

| Screw | How many | Where |
|---|---|---|
| M3 x 16, socket head | 8 | Hip carrier 4, battery cradle 4 |
| M3 x 10, socket head | 11 | Cage to deck 2, power board 4, battery bar 1, head yoke 4 |
| M3 x 10, round head | 3 | Nod cheek |
| M3 x 8, round head | 4 | The tilt servo's horn |
| M3 x 6, round head | 12 | Turn servo: 4 at each horn. Nod servo's free horn, through the cheek, 4 |
| M3 x 5, round head | 4 | The nod servo's driving horn, on the left |
| 2 x 6 self-tapping, from the servos' boxes | 29 | Each hip turn servo 5, neck servo 4, neck plate 6, servo board's holder 3, turn servo 4, wire tray 2 |
| M2.5 x 6, socket head | 8 | Motion sensor 4, servo board 4 |

The M3 x 10 and x 16 go into 22 brass inserts (M3 x 5.7): 4 in the front deck, 6 in the back cage, 5 in the battery cradle, 3 in the nod and turn link, 4 in the head yoke. All are pressed in from an outside face.

**Keep the round-head M3 x 8, x 6 and x 5 apart.** One that is too long comes out behind the servo's horn and presses on its case.

No hip servo has two kinds of screws, on purpose. The two holes at the front of its upper side stay empty: the servo's raised cover slides past there, so those holes could never be whole. On the lower side, the one at the front toward the robot's middle stays empty, too: beside the horn's opening only a thin web of plastic would be left, and it broke first in a fall.

## How strong

Worked out with [`strength.py`](../../model/strength.py) against the loads in [LOADS.md](../../model/LOADS.md), for a solid print, warm plastic and nylon that has taken up moisture. The number is how many times over the part holds the hardest moment of 400 simulated falls. It should be 1.5. All other cases, from ordinary steps to a drop from 20 cm, pass. The loads are those of walk v2, get-up v3 and sole v2. Back cage, nod link and turn link were calculated with the newest 227 falls, the other parts with older ones.

| Part | Hard fall, needs 1.5 | |
|---|---|---|
| Hip carrier | 2.7 | passes |
| Front deck and neck plate | 1.7 | passes |
| Back cage | 1.6 | passes, with its four screws tight. In a fall on his tail the battery pulls the cage straight backward, away from the deck. If the screws only hold loosely it's 1.2, right behind the brass insert in each foot. So tighten the two rear screws of the hip carrier well, and look at them when you look at the others |
| Battery cradle | 1.6 | passes |
| Battery bar, by hand | 2 | passes |
| Nod and turn link with its cheek | 1.6 | passes |
| Turn and tilt link with the head yoke | 1.5 | passes, but only if the link is printed tilted, see above. Flat on its face it holds 1.2, because then the horn's screws pull its layers apart. In a harder fall the plastic breaks first at the tilt servo's lower horn screws. The head then hangs loose on this link and has to be taken apart: a new link is 16 g of carbon nylon |

The wire tray carries nothing but wires.

## What could go wrong, and what we did about it

| What | What keeps it from happening | How it was checked |
|---|---|---|
| A part breaks in a fall | See the table above | `strength.py` |
| Layers split | Every part stands on the printer so that the big pulls run along its layers | `strength.py` counts both directions |
| An insert pulls out | The hardest pull on one is 330 N, in a fall. LOADS.md plans with 300 N for a hole that stands on the printer and 500 N for one that lies. Nobody has tested our plastics yet, so try one of each | `strength.py` lists every screw |
| A screw reaches into a servo and shorts it | Each length is chosen for the plastic under it. Only the round-head M3 x 5, x 6 and x 8 can be mixed up | `check_frame.py`, `test_new_frame.py` |
| Carbon touches a circuit board | 5 mm to the power board, 3 mm to the boards in the head, in every pose | `test_new_frame.py` |
| Wires get cut, or rubbed through | Every wire has a way of its own | `test_wire_check.py` |
| Something can't be put on or taken off | Each part is slid out in the order of the steps, and a screwdriver is put on each screw | `pull_out.py`, `check.py` |
| A moving part rubs | 0.5 mm or more, over the full turn of all joints | `check.py` |
| The bearing doesn't fit | Print the lowest 12 mm of the hip carrier as a test | On the printer |
| A servo is a little different from the maker's drawing | 0.15 mm of room on each side. Measure one real servo before you print the deck | Not checked: we have no servo yet |
| Screws work loose | No threadlocker: it eats plastic. Look at the deck's and the hip carrier's screws after the first hour, then every 50 hours | On the robot |
| The hot servos soften the plastic | The numbers are for plastic at 60 °C. ASA gets soft at 93 °C, the nylon later | LOADS.md |

## Putting it together

The full list of steps comes with the 3D model. In short:

1. Inserts in. Cage onto the deck from behind, two screws.
2. Neck servo in from above, two screws from each side, then the neck plate with six. **Test it before the next step.**
3. Hip turn servos in from the front, with only the toothed horn on. Five screws each. The second, free horn stays in the box.
4. Hip blocks onto the horns from below, bearings into the carrier, carrier up from below, four screws.
5. Servo board: its holder onto the neck plate with three screws, then the board with four, servo sockets up. Then motion sensor, battery cradle, power board.
6. Neck, on the bench. First the head's side: the tilt servo's horn onto the turn and tilt link, then the turn servo into the link from behind.
7. Then the post: stand the nod and turn link up, and put the wire tray over it from above, opening to the front. Lead the wires up behind the post, past the tongue and round the tray, and tie them. Lower the yoke over the post and screw the tray to it.
8. Slide the post onto the turn servo from behind. Yoke's screws, horns' screws, and last the middle screw of the upper horn. Then the nod servo, and the cheek last: it slides in under the tray.

To change something later:

- **A hip turn servo:** take off the hip carrier and that leg's hip block, undo five screws, and it slides out forward.
- **The neck servo:** both hip turn servos have to come out first, because they hide its two rear screws. That is 34 screws in all: 8 at the neck, 4 at the hip carrier, 8 at the hip blocks, 10 at the hip servos and its own 4. With only its two front screws the servo would be easy to change, but its pocket would break in a hard fall.
- **The nod servo:** the neck plates, its horns and the cheek. The rest of the neck stays together.
- **The battery:** one screw, pull the bar out to the robot's left, slide the battery out backward.
- **A bearing:** push it up from below with a finger. It isn't pressed or glued in. Nothing can creep loose, and with the leg on, the hip block above keeps it in. If one ever gets loose, wrap it with one turn of thin polyimide tape.
