# How strong the printed parts must be

Where [FRAME.md](../body/design/FRAME.md) says something else about loads or plastic, this page counts: it is newer. Every number here comes from our simulation, a calculation or a named source. **Nothing has been tested on a real print yet.** The three tests at the end settle what a computer can't.

| File | What it holds |
|---|---|
| [`loads.py`](loads.py), `loads.json` | What pushes and bends every joint and shell part, as data. `python loads.py` prints it all, `python loads.py short` the table below |
| [`frame_parts.py`](frame_parts.py) | The screws, horns and bearings of every frame part, and which joint's load goes through each |
| [`strength.py`](strength.py) | Checks a part against all of it |
| [`quick_strength.py`](quick_strength.py) | Compares several shapes of a part quickly, in its worst moments only |
| [`stress_pictures.py`](stress_pictures.py) | Close-ups of a part's weakest places, with the screws that cause them |
| [`worst_falls.py`](worst_falls.py) | The hardest single falls, get-ups and walks for a part, to both sides, and every weak place in them. Every verdict comes from it |
| [`cover_falls.py`](../../training/cover_falls.py) | How hard the floor hits the trunk's covers when they are softer, stiffer or sit farther in |
| [`soft_hub.py`](../../training/soft_hub.py) | What the neck gets in a fall if the antennas' hubs had a soft cap. Tried, not used |
| [`battery_bar.py`](battery_bar.py) | Whether the bar behind the battery holds |
| [`check_sides.py`](check_sides.py) | Compares left and right of a part that is the same on both sides |
| [`tight_screws.py`](tight_screws.py) | What tight screws change, for the two links in the neck |
| [`judge_frame.py`](judge_frame.py) | Does everything on this page for the whole frame, in one command |
| [`fetch_falls.py`](fetch_falls.py) | Gets the falls that every part is judged on. `judge_frame.py` does it by itself |
| [`head_falls.py`](head_falls.py) | How often a fall cracks the head and what goes first, see [The new head](#the-new-head) |
| [`test_strength.py`](test_strength.py), [`test_loads.py`](test_loads.py) | Check the checker |

## Check the whole frame
```
uv run judge_frame.py
```

If the robot, its walk or its sole has changed, this records the loads again. Parts that reach less than 3 mm farther don't count for that, and neither does a little weight: up to 100 g in the trunk, 50 g in head and neck, 40 g in a thigh with its hip, 20 g in a foot with its shin. If more has changed, it first tries a quarter of the runs (`measure_loads.py compare`), and records again only if they bend a joint more than 10% harder. In the hardest 1% of get-ups 40% is allowed, because two halves of the same recording already differ by that much there. Then it draws every part of ours, checks it and prints a table with "passes" or "short". Stop it whenever you like, it goes on where it was. All of it takes two to three hours on 4 processors. `--minutes 10` stops by itself, `--same-loads trunk_top` checks one part with the loads we have, and `--table` shows what has been found so far.

**What it judges.** Every single walk, get-up and fall of both recordings, 2,078 of them, each as it happened and mirrored: he may fall the same way to his other side, and the parts of body, neck and head aren't the same on both. For a leg, mirrored means what the other leg got. In walks and get-ups the hardest one decides. In falls 99 of 100 have to stay above 1.5, and the hardest one above 1.2. The table has both numbers and names the hardest one and its side, such as "fall 150, mirrored". That is the only verdict. `loads.json` has just a selection of the hardest moments, as they happened, and by that alone the turn link once seemed to hold 1.52 in the hardest fall while it had 1.45.

The single events are in `_out/single_events.json`, which `measure_loads.py` writes. All recordings count together: a new one moves the older one into `_out/earlier`, and the name of the file there says which it is, as in "fall 366 of the night". A new recording should draw other falls, with another `seed` in `MANY`.

**The 857 falls of 31 December are the fixed set** that every change of a frame part is judged on, each to both sides. There will be a new recording only when walk or get-up change, or his weight by more than that, and then it's added to them. Every new draw finds a new hardest fall, so otherwise the parts would never be finished.

They are too large for the repo, twice 50 MB, so they lie in the release [falls-3](https://github.com/GrayM8/bob-the-duck/releases/tag/falls-3). Don't use the older ones any more: falls-2 has the robot without the soft strip at his back, and in falls-1 the covers hit up to twice too hard. `judge_frame.py` gets them from there when they are missing, and so does [`fetch_falls.py`](fetch_falls.py), which also checks that they are the right ones. Without them `--same-loads` says "ONLY A SELECTION" and gives no verdict.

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

1. Solve it with `strength.py ... --keep`, or `judge_frame.py --keep PART`. Then `uv run stress_pictures.py right_shin_inner_plate` shows its weakest places from near, how the plastic is pulled there and which screw does it. `uv run worst_falls.py right_shin_inner_plate` lists every weak place in the hardest falls. Strengthen all of them at once: whoever rounds off only the weakest finds the next one beside it.
2. Draw a few changes and compare them: `uv run quick_strength.py right_shin_inner_plate thicker.step rounder.step`. That takes a minute or two for each, and with small changes the numbers come close to the full ones: within 2% for the hip bracket and the left neck plate.
3. Judge the best one in full with `strength.py`.

## The short answer
- **Shell: ASA. Frame: nylon with carbon fiber (PA612-CF15). Soles: hollow, of soft TPU (85A).** Not PLA: it is almost gone at 60 °C, and the servos get that hot.
- **For the leg plates, ordinary walking decides, not falls.** They are bent hard at every step, 7,200 times an hour, and ASA tires. A solid 6 mm left shin plate in ASA has less than half of what it needs. In carbon nylon it passes every case.
- **For the trunk, falls decide.** The back cage and the cradle are ASA, because they are round the battery, the front deck and the hip carrier are carbon nylon. A soft black strip along the rear belly's back edge takes the worst out of the hits from behind.

**All numbers are from the evening of 31 December,** with head v4.14, inner frame v1.9, body v4.1 with its soft strip, walk v3.2, get-up v4, the corrected force of sole v2.1 and every part at its true weight. [Our parts, weakest first](#our-parts-weakest-first) has all of them.

## Loads
766 simulated runs with the robot of 31 December: head v4.14, inner frame v1.9, body v4.1, walk v3.2, get-up v4, sole v2.1, 3.34 kg, servos that let go in a fall, a head that gives like the calculated one, and the trunk's covers twice as stiff as calculated. Walks in all directions, 200 shoves, 427 falls with 375 get-ups, 100 drops. Force in N, then bending and twisting together in N·m, at the drive horn. The ordinary step is the middle of all walks, the rest are the 99% values. `loads.json` has the worst moments in full.

| Joint | Ordinary step | Hardest of walking and shoves | Getting up | Falling | Dropped 10 cm | Dropped 20 cm |
|---|---|---|---|---|---|---|
| Hip yaw | 49, 2.6 | 109, 4.5 | 157, 6.7 | 328, 12.3 | 355, 10.3 | 458, 13.0 |
| Hip roll | 51, 2.9 | 113, 5.4 | 163, 5.8 | 340, 9.6 | 366, 13.9 | 472, 18.2 |
| Hip pitch | 53, 4.9 | 117, 8.2 | 171, 5.8 | 349, 15.0 | 377, 23.5 | 485, 30.5 |
| Knee | 56, 4.0 | 122, 8.5 | 74, 4.3 | 166, 10.5 | 387, 19.9 | 496, 26.4 |
| Ankle | 58, 2.7 | 125, 5.1 | 114, 3.6 | 194, 6.8 | 404, 13.1 | 498, 16.8 |
| Neck pitch | 26, 1.6 | 52, 4.1 | 74, 5.7 | 210, 12.4 | 228, 12.9 | 320, 16.5 |
| Head pitch | 23, 1.2 | 47, 3.0 | 83, 5.2 | 223, 9.6 | 207, 8.4 | 293, 10.8 |
| Head yaw | 22, 0.8 | 45, 2.5 | 90, 7.0 | 232, 14.0 | 195, 8.9 | 276, 12.9 |
| Head roll | 19, 0.8 | 39, 2.2 | 103, 5.4 | 256, 13.8 | 183, 10.5 | 243, 11.2 |

- A blocked servo pushes with at most 3.09 N·m on a full battery (30 kg·cm at 12 V on its datasheet). A hard landing twists a joint several times harder than that, because the motor's spinning rotor is geared 345 to 1. Past some point the servo's gears give first. Nobody publishes where.
- Peaks in the joints last 10 to 40 ms, on the shell 2 to 4 ms.
- Walking is 7,200 steps an hour for each leg, so a million steps are about 140 hours.
- **The two recordings have different shoves,** and otherwise the same robot. In falls every joint bends within 12% in the hardest 1%, in get-ups within 11%. So the hardest 1% can be repeated. The single hardest moment can't: there it's up to 31%.
- **Now and then a get-up bends the neck five times as hard as the usual one,** 8 of 751 in falls-2 and 2 of 746 in falls-3, because he comes down on his head once more. In a small sample they weigh too much: `measure_loads.py compare` once found the neck 1.44 times as hard because of two of them, where 1.4 is allowed. In the full recording of that time it was 1.02.
- **Two mistakes are fixed:** the simulation took the new head's thin antennas for steel rods, and the head for 3 to 12 times as stiff as it is. In falls that put up to 800 N into the neck's joints. Now it is 293 N at most, in the hardest of 857 falls. `test_nothing_thin_holds_him_up` in `training/test_sim.py` looks for the first kind.

**The floor's push on the shell**, middle / 99% / worst, in N:

| Part | Getting up | Falling |
|---|---|---|
| `head_hood` | 49 / 164 / 590 | 228 / 655 / 874 |
| `trunk_tail` | 51 / 354 / 383 | 412 / 1,310 / 1,550 |
| `pan_edge`, the soft strip on the rear belly | 84 / 180 / 181 | 401 / 679 / 755 |
| `trunk_front` | 18 / 80 / 86 | 69 / 375 / 840 |
| Hip caps | 66 / 211 / 224 | 248 / 426 / 448 |
| Antenna hubs | 41 / 116 / 134 | 56 / 658 / 709 |
| Thigh shells | 39 / 177 / 184 | 206 / 380 / 399 |

### Every way a force gets into him
Until 31 December the floor's hits on tail, latch and belly were missing from the loads of the trunk's parts. Only the battery's own weight was in them, a fifth of it. Here is every way we know, with the hardest push of all runs, what carries it, and in which number it is.

| Where it gets in | Hardest push | Which of our parts carry it | In the table of our parts? |
|---|---|---|---|
| Floor on the soles, from walking to drops | 371 N | Foot plate and arms, all leg parts, hips, hip carrier | Yes |
| Floor on toe caps and foot covers | 377 N | The same | Yes, but at the foot's middle and not at the spot that is hit, a few cm away |
| Floor on hip caps, thigh and knee covers | 477 N | Thigh plates, hip bracket | Yes. They are fastened over the hip's and the knee's axis, so the push goes straight into the joint. We count it the harder way, across the plates |
| Floor on the head: hood, back, face, chin | 874 N | Head servo holder, bearing holder, neck links and plates | Yes, all of it. What the covers themselves take: [The new head](#the-new-head) |
| Floor on the antennas | 744 N | The same | Yes. The rod bends out of the way, but the hub rests on the back of the head, and that can pass on up to about 600 N before it cracks through. A softer hub [doesn't spare the neck](#our-parts-weakest-first) |
| **Floor on the tail** | 1,550 N | Front deck and hip carrier, a little the back cage | **Yes, since 31 December.** The catch sits 2.5 mm behind the tail's face and never touches the floor |
| **Floor on the rear belly** | 929 N | Hip carrier and front deck | **Yes, since 31 December** |
| **Floor on chest and front belly** | 861 N | Front deck, hip carrier | **Yes, since 31 December** |
| Battery, cradle, charging jack and button, shaken | 257 N | Cradle, battery bar, back cage, front deck | Yes |
| Servos, blocked by something | 3.09 N·m | Every part between two servos | Yes, "Blocked servo" |
| Power board and motion sensor, shaken | about 60 N | Back cage | No: a sixth of the battery's push, and right beside the deck |
| A hand that lifts him by body, head or one leg | 97 N, three times his weight | Middle cover and deck, neck, or a leg | No: in a fall every one of them gets more than twice as much |
| A hand that pushes the button, plugs in the charger or changes the battery | about 50 N | Cradle, battery bar | No: a seventh of the battery's push |
| Wires that pull | about 10 N, then the plug comes out | Cradle, cage, neck links | No: too little |
| Walking into a wall or a chair leg | less than in a fall | Head, feet | No: he walks at up to 0.3 m/s and falls at 1.6 |
| Falling onto an edge, a step or something small | unknown | Covers first, then the same parts | No. All falls are on a flat, hard floor. An edge hits a smaller spot, so covers break sooner |
| Dropped from more than 20 cm, thrown, stepped on | unknown | Everything | No: that isn't normal use |

- **How a hit on the back spreads:** tail, middle and rear belly lean on each other and on the frame at 21 places. `SHARES` in `loads.py` has what each place gets, with the covers as one piece, from [`cover_break.py`](cover_break.py) with large bends. Most goes into the roof of the front deck, in carbon nylon. **When tail and rear belly are hit at the same moment, they pull harder at the hooks of the front deck** than one after the other. **A hit on the belly from below pulls at one hook.** So these cases have shares of their own. The belly pushes on the hip carrier's back with two feet 18 mm apart, and which one gets more depends on hardly anything, so every hit counts both ways round. Between the belly's feet and the hip carrier there can be 0 to 0.7 mm of air. With much of it the belly's screw gets most of the push instead, so every fall is judged both ways and the harder one counts. The battery keeps its room: in the falls of 30 December, floor and roof of the cradle came at most 0.23 mm closer, and it has 1.48 mm of air.
- **The covers' softness decides how hard the floor hits,** and it's only calculated. So the covers of the trunk are twice as stiff in the recording as `strength.py` says. With half the stiffness a hit is about 30% smaller. **Each cover is one spring, however many of its points touch.** Until the afternoon of 31 December every point was a spring of its own, so a cover that landed flat hit twice too hard, and one that landed on its edge about 1.4 times, and the simulator's own floor pushed back as well. `test_cover_hits.py` in `training/` drops each of them flat, on an edge and on a corner, and compares the peak with the formula √(k m) v. `uv run cover_falls.py` in `training/` tries other covers: softer, farther in, or with a soft edge.
- **The covers themselves crack at 400 to 500 N,** so in the hardest falls. **That doesn't spare the frame:** the plastic behind the crack goes on pushing, so we count as if they stayed whole.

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
| Blocked servo | 1.5 | Rare |
| Falls | 1.5 in 99 of 100, and 1.2 in the hardest one of all | Rare, and the loads are uncertain. The hardest of 900 falls is a lottery: each new recording draws another one, up to 30% harder or softer. So it alone doesn't decide, or we'd strengthen some part after every recording |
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

Largest pulls, in falls: `trunk_bottom`'s two rear screws up to 359 N and 126 N sideways each, its front ones half of that, `bearing_mount`'s two up to 78 N and 127 N sideways each, and the turn link's four in the tilt servo's horn up to 607 N and 352 N sideways. The insert for the tail's screw in the back cage gets up to 120 N, well below the 300 we plan with. In a 20 cm drop the knee's horn screws take up to 930 N sideways each, and the two into the leg spacer 813 N.

## Our parts, weakest first
**All 20 hold, the front deck only just.** It holds 1.20 in the hardest moment we found, and 1.2 is what we ask for. A finer mesh may still take 1 to 3% off, which would leave 1.16 to 1.19. So it keeps about a sixth in reserve before it cracks, with careful numbers for the plastic. From here on a part only changes when a real printed one shows something.

The table was judged in the night to January 1, 2027: head v4.14, inner frame v1.9 with front deck v1.10, hip bracket v1.6, body v4.1 with its soft strip, walk v3.2, get-up v4, and every way a force gets into him, also the floor's hits on tail and belly. Neck and head together weigh 1,099 g.

**Three earlier tables were wrong,** the first of 30 December, where the program averaged the stress over too much plastic, and the two after it, where it averaged over too little beside screws. Most parts hold 2 to 6% more than the last of them said, the outer shin plate 25% more in the hardest fall. The nod link and the outer foot arm hold 8 and 14% less there. [How far to trust it](#how-far-to-trust-strengthpy) says what went wrong and how the program is tested now.

Printed solid, and judged in 950 walks and shoves, 1,492 get-ups and 1,714 falls for each part but the front deck, half of them mirrored. They are two recordings with different shoves: "of the night" in the last column means the second one. The number is how many times the part holds the load. Falls have two: what it holds in 99 of 100 of them, and in the hardest one of all. [Why two](#how-large-the-margins-must-be). Bold is the number that decides, and the last column names the event, by its number in the recording.

| Part | Plastic | Ordinary steps, needs 1.3 | Hardest walking, needs 2.0 | Getting up, needs 2.0 | Blocked servo, needs 1.5 | A fall, 99 of 100, needs 1.5 | The hardest one of them, needs 1.2 | 10 cm drop, a wish: 1.5 | 20 cm drop, a wish: 1.0 | The hardest one |
|---|---|---|---|---|---|---|---|---|---|---|
| Front deck and neck plate, `trunk_top`, inner frame v1.10, judged only with the hardest moments of all events, see below | PA-CF | 4.43 | 6.00 | 2.56 | 2.80 | not tried | **1.20** | not tried | not tried | fall 399, mirrored |
| Turn link, `turn_link`, neck links v2.7 | PA-CF | 9.45 | 8.05 | 3.34 | 3.85 | 1.63 | **1.28** | 2.03 | 1.68 | fall 190 of the night, mirrored. 7 of 1714 are below 1.5 |
| Hip bracket, `left_hip_bracket`, hip bracket v1.6 | PA-CF | 2.01 | **2.18** | 2.24 | 1.99 | 1.68 | 1.44 | 1.08 | 0.83 | walk 17, as it was |
| Nod link, `nod_link`, neck links v2.7 | PA-CF | 7.29 | 4.95 | 2.70 | 1.90 | 1.71 | **1.33** | 2.29 | 1.80 | fall 368 of the night, as it was. 4 of 1714 are below 1.5 |
| Left neck plate, `neck_left_plate`, neck v4.6 | PA-CF | 6.02 | 4.49 | **2.36** | 2.20 | 2.03 | 1.84 | 2.57 | 2.19 | getup 187, mirrored |
| Inner thigh plate, `right_thigh_inner_plate`, legs v3.2 | PA-CF | 2.33 | 3.79 | 3.21 | 6.26 | 2.03 | **1.57** | 1.43 | 1.13 | fall 325 of the night, as it was |
| Inner shin plate, `right_shin_inner_plate`, shin plates v3.1 | PA-CF | 2.55 | **2.63** | 4.52 | 6.57 | 2.88 | 2.40 | 1.49 | 1.16 | walk 220 of the night, mirrored |
| Right neck plate, `neck_right_plate`, neck v4.6 | PA-CF | 8.62 | 6.87 | 3.28 | 2.05 | **1.98** | 1.67 | 2.78 | 2.01 | fall 291 of the night, mirrored |
| Head servo holder, `head_servo_mount`, neck links v2.7 | PA-CF | 11.6 | 11.6 | 3.66 | 3.08 | **2.00** | 1.61 | 2.44 | 2.25 | fall 200 of the night, as it was |
| Hip carrier, `trunk_bottom`, inner frame v1.9 | PA-CF | 5.23 | 7.75 | 6.15 | 4.99 | **2.03** | 1.79 | 3.71 | 2.50 | fall 134, as it was |
| Lower hip block, `left_hip_lower`, hip blocks v3.1 | PA-CF | 3.94 | 5.84 | 3.92 | 3.93 | **2.30** | 2.08 | 2.68 | 2.58 | fall 65, mirrored |
| Outer shin plate, `right_shin_plate`, shin plates v3.1 | PA-CF | 2.38 | **3.52** | 4.24 | 3.81 | 3.26 | 2.67 | 1.76 | 1.36 | walk 220 of the night, mirrored |
| Outer thigh plate, `right_thigh_outer_plate`, legs v3.2 | PA-CF | 2.80 | **3.53** | 4.50 | 4.76 | 2.90 | 2.50 | 2.04 | 1.64 | walk 188, mirrored |
| Battery cradle, `battery_cradle`, battery cradle v3.5 | ASA | 23.9 | 30.3 | 7.72 | - | 2.72 | **2.17** | 13.0 | 2.95 | fall 143, mirrored |
| Back cage, `trunk_top_back`, inner frame v1.9, left and right differ by 14% (`check_sides.py`) | ASA | 13.8 | 19.3 | 8.68 | - | 3.33 | **2.25** | 8.65 | 3.87 | fall 143, as it was |
| Foot plate, `right_foot_plate`, feet v3.4 | PA-CF | 3.21 | **3.87** | 5.55 | 3.40 | 3.70 | 3.08 | 1.47 | 1.14 | walk 220 of the night, mirrored |
| Bearing holder in the head, `bearing_mount`, head v4.14, left and right differ by 9% (`check_sides.py`) | ASA | 18.1 | 14.2 | 7.39 | 5.84 | **3.10** | 2.90 | 4.99 | 3.61 | fall 30 of the night, mirrored |
| Inner foot arm, `right_foot_inner_arm`, feet v3.4 | PA-CF | 3.77 | **4.22** | 5.58 | 5.88 | 4.36 | 3.23 | 1.98 | 1.51 | walk 220 of the night, mirrored |
| Upper hip block, `left_hip_upper`, hip blocks v3.1 | PA-CF | 9.78 | 6.66 | **4.39** | 4.30 | 3.34 | 2.87 | 3.96 | 3.04 | getup 90 of the night, as it was |
| Outer foot arm, `right_foot_outer_arm`, feet v3.4, less 8% because the finest mesh still changed it by that much | PA-CF | 9.40 | 8.87 | 7.35 | 5.71 | 6.65 | **3.97** | 3.94 | 2.77 | fall 200 of the night, as it was |

- **The turn link holds 1.28 in the hardest fall,** and after the front deck that's the least of all 20 parts. He is shoved forward there and falls onto his right side, and the hub of the right antenna hits the floor with 591 N, at the end of the longest lever he has. In 99 of 100 falls the link holds 1.63, and it doesn't break in that one either. **A softer hub is no cure.** [`soft_hub.py`](../../training/soft_hub.py) tried a cap on it that gives way at about 300 N, half as hard, twice as hard and in between: the floor pushes up to a third less, but the tilt joint, where the link is weakest, still gets 19 N·m, and the nod joint at the head up to 38% more. Without a cap the hub has nearly left the floor again when the tilt joint has its worst moment. Can the hub really pass on that much? Yes, if it's printed well: it rests on a ring of the back of the head, which gets a crack of 1 cm at 430 N by our careful numbers and at 570 by the maker's.
- **The trunk's four parts are new,** because the floor's hits on tail and belly had been missing from their loads. With them the battery cradle held only a tenth to a half of what it needs. So now the covers lean on the frame past the cradle: tail and middle on the roof of the front deck, the rear belly on the hip carrier, and two ribs of the tail on the back cage. The cradle carries only the battery.
- **The back cage** stands on two feet in the deck, and the battery hangs far behind them. So a steel screw M2.5 x 30 lies lengthwise in each foot, like a bar in concrete: with them it holds 2.25 in the hardest fall. Without them it would be about a seventh less. They need no preload, because they only pull when the foot stretches. If one had 0.04 mm of play, a rough calculation leaves 0.04 less. So drive them snug, and look at them again after a few hard falls.
- **The soft strip at his back takes the worst out of the hits from behind.** Without it the front deck held only 0.80 in one fall from behind and below, where all of the hit hung on one hook of the middle cover, and hip carrier v1.8 only 1.03 in one onto the edge of tail and belly. Hip carrier v1.9 has rounder corners and 1.5 g more, and with the strip it holds 1.79 in the hardest fall. **How soft the strip really is hardly matters:** with TPU half and twice as hard, and the worst of the three in each of the 45 falls that push hardest on his back, it's 1.73 for the carrier, 2.25 for the back cage and 2.07 for the cradle. The strip is calculated, not measured ([`squeeze_edge.py`](../body/frame/squeeze_edge.py)).
- **Front deck v1.10 holds 1.20 in the hardest fall it was tried with.** In fall 399 the middle cover pulls at both front hooks at once, with 385 and 379 N, and the deck is weakest in its 2.2 mm wall just above the sloped edge that the hook pulls on, at (-14.8, ±48.6, 79). **It wasn't judged like the others:** not in every single event, but with the selection in `loads.json`, the hardest moments of all of them. From a mesh of 0.6 mm to one of 0.3 its number changed by less than 1%, so by our rule it has settled. The finest one, 0.15 mm, wasn't tried any more. A selection can miss a fall: for front deck v1.8 it said 1.36 where the hardest of all gave 0.80. So v1.10 was also tried in the eight falls that were hardest on v1.9's roof and rear hooks, and there it holds 1.67 and more. **The 1.20 itself is probably a little too strict:** the calculation lets the hook push on 11 mm² of the edge, and by the drawings it touches about 22. The Stress view has no map of this deck, because that takes every single event.
- **Front deck v1.9 held only 1.15.** In fall 109 he's shoved to his right, and an edge of the tail hits the floor with 1,545 N. The covers push the deck's roof aside, and it hangs on two small screws of each hip servo, which pull in opposite directions. The pockets for these screws' heads left less than 3 mm of roof under them. In v1.10 the heads lie on top of the roof, with screws of 2 x 8 in place of 2 x 6, and that alone brought it from 1.16 to 1.67 in that fall.
- **The screw that holds the rear belly** gets up to 227 N sideways, and by hand the belly's hole, in a floor 3.4 mm thick since body v4.2, takes about 315 with 1.2 to spare. Only if both parts were printed 0.2 mm too short, the belly's feet would touch too late and it would be about 400. Then the hole gets a little longer, but the insert in the hip carrier still holds 1.2.
- **Which fall is the hardest is partly chance.** We ran one of them eight more times with the shove changed by about 3%, and the hit on the tail was anything from a third to one and a half times as hard: he comes down on the edge between tail and rear belly, and a few percent decide which of the two takes it. That's why there is one fixed set for all.
- **The hip bracket carries the most in everyday life too,** and not just in rare falls. In v1.3 the pull went round the hollow corner on top of its rear arm, beside the servo's plugs, and tore at the layers there: 1.88 when he gets up, too little. A rounder corner cured that in v1.4 and v1.5. But when he walks straight backward at full speed v1.5 held only about 1.8 of 2.0, at a sharp inner edge of the rear arm beside the free horn of the roll servo. That isn't an accident but something he does often, so v1.6 has more plastic there: **it holds 2.18 in the hardest walk and 2.24 in the hardest get-up.** Until the evening of 31 December this didn't show, because the simulated sole pushed too softly when only its heel or toe is squeezed.
- **The battery stays in.** The bar behind it, 7 g of carbon nylon, holds 3.0 times the 169 N with which the battery pushes backward in the hardest of all falls, and 2.2 times if it pressed only on the bar's middle (`uv run battery_bar.py`). The cradle around it holds 2.17.
- **In the neck, falls decide,** because the whole head hangs on it. Before v2.2 its parts held only 1.1 to 1.5 of the 1.5 they need. The servo's free horn turns without holding anything, so all that twists the head goes through the driving one. The calculation counts that right since v2.2.
- Tight screws don't make the back cage much stronger: pressed together, cage and deck hold only about a quarter of the battery's pull by friction. How well the plastic holds under the heads of its four side screws was only worked out by hand.
- Two recordings of the same robot differ by up to 30% in the hardest moment, and how fine the mesh is still makes up to 3%, so don't read anything into the second digit.

## How far to trust strength.py
| Test | Result |
|---|---|
| A held beam, against the textbook | Bends and stress within 4% |
| A plate with a hole and a bar with a shoulder, each on three meshes from 6 to 1.6 mm | Within 2% of the formula for the hole, 5% below the one for the shoulder |
| The same two with 1.1, 0.6 and 0.3 mm beside the hole and the shoulder | All three within 1% of each other. 55, 231 and 1,999 sample points go into the number beside the hole, and each time they reach out to the full millimeter |
| A beam on a screw, on three meshes | Bends as the textbook says, within 5%. Right beside the screw's head all three agree within 2%, 7% above the plain formula, which knows no head |
| A sharp corner on a coarse mesh | Looked 24% stronger than it is. So the program now makes the mesh fine by itself wherever a part comes near its limit, and then it's within 5% of a mesh that is fine everywhere. Right beside a screw that isn't fine enough, so it goes on as [described below](#how-fine-is-fine-enough) |
| An L on two screws that can lift and pry, against CalculiX, another solver | Screw pull and corner stress within 8%. The usual sum by hand gives half the pull |
| [Polymaker's printed ASA bars](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf) | They broke at 73 MPa in bending and 44 in tension. The tool says broken in between, so it errs on the safe side |
| A 1.2 mm thin shin plate | Caught |
| A beam under a stop that it touches at once, halfway or never | The stop takes what the textbook says, within 5% |
| A bearing pushed 1 mm off the middle of its wall, against the usual cosine and straight-line pressure by hand | Within 10 and 15% |
| Three bearing rings with 0.4 mm steps in height, against bending by hand | Within 12% in the arm. The peak changes less than 20% a step |

**Against real robots:** the original head of the Open Duck Mini, already in our simulator, judged in the same way as one piece of PLA (2 loops, 25% infill, more than [its guide](https://github.com/apirrone/Open_Duck_Mini/blob/b23317a485b3cec7d8417f352478778b3475173c/docs/print_guide.md) asks for). When it hits at 1.5 m/s, its margin is 0.8 to 1.4 depending on the corner. So the tool expects cracks in some falls, not in all. Reports are rare: one builder's robot tipped over backward with ["a sickening crack"](https://note.com/big_buddha0794/n/n3a416264f9fe) and [major damage](https://note.com/big_buddha0794/n/nccdcb712a715), without saying which part, and another writes that the head [is slightly damaged and needs reprinting](https://github.com/seanmayer/open-duck-mini-build), without saying why. Nothing in the project's own issues. That fits the tool, but it is far too little to prove it.

What it leaves out:
- **It assumes loose screws.** Tightened as the frame's README says, with 300 to 450 N in each screw, turn link and nod link hold the same in the hardest fall, and so they do with a quarter of that, once the plastic has crept ([`tight_screws.py`](tight_screws.py)). The press makes some spots up to 8 times worse, but only ones with plenty to spare, so nothing falls below its limit: the least is 1.58 of 1.3, for ordinary steps in the nod link.
- **It judges the stress 0.35 mm under the nearest surface, and there as a straight line through everything within 1 mm,** because printed plastic doesn't break at the first sharp point. Tests on notched prints put that depth anywhere from [0.14 to 0.22 mm](https://pmc.ncbi.nlm.nih.gov/articles/PMC7660081/) to about [2 mm](https://eprints.whiterose.ac.uk/id/eprint/160440/).
- Right at a screw or bearing (within 1 mm) it doesn't judge. Follow the hole and wall sizes there.
- It knows nothing about blows that shatter, bad prints or creep.

### How fine is fine enough
We wrote this down on December 31, 2026, before any part was judged with it, and it's the same for all 20:
1. The mesh is 1.1 mm wherever a part comes near what it needs, as before.
2. Then it's 0.6 mm at all places that reach three quarters of the highest stress, and round the whole rim of every hole beside them. If that changes one of the numbers that matter by 3% or more, it's 0.3 mm there as well, and after that 0.15 mm where a place reaches nine tenths of the highest stress.
3. **A number counts once the next mesh changes it by less than 3%.** If 0.15 mm still changes it by more, we don't go any finer: the lower number counts, less that last change once more, and its row says so.
4. If a single fall is weakest at a place where the mesh isn't that fine yet, it gets fine there too, and the part is judged once more.
5. Where a part is the same on both sides, `judge_frame.py` compares left and right in the hardest fall. If they differ by more than 5%, the table says so, and the weaker one counts. Two parts do: bearing holder by 9% and back cage by 14%. A fine mesh on both sides leaves 9 and 12%, so that isn't the mesh. The program cuts the faces that other parts push on into pieces, and not in a mirror image.

**Why it takes so many meshes:** the weakest places lie in inner corners that are drawn sharp, right beside a screw. There each mesh twice as fine takes a few percent off the number, and half as much the next time. The stress we count is an average over 1 mm, so it does settle, unlike the peak in the corner itself. We don't draw in the small radius that the nozzle leaves, because nobody has measured it.

**Three mistakes came out on the way.** The first two made parts look weaker than they are, but only where the mesh was finer than about 1.1 mm:
- The program took only the nearest 64 sample points. On a fine mesh they don't fill the millimeter, so it shrank, and the number fell with every finer mesh: 1.25, 1.17 and 1.10 for the turn link.
- Beside an edge it read the stress closer to the surface than 0.35 mm.
- It measured the first millimeter beside a screw from the corners of the mesh, so on a coarse mesh it began too close to the screw.

Now `test_strength.py` checks all three, and the program stops if a sample point within its millimeter is left out.

## What stays unknown
Nobody breaks parts to find out, so this is what we don't know, and what to do about it:
1. **How strong the layers are.** The biggest unknown: makers measure 11 to 32 MPa for ASA. If a part splits between its layers, our numbers were too kind: print it again, thicker at that place.
2. **How hard an insert can be pulled out.** If one comes loose, print that part again.
3. **Whether the shin plates tire.** Look for white lines at their screws and edges when you look at the knee cables, about every 20 hours of walking.
