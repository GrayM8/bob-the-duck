# The trunk frame, the neck and the upper hip blocks

Our own frame for the robot's body, and what joins the servos in his neck and at the top of his legs. The body's frame holds the hip servos, the neck servo, the battery and the power board, and carries the legs. The neck's plates and links hold the head. The numbers they were designed from are in [FRAME.md](../design/FRAME.md).

| Part | File | What it does | Print it in | Weight |
|---|---|---|---|---|
| Hip carrier, `trunk_bottom` | `trunk_bottom.py` | Holds the two bearings the legs hang from | Carbon nylon | 49 g |
| Front deck, `trunk_top_front` | `trunk_top_front.py` | Holds both hip turn servos and the neck servo | Carbon nylon | 64 g |
| Neck plate, `neck_plate` | `trunk_top_front.py` | Closes the neck servo's pocket and ties its two posts together | Carbon nylon | 6 g |
| Servo board's holder, `adapter_holder` | `adapter_holder.py` | Carries the servo board upright in front of the neck plate | **ASA only** | 3 g |
| Back cage, `trunk_top_back` | `trunk_top_back.py` | Carries the battery cradle, the motion sensor and the power board, and shields the board from below | **ASA only** | 57 g |
| Battery cradle, `battery_cradle` | `battery_cradle.py` | Battery, charging jack and power button | **ASA only** | 48 g |
| Power button, `button_key`, `button_housing` and `light_bar` | `power_button.py` | The key, what guides it, and the bead in the slit of light | ASA, the bead in clear PETG | 5 g |
| Battery bar, `battery_bar` | `battery_cradle.py` | A fork behind the battery that keeps it in | Carbon nylon | 7 g |
| Nod and turn link, `neck_head_link` | `neck_links.py` | A post that carries the whole head, on a box round the nod servo | Carbon nylon | 39 g |
| Nod cheek, `nod_cheek` | `neck_links.py` | Its right side. Comes off for the nod servo | Carbon nylon | 4 g |
| Turn and tilt link, `head_neck_link` | `neck_links.py` | Holds the turn servo in front and the tilt servo's horn | Carbon nylon | 16 g |
| Left and right neck plate, `neck_left_plate`, `neck_right_plate` | `neck_plates.py` | Stand on the neck servo's horns and hold the nod servo between them | Carbon nylon | 12 and 8 g |
| Head yoke, `head_yoke` | `neck_links.py` | A ring round the post to the bearing at the back of the head, with four arms that the wire tray hangs on. The ring is hollow inside | Carbon nylon | 18 g |
| Head servo holder, `head_servo_mount` | `head_holder.py` | A cap on the tilt servo that carries the head's deck | Carbon nylon | 19 g |
| Upper hip blocks, `left_hip_upper`, `right_hip_upper` | `hip_upper.py` | A cap on the servo that leans the leg, under the horn of the servo that turns it. A finger behind holds two of the hip's cables above their plugs, tied with flat waxed cord, the knot between the two pads | Carbon nylon | 9 g each |
| Wire tray, `wire_tray` | `neck_links.py` | The head's wires lie in it in a flat loop that rolls along as the head turns. It's wider on the left, where they roll, so that they bend less and last | **ASA only** | 9 g |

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

**Which way up each part goes, its supports, time and weight:** [PRINTING.md](../../model/PRINTING.md), one table for the whole robot. `uv run printing.py --files` in `hardware/model` writes a file for each part, turned the right way already.

**The small [fit test](../../model/FIT_TEST.md) comes first.** The bearing has to go into its hole and over its pin by thumb. If it doesn't, change the hole compensation of the printer, not the part. **Then the turn and tilt link,** before the big parts: it's small (17 g with its foot) and the only one that stands tilted. If a wall comes loose or a layer slips there, little is lost.

**Where the cage's feet touch the deck's walls,** nothing may keep them apart. Scrape the seams inside the deck's middle tube flat, and press the four brass inserts in the sides of the feet 0.2 mm deeper than level. Melting them in raises a small rim of plastic: cut it off.

## Screws

