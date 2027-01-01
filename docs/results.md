# Test results

<!-- Written by results.py from results.json. Don't edit this page: use the commands in results.py. -->

**So far everything here is calculated or simulated on a computer. Nothing has been measured on a real part yet.** What each version is: [versions.md](versions.md). The newest result that still holds is shown, and the older ones are below each table.

## At a glance

| | Tests | Reach the goal | Fall short | Without a goal |
|---|---|---|---|---|
| [Walking](#walking) | 22 | 7 | **6** | 9 |
| [A calm head](#a-calm-head) | 5 | 1 | **1** | 3 |
| [Getting up](#getting-up) | 5 | 2 | **1** | 2 |
| [Falls](#falls) | 9 | 3 | 0 | 6 |
| [Edges and rugs](#edges-and-rugs) | 12 | 2 | **3** | 7 |
| [Something in the way](#something-in-the-way) | 4 | 2 | 0 | 2 |
| [Wandering](#wandering) | 16 | 4 | **1** | 11 |
| [Strength of the parts](#strength-of-the-parts) | 24 | 20 | 0 | 4 |
| [Wires, gaps and taking apart](#wires-gaps-and-taking-apart) | 12 | 11 | **1** | 0 |
| [Power and battery](#power-and-battery) | 15 | 11 | 0 | 4 |
| [Sole](#sole) | 2 | 1 | 0 | 1 |
| [The servo in the simulation](#the-servo-in-the-simulation) | 1 | 0 | 0 | 1 |
| [Seeing and hearing](#seeing-and-hearing) | 3 | 1 | 0 | 2 |

On real parts: **0 of 4** tests done. [The list](#to-do-on-the-real-parts) says in which order.

## What falls short now

| | | Goal | Result | On |
|---|---|---|---|---|
| [Walking](#walking) | **Hits on the gears, in a curve** | under 50 a minute | 24 to 60 a minute | Walk v2 |
| [Walking](#walking) | **Hits on the gears, turning on the spot** | under 50 a minute | 120 to 216 a minute | Walk v2 |
| [Walking](#walking) | **Hits on the gears, sideways** | under 50 a minute | 0, 72 and up to 234 a minute | Walk v2 |
| [Walking](#walking) | **Hits on the gears, backward** | under 50 a minute | 324 to 438 a minute | Walk v2 |
| [Walking](#walking) | **Legs touching the body** | they never touch | touched in 2 of 200 runs | Walk v1, body v1 |
| [A calm head](#a-calm-head) | **The head leans with the body** | about 70 % | 80 to 98 % | Walk v3.2, get-up v4 |
| [Getting up](#getting-up) | **Gets up on a soft sole** | every time | 198 of 200 | Get-up v4, sole v2.1 |
| [Edges and rugs](#edges-and-rugs) | **Falls off a table, a bed or a stair** | never | 23 of 800 | Walk v3.2, get-up v4 |
| [Edges and rugs](#edges-and-rugs) | **Falls off where the camera can't see the floor below** | never | 12 of 200 | Walk v2 |
| [Wires, gaps and taking apart](#wires-gaps-and-taking-apart) | **Gap between leg and body** | 3 mm or more | 1.1 mm | Body v3.6, inner frame v1.4, battery cradle v3.2, hips v4 |
| [Edges and rugs](#edges-and-rugs) | **Hangs at rugs and door sills** | no more often than walk v2, give or take 3 | rugs of 6 and 8 mm 5 and 15 times, sills of 6 and 10 mm 5 and 18 | Walk v3.2, get-up v4 |
| [Wandering](#wandering) | **Hits on the gears while wandering** | under 50 a minute | 286 a minute | Walk v2, sole v2.1 |
| [Walking](#walking) | **A hand pushes him for half a second** | none at 3 N | 0, 7, 49 and 83 | Walk v3.2, sole v2.1 |

## Walking

How well he walks, and what he copes with. A hit on the gears is a moment in which a leg servo carries more than 3 N·m, which wears its gears out.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Shoves survived.** 288 shoves from all sides while he walks. | none set | **513 of 576**<br>Two sets of 288. 7 of 100 fewer than walk v2, and the price for hardly falling at edges. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| **Shoves survived on a soft sole.** The same 288 shoves, with springs under his feet that push back as hard as the drawn sole. Stricter than a plain floor. | none set | **1008 of 1152**<br>With the simulated sole corrected at heel and toe. 9 too few: walk v2 survives 1051 of the same, and at most 34 fewer are allowed. On the sole before the correction v3.2 survives 1024 with the same robot. On soles twice and four times as stiff and worn 483, 485 and 484 of 576, as planned 505. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| **Shoves survived when something is off.** The same 288 shoves with a heavier or lighter head, other soles, a slippery floor, late sensors, a nearly empty battery or more friction in the servos. | none set | **279 to 285 of 288**<br>Fifteen changes, one by one, and four of them at once. | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Speed he really walks.** He is told to walk at 0.10, 0.25 and 0.50 m/s. | none set | **0.11, 0.26 and 0.26 m/s**<br>Walk v2 doesn't get faster than 0.27 m/s. | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Sway.** How far his body leans from left to right at 0.25 m/s, end to end. | none set | **3 degrees** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Hardest step.** The hardest push of the floor at 0.25 m/s, in times his weight. | none set | **2.6 times his weight** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Hits on the gears, straight ahead.** At 0.25 and 0.30 m/s. | under 50 a minute | **0 a minute**<br>passes<br>With 10 % more weight they come back, about 200 a minute. | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, in a curve.** At 0.2 m/s while he turns at 0.7 rad/s. | under 50 a minute | **24 to 60 a minute**<br>**short**<br>60 is a little over the goal. | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, turning on the spot.** At 0.5 and 0.8 rad/s. | under 50 a minute | **120 to 216 a minute**<br>**short** | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, sideways.** At 0.05, 0.10 and 0.15 m/s. | under 50 a minute | **0, 72 and up to 234 a minute**<br>**short** | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, backward.** At 0.05 and 0.10 m/s. | under 50 a minute | **324 to 438 a minute**<br>**short** | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, on a soft sole.** On springs like the drawn sole, ahead at 0.25 m/s and backward at 0.10. Stricter than the ones above. | under 50 a minute | **1 ahead, 2 backward**<br>passes<br>With the simulated sole corrected at heel and toe. 26 in a curve, which is the worst way. On soles twice and four times as stiff 306 and 822 in the worst way, on a worn one 462. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| **Heat of the servos.** The hottest leg servo at 0.25 m/s, against what it can take for long. | under 1 | **0.51**<br>passes | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **A servo of the neck, or a hip's turn or lean, goes silent.** He has to stop and stay on his feet. Each servo 60 times, while he stood, walked and turned. | he never falls | **never fell in 480 tries**<br>passes<br>Without any other servo or a whole plug he let go at once in 660 of 660 tries, and stood again in 656. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/power_board.toml) |
| **Legs touching the body.** Random driving with shoves, 200 runs. | they never touch | **touched in 2 of 200 runs**<br>**short**<br>A thigh touched the tail. The simulated robot still wears body v1. | Walk v1, body v1<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/02363dc/hardware/body/README.md) |
| **How stiffly the servos hold.** Hits above 3 N·m a minute at 0.25 m/s, with the gain we use (20) and the factory's (32). | none set | **0 against 378**<br>He survives 104 of 120 shoves against 105. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/servo_settings.toml) |
| **Sets off when he is told to.** In 7 directions after standing, walking, turning and in front of a wall. The slowest start of 288. | under 1.5 s | **1.0 s**<br>passes<br>Backward in front of a wall. | Walk v2<br>Calculated Dec 30, 2026 |
| **The program for the real robot.** It walks a simulated body that it only reaches through the bytes on the servos' and the motion sensor's wires. How much its way differs from the simulator's own over 8 s. | 15 % at most | **1.5 %**<br>passes<br>He leans as much as there, 4 degrees at most. No real part has seen this program yet. | Walk v3, get-up v4, head steadying v4.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/66c33eb/robot/README.md) |
| **One round of his program.** He asks all servos and the motion sensor, thinks, and tells the servos where to go, 50 times a second. | under 20 ms | **8 ms on a PC while he wanders**<br>passes<br>With the edge guard. 1.8 ms to think, measured on a PC with a Ryzen 9 5950X, and 6 for the bytes, calculated. For the Raspberry Pi 5 we estimate 11 to 13, and 15 to 19 in the slowest round of 100, which is tight. The depth camera and the map have a process of their own and aren't in it. | Walk v3, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/03a22b3/robot/README.md) |
| **A hand pushes him for half a second.** Falls of 96 pushes with 2, 3, 5 and 8 N, from 8 sides at the trunk and at the head, while he stands and while he walks. | none at 3 N | **0, 7, 49 and 83**<br>**short**<br>All 7 at 3 N were at the head while he walked. On stiffer and worn soles 10 or 11 of 96 at 3 N, all at the head. The next training practices such pushes. | Walk v3.2, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| **A hand at his head, by how fast he walks.** Falls of 144 pushes at the head with 3 N for half a second, from 8 sides, at 18 moments of a step. He is told to walk at 0.25, 0.15, 0.10 and 0.05 m/s, and to stand. | none set | **52, 36, 31, 45 and 6**<br>With 5 N 133 at 0.25 m/s, 135 at 0.10 and 72 standing. Stopping or slowing down when people are near was considered and isn't wanted. The command makes the first 72 of each. | Walk v3.2, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ef1be7b/training/README.md#staying-up-when-a-hand-pushes-him-only-as-a-trial) |
| **Trained with a hand that pushes him, only a trial.** Six more hours of training from walk v3.2, with a hand that pushes him for half a second now and then. The best of its states, next to the walk in use. | none set | **9 falls of 72 instead of 25, but 253 hangs at 3176 edges instead of 98 at 3161**<br>3 N at the head while he walks, and four hours over sills and rugs on four soles. Shoves 992 of 1152 instead of 1008, which may be chance. Walk v3.2 stays. Two gates were eased after its first numbers were known. The more he learned to stay up under a hand, the fewer sudden shoves he survived: the README has that curve, and why he hangs. | Walk v3.2, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ef1be7b/training/README.md#staying-up-when-a-hand-pushes-him-only-as-a-trial) |

<details><summary>Older results, and how to run these tests again</summary>

**Shoves survived** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 513 of 576 | Two sets of 288. 7 of 100 fewer than walk v2, and the price for hardly falling at edges. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v4 | 554 of 576 | Two sets of 288, on the same robot as walk v3.2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v3 | 282 of 288 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 266 of 288 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1 | 277 of 288 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk stock | 232 of 288 | With the 7.4 V servos of that time. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Shoves survived on a soft sole** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | 1008 of 1152 | With the simulated sole corrected at heel and toe. 9 too few: walk v2 survives 1051 of the same, and at most 34 fewer are allowed. On the sole before the correction v3.2 survives 1024 with the same robot. On soles twice and four times as stiff and worn 483, 485 and 484 of 576, as planned 505. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v3.2, get-up v4, sole v2.1 | 1022 of 1152 | Four sets of 288, 2.6 of 100 fewer than walk v2. On a sole four times as stiff 484 of 576, 6.8 of 100 fewer. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v4, sole v2.1 | 1052 of 1152 | Four sets of 288. On a sole four times as stiff 523 of 576. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v3, sole v2.1 | 265 of 288 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/80d32b5/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v2.1 | 263 of 288 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/822aa28/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v2 | ~~264 of 288~~ | No longer valid: the table with sole v2's force was calculated too coarsely: at 3 mm it said 95 N, and the sole gives 62. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v1.1 | 267 of 288 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v1.1, sole v2 | ~~242 of 288~~ | No longer valid: the table with sole v2's force was calculated too coarsely: at 3 mm it said 95 N, and the sole gives 62. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Speed he really walks** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3 | 0.11, 0.26 and 0.26 m/s | Walk v2 doesn't get faster than 0.27 m/s. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 0.08, 0.22 and 0.42 m/s |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Sway** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3 | 3 degrees |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 18 degrees |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Hardest step** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3 | 2.6 times his weight |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 4.4 times his weight |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Hits on the gears, straight ahead** (goal: under 50 a minute)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 0 a minute | passes<br>With 10 % more weight they come back, about 200 a minute. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v1.1 | 198 to 234 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Hits on the gears, in a curve** (goal: under 50 a minute)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 24 to 60 a minute | **short**<br>60 is a little over the goal. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v1.1 | 360 to 390 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Hits on the gears, turning on the spot** (goal: under 50 a minute)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 120 to 216 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v1.1 | 282 to 366 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Hits on the gears, sideways** (goal: under 50 a minute)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 0, 72 and up to 234 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v1.1 | 240 to 378 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Hits on the gears, backward** (goal: under 50 a minute)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 324 to 438 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v1.1 | 390 to 396 a minute | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Hits on the gears, on a soft sole** (goal: under 50 a minute)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | 1 ahead, 2 backward | passes<br>With the simulated sole corrected at heel and toe. 26 in a curve, which is the worst way. On soles twice and four times as stiff 306 and 822 in the worst way, on a worn one 462. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v3.2, get-up v4, sole v2.1 | 0 ahead, 5 backward | passes<br>47 in a curve, which is the worst way. Walk v2 has 499 and 405 on the same robot. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v3, sole v2.1 | 0 ahead, 0 backward | passes<br>Turning left on the spot at 0.5 rad/s he still has 60 a minute, 38 on average over six conditions, which is the worst direction. All directions together have 5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/80d32b5/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v2.1 | 276 ahead, 474 backward | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/822aa28/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v2 | ~~122 ahead, 514 backward~~ | No longer valid: the table with sole v2's force was calculated too coarsely: at 3 mm it said 95 N, and the sole gives 62. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v1.1 | 430 ahead, 832 backward | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v1.1, sole v2 | ~~506 ahead, 1,534 backward~~ | No longer valid: the table with sole v2's force was calculated too coarsely: at 3 mm it said 95 N, and the sole gives 62. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Heat of the servos** (goal: under 1)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3 | 0.51 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 0.43 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1 | 0.9 | passes<br>Still with the servo's data sheet and not with the measured servo. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk stock | 2.8 | **short**<br>At 0.10 m/s, which was all it could do, and with 7.4 V servos. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**A servo of the neck, or a hip's turn or lean, goes silent** (goal: he never falls)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | never fell in 480 tries | passes<br>Without any other servo or a whole plug he let go at once in 660 of 660 tries, and stood again in 656. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/power_board.toml) |
| Walk v2, get-up v3 | never fell in 480 tries | passes<br>Without any other servo or a whole plug he let go at once in 660 of 660 tries, and always stood again once it was back. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/power_board.toml) |
| Walk v2, get-up v3, sole v2.1 | never fell in 90 tries | passes<br>While he stood. Told to walk on without the neck's lowest servo he fell in 6 of 15, so now he only stands without it. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/power_board.toml) |
| Walk v1.1, get-up v1.1 | never fell | passes<br>Without one of the neck he then walked on in 240 of 240 tries. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/power_board.toml) |

**How stiffly the servos hold** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 0 against 378 | He survives 104 of 120 shoves against 105. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/servo_settings.toml) |
| Walk v2 | 0 against 240 | The joints shake 38 % less with 20, and he survives 117 of 120 shoves against 113. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/servo_settings.toml) |

**Sets off when he is told to** (goal: under 1.5 s)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 1.0 s | passes<br>Backward in front of a wall. | Calculated Dec 30, 2026 |
| Walk v3 | once not at all | **short**<br>Backward in front of a wall. After turning it took up to 4.4 s. | Calculated Dec 30, 2026 |

**One round of his program** (goal: under 20 ms)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3, get-up v4 | 8 ms on a PC while he wanders | passes<br>With the edge guard. 1.8 ms to think, measured on a PC with a Ryzen 9 5950X, and 6 for the bytes, calculated. For the Raspberry Pi 5 we estimate 11 to 13, and 15 to 19 in the slowest round of 100, which is tight. The depth camera and the map have a process of their own and aren't in it. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/03a22b3/robot/README.md) |
| Walk v3, get-up v4 | 7.5 ms on a PC | passes<br>1 to 1.5 ms to think, measured on a PC with a Ryzen 9 5950X, a third less than before, and 6 for the bytes, calculated. For the Raspberry Pi 5 we estimate 9 to 12, and 11 to 16 in the slowest round of 100. In simulation he still walks with 19 ms in every round. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/018654f/robot/README.md) |
| Walk v3, get-up v4 | 8 ms on a PC | passes<br>1 to 2 ms to think, measured on a PC with a Ryzen 9 5950X, and 6 for the bytes, calculated. For the Raspberry Pi 5 we estimate 9 to 13, and 13 to 20 in the slowest round of 100, which can be too long. In simulation he still walks with 19 ms in every round. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8e52e0e/robot/README.md) |
| Walk v3, get-up v4 | ~~7 ms on a PC~~ | No longer valid: the motion sensor's own bytes were missing, 1.4 ms.<br>2 ms to think, measured on a PC with a Ryzen 9 5950X, and 5 for the bytes, calculated. For the Raspberry Pi 5 we estimate 10 to 12, and up to 19 in the slowest round of 100. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/66c33eb/robot/README.md) |

**To run them again,** from the top folder:

```
# Shoves survived; Speed he really walks; Sway; Hardest step; Heat of the servos
cd training && uv run judge.py walk
# Shoves survived on a soft sole; Hits on the gears, on a soft sole
cd training && uv run judge.py walk --sole v2
# Shoves survived on a soft sole, walk v2, sole v1.1; Hits on the gears, on a soft sole, walk v2, sole v1.1
cd training && uv run judge.py walk --sole v1.1
# Shoves survived on a soft sole, walk v2, sole v2.1; Hits on the gears, on a soft sole, walk v2, sole v2.1
cd training && uv run judge.py walk --sole v2.1 --servo measured
# Shoves survived on a soft sole, walk v3, sole v2.1; Hits on the gears, on a soft sole, walk v3, sole v2.1
cd training && uv run pick_walk.py tried/walk-v3.onnx
# Shoves survived on a soft sole, walk v2, get-up v4, sole v2.1; Shoves survived on a soft sole, walk v3.2, get-up v4, sole v2.1; Shoves survived on a soft sole, walk v3.2, get-up v4, sole v2.1
cd training && uv run pick_walk.py --shoves
# Shoves survived when something is off
cd training && uv run judge.py walk --head 150 --weight 10 --delay 20 --grip 0.3
# Hits on the gears, straight ahead; Hits on the gears, in a curve; Hits on the gears, turning on the spot; Hits on the gears, sideways; Hits on the gears, backward
cd training && uv run judge.py walk --hard-floor 0.016
# Hits on the gears, on a soft sole, walk v3.2, get-up v4, sole v2.1; Hits on the gears, on a soft sole, walk v3.2, get-up v4, sole v2.1
cd training && uv run pick_walk.py --short
# A servo of the neck, or a hip's turn or lean, goes silent
cd robot && uv run judge_servos.py
# A servo of the neck, or a hip's turn or lean, goes silent, walk v2, get-up v3, sole v2.1
cd robot && uv run judge_servos.py neck_pitch head_pitch head_yaw head_roll left_hip_yaw left_hip_roll --sole v2.1 --tries 5
# Legs touching the body
cd training && uv run clearance.py drive --runs 200
# How stiffly the servos hold
cd training && uv run judge_safety.py gain
# Sets off when he is told to
cd training && uv run judge_edges.py
# Sets off when he is told to, walk v3
cd training && uv run judge_edges.py tried/walk-v3.onnx
# The program for the real robot
cd robot && uv run pytest test_hardware.py -s -k like_the_simulated
# One round of his program
cd robot && uv run round_time.py
# One round of his program, walk v3, get-up v4
cd robot && uv run round_time.py --wander
# A hand pushes him for half a second
cd robot && uv run judge_push.py --newtons 2 3 5 8
# A hand at his head, by how fast he walks
cd robot && uv run judge_push.py --newtons 3 --every 3 --speed 0.1
# Trained with a hand that pushes him, only a trial
cd robot && uv run judge_push.py --walk new.onnx --newtons 3 --every 3
```

</details>

## A calm head

The neck takes away a little of the body's sway, so that the head leans with the body, only less.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **The head leans with the body.** The head's lean to the sides, as a share of the body's. | about 70 % | **80 to 98 %**<br>**short**<br>His body only leans 5 degrees at most with this walk, so there is less to take out. | Walk v3.2, get-up v4<br>Calculated Dec 30, 2026 |
| **Never the other way.** How often the head leans the other way by more than 1 degree, also after shoves. | never | **never**<br>passes | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#a-calm-head) |
| **How calm the camera's picture is.** How fast it turns at 0.25 m/s, on average. | none set | **22 degrees a second**<br>24 with walk v2 on the same robot. | Walk v3.2, get-up v4<br>Calculated Dec 30, 2026 |
| **What it costs him.** Current from the battery at 0.25 m/s. | none set | **1.60 A with it, 1.59 without** | Head steadying v4, walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Does calming the head cost him his balance?.** 576 hard shoves and 850 walks over thick rugs and uneven tiles, each with a calm head and with a still neck. | none set | **shoves 525 with it and 523 without, floors 191 and 185**<br>Differences that small are luck. | Head steadying v4, walk v2<br>Calculated Dec 30, 2026 |

<details><summary>Older results, and how to run these tests again</summary>

**The head leans with the body** (goal: about 70 %)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 80 to 98 % | **short**<br>His body only leans 5 degrees at most with this walk, so there is less to take out. | Calculated Dec 30, 2026 |
| Head steadying v4, walk v2 | 66 to 79 % | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Never the other way** (goal: never)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | never | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#a-calm-head) |
| Head steadying v4, walk v2 | never | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**How calm the camera's picture is** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 22 degrees a second | 24 with walk v2 on the same robot. | Calculated Dec 30, 2026 |
| Head steadying v4, walk v2 | 24 degrees a second | 28 with a still neck. At 0.1 m/s it is 27 instead of 37. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**To run them again,** from the top folder:

```
# The head leans with the body; The head leans with the body, walk v3.2, get-up v4; Never the other way; Never the other way, walk v3.2, get-up v4; How calm the camera's picture is; How calm the camera's picture is, walk v3.2, get-up v4; What it costs him
cd training && uv run level_head.py --all
# Does calming the head cost him his balance?
cd training && uv run compare.py walk.onnx walk.onnx,level=None
```

</details>

## Getting up

After a fall he gets up by himself, with his legs and his head.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Gets up after a fall.** Dropped and knocked over in every way, 200 tries with other weights, weaker servos, slippery floors and late sensors. | every time | **300 of 300**<br>passes<br>With the soft strip at his back, which touches the floor in half of the get-ups from his back. Without it also 300 of 300. | Body v4.1, get-up v4, walk v3.2<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/body/README.md) |
| **How long it takes.** From lying until he stands, in the middle and at worst. | none set | **2.7 s, 8.8 s at worst** | Walk v2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| **Push on his head.** He props himself on his forehead. The hardest push while getting up. | none set | **196 N** | Walk v2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| **Gets up on a soft sole.** 100 tries on springs like the drawn sole. | every time | **198 of 200**<br>**short**<br>With the simulated sole corrected at heel and toe. 8 needed a second go. | Get-up v4, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| **Gets up with slow goals.** After the servos lost their power, his goals move at 2 rad/s at most until he stands. | every time | **24 of 24**<br>passes | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/power_board.toml) |

<details><summary>Older results, and how to run these tests again</summary>

**Gets up after a fall** (goal: every time)

| Tested on | Result | | When |
|---|---|---|---|
| Body v4.1, get-up v4, walk v3.2 | 300 of 300 | passes<br>With the soft strip at his back, which touches the floor in half of the get-ups from his back. Without it also 300 of 300. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/body/README.md) |
| Walk v2, get-up v4 | 200 of 200 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| Walk v2, get-up v3 | 200 of 200 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v2, get-up v2 | 46 of 100 | **short**<br>He got up, but stood there trembling. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#training-the-get-up) |
| Walk v1.1, get-up v1.1 | 200 of 200 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Get-up v1 | 200 of 200 | passes<br>And all 300 easier ones. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**How long it takes** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v4 | 2.7 s, 8.8 s at worst |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| Walk v2, get-up v3 | 2.4 s, 4.1 s at worst |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 2.2 s, 8.2 s at worst |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Get-up v1 | 2 s, 5 s at worst |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Push on his head** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v4 | 196 N |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| Walk v2, get-up v3 | 182 N | Good for comparing, but not the real blow: the simulator's floor is too soft for that, see LOADS.md. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 235 N |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Gets up on a soft sole** (goal: every time)

| Tested on | Result | | When |
|---|---|---|---|
| Get-up v4, sole v2.1 | 198 of 200 | **short**<br>With the simulated sole corrected at heel and toe. 8 needed a second go. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v3, sole v2.1 | 169 of 200, 10.2 s at worst, with the head as heavy as a slicer counted | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ccc41e0/training/README.md#how-the-get-up-was-judged) |
| Walk v2, get-up v4, sole v2.1 | 196 of 200, 10.9 s at worst, with the head as heavy as a slicer counted | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| Walk v2, get-up v4, sole v2.1, head v4.7 | 200 of 200, 9.6 s at worst | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| Walk v2, get-up v3, sole v2.1, head v4.7 | 187 of 200, 10.8 s at worst | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| Walk v3, get-up v3, sole v2.1 | 194 of 200, 9.7 s at worst | **short**<br>Each within 12 s. Given 40 s and more goes, all but one get up. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/80d32b5/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v3, sole v2.1 | 195 of 200, 9.9 s at worst | **short**<br>Each within 12 s. The antennas bend out of the way, before they held him up like steel rods. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/822aa28/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v3, sole v2 | ~~100 of 100, 9.0 s at worst~~ | No longer valid: the table with sole v2's force was calculated too coarsely: at 3 mm it said 95 N, and the sole gives 62. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v3, sole v1.1 | 100 of 100, 3.7 s at worst | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Gets up with slow goals** (goal: every time)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 24 of 24 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/power_board.toml) |
| Walk v2, get-up v4 | 24 of 24 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/robot/power_board.toml) |
| Walk v2, get-up v3 | 24 of 24 | passes<br>23 of 24 with 1.5 rad/s, once with 1. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/power_board.toml) |

**To run them again,** from the top folder:

```
# Gets up after a fall; How long it takes; Push on his head
cd training && uv run judge.py getup --hard
# Gets up after a fall, body v4.1, get-up v4, walk v3.2
cd training && uv run judge.py getup --hard --tries 300
# Gets up on a soft sole
cd training && uv run judge.py getup --hard --sole v2
# Gets up on a soft sole, walk v2, get-up v3, sole v1.1
cd training && uv run judge.py getup --hard --sole v1.1
# Gets up on a soft sole, walk v2, get-up v3, sole v2.1; Gets up on a soft sole, walk v3, get-up v3, sole v2.1; Gets up on a soft sole, get-up v4, sole v2.1
cd training && uv run judge.py getup --hard --servo measured --sole v2.1 --tries 200
# Gets up with slow goals
cd training && uv run judge_safety.py slowly
```

</details>

## Falls

What a fall does to him.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Notices a fall in time.** 600 shoves while he walks, some too hard to catch. How long before he lies on the floor he lets go of his joints. | none set | **0.14 s before**<br>600 shoves. 0.12 s with a nearly empty battery and late sensors. | Walk v3.2, get-up v4<br>Calculated Dec 30, 2026 |
| **Gives up too early.** The same shoves. How often he lets go although he would have caught himself. | at most 1 in 100 | **0 of 347**<br>passes<br>0 of 323 with a nearly empty battery and late sensors. | Walk v3.2, get-up v4<br>Calculated Dec 30, 2026 |
| **Hardest hits on the gears in a fall.** How often a leg servo carries more than 6 N·m, in 70 falls while he walks. | none set | **2.2 a fall**<br>11.8 when he holds himself stiff and may aim right at the end stops of his joints. On MuJoCo's plain floor. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md) |
| **Shoves lost by letting go.** 288 shoves with and without letting go in a fall. How many he only survives without. | none | **none**<br>passes<br>264 of 288 with and without. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md) |
| **A leg servo or cable loses its power.** How soon he falls at the soonest if he just walks on. He lets go of all joints after 0.2 s, so it has to take clearly longer. | 0.4 s or more | **0.5 s**<br>passes<br>Without a knee plug. With one dead knee 1.2 s. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/power_board.toml) |
| **Cracks in the head's covers.** In how many falls onto a hard floor one of the covers gets a crack of 5 mm or more. | none set | **8 to 43 of 100 falls**<br>The first number with the filament maker's strengths, the second with careful ones. | Head v4.11, walk v2, get-up v4, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8086f93/hardware/model/LOADS.md#the-new-head) |
| **The same on a rug.** In how many falls onto a rug one of the head's covers gets a crack of 5 mm or more. | none set | **0 to 9 of 100 falls** | Head v4.4, walk v2, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#the-new-head) |
| **A soft cap on the antennas' hubs, only a trial.** The largest moment in the tilt joint when he falls onto an antenna's hub, means of nine falls close to the one that loads the neck's turn link most. The cap was calculated half as hard, as planned, twice as hard and in between. The hubs stay hard. | none set | **19.2 to 19.4 N·m with every cap, 19.2 without**<br>The nod joint at the head gets 12.1 N·m instead of 9.4 with the cap as planned, and up to 13.0 with a softer one. | Head v4.14, body v4, inner frame v1.8, walk v3.2<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/7042d5e/hardware/model/LOADS.md) |
| **Push of his back on the frame.** The hardest push of tail and rear belly together on the frame, over about 860 falls. | none set | **about 1,500 N in the hardest fall, 1,140 N in 99 of 100**<br>All falls again, with the strip as a part of its own and the corrected force of sole v2.1. Two falls onto an edge of the tail are the hardest now, where the strip does not help. With TPU half or twice as hard it stays within 25 N. | Body v4.1, tail cover v5<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/body/README.md) |

<details><summary>Older results, and how to run these tests again</summary>

**Notices a fall in time** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 0.14 s before | 600 shoves. 0.12 s with a nearly empty battery and late sensors. | Calculated Dec 30, 2026 |
| Walk v2, sole v2.1 | 0.12 s before | 300 shoves. 0.10 s with a nearly empty battery and late sensors. | Calculated Dec 30, 2026 |
| Walk v2 | 0.12 s before | 0.10 s with a nearly empty battery and sensors that are 20 ms late. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md) |

**Gives up too early** (goal: at most 1 in 100)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 0 of 347 | passes<br>0 of 323 with a nearly empty battery and late sensors. | Calculated Dec 30, 2026 |
| Walk v2, sole v2.1 | 0 of 153 | passes<br>0 of 137 with a nearly empty battery and late sensors. | Calculated Dec 30, 2026 |
| Walk v2 | 1 of 365 | passes<br>Counted by training/judge_safety.py. With a nearly empty battery and late sensors 0 of 352. | Calculated Dec 30, 2026 |

**Hardest hits on the gears in a fall** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 2.2 a fall | 11.8 when he holds himself stiff and may aim right at the end stops of his joints. On MuJoCo's plain floor. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md) |
| Walk v2, get-up v3, sole v2.1 | 2.2 a fall | In 35 falls. 4.7 when he holds himself stiff and may aim right at the end stops of his joints, 3.9 when he only lets go. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/README.md) |
| Walk v2, get-up v3 | 1.5 a fall | 7.6 when he holds himself stiff and may aim right at the end stops of his joints, 5.6 when he only lets go. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md) |

**Shoves lost by letting go** (goal: none)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | none | passes<br>264 of 288 with and without. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md) |
| Walk v2, get-up v3 | none | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md) |

**A leg servo or cable loses its power** (goal: 0.4 s or more)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 0.5 s | passes<br>Without a knee plug. With one dead knee 1.2 s. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/power_board.toml) |
| Walk v2, get-up v3, sole v2.1 | 0.62 s | passes<br>Without a knee plug. With one dead knee 1.6 s. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/power_board.toml) |
| Walk v2, get-up v3 | 0.54 s | passes<br>Without a knee plug. With one dead knee 1.4 s. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/power_board.toml) |

**Cracks in the head's covers** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Head v4.11, walk v2, get-up v4, sole v2.1 | 8 to 43 of 100 falls | The first number with the filament maker's strengths, the second with careful ones. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8086f93/hardware/model/LOADS.md#the-new-head) |
| Head v4.10, walk v2, get-up v4, sole v2.1 | 13 to 56 of 100 falls | The first number with the filament maker's strengths, the second with careful ones. With every part at its true weight. Most cracks are about 1 cm long. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8549ebc/hardware/model/LOADS.md#the-new-head) |
| Head v4.6, walk v2, sole v2.1 | 7 to 39 of 100 falls | The first number with the filament maker's strengths, the second with careful ones. The same falls as before, on a finer mesh. Most cracks are about 1 cm long. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/54e98ae/hardware/model/LOADS.md#the-new-head) |
| Head v4.6, walk v2, sole v2.1 | 3 to 45 of 100 falls | The first number with the filament maker's strengths, the second with careful ones. Most cracks are shorter than 1 cm. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/86eb3de/hardware/model/LOADS.md#the-new-head) |
| Head v4.4, walk v2, sole v2.1 | 40 to 58 of 100 falls | The first number with the filament maker's strengths, the second with careful ones. The cracks are about 1 cm long. Older counts of 28 to 54 % took every tiny spot for a crack, and the head for far too stiff. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#the-new-head) |

**Push of his back on the frame** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Body v4.1, tail cover v5 | about 1,500 N in the hardest fall, 1,140 N in 99 of 100 | All falls again, with the strip as a part of its own and the corrected force of sole v2.1. Two falls onto an edge of the tail are the hardest now, where the strip does not help. With TPU half or twice as hard it stays within 25 N. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/body/README.md) |
| Body v4, tail cover v5 | about 1,800 N in the hardest fall, 1,270 N in 99 of 100 |  | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/body/README.md) |

**To run them again,** from the top folder:

```
# Notices a fall in time; Notices a fall in time, walk v3.2, get-up v4; Gives up too early; Gives up too early, walk v3.2, get-up v4
cd training && uv run judge_safety.py fall
# Notices a fall in time, walk v2, sole v2.1; Gives up too early, walk v2, sole v2.1
cd training && uv run judge_safety.py fall --sole v2.1 --tries 0.5
# Hardest hits on the gears in a fall
cd training && uv run judge_safety.py gears
# Hardest hits on the gears in a fall, walk v2, get-up v3, sole v2.1
cd training && uv run judge_safety.py gears --sole v2.1 --tries 0.5
# Shoves lost by letting go
cd training && uv run judge_safety.py shoves
# A leg servo or cable loses its power; A leg servo or cable loses its power, walk v3.2, get-up v4
cd training && uv run judge_safety.py power
# A leg servo or cable loses its power, walk v2, get-up v3, sole v2.1
cd training && uv run judge_safety.py power --sole v2.1 --tries 0.5
# Cracks in the head's covers
cd hardware/model && uv run head_falls.py
# The same on a rug
cd hardware/model && uv run head_falls.py --rug
# A soft cap on the antennas' hubs, only a trial
cd training && uv run soft_hub.py
# Push of his back on the frame
cd training && uv run cover_falls.py
```

</details>

## Edges and rugs

Rugs and door sills he has to get over, and tables and stairs he must not fall off.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Over the edge of an 8 mm rug.** 24 tries at 0.25 m/s. | none set | **24 of 24** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Over the edge of a 12 mm rug.** 24 tries at 0.25 m/s. Rugs this thick are no-go zones, so he doesn't need it. | none set | **12 of 24** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Rugs on a soft sole.** 8 mm in 48 tries and 12 mm in 24, on springs like the drawn sole. | none set | **42 of 48, and 11 of 24** | Walk v2, sole v1.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Falls off a table, a bed or a stair.** Driven in eight ways by somebody who doesn't watch, 240 tries. | never | **23 of 800**<br>**short**<br>All after a shove, which nothing here can stop. 521 without the guard. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#not-falling-off-things) |
| **Falls off where the camera can't see the floor below.** Nothing comes back to the depth camera from below the edge, as with a dark, shiny floor. 200 tries. | never | **12 of 200**<br>**short**<br>8 of them after a shove. 6 with the setting "On a table", all after a shove. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#not-falling-off-things) |
| **Stands still for nothing at home.** Driven at full speed through 27 furnished homes for 54 minutes. | never | **never**<br>passes<br>He slowed down 24 times in 10 minutes, mostly for less than 0.1 s. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#not-falling-off-things) |
| **Hangs at rugs and door sills.** 48 tries each at 0.10 to 0.25 m/s, straight and slanted: how often he gets no further for 2 s. | no more often than walk v2, give or take 3 | **rugs of 6 and 8 mm 5 and 15 times, sills of 6 and 10 mm 5 and 18**<br>**short**<br>2 too often at the rug of 8 mm. Walk v2 on the same robot 1, 7, 1 and 11. On the soft sole, which decides, v3.2 hung 16 and 22 times at 8 and 10 mm, v2 15 and 22. | Walk v3.2, get-up v4<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| **Hangs at rugs and door sills, on the soft sole.** The same 48 tries each on springs like the drawn sole, which is closer to the real robot: how often he gets no further for 2 s. A new walk mustn't hang more often than walk v2. | none set | **16 at a rug of 8 mm, 22 at a sill of 10 mm**<br>With the simulated sole corrected at heel and toe. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| **Driven about over rugs and sills, on the soft sole.** Somebody drives him over rugs of 8 mm and sills of 10 mm for 16 minutes each, at any angle and in slight curves. A new walk may hang at most a quarter more often than walk v2. | no falls | **no falls. Hung 6 times at 255 edges of rugs and 40 times at 137 sills**<br>passes<br>He also stopped for nothing, 28 times at the rugs and 35 at the sills. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| **Driven over the edge of a 10 mm rug.** How often he falls, 72 tries for each speed: straight ahead and in curves. | none set | **0 of 72 at 0.25 m/s, 0 of 72 at 0.30** | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md) |
| **How far he walks on after he's told to stop.** From full speed, 24 tries. | none set | **5 to 8 cm** | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#not-falling-off-things) |
| **Driven over sills and rugs on harder and worn soles.** Falls in one hour each on sole v2.1 as planned, twice as stiff, four times as stiff and worn to half its ribs. Nobody measures the printed sole, so its stiffness stays unknown until he walks. That's why a walk is judged on all four alike: a new one may not fall more often than the one in use on each, on the three hard ones together and on all four, as far as chance lets us tell. | none set | **0 / 0 / 2 / 0 falls**<br>As planned, twice and four times as stiff, worn, with the simulated sole corrected at heel and toe. Hung at 98 of 3161 edges. Both falls were at sills. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |

<details><summary>Older results, and how to run these tests again</summary>

**Over the edge of an 8 mm rug** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3 | 24 of 24 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 24 of 24 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Over the edge of a 12 mm rug** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3 | 12 of 24 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 17 of 24 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Rugs on a soft sole** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, sole v2 | ~~38 of 48, and 9 of 24~~ | No longer valid: the table with sole v2's force was calculated too coarsely: at 3 mm it said 95 N, and the sole gives 62. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v1.1 | 42 of 48, and 11 of 24 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**Falls off a table, a bed or a stair** (goal: never)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 23 of 800 | **short**<br>All after a shove, which nothing here can stop. 521 without the guard. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#not-falling-off-things) |
| Walk v2 | 2 of 240 | **short**<br>Both after a shove, which nothing here can stop. 158 without the guard. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#not-falling-off-things) |
| Walk v2 | 0 of 240 | passes<br>160 without the guard. Being pushed over an edge isn't in this. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#not-falling-off-things) |
| Walk v1.1 | 0 of 240 | passes<br>150 without the guard. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/0f77320/robot/README.md) |
| Walk v1.1 | 1 of 240 | **short**<br>After a shove. 160 without the guard. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/dc26ffe/robot/README.md) |

