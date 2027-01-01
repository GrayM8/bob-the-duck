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
- `swing.py`: how close to the edge of his foot his swing to the side carries him, for one walk or several
- `walk_card.py`: the same card for every new state of a walk, next to the walk in use: first whether he walks as fast and lifts his feet as high, then hits, landings, a hand's pushes and the current. Half a minute with `--quick`
- `compare.py`: the same 576 hard shoves and 850 walks over rugs and uneven tiles for two walks, and how often only one of them made it. For differences too small for `judge.py`: `uv run compare.py new.onnx`
- `conditions.py`: one walk under some twenty conditions, such as a heavier head, an empty battery or a slippery floor
- `sole.py`: how the soft sole pushes back, up and sideways, for `judge.py --sole` and for the training. The numbers come from [`squeeze_sole.py`](../hardware/body/frame/squeeze_sole.py).
- `fit_strips.py`: how hard each strip of the simulated sole pushes back, from heel to toe, made from what `squeeze_sole.py` calculated flat and tilted. Run it again after every change to the sole's shape
- `judge_sheets.py`: what a sole cut from a sheet of foam or sponge rubber would do, only a trial
- `soft_hub.py`: whether a soft cap on the antennas' hubs would spare the neck in a fall. It doesn't, so there is none. How hard such a cap pushes back is in [`squeeze_cap.py`](../hardware/body/frame/squeeze_cap.py).
- `servo_data.py`: downloads other people's recordings of real servos and checks `servo.py` against them
- `servo_fit.py`: finds the numbers in `servo.py` from those recordings: `uv run --with cma servo_fit.py`
- `currents.py`: what the servos take from the battery while standing, walking, falling, getting up and pushing at a wall, and how close each of the power board's servo cables comes to its fuse and to a ground that rises too far
- `day_current.py`: what his servos take on a usual day, and how much of that is for standing by, for the motors' heat and for moving
- `measure_loads.py`: records what every joint and shell part has to carry in walks, shoves, falls and drops, and writes `hardware/model/loads.json`. `uv run judge_frame.py` in `hardware/model` runs it when it is needed
- `same_runs.py`: after a change to the simulation or the control program that shouldn't change how he moves, shows whether nine runs still come out the same to the last digit. If they do, the recorded loads count for the changed program too.
- `record_joints.py`: records how the joints move while he walks and looks around, for [`wire_life.py`](../hardware/model/wire_life.py), which says how long his cables last. Run it after every new walk
- `level_head.py`: how the head leans compared with the body, and how much the camera's picture sways, with a still neck and with the steadying from [`robot/steady.py`](../robot/steady.py), which the simulated robot has switched on. `uv run judge.py walk --still-neck` judges the walk without it.
- `clearance.py`: gaps between moving parts, exact to the real shapes. `sim_shapes.py` takes those shapes out of the simulator, for this and the tools in `hardware/body/`.
- `rooms.py`: furnished homes to wander in, a different one for every number, with what is hard for a small robot: thin legs, gaps under the sofa and bed, cables, rugs, slippers, somebody's feet and a glass door
- `sensors.py`: what the depth camera (RealSense D421) and the small distance sensor (ST VL53L8CX) would report in them, with their noise, gaps and blind spots. Every number has its source next to it. The wandering that uses them is in [`robot/`](../robot/).
- `learn/`: how the walk and the get-up are trained. `recipe.py` there reads back what a training really runs with, `over_edges.py` drives a thousand robots at once over sills and rugs, to sort out many states in minutes, and `play_falls.py` starts the training's simulator in the moments before falls that `robot/keep_falls.py` has kept.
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

December 30, 2026, on the robot with the weights a slicer counted (3.26 kg), the measured servo, a battery at 11.1 V and his own soft sole, v2.1: each simulated foot stands on springs with the sole's calculated force, up and sideways, and with ribs that push on each other when squeezed flat (`sole.py`). What the versions are: [`docs/versions.md`](../docs/versions.md#walk).

