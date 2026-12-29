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
uv run strength.py left_shin_plate --shape mine.step --material PA-CF,ASA
uv run strength.py --today --stock --material ASA,PA-CF      every part we have now (about 40 minutes)
```

It prints a margin for each case, the weakest spot, how far the part bends and the pull on every screw, and saves a picture. A part is good when every line says OK. If you move a screw, move it in `frame_parts.py` too. The first run needs `uv run design.py` in `hardware/body/design`.

## The short answer
- **Shell: ASA. Frame: nylon with carbon fiber (PA612-CF15). Soles: TPU 95A.** Not PLA: it is almost gone at 60 °C, and the servos get that hot.
- **Ordinary walking decides, not falls.** The leg plates are bent hard at every step, 7,200 times an hour, and ASA tires. A shin plate of 4.4 mm ASA has a third of the margin it needs. 6 mm of carbon nylon passes every case.

### First version, 29 December: what is still open
| Open | Until then |
|---|---|
| Recorded with the old head and full servo force. Being redone with the new head (732 g) and 60% force for getting up | The new head weighs about 1.5 times the old one: add 50% to the neck and head loads and 15% to the legs. Take the getting-up loads as they are: too high, so safe |
| `trunk_top_front`, `trunk_top_back`, the ranking of today's parts, ribs, and how thick the head's push-off spot must be | Use the stress table below |

## Loads
986 simulated runs: 52 walks in all directions, 200 shoves, 600 falls with 554 get-ups, 120 drops. Force in N, then bending and twisting together in N·m, at the drive horn. The ordinary step is the middle of all walks, the rest are the 99% values. `loads.json` has the worst moments in full.

| Joint | Ordinary step | Hardest of walking and shoves | Getting up | Falling | Dropped 10 cm | Dropped 20 cm |
|---|---|---|---|---|---|---|
| Hip yaw | 88, 2.5 | 102, 3.6 | 180, 8.5 | 398, 12.2 | 265, 7.4 | 360, 9.1 |
| Hip roll | 91, 4.7 | 106, 5.8 | 186, 6.5 | 413, 11.0 | 274, 10.3 | 372, 13.8 |
| Hip pitch | 94, 4.1 | 107, 5.5 | 196, 7.8 | 423, 17.9 | 278, 18.0 | 379, 25.3 |
| Knee | 104, 4.6 | 131, 6.5 | 106, 5.9 | 241, 9.1 | 283, 14.3 | 422, 21.0 |
| Ankle | 123, 4.0 | 201, 5.3 | 173, 5.6 | 313, 6.7 | 320, 9.7 | 599, 13.2 |
| Neck pitch | 42, 3.5 | 48, 4.2 | 93, 5.6 | 182, 12.2 | 160, 8.8 | 233, 11.2 |
| Head pitch | 37, 2.1 | 43, 2.5 | 108, 5.7 | 209, 6.8 | 140, 5.2 | 203, 7.1 |
| Head yaw | 36, 1.0 | 42, 1.4 | 113, 8.2 | 226, 11.3 | 136, 4.3 | 197, 8.6 |
| Head roll | 31, 1.1 | 36, 1.6 | 164, 6.5 | 358, 13.7 | 134, 5.0 | 290, 10.7 |

- A blocked servo pushes with at most 3.09 N·m on a full battery (30 kg·cm at 12 V on its datasheet). A hard landing twists a joint several times harder than that, because the motor's spinning rotor is geared 345 to 1. Past some point the servo's gears give first. Nobody publishes where.
- Peaks in the joints last 10 to 40 ms, on the shell 2 to 4 ms.
- Walking is 7,200 steps an hour for each leg, so a million steps are about 140 hours.

**The floor's push on the shell**, middle / 99% / worst, in N:

| Part | Getting up | Falling |
|---|---|---|
| `head_hood` | 143 / 633 / 808, in 90% of get-ups | 485 / 1,380 / 1,520 |
| Black corner pads | 171 / 608 / 617 | 291 / 1,090 / 1,320 |
| Antenna hubs | 33 / 460 / 540 | 568 / 1,170 / 1,280 |
| `trunk_tail` | 25 / 157 / 162 | 496 / 986 / 1,050 |
| `head_cowl` | 197 / 323 / 338 | 227 / 778 / 815 |
| Thigh shells | 86 / 163 / 166 | 243 / 542 / 704 |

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
- Everything here is checked with 4 walls and 40% inside, or solid for flat plates. Don't go lower.
- Prices are from 29 December 2026.

## Wall, rib and corner sizes
**By hand first.** Keep the stress below these, in MPa, bending included (moment x 6 / width / thickness²):

| | ASA along | ASA across | PA612-CF15 along | PA612-CF15 across |
|---|---|---|---|---|
| Ordinary step | **4.9** | 2.7 | **15** | 7 |
| Hardest of walking, getting up | 12 | 6.6 | 25 | 12 |
| Falls, 10 cm drop, blocked servo | 16 | 8.8 | 33 | 16 |

**What the plainest blocks need,** from `strength.py`:

| Part | In ASA | In PA612-CF15 |
|---|---|---|
| `left_shin_plate`, 26 wide | Can't pass: 4.4 mm reaches 0.35 of what it needs, 6 mm 0.41, and 12 mm ribs on its edges don't help, because the horn's four screws are the weak spot | **6 mm flat, passes everything** |
| `right_shin_plate`, 26 wide | 4.4 mm reaches 0.71 of what it needs. About 6 to 7 mm, not checked yet | **4.4 mm** (scaled from ASA, not run) |
| `trunk_bottom` | Reaches 0.48 with the sizes on the right | Bearing rings with 4 mm of wall and a 6 mm floor under the bearing, column walls 4 mm. About 1.0 of what it needs (scaled from ASA, not run), so go up from there. Slope the ends of the notch in the rim: that is the weak spot |
| `bearing_mount` | **4 mm of wall round the bearing, 9 mm deep, passes everything** | |

**Rules**
- **Layers:** lay every part so the bending runs along the layers. An L printed standing up holds half as much.
- **Inside corners:** 2 mm radius on a 3 mm wall holds 15% more than a sharp corner, 4 mm 21%. Use 2 or more everywhere, 3 to 4 at the root of arms.
- **Width beats thickness.** A plate bent in its own plane, as the shin plates are at every step, gains with the square of its width.
- **Hollow is fine:** `trunk_bottom` with 4 mm walls is as strong as solid, because its bearing rings fail first.
- **The head's push-off spot:** put 5 to 6 mm of TPU 95A at 40% infill over it. Four times softer means 40% less push.

## Screws
Holes, bosses and gaps are in [`design_rules.py`](design_rules.py). What they hold:

| | Holds | Plan with |
|---|---|---|
| M3 x 5.7 insert, 1.6 mm of wall round it | [1,775 N in PLA](https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive), [1,167 N in PETG](https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment). No test found for ASA or carbon nylon | 500 N |
| The same in a boss that stands up on the printer | It splits between layers at [55 to 70%](https://link.springer.com/article/10.1007/s40194-023-01610-7) of that | 300 N |

Largest pulls so far, in a fall: `trunk_bottom`'s four screws 240 to 350 N and 185 N sideways each, `bearing_mount`'s two 110 N and 155 N. The left knee's horn screws take up to 620 N sideways each in a 20 cm drop.

## Today's parts, weakest first
| Part | Reaches, in ASA | In PA612-CF15 | Weakest in |
|---|---|---|---|
| `trunk_bottom` | 0.36 of what it needs | 0.75 | Falls, at the bearing rim |
| `bearing_mount` | 0.54 | 1.1 | Falls, below the bearing |

The other four and the stock parts are being checked now.

## How far to trust strength.py
| Test | Result |
|---|---|
| A held beam, against the textbook | Bends and stress within 4% |
| A plate with a hole, on two meshes | Within 5% of the formula |
| An L on two screws that can lift and pry, against CalculiX, another solver | Screw pull and corner stress within 8%. The usual sum by hand gives half the pull |
| [Polymaker's printed ASA bars](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf) | They broke at 73 MPa in bending and 44 in tension. The tool says broken in between, so it errs on the safe side |
| A 1.2 mm thin shin plate | Caught |

What it leaves out:
- **It assumes loose screws.** Tight ones also hold by friction, so real joints do better, until the plastic creeps.
- **It judges the stress 0.35 mm under the surface,** because printed plastic doesn't break at the first sharp point. Tests on notched prints put that depth anywhere from [0.14 to 0.22 mm](https://pmc.ncbi.nlm.nih.gov/articles/PMC7660081/) to about [2 mm](https://eprints.whiterose.ac.uk/id/eprint/160440/).
- Right at a screw or bearing (within 1 mm) it doesn't judge. Follow the hole and wall sizes there.
- It knows nothing about blows that shatter, bad prints or creep.

## What only a test can settle
1. **Layers:** print five 10 x 4 mm bars standing up in each plastic, and hang weight on them until they break. This is the biggest unknown: makers measure 11 to 32 MPa for ASA.
2. **An insert** pulled out of an ASA and a carbon nylon boss, standing and lying.
3. **One shin plate** in the final shape on a real knee servo, clamped below: hang 4.5 N·m on it, then run the servo back and forth against a spring overnight. Look for white lines at the screws and the edges.