**Stands still for nothing at home** (goal: never)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | never | passes<br>He slowed down 24 times in 10 minutes, mostly for less than 0.1 s. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#not-falling-off-things) |
| Walk v1.1 | once, for 0.3 s | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/0f77320/robot/README.md) |

**Hangs at rugs and door sills** (goal: no more often than walk v2, give or take 3)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | rugs of 6 and 8 mm 5 and 15 times, sills of 6 and 10 mm 5 and 18 | **short**<br>2 too often at the rug of 8 mm. Walk v2 on the same robot 1, 7, 1 and 11. On the soft sole, which decides, v3.2 hung 16 and 22 times at 8 and 10 mm, v2 15 and 22. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v3.2, get-up v4 | rugs of 6 and 8 mm 5 and 12 times, sills of 6 and 10 mm 4 and 17 | **short**<br>Walk v2 on the same robot 1, 7, 1 and 16. On the soft sole, which decides, v3.2 hangs less. | Calculated Dec 30, 2026 |
| Walk v2 | rugs of 6 and 8 mm 3 and 10 times, sills of 6 and 10 mm 3 and 15 | passes<br>Another run gave 4, 8, 4 and 13. | Calculated Dec 30, 2026 |
| Walk v3 | rugs of 6 and 8 mm 9 and 19 times, sills of 6 and 10 mm 9 and 31 | **short**<br>Driven about freely for 30 minutes he hung 94 times at 553 edges of 8 mm rugs, walk v2 7 times at 472. | Calculated Dec 30, 2026 |