| Screw | How many | Where |
|---|---|---|
| M3 x 16, socket head | 8 | Hip carrier 4, battery cradle 4 |
| M3 x 10, socket head | 13 | Cage to deck 4, power board 4, battery bar 1, head yoke 4 |
| M3 x 10, round head | 7 | Nod cheek 3, the turn servo's upper horn 4 |
| M3 x 8, round head | 16 | The tilt servo's horn 4, the turn servo's lower horn 4, the neck servo's driving horn on the left 4, head servo holder to the head's deck 4 |
| M3 x 6, round head, silver | 8 | The neck servo's free horn on the right 4, the nod servo's free horn, through the cheek, 4 |
| M3 x 6, pan head, from the servos' boxes | 8 | Upper hip blocks 4 each |
| M3 x 8, countersunk | 4 | From the bays of the hip servos into the cage's feet, two on each side. Their heads lie level with the wall, for the servo slides in right in front of them |
| M3 x 5, round head | 4 | The nod servo's driving horn, on the left |
| M2 x 8 self-tapping, round head with a hex socket | 14 | Neck servo 4, both neck plates to the nod servo 2 each, from below into the turn servo 2, from above into each hip turn servo 2 |
| 2 x 6 self-tapping, from the servos' boxes | 33 | From below into each hip turn servo 3, neck plate 6, servo board's holder 3, from above into the turn servo 2, wire tray 4, tilt servo 4, upper hip blocks 4 each |
| M2.5 x 6, socket head | 8 | Motion sensor 4, servo board 4 |
| M2.5 x 30, socket head | 2 | Lengthwise inside the back cage's feet, one in each. They join nothing: in a fall on the back the battery pulls the feet's layers apart, and there they carry a part, as a steel bar does in concrete |

The M3 x 10, x 16 and the countersunk x 8 go into 30 brass inserts (M3 x 5.7): 4 in the front deck, 12 in the back cage, 5 in the battery cradle, 3 in the nod and turn link, 4 in the head yoke. Each neck plate has one more, for the neck cover's screw. Three more wait for the body's covers: two in the hip carrier's foot, in front and behind, for the bellies, and one in the back cage's right rear end for the tail. All are pressed in from an outside face.

**Keep the round-head M3 x 10, x 8, x 6 and x 5 apart.** One that is too long comes out behind the servo's horn and presses on its case. The same goes for the small ones: a 2 x 8 belongs only in the fourteen places above, where there's more plastic under its head. Anywhere else it would reach the servo's gears.

**The hip turn servos get longer screws from above than from below.** When he lands on an edge of his tail, the servo gets twisted in the deck, and the two from above push hard on the plastic. So their heads sit on top of the roof, with nearly 5 mm of it under them. They have a hex socket, the short ones a cross slot.

The two holes at the front of its upper side stay empty: the servo's raised cover slides past there, so those holes could never be whole. On the lower side, the one at the front toward the robot's middle stays empty, too: beside the horn's opening only a thin web of plastic would be left, and it broke first in a fall.

## How strong

Worked out with [`strength.py`](../../model/strength.py) against the loads in [LOADS.md](../../model/LOADS.md), for a solid print, warm plastic and nylon that has taken up moisture. The number is how many times over the part holds the hardest moment of all simulated falls. **It has to be 1.5 in 99 of 100 falls, and 1.2 in the very hardest.** All other cases, from ordinary steps to a blocked servo, pass too.

**The front deck has the least to spare.** It was only tried with the hardest moments of all falls, not in every single one like the other parts.

These are the numbers of the night to January 1, 2027, from [LOADS.md](../../model/LOADS.md): 857 falls, each also to the other side, with inner frame v1.9, head v4.14, body v4.1 with its soft strip at the back, walk v3.2 and get-up v4. If the two ever differ, LOADS.md is right.

