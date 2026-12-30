# How strong the printed parts must be

Where [FRAME.md](../body/design/FRAME.md) says something else about loads or plastic, this page counts: it is newer. Every number here comes from our simulation, a calculation or a named source. **Nothing has been tested on a real print yet.** The three tests at the end settle what a computer can't.

| File | What it holds |
|---|---|
| [`loads.py`](loads.py), `loads.json` | What pushes and bends every joint and shell part, as data. `python loads.py` prints it all |
| [`frame_parts.py`](frame_parts.py) | The screws, horns and bearings of every frame part, and which joint's load goes through each |
| [`strength.py`](strength.py) | Checks a part against all of it |
| [`test_strength.py`](test_strength.py), [`test_loads.py`](test_loads.py) | Check the checker |

## Check a part
Draw it in robot coordinates with the screws of [FRAME.md](../body/design/FRAME.md), then:

```
uv run strength.py right_shin_inner_plate --shape mine.step --material PA-CF,ASA
uv run strength.py --today --stock --material ASA,PA-CF      every part we have now (about 40 minutes)
```

It prints a margin for each case, the weakest spot, how far the part bends and the pull on every screw, and saves a picture. A part is good when every line says OK. If you move a screw, move it in `frame_parts.py` too. The first run needs `uv run design.py` in `hardware/body/design`.

## The short answer
- **Shell: ASA. Frame: nylon with carbon fiber (PA612-CF15). Soles: hollow, of soft TPU (85A).** Not PLA: it is almost gone at 60 °C, and the servos get that hot.
- **For the leg plates, ordinary walking decides, not falls.** They are bent hard at every step, 7,200 times an hour, and ASA tires. A solid 6 mm left shin plate in ASA has less than half of what it needs. In carbon nylon it passes every case.
- **For the trunk, falls decide.** `trunk_bottom` just passes in ASA and has 1.7 times what it needs in carbon nylon.

**Still open on 29 December:** the ranking of today's stock parts, `trunk_top_front` with thicker neck walls, and a better `trunk_top_back`. Use the stress table below until then.

## Loads
766 simulated runs with the new head (732 g) and 60% servo force for getting up: 52 walks in all directions, 200 shoves, 400 falls with 389 get-ups, 100 drops. Force in N, then bending and twisting together in N·m, at the drive horn. The ordinary step is the middle of all walks, the rest are the 99% values. `loads.json` has the worst moments in full.

| Joint | Ordinary step | Hardest of walking and shoves | Getting up | Falling | Dropped 10 cm | Dropped 20 cm |
|---|---|---|---|---|---|---|
| Hip yaw | 87, 2.6 | 114, 3.9 | 122, 5.1 | 392, 12.2 | 302, 7.3 | 390, 8.6 |
| Hip roll | 90, 4.7 | 118, 6.2 | 128, 4.7 | 406, 10.4 | 311, 10.9 | 401, 14.6 |
| Hip pitch | 93, 3.9 | 120, 5.9 | 137, 5.0 | 413, 17.7 | 319, 19.3 | 404, 26.8 |
| Knee | 104, 4.7 | 143, 6.8 | 101, 5.5 | 226, 9.2 | 319, 15.9 | 426, 22.3 |
| Ankle | 130, 3.8 | 203, 5.8 | 141, 4.3 | 321, 7.0 | 391, 10.0 | 508, 13.4 |
| Neck pitch | 46, 3.7 | 56, 4.8 | 141, 8.9 | 202, 11.8 | 177, 9.8 | 274, 13.1 |
| Head pitch | 42, 2.3 | 51, 2.9 | 148, 4.5 | 254, 7.6 | 160, 6.1 | 249, 8.4 |
| Head yaw | 41, 1.0 | 50, 1.7 | 158, 9.4 | 271, 12.5 | 157, 8.5 | 244, 8.7 |
| Head roll | 37, 1.4 | 45, 2.4 | 300, 8.3 | 381, 14.0 | 237, 9.4 | 330, 12.0 |

- A blocked servo pushes with at most 3.09 N·m on a full battery (30 kg·cm at 12 V on its datasheet). A hard landing twists a joint several times harder than that, because the motor's spinning rotor is geared 345 to 1. Past some point the servo's gears give first. Nobody publishes where.
- Peaks in the joints last 10 to 40 ms, on the shell 2 to 4 ms.
- Walking is 7,200 steps an hour for each leg, so a million steps are about 140 hours.

**The floor's push on the shell**, middle / 99% / worst, in N:

| Part | Getting up | Falling |
|---|---|---|
| `head_hood` | 170 / 852 / 935, in 91% of get-ups | 509 / 1,550 / 2,010 |
| Black corner pads | 138 / 515 / 533 | 287 / 1,210 / 1,220 |
| Antenna hubs | 54 / 162 / 165 | 679 / 1,410 / 1,760 |
| `trunk_tail` | 29 / 139 / 172 | 556 / 989 / 1,040 |
| `head_cowl` | 168 / 266 / 325 | 275 / 697 / 761 |
| Thigh shells | 41 / 130 / 138 | 225 / 486 / 506 |

### How sure
The loads depend on how much things give, and that is partly assumed. The same falls and walks again with other guesses, compared with the table:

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
| Blocked servo, falls, 10 cm drop | 1.5 | Rare, and the loads are uncertain |
| 20 cm drop | 1 | May bend, must not break |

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