**Hangs at rugs and door sills, on the soft sole** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | 16 at a rug of 8 mm, 22 at a sill of 10 mm | With the simulated sole corrected at heel and toe. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v3.2, get-up v4, sole v2.1 | 20 at a rug of 8 mm, 25 at a sill of 10 mm | Walk v2 on the same robot 24 and 24. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v2.1 | 27 at a rug of 8 mm, 35 at a sill of 10 mm | On MuJoCo's plain floor it's 8 and 14. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/eb7e944/training/README.md) |

**Driven about over rugs and sills, on the soft sole** (goal: no falls)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | no falls. Hung 6 times at 255 edges of rugs and 40 times at 137 sills | passes<br>He also stopped for nothing, 28 times at the rugs and 35 at the sills. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| Walk v2, sole v2.1 | 5 falls. Hung 38 times at 269 edges of rugs and 41 times at 104 sills | **short**<br>On MuJoCo's plain floor, in 30 minutes each, 7 at 472, 23 at 243 and no fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/eb7e944/robot/README.md) |

**Driven over the edge of a 10 mm rug** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 0 of 72 at 0.25 m/s, 0 of 72 at 0.30 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md) |
| Walk v2 | 2 of 72 at 0.25 m/s, 7 of 72 at 0.30 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1e2cf2d/robot/README.md) |

**How far he walks on after he's told to stop** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 5 to 8 cm |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#not-falling-off-things) |
| Walk v2 | 3 to 6 cm |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1e2cf2d/robot/README.md) |

**Driven over sills and rugs on harder and worn soles** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | 0 / 0 / 2 / 0 falls | As planned, twice and four times as stiff, worn, with the simulated sole corrected at heel and toe. Hung at 98 of 3161 edges. Both falls were at sills. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v3.2, get-up v4, sole v2.1 | 0 / 1 / 0 / 1 falls | As planned, twice and four times as stiff, worn. Hung at 83 of 3158 edges. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v4, sole v2.1 | 10 / 8 / 4 / 3 falls | As planned, twice and four times as stiff, worn. Hung at 311 of 2866 edges. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v2.1 | 12 / 6 / 5 / 2 falls | Planned / twice / four times as stiff / worn. A state of walk v3.1, v31p-6000, had 0 / 15 / 9 / 4: by chance alone as many more in 40 of 100 cases on all four, but in 3 of 100 on the three hard ones. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b537f61/robot/README.md) |