| On sole v2.1 | Walk v2 | Walk v3.2 | It has to reach |
|---|---|---|---|
| Hits on the gears above 3 N·m a minute, all 13 ways to walk / the worst one | 423 / 648 | **5 / 47** | worst 60 |
| Hardest landing | 103 N | **89 N** | 90 N |
| Shoves survived, of 1,152 | **1052** | 1022 | 1018 |
| Got up and walked off after he was pushed over, of 300 (get-up v4) | 293 | 295 | |
| Speed when asked for 0.10 / 0.25 / 0.30 m/s | 0.10 / 0.27 / 0.27 | 0.15 / 0.30 / 0.31 | 80 % |
| Sideways when asked for 0.15 m/s | **0.16** | 0.13 | 65 % |
| Turning on the spot when asked for 0.8 rad/s | 0.85 | 0.90 | 80 % |
| Leans from side to side at 0.10 / 0.25 m/s, end to end | 9 / 4 degrees | **3 / 5 degrees** | 7 |
| Hangs for 2 s at a rug of 8 mm / a sill of 10 mm, of 48 | 24 / 24 | 20 / 25 | 27 / 35 |
| Gets over them within 15 s, of 96 | 47 / 65 | **63** / 61 | |

**On December 31, 2026 the simulated sole got its heel and toe right.** The numbers above and in the next tables are from before that. Tilted by 8 degrees onto heel or toe and 3 mm deep, its springs had pushed only half as hard as calculated. Flat and on its side edge they were right, and so was sole v2.1 itself. Besides, a landing had counted only the springs, and not the hard block that carries once the sole is squeezed flat, nor the toe cap and the foot's shell. Now each strip of the sole pushes about as hard as calculated, in the simulator and in the training, and a landing counts everything, however short. Walk v3.2, tested with the same tools:

| Walk v3.2 on sole v2.1 | Before | Corrected | It has to reach |
|---|---|---|---|
| Hard hits a minute, the worst of 13 ways to walk | 39 | **26** | 60 |
| Hardest landing, with everything counted | 218 N, for 2.5 ms | **89 N** | 90 N |
| Hangs for 2 s at a rug of 8 mm / a sill of 10 mm, of 48 | 20 / 25 | **16 / 22** | 27 / 35 |
| Shoves survived, of 1,152 | 1024 | **1008, 9 too few** | 1017 |
| Falls in four hours over sills and rugs, on four soles | 2, in a later run 0 | 2 | no more than walk v2 |
| Hangs there | 83 of 3158 edges, later 133 of 3169 | 98 of 3161 | |
| Falls in 6.4 hours in 96 simulated homes | 0 | 0 | none |
| Turns back there at rugs and sills | 39 of 835 | 28 of 818 | |
| Hard hits there in 10 minutes | 420 | **296** | |

The mistake had made his steps look harder than they are. But he misses the limit for shoves: walk v2 survives 1051 of them on the corrected sole, one less than before, and v3.2 may lose 34 more than that. It loses 43. Part of that may be chance. Get-up v4 is up after 198 of 200 falls on it, and 8 needed a second go. Walk v2 stays as hard as it was, with 628 hits in its worst way and 105 N.

The homes are the same 96 both times, on one computer, and with everything else as it is in main. There he also stops when his nose goes down, which he didn't yet in the table further below.

On MuJoCo's plain floor, without any sole, he hung at the rug of 8 mm 15 times of 48, and 13 are allowed. That isn't the sole's doing: the program from before the correction gives the same 15. When v3.2 was chosen, on a robot 40 g lighter, it was 12.

On harder and worn soles the hits stay high. That's nothing new, but it shows how much depends on the real sole:

| Walk v3.2, corrected | As planned | Twice as stiff | Four times as stiff | Worn |
|---|---|---|---|---|
| Hard hits a minute, all 13 ways / the worst one | 5 / 30 | 83 / 306 | 302 / 822 | 77 / 462 |
| Hardest landing | 76 N | 87 N | 118 N | 252 N |
| Shoves survived, of 576 | 505 | 483 | 485 | 484 |
| Falls when a hand pushes for half a second, of 96: 2 N / 3 N / 5 N / 8 N | 0 / 7 / 49 / 83 | 0 / 11 / 52 / 80 | 0 / 11 / 53 / 78 | 0 / 10 / 49 / 82 |
| Falls in one hour over sills of 10 mm and rugs of 8 mm | 0 | 0 | 2 | 0 |
| Hangs there | 52 of 751 | 21 of 859 | 12 of 772 | 13 of 779 |

`robot/judge_soles.py`, the same with `--even`, and `robot/judge_push.py` make this table. The hand pushes at trunk or head, while he stands and while he walks. All falls at 3 N were pushes at the head.

