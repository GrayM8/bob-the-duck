# Test results

<!-- Written by results.py from results.json. Don't edit this page: use the commands in results.py. -->

**So far everything here is calculated or simulated on a computer. Nothing has been measured on a real part yet.** What each version is: [versions.md](versions.md). The newest result that still holds is shown, and the older ones are below each table.

## At a glance

| | Tests | Reach the goal | Fall short | Without a goal |
|---|---|---|---|---|
| [Walking](#walking) | 17 | 5 | **5** | 7 |
| [A calm head](#a-calm-head) | 5 | 2 | 0 | 3 |
| [Getting up](#getting-up) | 5 | 2 | **1** | 2 |
| [Falls](#falls) | 7 | 3 | 0 | 4 |
| [Edges and rugs](#edges-and-rugs) | 11 | 2 | **3** | 6 |
| [Something in the way](#something-in-the-way) | 3 | 1 | 0 | 2 |
| [Wandering](#wandering) | 10 | 3 | **1** | 6 |
| [Strength of the parts](#strength-of-the-parts) | 21 | 18 | **1** | 2 |
| [Wires, gaps and taking apart](#wires-gaps-and-taking-apart) | 10 | 9 | **1** | 0 |
| [Power and battery](#power-and-battery) | 15 | 11 | 0 | 4 |
| [Sole](#sole) | 1 | 1 | 0 | 0 |
| [The servo in the simulation](#the-servo-in-the-simulation) | 1 | 0 | 0 | 1 |
| [Seeing and hearing](#seeing-and-hearing) | 2 | 0 | 0 | 2 |

On real parts: **0 of 27** tests done. [The list](#to-do-on-the-real-parts) says in which order.

## What falls short now

| | | Goal | Result | On |
|---|---|---|---|---|
| [Walking](#walking) | **Hits on the gears, in a curve** | under 50 a minute | 24 to 60 a minute | Walk v2 |
| [Walking](#walking) | **Hits on the gears, turning on the spot** | under 50 a minute | 120 to 216 a minute | Walk v2 |
| [Walking](#walking) | **Hits on the gears, sideways** | under 50 a minute | 0, 72 and up to 234 a minute | Walk v2 |
| [Walking](#walking) | **Hits on the gears, backward** | under 50 a minute | 324 to 438 a minute | Walk v2 |
| [Walking](#walking) | **Legs touching the body** | they never touch | touched in 2 of 200 runs | Walk v1, body v1 |
| [Getting up](#getting-up) | **Gets up on a soft sole** | every time | 169 of 200, 10.2 s at worst, with the head as heavy as a slicer counted | Walk v2, get-up v3, sole v2.1 |
| [Edges and rugs](#edges-and-rugs) | **Falls off a table, a bed or a stair** | never | 2 of 240 | Walk v2 |
| [Edges and rugs](#edges-and-rugs) | **Falls off where the camera can't see the floor below** | never | 12 of 200 | Walk v2 |
| [Strength of the parts](#strength-of-the-parts) | **Back cage** | 1.5 or more in the hardest of 400 falls | 1.10 | Inner frame v1.6, head v4.10, walk v2, get-up v4, sole v2.1 |
| [Wires, gaps and taking apart](#wires-gaps-and-taking-apart) | **Gap between leg and body** | 3 mm or more | 1.1 mm | Body v3.6, inner frame v1.4, battery cradle v3.2, hips v4 |
| [Edges and rugs](#edges-and-rugs) | **Driven about over rugs and sills, on the soft sole** | no falls | 5 falls. Hung 38 times at 269 edges of rugs and 41 times at 104 sills | Walk v2, sole v2.1 |
| [Wandering](#wandering) | **Hits on the gears while wandering** | under 50 a minute | 286 a minute | Walk v2, sole v2.1 |

## Walking

How well he walks, and what he copes with. A hit on the gears is a moment in which a leg servo carries more than 3 N·m, which wears its gears out.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Shoves survived.** 288 shoves from all sides while he walks. | none set | **282 of 288** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Shoves survived on a soft sole.** The same 288 shoves, with springs under his feet that push back as hard as the drawn sole. Stricter than a plain floor. | none set | **265 of 288** | Walk v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/80d32b5/training/README.md#how-the-walk-was-judged) |
| **Shoves survived when something is off.** The same 288 shoves with a heavier or lighter head, other soles, a slippery floor, late sensors, a nearly empty battery or more friction in the servos. | none set | **279 to 285 of 288**<br>Fifteen changes, one by one, and four of them at once. | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Speed he really walks.** He is told to walk at 0.10, 0.25 and 0.50 m/s. | none set | **0.11, 0.26 and 0.26 m/s**<br>Walk v2 doesn't get faster than 0.27 m/s. | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Sway.** How far his body leans from left to right at 0.25 m/s, end to end. | none set | **3 degrees** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Hardest step.** The hardest push of the floor at 0.25 m/s, in times his weight. | none set | **2.6 times his weight** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Hits on the gears, straight ahead.** At 0.25 and 0.30 m/s. | under 50 a minute | **0 a minute**<br>passes<br>With 10 % more weight they come back, about 200 a minute. | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, in a curve.** At 0.2 m/s while he turns at 0.7 rad/s. | under 50 a minute | **24 to 60 a minute**<br>**short**<br>60 is a little over the goal. | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, turning on the spot.** At 0.5 and 0.8 rad/s. | under 50 a minute | **120 to 216 a minute**<br>**short** | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, sideways.** At 0.05, 0.10 and 0.15 m/s. | under 50 a minute | **0, 72 and up to 234 a minute**<br>**short** | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, backward.** At 0.05 and 0.10 m/s. | under 50 a minute | **324 to 438 a minute**<br>**short** | Walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Hits on the gears, on a soft sole.** On springs like the drawn sole, ahead at 0.25 m/s and backward at 0.10. Stricter than the ones above. | under 50 a minute | **0 ahead, 0 backward**<br>passes<br>Turning left on the spot at 0.5 rad/s he still has 60 a minute, 38 on average over six conditions, which is the worst direction. All directions together have 5. | Walk v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/80d32b5/training/README.md#how-the-walk-was-judged) |
| **Heat of the servos.** The hottest leg servo at 0.25 m/s, against what it can take for long. | under 1 | **0.51**<br>passes | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **A servo of the neck, or a hip's turn or lean, goes silent.** He has to stop and stay on his feet. Each servo 60 times, while he stood, walked and turned. | he never falls | **never fell in 480 tries**<br>passes<br>Without any other servo or a whole plug he let go at once in 660 of 660 tries, and always stood again once it was back. | Walk v2, get-up v3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/power_board.toml) |
| **Legs touching the body.** Random driving with shoves, 200 runs. | they never touch | **touched in 2 of 200 runs**<br>**short**<br>A thigh touched the tail. The simulated robot still wears body v1. | Walk v1, body v1<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/02363dc/hardware/body/README.md) |
| **How stiffly the servos hold.** Hits above 3 N·m a minute at 0.25 m/s, with the gain we use (20) and the factory's (32). | none set | **0 against 240**<br>The joints shake 38 % less with 20, and he survives 117 of 120 shoves against 113. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/servo_settings.toml) |
| **Sets off when he is told to.** In 7 directions after standing, walking, turning and in front of a wall. The slowest start of 288. | under 1.5 s | **1.0 s**<br>passes<br>Backward in front of a wall. | Walk v2<br>Calculated Dec 30, 2026 |

<details><summary>Older results, and how to run these tests again</summary>

**Shoves survived** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3 | 282 of 288 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 266 of 288 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1 | 277 of 288 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk stock | 232 of 288 | With the 7.4 V servos of that time. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

**Shoves survived on a soft sole** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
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
| Walk v2, get-up v3 | never fell in 480 tries | passes<br>Without any other servo or a whole plug he let go at once in 660 of 660 tries, and always stood again once it was back. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/power_board.toml) |
| Walk v2, get-up v3, sole v2.1 | never fell in 90 tries | passes<br>While he stood. Told to walk on without the neck's lowest servo he fell in 6 of 15, so now he only stands without it. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/power_board.toml) |
| Walk v1.1, get-up v1.1 | never fell | passes<br>Without one of the neck he then walked on in 240 of 240 tries. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/power_board.toml) |

**Sets off when he is told to** (goal: under 1.5 s)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 1.0 s | passes<br>Backward in front of a wall. | Calculated Dec 30, 2026 |
| Walk v3 | once not at all | **short**<br>Backward in front of a wall. After turning it took up to 4.4 s. | Calculated Dec 30, 2026 |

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
# Shoves survived when something is off
cd training && uv run judge.py walk --head 150 --weight 10 --delay 20 --grip 0.3
# Hits on the gears, straight ahead; Hits on the gears, in a curve; Hits on the gears, turning on the spot; Hits on the gears, sideways; Hits on the gears, backward
cd training && uv run judge.py walk --hard-floor 0.016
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
```

</details>

## A calm head

The neck takes away a little of the body's sway, so that the head leans with the body, only less.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **The head leans with the body.** The head's lean to the sides, as a share of the body's. | about 70 % | **66 to 79 %**<br>passes | Head steadying v4, walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Never the other way.** How often the head leans the other way by more than 1 degree, also after shoves. | never | **never**<br>passes | Head steadying v4, walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **How calm the camera's picture is.** How fast it turns at 0.25 m/s, on average. | none set | **24 degrees a second**<br>28 with a still neck. At 0.1 m/s it is 27 instead of 37. | Head steadying v4, walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **What it costs him.** Current from the battery at 0.25 m/s. | none set | **1.60 A with it, 1.59 without** | Head steadying v4, walk v2<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Does calming the head cost him his balance?.** 576 hard shoves and 850 walks over thick rugs and uneven tiles, each with a calm head and with a still neck. | none set | **shoves 525 with it and 523 without, floors 191 and 185**<br>Differences that small are luck. | Head steadying v4, walk v2<br>Calculated Dec 30, 2026 |

<details><summary>How to run these tests again</summary>

**To run them again,** from the top folder:

```
# The head leans with the body; Never the other way; How calm the camera's picture is; What it costs him
cd training && uv run level_head.py --all
# Does calming the head cost him his balance?
cd training && uv run compare.py walk.onnx walk.onnx,level=None
```

</details>

## Getting up

After a fall he gets up by himself, with his legs and his head.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Gets up after a fall.** Dropped and knocked over in every way, 200 tries with other weights, weaker servos, slippery floors and late sensors. | every time | **200 of 200**<br>passes | Walk v2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| **How long it takes.** From lying until he stands, in the middle and at worst. | none set | **2.7 s, 8.8 s at worst** | Walk v2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| **Push on his head.** He props himself on his forehead. The hardest push while getting up. | none set | **196 N** | Walk v2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/training/README.md#how-the-get-up-was-judged) |
| **Gets up on a soft sole.** 100 tries on springs like the drawn sole. | every time | **169 of 200, 10.2 s at worst, with the head as heavy as a slicer counted**<br>**short** | Walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ccc41e0/training/README.md#how-the-get-up-was-judged) |
| **Gets up with slow goals.** After the servos lost their power, his goals move at 2 rad/s at most until he stands. | every time | **24 of 24**<br>passes | Walk v2, get-up v4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/robot/power_board.toml) |

<details><summary>Older results, and how to run these tests again</summary>

**Gets up after a fall** (goal: every time)

| Tested on | Result | | When |
|---|---|---|---|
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
| Walk v2, get-up v4 | 24 of 24 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a3130f7/robot/power_board.toml) |
| Walk v2, get-up v3 | 24 of 24 | passes<br>23 of 24 with 1.5 rad/s, once with 1. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/power_board.toml) |

**To run them again,** from the top folder:

```
# Gets up after a fall; How long it takes; Push on his head
cd training && uv run judge.py getup --hard
# Gets up on a soft sole
cd training && uv run judge.py getup --hard --sole v2
# Gets up on a soft sole, walk v2, get-up v3, sole v1.1
cd training && uv run judge.py getup --hard --sole v1.1
# Gets up on a soft sole, walk v2, get-up v3, sole v2.1; Gets up on a soft sole, walk v3, get-up v3, sole v2.1
cd training && uv run judge.py getup --hard --servo measured --sole v2.1 --tries 200
# Gets up with slow goals
cd training && uv run judge_safety.py slowly
```

</details>

## Falls

What a fall does to him.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Notices a fall in time.** 600 shoves while he walks, some too hard to catch. How long before he lies on the floor he lets go of his joints. | none set | **0.12 s before**<br>300 shoves. 0.10 s with a nearly empty battery and late sensors. | Walk v2, sole v2.1<br>Calculated Dec 30, 2026 |
| **Gives up too early.** The same shoves. How often he lets go although he would have caught himself. | at most 1 in 100 | **0 of 153**<br>passes<br>0 of 137 with a nearly empty battery and late sensors. | Walk v2, sole v2.1<br>Calculated Dec 30, 2026 |
| **Hardest hits on the gears in a fall.** How often a leg servo carries more than 6 N·m, in 70 falls while he walks. | none set | **2.2 a fall**<br>In 35 falls. 4.7 when he holds himself stiff and may aim right at the end stops of his joints, 3.9 when he only lets go. | Walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/README.md) |
| **Shoves lost by letting go.** 288 shoves with and without letting go in a fall. How many he only survives without. | none | **none**<br>passes | Walk v2, get-up v3<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md) |
| **A leg servo or cable loses its power.** How soon he falls at the soonest if he just walks on. He lets go of all joints after 0.2 s, so it has to take clearly longer. | 0.4 s or more | **0.62 s**<br>passes<br>Without a knee plug. With one dead knee 1.6 s. | Walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/power_board.toml) |
| **Cracks in the head's covers.** In how many falls onto a hard floor one of the covers gets a crack of 5 mm or more. | none set | **8 to 43 of 100 falls**<br>The first number with the filament maker's strengths, the second with careful ones. | Head v4.11, walk v2, get-up v4, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8086f93/hardware/model/LOADS.md#the-new-head) |
| **The same on a rug.** In how many falls onto a rug one of the head's covers gets a crack of 5 mm or more. | none set | **0 to 9 of 100 falls** | Head v4.4, walk v2, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#the-new-head) |

<details><summary>Older results, and how to run these tests again</summary>

**Notices a fall in time** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, sole v2.1 | 0.12 s before | 300 shoves. 0.10 s with a nearly empty battery and late sensors. | Calculated Dec 30, 2026 |
| Walk v2 | 0.12 s before | 0.10 s with a nearly empty battery and sensors that are 20 ms late. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md) |

**Gives up too early** (goal: at most 1 in 100)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, sole v2.1 | 0 of 153 | passes<br>0 of 137 with a nearly empty battery and late sensors. | Calculated Dec 30, 2026 |
| Walk v2 | 1 of 365 | passes<br>Counted by training/judge_safety.py. With a nearly empty battery and late sensors 0 of 352. | Calculated Dec 30, 2026 |

**Hardest hits on the gears in a fall** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2, get-up v3, sole v2.1 | 2.2 a fall | In 35 falls. 4.7 when he holds himself stiff and may aim right at the end stops of his joints, 3.9 when he only lets go. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/19343b5/robot/README.md) |
| Walk v2, get-up v3 | 1.5 a fall | 7.6 when he holds himself stiff and may aim right at the end stops of his joints, 5.6 when he only lets go. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md) |

**A leg servo or cable loses its power** (goal: 0.4 s or more)

| Tested on | Result | | When |
|---|---|---|---|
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

**To run them again,** from the top folder:

```
# Notices a fall in time; Gives up too early
cd training && uv run judge_safety.py fall
# Notices a fall in time, walk v2, sole v2.1; Gives up too early, walk v2, sole v2.1
cd training && uv run judge_safety.py fall --sole v2.1 --tries 0.5
# Hardest hits on the gears in a fall
cd training && uv run judge_safety.py gears
# Hardest hits on the gears in a fall, walk v2, get-up v3, sole v2.1
cd training && uv run judge_safety.py gears --sole v2.1 --tries 0.5
# Shoves lost by letting go
cd training && uv run judge_safety.py shoves
# A leg servo or cable loses its power
cd training && uv run judge_safety.py power
# A leg servo or cable loses its power, walk v2, get-up v3, sole v2.1
cd training && uv run judge_safety.py power --sole v2.1 --tries 0.5
# Cracks in the head's covers
cd hardware/model && uv run head_falls.py
# The same on a rug
cd hardware/model && uv run head_falls.py --rug
```

</details>

## Edges and rugs

Rugs and door sills he has to get over, and tables and stairs he must not fall off.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Over the edge of an 8 mm rug.** 24 tries at 0.25 m/s. | none set | **24 of 24** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Over the edge of a 12 mm rug.** 24 tries at 0.25 m/s. Rugs this thick are no-go zones, so he doesn't need it. | none set | **12 of 24** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Rugs on a soft sole.** 8 mm in 48 tries and 12 mm in 24, on springs like the drawn sole. | none set | **42 of 48, and 11 of 24** | Walk v2, sole v1.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
| **Falls off a table, a bed or a stair.** Driven in eight ways by somebody who doesn't watch, 240 tries. | never | **2 of 240**<br>**short**<br>Both after a shove, which nothing here can stop. 158 without the guard. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/67f2330/robot/README.md#not-falling-off-things) |
| **Falls off where the camera can't see the floor below.** Nothing comes back to the depth camera from below the edge, as with a dark, shiny floor. 200 tries. | never | **12 of 200**<br>**short**<br>8 of them after a shove. 6 with the setting "On a table", all after a shove. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#not-falling-off-things) |
| **Stands still for nothing at home.** Driven at full speed through 27 furnished homes for 54 minutes. | never | **never**<br>passes<br>He slowed down 24 times in 10 minutes, mostly for less than 0.1 s. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#not-falling-off-things) |
| **Hangs at rugs and door sills.** 48 tries each at 0.10 to 0.25 m/s, straight and slanted: how often he gets no further for 2 s. | no more often than walk v2, give or take 3 | **rugs of 6 and 8 mm 3 and 10 times, sills of 6 and 10 mm 3 and 15**<br>passes<br>Another run gave 4, 8, 4 and 13. | Walk v2<br>Calculated Dec 30, 2026 |
| **Hangs at rugs and door sills, on the soft sole.** The same 48 tries each on springs like the drawn sole, which is closer to the real robot: how often he gets no further for 2 s. A new walk mustn't hang more often than walk v2. | none set | **27 at a rug of 8 mm, 35 at a sill of 10 mm**<br>On MuJoCo's plain floor it's 8 and 14. | Walk v2, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/eb7e944/training/README.md) |
| **Driven about over rugs and sills, on the soft sole.** Somebody drives him over rugs of 8 mm and sills of 10 mm for 16 minutes each, at any angle and in slight curves. A new walk may hang at most a quarter more often than walk v2. | no falls | **5 falls. Hung 38 times at 269 edges of rugs and 41 times at 104 sills**<br>**short**<br>On MuJoCo's plain floor, in 30 minutes each, 7 at 472, 23 at 243 and no fall. | Walk v2, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/eb7e944/robot/README.md) |
| **Driven over the edge of a 10 mm rug.** How often he falls, 72 tries for each speed: straight ahead and in curves. | none set | **2 of 72 at 0.25 m/s, 7 of 72 at 0.30** | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1e2cf2d/robot/README.md) |
| **How far he walks on after he's told to stop.** From full speed, 24 tries. | none set | **3 to 6 cm** | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/1e2cf2d/robot/README.md) |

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
| Walk v2 | rugs of 6 and 8 mm 3 and 10 times, sills of 6 and 10 mm 3 and 15 | passes<br>Another run gave 4, 8, 4 and 13. | Calculated Dec 30, 2026 |
| Walk v3 | rugs of 6 and 8 mm 9 and 19 times, sills of 6 and 10 mm 9 and 31 | **short**<br>Driven about freely for 30 minutes he hung 94 times at 553 edges of 8 mm rugs, walk v2 7 times at 472. | Calculated Dec 30, 2026 |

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
# Hangs at rugs and door sills, on the soft sole
cd training && uv run pick_walk.py
# Driven about over rugs and sills, on the soft sole
cd robot && uv run judge_blocked.py --tries 0 --minutes 16 --only rugs sills --sole v2.1
# Driven over the edge of a 10 mm rug
cd robot && uv run judge_rugs.py --drive 10
# How far he walks on after he's told to stop
cd robot && uv run judge_stopping.py
```

</details>

## Something in the way

He has to notice when a wall, a chair leg or a hand stops him, and stand.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Stays up when something stops him.** Held, a foot caught, walls, a door frame, a chair leg, a hand from the side: 480 tries. | always | **480 of 480**<br>passes<br>Added up from the table there. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#when-something-is-in-the-way) |
| **Notices it.** How often he noticed, of the tries in which he really got nowhere. | none set | **283 of 300**<br>Counted again after the step counter changed. Mostly 1.3 to 1.7 s after touching. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md#when-something-is-in-the-way) |
| **Stops although nothing is there.** 30 minutes each on a flat floor, while turning, with shoves, and over 485 edges of 8 mm rugs. | none set | **0, 0, 0 and 9 times**<br>Counted again after the step counter changed. Over 472 edges, and 20 times at 243 hard door sills of 10 mm. | Walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md#when-something-is-in-the-way) |

<details><summary>Older results, and how to run these tests again</summary>

**Notices it** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 283 of 300 | Counted again after the step counter changed. Mostly 1.3 to 1.7 s after touching. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md#when-something-is-in-the-way) |
| Walk v2 | 289 of 305 | Added up from the table there. Mostly 1.4 s after touching. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#when-something-is-in-the-way) |

**Stops although nothing is there** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Walk v2 | 0, 0, 0 and 9 times | Counted again after the step counter changed. Over 472 edges, and 20 times at 243 hard door sills of 10 mm. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/4a4715d/robot/README.md#when-something-is-in-the-way) |
| Walk v2 | 0, 0, 1 and 6 times | And 30 times at 246 hard door sills of 10 mm. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/robot/README.md#when-something-is-in-the-way) |

**To run them again,** from the top folder:

```
# Stays up when something stops him; Notices it; Stops although nothing is there
cd robot && uv run judge_blocked.py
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
| **Turns back at rugs and door sills.** 48 homes with rugs and door sills of 8 mm, 3.2 hours, with a person walking about. How often he doesn't get over the edge and steps back. | none set | **at 11 of 749**<br>96 homes, 6.4 hours, with head v4.6. 810 hard hits on the gears in 10 minutes. The mark for the next walk. | Walk v2<br>Calculated Dec 30, 2026 |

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
| Walk v2 | at 11 of 749 | 96 homes, 6.4 hours, with head v4.6. 810 hard hits on the gears in 10 minutes. The mark for the next walk. | Calculated Dec 30, 2026 |
| Walk v2 | at 7 of 353 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/91c9ec0/robot/README.md) |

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
```

</details>

## Strength of the parts

How many times over a printed part holds the load. 1.0 is just enough, and the goal has a reserve on top.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Hip carrier.** Holds the two bearings the legs hang from. | 1.5 or more in the hardest of 400 falls | **2.53**<br>passes | Inner frame v1.5, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Front deck with the neck plate.** Holds the neck servo and both hip turn servos. | 1.5 or more in the hardest of 400 falls | **1.66**<br>passes | Inner frame v1.6, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Back cage.** Carries battery, motion sensor and power board. | 1.5 or more in the hardest of 400 falls | **1.10**<br>**short**<br>In one of 100 falls, with every part at its true weight. The next hardest leaves 2.10. | Inner frame v1.6, head v4.10, walk v2, get-up v4, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8549ebc/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Battery cradle.** Holds battery, charging jack and switch. | 1.5 or more in the hardest of 400 falls | **1.73**<br>passes | Battery cradle v3.1, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Nod and turn link with its cheek.** The whole head hangs on it. | 1.5 or more in the hardest of 400 falls | **1.59**<br>passes | Neck links v2.2, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Neck plates.** Hold the nod servo on the neck servo's horns. | 1.5 or more in the hardest of 400 falls | **1.75**<br>passes<br>Both plates. | Neck links v2.2, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Turn and tilt link with the head yoke.** Joins the servo that turns the head to the one that tilts it. | 1.5 or more in the hardest of 400 falls | **1.65**<br>passes | Neck links v2.2, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Head servo holder.** The cap on the tilt servo that carries the head. | 1.5 or more in the hardest of 400 falls | **1.87**<br>passes | Neck links v2.4, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8086f93/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, ordinary steps.** A million of them. The whole leg hangs on this part. | 1.3 or more | **1.97**<br>passes | Hip bracket v1.4, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, hardest moment of walking.** It comes back thousands of times, so the reserve is larger. | 2 or more | **2.41**<br>passes | Hip bracket v1.4, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, getting up.** The hardest of 381 times he gets up after a fall. It comes back often, so the reserve is larger. | 2 or more | **2.23**<br>passes<br>The hardest of 86 get-ups, with every part at its true weight. Get-up v3 comes to 2.11 on the same robot. | Hip bracket v1.4, head v4.10, walk v2, get-up v4, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8549ebc/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, in a fall.** The hardest of the simulated falls. | 1.5 or more | **1.61**<br>passes | Hip bracket v1.4, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Hip bracket, dropped from 10 cm.** Not needed for normal use: nobody is going to drop him. | none set | **1.14** | Hip bracket v1.4, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Upper hip block, in a fall.** The cap on the servo that leans the leg. | 1.5 or more in the hardest of 400 falls | **3.08**<br>passes | Hip blocks v3.1, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Lower hip block, in a fall.** Holds the leg in its bearing. | 1.5 or more | **1.98**<br>passes | Hip blocks v2.1, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Lower hip block, ordinary steps.** A million of them. | 1.3 or more | **4.86**<br>passes | Hip blocks v2.1, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Thigh plates.** The two plates that carry the knee. | 1.5 or more in the hardest of 400 falls | **1.62**<br>passes<br>The inner plate. The outer one holds 2.46. | Legs v3.2, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Inner shin plate.** Takes the knee's force down to the ankle. | 1.5 or more, in times what the hardest load needs | **2.89**<br>passes<br>In a fall. Getting up decides: 3.47 of 2. | Shin plates v3.1, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Outer shin plate.** Joins knee and ankle on the outside. | 1.5 or more, in times what the hardest load needs | **1.61**<br>passes<br>In a fall. | Shin plates v3.1, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Foot plate and foot arms.** Carry him at every step. | 1.5 or more, in times what the hardest load needs | **2.91**<br>passes<br>The foot plate in a fall. The arms hold 3.5 and more. | Feet v3.4, walk v2, get-up v3, sole v2.1<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| **Is the strength program right?.** Against a held beam and a plate with a hole from the textbook, and against bearing rings and bars calculated by hand. | none set | **within 5 % of the textbook, on coarse and fine meshes**<br>A hole, a shoulder and a beam on a screw, each on three meshes. Before, a coarse mesh made a sharp corner look 24 % stronger, and next to a screw the answer changed by up to 15 % with the mesh. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/10743f9/hardware/model/LOADS.md#how-far-to-trust-strengthpy) |

<details><summary>Older results, and how to run these tests again</summary>

**Hip carrier** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | 2.53 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | ~~2.76~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.4, walk v2, get-up v3, sole v2.1 | 2.82 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1, walk v2, get-up v3, sole v2 | ~~2.7~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Front deck with the neck plate** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Inner frame v1.6, walk v2, get-up v3, sole v2.1 | 1.66 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | 1.48 | **short**<br>When he gets up it holds 1.95 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | ~~1.55~~ | No longer valid: calculated with too coarse a look at the stress.<br>When he gets up it holds 2.03 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.4, walk v2, get-up v3, sole v2.1 | 1.65 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1, walk v2, get-up v3, sole v2 | ~~1.7~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Back cage** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Inner frame v1.6, head v4.10, walk v2, get-up v4, sole v2.1 | 1.10 | **short**<br>In one of 100 falls, with every part at its true weight. The next hardest leaves 2.10. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8549ebc/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | 1.54 | passes<br>Just so. The battery pulls at its two feet. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.5, walk v2, get-up v3, sole v2.1 | ~~1.50~~ | No longer valid: calculated with too coarse a look at the stress.<br>Just so. The battery pulls at its two feet. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1.4, walk v2, get-up v3, sole v2.1 | 1.11 | **short**<br>The battery pulls at its two feet. The screws there move in v1.5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Inner frame v1, walk v2, get-up v3, sole v2 | ~~1.3~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>At its two lower front corners, where it is screwed under the front deck. The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Battery cradle** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Battery cradle v3.1, walk v2, get-up v3, sole v2.1 | 1.73 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v3, walk v2, get-up v3, sole v2.1 | 1.37 | **short**<br>Counted one by one, 1 of 439 falls is below 1.5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Battery cradle v2, walk v2, get-up v3, sole v2 | ~~1.6~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>Cradle v3 with the power button hasn't been judged. The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Nod and turn link with its cheek** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.2, walk v2, get-up v3, sole v2.1 | 1.59 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | 1.12 | **short**<br>All that twists the head goes through the four screws of the driving horn. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/body/frame/README.md) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | ~~1.48~~ | No longer valid: the calculation let the turn servo's free horn hold against turning, which it can't. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | ~~1.55~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1, walk v2, get-up v3, sole v2 | ~~1.5~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Neck plates** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.2, walk v2, get-up v3, sole v2.1 | 1.75 | passes<br>Both plates. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.1, walk v2, get-up v3, sole v2.1 | 1.32 | **short**<br>The left one. When he gets up it holds 1.79 of 2. The right one holds 1.56 in a fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2.1, walk v2, get-up v3, sole v2.1 | ~~1.56~~ | No longer valid: calculated with too coarse a look at the stress.<br>The left one. The right one holds 1.73. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2, walk v2, get-up v3, sole v2.1 | 1.47 | **short**<br>The right one. The left one holds 1.56. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |

**Turn and tilt link with the head yoke** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.2, walk v2, get-up v3, sole v2.1 | 1.65 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ca42f4e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | 1.42 | **short**<br>It gives first at the edge of a screw's seat. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1.2, walk v2, get-up v3, sole v2.1 | ~~1.51~~ | No longer valid: calculated with too coarse a look at the stress.<br>Printed tilted by 45 degrees. Counted one by one, 1 of 439 falls is just below 1.5. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v1, walk v2, get-up v3, sole v2 | ~~1.3~~ | No longer valid: in the simulated falls the antennas held him up like steel rods.<br>It breaks first at the turn servo's lower left screw. We leave it at that: a new link is 16 g of plastic. The loads were recorded on sole v2 with its wrong table, so this gets calculated again. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/frame/README.md#how-strong) |

**Head servo holder** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Neck links v2.4, walk v2, get-up v3, sole v2.1 | 1.87 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8086f93/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2, walk v2, get-up v3, sole v2.1 | 2.17 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Neck links v2, walk v2, get-up v3, sole v2.1 | ~~2.70~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |

**Hip bracket, ordinary steps** (goal: 1.3 or more)

| Tested on | Result | | When |
|---|---|---|---|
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
| Hip bracket v1.4, head v4.10, walk v2, get-up v4, sole v2.1 | 2.23 | passes<br>The hardest of 86 get-ups, with every part at its true weight. Get-up v3 comes to 2.11 on the same robot. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/8549ebc/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 2.15 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 1.88 | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |

**Hip bracket, in a fall** (goal: 1.5 or more)

| Tested on | Result | | When |
|---|---|---|---|
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 1.61 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 1.45 | **short** | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | ~~1.54~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind.<br>When he gets up it's right at its limit: 1.997 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.2, walk v2, get-up v3, sole v2.1 | ~~1.56~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind.<br>It has nothing to spare: 2.02 of 2 when he gets up. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1 | 1.41 | **short**<br>Not calculated again for v1.1 and walk v2. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket stock | 0.56 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Hip bracket, dropped from 10 cm** (goal: none set)

| Tested on | Result | | When |
|---|---|---|---|
| Hip bracket v1.4, walk v2, get-up v3, sole v2.1 | 1.14 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | 0.97 |  | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/6678865/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.3, walk v2, get-up v3, sole v2.1 | ~~1.03~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.2, walk v2, get-up v3, sole v2.1 | ~~1.04~~ | No longer valid: calculated with too coarse a mesh, up to a tenth too kind. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip bracket v1.1, walk v2 | about 1.0 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket v1 | 1.13 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip bracket stock | 0.54 |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Upper hip block, in a fall** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Hip blocks v3.1, walk v2, get-up v3, sole v2.1 | 3.08 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3.1, walk v2, get-up v3, sole v2.1 | ~~3.19~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3690117/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v3, walk v2, get-up v3, sole v2.1 | 3.31 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/c18799d/hardware/model/LOADS.md#our-parts-weakest-first) |

**Lower hip block, in a fall** (goal: 1.5 or more)

| Tested on | Result | | When |
|---|---|---|---|
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | 1.98 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | ~~1.97~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2 | 1.89 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip blocks stock | 0.31 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Lower hip block, ordinary steps** (goal: 1.3 or more)

| Tested on | Result | | When |
|---|---|---|---|
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | 4.86 | passes | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2.1, walk v2, get-up v3, sole v2.1 | ~~4.89~~ | No longer valid: calculated with too coarse a look at the stress. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Hip blocks v2 | 4.28 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |
| Hip blocks stock | 0.57 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/hardware/body/README.md#how-a-hip-and-a-thigh-work) |

**Thigh plates** (goal: 1.5 or more in the hardest of 400 falls)

| Tested on | Result | | When |
|---|---|---|---|
| Legs v3.2, walk v2, get-up v3, sole v2.1 | 1.62 | passes<br>The inner plate. The outer one holds 2.46. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Legs v3.2, walk v2, get-up v3, sole v2.1 | ~~1.69~~ | No longer valid: calculated with too coarse a look at the stress.<br>The inner plate. The outer one holds 2.65. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |

**Inner shin plate** (goal: 1.5 or more, in times what the hardest load needs)

| Tested on | Result | | When |
|---|---|---|---|
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | 2.89 | passes<br>In a fall. Getting up decides: 3.47 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | ~~3.03~~ | No longer valid: calculated with too coarse a look at the stress.<br>In a fall. Getting up decides: 3.52 of 2. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1 | 1.60 | passes<br>In ASA only 0.72, which is why it is carbon nylon. A 10 cm drop decides it. | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Shin plates v1 | 1.55 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/9454859/docs/decisions.md) |

**Outer shin plate** (goal: 1.5 or more, in times what the hardest load needs)

| Tested on | Result | | When |
|---|---|---|---|
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | 1.61 | passes<br>In a fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/38f989e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3.1, walk v2, get-up v3, sole v2.1 | ~~1.79~~ | No longer valid: calculated with too coarse a look at the stress.<br>In a fall. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/3c3b81e/hardware/model/LOADS.md#our-parts-weakest-first) |
| Shin plates v3 | 1.51 | passes | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Shin plates v1 | 1.49 | **short** | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/9454859/docs/decisions.md) |

**Foot plate and foot arms** (goal: 1.5 or more, in times what the hardest load needs)

| Tested on | Result | | When |
|---|---|---|---|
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
| **Every part comes off.** Slides each part out the way the building steps say. | all of them | **659 of 659**<br>passes<br>All of them, with the wider wire tray. | Head v4.10, neck v4.3, neck links v2.3, body v3.9, inner frame v1.6, battery cradle v3.3, hips v4.2, legs v3.2, feet v3.4<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/757ba03/hardware/model/README.md) |
| **How long the hips' cables last.** Hours of walking until the first strand breaks in a cable at the hips or to the knees, by the stricter of two curves for copper. The worst of nine cases for each loop: three lengths, and springy, half soft or fully soft. | 300 hours or more | **1,501 hours**<br>passes<br>The knee's cable at the thigh, with thin strands of 0.05 mm, and 125 hours with ordinary wire. The hip swing servo's cable went from 2,262 to 2,944. | Wiring v5.3, hip bracket v1.4, hip blocks v3.1, walk v2<br>Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a654ce0/hardware/model/bending_wire.md) |
| **How long the wires in the head's tray last.** Looks to both sides, 60 degrees each, until the first strand breaks in a wire of the tray that lets the head turn. | 100,000 looks or more | **119,812 looks**<br>passes<br>The second ground wire, with thin strands of 0.05 mm, 26,167 with ordinary wire. The seven thin wires are in there too and last 139,603 or more. | Wiring v6, neck links v2.5<br>Calculated [Dec 30, 2026](../hardware/model/bending_wire.md) |
| **Wires that go through each other.** Pairs of cables that are deeper in each other than half a wire, in 99 poses. Soft cables may lean on each other. | none | **none**<br>passes<br>In 163 poses. Eight pairs lean on each other, by 0.7 mm at most. | Wiring v6<br>Calculated Dec 30, 2026 |
| **The neck's and the head's wires in small steps.** The loose loops, looked at in 660 leans and nods of the neck, and at every degree of the head's tilt, also with the head turned. The 99 poses of the other tests are far apart, and a loop could go through a part between them. | none goes through a part, and the four cables at the tilt joint don't touch each other | **none, and at least 0.1 mm of air at the tilt joint**<br>passes<br>0.2 to 0.3 mm of air between most of them. | Wiring v6, neck links v2.5<br>Calculated Dec 30, 2026 |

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
| Head v4.10, neck v4.3, neck links v2.3, body v3.9, inner frame v1.6, battery cradle v3.3, hips v4.2, legs v3.2, feet v3.4 | 659 of 659 | passes<br>All of them, with the wider wire tray. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/757ba03/hardware/model/README.md) |
| Head v4.6, neck v4, neck links v2, body v3.6, inner frame v1.4, battery cradle v3.2, hips v4, legs v3.2, feet v3.4 | 646 of 646 | passes<br>For the first time all of them. The parts on the head's back, floor and face carrier leave together with it and come apart on the table, as in the building steps. | Calculated Dec 30, 2026 |
| Head v4.4, neck v4, neck links v2, body v3.6, inner frame v1.4, battery cradle v3.2, hips v4, legs v3.2, feet v3.4 | 635 of 641 | **short**<br>The back of the head, the antennas' board and four screws in the head rub by 0.4 to 1.2 mm. The hip swing servos come out on the tilted way that the building step describes. | Calculated Dec 30, 2026 |
| Head v4.4, neck v3.1, neck links v1, body v3.3, inner frame v1.1, battery cradle v3, hips v3, legs v3.1, feet v3.4 | 632 of 640 | **short**<br>Both hip swing servos, the back of the head, the antennas' board and four screws in the head rub by 0.4 to 1.2 mm. Run on main at b853552. | Calculated Dec 30, 2026 |

**How long the hips' cables last** (goal: 300 hours or more)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v5.3, hip bracket v1.4, hip blocks v3.1, walk v2 | 1,501 hours | passes<br>The knee's cable at the thigh, with thin strands of 0.05 mm, and 125 hours with ordinary wire. The hip swing servo's cable went from 2,262 to 2,944. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/a654ce0/hardware/model/bending_wire.md) |
| Wiring v5.2, hip bracket v1.3, hip blocks v3.1, walk v2 | 1,501 hours | passes<br>The knee's cable at the thigh, with thin strands of 0.05 mm. With ordinary wire 125 hours. The first strand broke after about 2 with the loops of wiring v5 and ordinary wire. | Calculated [Dec 30, 2026](https://github.com/GrayM8/bob-the-duck/blob/ac271ef/hardware/model/bending_wire.md) |

**How long the wires in the head's tray last** (goal: 100,000 looks or more)

| Tested on | Result | | When |
|---|---|---|---|
| Wiring v6, neck links v2.5 | 119,812 looks | passes<br>The second ground wire, with thin strands of 0.05 mm, 26,167 with ordinary wire. The seven thin wires are in there too and last 139,603 or more. | Calculated [Dec 30, 2026](../hardware/model/bending_wire.md) |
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
cd hardware/model && uv run pytest test_wire_check.py
```

</details>

## Power and battery

Currents, fuses, heat, and how long the battery lasts.

| What was tested | Goal | Result | Tested on |
|---|---|---|---|
| **Hours of walking.** At 0.25 m/s on one charge, with 6 W for the electronics. | none set | **1.5 hours** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| **Hours of standing.** On one charge. | none set | **almost 3 hours** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#the-servo) |
| **Current while walking.** From the battery at 0.25 m/s, only the servos. | none set | **1.6 A** | Walk v2, get-up v3<br>Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/training/README.md#how-the-walk-was-judged) |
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
| Walk v2, get-up v3 | 1.5 hours |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |
| Walk v1.1, get-up v1.1 | 1.7 hours |  | Calculated [Dec 29, 2026](https://github.com/GrayM8/bob-the-duck/blob/b853552/docs/decisions.md) |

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
```

</details>

## To do on the real parts

In this order, because the first ones can still change what gets bought or printed.

Whoever does one adds what came out: `python docs/results.py add its-short-name "what came out" --on "sole v2.1" --passed --note "what it was measured with."`

| | Test | It passes when | Result |
|---|---|---|---|
| 1 | **One servo.** Its current while it moves, its strength, friction and heat. Nobody has published the current, and battery, fuses and heat all rest on it.<br>`one-servo` | the motor's kt comes out within 5 % of 2.21, and the current of the moving servo is what the simulation says (suggested) |  |
| 2 | **One sole on the bathroom scale.** Whether the printed sole is as soft as calculated.<br>`sole-scale` | 7 to 8 kg squeeze it by about 2 mm. If it takes more than 11 kg, it is too hard |  |
| 3 | **The depth camera over USB 2, on any computer.** Whether a RealSense D421 works over USB 2 at all. Its data sheet doesn't say. If it can't, the thin cable we planned for the head is out.<br>`camera-usb2` | 480 x 270 at 15 pictures a second for an hour, over USB 2, and the camera never signs off |  |
| 4 | **The board's timer on the breadboard.** Whether the timer that cuts the servos' power works as drawn, before any board is ordered.<br>`timer` | the light stays on with the messages, goes out 0.3 to 0.7 s after the last one, and goes out when the 9 V are gone although messages go on |  |
| 5 | **The depth camera over its own soldered cable.** The second step, after `camera-usb2` at any computer: whether the real D421 sends its pictures to the robot's own computer over the very cable that goes into the head, StarTech USB2AC1MR with the plug we solder. If it can't, it gets a cable with nine wires instead of four. Nothing printed changes for that.<br>`camera-usb` | 480 x 270 at 15 pictures a second for an hour, without a picture missing for longer than 0.2 s and without the camera signing off |  |
| 6 | **Strands of the wire that bends.** Whether they are 0.05 mm thin. The shop doesn't say so, and by a first calculation the cables at the hips break after 2 to 26 hours of walking with ordinary 0.08 mm.<br>`wire-strands` | 20 turns side by side are at most 1.1 mm wide. Strands of 0.08 mm make 1.6 mm |  |
| 7 | **How many bends the cables take.** A cable from the wire chosen for the hips gets bent over a 6 mm rod to the left and to the right until one of its wires breaks. All our hours for the cables rest on two curves that are far apart, and this says which one is right for our wire.<br>`wire-bends-bench` | no break in the first 2,800 bends, what the strict curve says. By the mild one it lasts 21,000 |  |
| 8 | **What the gears take.** A spare servo swings its arm against a steel block, harder and harder, until its teeth give.<br>`servo-gears` | the gears survive the speeds of our hardest hits, which the program prints first (suggested) |  |
| 9 | **Holes and gaps on the printer.** Which holes, inserts and gaps really fit, in each plastic.<br>`fit-print` | the sizes in design_rules.py fit, or get changed to the ones that do (suggested) |  |
| 10 | **How strong the layers are.** Five bars, 10 x 4 mm and printed standing up, in each plastic. The biggest unknown in all strength numbers.<br>`layers` | at least 18 MPa in ASA and 35 MPa in carbon nylon, what we calculate with |  |
| 11 | **An eye's display survives a fall.** A spare display gets the shock of the hardest of 88 calculated falls, 100 times its own weight. Nobody publishes what ours takes.<br>`eye-shock` | no dead pixel, no crack and no loose plug after 5 drops |  |
| 12 | **Pull out an insert.** A brass insert M3 in ASA and in carbon nylon, once lying and once standing on the printer.<br>`insert` | 500 N lying and 300 N standing |  |
| 13 | **One shin plate on a real knee servo.** Whether it tires.<br>`shin-plate` | no white lines at the screws and edges after a night |  |
| 14 | **The finished board without servos.** A car bulb, 12 V and 21 W, sits in the battery's plus wire.<br>`board-shorts` | the bulb stays dark, the head has 12 V with the key in, and the servos' light comes and goes with the messages |  |
| 15 | **The charging side.** Whether wrong chargers are blocked. The bulb goes where the battery goes.<br>`charger-side` | the bulb lights up only with the 12.6 V charger alone, and stays fully dark otherwise |  |
| 16 | **The guard for the computer's pins.** The small board alone, before it goes onto the computer. A 9 V block between both of its wires and ground.<br>`guard-board` | under 3 V at its contacts for pins 32 and 33 |  |
| 17 | **Switch on with all servos.** All 14 servos, limp, on the real battery.<br>`switch-on` | 20 of 20 starts, and the main fuse stays whole |  |
| 18 | **10,000 messages to the servos.** Over the three thin wires through the neck, to all 14 servos at 1 Mbit/s. Once at rest, and once while the neck moves and he walks on a stand.<br>`messages` | fewer than 1 wrong answer in 10,000 |  |
| 19 | **100,000 readings of the motion sensor.** Over its long cable at 400 kHz, while the neck moves and the servos work.<br>`motion-sensor` | not one error |  |
| 20 | **How far the ground rises.** At the last servo of a hip's, a knee's and the neck's cable. Before his first steps.<br>`ground` | under 0.3 V with 2 A on the table, and never over 0.4 V while he walks, or 0.6 V with a foot held |  |
| 21 | **The program freezes.** He hangs on a strap and holds a pose. The program stops for 2 s while somebody bends a knee.<br>`freeze` | the servos' light goes out, and nothing jerks when it comes back |  |
| 22 | **Currents on the real battery.** While he walks and gets up on a stand.<br>`real-current` | never above 7.5 A for a second, nor above 9 A for 0.1 s |  |
| 23 | **Heat with the shell closed.** The fuse F1, the switch Q1, the main switch U1 and the diode D2.<br>`board-heat` | under 70 °C after walking and under 100 °C while charging |  |
| 24 | **Letting go in a fall.** The servos lose their force about 0.13 s before he would count as fallen.<br>`letting-go` | all joints are limp before he hits the floor, and he gets up again afterward (suggested) |  |
| 25 | **Stops at a table's edge.** With the real depth camera, and with a hand under him.<br>`table-edge` | he stops 10 to 20 cm before the edge, every time |  |
| 26 | **How busy the computer is.** Sending the camera's video while it finds the floor and controls the walk.<br>`computer-load` | the walk's control never comes late (suggested) |  |
| 27 | **Hearing while he speaks.** The hearing board was tuned for a bigger speaker than ours.<br>`echo` | he understands somebody 2 m away while he speaks (suggested) |  |

<details><summary>How to do each of them</summary>

1. **One servo.** Half an hour with one servo, its adapter, the 12 V supply, a printed arm, two weights and a watt meter that counts Ah. The program asks for each step and prints its numbers next to ours. Program: `cd training && uv run --with pyserial bench.py COM5`. [More about it](../training/README.md#to-measure-on-a-real-servo).
2. **One sole on the bathroom scale.** Print one sole in TPU 85A, lay it on a bathroom scale, press it down with a board and measure how far it gives. Too hard: make its ribs and walls thinner. [More about it](../hardware/body/README.md#how-a-lower-leg-works).
3. **The depth camera over USB 2, on any computer.** Any ordinary computer does, with a USB 2 cable or a USB 2 port. Try the cable with a phone first: if no files show up on the computer, it can only charge, and the camera would look broken. Install RealSense's own viewer, plug in the camera, and look what the viewer says beside its name: it has to be USB 2, not 3. Choose the depth picture with 480 x 270 and 15 a second, and let it run for an hour. If the viewer doesn't offer that size, write down which ones it does. The same test with the robot's own computer and the soldered cable is the second step, before the head is printed. [More about it](../docs/decisions.md).
4. **The board's timer on the breadboard.** Build U2 with U3 and their small parts on the breadboard, with a light on U2's pin 13. The 9 V block feeds U3. The messages come from the computer's pin 32, or from a USB serial cable with 3.3 V. Send them, stop, send them again, then take the 9 V off. Start the computer once too: the light may blink once then. [More about it](../hardware/power-board-v3/README.md#tests).
5. **The depth camera over its own soldered cable.** Before the head is printed. First take the StarTech cable as it comes, uncut and 1 m long, and let it run for ten minutes: then a fault later on can only come from our plug or the way it lies. Then cut it to its length in the head, which cables.md gives, solder the low plug on as the page says, and tie it down with the same bends and ties as in the head, best on a board with the ways drawn on it. Plug the camera into the robot's computer with it and nothing else, and let RealSense's own viewer or a small program count the pictures for an hour. Do it once more while the regulator lies beside it as in the head and feeds the computer, with both antennas moving. Look up in the system's messages whether the camera ever signed off. [More about it](../hardware/power-board/review/head-5v.md#the-three-usb-cables).
6. **Strands of the wire that bends.** As soon as the wire arrives, before any cable is made from it. Strip 10 cm, take one strand and wind it 20 times round a needle, each turn touching the last. Measure the width of the 20 turns with calipers. Gaps between the turns only make it look too thick, so try again before you send the wire back. Do it for each color. [More about it](../hardware/model/bending_wire.md).
7. **How many bends the cables take.** Only the first servo and its adapter. Make the servo's own cable from the new wire, 40 cm long, and lead it between two smooth 6 mm rods in front of the shaft to the end of the arm. The arm bends it once in two seconds, by itself, overnight: 2,800 bends take 1.6 hours, 21,000 take 12. When a wire breaks, the servo stops answering, and the program says after how many bends. Then once more with ordinary wire, to compare. Program: `cd training && uv run --with pyserial bench.py COM5 --bend`. [More about it](../hardware/model/bending_wire.md).
8. **What the gears take.** Bolt down a steel block that stops the arm, and wear glasses. Half an hour, and the servo is worn out after it. It decides how much he may walk backward and turn on the spot. Program: `cd training && uv run --with pyserial bench.py COM5 --sacrifice`. [More about it](../training/README.md#what-breaks-the-gears).
9. **Holes and gaps on the printer.** Print the fit test, 18 g, and try screws, inserts, a bearing and a servo in it. Program: `cd hardware/model && uv run python fit_test.py`. [More about it](../hardware/model/FIT_TEST.md).
10. **How strong the layers are.** Hang weight on each bar until it breaks, and note the weight and the length it hung on. [More about it](../hardware/model/LOADS.md#what-only-a-test-can-settle).
11. **An eye's display survives a fall.** Screw a spare display to a small printed plate, as in the head, and let it fall 45 cm, first screen up, then screen down, onto a sponge or foam about 2 cm thick. Film it from the side beside a ruler: if the foam gives 9 mm, it was 100 g (2 x height / dent). If it gives more, take firmer foam. Do this before he falls for real. [More about it](../hardware/model/LOADS.md#the-new-head).
12. **Pull out an insert.** Pull on a screw in it, with a scale or with weights. [More about it](../hardware/model/LOADS.md#what-only-a-test-can-settle).
13. **One shin plate on a real knee servo.** Clamp it below, hang 4.5 N·m on it, then let the servo run back and forth against a spring overnight. [More about it](../hardware/model/LOADS.md#what-only-a-test-can-settle).
14. **The finished board without servos.** Key in, then messages, then stop them. Then take one of the key's two wires off, and the other: each has to turn the servos' light off. [More about it](../hardware/power-board-v3/README.md#tests).
15. **The charging side.** First the 12.6 V charger, then a 9 V block in series with it, then the charger backward. [More about it](../hardware/power-board-v3/README.md#tests).
16. **The guard for the computer's pins.** Measure each contact against ground. 9 V there: a diode or the 100 ohm is missing or the wrong way round. Then it must not go onto the computer. [More about it](../hardware/power-board-v3/README.md#tests).
17. **Switch on with all servos.** Switch on 20 times. [More about it](../hardware/power-board-v3/README.md#tests).
18. **10,000 messages to the servos.** Let the program send and count. If only the moving neck makes errors, the wires there have to change. If not, each leg gets an adapter of its own. [More about it](../hardware/power-board-v3/README.md#tests).
19. **100,000 readings of the motion sensor.** Let the program read and count. Otherwise the sensor changes to its other way of talking, SPI, with two more wires. [More about it](../hardware/power-board-v3/README.md#tests).
20. **How far the ground rises.** On the table with a 5.6 ohm, 50 W resistor in the last servo's free socket, 5 seconds at a time. Then with a scope while he walks. [More about it](../hardware/power-board/README.md#order-of-tests).
21. **The program freezes.** Use `kill -STOP`, then `-CONT`. [More about it](../hardware/power-board-v3/README.md#tests).
22. **Currents on the real battery.** The meter on 10 A in the battery's wire, next to the servos' own readings. More than that: a 10 A fuse, and a lower limit in the program. [More about it](../hardware/power-board-v3/README.md#tests).
23. **Heat with the shell closed.** 10 minutes of walking, then an hour of charging, and measure right after with the thermometer without contact. [More about it](../hardware/power-board-v3/README.md#tests).
24. **Letting go in a fall.** First on the bench, then on a strap over something soft. [More about it](../robot/README.md#who-decides).
25. **Stops at a table's edge.** Turn on the setting "On a table" on the page and drive at the edge, on a dull table first, then on a dark and shiny floor below. [More about it](../robot/README.md#not-falling-off-things).
26. **How busy the computer is.** Let him walk about with somebody watching the video, and log how long each round of the control takes. [More about it](../docs/decisions.md).
27. **Hearing while he speaks.** Compare our 2 W speaker with the 5 W one that the board's maker sells. [More about it](../docs/decisions.md).

</details>