**To run them again,** from the top folder:

```
# Over the edge of an 8 mm rug; Over the edge of a 12 mm rug
cd training && uv run judge.py walk
# Rugs on a soft sole
cd training && uv run judge.py walk --sole v2
# Rugs on a soft sole, walk v2, sole v1.1
cd training && uv run judge.py walk --sole v1.1
# Falls off a table, a bed or a stair; Falls off where the camera can't see the floor below
cd robot && uv run judge_edges.py
# Stands still for nothing at home
cd robot && uv run judge_edges.py --homes
# Hangs at rugs and door sills
cd training && uv run judge_edges.py
# Hangs at rugs and door sills, walk v3
cd training && uv run judge_edges.py tried/walk-v3.onnx
# Hangs at rugs and door sills, walk v3.2, get-up v4; Hangs at rugs and door sills, walk v3.2, get-up v4; Hangs at rugs and door sills, on the soft sole, walk v3.2, get-up v4, sole v2.1; Hangs at rugs and door sills, on the soft sole, walk v3.2, get-up v4, sole v2.1
cd training && uv run pick_walk.py --short
# Hangs at rugs and door sills, on the soft sole
cd training && uv run pick_walk.py
# Driven about over rugs and sills, on the soft sole
cd robot && uv run judge_blocked.py --tries 0 --minutes 16 --only rugs sills --sole v2.1
# Driven over the edge of a 10 mm rug
cd robot && uv run judge_rugs.py --drive 10
# How far he walks on after he's told to stop
cd robot && uv run judge_stopping.py
# Driven over sills and rugs on harder and worn soles
cd robot && uv run judge_soles.py
```

</details>

## Something in the way

He has to notice when a wall, a chair leg or a hand stops him, and stand.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Stays up when something stops him.** Held, a foot caught, walls, a door frame, a chair leg, a hand from the side: 480 tries. | always | **480 of 480**<br>passes | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| **Notices it.** How often he noticed, of the tries in which he really got nowhere. | none set | **318 of 325**<br>Mostly 1.2 to 1.7 s after touching. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| **Stops although nothing is there.** 30 minutes each on a flat floor, while turning, with shoves, and over 485 edges of 8 mm rugs. | none set | **0, 0, 1 and 18 times**<br>Over 479 edges, and 30 times at 252 hard door sills of 10 mm. Walk v2 on the same robot 0, 0, 0 and 1, and 9 at 220 sills. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| **Building steps that work in their order.** Every step taken apart again: ways out, keys and plugs, with only the parts on him that are on by then. | all | **all 41**<br>passes<br>Steps that add parts. Before, four could not work: neck, legs, feet and neck collar. The first hip turn servo rubs 0.16 mm past a screw's head. | Hip bracket v1.5<br>Calculated Dec 30, 2026 |

<details><summary>Older results, and how to run these tests again</summary>

**Stays up when something stops him** (goal: always)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 480 of 480 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| Walk v2 | 480 of 480 | passes<br>Added up from the table there. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#when-something-is-in-the-way) |

**Notices it** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 318 of 325 | Mostly 1.2 to 1.7 s after touching. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| Walk v2 | 283 of 300 | Counted again after the step counter changed. Mostly 1.3 to 1.7 s after touching. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md#when-something-is-in-the-way) |
| Walk v2 | 289 of 305 | Added up from the table there. Mostly 1.4 s after touching. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#when-something-is-in-the-way) |

**Stops although nothing is there** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 0, 0, 1 and 18 times | Over 479 edges, and 30 times at 252 hard door sills of 10 mm. Walk v2 on the same robot 0, 0, 0 and 1, and 9 at 220 sills. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/robot/README.md#when-something-is-in-the-way) |
| Walk v2 | 0, 0, 0 and 9 times | Counted again after the step counter changed. Over 472 edges, and 20 times at 243 hard door sills of 10 mm. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md#when-something-is-in-the-way) |
| Walk v2 | 0, 0, 1 and 6 times | And 30 times at 246 hard door sills of 10 mm. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#when-something-is-in-the-way) |

**To run them again,** from the top folder:

```
# Stays up when something stops him; Notices it; Stops although nothing is there
cd robot && uv run judge_blocked.py
# Building steps that work in their order
cd hardware/model && uv run build_order.py
```

</details>

## Wandering

He walks through furnished homes by himself.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Bumps into things.** Furnished homes he had never seen, with a person walking about. Glass doors don't count here. | none set | **20 times in 6 hours, in 72 homes**<br>14 times the person's shoe or leg, 6 times a black bed frame as high as his head, which the camera hardly sees. He turns in curves now. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| **Walks into glass doors.** The camera can't see glass that goes down to the floor. | none set | **44 times in 6 hours, in 32 of 72 homes** | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| **Glass doors with a strip of tape.** Tape or stickers 12 to 30 cm above the floor. | never | **never, in an hour in 12 homes**<br>passes | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |
| **Gets stuck.** The same homes. | none set | **twice in 6 hours, in 72 homes** | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| **Falls while wandering.** The same homes. | never | **never, in 6 hours in 72 homes**<br>passes | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| **How much of the floor he gets to.** In homes as they are, 5 minutes each. | none set | **72 %** | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| **Stays off thick rugs by himself.** 17 homes with a 12 mm rug. | none set | **got onto it in 1 of 21**<br>Other homes than before. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1e2cf2d/robot/README.md) |
| **Hits on the gears while wandering.** How often a minute the gears carry more than 3 N·m, on the springs of the soft sole. | under 50 a minute | **286 a minute**<br>**short**<br>291 when he only turns on the spot. Straight ahead it is already about 270. | Walk v2, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| **Hangs at rugs and door sills.** 20 homes with rugs and door sills of 8 mm, 40 minutes. He stands there although nothing is in his way. | never | **never, over 85 edges**<br>passes<br>Again with the turn at edges, on the robot of December 30. | Walk v2<br>Calculated Dec 30, 2026 |
| **Turns back at rugs and door sills.** 48 homes with rugs and door sills of 8 mm, 3.2 hours, with a person walking about. How often he doesn't get over the edge and steps back. | none set | **at 36 of 833**<br>96 homes, 6.4 hours, with the calmer person, now that he soon forgets a shoe. Before at 28 of 776 in the same homes, and that many more come by chance in 24 of 100 cases. No fall, never stuck. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ca793cc/robot/README.md) |
| **Falls at home on the soft sole.** 96 homes with rugs and door sills of 8 mm, 6.4 hours, with a person walking about, on the springs of sole v2.1. | never | **none in 240 homes**<br>passes<br>16 hours in new homes, so less than about once in 4 hours in 95 of 100 cases. Never stuck, 283 hard hits on the gears in 10 minutes. With somebody always at his feet, in 120 homes for 8 hours, he fell once. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/ce4d071/robot/README.md) |
| **Trips over somebody's shoe.** 60 homes, 4 hours on the soft sole, with somebody who keeps walking past his feet, far more than a real person would. Falls, and how often a shoe held him with his nose down for longer than a second. | none set | **fell once, held once**<br>120 new homes, 8 hours, with the simulated sole corrected at heel and toe. Without the rule that stops him when his nose goes down, in the same homes: fell twice, held 12 times. Held that much less often comes by chance in under 1 of 1000 cases. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/ce4d071/robot/README.md) |
| **Stuck beside a way out.** 120 homes, 8 hours on the soft sole, with somebody who keeps walking past his feet, far more than a real person would. For how long he stands stuck although there is a way out between the furniture and the shoes. Waiting until there is room doesn't count. | none set | **170 s in 8 hours**<br>The same homes, now that he forgets a shoe after 15 s, and what came by itself as soon as he sees the floor behind it again. That much less comes by chance in 3.5 of 100 cases. He fell twice and not once, was held by a shoe once as before, and turned back at 42 edges as before. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ca793cc/robot/README.md) |
| **Wanders on a slippery floor.** 142 homes, 9.5 hours on the soft sole, with a grip of 0.3 between sole and floor. Everywhere else here it is 0.6. | none set | **6 falls**<br>In the same homes with the usual floor he never fell. He also turned back at 77 of 1266 edges, and there at 43 of 1267. At a grip of 0.4 nothing showed, in 96 other homes. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](../robot/README.md#what-has-to-be-right-on-the-real-robot) |
| **Wanders with worn gears.** 143 homes, 9.5 hours on the soft sole, while every leg joint can move 2 degrees although its servo holds still. The maker allows 0.5 for a new servo. | none set | **65 % more hard hits on the gears**<br>26748 hits, and 16226 without play in the same homes. 4 falls and not none, which comes by chance in 6 of 100 cases. At 0.5 degrees nothing showed, in 96 other homes. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](../robot/README.md#what-has-to-be-right-on-the-real-robot) |
| **Wanders when something else is off.** 96 homes, 6.4 hours each time on the soft sole, with one thing off: servos 8 or 15 % weaker, feeling 10 or 20 ms later, the motion sensor or the depth camera 2 degrees askew. A first look, not tried again in other homes. | none set | **0 to 3 falls each**<br>3 falls with the motion sensor askew to the back, 2 to the left, otherwise none, and none for the usual robot. A grip of 0.4, servos 15 % weaker, 1 degree of play and 10 ms later all at once: 6 falls. | Walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](../robot/README.md#what-has-to-be-right-on-the-real-robot) |

<details><summary>Older results, and how to run these tests again</summary>

**Bumps into things** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 20 times in 6 hours, in 72 homes | 14 times the person's shoe or leg, 6 times a black bed frame as high as his head, which the camera hardly sees. He turns in curves now. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| Walk v2 | 21 times in 8 hours, in 60 homes | All but one were the person's shoe or leg. Blind he bumps into things 42 times in 10 minutes. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |
| Walk v1.1 | 17 times in 9 hours, in 36 homes |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/686ef5a/robot/README.md) |
| Walk v1 | ~~once in about 20 minutes, in 48 homes~~ | No longer valid: the simulated camera mixed up some materials. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/a252a6a/robot/README.md) |

**Walks into glass doors** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 44 times in 6 hours, in 32 of 72 homes |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| Walk v2 | 49 times in 5 hours, in 28 of 60 homes |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |
| Walk v1.1 | 22 times in 3 hours, in 14 of 36 homes |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/686ef5a/robot/README.md) |

**Glass doors with a strip of tape** (goal: never)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | never, in an hour in 12 homes | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |
| Walk v1.1 | never, in 3 hours | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/686ef5a/robot/README.md) |

**Gets stuck** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | twice in 6 hours, in 72 homes |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| Walk v2 | 5 times in 8 hours |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |
| Walk v1.1 | 3 times in 9 hours |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/686ef5a/robot/README.md) |

**Falls while wandering** (goal: never)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | never, in 6 hours in 72 homes | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| Walk v2 | in 1 of 60 homes | **short**<br>He was put down on a 12 mm rug there and had to step off it. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |
| Walk v1.1 | never, in 9 hours | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/686ef5a/robot/README.md) |

**How much of the floor he gets to** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 72 % |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| Walk v2 | 71 % |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |
| Walk v1.1 | 75 % |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/686ef5a/robot/README.md) |

**Stays off thick rugs by himself** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | got onto it in 1 of 21 | Other homes than before. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1e2cf2d/robot/README.md) |
| Walk v2 | got onto it in 3 of 17 | 13 of 17 before a rug's edge counted as in the way. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |

**Hangs at rugs and door sills** (goal: never)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | never, over 85 edges | passes<br>Again with the turn at edges, on the robot of December 30. | Calculated Dec 30, 2026 |
| Walk v2 | never, over 95 edges | passes<br>Made with the command below. | Calculated Dec 30, 2026 |

**Turns back at rugs and door sills** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | at 36 of 833 | 96 homes, 6.4 hours, with the calmer person, now that he soon forgets a shoe. Before at 28 of 776 in the same homes, and that many more come by chance in 24 of 100 cases. No fall, never stuck. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ca793cc/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | at 42 of 800 | 120 homes, 8 hours, with somebody always at his feet. 35 times neither side helped, 6 times his nose went down twice at the edge itself, without any shoe, and once he bumped into something. Without the rule about his nose at 32 of 850, all because neither side helped. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ca793cc/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | at 72 of 2066 | 240 new homes, 16 hours, with the simulated sole corrected at heel and toe. Without the rule that stops him when his nose goes down at 74 of 2119 in the same homes, so it costs him no edges there. With somebody always at his feet, 120 homes, at 42 of 800 and without the rule at 32 of 850. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/ce4d071/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | at 28 of 818 | 96 homes, 6.4 hours, with the simulated sole corrected at heel and toe. On the sole before the correction at 39 of 835 in the same homes, which can be chance. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v3.2, get-up v4, sole v2.1 | at 28 of 543 | 60 homes, 4 hours on the soft sole, now that he stops when his nose goes down. Without that at 22 of 545. That many more come by chance in 8 of 100 cases, just above the 5 that were set as the limit beforehand. No fall and never stuck, with it and without. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/01a950f/robot/README.md) |
| Walk v2 | at 11 of 749 | 96 homes, 6.4 hours, with head v4.6. 810 hard hits on the gears in 10 minutes. The mark for the next walk. | Calculated Dec 30, 2026 |
| Walk v2 | at 7 of 353 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/91c9ec0/robot/README.md) |

**Falls at home on the soft sole** (goal: never)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | none in 240 homes | passes<br>16 hours in new homes, so less than about once in 4 hours in 95 of 100 cases. Never stuck, 283 hard hits on the gears in 10 minutes. With somebody always at his feet, in 120 homes for 8 hours, he fell once. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/ce4d071/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | none in 96 homes | passes<br>With the simulated sole corrected at heel and toe, and he stops when his nose goes down. Turned back at 28 of 818 edges, 296 hard hits on the gears in 10 minutes, never stuck. The same homes on the sole before the correction: no fall either, 39 of 835 edges, 420 hits. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/6cc0ad7/training/README.md#how-the-walk-was-judged) |
| Walk v3.2, get-up v4, sole v2.1 | once in 96 homes | **short**<br>With everything as it is in main since December 31. He fell over the shoe of the person walking past him. Turned back at 25 of 783 edges, 402 hard hits on the gears in 10 minutes, never stuck. Another computer gives slightly other falls. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/30daa29/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | 2 times, in 2 of 96 homes | **short**<br>Both forward, with the person touching him. Turned back at 32 of 853 edges, 417 hard hits on the gears in 10 minutes, stuck 4 times in 2 homes. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v4, sole v2.1 | 14 times | **short**<br>On the same robot as walk v3.2. Turned back at 44 of 845 edges, 4337 hard hits on the gears in 10 minutes. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, sole v2.1 | 25 times, in 20 of 96 homes | **short**<br>Mostly forward at a sill or a rug. 4192 hard hits on the gears in 10 minutes, turned back at 60 of 889 edges. A state of walk v3.1, v31p-6000: 2 falls, 389 hits, 38 of 1011 edges. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b537f61/robot/README.md) |