| Part | 99 of 100 falls, needs 1.5 | Hardest fall, needs 1.2 | |
|---|---|---|---|
| Hip carrier | 2.03 | 1.79 | Weakest at its two rear screws, so its corners are rounder there |
| Front deck and neck plate | not tried | 1.20 | A finer mesh may take another 1 to 3% off. In the hardest fall the middle cover pulls at both front hooks at once. The heads of the hip servos' roof screws lie on top of the roof, without pockets, so that more plastic lies under them. The neck servo's case screws are longer ones, with more plastic under their heads |
| Back cage | 3.33 | 2.25 | The battery hangs below the cage's feet, so in a fall its pull comes nearly four times over at the floor of the deck, and it pulls the feet's layers apart. That's why a steel screw lies in each foot. It only pulls when the foot stretches, however tight it is. Without the two screws the cage would hold about a seventh less. Ten more screws hold the cage in the deck |
| Battery cradle | 2.72 | 2.17 | No cover touches it, so it carries only the battery. It stays plain ASA, because nothing that conducts may lie round the battery |
| Battery bar | at least 3.0 | 3.0 | From `battery_bar.py`, for the battery's hardest push. If the battery pressed only on its middle, it would hold 2.2 |
| Nod and turn link with its cheek | 1.71 | 1.33 | All that twists the head goes through the four screws of the turn servo's upper horn, for the lower one turns freely |
| Neck plates | 1.98 on the right, 2.03 on the left | 1.67 and 1.84 | Small lips in front of and behind the nod servo's case catch it before its screws have to. The left one is weakest when he gets up: 2.36 of 2.0 |
| Head servo holder | 2.00 | 1.61 | |
| Upper hip blocks | 3.34 | 2.87 | |
| Turn and tilt link with the head yoke | 1.63 | 1.28 | It passes, but of these parts it has the least to spare after the front deck. In the hardest fall the hub of an antenna hits the floor, at the end of the longest lever he has. A soft cap on the hub wouldn't help, that was calculated too. All that twists the tilt servo's horn goes through four M3 screws into 4 mm of plastic, and it can't get thicker, for the turn servo sits right behind it. It holds that only if the link is printed tilted, as above. Flat on its face it holds much less, because then the horn's screws pull its layers apart. For the same reason the tilt servo's horn sits turned, so that no screw pulls straight across the layers. In a harder fall the plastic breaks first at the tilt servo's lower horn screws. The head then hangs loose on this link and has to be taken apart: a new link is 16 g of carbon nylon |

The wire tray carries nothing but wires. In a knock of 100 times gravity from any side it holds 1.6 times what comes, and moves by 0.7 mm at most, so it can't reach the boards beside it.

## What could go wrong, and what we did about it

| What | What keeps it from happening | How it was checked |
|---|---|---|
| A part breaks in a fall | See the table above | `strength.py` |
| Layers split | Every part stands on the printer so that the big pulls run along its layers | `strength.py` counts both directions |
| An insert pulls out | LOADS.md plans with 300 N for a hole that stands on the printer and 500 N for one that lies. In the hardest falls the two for the hip carrier's rear screws get 359 N, and their holes lie. The one for the tail's screw stands and gets 120 N. By published tests on other plastics it should hold about twice that. Nobody has tested our plastics, so that stays unknown | `strength.py` lists every screw |
| A screw reaches into a servo and shorts it | Each length is chosen for the plastic under it. Only the round-head M3 x 5, x 6, x 8 and x 10 can be mixed up, and the 2 x 6 with the 2 x 8 | `check_frame.py`, `test_new_frame.py` |
| Carbon touches a circuit board | 5 mm to the power board, 3 mm to the boards in the head, in every pose | `test_new_frame.py` |
| Wires get cut, or rubbed through | Every wire has a way of its own | `test_wire_check.py`, `test_neck_wires.py` |
| Something can't be put on or taken off | Each part is slid out in the order of the steps, and a screwdriver is put on each screw | `pull_out.py`, `check.py` |
| Something starts printing in thin air | Each part stands on enough, and every layer has something below it. Only the nod and turn link and the wire tray's window need supports | `test_new_frame.py`, `check_frame.py` |
| A moving part rubs | 0.5 mm or more, over the full turn of all joints. Only the end of the turn servo's shaft has 0.35 mm, in a round hole that turns with its own horn | `check.py` |
| The bearing doesn't fit | The small [fit test](../../model/FIT_TEST.md) has its hole and its pin | On the printer |
| A servo is a little different from the maker's drawing | 0.15 mm of room on each side. The small fit test has a channel for a servo | On the printer |
| Screws work loose | A dry coat of Vibra-Tite VC-3 on the screws that go into brass inserts, see below. **No other threadlocker:** the usual liquid ones can crack plastic. Look at the cage's and the hip carrier's screws after the first two hours of walking, then every 50 hours | On the robot |
| The hot servos soften the plastic | The numbers are for plastic at 60 °C. ASA gets soft at 93 °C, the nylon later | LOADS.md |