- PETG softens at about 70 °C and PC tired fastest of all in the one test we found, so neither.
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

> **Numbers from before 16:25 on 29 December were wrong for parts with a bearing.** `strength.py` put all of a bearing's push at one height and came out far too low. This table is redone with the fixed tool. `trunk_top_front` and `trunk_top_back` are still from before; they have no bearing, but their screw holes changed a little.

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

**Shell panels** in ASA at 40 °C, 60 x 60 mm, pushed on a 10 mm spot:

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
- **Inside corners:** 2 mm radius on a 3 mm wall holds 15% more than a sharp corner, 4 mm 21%. Use 2 or more everywhere, 3 to 4 at the root of arms.
- **Ribs beat thickness on panels:** at the same weight, ribs hold 40% more than a flat 4 mm. On the shin plate they don't help, because the horn's four screws are its weak spot.
- **Width beats thickness** in plates bent in their own plane, as the shin plates are: strength grows with the square of the width.
- **Hollow is fine:** `trunk_bottom`'s column with 4 mm walls is about 5% weaker than a solid one and 24 g lighter. Its weak spot is the top of the column at the screws, at z 38, not the bearing rings.
- **Hang loads beside or under their screws, never above:** put `trunk_top_back`'s lower screws at the height of the shelf.
- **No thick pad on the brow.** This page used to ask for 5 to 6 mm of TPU there. That was wrong: it assumed a stiff head. The hood itself is springier (30 to 60 N/mm) than 6 mm of soft TPU (about 350 N/mm), so by hand the pad takes only about 15% off the push. See [The new head](#the-new-head).

## The new head
**Not strong enough for falls yet, work in progress on 29 December.** As drawn in `new_head.py` (cfb202e), solved as five separate parts with real screws and faces that only push, in ASA:

| Where it lands | Takes | In how many of 72 falls on its front |
|---|---|---|
| Low front corner, beside the chin | 150 N | 33 |
| High side corner | 100 N | 22 |
| Front upper corner, also used for getting up | 200 N | 11 |
| Low side corner | 200 N | 6 |

On a hard floor these falls hit the hood with 250 N in the middle case and 440 N at 90%. So the middle fall has a margin of 0.77, where 1.5 is the goal.

## Screws
Holes, bosses and gaps are in [`design_rules.py`](design_rules.py). What they hold:

| | Holds | Plan with |
|---|---|---|
| M3 x 5.7 insert, 1.6 mm of wall round it | [1,775 N in PLA](https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive), [1,167 N in PETG](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment). No test found for ASA or carbon nylon | 500 N |
| The same in a boss that stands up on the printer | It splits between layers at [55 to 70%](https://link.springer.com/article/10.1007/s40194-023-01610-7) of that | 300 N |

Largest pulls, in falls: `trunk_bottom`'s four screws up to 320 N and 180 N sideways each, `bearing_mount`'s two up to 100 N and 130 N. The left knee's horn screws take up to 630 N sideways each in a 20 cm drop, the two into the leg spacer 570 N.

## Today's parts, weakest first

> The first numbers here were far too low because of the same mistake, so they are gone until they are redone.
| Part | Reaches, in ASA | In PA612-CF15 | Weakest in |
|---|---|---|---|
| `trunk_bottom` | being redone | | |
| `bearing_mount` | being redone | | |

The other four and the stock parts are being checked now.

## How far to trust strength.py
| Test | Result |
|---|---|
| A held beam, against the textbook | Bends and stress within 4% |
| A plate with a hole, on two meshes | Within 5% of the formula |
| An L on two screws that can lift and pry, against CalculiX, another solver | Screw pull and corner stress within 8%. The usual sum by hand gives half the pull |
| [Polymaker's printed ASA bars](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf) | They broke at 73 MPa in bending and 44 in tension. The tool says broken in between, so it errs on the safe side |
| A 1.2 mm thin shin plate | Caught |
| A bearing pushed 1 mm off the middle of its wall, against the usual cosine and straight-line pressure by hand | Within 10 and 15% |
| Three bearing rings with 0.4 mm steps in height, against bending by hand | Within 12% in the arm. The peak changes less than 20% a step |

What it leaves out:
- **It assumes loose screws.** Tight ones also hold by friction, so real joints do better, until the plastic creeps.
- **It judges the stress 0.35 mm under the surface,** because printed plastic doesn't break at the first sharp point. Tests on notched prints put that depth anywhere from [0.14 to 0.22 mm](https://pmc.ncbi.nlm.nih.gov/articles/PMC7660081/) to about [2 mm](https://eprints.whiterose.ac.uk/id/eprint/160440/).
- Right at a screw or bearing (within 1 mm) it doesn't judge. Follow the hole and wall sizes there.
- It knows nothing about blows that shatter, bad prints or creep.

## What only a test can settle
1. **Layers:** print five 10 x 4 mm bars standing up in each plastic, and hang weight on them until they break. This is the biggest unknown: makers measure 11 to 32 MPa for ASA.
2. **An insert** pulled out of an ASA and a carbon nylon boss, standing and lying.
3. **One shin plate** in the final shape on a real knee servo, clamped below: hang 4.5 N·m on it, then run the servo back and forth against a spring overnight. Look for white lines at the screws and the edges.