**"Worn" is far gone.** The sole has no grooves. Its underside is closed and 1.6 mm thick, and the ribs that soften his steps stand on it inside, 6.4 mm high. "Worn" means half as high, so 4.8 of 8 mm are gone. That's a guess at how it behaves, because nobody wore one down. He must never get there, and one look prevents it: **change both soles as soon as one has a hole.** Calculated with `uv run sole_wear.py`:

| Gone at the worst spot, the heel | Hardest landing | On floors like at work | On an abrasive belt |
|---|---|---|---|
| nothing | 80 N | | |
| 1.6 mm: the bottom is through, **change them** | 80 N | 580 hours of walking | 66 |
| 2.2 mm | 88 N | 800 | 90 |
| 2.9 mm | 103 N, the limit is 90 | 1,050 | 120 |
| 4.8 mm, "worn" | 221 N | 1,750 | 200 |

The landings are from walking in 13 ways, once each, so a little lower than further up, and in them only the ribs count. The hours are rough, they may be off by several times. Shoes that 14 people wore at work [lost about 7 mm³ in each km](https://pmc.ncbi.nlm.nih.gov/articles/PMC8167927), and how far those slid in each step is our guess, 5 mm. The belt is from [a test of five such soles](https://pmc.ncbi.nlm.nih.gov/articles/PMC10190155). Almost two thirds of his sliding happens under the rear third of the foot. While the bottom gets thinner, the sole pushes back at most a quarter harder (calculated with 0.8 and 1.2 mm gone by `squeeze_sole.py`), and that is far from the twice as stiff one above.

**On four soles,** because nobody will measure the printed one before he walks on it (`robot/judge_soles.py`). Falls in one hour of being driven over sills of 10 mm and rugs of 8 mm:

| Sole | Walk v2 | Walk v3.2 |
|---|---|---|
| v2.1 as planned | 10 | **0** |
| Twice as stiff | 8 | **1** |
| Four times as stiff | 4 | **0** |
| Worn, ribs half as high | 3 | **1** |
| Hung at edges | 311 of 2866 | **83 of 3158** |

The same drives again with everything that was new in the program by then, and 4 g more in the trunk: no fall, but he hung at 133 of 3169 edges instead of 83. That may be chance or a small real difference. The new program takes the very same steps as the old one, so it isn't that.

**In 96 simulated homes** with rugs of 8 mm and sills of 8 mm, 6.4 hours for each walk, both in the same ones (`robot/judge_wander.py --sole v2.1`):

| | Walk v2 | Walk v3.2 |
|---|---|---|
| Falls | 14 | **2** |
| Turned back at edges | 44 of 845 | 32 of 853 |
| Hard hits on the gears in 10 minutes | 4337 | **417** |
| Got stuck | 2 | 4, in 2 homes |

**What is weaker than with walk v2:** he survives fewer hard shoves of 0.3 to 0.6 m/s.

| Shoves survived | Walk v2 | Walk v3.2 | Fewer, of 100 |
|---|---|---|---|
| Sole v2.1 as planned, 1,152 shoves | 1052 | 1022 | 3 |
| Four times as stiff, 576 | 523 | 484 | 7 |
| MuJoCo's plain floor, 576 | 554 | 513 | 7 |

Most of those he falls after come straight from behind or from the side at 0.6 m/s, and mostly he is down within a second. It went in all the same, because at home he meets edges all the time and a shove that hard perhaps once a day: in the simulated homes nobody shoves him, and walk v2 still fell twice an hour. At edges he stands still for nothing more often when somebody drives him: on the plain floor 18 times at 479 edges of rugs and 30 times at 252 sills, walk v2 once at 418 and 9 times at 220. He takes a tenth to a fifth more current when he walks slowly. Sideways he is a little slower. Told to go slowly, he goes faster than asked, 0.15 instead of 0.10 m/s. And by himself he would drift to one side on some floors, so the program keeps him straight now, see [`robot/course.py`](../robot/README.md#going-straight).

**How the walk learned not to tip over a foot.** V3.1, the state before this one, fell sideways over the outer edge of the foot he stood on, in 26 of 28 falls, mostly just after that foot had come off an edge. Two things were behind that:

- **The training was blind at edges** on the plain floor, see [below](#if-you-change-a-shape-in-the-training). Nothing there had taught him to fear them.
- **He swung too fast to the side.** When a foot comes off a sill it lands 10 mm lower, a moment later than the clock expects, and until then he keeps swinging. V3.1 came down at 0.27 m/s to the side, walk v2 at 0.18. `swing.py` measures how close to the edge of his foot that carries him. Since that costs him in the training, he fell like that once in 4 hours on the four soles, and v3.1 in 26 of 28 falls.

| Changed on the way from v3.1 to v3.2 | What came of it |
|---|---|
| **Rugs and sills where they should be, and the drawn feet** | On the plain floor 0 to 3 falls in 30 minutes over sills instead of 11 to 21 |
| **Falls cost more, and so does a foot that stands tipped** | Part of the same |
| Louder trying with bigger steps of learning | Rough: 170 to 190 hits a minute backward, and he fell. Given up |
| Loads on the gears count a third more | 9 to 39 hits instead of 65, but he hung at one edge in seven instead of one in eighteen |
| **Soles from half to four times as stiff, and worn ones** | No fewer falls by itself. It stayed in, because nobody knows how stiff the printed sole will be |
| **A cost for swinging too far to the side** | The falls at sills on the graphics card, 4 hours on each sole: 14 instead of 22 on one twice as stiff, 11 instead of 37 on one four times as stiff |
| **Hard steps and loads count twice when he walks backward** | The hardest landing went from 106 to 91 N |
| **Beyond 2.3 times his weight a hard step counts six times** | No clear change, 92 to 93 N |
| **The mean of five states, 50 steps apart** | It lands softer than each of them, with 89 N instead of 91 to 100, and the worst single robot gets 66 hits instead of 96 to 324. The worst way, 47, lies between theirs |
| Meant as harder shoves, up to 0.7 m/s | They weren't harder, which only came out a day later: both trainings had up to 0.75. So nothing but more training brought the landings of up to 122 N |
| Half of the shoves about as hard as he can just take, from any side | No better at shoves, but it lands softer, with 77 to 87 N |
| Walking backward more often | 27 hits instead of 47, but 8 of 576 shoves fewer |

The ones in bold are in walk v3.2.

It went on from v3.1 at step 6,000, the last 350 steps with a KL of 0.003 and a noise of 0.16. The five states are 6,400, 6,450 and 6,500 of run v32j, and 6,550 and 6,600 of v32k, which only counts hard steps differently. `uv run export.py` makes the mean.

**Tried and not used,** all in `tried/`:

| State | Falls in 4 hours on the four soles, walk v2 25 | Falls in 6.4 hours at home, walk v2 14 | Why not |
|---|---|---|---|
| Walk v3.1 (v31p-6000) | 28 | 2, on the robot before its head got lighter | Tips sideways over his foot at edges, on harder soles more than v2 falls |
| v32d-6250 | 5 | 0 in the first 64 homes, v2 7 | Survives only 248 of 288 shoves, v2 264. Lands with 93 N |
| v32j-6500 | 1 | 1 | 61 hits in curves and 91 N, both a little over the goal. One of the five states of v3.2 |

**How v3.1 was trained:** on from walk v3 in steps, with these changes along the way.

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
| **Smaller steps of learning** (a KL of 0.0025 instead of 0.01) | Before, a good state was gone 100 steps later. With small steps the hits fell steadily, from 155 to 27 in the worst direction |
| **Loads on the gears count half again as much on the even floor as at edges** | Quieter walking, and he still pushes over edges |
| **Told to walk backward more often** | That was the direction with the most hits, about 200. Now about 20 |
| More practice at walls, with a pause before going back | Didn't help on the plain floor, and brought back the hits: 74 to 109 |

The ones in bold are in walk v3.1.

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

**What walk v2 coped with** in the same way, on MuJoCo's plain floor: soles twice or half as stiff, the head 150 g heavier, 10 % more weight, late sensors, a slippery floor and a nearly empty battery cost it at most 6 of 288 shoves (`conditions.py --sole none`). Not repeated for v3.1 yet.

**Rugs and uneven floors:** at 0.25 m/s it gets over the edge of an 8 mm rug in 24 of 24 tries, and over 12 mm in only 12 of 24 (walk v1.1: 17). At 0.35 m/s it is 20 of 24 with 10 mm. With the soles' own force it is fewer, see above. So up to 6 mm is fine, 8 mm sometimes takes another try, and the robot slows down to 0.25 m/s when the camera sees an edge. Thick rugs get moved or marked as a place he doesn't go.

**Current from the battery** while he is told to walk at 0.25 m/s: 1.7 A on his soft sole, with walk v2 1.9. On MuJoCo's plain floor it's the other way round, 2.0 and 1.7. So on one charge he walks for 54 minutes, with walk v2 49, and on a hard floor 46 and 52. Told to walk slowly he takes more than with v2, 1.4 instead of 1.2 A at 0.10 m/s, but he is also faster then.

### Less current, only as a trial

On December 31, 2026 the training went on for six hours with a cost for every watt from the battery. Nothing of it is used: each state that took less either hung more often at edges, fell more often or survived fewer shoves. All simulated on sole v2.1.

| | Current on his day | One charge lasts | Hung | Falls | Shoves survived, of 1152 | Hard hits, worst way | Hardest landing |
|---|---|---|---|---|---|---|---|
| **Walk v3.2** | **1.16 A** | **73 minutes** | **558** | **15** | **1022** | **47** | **89 N** |
| Walk v2 | 1.04 A | 78 | 457 | 92 | 1052 | 648 | 103 N |
| A cost for the current | 1.09 A | 76 | 805 | 30 | 1034 | 43 | 81 N |
| The same, but not at edges, and more against swinging too far | 1.07 A | 77 | 967 | 4 | 1045 | 83 | 97 N |
| Slower steps, 0.58 s instead of 0.5 | 1.06 A | 77 | 619 | 47 | 941 | 25 | 86 N |
| Slower steps, and still more against falls | 1.12 A | 74 | 635 | 26 | not measured | 33 | 102 N |

- **His day** is a guess: 40 % standing, the rest mostly slow walking, some curves and turning (`day_current.py`). The current is that of the 14 servos on the battery. The minutes count the head's 9 W too, and end when he sits down.
- **Hung and falls** are from `learn/over_edges.py` on the sole as planned and on one four times as stiff, about 12,000 edges for each walk.
- **For the first of the four** `judge_blocked.py` says the same: in four hours on four soles he hung 242 times instead of 133 and fell twice instead of never.
- **Where the current goes:** the servos take 4.6 W for only being switched on. Standing adds 2.3 W, walking about 11 to 14, a third or more of that in the joints that swing the legs forward and back.
- **What would help more:** each watt less in the head is worth about 4 minutes, as much as the best of these walks.
- **The second state looked like the best start for the next walk,** because it survives more shoves than v3.2 and hardly falls. On the corrected sole it still does, 1037 of 1152 against 1008, and it didn't fall in four hours on the four soles. But it hangs twice as often there, at 201 of 3081 edges against 98 of 3161, gets 69 hard hits when it stops and goes, more than the 60 allowed, and hangs too often at each of the four low edges on the plain floor. So the next training starts from v3.2. The recipe, the four walks and all measurements are in the branch [`less-current-try`](https://github.com/GrayM8/bob-the-duck/tree/less-current-try).

### Staying up when a hand pushes him, only as a trial

In the night to January 1, 2027 the training went on from walk v3.2 for six hours, with a hand that pushes him for half a second now and then. The best state falls about a third as often when a hand pushes his head. But it hangs at edges more often, so walk v3.2 stays. All of this is simulated.

| | Gate, set before | Best state, step 7,800 | Walk v3.2 |
|---|---|---|---|
| Falls of 72 when a hand pushes his head with 3 N while he walks / at 72 other moments | 12 | **9 / 10** | 25 / 27 |
| The same at head and trunk, standing and walking, of 96: 3 N / 5 N / 8 N | no more than v3.2 | **3 / 36 / 76** | 7 / 49 / 83 |
| Sudden shoves survived, of 1,152 | no worse beyond chance | 992, chance alone gives that 17 times in 100 | 1008 |
| Hard hits a minute, the worst way | 60 | 34 | 26 |
| Hardest landing | 90 N | 86 N | 89 N |
| Current on his day | 1.17 A | 1.14 A | 1.17 A |
| **Hangs at edges on five floors, on the graphics card** | no worse beyond chance | **1,467 of 31,026** | **1,146 of 30,922** |
| **Hangs at edges on the four soles, driven about for four hours** | no worse beyond chance | **253 of 3,176** | **98 of 3,161** |
| Falls at edges, on the graphics card | no more | 18 | 30 |
| Loads on the legs (`measure_loads.py compare`) | 10 % harder at most | 14 % at the hip's side joint, in hard falls | |

**Why it hangs more often: a third of it is its speed, the rest is how it sets its feet.** Told the same, it goes slower than v3.2, 0.27 instead of 0.29 m/s when told 0.25, and a slower walk hangs more often. On the graphics card it hangs 28 % more often. At the same real speed, 0.23 to 0.28 m/s, it's still 18 %: 21 % at sills and 10 % at rugs. Driven about in curves and with stops it's more than twice as often, and there nobody has split the two. So a later training needs the right speed from the start, and edges and a small hand in the same lesson. For this v3.2's hangs were worked out between the speeds it was measured at, and for the fastest pair a little beyond them.

**Two of its gates were eased after its first numbers were known,** so take it with a grain of salt. It turned 7 to 12 % too fast, and lifted its feet 0.2 mm too little in curves. For that two rules were added at 23:47 on December 31: a fixed factor on the turning he is told may come with a walk, if all tests are run again with it. And a lift within 3 % of the limit may pass if his edges do. The factor, 0.83, was enough, the second rule wasn't needed. The shoves and pushes were then repeated at moments nobody had picked the state by: 498 of 576 shoves, v3.2 503.

**Hand and sudden shoves pull against each other.** Each state along the way, on the same pushes and shoves:

| State | 3 N at the head, falls of 72 | Shoves survived, of 576 |
|---|---|---|
| Walk v3.2 | 25 | **505** |
| 7,500: a hand of up to 5.5 N every 3.5 s, shoves up to 0.5 m/s instead of 0.75 | 10 | 472 |
| 7,900: the same for longer | 13 | 447 |
| 8,200: shoves up to 0.75 m/s again | 14 | 457 |
| The mean of step 7,500 and v3.2 | 20 | 483 |
| On from that mean to 7,700: a hand of up to 4.5 N, shoves up to 0.75 m/s | **8** | 480 |
| 7,800: 100 steps later | 10 | 493 |

One more round, with shoves twice as often and the hand less often, didn't get further: 7 and 18 falls at its first two states, and it hangs at edges just as often, 1,421 times of 29,414. So 100 steps more or less make a big difference, and the best of many states always looks a little better than it is.

**A layer above the walk that catches him doesn't work either.** It would notice a push by the motion sensor and tell walk v3.2 a speed for about a second. Told to go along with the push, he falls more often, 33 to 57 times of 72 instead of 25. Told to stop, he falls 13 times if that comes 0.1 s after the push begins, but 27 times after 0.3 s. And the sensor only notices it after 0.4 s. To notice even half of the pushes in time, it would give about 120 false alarms an hour at edges.

**Slower is a little safer, standing much more.** Walk v3.2, falls of 144 pushes at the head, the 72 from above and 72 at other moments:

| Told to go | Really goes | 3 N | 5 N |
|---|---|---|---|
| 0.25 m/s | 0.26 m/s | 52 | 133 |
| 0.15 m/s | 0.21 m/s | 36 | |
| 0.10 m/s | 0.16 m/s | 31 | 135 |
| 0.05 m/s | 0.09 m/s | 45 | |
| stand | 0 | 6 | 72 |

Stopping or slowing down when people are near was considered and isn't wanted.

**Four settings did something else than they were thought to** in that night: harder shoves that weren't, gentler costs that also eased the ones for shuffling, a weight that started 30 times too low, and a heavier recipe than the one in main. Since then [`learn/recipe.py`](learn/recipe.py) reads everything back before a training starts, and [`walk_card.py`](walk_card.py) checks speeds and feet of every state before anything else. The recipe, 15 states, all cards and the scripts are in the branch [`a-hand-try`](https://github.com/GrayM8/bob-the-duck/tree/a-hand-try).

### A sole cut from a sheet, only as a trial

Could a sole of foam or sponge rubber be better than the printed one? He keeps the printed one. This is only calculated (`uv run judge_sheets.py`), on December 31, 2026 with walk v3.2. Hard hits: in ten minutes of walking, all 14 ways equally long. Falls and hung: in an hour over door sills of 10 mm and rugs of 8 mm.

| Sole | Hard hits | Hardest landing | Falls | Hung | Shoves survived, of 288 |
|---|---|---|---|---|---|
| Ours, v2.1 | 32 | 88 N | 0 | 49 | 256 |
| With three times the damping | 0 | 75 N | 0 | 57 | 254 |
| The same, half as stiff | 809 | 71 N | 0 | 105 | 261 |
| Three times the damping and a straight force line, without ribs that buckle | 8 | 71 N | 0 | 55 | 258 |
| The same with a grip of 1.0, like rubber | 212 | 86 N | 0 | 83 | 253 |
| The same with a grip of 0.6, but as soft sideways as foam | 11 | 63 N | 0 | 49 | 257 |

Swallowing the step is what helps, not softness: half as stiff, the sole is squeezed flat, mostly when he walks backward. Rubber that grips brings the hits back. Being soft sideways does no harm. Only the hanging on the softest sole is clearly more than chance (4 in 1000). The hits come in bursts, so 32 against 0 is a hint.

The walk has learned on 0.5 to 4 times the stiffness, 0.2 to 1.8 times the damping and a grip of 0.3 to 1.0. So where the softest or the grippiest sole is worse, part of that may be the walk. How much our printed sole swallows is a guess, and nobody has looked at wear, glue, or foam that stays squashed.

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

What that means for the battery, calculated for three 3.5 Ah cells, 10 W for the head and with a fifth of it kept back: 1 hour 40 minutes standing, or 54 minutes walking at 0.25 m/s ([empty.py](../hardware/power-board-v3/empty.py)). More than half of what the servos take while standing is only for being switched on. The most they take is 6.5 A over 0.1 s, while getting up. `currents.py` has all of it. No current of a moving STS3215 has been published, so all of this is calculated.

**Tried and not used: letting the walk sleep while he stands.** His legs would hold still until something touches him. In the simulator that takes more, not less. Heat of all his motors, with walk v3.2 on sole v2.1:

| | After 10 s | 1 minute | 2 minutes |
|---|---|---|---|
| The walk stays awake | 2.0 W | 2.2 W | 2.2 W |
| It sleeps, and he holds the pose he stood in | 2.2 W | 2.3 W | 2.4 W |
| It sleeps, and he goes into the drawn pose | 1.9 W | 2.5 W | 2.7 W |

- **What it could bring:** put down in the drawn pose with relaxed servos, he starts at 0.8 W, because the friction in his gears carries part of him. After two minutes that is 2.4 W too: in the simulator a loaded joint creeps until its motor carries everything. How fast it creeps is a setting there, nobody has measured it. With gears that hold firmly it stays at 0.5 W, and he could stand about 8 % longer.
- **Easing the servos off slowly** gets there from standing, too. But with creeping gears he woke himself again and again, took 1.7 W, and after two minutes leaned 8 degrees forward instead of 4.
- **Safety didn't speak against it, as far as it was tried:** in 336 pushes, on the planned sole only, he fell 40 times when his legs held still until the touch, and 41 times with the walk awake. Not tried: easing off, a stiffer sole, the head at its limits, a foot on a rug's edge.
- **He will show it himself:** when he sits, his goals stay fixed. If his gears creep like the simulated ones, his knees bend by about 1.2 degrees within a minute and the current in his [diary](../robot/diary.py) climbs. If they hold, it is less than 0.1. Then this is worth another try. The prototype is in the branch [`dozing-try`](https://github.com/GrayM8/bob-the-duck/tree/dozing-try/dozing-try).

What it can't tell: how much its gears survive. Other people have broken some, see the [evidence](#what-breaks-the-gears).

The robot has to set its servos up after every power-up. What to write, why, and who measured it is in [`robot/servo_settings.toml`](../robot/servo_settings.toml), and the simulator reads the same file. `judge.py` can try both models and other settings: `--servo measured --volts 9.9 --p 32`.

### What breaks the gears

Nobody has published the torque. A robot arm that bounced a ball for a day with about 3.3 N·m three times a second [had damaged teeth afterward](https://github.com/heyskylark/so-101-ping-pong/blob/ccccdcb6fada77e020f5d410fc9a33aa69aceb96/TODO.md#L581-L587), and Robonine [broke several](https://robonine.com/so-arm101-vs-so-arm102-bench-test/). In simulation our walk has no hits above 3 N·m straight ahead, but [hundreds a minute](#how-the-walk-was-judged) backward, sideways and while turning on the spot, and a fall with stiff legs brings about 25, a few of them above 6. On a floor or sole that gives way less than the simulated one (3 mm in a step), everything hits up to twice as hard. So the robot now lets go of its joints in a fall (`robot/falling.py`), and the walk no longer aims at the ends of its joints, which together takes the hits above 6 from about 7 per fall to 1.5. A sole that really gives helps most, and the walk is trained to land softly. A lower gain or force limit in the moment of landing doesn't: the motor's own inertia hits, not its force.

### How sure its currents are

Nobody has published the current of a moving STS3215, and the heat of the joints, the battery life and the power board all rest on what our model says about it. The motor's kt, N·m for each A, follows from three things that agree within 5 %: the recordings (2.21), the maker's speed and current without load (2.31), and what other people read while a servo was held still on a scale (their 2.8 and 0.75 A, ours 2.75 and 0.73). What a servo takes while it carries a load in motion is calculated from there. The robot's own readings will show whether that's right, once its program writes them down.

## Training a walk

This needs Linux or WSL and an NVIDIA graphics card. About 8,000 copies of the robot practice at once with [mjlab](https://github.com/mujocolab/mjlab), each with slightly different weights, servos, battery, floor grip, soles and delays, and its own rugs and door sills to walk over. A little more than half of them stand on the springs of `sole.py`, from half to four times as stiff as drawn and some of them worn, the others on MuJoCo's own soft floor. They get shoved now and then, harder as they get better. One run of 4,000 steps takes about four hours on an RTX 4070 SUPER, and two or three times as long when the processor is busy with something else.

```
cd learn
uv run walk.py
```

`uv run walk.py 2>&1 | tee walk.log` keeps what it prints, and `python progress.py walk.log` says how far it is, how long it still takes and how it has developed.

**Change one thing at a time, and write it down first.** With `--planned plan.txt --recipe main.json`, `walk.py` reads the finished setup back and only starts if it differs from main's recipe in exactly what the plan says, see [`learn/recipe.py`](learn/recipe.py). Then look at every new state with `uv run walk_card.py new.onnx`: the numbers of a training can look better and better while he only shuffles.

The result lands in `learn/logs/rsl_rl/walk/`: a state every 100 steps, and the newest one as an `.onnx` file. `uv run export.py` makes one from any other state, or from the mean of several. Let `pick_walk.py` find the best of them, copy it over `walk.onnx`, then run the tests and take it for a drive. To go on from a saved state: `uv run walk.py --agent.resume True --agent.load-run <folder> --agent.load-checkpoint model_3950.pt`.

What the walk is rewarded for is in `learn/walk.py`: following the speed it was asked for, stepping in time, lifting its feet, staying upright, and keeping its body calm. It loses points for hard steps, for loading the gears above 2.5 N·m, for hot servos, for soles squeezed flat, for feet too close together, for standing on a tipped foot, for swinging too far over the foot he stands on, for swaying and leaning back, and for making no progress. Things to know before changing them:

- **Too many costs and it stands still.** Standing costs nothing, so check speed and walking backward every few hundred steps, not only the total. The cost on the gears starts small for that reason.
- **It practices everything twice,** once as seen in a mirror, so neither side can become special and it walks straight.
- **The time of a step** is `STEP_PERIOD` in `sim.py`. The walk only works with the one it learned. `judge.py --period` tries another one.
- **Every cost has its own way out.** To spare the gears it stopped lifting its feet, then it set them closer together and fell over sideways. So after every change look at all of it: speed, lift, shoves, hits and sway.
- **What it never practices, it can't do.** Walk v3 learned on rugs, but door sills were rare and it seldom had to set off from standing. It hung at sills and stepped on the spot. And a robot that holds its body back steps onto an edge and falls back off it.
- **A walk leans on what the tests don't look at.** While hits on the gears didn't count at the edges of rugs, it got over them, but it took 180 hits a minute everywhere.
- **One kind of floor isn't enough.** Trained on the springs alone, it walked in circles on MuJoCo's plain floor.

Walk v3 was trained in steps: on from walk v2 at step 1,600 to step 3,950, with the costs changing along the way. V3.1 went on from there to step 6,000 and v3.2 to 6,600, in the same way. `walk.py` has the costs as they were at the end. The same recipe from nothing has not been tried yet.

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