**Trips over somebody's shoe** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | fell once, held once | 120 new homes, 8 hours, with the simulated sole corrected at heel and toe. Without the rule that stops him when his nose goes down, in the same homes: fell twice, held 12 times. Held that much less often comes by chance in under 1 of 1000 cases. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/ce4d071/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | never fell, held once | He stops when his nose goes down, and the second time he steps back. Without that, on the same robot and computer, he fell twice and was held 11 times. Held that much less often comes by chance in 2 of 100 cases, the falls alone in 25. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/01a950f/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | fell 3 times, held 9 times | Tried and not used: when the first side doesn't get him over an edge, he takes it for a shoe and steps back, and he stops when his nose goes down. With both he fell once and was held once, but at edges he turned back 1.4 to 1.7 times as often. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/2e4b183/robot/README.md) |

**Stuck beside a way out** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4, sole v2.1 | 170 s in 8 hours | The same homes, now that he forgets a shoe after 15 s, and what came by itself as soon as he sees the floor behind it again. That much less comes by chance in 3.5 of 100 cases. He fell twice and not once, was held by a shoe once as before, and turned back at 42 edges as before. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ca793cc/robot/README.md) |
| Walk v3.2, get-up v4, sole v2.1 | 377 s in 8 hours | Counted once a second when the homes were played again. He kept away for 5 minutes from where he had bumped into a shoe, and shoes stayed in his map for 40 s after they were gone. Another 396 s the person and the furniture left him no room. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/ca793cc/robot/README.md) |

**To run them again,** from the top folder:

```
# Bumps into things; Walks into glass doors; Gets stuck; Falls while wandering; How much of the floor he gets to; Stays off thick rugs by himself
cd robot && uv run judge_wander.py --with depth --homes 60 --minutes 5 --set stroll=1
# Glass doors with a strip of tape
cd robot && uv run judge_wander.py --with depth --homes 60 --minutes 5 --set stroll=1 tape=1
# Stays off thick rugs by himself, walk v2
cd robot && uv run judge_rugs.py --wander 12 --homes 24
# Hits on the gears while wandering
cd robot && uv run judge_wander.py --with depth --homes 24 --first 500 --minutes 2.5 --set stroll=1 --sole v2.1
# Hangs at rugs and door sills
cd robot && uv run judge_wander.py --with depth --homes 20 --first 900 --minutes 2 --set rugs=8 sills=8
# Turns back at rugs and door sills
cd robot && uv run judge_wander.py --with depth --homes 48 --first 900 --minutes 4 --set stroll=1 rugs=8 sills=8
# Turns back at rugs and door sills, walk v2
cd robot && uv run judge_wander.py --with depth --homes 96 --first 900 --minutes 4 --set stroll=1 rugs=8 sills=8
# Turns back at rugs and door sills, walk v3.2, get-up v4, sole v2.1
cd robot && uv run judge_wander.py --with depth --sole v2.1 --homes 60 --first 900 --minutes 4 --set stroll=1 rugs=8 sills=8
# Turns back at rugs and door sills, walk v3.2, get-up v4, sole v2.1; Falls at home on the soft sole
cd robot && uv run judge_wander.py --with depth --sole v2.1 --homes 96 --first 900 --minutes 4 --set stroll=1 rugs=8 sills=8
# Turns back at rugs and door sills, walk v3.2, get-up v4, sole v2.1
cd robot && uv run judge_unlike.py run out --only usual "no nose rule" --homes 240
# Turns back at rugs and door sills, walk v3.2, get-up v4, sole v2.1
cd robot && uv run judge_wander.py --with depth --sole v2.1 --first 1000 --minutes 4 --homes 120 --set busy=1 rugs=8 sills=8
# Turns back at rugs and door sills, walk v3.2, get-up v4, sole v2.1
cd robot && uv run judge_wander.py --with depth --sole v2.1 --first 1000 --minutes 4 --homes 96 --set stroll=1 rugs=8 sills=8
# Falls at home on the soft sole, walk v3.2, get-up v4, sole v2.1
cd robot && uv run judge_unlike.py run out --only usual --homes 240
# Trips over somebody's shoe
cd robot && uv run judge_wander.py --with depth --sole v2.1 --homes 60 --first 930 --minutes 4 --set busy=1 rugs=8 sills=8
# Trips over somebody's shoe, walk v3.2, get-up v4, sole v2.1
cd robot && uv run judge_unlike.py run out --only usual "no nose rule" --homes 120 --busy
# Stuck beside a way out
cd robot && uv run judge_wander.py --with depth --sole v2.1 --homes 120 --first 1000 --minutes 4 --set busy=1 rugs=8 sills=8
# Wanders on a slippery floor
cd robot && uv run judge_unlike.py run out --only usual "grip 0.3" --first 1096 --homes 144
# Wanders with worn gears
cd robot && uv run judge_unlike.py run out --only usual "play 2" --first 1096 --homes 144
# Wanders when something else is off
cd robot && uv run judge_unlike.py run out --only usual "servos 8 % weaker" "servos 15 % weaker" "10 ms later" "20 ms later" "motion sensor 2 ahead" "motion sensor 2 back" "motion sensor 2 left" "camera 2 down" "camera 2 up" "camera 2 left"
```

</details>

## Strength of the parts

How many times over a printed part holds the load. 1.0 is just enough, and the goal has a reserve on top.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Hip carrier.** Holds the two bearings the legs hang from. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **2.03 and 1.79**<br>passes<br>With the soft strip on the rear belly. With TPU half and twice as hard it is still 1.73 in the worst of the 45 falls that push hardest on his back. | Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Front deck with the neck plate.** Holds the neck servo and both hip turn servos. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **1.20 in the hardest fall**<br>passes<br>It just reaches 1.2. Tried with the hardest moments of all falls, not with every single one: only one fall of them is below 1.47. A finer mesh may take another 1 to 3% off. | Inner frame v1.10, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/d9e3c2a/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Back cage.** Carries battery, motion sensor and power board. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **3.33 and 2.25**<br>passes<br>With the soft strip on the rear belly. A long steel screw is inside each of its two feet. | Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Battery cradle.** Holds battery, charging jack and switch. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **2.72 and 2.17**<br>passes<br>With the soft strip on the rear belly. With TPU half and twice as hard it is still 2.07. | Battery cradle v3.5, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Nod and turn link with its cheek.** The whole head hangs on it. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **1.71 and 1.33**<br>passes | Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Neck plates.** Hold the nod servo on the neck servo's horns. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **1.98 and 1.67**<br>passes<br>The right plate. The left one holds 2.03 and 1.84, and 2.36 of 2 when he gets up. | Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Turn and tilt link with the head yoke.** Joins the servo that turns the head to the one that tilts it. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **1.63 and 1.28**<br>passes<br>Fall 190 of the night, mirrored: the hub of an antenna hits the floor. | Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Head servo holder.** The cap on the tilt servo that carries the head. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **2.00 and 1.61**<br>passes | Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, ordinary steps.** A million of them. The whole leg hangs on this part. | 1.3 or more | **2.01**<br>passes | Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, hardest moment of walking.** It comes back thousands of times, so the reserve is larger. | 2 or more | **2.18**<br>passes<br>In the walk straight backward at 0.3 m/s, where v1.5 held about 1.8 by the same program. | Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, getting up.** The hardest time he gets up after a fall. It comes back often, so the reserve is larger. | 2 or more | **2.24**<br>passes | Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, in a fall.** The hardest of the simulated falls. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **1.68 and 1.44**<br>passes | Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, dropped from 10 cm.** Not needed for normal use: nobody is going to drop him. | none set | **1.08** | Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Upper hip block, in a fall.** The cap on the servo that leans the leg. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **3.34 and 2.87**<br>passes | Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Lower hip block, in a fall.** Holds the leg in its bearing. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **2.30 and 2.08**<br>passes | Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Lower hip block, ordinary steps.** A million of them. | 1.3 or more | **3.94**<br>passes | Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Thigh plates.** The two plates that carry the knee. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **2.03 and 1.57**<br>passes<br>The inner plate. The outer one holds 2.90 and 2.50. | Legs v3.2, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Inner shin plate.** Takes the knee's force down to the ankle. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **2.88 and 2.40**<br>passes<br>Hard walking decides: 2.63 of 2. | Shin plates v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Outer shin plate.** Joins knee and ankle on the outside. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **3.26 and 2.67**<br>passes | Shin plates v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Foot plate and foot arms.** Carry him at every step. | 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one | **3.70 and 3.08**<br>passes<br>The foot plate. The arms hold 4.36 and 3.23 and more. | Feet v3.4, head v4.14, walk v3.2, get-up v4, sole v2.1<br>Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Is the strength program right?.** Against a held beam and a plate with a hole from the textbook, and against bearing rings and bars calculated by hand. | none set | **within 5 % of the textbook, on coarse and fine meshes**<br>A hole, a shoulder and a beam on a screw, each on three meshes. Before, a coarse mesh made a sharp corner look 24 % stronger, and next to a screw the answer changed by up to 15 % with the mesh. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/10743f9/hardware/model/LOADS.md#how-far-to-trust-strengthpy) |
| **The body's covers, lifted by them.** Three times his weight in two hands, one at the front half of the body and one at the back. | 1.2 or more | **2.8**<br>passes<br>1 is where the plastic cracks. If one hand holds nothing but one side of the tail, it is 1.1. | Body v4, tail cover v5<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/c01e9e0/hardware/body/README.md) |
| **Hit at which the back's covers begin to crack.** The floor hits the tail or the rear belly. They may crack, the frame behind them may not. | none set | **at about 500 N on the tail's face, 370 N on its corner, 430 N on the belly's back edge and 225 N on the belly's side**<br>The hardest falls push harder than that, so covers can crack there. None comes off. | Body v4, tail cover v5<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/c01e9e0/hardware/body/README.md) |
| **Hit at which the tail's corner breaks through.** The floor pushes on the rear right corner of the tail until the cover tears. From where it touches the battery's cradle, the cradle gets the push too. | none set | **touches the cradle at about 1,500 N and starts to tear through at about 1,900 N**<br>By the plastic maker's strength, with a stiff frame behind it and nothing pushing on the belly. | Body v4, tail cover v5<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/acfbc6e/hardware/model/README.md) |

<details><summary>Older results, and how to run these tests again</summary>

**Hip carrier** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.03 and 1.79 | passes<br>With the soft strip on the rear belly. With TPU half and twice as hard it is still 1.73 in the worst of the 45 falls that push hardest on his back. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~2.18 and 1.87~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>With the soft strip on the rear belly. With TPU half and twice as hard it is still 1.87 in the 45 falls that push hardest on his back. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/7c0ae97/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | 1.55 and 1.03 | **short**<br>The hardest fall hits the left edge of tail and rear belly. A soft strip on the rear belly is being drawn, and a slightly stronger carrier. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/e2d395c/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~about 1.14 in the hardest one~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>A first number for fall 141, onto the tail's rear right corner: more of it goes into the hip carrier than we thought. It gets stronger, don't print it from this version. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/0f2bc07/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.67 and 1.33~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Now with the floor's hits on tail and belly. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.7, head v4.13, walk v2, get-up v4, sole v2.1 | ~~2.42~~ | No longer valid: the floor's hits on tail and belly were missing from its loads. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | 2.53 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | ~~2.76~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.4, walk v2, get-up v3, sole v2.1 | 2.82 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1, walk v2, get-up v3, sole v2 | ~~2.7~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Front deck with the neck plate** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Inner frame v1.10, head v4.14, walk v3.2, get-up v4, sole v2.1 | 1.20 in the hardest fall | passes<br>It just reaches 1.2. Tried with the hardest moments of all falls, not with every single one: only one fall of them is below 1.47. A finer mesh may take another 1 to 3% off. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/d9e3c2a/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1 | 1.15 in the hardest fall | **short**<br>Too weak beside the hip servos' inner roof screws. Only tried in a selection of falls. A stronger deck is being judged. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.12 in the hardest fall~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>With the soft strip on the rear belly. Only in the 45 falls that push hardest on his back, also with TPU half and twice as hard. The deck gets stronger, and then it is judged in full. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | about 1.6 and 0.80 | **short**<br>The hardest fall hits the rear belly from behind and below, and pulls at one hook of the deck. A soft strip on the rear belly is being drawn. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/e2d395c/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.00 in the hardest one~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Too weak for one new fall, onto the tail's rear right corner with 1,960 N. It gets stronger, don't print it from this version. The number for 99 of 100 falls isn't there yet. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/b554634/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.53 and 1.40~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Now with the floor's hits on tail and belly. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.7, head v4.13, walk v2, get-up v4, sole v2.1 | ~~1.83~~ | No longer valid: the floor's hits on tail and belly were missing from its loads. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.6, walk v2, get-up v3, sole v2.1 | 1.66 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | 1.48 | **short**<br>When he gets up it holds 1.95 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | ~~1.55~~ | No longer valid: calculated with too coarse a look at the stress.<br>When he gets up it holds 2.03 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.4, walk v2, get-up v3, sole v2.1 | 1.65 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1, walk v2, get-up v3, sole v2 | ~~1.7~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Back cage** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1 | 3.33 and 2.25 | passes<br>With the soft strip on the rear belly. A long steel screw is inside each of its two feet. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.9, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~3.33 and 2.27~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>With the soft strip on the rear belly. A long steel screw is inside each of its two feet. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | 2.43 and 1.68 | passes<br>With a long steel screw inside each of its two feet. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/e2d395c/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.69 and 1.13~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Too weak for the same fall. It gets stronger, don't print it from this version. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/b554634/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.8, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.79 and 1.29~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Now with the floor's hits on the tail. The battery pulls at its two feet, each has a long steel screw inside. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.7, head v4.13, walk v2, get-up v4, sole v2.1 | ~~1.67~~ | No longer valid: the floor's hits on tail and belly were missing from its loads.<br>In the hardest single fall, to both sides. It is still the one that was short before. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.6, head v4.10, walk v2, get-up v4, sole v2.1 | 1.10 | **short**<br>In one of 100 falls, with every part at its true weight. The next hardest leaves 2.10. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8549ebc/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | 1.54 | passes<br>Just so. The battery pulls at its two feet. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | ~~1.50~~ | No longer valid: calculated with too coarse a look at the stress.<br>Just so. The battery pulls at its two feet. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.4, walk v2, get-up v3, sole v2.1 | 1.11 | **short**<br>The battery pulls at its two feet. The screws there move in v1.5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1, walk v2, get-up v3, sole v2 | ~~1.3~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>At its two lower front corners, where it is screwed under the front deck. The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Battery cradle** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Battery cradle v3.5, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.72 and 2.17 | passes<br>With the soft strip on the rear belly. With TPU half and twice as hard it is still 2.07. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v3.5, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~2.50 and 2.04~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>With the soft strip on the rear belly. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v3.4, head v4.13, walk v3.2, get-up v4, sole v2.1 | 2.37 and 1.65 | passes<br>With a small bevel at its back that isn't in v3.4 yet. The covers go past it. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/e2d395c/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v3.4, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.69 and 1.51~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>The covers go past it now. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v3.3, head v4.13, walk v2, get-up v4, sole v2.1 | ~~1.71~~ | No longer valid: the floor's hits on tail and belly were missing from its loads. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v3.1, walk v2, get-up v3, sole v2.1 | 1.73 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v3, walk v2, get-up v3, sole v2.1 | 1.37 | **short**<br>Counted one by one, 1 of 439 falls is below 1.5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v2, walk v2, get-up v3, sole v2 | ~~1.6~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>Cradle v3 with the power button hasn't been judged. The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Nod and turn link with its cheek** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | 1.71 and 1.33 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.80 and 1.44~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.62 and 1.31~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.5, head v4.13, walk v2, get-up v4, sole v2.1 | 1.56 | passes<br>In the hardest single fall, to both sides. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.2, walk v2, get-up v3, sole v2.1 | 1.59 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | 1.12 | **short**<br>All that twists the head goes through the four screws of the driving horn. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/body/frame/README.md) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | ~~1.48~~ | No longer valid: the calculation let the turn servo's free horn hold against turning, which it can't. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | ~~1.55~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1, walk v2, get-up v3, sole v2 | ~~1.5~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Neck plates** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | 1.98 and 1.67 | passes<br>The right plate. The left one holds 2.03 and 1.84, and 2.36 of 2 when he gets up. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.89 and 1.58~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>The right plate. The left one holds 1.94 and 1.76. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.73 and 1.54~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>The right plate. The left one holds 1.84 and 1.58. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.5, head v4.13, walk v2, get-up v4, sole v2.1 | 1.50 | **short**<br>The right plate, a hair below 1.5 in one mirrored fall of 160. The left one holds 1.85. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.2, walk v2, get-up v3, sole v2.1 | 1.75 | passes<br>Both plates. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.1, walk v2, get-up v3, sole v2.1 | 1.32 | **short**<br>The left one. When he gets up it holds 1.79 of 2. The right one holds 1.56 in a fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.1, walk v2, get-up v3, sole v2.1 | ~~1.56~~ | No longer valid: calculated with too coarse a look at the stress.<br>The left one. The right one holds 1.73. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2, walk v2, get-up v3, sole v2.1 | 1.47 | **short**<br>The right one. The left one holds 1.56. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |

