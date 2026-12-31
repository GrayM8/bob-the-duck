# How strong the printed parts must be

Where [FRAME.md](../body/design/FRAME.md) says something else about loads or plastic, this page counts: it is newer. Every number here comes from our simulation, a calculation or a named source. **Nothing has been tested on a real print yet.** The three tests at the end settle what a computer can't.

| File | What it holds |
|---|---|
| [`loads.py`](loads.py), `loads.json` | What pushes and bends every joint and shell part, as data. `python loads.py` prints it all, `python loads.py short` the table below |
| [`frame_parts.py`](frame_parts.py) | The screws, horns and bearings of every frame part, and which joint's load goes through each |
| [`strength.py`](strength.py) | Checks a part against all of it |
| [`quick_strength.py`](quick_strength.py) | Compares several shapes of a part quickly, in its worst moments only |
| [`stress_pictures.py`](stress_pictures.py) | Close-ups of a part's weakest places, with the screws that cause them |
| [`worst_falls.py`](worst_falls.py) | The hardest single falls, get-ups and walks for a part, to both sides. Every verdict comes from it |
| [`battery_bar.py`](battery_bar.py) | Whether the bar behind the battery holds |
| [`judge_frame.py`](judge_frame.py) | Does everything on this page for the whole frame, in one command |
| [`head_falls.py`](head_falls.py) | How often a fall cracks the head and what goes first, see [The new head](#the-new-head) |
| [`test_strength.py`](test_strength.py), [`test_loads.py`](test_loads.py) | Check the checker |

## Check the whole frame
```
uv run judge_frame.py
```

If the robot, its walk or its sole has changed, this records the loads again. Parts that changed by less than 3 mm and sections by less than 5 g don't count for that. After a small change, `uv run measure_loads.py compare` in `training/` finds out with a quarter of the runs whether the loads still hold. Then it draws every part of ours, checks it and prints a table with "passes" or "short". Stop it whenever you like, it goes on where it was. All of it takes two to three hours on 4 processors. `--minutes 10` stops by itself, `--same-loads trunk_top` checks one part with the loads we have, and `--table` shows what has been found so far.

**What it judges.** Every single walk, get-up and fall of the recording, 1,049 of them, each as it happened and mirrored: he may fall the same way to his other side, and the parts of body, neck and head aren't the same on both. For a leg, mirrored means what the other leg got. The hardest one decides, and the table names it and its side, such as "fall 150, mirrored". That is the only verdict. `loads.json` has just a selection of the hardest moments, as they happened, and by that alone the turn link seemed to pass with 1.52 while it has 1.45.

The single events are in `_out/single_events.json`, which `measure_loads.py` writes. It is too large for the repo, about 37 MB. On a computer that doesn't have it, `judge_frame.py` records again, and with `--same-loads` it says "ONLY A SELECTION" and gives no verdict.

On a bigger computer, `--threads 40` does the whole thing in half an hour. It needs about 1 GB of memory for each processor.

The feet stand on the springs of [`sole.py`](../../training/sole.py), the same as in `judge.py --sole`. A new sole's numbers go there. The head lands on springs of its own, in `training/head_springs.json`. After a change to the head's shells, `uv run head_falls.py --save-springs` works them out again.

## Check a part
Draw it in robot coordinates with the screws of [FRAME.md](../body/design/FRAME.md), then:

```
uv run strength.py right_shin_inner_plate --shape mine.step --material PA-CF,ASA
uv run strength.py --today --stock --material ASA,PA-CF      every part we have now (about 40 minutes)
```

It prints a margin for each case, the weakest spot, how far the part bends and the pull on every screw, and saves a picture. The line "one by one, both ways" says that every single event was judged, and for each case the hardest one stands at the end of its line. `--selection` is a quicker look without them, for trying shapes. A part is good when every line says OK. `SHORT *` in a drop is allowed, because normal use doesn't need drops. If you move a screw, move it in `frame_parts.py` too. The first run needs `uv run design.py` in `hardware/body/design`.

**If a part is too weak,** look first and change it after that. The true weak place often lies beside the one its coordinates make you think of.

1. Solve it with `strength.py ... --keep`, or `judge_frame.py --keep PART`. Then `uv run stress_pictures.py right_shin_inner_plate` shows its weakest places from near, how the plastic is pulled there and which screw does it.
2. Draw a few changes and compare them: `uv run quick_strength.py right_shin_inner_plate thicker.step rounder.step`. That takes a minute or two for each, and with small changes the numbers come close to the full ones: within 2% for the hip bracket and the left neck plate.
3. Judge the best one in full with `strength.py`.

## The short answer
- **Shell: ASA. Frame: nylon with carbon fiber (PA612-CF15). Soles: hollow, of soft TPU (85A).** Not PLA: it is almost gone at 60 °C, and the servos get that hot.
- **For the leg plates, ordinary walking decides, not falls.** They are bent hard at every step, 7,200 times an hour, and ASA tires. A solid 6 mm left shin plate in ASA has less than half of what it needs. In carbon nylon it passes every case.
- **For the trunk, falls decide.** `trunk_bottom` just passes in ASA and has 1.7 times what it needs in carbon nylon.

**On the evening of 30 December the loads were recorded once more and all our frame parts were judged with them:** [Our parts, weakest first](#our-parts-weakest-first). It's the robot with head v4.13, get-up v4 and every part at its true weight.

## Loads
766 simulated runs with the robot as it was on the evening of 30 December: head v4.13, walk v2, get-up v4, sole v2.1, 3.3 kg, servos that let go in a fall, and a head that gives like the calculated one. 52 walks in all directions, 200 shoves, 441 falls with 383 get-ups, 100 drops. Force in N, then bending and twisting together in N·m, at the drive horn. The ordinary step is the middle of all walks, the rest are the 99% values. `loads.json` has the worst moments in full.

| Joint | Ordinary step | Hardest of walking and shoves | Getting up | Falling | Dropped 10 cm | Dropped 20 cm |
|---|---|---|---|---|---|---|
| Hip yaw | 43, 2.2 | 111, 3.8 | 134, 6.4 | 404, 12.6 | 359, 10.1 | 463, 11.4 |
| Hip roll | 45, 2.3 | 115, 5.4 | 139, 5.9 | 417, 10.0 | 370, 13.7 | 476, 18.3 |
| Hip pitch | 47, 3.8 | 119, 6.8 | 146, 5.7 | 423, 17.8 | 381, 23.8 | 491, 30.9 |
| Knee | 50, 3.9 | 124, 6.9 | 92, 4.8 | 212, 9.2 | 389, 20.8 | 505, 27.3 |
| Ankle | 53, 2.3 | 132, 4.2 | 103, 3.8 | 220, 6.3 | 425, 14.0 | 597, 18.0 |
| Neck pitch | 28, 1.6 | 63, 4.7 | 63, 5.3 | 229, 13.6 | 227, 12.8 | 330, 16.7 |
| Head pitch | 25, 1.2 | 58, 3.2 | 70, 5.5 | 242, 9.9 | 206, 8.0 | 301, 10.5 |
| Head yaw | 23, 0.8 | 54, 2.5 | 74, 6.6 | 244, 14.6 | 192, 8.6 | 283, 10.1 |
| Head roll | 20, 0.8 | 48, 1.9 | 87, 5.6 | 268, 12.9 | 193, 9.0 | 249, 11.4 |

- A blocked servo pushes with at most 3.09 N·m on a full battery (30 kg·cm at 12 V on its datasheet). A hard landing twists a joint several times harder than that, because the motor's spinning rotor is geared 345 to 1. Past some point the servo's gears give first. Nobody publishes where.
- Peaks in the joints last 10 to 40 ms, on the shell 2 to 4 ms.
- Walking is 7,200 steps an hour for each leg, so a million steps are about 140 hours.
- **Against this morning's table** (get-up v3, head v4.4, neck and head 70 g lighter): getting up loads the joints less, at its hardest a third less in hip swing, knee, neck and head tilt. Falls bend the neck up to 11% more, because the head is heavier, and the legs about the same. Ordinary steps are the same within 9%.
- **Two mistakes are fixed:** the simulation took the new head's thin antennas for steel rods, and the head for 3 to 12 times as stiff as it is. In falls that put up to 800 N into the neck's joints. Now it is 297 N at most. `test_nothing_thin_holds_him_up` in `training/test_sim.py` looks for the first kind.

**The floor's push on the shell**, middle / 99% / worst, in N:

| Part | Getting up | Falling |
|---|---|---|
| `head_hood` | 47 / 164 / 450, in every get-up | 239 / 796 / 909 |
| `pan_rear` | 166 / 338 / 342 | 641 / 1,020 / 1,080 |
| `battery_latch` | 29 / 73 / 80 | 309 / 829 / 1,690 |
| `trunk_tail` | 34 / 317 / 363 | 202 / 896 / 1,130 |
| Hip caps | 45 / 211 / 284 | 258 / 603 / 608 |
| Antenna hubs | 31 / 83 / 97 | 283 / 628 / 684 |
| Thigh shells | 38 / 230 / 267 | 187 / 451 / 485 |

### How sure
The loads depend on how much things give, and that is partly assumed. The same falls and walks again with other guesses, compared with each other. That was the older robot of 29 December:

| Guess | Ordinary step | Getting up | Falling | Push on the hood in a fall |
|---|---|---|---|---|
| Joints give 3 times more | x 0.67 | x 0.67 | x 0.65 | x 1.36 |
| Joints 2 times stiffer | x 1.35 | x 1.40 | x 1.31 | x 0.95 |
| Joints that don't give sideways at all | x 1.57 | x 1.96 | x 1.90 | x 1.12 |
| Shell and soles 4 times softer | x 1.09 | x 0.96 | x 0.98 | x 0.61 |
| Shell and soles 4 times stiffer | x 1.00 | x 1.08 | x 1.14 | x 1.79 |
| Grippier floor | x 0.99 | x 0.97 | x 1.07 | x 1.00 |
| Half the time step | x 0.96 | x 1.00 | x 0.99 | x 0.93 |
| MuJoCo's own soft contacts, stiff joints | x 1.04 | x 1.29 | x 0.95 | x 0.27 |

- **Joints:** the plates' give is calculated, the servo's gears and bearings are a guess. Take the table as right to within x 0.65 to x 1.4. A stiffer robot gets harder knocks, so don't make parts stiffer than they need to be.
- **Shell:** the push depends mostly on how soft the spot is that hits. MuJoCo's own soft contacts gave a quarter as much, which is where the older "80 to 180 N on the head" came from.
- **MuJoCo's own floor is far too soft for blows.** A head of 0.7 kg hitting it at 1.5 m/s sinks in 11 mm and feels 114 N, as if on a spring of 13 N/mm. On the real hood's 60 to 250 N/mm it is 310 to 630 N. So don't read blows off `judge.py`: use `measure_loads.py`.
- By hand: a head of 0.5 kg hitting at 3 m/s on a spot of 300 N/mm gives 3 x √(0.5 x 300,000) = 1,160 N, in line with the hood.
- All on a hard, flat floor. Rugs are kinder.

## How large the margins must be
Margin = what the plastic takes, divided by what it has to take. All at 60 °C next to a servo, 50 °C on ordinary walks, 40 °C in the head's bearing part.

| Case | Needs | Why |
|---|---|---|
| Ordinary step | 1.3, against a million-step strength | 1.3 times less stress lasts about 5 times longer |
| Hardest moments of walking, getting up | 2 | They come back thousands of times |
| Blocked servo, falls | 1.5 | Rare, and the loads are uncertain |
| 10 cm drop | 1.5, as a wish | **Not needed for normal use:** nobody is going to drop or throw him |
| 20 cm drop | 1, as a wish | The same. May bend, should not break |

## Plastic
| | Shell: ASA | Frame: PA612-CF15 |
|---|---|---|
| Buy | Off-white: [Polymaker PolyLite ASA White, 1 kg](https://www.matterhackers.com/store/l/polymaker-polylite-asa-3d-printer-filament/sk/MJTLC3F6), about $27 to $30. A printed sample [measures #EBE7E4](https://filamentcolors.xyz/swatch/1888); our off-white is #E6E5E0. Black: [the same in black](https://www.matterhackers.com/store/l/polymaker-polylite-asa-3d-printer-filament/sk/M4QCXUKG), $27 but sold out on 29 December, or [Prusament ASA Jet Black, 800 g](https://www.prusa3d.com/product/prusament-asa-jet-black-800g-nfc/), $22, in stock | [Polymaker Fiberon PA612-CF15, black, 1 kg](https://www.matterhackers.com/store/c/polymaker-fiberon-filament), $50, in stock on 29 December |
| Strength along / across the layers, MPa | [44 / 32](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf) in a 70 °C printer, [42 / 11](https://3d.nice-cdn.com/upload/file/prusament-asa-technical-data-sheet.pdf) in an open one. We use **33 / 18** | [92 / 48 dry, 83 / 36 moist](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA612-CF15_V1.1_EN.pdf). We use **75 / 35** |
| Left at 60 °C | About 73%, from a test on printed ABS. We lost its link, so treat it as a guess | About [67%](https://pmc.ncbi.nlm.nih.gov/articles/PMC12986956/), from tests on a sister nylon |
| Left after a million steps | [25%](https://pmc.ncbi.nlm.nih.gov/articles/PMC12845617/), we use 24% | A sister nylon [ran a million cycles at 60 to 70%](https://pmc.ncbi.nlm.nih.gov/articles/PMC12986956/), we use 35% |
| Softens at | 93 to 103 °C | 114 to 175 °C |
| The printer needs | A closed, warm chamber (owners report 45 to 60 °C in a P1S; the H2S heats to 65 °C), bed 90 to 100 °C, nozzle 260 °C, fan off, brim, fresh air. Dry it at 70 to 80 °C for 8 h | A hardened steel nozzle and gears (the P1S comes with stainless), 300 °C, bed 50 °C, no warm chamber. Dry it at 100 °C for 10 h and print from a dry box |
| After printing | Nothing | 16 h at 100 °C in an oven. It shrinks up to 0.7% in height, so check the bearing seats after that |

- PETG softens at about 70 °C and PC tired fastest of all in the one test we found, so neither for the whole robot. For the hood alone there is a choice, because it is hit rarely and stays at about 40 °C:

| For the hood | Strength along / across, MPa | Toughness along / across, kJ/m² | Softens at | Remarks |
|---|---|---|---|---|
| **[ASA](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf)** | 44 / 32 | 10.3 / **6.7** | 103 °C | The best toughness between layers that anyone here has measured |
| [PolyMax PC](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/polycarbonate/polymax-tm-pc) | 53 / 41 | 21 / not given | 114 °C | Helps in falls, see [The new head](#the-new-head). Wants 70 to 100 °C around it while printing. [White, 0.75 kg](https://www.matterhackers.com/store/l/polymaker-polymax-pc-filament-075kg/sk/MYKC5KX6), $39 |
| [PC-ABS](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/polycarbonate/polymaker-pc-abs) | 40 / 23 | 26 / not given, 1.5 at -30 °C | 112 °C | Weaker between layers than ASA |
| [PolyMax PETG](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/petg-pet/polymax-tm-petg) | 38 / 29 | 12 / 2.4 | 76 °C | Splits between layers three times as easily |
| [PolyMide CoPA](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/nylon/polymide-tm-copa), a nylon | 78 / 46 dry, 34 / 14 soaked | 7 dry, 28 soaked / not given | 111 °C | Changes too much with moisture |

- **How solid it is printed counts.** `strength.py` takes 4 loops of 0.45 mm, 1.2 mm of solid top and bottom, and 40% infill, whose core has only 23% of the strength of solid plastic. Rows marked solid are for `--solid`, the others for that.
- **Walls up to 3.6 mm are solid with 4 loops, up to 4.5 mm with 5.** Set the loops so your thickest thin wall fills up, and check such a part with `--solid`. The tool's mesh is too coarse to see this by itself in a wall of about 4 mm and calls it weaker than it is. Use `--solid` only if every loaded wall is that thin or you do print it at 100%.
- Prices are from 29 December 2026.

## Wall, rib and corner sizes
**By hand first.** Keep the stress below these, in MPa, bending included (moment x 6 / width / thickness²):

| | ASA along | ASA across | PA612-CF15 along | PA612-CF15 across |
|---|---|---|---|---|
| Ordinary step | **4.9** | 2.7 | **15** | 7 |
| Hardest of walking, getting up | 12 | 6.6 | 25 | 12 |
| Falls, 10 cm drop, blocked servo | 16 | 8.8 | 33 | 16 |

> **Numbers from before 16:25 on 29 December were wrong for parts with a bearing.** `strength.py` put all of a bearing's push at one height and came out far too low. This table is redone with the fixed tool, except the two plain blocks `trunk_top_front` and `trunk_top_back`, which our own parts have replaced.

**What the plainest blocks need,** from `strength.py`. The number is the worst margin divided by what that case needs: 1.0 is just enough.

| Part | Shape | ASA | PA612-CF15 |
|---|---|---|---|
| Plate on a knee's driving horn, today `left_shin_plate`, 26 wide, solid | 4.4 mm flat | 0.41 | 0.87 |
| | **6 mm flat** | 0.47 | **1.2** |
| Plate on a knee's free horn, today `right_shin_plate`, 26 wide, solid | **4.4 mm flat** | 0.67 | **1.4** |
| | 6 mm flat | 0.97 | 2.0 |
| `trunk_bottom`, solid | **Bearing rings 20.4 in radius with a 6 mm floor under the bearing, rim at z -15.4, solid column** | **1.06** | **1.7** |
| | The same with an 8 mm floor, rim at z -14.4, sloping ends on the notch and a hollow column with 4 mm walls | 1.0 | 1.65 |
| `bearing_mount`, solid | **4 mm of wall round the bearing, 9 mm deep** | **2.6** | 5.6 |
| `trunk_top_front` | The plain block of `test_check_frame.py`. Its weak spot is the thin wall beside the neck servo, about 2.5 mm at the case screws | 0.54 | 0.95 |
| `trunk_top_back` | The plain block, screws where FRAME.md has them: **far too weak.** The battery hangs on a 4 mm tab and pulls with up to 270 N in a fall | 0.08 | 0.14 |

**Shell panels** in ASA at 40 °C, 60 x 60 mm, pushed on a 10 mm spot (`uv run plain_shapes.py panels`, which can try other sizes too):

| Panel | Breaks at | Weight |
|---|---|---|
| 2 mm | 170 N | 7.7 g |
| 3 mm | 350 N | 11.6 g |
| 4 mm | 600 N | 15.4 g |
| 5 mm | 890 N | 19.3 g |
| 2.4 mm with ribs 2.4 x 8 every 15 mm | 860 N | 16.2 g |
| 3 mm with ribs 2.4 x 8 every 15 mm | 1,000 N | 18.5 g |
| 3 mm with ribs 2.4 x 8 every 10 mm | 1,270 N | 22.6 g |

**Rules**
- **Layers:** lay every part so the bending runs along the layers. An L printed standing up holds half as much.
- **Inside corners** (`uv run plain_shapes.py corners`): 2 mm radius on a 3 mm wall holds 6 to 11% more than a sharp corner, 4 mm 14 to 19%. Use 2 or more everywhere, 3 to 4 at the root of arms.
- **Ribs beat thickness on panels:** at the same weight, ribs hold 40% more than a flat 4 mm. On the shin plate they don't help, because the horn's four screws are its weak spot.
- **Width beats thickness** in plates bent in their own plane, as the shin plates are: strength grows with the square of the width.
- **Hollow is fine:** `trunk_bottom`'s column with 4 mm walls is about 5% weaker than a solid one and 24 g lighter. Its weak spot is the top of the column at the screws, at z 38, not the bearing rings.
- **Hang loads beside or under their screws, never above:** put `trunk_top_back`'s lower screws at the height of the shelf.
- **No thick pad on the brow.** This page used to ask for 5 to 6 mm of TPU there. That was wrong, see [The new head](#the-new-head).

## The new head
**When he falls over onto a hard floor, one of the head's covers gets a crack in 8 to 43 of 100 falls, usually about 1 cm long.** That's head v4.11, counted without the 13 g of its brass inserts, which make it a little worse. Head v4.10, 25 g heavier, had 13 to 56, and v4.6 had 7 to 39. The first number is with the filament maker's strengths, the second with our careful ones. On a rug it hardly ever happens. It starts in a front corner of the white hood or beside the antenna on the white back. Expect a hairline. A piece that breaks off is unlikely, but the calculation can't rule it out in the hardest falls: there the place over its strength is up to 4 cm long. The parts inside hold: by the careful numbers the black deck and the black floor each get a crack in 3 of 100 falls, by the maker's the deck in 1. We accept that: a cover costs $2 to $3, and a new one is printed when one breaks.

How it was judged, on 30 December: `uv run head_falls.py`. Five separate parts with real screws, faces that only push, every part with its layers as it is printed. 100 knocks with a shove of 0.6 to 1.6 m/s, of which 88 ended in a fall, and 89 with the heavier v4.10. Every place of the head that touches the floor gives as much as the calculated head does there. Careful = the strengths this page uses. Maker = the filament maker's own test bars, which are about 1.3 times stronger along and 1.8 times across the layers.

**Falls in which something gets a crack of 5 mm or more** (in brackets: of 1 cm or more):

| | Hard floor, careful | Hard floor, maker | Rug, careful | Rug, maker |
|---|---|---|---|---|
| **Head v4.11, with a lighter deck, face carrier and floor, 25 g less** | **43%** (21%) | **8%** (3%) | | |
| Head v4.10 at its true weight, get-up v4 | 56% (31%) | 13% (0%) | | |
| v4.10 with hood and back in PolyMax PC | 21% (9%) | 4% (0%) | | |
| v4.10 with 33 g less inside | 46% (28%) | 11% (1%) | | |
| Head v4.6, white covers in ASA | 39% (25%) | 7% (2%) | | |
| v4.6 with hood and back in PolyMax PC | 14% (7%) | 2% (0%) | | |
| Head v4.4, before its covers got thicker inside | 58% (40%) | 40% (0%) | 9% (6%) | 0% |
| v4.4, hood in PolyMax PC | 57% (18%) | 27% (0%) | 6% (3%) | 0% |
| v4.4, hood and back in PolyMax PC | 48% (13%) | 24% (0%) | 2% (0%) | 0% |
| v4.4, washers under the screws three times softer | 54% (37%) | 39% (0%) | | |
| v4.4, softer washers and holes that let the covers slide 1.5 mm | 55% (42%) | 40% (0%) | | |
| v4.4, the neck pulls the head away from the floor while he falls | 49% (40%) | 40% (0%) | | |
| v4.4, no servo lets go while he falls | 58% (35%) | 35% (0%) | | |
| v4.4, half the shove: he just tips over | 41% (21%) | 20% (0%) | | |

- **The rows of v4.4 are from a coarser mesh.** With that one v4.6 had 45% (15%) and 3% (1%) in the same falls, so the mesh changes little here, and the comparison holds.
- **What helped is a little plastic at the right places.** Softer washers, sliding covers and another way to fall change nothing: each time the floor pushes just as hard.
- **What v4.6 has more, all inside, about 7 g:** the hood's lower front corners are filled behind the face, where a gap left only 2.5 mm of plastic. The back is 0.8 mm thicker round the antenna rings and 1.2 mm under the two long screws.
- **The heavier head is why v4.10 cracks more often than v4.6, not its shape.** In the falls of v4.6 its covers would crack in 7 to 40 of 100, practically as before. 33 g less bring back about half of the difference.
- **A crack in the deck is at one of its two front posts,** where a screw holds the roof. Nothing with electronics hangs on those posts, and the roof still has three screws then.
- **What a crack is:** the calculation shows how large the place is where the plastic is over its strength, so where a crack starts. It doesn't show how far it runs. Across the layers this ASA takes [6.7 kJ/m²](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf) to tear. The head stores about 1 J in a typical fall, and even if all of it went into one crack, that would be 5 cm in a 3 mm wall.
- **An older version of this page said 54% and 28%.** It counted every tiny point at a sharp inner corner that is over its strength. Counted like that it's 76% and 53% now, for v4.4, with a head that is 19% heavier than then: the floor pushes with 310 instead of 230 N in the middle.
- Wood, tile and concrete all count as the hard floor. The rug is a guess: 5 mm that give way at 20 N per mm, then flat.
- The truth on a hard floor should lie between careful and maker: our prints will be a little worse than the maker's bars, but plastic also takes short blows better than slow pushes, and a spot that is over its limit bends a little before it cracks.
- Nobody has dropped a real one yet. How this compares with the stock head is [further down](#how-far-to-trust-strengthpy).

**How often does he fall at home?** In simulated homes walk v2 fell once in 60 homes, about 5 hours of wandering, when it was put down on a 12 mm rug, and walk v1.1 not once in 9 hours. So count on a crack once in 10 hours of wandering on hard floors at worst, probably far less often, and hardly ever on carpet.

**Which part, in 89 falls on a hard floor** (v4.10):

| Part | Cracks, careful | Its cracks, middle and longest | Cracks, maker | To print again |
|---|---|---|---|---|
| Hood, white | 26 | 10 and 32 mm | 3 | 85 g of ASA, about $2.50 |
| Back, white | 36 | 10 and 41 mm | 8 | 62 g, about $1.90 |
| Deck, black, inside | 3 | 12 and 19 mm | 1 | 19 g, about $0.60 |
| Floor, black | 3 | 7 and 11 mm | 0 | 61 g, about $1.80 |
| Face with its carrier | 0 | | 0 | |

**No spares are printed ahead.** Expect a crack now and then, and print a new hood (4.6 h) or back (4 h) when one breaks: [how to change them](../body/README.md#changing-the-hood-or-the-back).

**The displays in the eyes** are what we know least about. In a typical fall on a hard floor they feel about 46 g for a hundredth of a second, in a bad one 61 g, in the hardest of 88 falls 102 g, and 12 g getting up. Small displays are usually tested with [30 g for 11 ms](https://www.elecrow.com/download/product/DLP33050B/5.0inch_Specification.pdf) or 60 g for 6 ms; ours has no published test. A test only says that they survive at least that much. **Foam under them doesn't help:** to feel less than 40 g, an eye would have to move about 14 mm on its foam in a typical fall and 30 mm in a hard one. Foam with less room makes it worse, up to 1.5 times, because the eye bounces on it. So screwed on firmly is right, and the thin foam ring in front only keeps the glass off hard edges.

**Where the floor hits,** and what each place takes in careful numbers until a point is over its strength:

| Place | Of 88 falls | Takes | Took in v4.4 |
|---|---|---|---|
| Low front corner of the hood, beside the chin | 38 | 258 N | 187 N |
| **Antenna hub, resting on the ring of the back shell** | 22 | 252 N | 204 N |
| Rear corner | 16 | 244 N | 204 N |
| Front upper corner, also used for getting up | 8 | 248 N | 223 N |
| High side corner | 2 | 146 N | 140 N |
| Low side corner | 2 | 205 N | 192 N |

The floor pushes with 330 N in a typical fall and 450 N in a bad one.

**What makes the difference,** all inside, about 8 g: solid blocks in the hood's front corners, ten soft TPU washers under the screws of hood and back, cones at the deck's front posts, and only 0.3 mm between each antenna hub and a ring on the back shell that catches it, so that the small servo's shaft doesn't have to.

**A rubber chin?** No. A strip of TPU on the black floor's front edge, 1 mm proud, changed nothing worth having in an older count: 51% of the falls instead of 52%. The white corner beside it lands too.

**Tougher covers?** Polymaker PolyMax PC White ([0.75 kg, $39](https://www.matterhackers.com/store/l/polymaker-polymax-pc-filament-075kg/sk/MYKC5KX6)) makes the cracks shorter and, by the maker's numbers, rarer. Against it: it wants [70 to 100 °C around it](https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/polycarbonate/polymax-tm-pc) while printing, which a closed printer without a heater (45 to 60 °C) doesn't reach, and [owners report bad warping of large PC parts](https://forum.bambulab.com/t/warping-with-pc-on-p1s/210869) there. Its white is a little darker and grayer (the maker says #DDD7D3, our ASA measures #EBE7E4), so hood and back should both be PC. The two are about 17 g heavier and tired fastest in the one test we found. The thicker ASA of v4.6 already does more than PC did in v4.4, so start with ASA.

**No thick pad on the brow.** The hood gives by itself, about 40 N per mm, and 6 mm of soft TPU is far stiffer (about 350 N per mm).

**Getting up** pushes with about 65 N in the middle case and 170 N in 1 of 10, on the front upper corners. The careful margin is 2.7 in the middle case. In 1 of 88 get-ups the deck gets a crack, by the careful numbers and by the maker's, on a rug in none. This counts everything after he starts to get up, so also tipping over again.

**Scuffing.** Each get-up rubs the front corners with about 0.1 J, each fall some place with about 0.4 J. Indoors, 300 get-ups leave a matte spot: printed ABS on something smooth loses [about 0.0003 mm³ per J](https://eprints.whiterose.ac.uk/id/eprint/195418/7/Impact%20of%20processing%20defects%20on%20microstructure%2C%20surface%20quality%2C%20and%20tribological%20performance%20in%203D%20printed%20polymers%20.pdf). On something like fresh sandpaper it loses [about 1.6 mm³ per J](https://pmc.ncbi.nlm.nih.gov/articles/PMC11548368/), which would take 2 mm off the corner, of 3.7 mm of plastic there. Concrete lies in between. So no wear part: a scuffed corner is part of his character, and a new hood is cheap.

## Screws
Holes, bosses and gaps are in [`design_rules.py`](design_rules.py). What they hold:

| | Holds | Plan with |
|---|---|---|
| M3 x 5.7 insert, 1.6 mm of wall round it | [1,775 N in PLA](https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive), [1,167 N in PETG](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment). No test found for ASA or carbon nylon | 500 N |
| The same in a boss that stands up on the printer | It splits between layers at [55 to 70%](https://link.springer.com/article/10.1007/s40194-023-01610-7) of that | 300 N |

Largest pulls, in falls: `trunk_bottom`'s four screws up to 320 N and 180 N sideways each, `bearing_mount`'s two up to 100 N and 130 N. The left knee's horn screws take up to 630 N sideways each in a 20 cm drop, the two into the leg spacer 570 N.

## Our parts, weakest first
**18 of 20 parts hold their loads. The turn link and the right neck plate are being strengthened.** That's with head v4.13, get-up v4 and every printed part as heavy as a slicer counts it. Neck and head together weigh 1,099 g.

This morning's first table was wrong: the program averaged the stress over too much plastic where its mesh was coarse, and next to screws its answer depended on the mesh. The corrected one found five parts too weak: hip bracket v1.3, both links and the left plate of the neck, and the front deck. They have become stronger since. [How far to trust it](#how-far-to-trust-strengthpy) says how the program is tested now.

Judged on the evening of 30 December with the loads above, printed solid. The number is how many times the load the part holds. Bold is the case that decides.

**What this table can miss:** it's made from the hardest moments of all runs, and that's a selection. Back cage, turn link, right neck plate and nod link were also judged in the falls with the largest loads one by one, as they happened and as if he fell to the other side. Two came out weaker that way, by up to 5%. All the others are being checked like that now.

| Part | Plastic | Ordinary step, needs 1.3 | Hardest of walking, 2 | Getting up, 2 | Blocked servo, 1.5 | Fall, 1.5 | 10 cm drop, a wish |
|---|---|---|---|---|---|---|---|
| Turn link v2.5, `turn_link` | PA612-CF15 | 8.21 | 9.57 | 2.90 | 3.63 | **1.45, short** | 1.90 |
| Right neck plate v2.2, `neck_right_plate` | PA612-CF15 | 8.56 | 6.20 | 3.06 | 1.90 | **1.50, short** | 2.35 |
| Inner thigh plate, `right_thigh_inner_plate` | PA612-CF15 | 2.58 | 4.81 | 3.32 | 5.87 | **1.56** | 1.40 |
| Nod link v2.2, `nod_link` | PA612-CF15 | 6.60 | 6.32 | 2.77 | 1.94 | **1.56** | 2.15 |
| Outer shin plate, `right_shin_plate` | PA612-CF15 | 3.06 | 4.37 | 3.33 | 3.56 | **1.59** | 1.58 |
| Back cage of inner frame v1.7, `trunk_top_back` | ASA | 8.94 | 22.9 | 3.60 | - | **1.67** | 6.81 |
| Hip bracket v1.5, `left_hip_bracket` | PA612-CF15 | 2.72 | **2.14** | 2.51 | 1.96 | 1.69 | 1.10 |
| Battery cradle v3.3, `battery_cradle` | ASA | 17.0 | 30.1 | 3.87 | - | **1.71** | 9.12 |
| Front deck and neck plate of inner frame v1.7, `trunk_top` | PA612-CF15 | 5.87 | 6.15 | 3.76 | 2.48 | **1.83** | 2.35 |
| Left neck plate v2.2, `neck_left_plate` | PA612-CF15 | 5.95 | 7.78 | 3.28 | 2.18 | **1.85** | 2.26 |
| Lower hip block v2.1, `left_hip_lower` | PA612-CF15 | 4.26 | 7.81 | 3.78 | 3.82 | **1.86** | 2.46 |
| Head servo holder v2.4, `head_servo_mount` | PA612-CF15 | 12.7 | 20.0 | 3.78 | 2.99 | **1.94** | 2.06 |
| Hip carrier v1.5, `trunk_bottom` | PA612-CF15 | 3.78 | 9.63 | 5.14 | 4.52 | **2.42** | 2.88 |
| Outer thigh plate, `right_thigh_outer_plate` | PA612-CF15 | 2.89 | 4.85 | 4.35 | 4.62 | **2.45** | 2.12 |
| Foot plate, `right_foot_plate` | PA612-CF15 | 3.22 | 5.08 | 4.94 | 3.32 | **2.79** | 1.35 |
| Inner shin plate, `right_shin_inner_plate` | PA612-CF15 | 2.74 | **3.71** | 5.15 | 6.26 | 2.90 | 1.35 |
| Bearing holder in the head, `bearing_mount`, head v4.11 | ASA | 21.2 | 20.9 | 8.31 | 5.64 | **2.93** | 4.58 |
| Upper hip block v3.1, `left_hip_upper` | PA612-CF15 | 9.33 | 8.96 | 4.48 | 3.86 | **3.19** | 4.99 |
| Inner foot arm, `right_foot_inner_arm` | PA612-CF15 | 3.87 | 5.71 | 6.28 | 5.47 | **3.39** | 1.87 |
| Outer foot arm, `right_foot_outer_arm` | PA612-CF15 | 12.6 | 18.3 | 8.58 | 7.25 | **6.36** | 4.30 |

- **The turn link is short in 4 of 160 falls,** 1.45 instead of 1.5, at the edge of the tilt servo's lower horn screw. **The right neck plate** is at its limit, at the rear case screw of the nod servo. Neither would break, but they have no reserve left. Nod link, inner thigh plate and outer shin plate have little more, so neck and head shouldn't get any heavier.
- **The back cage had been short.** With the robot's true weights, that of inner frame v1.6 held only 1.1 in one of 100 falls: he lands hard on one side of his tail, and the battery behind the cage's feet turns its cradle sideways. In v1.7 two more screws on each side hold the feet in the deck's walls. The same fall is still the hardest of 441, and it was judged to both sides.
- **The hip bracket carries the most in everyday life too,** and not just in rare falls. In v1.3 the pull went round the hollow corner on top of its rear arm, beside the servo's plugs, and tore at the layers there: 1.88 when he gets up, too little. With a rounder corner v1.4 and v1.5 hold 2.51, and with get-up v4 the hardest walking decides instead, with 2.15.
- **The battery stays in.** The bar behind it, 7 g of carbon nylon, holds 2.3 times the 220 N with which the battery pushes backward in the hardest of all falls, and 1.7 times if it pressed only on the bar's middle (`uv run battery_bar.py`). An earlier 2.9 here was for the bar's shape of the day before. The cradle around it holds 1.71.
- **In the neck, falls decide,** because the whole head hangs on it. Before v2.2 its parts held only 1.1 to 1.5 of the 1.5 they need. The servo's free horn turns without holding anything, so all that twists the head goes through the driving one. The calculation counts that right since v2.2.
- Tight screws don't make the back cage much stronger: pressed together, cage and deck hold only about a quarter of the battery's pull by friction. How well the plastic holds under the heads of its four side screws was only worked out by hand.
- Two recordings of the same robot differ by up to 30% in the hardest moment, and two meshes of the same part by up to 5%, so don't read much into the second digit.

## How far to trust strength.py
| Test | Result |
|---|---|
| A held beam, against the textbook | Bends and stress within 4% |
| A plate with a hole and a bar with a shoulder, each on three meshes from 6 to 1.6 mm | Within 5% of the formulas |
| A beam on a screw, on three meshes | Bends as the textbook says, within 5%. Right beside the screw's head all three agree within 3%, an eighth above the plain formula, which knows no head |
| A sharp corner on a coarse mesh | Looked 24% stronger than it is. So the program now makes the mesh fine by itself wherever a part comes near its limit, and then it's within 5% of a mesh that is fine everywhere |
| An L on two screws that can lift and pry, against CalculiX, another solver | Screw pull and corner stress within 8%. The usual sum by hand gives half the pull |
| [Polymaker's printed ASA bars](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf) | They broke at 73 MPa in bending and 44 in tension. The tool says broken in between, so it errs on the safe side |
| A 1.2 mm thin shin plate | Caught |
| A beam under a stop that it touches at once, halfway or never | The stop takes what the textbook says, within 5% |
| A bearing pushed 1 mm off the middle of its wall, against the usual cosine and straight-line pressure by hand | Within 10 and 15% |
| Three bearing rings with 0.4 mm steps in height, against bending by hand | Within 12% in the arm. The peak changes less than 20% a step |

**Against real robots:** the original head of the Open Duck Mini, already in our simulator, judged in the same way as one piece of PLA (2 loops, 25% infill, more than [its guide](https://github.com/apirrone/Open_Duck_Mini/blob/b23317a485b3cec7d8417f352478778b3475173c/docs/print_guide.md) asks for). When it hits at 1.5 m/s, its margin is 0.8 to 1.4 depending on the corner. So the tool expects cracks in some falls, not in all. Reports are rare: one builder's robot tipped over backward with ["a sickening crack"](https://note.com/big_buddha0794/n/n3a416264f9fe) and [major damage](https://note.com/big_buddha0794/n/nccdcb712a715), without saying which part, and another writes that the head [is slightly damaged and needs reprinting](https://github.com/seanmayer/open-duck-mini-build), without saying why. Nothing in the project's own issues. That fits the tool, but it is far too little to prove it.

What it leaves out:
- **It assumes loose screws.** Tight ones also hold by friction, so real joints do better, until the plastic creeps.
- **It judges the stress 0.35 mm under the surface,** because printed plastic doesn't break at the first sharp point. Tests on notched prints put that depth anywhere from [0.14 to 0.22 mm](https://pmc.ncbi.nlm.nih.gov/articles/PMC7660081/) to about [2 mm](https://eprints.whiterose.ac.uk/id/eprint/160440/).
- Right at a screw or bearing (within 1 mm) it doesn't judge. Follow the hole and wall sizes there.
- It knows nothing about blows that shatter, bad prints or creep.

## What stays unknown
Nobody breaks parts to find out, so this is what we don't know, and what to do about it:
1. **How strong the layers are.** The biggest unknown: makers measure 11 to 32 MPa for ASA. If a part splits between its layers, our numbers were too kind: print it again, thicker at that place.
2. **How hard an insert can be pulled out.** If one comes loose, print that part again.
3. **Whether the shin plates tire.** Look for white lines at their screws and edges when you look at the knee cables, about every 20 hours of walking.