## Tightening the screws

This goes for all M3 screws that end in a brass insert. The ten of the back cage matter most: two from behind and two from below (M3 x 10), four countersunk ones from the sides (M3 x 8), and the two rear ones of the hip carrier (M3 x 16).

1. **The evening before,** brush Vibra-Tite VC-3 round the first 5 mm of thread. Do it away from the robot and let the screws dry overnight. Its data sheet asks for 30 minutes at least. While it's wet, its solvent (MEK) dissolves ASA, so never put it into a hole or on the plastic. Dry, it's only a tough film, and it survives five times in and out. The maker names metal and some plastics. ASA and our nylon aren't on that list, so try it on the small fit test first.
2. **Turn each screw in by hand** until its head touches. With the coat it turns a little stiffly all the way, so watch the head, not the feel.
3. **Then an eighth of a turn more,** like a clock hand from 12 to half past one, and no further. By my estimate that presses the parts together with 300 to 450 N, about 0.2 N·m at the key. More could pull an insert out. Nobody has measured it with our plastic, so get the feel for it on an insert in the small fit test.
4. **After the first two hours of walking,** put the key on the cage's two from behind and on the carrier's two rear ones again. The two from below and the four from the sides can't be reached any more, and they have the dry coat. If one turns easily, give it the eighth once more. New plastic gives a little under a screw.

The small 2 x 6 screws go straight into the servos' plastic: snug, no more, and nothing on their thread.

The two M2.5 x 30 in the back cage's feet cut their own thread into the plastic, and that keeps them from coming loose. Drive them in slowly with the 2 mm key, without oil or a coat, half a turn back whenever one gets stiff. Stop when the head touches: snug, not tight. They only have to be there, nothing depends on how hard they press, and pulled hard they could strip the plastic.

## Putting it together

The full list of steps comes with the 3D model. In short:

1. Inserts in. Then, on the bench, the two long M2.5 x 30 into the cage's feet from the front: later the deck covers them. Cage onto the deck from behind, two screws from behind and two from below.
2. Neck servo in from above, two screws from each side, then the neck plate with six. **Test it before the next step.**
3. Hip turn servos in from the front, with only the toothed horn on. Five screws each. The second, free horn stays in the box.
4. Hip blocks onto the horns from below, bearings into the carrier, carrier up from below, four screws.
5. Servo board: its holder onto the neck plate with three screws, then the board with four, servo sockets up. Then motion sensor, battery cradle, power board.
6. Neck, on the bench. First the head's side: the tilt servo's horn onto the turn and tilt link, then the turn servo into the link from behind.
7. Then the post: stand the nod and turn link up, and put the wire tray over it from above, opening to the front. Lead the wires up behind the post, past the tongue and round the tray, and tie them. Lower the yoke over the post and screw the tray to it.
8. Slide the post onto the turn servo from behind. Yoke's screws, horns' screws, and last the middle screw of the upper horn. Then the nod servo, and the cheek last: it slides in under the tray.
9. The two neck plates onto the neck servo's horns, from the sides, four screws each. Then the neck collar round them: it is a closed ring, and later neither head nor wires let it pass.
10. Lower the neck between the plates and screw them to the nod servo, two screws each. Its cables go straight down outside the right plate and inside the collar. Then the neck cover.
11. The holder on the tilt servo, four small screws. The head's deck is screwed to it from below.

To change something later:

- **A hip turn servo:** take off the hip carrier and that leg's hip block, undo five screws, and it slides out forward.
- **The neck servo:** both hip turn servos have to come out first, because they hide its two rear screws. That is 38 screws in all: 12 at the neck, 4 at the hip carrier, 8 at the hip blocks, 10 at the hip servos and its own 4. With only its two front screws the servo would be easy to change, but its pocket would break in a hard fall.
- **The nod servo:** the neck plates, its horns and the cheek. The rest of the neck stays together.
- **The battery:** [take off the tail](../README.md#battery-charging-and-power-button), then one screw, pull the bar out to the robot's left, slide the battery out backward.
- **A bearing:** push it up from below with a finger. It isn't pressed or glued in. Nothing can creep loose, and with the leg on, the hip block above keeps it in. If one ever gets loose, wrap it with one turn of thin polyimide tape.