**Turn and tilt link with the head yoke** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | 1.63 and 1.28 | passes<br>Fall 190 of the night, mirrored: the hub of an antenna hits the floor. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.59 and 1.25~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>Fall 190 of the night: he falls onto his right side, and the hub of the right antenna hits the floor. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.57 and 1.15~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Short in one fall of 859, in which an antenna's hub hits the floor with 614 N. Accepted, because it doesn't break in that one either. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/b554634/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.56 and 1.16~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Short in one fall of 856, in which an antenna's hub hits the floor with 614 N. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.5, head v4.13, walk v2, get-up v4, sole v2.1 | 1.45 | **short**<br>In the hardest single fall, mirrored. 4 of 160 are below 1.5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.2, walk v2, get-up v3, sole v2.1 | 1.65 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | 1.42 | **short**<br>It gives first at the edge of a screw's seat. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | ~~1.51~~ | No longer valid: calculated with too coarse a look at the stress.<br>Printed tilted by 45 degrees. Counted one by one, 1 of 439 falls is just below 1.5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1, walk v2, get-up v3, sole v2 | ~~1.3~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>It breaks first at the turn servo's lower left screw. We leave it at that: a new link is 16 g of plastic. The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Head servo holder** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.00 and 1.61 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.96 and 1.56~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.7, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.85 and 1.57~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.5, head v4.13, walk v2, get-up v4, sole v2.1 | 1.94 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.4, walk v2, get-up v3, sole v2.1 | 1.87 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8086f93/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2, walk v2, get-up v3, sole v2.1 | 2.17 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2, walk v2, get-up v3, sole v2.1 | ~~2.70~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |

**Hip bracket, ordinary steps** (goal: 1.3 or more)

| Tested on | Result | | When |
|---|---|---|---|
| Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.01 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.97~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v3.2, get-up v4, sole v2.1 | 2.05 | passes | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v2, get-up v4, sole v2.1 | 2.72 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6065a67/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, head v4.13, walk v2, get-up v4, sole v2.1 | 2.97 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 1.97 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 1.94 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | ~~2.03~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.2, walk v2, get-up v3, sole v2.1 | ~~1.96~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.1, walk v2 | 1.44 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket v1 | 1.13 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket stock | 0.58 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Hip bracket, hardest moment of walking** (goal: 2 or more)

| Tested on | Result | | When |
|---|---|---|---|
| Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.18 | passes<br>In the walk straight backward at 0.3 m/s, where v1.5 held about 1.8 by the same program. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.96~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>In one walk, straight backward at 0.3 m/s. The next hardest of 950 walks is above 2. Hip bracket v1.6 gets more plastic there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v3.2, get-up v4, sole v2.1 | 2.79 | passes | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v2, get-up v4, sole v2.1 | 2.14 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6065a67/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, head v4.13, walk v2, get-up v4, sole v2.1 | 2.15 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 2.41 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | ~~2.00~~ | No longer valid: rounded up. It is 1.998, just short.<br>Exactly at its limit. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 1.998 | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/89215f1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | ~~2.12~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.2, walk v2, get-up v3, sole v2.1 | ~~2.16~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.1, walk v2 | about 1.9 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket v1 | 2.02 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket stock | 1.02 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Hip bracket, getting up** (goal: 2 or more)

| Tested on | Result | | When |
|---|---|---|---|
| Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.24 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~2.32~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>The hardest of 1,492 get-ups, half of them mirrored. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.97~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>In one get-up of 749. Accepted: 2.0 is there for loads that come back thousands of times. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/b554634/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~2.21~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>The hardest of 732 get-ups, half of them mirrored. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v2, get-up v4, sole v2.1 | 2.51 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6065a67/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, head v4.13, walk v2, get-up v4, sole v2.1 | 2.51 | passes<br>The hardest of 383 get-ups. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, head v4.10, walk v2, get-up v4, sole v2.1 | 2.23 | passes<br>The hardest of 86 get-ups, with every part at its true weight. Get-up v3 comes to 2.11 on the same robot. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8549ebc/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 2.15 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 1.88 | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |

**Hip bracket, in a fall** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1 | 1.68 and 1.44 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~1.69 and 1.38~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.63 and 1.47~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v2, get-up v4, sole v2.1 | 1.69 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6065a67/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, head v4.13, walk v2, get-up v4, sole v2.1 | 1.69 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 1.61 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 1.45 | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | ~~1.54~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind.<br>When he gets up it's right at its limit: 1.997 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.2, walk v2, get-up v3, sole v2.1 | ~~1.56~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind.<br>It has nothing to spare: 2.02 of 2 when he gets up. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1 | 1.41 | **short**<br>Not calculated again for v1.1 and walk v2. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket stock | 0.56 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Hip bracket, dropped from 10 cm** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Hip bracket v1.6, head v4.14, walk v3.2, get-up v4, sole v2.1 | 1.08 |  | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v3.2, get-up v4, sole v2.1 | 1.10 |  | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.5, head v4.13, walk v2, get-up v4, sole v2.1 | 1.10 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6065a67/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, head v4.13, walk v2, get-up v4, sole v2.1 | 1.12 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 1.14 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 0.97 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | ~~1.03~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.2, walk v2, get-up v3, sole v2.1 | ~~1.04~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.1, walk v2 | about 1.0 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket v1 | 1.13 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket stock | 0.54 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Upper hip block, in a fall** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | 3.34 and 2.87 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~3.16 and 2.76~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~2.97 and 2.56~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.13, walk v2, get-up v4, sole v2.1 | 3.19 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, walk v2, get-up v3, sole v2.1 | 3.08 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, walk v2, get-up v3, sole v2.1 | ~~3.19~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3, walk v2, get-up v3, sole v2.1 | 3.31 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |

**Lower hip block, in a fall** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.30 and 2.08 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~2.19 and 1.97~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.86 and 1.69~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.13, walk v2, get-up v4, sole v2.1 | 1.86 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | 1.98 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | ~~1.97~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2 | 1.89 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip blocks stock | 0.31 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Lower hip block, ordinary steps** (goal: 1.3 or more)

| Tested on | Result | | When |
|---|---|---|---|
| Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | 3.94 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~3.76~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.13, walk v3.2, get-up v4, sole v2.1 | 3.05 | passes | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, head v4.13, walk v2, get-up v4, sole v2.1 | 4.26 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | 4.86 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | ~~4.89~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2 | 4.28 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip blocks stock | 0.57 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Thigh plates** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Legs v3.2, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.03 and 1.57 | passes<br>The inner plate. The outer one holds 2.90 and 2.50. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Legs v3.2, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~2.06 and 1.64~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>The inner plate. The outer one holds 2.88 and 2.49. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Legs v3.2, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~1.63 and 1.32~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>The inner plate. The outer one holds 2.27 and 1.77. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Legs v3.2, head v4.13, walk v2, get-up v4, sole v2.1 | 1.56 | passes<br>The inner plate. The outer one holds 2.45. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Legs v3.2, walk v2, get-up v3, sole v2.1 | 1.62 | passes<br>The inner plate. The outer one holds 2.46. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Legs v3.2, walk v2, get-up v3, sole v2.1 | ~~1.69~~ | No longer valid: calculated with too coarse a look at the stress.<br>The inner plate. The outer one holds 2.65. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |

**Inner shin plate** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Shin plates v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | 2.88 and 2.40 | passes<br>Hard walking decides: 2.63 of 2. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~2.79 and 2.38~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>Hard walking decides: 2.61 of 2. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~2.63 and 2.30~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>Hard walking decides: 2.79 of 2. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, head v4.13, walk v2, get-up v4, sole v2.1 | 2.90 | passes<br>In a fall. Hard walking decides: 3.71 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | 2.89 | passes<br>In a fall. Getting up decides: 3.47 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | ~~3.03~~ | No longer valid: calculated with too coarse a look at the stress.<br>In a fall. Getting up decides: 3.52 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1 | 1.60 | passes<br>In ASA only 0.72, which is why it is carbon nylon. A 10 cm drop decides it. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Shin plates v1 | 1.55 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/9454859/docs/decisions.md) |

**Outer shin plate** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Shin plates v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | 3.26 and 2.67 | passes | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~2.79 and 2.15~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~2.61 and 1.48~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, head v4.13, walk v2, get-up v4, sole v2.1 | 1.59 | passes<br>In a fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | 1.61 | passes<br>In a fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | ~~1.79~~ | No longer valid: calculated with too coarse a look at the stress.<br>In a fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3 | 1.51 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Shin plates v1 | 1.49 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/9454859/docs/decisions.md) |

**Foot plate and foot arms** (goal: 1.5 or more in 99 of 100 falls, and 1.2 or more in the hardest one)

| Tested on | Result | | When |
|---|---|---|---|
| Feet v3.4, head v4.14, walk v3.2, get-up v4, sole v2.1 | 3.70 and 3.08 | passes<br>The foot plate. The arms hold 4.36 and 3.23 and more. | Calculated [Jan 1, 2027](https://github.com/GrayM8/bob-the-duck/blob/f2e82c1/hardware/model/LOADS.md#our-parts-weakest-first) |
| Feet v3.4, head v4.14, walk v3.2, get-up v4, sole v2.1 | ~~3.62 and 3.01~~ | No longer valid: right beside screws and edges the program averaged the stress over the wrong bit of plastic, on a mesh that was too coarse there.<br>The foot plate. The arms hold 4.13 and 3.09 and more. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/97ba840/hardware/model/LOADS.md#our-parts-weakest-first) |
| Feet v3.4, head v4.13, walk v3.2, get-up v4, sole v2.1 | ~~3.69 and 2.94~~ | No longer valid: the covers' hits on the floor were counted up to twice too hard, because every point that touched was a spring of its own.<br>The foot plate. The arms hold 4.06 and 2.84 and more. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/433d443/hardware/model/LOADS.md#our-parts-weakest-first) |
| Feet v3.4, head v4.13, walk v2, get-up v4, sole v2.1 | 2.79 | passes<br>The foot plate in a fall. The arms hold 3.4 and more. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7f6919b/hardware/model/LOADS.md#our-parts-weakest-first) |
| Feet v3.4, walk v2, get-up v3, sole v2.1 | 2.91 | passes<br>The foot plate in a fall. The arms hold 3.5 and more. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Feet v3.4, walk v2, get-up v3, sole v2.1 | ~~2.99~~ | No longer valid: calculated with too coarse a look at the stress.<br>The foot plate in a fall. The arms hold 4.2 and more. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Feet v3.1 | 1.80, 1.84 and 1.99 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Feet v2.1 | 1.53, 1.84 and 1.99 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/9454859/docs/decisions.md) |

**Is the strength program right?** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
|  | within 5 % of the textbook, on coarse and fine meshes | A hole, a shoulder and a beam on a screw, each on three meshes. Before, a coarse mesh made a sharp corner look 24 % stronger, and next to a screw the answer changed by up to 15 % with the mesh. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/10743f9/hardware/model/LOADS.md#how-far-to-trust-strengthpy) |
|  | within 4 % for the beam, 5 % for the plate | The program itself, with no part of him. One maker's printed bars broke where it says or later. No print of ours has been tried. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/model/LOADS.md#how-far-to-trust-strengthpy) |

