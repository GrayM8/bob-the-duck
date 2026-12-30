# Training and simulation

This runs our robot in [MuJoCo](https://mujoco.org), with its own body, electronics, weights and walk. It can also run the Open Duck Mini v2 it is based on, as published.

Needs [uv](https://docs.astral.sh/uv/). From this folder:

```
uv run drive.py           # drive our robot around with the arrow keys
uv run drive.py --stock   # drive the original
uv run drive.py --full    # drive ours with every part, screw and wire of the 3D model
uv run film.py walk.mp4   # a film of that, walking while its covers fade
uv run pytest             # check that both still walk and ours gets up after a fall
uv run judge.py walk      # speed, drift, servo heat, battery current and shoves survived
uv run judge.py walk --sole v2.1 --servo measured   # the same on springs like the drawn sole: stricter, and shows sliding and landings
uv run judge.py getup     # how well it gets up, and how hard its head hits the floor
uv run judge.py stand     # what each leg servo holds while standing still
uv run judge_edges.py     # whether it gets over rugs and door sills, and how soon it sets off, in every direction
uv run judge_safety.py    # whether the limits for falls, lost power and the servos' gain still fit this walk
uv run level_head.py      # how the head leans with the body while it walks, and what that costs
uv run clearance.py drive   # how close the legs get to the body and each other in random driving
uv run clearance.py limits  # what each joint bumps into first, and at what angle
uv run rooms.py 5         # look at furnished home number 5
```

- `walk.onnx`: our trained walk. It moves the legs, stays up when shoved, and leaves the head free to look around.
- `getup.onnx`: our trained get-up. After a fall it puts the robot back on its feet from any side, using its legs and its head, and then the walk takes over.
- `our_robot.toml`: the servos and electronics, where they go and what they weigh
- [`../hardware/body/`](../hardware/body/): the printed body
- `sim.py`: the simulated robot
- `servo.py`: how the servo in every joint behaves, see [below](#the-servo)
- `drive.py`: the window you drive it in
- `full_model.py`: puts the whole [3D model](../hardware/model/) into the simulator, see [below](#looking-inside-while-it-walks). `film.py` films it, and `side_by_side.py` films two walks or get-ups beside each other.
- `judge.py`: measures a trained policy. It can also try other servos, less servo force (`--limit 80`), more weight, late sensors or a slippery floor: `uv run judge.py --help`
- `judge_edges.py`: walks at rugs and door sills, straight and slanted, and sets off in every direction from standing, after walking and turning, and in front of a wall. A walk can be bad at both although its speeds, gears and shoves look fine: that kept a candidate for walk v3 out.
- `judge_safety.py`: the limits that keep him and his gears safe were found in simulation: when a fall can't be caught any more, how soon to let go without a servo, how slowly he may get up, and the servos' gain. This tries each of them against others with a new walk, and marks one that doesn't hold any more.
- `compare.py`: the same 576 hard shoves and 850 walks over rugs and uneven tiles for two walks, and how often only one of them made it. For differences too small for `judge.py`: `uv run compare.py new.onnx`
- `conditions.py`: one walk under some twenty conditions, such as a heavier head, an empty battery or a slippery floor
- `sole.py`: how the soft sole pushes back, up and sideways, for `judge.py --sole` and for the training. The numbers come from [`squeeze_sole.py`](../hardware/body/frame/squeeze_sole.py).
- `bench.py`: measures one real servo, see [below](#to-measure-on-a-real-servo)
- `servo_data.py`: downloads other people's recordings of real servos and checks `servo.py` against them
- `servo_fit.py`: finds the numbers in `servo.py` from those recordings: `uv run --with cma servo_fit.py`
- `currents.py`: what the servos take from the battery while standing, walking, falling, getting up and pushing at a wall, and how close each of the power board's servo cables comes to its fuse and to a ground that rises too far
- `measure_loads.py`: records what every joint and shell part has to carry in walks, shoves, falls and drops, and writes `hardware/model/loads.json`. `uv run judge_frame.py` in `hardware/model` runs it when it is needed
- `record_joints.py`: records how the joints move while he walks and looks around, for [`wire_life.py`](../hardware/model/wire_life.py), which says how long his cables last. Run it after every new walk
- `level_head.py`: how the head leans compared with the body, and how much the camera's picture sways, with a still neck and with the steadying from [`robot/steady.py`](../robot/steady.py), which the simulated robot has switched on. `uv run judge.py walk --still-neck` judges the walk without it.
- `clearance.py`: gaps between moving parts, exact to the real shapes. `sim_shapes.py` takes those shapes out of the simulator, for this and the tools in `hardware/body/`.
- `rooms.py`: furnished homes to wander in, a different one for every number, with what is hard for a small robot: thin legs, gaps under the sofa and bed, cables, rugs, slippers, somebody's feet and a glass door
- `sensors.py`: what the depth camera (RealSense D421) and the small distance sensor (ST VL53L8CX) would report in them, with their noise, gaps and blind spots. Every number has its source next to it. The wandering that uses them is in [`robot/`](../robot/).
- `learn/`: how the walk and the get-up are trained
- `open_duck/`: files from the Open Duck Mini project, unchanged. See [IMPORTS.md](../IMPORTS.md).

**The simulated robot weighs what the [3D model](../hardware/model/) says,** section by section, with every screw, wire and servo. It has the shapes of our printed parts from there too: `printed/` holds all that `hardware/body/shell/` doesn't have as it is today. After a change there, `uv run simulation.py --write` in `hardware/model/` puts the new weights, places and shapes in, and a test fails until that is done. Differences of up to 1 mm or 5% of a part's volume don't count. Only soles, servos, horns and bearings are still those of the published robot. The policies were trained with every section 10 % lighter to 22 % heavier, so a few grams don't matter. After more than that, judge them again.

## Looking inside while it walks

`uv run drive.py --full` shows everything the 3D model has: covers, frame, servos, electronics, screws and wires, all moving with the joints. The first time it takes a minute or two to build the model, later a few seconds, and only when something changed.

- **Home** makes the covers see-through, then takes them off, then puts them back on. `--covers see-through` starts that way.
- **1 to 5** show or hide covers, frame, servos, electronics and screws, and **V** the wires.

It is only for looking. The parts weigh and touch nothing, so the robot moves exactly as without them (a test checks that to the last digit). The wires follow the joints, but they don't hang, bend or pull, so this doesn't show whether a wire is long enough.

**A film or a picture of it:** `uv run film.py walk.mp4` takes under a minute. `--covers see-through` keeps the covers see-through, and `--moves "1 0 0 0, 4 0.3 0 0.5"` makes it stand for 1 s, then walk forward at 0.3 m/s for 4 s while it turns at 0.5 rad/s. `uv run drive.py --full --film mine.mp4` films what you drive yourself, from where you look at it. The file's name says which version of the robot it shows. For a picture, pause the film and save the frame, or take a studio photo with [`photo.py`](../hardware/body/pictures/).

## What it leaves out

So far: the sensors are perfect, nothing is delayed, the floor is flat and hard, and the antennas don't touch anything. On the stock robot, parts also pass through each other. The real robot will have a harder time.

## How the walk was judged

December 29, 2026, with `judge.py` on the robot as drawn that day (3.1 kg), the measured servo and a battery at 11.1 V. What the versions are: [`docs/versions.md`](../docs/versions.md#walk).

**Hits on the gears above 3 N·m, a minute,** with a floor that gives way about as much as sole v1.1 (`--hard-floor 0.016`):

| Asked for | Walk v1.1 | Walk v2 | Walk v2 really does |
|---|---|---|---|
| Ahead, 0.25 or 0.30 m/s | 198 to 234 | **0** | 0.26 to 0.27 m/s |
| Ahead at 0.2 m/s and turning at 0.7 rad/s | 360 to 390 | 24 to 60 | as asked |
| Turning on the spot, 0.5 / 0.8 rad/s | 342 / 282 to 366 | 120 / 132 to 216 | 0.6 / 0.9 rad/s |
| Sideways, 0.05 / 0.10 / 0.15 m/s | 240 / 240 / 282 to 378 | 0 / 72 / 210 to 234 | 0.06 / 0.13 / 0.19 m/s |
| Backward, 0.05 / 0.10 m/s | 390 / 396 | 324 / 438 | 0.08 / 0.12 m/s |

Our goal was less than 50 in every direction. Only walking ahead and in curves reaches it, and in the stricter test below not even those. **Nobody knows how long the gears last with the rest.** The test on a spare servo decides (`bench.py --sacrifice`). Until then: walk backward only briefly, and turn while walking where there is room. The limits in `robot/control.py` come from this table.

**The sole matters as much as the walk.** One that is twice as stiff as drawn brings 370 to 480 hits a minute even straight ahead. One that is half as stiff brings none there, and less than 50 while turning.

**On the drawn sole.** The simulated floor only gives way straight down, so it can't show a foot that tilts or slips on a soft sole. With `--sole v2.1 --servo measured` each simulated foot stands on springs with the sole's own calculated force, up and sideways, and with ribs that push on each other when squeezed flat (`sole.py`). That is stricter than the floor above, so these numbers don't compare with the ones above. Walk v2, 3.16 kg:

| | Sole v2 | Sole v2.1 |
|---|---|---|
| Shoves survived, of 288 | 265 | 263 |
| Hits above 3 N·m a minute, ahead at 0.10 / 0.25 / 0.30 m/s | 270 / 372 / 540 | 408 / 276 / 240 |
| Backward at 0.10 m/s | 6 | 474 |
| Sideways at 0.15 m/s | 120 | 240 |
| On the spot at 0.5 / 0.8 rad/s | 456 / 222 | 570 / 504 |
| Hardest landing | 91 N | 89 N |
| An edge gets squeezed by, in the middle, ahead at 0.10 / 0.25 m/s | 4.2 / 5.4 mm | 2.8 / 5.0 mm |
| Gets up after a fall, of 200 (get-up v3) | | 195 |

**So the gears take hard hits in every direction,** far more than the floor above shows. The softer sole v2 brings fewer hits in most directions, but its edges get squeezed about 1 mm further, and from about 5 mm on they are hard. That's why v2.1 has thicker ribs.

This page used to compare sole v2 with v1.1. Those numbers came from a calculation that was too coarse: it made v2 nearly as stiff as v2.1 really is.

**Walk v3, tried and not taken.** It learned on these springs and spares the gears, but gets stuck at the edges of rugs and door sills. In a home that weighs more. It's in [`tried/walk-v3.onnx`](tried/). Both on sole v2.1, averages of six conditions (`pick_walk.py`):

| | Walk v2 | Walk v3 |
|---|---|---|
| Hits above 3 N·m a minute, all ways to walk / the worst one | 384 / 586 | **5 / 38** |
| Shoves survived, of 288 | 264 | 265 |
| Speed when asked for 0.10 / 0.25 m/s | 0.10 / 0.26 | 0.10 / 0.24 |
| Sideways when asked for 0.15 m/s | 0.16 | **0.07** |
| Sways ahead at 0.10 / 0.25 m/s | 9.4 / 3.5° | 3.2 / 5.4° |
| Lifts its feet while turning on the spot | 14 to 16 mm | 16 to 18 mm |
| Hardest landing | 101 N | 80 N |
| Hangs for 2 s at a rug of 6 / 8 mm, of 48 tries (`judge_edges.py`) | 4 / 8 | **9 / 19** |
| At a sill of 6 / 10 mm, of 48 | 4 / 13 | **9 / 31** |
| Doesn't set off within 2 s, of 192 | 0 | 4, all backward |
| Gets up after a fall, of 200, with get-up v3 | 195 | 194 |

At an edge it steps onto it with one foot and falls back off, because it holds its body 5 to 8 degrees back. In its own homes test it hung 94 times at 553 edges of 8 mm rugs, walk v2 12 times at 485 (`robot/judge_blocked.py`).

**Edges are much harder on his soft sole than on MuJoCo's plain floor,** and nobody had looked until December 30. The soft sole is closer to the real robot, so it now decides in `pick_walk.py`. Walk v2, on the robot with his real printed parts:

| Walk v2 | Plain floor | Sole v2.1 |
|---|---|---|
| Hangs for 2 s at a rug of 8 mm, of 48 tries | 8 | **27** |
| At a sill of 10 mm, of 48 | 14 | **35** |
| Driven about over rugs of 8 mm (`robot/judge_blocked.py`): hung / edges crossed / falls | 7 / 472 / 0 | **38 / 269 / 1** |
| Over sills of 10 mm | 23 / 243 / 0 | **41 / 104 / 4** |

In one hang we followed step by step, his foot stood on the edge tipped back by 10 degrees, his body leaned back 7, and his weight stayed behind the edge. Then he stepped on the spot. A real rug also gives way, which neither floor does. On the plain floor, turning 20 degrees for 1.5 s gets him over most edges, and while he wanders he does that by himself.

**On the way to walk v3.1.** It should spare the gears like v3 without hanging at edges. The best state so far, [`tried/walk-v31c-4300.onnx`](tried/), passes all tests of `pick_walk.py`: 269 of 288 shoves, at most 26 hits a minute, 86 N at landing, 80 % of the asked speed sideways. **It wasn't taken because of the sills:** driven about on the soft sole it hung 79 times at 124 of them, walk v2 41 times at 104. At rugs it was 48 at 319, walk v2 38 at 269. It never fell there, walk v2 5 times. What was tried, on from walk v3:

| Changed | What came of it |
|---|---|
| **Now and then walking against a wall, then being sent elsewhere** | Sets off within 1.1 s from a wall. Before, up to 9 s |
| **A cost for making no progress, and slow walking more often** | Sideways 80 % of the asked speed instead of 47, and fewer hangs than v3 |
| Straight at the edges of rugs, half of the time | A little better on the plain floor, and sideways it got slower |
| **Strips across the way, 30 cm from one to the next** | On the plain floor better than walk v2 at sills: 11 instead of 13 of 48 |
| No cost for hits, landings and swaying at edges | Gets over them, but 180 hits a minute and 108 N at landing |
| The same at 60 % of the cost | Driven about on the soft sole it hung 6 times at 266 rugs' edges and 35 at 77 sills, never fell, and is better than walk v2 there. But 157 hits a minute in curves, and 100 N |
| A cost for standing on a tipped foot | Much worse: it hung at 25 of 48 rugs instead of 13 |
| More trying again, or the average of four states | No better |

The ones in bold stay in `learn/walk.py`.

What was tried on the way from walk v2 to v3, each for 50 to 250 steps:

| Changed | What came of it |
|---|---|
| A strong cost for hits above 2.7 N·m alone | No hits at all, but he shuffled: feet 3 to 4 mm high, 0.22 m/s, 251 shoves |
| Also a cost for feet that don't lift by 15 mm | 19 mm and still no hits, but 246 shoves |
| Harder and more frequent shoves, falls cost more, less noise | No better, 47 of 72 at 0.6 m/s |
| A cost for feet less than 180 mm apart | 56 of 72, but up to 470 hits a minute walking backward |
| **165 mm, a slightly lower lift, a higher cost for hits** | Both: over 270 shoves, few hits |
| **Straight ahead counts more, and a quarter of the robots on the plain floor** | Straight on both floors. Before, up to 14 degrees a second off on the plain one |
| **A small cost for leaning more than 2 degrees to a side** | 5 degrees of sway instead of 7. With more of it 3.5, but only 0.20 m/s |

The ones in bold are in walk v3.

**What walk v2 copes with,** on the floor of the first table (`conditions.py --sole none` tries all of these in one go):

| | Shoves survived, of 288 | Speed when asked for 0.25 m/s |
|---|---|---|
| The robot as drawn | 281 | 0.26 |
| Sole twice or half as stiff | 279, 281 | 0.26 |
| Head 150 g heavier or 100 g lighter | 280, 281 | 0.26 |
| Feet 2 mm further back or forward | 281, 280 | 0.26 |
| 10 % heavier all over | 282 | 0.26 |
| Servo motors 40 % heavier or lighter to turn | 282, 280 | 0.25 to 0.26 |
| Slippery (0.3) or grippy (1.0) floor | 284, 279 | 0.26 |
| Sensors 20 ms late | 283 | 0.27 |
| Battery nearly empty (9.6 V) or full (12.6 V) | 279, 281 | 0.24, 0.28 |
| 40 % more friction in the servos | 282 | 0.26 |
| Head 150 g heavier, 10 % heavier all over, 20 ms late and slippery, all at once | 285 | 0.26 |

With 10 % more weight the hits above 3 N·m come back while walking ahead, about 200 a minute, just above the limit. On the slippery floor there are about 550.

**Rugs and uneven floors:** at 0.25 m/s it gets over the edge of an 8 mm rug in 24 of 24 tries, and over 12 mm in only 12 of 24 (walk v1.1: 17). At 0.35 m/s it is 20 of 24 with 10 mm. With the soles' own force it is fewer, see above. So up to 6 mm is fine, 8 mm sometimes takes another try, and the robot slows down to 0.25 m/s when the camera sees an edge. Thick rugs get moved or marked as a place he doesn't go.

Training this walk on, with the full weight, rugs up to 18 mm that are soft and hold on to the toes, and a higher lift of the feet (goal 42 mm instead of 34), didn't help within 100 iterations: 14 of 24 over 8 mm, 13 over 12 mm, and 276 shoves. We stopped at 220, so it isn't known whether more time would have changed that.

**Current from the battery** (`currents.py`): 1.6 A while walking at 0.25 m/s, a fifth more than walk v1.1. Getting up takes up to 6.5 A over 0.1 s, about half of the 12 A at which the first power board would cut off.

## How the get-up was judged

December 30, 2026, with `judge.py getup --hard --servo measured --sole v2.1`: 200 falls, each with other weights, servos, battery, floor grip and delays, and with noise in the sensors. What the versions are: [`docs/versions.md`](../docs/versions.md#get-up).

| On sole v2.1, of 200 falls | Get-up v3, head 745 g | Get-up v4, head 745 g | Get-up v3, head 764 g | Get-up v4, head 764 g |
|---|---|---|---|---|
| Up within 12 s | 187 | **200** | 169 | **196** |
| Needed a second go | 52 | **11** | 71 | **17** |
| How long it takes, middle / at worst | 3.5 / 10.8 s | 2.8 / 9.6 s | 4.0 / 10.2 s | 3.0 / 10.9 s |
| Hardest hit on the floor, all parts together | 473 N | 511 N | 684 N | 466 N |
| Hardest hit on the head | 202 N | 188 N | 261 N | 172 N |

764 g is what a slicer counted. With that, on MuJoCo's plain floor, v4 is up after all 200 falls and v3 after 198. Pushed over while he walks on the sole, he is up and walking off after 297 of 300 pushes with v4 and after 260 with v3.

**V3 got worse with every gram in the head.** It learned with a head that was lighter than today's and on MuJoCo's plain floor. V4 went on from there on springs that push back like sole v2.1, with the robot as it was that day, for 1,350 steps. It lost points for moving differently than v3 (`getup.py --like`), so it looks the same: `side_by_side.py --getup` films both beside each other.

**It is easier on the printed parts too.** In the same 100 falls with each, every part of the frame is loaded less while he gets up. The hip bracket, which has the least reserve, holds 2.23 times the hardest load instead of 2.11, and it needs 2.0.

**What got worse with v4:** with the lighter head the hardest hit on the floor was 8 % harder, with the heavier one it is softer. And getting up with goals slower than 2 rad/s, which he isn't told to do.

## The servo

There are two models of it, and `model` in `our_robot.toml` picks one:

- `"datasheet"`: a straight line between the force and the speed the maker promises, with the friction and stiffness of the 7.4 V version. Only for comparison.
- `"measured"`: the one we use, and the walk and the get-up were trained with. It comes from recordings other people made of nine real 12 V servos. Replaying them, it is 0.2 to 0.4 degrees off on average, the other one 1 to 5. On servos and weights the first fit had not seen it was 0.3 degrees off. `servo_data.py` repeats the comparison and lists the sources, `servo_fit.py` repeats the fit.

What the measured one adds: the servo pushes with a share of the battery's voltage, so an empty battery makes it weaker and slower. Turning brakes its motor twice as much as we thought. Its gears rub more the more they carry, which helps to hold a leg up and hinders lifting it. And it heats up with the current in its motor, not with the force at its shaft.

What that means for the battery, calculated for three 3.5 Ah cells and 6 W of electronics: almost 3 hours standing and an hour and a half walking at 0.25 m/s. More than half of what the servos take while standing is only for being switched on. The most they take is 6.5 A over 0.1 s, while getting up. `currents.py` has all of it. No current of a moving STS3215 has been published, so the test below comes first.

What it can't tell: how much its gears survive. Other people have broken some, see the [evidence](#what-breaks-the-gears).

The robot has to set its servos up after every power-up. What to write, why, and who measured it is in [`robot/servo_settings.toml`](../robot/servo_settings.toml), and the simulator reads the same file. `judge.py` can try both models and other settings: `--servo measured --volts 9.9 --p 32`.

### What breaks the gears

Nobody has published the torque. A robot arm that bounced a ball for a day with about 3.3 N·m three times a second [had damaged teeth afterward](https://github.com/heyskylark/so-101-ping-pong/blob/ccccdcb6fada77e020f5d410fc9a33aa69aceb96/TODO.md#L581-L587), and Robonine [broke several](https://robonine.com/so-arm101-vs-so-arm102-bench-test/). In simulation our walk has no hits above 3 N·m straight ahead, but [hundreds a minute](#how-the-walk-was-judged) backward, sideways and while turning on the spot, and a fall with stiff legs brings about 25, a few of them above 6. On a floor or sole that gives way less than the simulated one (3 mm in a step), everything hits up to twice as hard. So the robot now lets go of its joints in a fall (`robot/falling.py`), and the walk no longer aims at the ends of its joints, which together takes the hits above 6 from about 7 per fall to 1.5. `bench.py --sacrifice` finds out what the gears of a spare servo take. A sole that really gives helps most, and the walk is trained to land softly. A lower gain or force limit in the moment of landing doesn't: the motor's own inertia hits, not its force.

## To measure on a real servo

`bench.py` measures one real servo in about half an hour and prints the numbers for `servo.py` next to ours. It needs the servo, its USB adapter, the 12 V supply, a printed arm, two weights, and one instrument: a plug-in watt meter that counts Ah to 0.001, the kind made for model planes ([about $30](https://www.newegg.com/p/0JZ-012X-001N0)). A simple multimeter is not enough, because the current of a moving servo jumps around and only counting it up over some minutes gives a fair average.

```
uv run bench.py --pretend                    # try it with a simulated servo
uv run --with pyserial bench.py COM5         # with a real one. It asks for what it needs
```

The most important result is the current of a moving servo. Nobody has published it, and the heat of the joints, the battery life and the power board all rest on what our model says about it. How sure is that model? The motor's kt, N·m for each A, follows from three things that agree within 5 %: the recordings (2.21), the maker's speed and current without load (2.31), and what other people read while a servo was held still on a scale (their 2.8 and 0.75 A, ours 2.75 and 0.73). What a servo takes while it carries a load in motion is calculated from there.

The recipe also checks two settings nobody has tried: that the gain written with the lock on is gone after a power cut, and that the servo lets go when it is stuck.

## Training a walk

This needs Linux or WSL and an NVIDIA graphics card. About 8,000 copies of the robot practice at once with [mjlab](https://github.com/mujocolab/mjlab), each with slightly different weights, servos, battery, floor grip, soles and delays, and its own rugs and door sills to walk over. Three quarters of them stand on the springs of `sole.py`, the others on MuJoCo's own soft floor. They get shoved now and then, harder as they get better. One run of 4,000 steps takes about four hours on an RTX 4070 SUPER, and two or three times as long when the processor is busy with something else.

```
cd learn
uv run walk.py
```

`uv run walk.py 2>&1 | tee walk.log` keeps what it prints, and `python progress.py walk.log` says how far it is, how long it still takes and how it has developed.

The result lands in `learn/logs/rsl_rl/walk/`: a state every 100 steps, and the newest one as an `.onnx` file. `uv run export.py` makes one from any other state. Let `pick_walk.py` find the best of them, copy it over `walk.onnx`, then run the tests and take it for a drive. To go on from a saved state: `uv run walk.py --agent.resume True --agent.load-run <folder> --agent.load-checkpoint model_3950.pt`.

What the walk is rewarded for is in `learn/walk.py`: following the speed it was asked for, stepping in time, lifting its feet, staying upright, and keeping its body calm. It loses points for hard steps, for loading the gears above 2.5 N·m, for hot servos, for soles squeezed flat, for feet too close together, for swaying and leaning back, and for making no progress. Things to know before changing them:

- **Too many costs and it stands still.** Standing costs nothing, so check speed and walking backward every few hundred steps, not only the total. The cost on the gears starts small for that reason.
- **It practices everything twice,** once as seen in a mirror, so neither side can become special and it walks straight.
- **The time of a step** is `STEP_PERIOD` in `sim.py`. The walk only works with the one it learned. `judge.py --period` tries another one.
- **Every cost has its own way out.** To spare the gears it stopped lifting its feet, then it set them closer together and fell over sideways. So after every change look at all of it: speed, lift, shoves, hits and sway.
- **What it never practices, it can't do.** Walk v3 learned on rugs, but door sills were rare and it seldom had to set off from standing. It hung at sills and stepped on the spot. And a robot that holds its body back steps onto an edge and falls back off it.
- **A walk leans on what the tests don't look at.** While hits on the gears didn't count at the edges of rugs, it got over them, but it took 180 hits a minute everywhere.
- **One kind of floor isn't enough.** Trained on the springs alone, it walked in circles on MuJoCo's plain floor.

Walk v3 was trained in steps: on from walk v2 at step 1,600 to step 3,950, with the costs changing along the way. `walk.py` has them as they are for the next one, v3.1. The same recipe from nothing has not been tried yet.

### If you change a shape in the training

MuJoCo Warp, the simulator on the graphics card, keeps two things about every shape that don't follow by themselves. Until December 30, 2026 the training got both wrong, and every number it gave looked fine:

- **How far around a shape it looks for contacts:** `geom_rbound` and `geom_aabb`. Whoever changes `geom_size` must change both. Otherwise a foot sinks through most of a sill. `resize()` in `learn/walk.py` does it, and so does mjlab's own `dr.geom_size`.
- **Where a shape that never moves stands:** `geom_xpos` in the data, worked out only once. Whoever changes `geom_pos` of a rug must write it there too, as `bring_them_there()` does. mjlab's `dr.geom_pos` doesn't. Without it, all rugs lay in one row, 1 to 12 m ahead, and most robots on the plain floor never met one.

The springs of `sole.py` read size and place themselves, so on the soft sole everything was right. That's how it came out: a walk that was good at sills on the soft sole fell 21 times in 30 minutes over the same sills on the plain floor. Neither grip, noise, battery nor servos made a difference. Then the training's simulator was started in the very moments before 25 of these falls, with the same goals for the servos, and the body was off by the height of a sill within 3 ticks.

`learn/test_same_world.py` compares both simulators: the feet, the floor, these hidden numbers, and a step onto a sill. It needs mjlab but no graphics card. Run it after every change to a shape: `uv run --with pytest pytest` in `learn/`.

## Training the get-up

Same setup, same folder, about 30 minutes:

```
uv run getup.py
```

The result lands in `learn/logs/rsl_rl/getup/`. Copy it over `getup.onnx`.

Each try starts from a robot that was dropped in a random pose and came to rest: on its back, belly, either side, standing badly, propped on its forehead, or in between. Simple boxes stand in for the shells, because they are much faster to simulate. After changing the body, `uv run boxes.py` tells whether they still match, and with `--fit` it finds new ones. It is rewarded for getting its weight over its feet, standing up into the walk's stance and holding still there, and it loses points for hot servos, fast or jerky moves and hard knocks. Those points start small, so it first learns to get up at all and then to do it gently.

Two things matter, found on December 29, 2026:

- **The rule that keeps the head off the neck comes in slowly** (`FREE_HEAD`). It takes away the easiest way up, far forward on a tilted forehead. With the rule from the start, few robots had found another way after 400 iterations. The other rules for the joints hold from the start.
- **The last part, with little random trying, is needed** (`GetupRunner`). Before it, nearly every robot in training got up, but on servos that hear their commands 4 ms late or more it stood there trembling and never walked on. Training doesn't show that. `uv run judge.py getup --hard` does: 46 of 100 before, 200 of 200 after.

Every get-up so far was trained in steps, starting from the one before it: v4 with `uv run getup.py --like <v3's saved state>`. The same recipe from nothing has not been tried yet.