**To run them again,** from the top folder:

```
# Hip carrier; Front deck with the neck plate; Back cage; Battery cradle; Nod and turn link with its cheek; Neck plates; Turn and tilt link with the head yoke; Head servo holder; Hip bracket, ordinary steps; Hip bracket, hardest moment of walking; Hip bracket, getting up; Hip bracket, in a fall; Hip bracket, dropped from 10 cm; Upper hip block, in a fall; Lower hip block, in a fall; Lower hip block, ordinary steps; Thigh plates; Inner shin plate; Outer shin plate; Foot plate and foot arms
cd hardware/model && uv run judge_frame.py
# Is the strength program right?
cd hardware/model && uv run --group dev pytest test_strength.py
# The body's covers, lifted by them
cd hardware/model && uv run cover_shapes.py _out/covers && uv run cover_strength.py _out/covers
# Hit at which the back's covers begin to crack
cd hardware/model && uv run cover_shapes.py _out/covers && uv run cover_strength.py _out/covers --hits
# Hit at which the tail's corner breaks through
cd hardware/model && uv run cover_shapes.py _out/covers && uv run cover_break.py _out/covers corner --middle --step 0.25 --to 5 --until 2000 --size 8 --fine 3
```

</details>

## Wires, gaps and taking apart

Checked on the 3D model, with all joints moving.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Parts that go into each other.** Every part against its neighbors, at rest and with every joint through its whole range. | none | **none**<br>passes<br>With the wider wire tray on its four arms. No two parts come closer than allowed either. | Head v4.10, neck v4.3, neck links v2.3, body v3.9, inner frame v1.6, battery cradle v3.3, hips v4.2, legs v3.2, feet v3.4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/757ba03/hardware/model/README.md) |
| **Wires that go through a part.** All 24 wires that are drawn, in 98 poses. | none | **none, and 13 of 56 touch one**<br>passes<br>In 163 poses. They touch by less than 0.1 mm, mostly where they lie on a part or are tied to it. | Wiring v6<br>Calculated Dec 30, 2026 |
| **Wires that bend too sharply.** Each has a smallest radius that doesn't hurt it. | none | **none of 56**<br>passes<br>The regulator's two pairs, the last ones that were too sharp, bend at 6.2 mm or more now, where 5.6 are needed. | Wiring v6<br>Calculated Dec 30, 2026 |
| **Gap between leg and body.** Every hip, knee and ankle angle the rules allow, combined. | 3 mm or more | **1.1 mm**<br>**short**<br>Between hip carrier and hip bracket, in 56 of 102,564 poses, worst with the hip leaned in by 20 degrees. 1.9 mm at the battery cradle. All else keeps 3 mm. Run on main at ec3c47b. | Body v3.6, inner frame v1.4, battery cradle v3.2, hips v4<br>Calculated Dec 30, 2026 |
| **Head against neck and body.** 8,000 random poses inside the rule for how far the head may move. | nothing touches | **nothing touched**<br>passes | Head v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/1ab609a/hardware/body/README.md) |
| **Every part comes off.** Slides each part out the way the building steps say. | all of them | **720 of 720**<br>passes<br>No part has changed since 718 of 720. The program took the foot covers off before the horn screws, which go in after them. | Body v4, inner frame v1.8, battery cradle v3.4, head v4.14, feet v3.4<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/e211af9/hardware/model/README.md) |
| **How long the hips' cables last.** Hours of walking until the first strand breaks in a cable at the hips or to the knees, by the stricter of two curves for copper. The worst of nine cases for each loop: three lengths, and springy, half soft or fully soft. | 300 hours or more | **1,777 hours**<br>passes<br>To the hip swing servo, with thin strands of 0.05 mm, and 184 hours with ordinary wire. It was 2,944 with walk v2. The knee's cable at the thigh, the weakest until now, went from 1,501 to 3,743. | Wiring v6, hip bracket v1.5, hip blocks v3.1, walk v3.2<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/hardware/model/bending_wire.md) |
| **How long the wires in the head's tray last.** Looks to both sides, 60 degrees each, until the first strand breaks in a wire of the tray that lets the head turn. | 100,000 looks or more | **119,812 looks**<br>passes<br>The second ground wire, with thin strands of 0.05 mm, 26,167 with ordinary wire. The seven thin wires are in there too and last 139,603 or more. | Wiring v6, neck links v2.5<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/933f0df/hardware/model/bending_wire.md) |
| **Wires that go through each other.** Pairs of cables that are deeper in each other than half a wire, in 99 poses. Soft cables may lean on each other. | none | **none**<br>passes<br>In 163 poses. Eight pairs lean on each other, by 0.7 mm at most. | Wiring v6<br>Calculated Dec 30, 2026 |
| **The neck's and the head's wires in small steps.** The loose loops, looked at in 660 leans and nods of the neck, and at every degree of the head's tilt, also with the head turned. The 99 poses of the other tests are far apart, and a loop could go through a part between them. | none goes through a part, and the four cables at the tilt joint don't touch each other | **none, and at least 0.1 mm of air at the tilt joint**<br>passes<br>0.2 to 0.3 mm of air between most of them. | Wiring v6, neck links v2.5<br>Calculated Dec 30, 2026 |
| **Something real holds every part.** A screw, glue, a snap, or its neighbors on all sides. "Lies on" is not enough. | all of them | **all of them**<br>passes<br>Before, the tail, middle, collar, both bellies and the chest only lay on each other. | Body v4, tail cover v5, head v4.14<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/c01e9e0/hardware/model/README.md) |
| **A key reaches the tail's screw.** However the head hangs over his back. | nearly always. Otherwise the head is turned a bit | **in 521 of 525 poses**<br>passes | Body v4, tail cover v5, head v4.13<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/c01e9e0/hardware/model/README.md) |

<details><summary>Older results, and how to run these tests again</summary>

**Parts that go into each other** (goal: none)

| Tested on | Result | | When |
|---|---|---|---|
| Head v4.10, neck v4.3, neck links v2.3, body v3.9, inner frame v1.6, battery cradle v3.3, hips v4.2, legs v3.2, feet v3.4 | none | passes<br>With the wider wire tray on its four arms. No two parts come closer than allowed either. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/757ba03/hardware/model/README.md) |
| Head v4.6, neck v4, neck links v2, body v3.6, inner frame v1.4, battery cradle v3.2, hips v4, legs v3.2, feet v3.4 | none | passes<br>No two parts come closer than allowed either: 81 pairs did on the morning of Dec 30. Some got more air, the others are fine as they are, each with its reason in close_parts.py. | Calculated Dec 30, 2026 |
| Head v4.4, neck v4, neck links v2, body v3.6, inner frame v1.4, battery cradle v3.2, hips v4, legs v3.2, feet v3.4 | none | passes<br>GitHub checks this with every change now, and stops it if two parts overlap. | Calculated Dec 30, 2026 |
| Head v4.4, neck v3.1, neck links v1, body v3.3, inner frame v1.1, battery cradle v3, hips v3, legs v3.1, feet v3.4 | none | passes<br>The closest are 0.1 mm apart: the face and the headlamp's reflector. Run on main at b853552. | Calculated Dec 30, 2026 |

**Wires that go through a part** (goal: none)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v6 | none, and 13 of 56 touch one | passes<br>In 163 poses. They touch by less than 0.1 mm, mostly where they lie on a part or are tied to it. | Calculated Dec 30, 2026 |
| Wiring v5.3 | none, and 11 of 43 touch one | passes<br>They touch by less than 0.1 mm, mostly where they lie on a part or are tied to it. | Calculated Dec 30, 2026 |
| Wiring v5.2, hip bracket v1.3, hip blocks v3.1 | none, and 13 of 43 touch one | passes<br>They touch by less than 0.1 mm, mostly where they lie on a part or are tied to it. | Calculated Dec 30, 2026 |
| Wiring v4 | 4 go through a part, 6 more graze one | **short**<br>The battery's two through the battery bar, the jack's signal wire and the motion sensor's cable near the power board. Run on main at b853552. | Calculated Dec 30, 2026 |

**Wires that bend too sharply** (goal: none)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v6 | none of 56 | passes<br>The regulator's two pairs, the last ones that were too sharp, bend at 6.2 mm or more now, where 5.6 are needed. | Calculated Dec 30, 2026 |
| Wiring v5.3 | 2 of 43 | **short**<br>The regulator's two pairs, where the head tilts beside the turn tray. Before there were 18. | Calculated Dec 30, 2026 |
| Wiring v4 | 11 of 24 are a little too sharp | **short**<br>The worst are the regulator's wires, with 4 mm where 7 are needed. Run on main at b853552. | Calculated Dec 30, 2026 |

**Gap between leg and body** (goal: 3 mm or more)

| Tested on | Result | | When |
|---|---|---|---|
| Body v3.6, inner frame v1.4, battery cradle v3.2, hips v4 | 1.1 mm | **short**<br>Between hip carrier and hip bracket, in 56 of 102,564 poses, worst with the hip leaned in by 20 degrees. 1.9 mm at the battery cradle. All else keeps 3 mm. Run on main at ec3c47b. | Calculated Dec 30, 2026 |
| Body v3.3, inner frame v1.1, battery cradle v3, hips v3 | 0.4 mm | **short**<br>Between hip carrier and hip bracket, in 59 of 102,564 poses, worst with the hip turned and leaned by 20 degrees. 1.9 mm at the battery cradle. Run on main at b853552. | Calculated Dec 30, 2026 |
| Body v3 | 3 mm | passes<br>Some 20,000 poses. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b14c757/hardware/body/README.md) |

**Every part comes off** (goal: all of them)

| Tested on | Result | | When |
|---|---|---|---|
| Body v4, inner frame v1.8, battery cradle v3.4, head v4.14, feet v3.4 | 720 of 720 | passes<br>No part has changed since 718 of 720. The program took the foot covers off before the horn screws, which go in after them. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/e211af9/hardware/model/README.md) |
| Body v4, inner frame v1.8, battery cradle v3.4, head v4.14, feet v3.4 | 718 of 720 | **short**<br>The two foot covers are stopped by an ankle screw after 6 mm. They may have to be tilted: not looked at yet. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/c01e9e0/hardware/model/README.md) |
| Head v4.10, neck v4.3, neck links v2.3, body v3.9, inner frame v1.6, battery cradle v3.3, hips v4.2, legs v3.2, feet v3.4 | 659 of 659 | passes<br>All of them, with the wider wire tray. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/757ba03/hardware/model/README.md) |
| Head v4.6, neck v4, neck links v2, body v3.6, inner frame v1.4, battery cradle v3.2, hips v4, legs v3.2, feet v3.4 | 646 of 646 | passes<br>For the first time all of them. The parts on the head's back, floor and face carrier leave together with it and come apart on the table, as in the building steps. | Calculated Dec 30, 2026 |
| Head v4.4, neck v4, neck links v2, body v3.6, inner frame v1.4, battery cradle v3.2, hips v4, legs v3.2, feet v3.4 | 635 of 641 | **short**<br>The back of the head, the antennas' board and four screws in the head rub by 0.4 to 1.2 mm. The hip swing servos come out on the tilted way that the building step describes. | Calculated Dec 30, 2026 |
| Head v4.4, neck v3.1, neck links v1, body v3.3, inner frame v1.1, battery cradle v3, hips v3, legs v3.1, feet v3.4 | 632 of 640 | **short**<br>Both hip swing servos, the back of the head, the antennas' board and four screws in the head rub by 0.4 to 1.2 mm. Run on main at b853552. | Calculated Dec 30, 2026 |

**How long the hips' cables last** (goal: 300 hours or more)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v6, hip bracket v1.5, hip blocks v3.1, walk v3.2 | 1,777 hours | passes<br>To the hip swing servo, with thin strands of 0.05 mm, and 184 hours with ordinary wire. It was 2,944 with walk v2. The knee's cable at the thigh, the weakest until now, went from 1,501 to 3,743. | Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/hardware/model/bending_wire.md) |
| Wiring v5.3, hip bracket v1.4, hip blocks v3.1, walk v2 | 1,501 hours | passes<br>The knee's cable at the thigh, with thin strands of 0.05 mm, and 125 hours with ordinary wire. The hip swing servo's cable went from 2,262 to 2,944. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a654ce0/hardware/model/bending_wire.md) |
| Wiring v5.2, hip bracket v1.3, hip blocks v3.1, walk v2 | 1,501 hours | passes<br>The knee's cable at the thigh, with thin strands of 0.05 mm. With ordinary wire 125 hours. The first strand broke after about 2 with the loops of wiring v5 and ordinary wire. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ac271ef/hardware/model/bending_wire.md) |

**How long the wires in the head's tray last** (goal: 100,000 looks or more)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v6, neck links v2.5 | 119,812 looks | passes<br>The second ground wire, with thin strands of 0.05 mm, 26,167 with ordinary wire. The seven thin wires are in there too and last 139,603 or more. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/933f0df/hardware/model/bending_wire.md) |
| Wiring v5.2 | 27,587 looks | **short**<br>The cable to the turn servo, with thin strands of 0.05 mm. The seven thin wires that still come in there would last shorter. A flat cable is being looked at. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ac271ef/hardware/model/bending_wire.md) |

**Wires that go through each other** (goal: none)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v6 | none | passes<br>In 163 poses. Eight pairs lean on each other, by 0.7 mm at most. | Calculated Dec 30, 2026 |
| Wiring v5.3 | 7 pairs | **short**<br>All in the neck and the head, where a wider turn tray is on its way. None in the body and the legs. | Calculated Dec 30, 2026 |

**The neck's and the head's wires in small steps** (goal: none goes through a part, and the four cables at the tilt joint don't touch each other)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v6, neck links v2.5 | none, and at least 0.1 mm of air at the tilt joint | passes<br>0.2 to 0.3 mm of air between most of them. | Calculated Dec 30, 2026 |
| Wiring v5.7 | all wires up the neck go through the collar in at least 32 of 2,577 leans and nods | **short**<br>When he leans his neck back by 26 degrees or more with the head level. Found with this test. | Calculated Dec 30, 2026 |

**To run them again,** from the top folder:

```
# Parts that go into each other; Wires that bend too sharply
cd hardware/model && uv run check.py
# Wires that go through a part; Wires that go through each other
cd hardware/model && uv run wire_check.py
# Gap between leg and body
cd hardware/model && uv run leg_room.py
# Head against neck and body
cd hardware/body/design && uv run check_new_head.py
# Every part comes off
cd hardware/model && uv run pull_out.py
# How long the hips' cables last
cd hardware/model && uv run hip_cables.py --worst
# How long the wires in the head's tray last
cd hardware/model && uv run wire_life.py
# The neck's and the head's wires in small steps
cd hardware/model && uv run pytest test_neck_wires.py
# Something real holds every part
cd hardware/model && uv run held.py
# A key reaches the tail's screw
cd hardware/model && uv run pytest test_covers.py
```

</details>

## Power and battery

Currents, fuses, heat, and how long the battery lasts.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Hours of walking.** At 0.25 m/s on one charge, with 6 W for the electronics. | none set | **0.9 hours**<br>54 minutes on his soft sole, until he sits down with a quarter left, with walk v2 49. On a hard floor 46, with walk v2 52. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/hardware/power-board-v3/README.md) |
| **Hours of standing.** On one charge. | none set | **1.7 hours**<br>Until he sits down with a sixth left. With 10 W for the head instead of 6, and the measured curve of his cells. | Walk v3, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a4c3f7b/hardware/power-board-v3/README.md) |
| **Current while walking.** From the battery at 0.25 m/s, only the servos. | none set | **1.7 A**<br>On his soft sole, walk v2 takes 1.9 there. On a hard floor v3.2 takes 2.0 and v2 1.7 to 1.8. | Walk v3.2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| **Highest current.** Over 20 ms, 0.1 s and 1 s, with 2.7 A for the head. | the 7.5 A fuse holds: it carries 10.1 A for at least 0.75 s | **10.2, 9.2 and 6.5 A**<br>passes | Walk v2, get-up v3, power board v3.2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board-v3/README.md#numbers) |
| **Ground at the third hip servo.** How far a strong current lifts it. Too far, and the servos' answers get misread. With worn plugs. | under 0.6 V | **0.45 V**<br>passes<br>0.27 V with good plugs. | Walk v2, get-up v3, wiring v3.2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board/README.md#order-of-tests) |
| **Ground at the ankle's servo.** The same for the cable to knee and ankle. | under 0.6 V | **0.30 V**<br>passes | Walk v2, get-up v3, wiring v3.2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board/README.md#order-of-tests) |
| **Ground at the last neck servo.** The same for the neck, with its second ground wire. | under 0.6 V | **0.16 V**<br>passes<br>0.56 V without that wire. | Walk v2, get-up v3, wiring v3.2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board/README.md#order-of-tests) |
| **A servo cable gets shorted.** Its own fuse has to open, and the main fuse has to stay whole. | only the cable's fuse opens | **it opens within 2 ms, and the main fuse uses up 7 % at most**<br>passes | Power board v3.3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| **All servos stuck.** Each pulls as hard as it can, 12 A or more in all. | the main fuse opens before anything gets too hot | **it opens within 5 s, with the switch Q1 at 57 °C**<br>passes | Power board v3.3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| **Switched on into a short.** How hot the switch Q1 gets inside. | under 175 °C, its limit | **122 °C after walking, 147 °C at most**<br>passes | Power board v3.3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| **Volts lost on the board.** In its copper, at 7 A. | none set | **under 0.05 V** | Power board v3.3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| **The long wire from the head.** How much of the time from a bit's edge to its middle is left at the servo adapter, at 1 Mbit/s. | at least half of the 0.5 microseconds (suggested) | **0.45 of 0.5 microseconds**<br>passes | Power board v3.3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| **The servo adapter breaks.** It puts the battery's 12.6 V on both wires that lead to the computer. This is what arrives at the computer's pins. | 3.8 V at most, what they stand | **3.75 V, for as long as it lasts**<br>passes | Power board v3.3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#12-v-must-never-reach-the-heads-computer) |
| **His program hangs for a moment.** 300 pauses of 0.1 to 3 s at any moment, also between two messages and while the servos wake up, with every kind of power board. | no servo ever pushes before it has its settings | **none did**<br>passes<br>With pretend servos. Pauses up to 0.2 s change nothing, after longer ones all servos start anew. Test 6 of the power board shows it on real ones. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/9732f37/robot/README.md) |
| **Narrow places in the board's copper.** How much warmer than the copper around it the worst one gets, for good at 7 A and for a moment in a short. | under 20 °C for good and 300 °C for a moment, where the board would char | **2 °C for good, 91 °C for a moment. The tightest is 0.2 mm wide and carries 1.3 A**<br>passes<br>Without that place the ground would lose 46 mV instead of 24, and still hold. | Power board v3.3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/91a5ce5/hardware/power-board-v3/README.md#numbers) |

<details><summary>Older results, and how to run these tests again</summary>

**Hours of walking** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 0.9 hours | 54 minutes on his soft sole, until he sits down with a quarter left, with walk v2 49. On a hard floor 46, with walk v2 52. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/hardware/power-board-v3/README.md) |
| Walk v3, get-up v4 | 0.9 hours | Without a break, until he sits down with a fifth left. With 10 W for the head instead of 6, and the measured curve of his cells. The servos' share is still from walk v2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a4c3f7b/hardware/power-board-v3/README.md) |
| Walk v2, get-up v3 | 1.5 hours |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 1.7 hours |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Hours of standing** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3, get-up v4 | 1.7 hours | Until he sits down with a sixth left. With 10 W for the head instead of 6, and the measured curve of his cells. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a4c3f7b/hardware/power-board-v3/README.md) |
| Walk v2, get-up v3 | almost 3 hours |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#the-servo) |

**Current while walking** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v3.2, get-up v4 | 1.7 A | On his soft sole, walk v2 takes 1.9 there. On a hard floor v3.2 takes 2.0 and v2 1.7 to 1.8. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/7b135e2/training/README.md#how-the-walk-was-judged) |
| Walk v2, get-up v3 | 1.6 A |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |

**A servo cable gets shorted** (goal: only the cable's fuse opens)

| Tested on | Result | | When |
|---|---|---|---|
| Power board v3.3 | it opens within 2 ms, and the main fuse uses up 7 % at most | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| Power board v3.2 | it opens within 2 ms, and the main fuse uses up 7 % at most | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board-v3/README.md#numbers) |

**All servos stuck** (goal: the main fuse opens before anything gets too hot)

| Tested on | Result | | When |
|---|---|---|---|
| Power board v3.3 | it opens within 5 s, with the switch Q1 at 57 °C | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| Power board v3.2 | it opens within 5 s, with the switch Q1 at 57 °C | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board-v3/README.md#numbers) |

**Switched on into a short** (goal: under 175 °C, its limit)

| Tested on | Result | | When |
|---|---|---|---|
| Power board v3.3 | 122 °C after walking, 147 °C at most | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| Power board v3.2 | 122 °C after walking, 147 °C at most | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board-v3/README.md#numbers) |

**Volts lost on the board** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Power board v3.3 | under 0.05 V |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1cf0d59/hardware/power-board-v3/README.md#numbers) |
| Power board v3.2 | under 0.05 V |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/power-board-v3/README.md#numbers) |

**To run them again,** from the top folder:

```
# Hours of walking; Hours of standing; Current while walking; Highest current
cd training && uv run currents.py
# Hours of walking, walk v3, get-up v4; Hours of standing, walk v3, get-up v4
cd hardware/power-board-v3 && uv run empty.py
# Current while walking, walk v3.2, get-up v4
cd training && uv run level_head.py --all
# Ground at the third hip servo; Ground at the ankle's servo; Ground at the last neck servo
cd training && uv run python ../hardware/power-board/ground_rise.py
# A servo cable gets shorted; All servos stuck; Switched on into a short; The long wire from the head; The servo adapter breaks
cd hardware/power-board-v3 && uv run simulate.py
# Volts lost on the board
cd hardware/power-board-v3 && uv run drops.py
# His program hangs for a moment
cd robot && uv run pytest test_servo_watch.py
# Narrow places in the board's copper
cd hardware/power-board-v3 && uv run narrow_copper.py --cut
```

</details>

## Sole

How far the soft sole gives way.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Force at 3 mm.** How hard the sole pushes back when it is squeezed flat by 3 mm. | about 95 N, what the walk was judged with | **89 N**<br>passes<br>35 N at 0.5 mm, 50 at 1 mm, 75 at 2 mm. Calculated twice, the second time twice as fine. | Sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-lower-leg-works) |
| **A sole cut from a sheet, only a trial.** Hard hits on the gears in 10 minutes, in all his ways of walking, on soles as foam or sponge rubber could be. He keeps the printed sole. | none set | **0 if it swallows three times as much, 809 if it is half as stiff too**<br>The printed sole has 32. With a straight force line 8, and 212 when it grips like rubber. He fell on none of them. | Walk v3.2, sole v2.1<br>Calculated [Dec 31, 2026](https://github.com/GrayM8/bob-the-duck/blob/b1b9b48/training/README.md#a-sole-cut-from-a-sheet-only-as-a-trial) |

<details><summary>Older results, and how to run these tests again</summary>

**Force at 3 mm** (goal: about 95 N, what the walk was judged with)

| Tested on | Result | | When |
|---|---|---|---|
| Sole v2.1 | 89 N | passes<br>35 N at 0.5 mm, 50 at 1 mm, 75 at 2 mm. Calculated twice, the second time twice as fine. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-lower-leg-works) |
| Sole v2 | 62 N | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-lower-leg-works) |
| Sole v2 | ~~95 N~~ | No longer valid: too coarse for the thin ribs to buckle. The finer calculation gives 62 N. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/bb28118/hardware/body/README.md) |

**To run them again,** from the top folder:

```
# Force at 3 mm
cd hardware/body/frame && uv run squeeze_sole.py whole
# A sole cut from a sheet, only a trial
cd training && uv run judge_sheets.py
```

</details>

## The servo in the simulation

Whether the simulated servo moves like a real one. Everything about walking rests on that.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Moves like nine real servos.** The simulated servo gets the same angles as nine real 12 V servos that other people recorded. | none set | **0.2 to 0.4 degrees off**<br>The servo STS3215 as described in servo.py. A line drawn from its data sheet is 1 to 5 degrees off. The recordings don't tell the currents. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#the-servo) |

<details><summary>How to run these tests again</summary>

**To run them again,** from the top folder:

```
# Moves like nine real servos
cd training && uv run servo_data.py
```

</details>

## Seeing and hearing

Cameras, microphones and speaker.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Is a second, small distance sensor worth it?.** Bumps while wandering with the depth camera alone and with the small sensor beside it, 480 minutes each. | none set | **15 bumps without it, 24 with it**<br>120 of the 480 minutes with walk v2, the rest with v1.1. Within chance of each other, so it was left out. Into glass doors: 54 and 70. | Walk v1.1, walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Does nodding further help him see the floor?.** Bumps while wandering in the same 24 homes, 2 hours each. | none set | **25 bumps with the nod, 37 without**<br>Now in 96 homes, 8 hours each. That can still be chance, but the nod costs nothing, so it stays. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| **He knows where his depth camera was.** For every picture he works out from his servos, his motion sensor and his steps where the camera was when it was taken. How far that is off while he walks. | under 12 mm and 1 degree in 95 of 100 pictures | **1.3 mm and 0.15 degrees**<br>passes<br>The middle one. The worst was 4 mm and 1 degree. With servos and a sensor that are as exact as their data sheets say. Real horns and a real mount will add a degree or so. | Walk v3, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a7a2ffe/robot/README.md) |

<details><summary>Older results, and how to run these tests again</summary>

**Does nodding further help him see the floor?** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 25 bumps with the nod, 37 without | Now in 96 homes, 8 hours each. That can still be chance, but the nod costs nothing, so it stays. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#wandering) |
| Walk v2 | 7 bumps with the nod, 9 without |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#wandering) |

**To run them again,** from the top folder:

```
# Is a second, small distance sensor worth it?
cd robot && uv run judge_wander.py --homes 96 --minutes 5 --set stroll=1
# Does nodding further help him see the floor?
cd robot && uv run judge_wander.py --with depth --homes 24 --minutes 5 --set stroll=1
# He knows where his depth camera was
cd robot && uv run pytest test_seeing.py -s -k camera_was
```

</details>

## To do on the real parts

Only what is strictly necessary, in this order. Everything else he shows in normal use.

Whoever does one adds what came out: `python docs/results.py add its-short-name "what came out" --on "power board v3.3" --passed --note "what it was measured with."`

| | Test | It passes when | Result |
|---|---|---|---|
| 1 | **The small fit test, before the big parts.** Which holes, inserts and gaps really fit, in each plastic. A wrong hole would spoil a part that takes hours to print.<br>`fit-print` | [our sizes for holes and gaps](https://github.com/GrayM8/bob-the-duck/blob/main/hardware/model/design_rules.py) fit, or get changed to the ones that do |  |
| 2 | **One servo with both horns on, before the legs.** How far apart its two horns sit. The free one can slide 0.9 mm on its shaft, and nobody has measured where it ends up.<br>`servo-horns` | it is 36.85 to 37.1 mm from the outside of one horn to the outside of the other, which is what the printed parts leave |  |
| 3 | **The power board, before the battery goes on.** Whether it has a short, cuts the servos' power when the messages stop, blocks a wrong charger, and keeps 12 V away from the computer's pins.<br>`power-board` | all four points of its checklist are right |  |
| 4 | **The first switch-on, hanging on a strap.** Whether all 14 servos come on, and let go when the program hangs.<br>`first-switch-on` | all 14 answer, they let go when the program is frozen and come back without a jerk, and nothing gets too hot to touch |  |

<details><summary>How to do each of them</summary>

1. **The small fit test, before the big parts.** Print the one for each hard plastic, together 9 g and half an hour, and try inserts, screws, the bearings and a servo in it. It also has a screw hole that a thin skin closes, as many big parts do. Program: `cd hardware/model && uv run python fit_test.py`. [More about it](../hardware/model/FIT_TEST.md).
2. **One servo with both horns on, before the legs.** Two minutes with calipers, on one of the 14: put both horns on, tighten their screws and measure. If it's another number, only the spacer in the thigh gets another length, or a shim goes under the free horn. [More about it](../hardware/body/README.md#how-a-lower-leg-works).
3. **The power board, before the battery goes on.** One sitting with a meter, a 9 V block and a car bulb in the battery's place, by [the checklist on the board's page](https://github.com/GrayM8/bob-the-duck/blob/main/hardware/power-board-v3/README.md#before-the-battery-goes-on). [More about it](../hardware/power-board-v3/README.md#before-the-battery-goes-on).
4. **The first switch-on, hanging on a strap.** Hang him up so that his feet touch nothing, with a hand at the key on his back. Switch him on, freeze the program for 2 seconds, and after five minutes feel whether a servo or the power board gets hot. [More about it](../hardware/power-board-v3/README.md#the-first-switch-on).

</details>
