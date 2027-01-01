# What runs on the robot

Driving him from a web page, with live video. There is no real robot yet, so this drives the [simulated one](../training/) around a small living room. The program for the real one is written too, but has never moved a real part: [what works and what doesn't](#the-real-robot-today).

Needs [uv](https://docs.astral.sh/uv/), and [Node.js](https://nodejs.org) 24 or newer to build the page. From this folder:

```
uv run main.py
```

Open the address it prints and press **Drive**. The red book on the floor behind the robot is there to trip over, if you want to see it fall and get up.

| | Keys | Xbox controller, plugged into the phone or laptop | Phone |
|---|---|---|---|
| Walk and turn | W A S D or arrows | Left stick | The round pad |
| Step sideways | Q and E | LB and RB | |
| Look around | I J K L | Right stick | Touch the picture and push, or the right pad when the phone is on its side |
| Look ahead again | O | Press the right stick | The little robot in the corner of the picture |
| Say that it stands on a table | T | | The button under STOP |
| Lamp | F | Y | The button under STOP |
| Let him [wander](#wandering), or end that | R | Menu, the button with three lines | The button under STOP, with the minutes next to it |
| **Stop** | Space bar | B | STOP |
| Drive, or carry on after a stop | Enter | A | The round button |

## From a phone or another computer

Out of the box only the computer it runs on can open the page. There are two ways to let others in, and neither is ever on by itself:

- **[Tailscale](https://tailscale.com), the better way,** also from outside the home:

  ```
  uv run main.py --tailscale
  tailscale serve --bg 8460
  ```

  The first command only asks Tailscale for this computer's name and address, and sends the video there too. The second is yours to run: it puts the page on your tailnet with HTTPS, which phones need to keep the screen on and to use a game controller. `tailscale serve --https=443 off` undoes it. Don't use `tailscale funnel`, which would put the robot on the internet.
- **Your home network:** `uv run main.py --listen 192.168.1.20`, with this computer's own address. Nothing is encrypted this way.

Windows may ask whether Python may use the network. It has to for either of these.

**There are no accounts. Whoever can open the page can watch and drive.** With Tailscale that is everybody your tailnet's rules let through to this computer, and on a home network everybody on it. What is kept out:

- Other networks: it refuses to listen on all of them at once or on a public address, and the video goes only where the page does.
- Other websites open in the same browser: the robot checks which site a connection comes from and which name it was reached under, and no other site can put the page in a frame.
- The page itself loads nothing from anywhere else, and the robot looks nothing up either.

## Who decides

The page only says where the controls are. Everything that keeps the robot safe is in `control.py`, on the robot:

- When commands stop coming for 0.3 s, it stops walking and stands. After a whole second, the controls also have to be let go once before it walks on. That covers a closed tab, a locked phone, a lost connection and a crashed page.
- Commands that come out of order, or that answer news older than 0.5 s, don't count.
- **Stop** beats everything, and anybody watching may press it. It lasts until the driver presses Carry on. While the robot is down, it also keeps it from getting up.
- One page drives and the others watch. Taking over takes one press, and stops the robot first.
- In a fall it takes the force out of its servos, about 0.12 s before it would count as fallen, so that its legs give way instead of passing the hit on to their gears (`falling.py`). In simulation with walk v3.2 that takes two fifths off the hardest hits (above 6 N·m). Staying 3 degrees away from the joints' end stops helps far more: with both it is 2.2 a fall instead of 11.8. On springs like sole v2.1 it was 2.2 instead of 4.7 with walk v2. Neither costs a shove: he survives 264 of 288 with and without. **Not connected to real servos yet: try it on the bench before the robot first walks.**
- When it wants to walk and gets nowhere, because something is in its way or holds it, it stands and says so, see [below](#when-something-is-in-the-way).
- When a servo hasn't answered for 0.2 s, the page says which one is missing and which plug to check (`servo_watch.py`). What the robot does depends on which one:

  | Missing | The robot |
  |---|---|
  | The head's nod, turn or tilt | Stops and stands. After **Carry on** it walks again, but its head stays as it is |
  | One hip's turn or lean, or the neck's lowest servo | Stops and stands. It won't walk before that servo is back |
  | A hip's swing, a knee, an ankle, two servos or a whole plug | Lets go of all joints and sinks down |

  A single servo that comes back is woken up alone, while the robot stands. If it tips over meanwhile, it lets go like in any fall.
- When all servos get their power back, they stay limp until all 14 have their settings and lie still. Then they hold their place with a force that grows over 2 s, and it gets up slowly. `uv run main.py --pull "left knee"`, `--pull "head turn servo"` or `--pull power` shows all this: after 15 s the plug comes off for 10 s. Without power for longer than 2 s it gives up until somebody presses Stop and Carry on. The [driver for the real servos](#the-real-servos) runs the same rules, but nobody has a real servo yet.
- When its own program hangs for more than 0.25 s, not one more message goes to the servos. The power board takes their power away then, and a program that simply carried on would send goals to servos that have lost their settings. So it looks at the clock before every single message, says nothing for a second, and wakes them all up as above. The robot sinks down and gets up again. `--pull program` shows it. Shorter pauses change nothing.
- Every servo tells how many volts it gets. One that gets 3 V less than the best counts as missing. With 0.5 V less, over 10 s of standing, the page warns that a plug or a joint is going bad and names the place, and the robot carries on. Both numbers are guesses until somebody has compared 14 real servos. Two cables swapped on the power board can't be noticed like this, only the fuse's name would be wrong.
- **When it gets too much, he sits down or lets go** (`care.py`, with the numbers in `power_board.toml`), and the page says why:

  | What | He | Until |
  |---|---|---|
  | More than 6 A for 2 s: a joint is jammed or something holds him | Lets go of everything | Somebody presses **Carry on** |
  | More than 3.5 A on average for a minute | Sits down | 2 minutes later, then **Carry on** |
  | A servo at 65 °C | Sits down | 5 minutes later, then **Carry on** |
  | Battery below 9.6 V for 10 s | Sits down | He is switched off and charged |
  | Battery below 9.2 V for 10 s | Lets go, and a minute later his computer switches itself off | The key is pressed out and in again, best after charging |
  | No answer from any servo for half an hour, so he doesn't know how full his battery is | His computer switches itself off. He says so 5 minutes before | **Carry on** in time, or the key |
  | More than 1% bad answers from one plug, a servo that restarted, a servo that gave way | Only says so | |

  Sitting is a crouch, 2.5 cm lower, with the servos on. In simulation it takes as little current as standing (0.6 A), is just as steady, and nobody has to pick him up. Without force he can't sit: he tips over onto his front from nearly all of 500 poses we tried, with hits of 6 to 9 N·m on his gears. `uv run main.py --battery 3` shows it after ten seconds. [What happens to the battery after that](../hardware/power-board-v3/README.md#when-the-battery-is-empty)
- After a fall it gets up by itself and ignores the driver until it stands and the controls have been let go.
- Speeds, and how fast they change, stay below what the walk can do, to [spare its gears](../training/#how-the-walk-was-judged). It goes slower still over the edge of a rug and while wandering. At a rug that mattered with walk v2: over 10 mm it fell in 2 of 72 tries at 0.25 m/s, and in 7 of 72 at 0.30. Walk v3.2 fell in none (`uv run judge_rugs.py --drive 10`). Those numbers are together at the top of the file.
- When several things want to drive, the order is controller, app, voice, wandering. Only the app exists so far.

The camera is on only while somebody watches, and the page says so.

## When something is in the way

`steps.py` counts from the angles of the legs and the motion sensor how fast the robot really walks. If that is less than 30 % of what it was told for a whole second, something is in its way or holds it (40 % when it walks sideways, because its feet slide a little there). `blocked.py` then lets it stand, and the page says so. Let go of the controls and it tries again, or drive another way. The wandering uses the same rule, steps back and goes around.

Simulated with **walk v3.2** and the measured servo (`uv run judge_blocked.py`), 20 tries each at 0.10 / 0.25 / 0.30 m/s, sideways at 0.15 at most:

| In its way | Stayed up | Really got nowhere | Noticed |
|---|---|---|---|
| Held somewhere between hips and neck | 60 of 60 | 20 / 20 / 20 | 20 / 20 / 20 |
| One foot caught | 60 of 60 | 0 / 16 / 20 | 0 / 11 / 20 |
| Wall ahead | 60 of 60 | 18 / 20 / 20 | 18 / 20 / 20 |
| Wall at an angle | 60 of 60 | 4 / 16 / 17 | 4 / 16 / 17 |
| Wall at its side | 60 of 60 | 20 / 20 / 20 | 19 / 20 / 20 |
| Door frame that catches one side | 60 of 60 | 2 / 8 / 7 | 2 / 7 / 7 |
| Chair leg between its feet | 60 of 60 | 17 / 20 / 20 | 17 / 20 / 20 |
| Hand that pushes from the side | 60 of 60 | 0 / 0 / 0 | 0 / 0 / 0 |

- Where it didn't get stuck, it slid along the wall, or walked around the caught foot.
- It mostly notices 1.2 to 1.7 s after touching. Sooner isn't possible without many stops for nothing: the edge of a rug holds it up for up to a second as well.
- Other limits aren't better (`uv run judge_blocked.py --compare`): with 40 % instead of 30 it would notice 9 % more often, but stop for nothing 1.2 times as often at rugs and sills.

| Nothing in its way, 30 minutes each | Stops for nothing |
|---|---|
| Flat floor | 0 |
| Turning | 0 |
| A shove every 3 to 5 s | 1 |
| Rugs of 8 mm, 479 edges | 18 |
| Hard door sills of 10 mm, 252 of them | 30 |

**On his soft sole, edges are much harder** (`--tries 0 --minutes 16 --only rugs sills --sole v2.1`): walk v3.2 really hung 6 times at 255 edges of rugs and 40 times at 137 sills, and never fell. Walk v2 hung 38 times at 269 and 41 at 104, and fell 5 times. But v3.2 also stops for nothing there, 28 times at the rugs and 35 at the sills, because it often needs a moment longer than a second to get over.

**On a harder or a worn sole** it changes again (`uv run judge_soles.py`). Falls in one hour of being driven over sills of 10 mm and rugs of 8 mm, on the robot of December 30, both walks in the same courses:

| Sole | Walk v2 | Walk v3.2 | Walk v3.1, on the robot before its head got lighter |
|---|---|---|
| v2.1 as planned | 10 | 0 | 0 |
| Twice as stiff | 8 | 1 | 15 |
| Four times as stiff | 4 | 0 | 9 |
| Worn, ribs half as high | 3 | 1 | 4 |

V2 falls forward, v3.1 sideways over the outer edge of a foot. Nobody measures the printed sole, so its stiffness stays unknown until he walks on it. That's why a new walk is judged on all four alike. How a worn sole behaves is a guess.

A stop counts as "for nothing" if it would have got going again by itself within 2 s. The limits depend on how the robot steps, so run the judge again for every new walk.

## Not falling off things

`edges.py` keeps the robot from walking off a table, a bed, a step or the top of a stair, whoever drives it. It sits inside `control.py`, below the page and the wandering, and only ever makes a walk slower. To see it, start on a table and drive at the edge:

```
uv run main.py --table
```

- **A place is safe when the depth camera saw floor there,** at about the height the robot stands on. Floor it hasn't seen isn't safe. It slows down 0.8 s before the end of what is safe, and stands with its toes about 9 to 15 cm from the edge. Stopping from full speed takes it 5 to 8 cm. `uv run judge_stopping.py` measures both.
- **It remembers what it saw.** That matters because it can't see closer than half a meter with its head level, nor beside itself.
- **Nothing looks behind it.** Walking backward it only goes onto floor it saw earlier or walked over. Right after it was put down, or after a fall, it doesn't step back at all until it has walked or turned a bit. And it can't notice anything that changed behind it since: a door that opened to the stairs, or a chair somebody pushed there.
- **At a new place it looks at the floor first,** left, right and ahead, for about 4 s. That is after it was switched on, after a fall, and after somebody carried it. It notices being carried by the load on its knees, but only while it isn't trying to walk. The real robot sees that load by how far its knees stay short of where they should be (`hardware.py`). Whether real knees do that as clearly as the simulated ones, nobody knows yet.
- **When it doesn't see the floor ahead, it looks down there.** Black or shiny floor and bright sunlight can stay empty in the picture. When there is floor at the same height behind that, it goes on, slowly. When there isn't, it stays, because a real edge looks the same. On a glossy black table it doesn't walk at all.
- **It is stricter on a table.** Once it has seen an edge nearby, or while the driver has **On a table** switched on (T), it no longer trusts floor that it saw earlier but gets nothing back from now. At home it doesn't do that, because it would hesitate at every black couch.
- **The page says why it stopped,** and the driver can press **Walk on anyway** (Enter, or A on the controller). Then the guard is off for 5 s, at 0.15 m/s at most.

Not covered: being pushed over an edge, and stepping down on purpose. `uv run judge_edges.py` drives it around on things to fall off, with and without the guard, and `--homes` counts how often it stops for nothing.

In the simulator, driven in eight ways on small and large tables, beds, steps and stairs, by somebody who doesn't watch where it goes:

| | Fell off |
|---|---|
| Without the guard | 521 of 800 |
| With it | 23 of 800, all after a shove |
| With it, when nothing comes back to the camera from below | 12 of 200, 8 of them after a shove |
| The same, with **On a table** switched on | 6 of 200, all after a shove |

**What it costs at home:** driven at full speed through 27 furnished homes for 54 minutes, it never stood still for nothing. It slowed down 19 times in 10 minutes, mostly for less than 0.1 s, 0.3% of the time in all. The reason is always floor it hasn't seen yet, mostly close beside its feet when it turns. With everything black or shiny and patches of sunlight on the floor it was 52 times and 4.5% of the time, and it still never stood still for nothing. Over the sunlight it creeps on once it sees that there is floor behind it.

**What is left to worry about:**

- **A shove.** Nothing here can catch the robot when somebody bumps into it at an edge.
- **A dark, shiny floor below an edge.** The camera gets nothing back from there, and that looks the same as a black spot on the floor. So switch on **On a table** before it walks on anything raised, and stay close.
- **On a glossy black table,** or one hardly larger than itself, it mostly refuses to walk.
- **All of this is simulated,** the first two lines of the table with walk v3.2, the rest with walk v2. A new walk stops and steps back differently, so run `judge_edges.py` again for it. How badly the real camera sees dark and shiny floor is a guess. Try it first with a hand under the robot.

## Wandering

`wander.py` lets the robot walk around by itself without bumping into things. **Wander** on the page starts it, for 5 to 40 minutes, in the simulator and on the real robot alike (`roaming.py`):

- It is off after every start, and only the driver can switch it on. It asks for its walk like a driver, so all the rules above hold for it too.
- Any push on a stick takes over at once. **Stop** ends it, and so do a fall, a battery that makes him sit, trouble with a servo, no pictures from the depth camera, and the end of the time. It never starts again by itself.
- It goes on when the page is closed. Anybody who opens the page can press Stop. The key on his back takes his power away, so he sinks down.
- **When he has had no network for a minute, nobody can reach him.** Then he stops, sits down, and the page says why once he is back. An open page counts as reaching him, and so will a controller paired with him, once there is one. `network.py` asks every 5 s whether his Wi-Fi is up and its router still answers.
- He doesn't wander on a table, if somebody has said that he stands on one.
- **He doesn't know where the thick rugs are.** The map only knows the nearest 2 m and starts empty every time, so there are no places one can forbid him. The page says so at every start. Move a thick rug or close the door.
- **Press Stop before you pick him up.** His knees only [tell him](#not-falling-off-things) while he isn't trying to walk, and while he wanders he nearly always is. So when he wants to turn and his motion sensor says that he doesn't, he stands still for 2.5 s. If his knees carry nothing then, he stops wandering, and otherwise he goes on. In simulation that takes about 4 s in somebody's hand. Until then he would walk on wherever somebody puts him down.

This tests how well he does it, in the simulator:

```
uv run judge_wander.py --homes 20 --minutes 5
```

That lets it wander through 20 different furnished homes and counts what it bumps into, how hard, how often it falls or gets stuck, and how much of the floor it gets to. `--set busy=1` puts somebody in there who keeps walking past its feet. `--set stroll=1` lets the person in the home walk about, `--set dark=1` makes all furniture black or shiny, and `--with small` tries another sensor. `--set rugs=8 sills=8` makes all rugs and a sill in the doorway 8 mm high. It then counts how often the robot hangs there although nothing is in its way. It also counts hard hits on the leg servos' gears. For the stricter count add `--sole v2.1`, which takes several times as long.

Processor time on a Raspberry Pi 5: about a quarter to a half of one of its four cores, for the map, the edges and the wandering together. That is an estimate from the time on a PC (`uv run processor_time.py`) and how much slower the Pi is in Geekbench. Run it on the Pi for the real number. What the camera's own driver needs comes on top, and we found no figure for that.

How it works:

- The depth camera sees thousands of points. The robot finds the floor in them, and everything that sticks out of it by more than about 2 cm is in the way (rugs from about 1 cm, see below), up to its own height. Tables it walks under.
- All of it goes into a small map of the nearest 2 m that stays put while the robot walks, so it remembers the chair leg that is now beside it.
- Ten times a second it looks along every direction for the longest free way, and prefers where it hasn't been lately. Floor it hasn't seen doesn't count as free. When it isn't sure, it stops and looks around.
- **It turns in a curve while it walks on,** when there is room, and on the spot only where it is tight. So it looks for another way as soon as this one is free for less than 1.3 m. In the same 72 homes for 6 hours each, that got it 10% further, with about as many bumps: 18 against 14, which is within chance. It hardly spares the gears yet. On the simulator's plain floor it halved the hard hits, but on the springs of sole v2.1, which is the stricter test, there were only 2% fewer: 2856 instead of 2908 in 10 minutes. There walk v2 hits the gears about 270 times a minute straight ahead and in curves, and 385 times on the spot. So only a softer walk can change that.
- Black and shiny things leave gaps in the camera's picture. A gap that starts above floor it does see counts as something standing there.
- **Rugs:** it walks over thin ones, up to about 8 mm. From about 1 cm on, their edge is in the way, because the walk trips over it. In 17 homes with a rug of 12 mm it got onto it in 3, and in 13 before it had that rule. A later count in 21 other homes found one (`uv run judge_rugs.py --wander 12`). So move a thick rug or keep the robot out of that room. Somebody who drives can still walk onto any rug, only slower.
- **At the edge of a rug or a door sill** both feet can hang when it meets it straight on. When it hasn't got 3 cm further for 0.8 s, with such an edge right under it and the way on free, it walks on turned 20 degrees to the right for 1.5 s, then to the left. Only when both didn't help does it step back. It never does that at a drop: the edge guard comes first. Whoever drives decides that himself. In 48 homes with rugs and door sills of 8 mm, 3.2 hours, a walk that is being trained turned back at 8 of 378 edges instead of 27 of 367. Walk v2 hardly ever hangs there, and it makes no difference to it: 5 of 427 instead of 5 of 391. Counted again on the newer robot, walk v2 turned back at 7 of 353. A new walk may turn back there at most half again as often as the one in use, in the same homes, and hit the gears no more often. `judge_wander.py --against` checks both.
- **When it walks against somebody's shoe,** its nose goes down. A shoe that comes down right beside its feet is out of the camera's sight, so it used to walk on until it tipped over. Now it stands for a moment when its nose is down by more than 7 degrees, which hardly ever happens while it just walks. When that happens again at the same place within 5 s, it steps back, stands still for a second, because people walk on, and goes round. The page says so, and its diary gets a line. In 120 homes with somebody who keeps walking past its feet (`--set busy=1`), 8 hours, a shoe held it for longer than a second once instead of 12 times. In 240 homes with a calmer person, 16 hours, never instead of 10 times. It fell once in those 24 hours, and 4 times without the rule, which can be chance. In the calmer homes that costs no edges: it turned back at 72 of 2066, and without the rule at 74 of 2119. With somebody always at its feet it turned back more often, at 42 of 800 instead of 32 of 850. Six of these 42 the rule itself made at the edge, when its nose went down twice there without any shoe. The judge counts them apart. All of that is from the evening of December 31, 2026, with the simulated sole as corrected that day (`uv run judge_unlike.py run FOLDER --only usual "no nose rule" --homes 240`, and with `--homes 120 --busy`).
- **It soon forgets a shoe.** What it bumps into without seeing it, it keeps away from for five minutes. That is right for a chair leg, but a shoe is long gone by then, and a few such marks fenced it in. So where its nose went down it only keeps away for 15 s, unless that was at an edge. And closer than 40 cm its camera can't see the floor, so a shoe stayed in its map there for 40 s after it was gone. Now what came by itself goes as soon as it sees the floor right behind it again. In the same 120 homes with somebody always at its feet it stood stuck for 170 s although there was a way out, and 377 s before that, in 8 hours. By chance alone that comes in 3.5 of 100 cases. It got 5 % further. In 96 calmer homes nothing changed that can't be chance: 36 of 833 edges instead of 28 of 776, no fall.
- **When people and furniture really leave it no room,** it stands and looks round until there is some. The judge counts that apart from being stuck.
- When it still walks into something, it notices that it gets nowhere, like with a driver (`blocked.py`). It steps back from the side where that thing is, if it knows that the floor there is free, until it has really gone 10 cm. When it can't get away within 4 s it turns where it stands. It stays away from that spot for five minutes.

In 72 homes, with a person walking about, it bumped into something other than glass 20 times in 6 hours. 14 times it was the person's shoe or leg, mostly brushed from the side, and 6 times a black bed frame just as high as its head, which the camera hardly sees. It got stuck twice, never fell, and got to 72% of the floor. That was on the simulator's plain floor. On the springs of sole v2.1, in 96 homes with rugs and door sills of 8 mm, walk v2 fell 14 times in 6.4 hours, mostly forward at a sill or a rug, and walk v3.2 once, over the shoe of the person who walked past him. Since then it steps back from a shoe, see above. Two older counts: 5 bumps in 2 hours with everything black or shiny (before it turned in curves), and 42 in 10 minutes when it is blind (with walk v1.1). Two things to know:

- **It looks down.** The camera sits in the head 15 degrees down, and while wandering the head nods 13 more, to see what is close to its feet. Without the nod it bumped into things more often: 37 times against 25, in the same 96 homes for 8 hours each. That could still be chance, but the nod costs nothing.
- **Glass is invisible to the camera.** A door with a frame at the bottom is no problem. Into glass that goes down to the floor it walks at walking speed, feels it, steps back and turns away. That happened 44 times in those 6 hours, in 32 of the 72 homes. With a strip of tape or stickers 12 to 30 cm above the floor it didn't happen once, in an hour in 12 homes where it had walked into the glass before.

A small distance sensor (VL53L8CX) next to the camera made no difference that could be measured, not even at the glass door: it only sees glass it faces squarely. The simulated floor is flat and dry, there is no sunlight, and how badly the camera sees black things is a guess, so check all of this on the real robot.

## A calm head

A two-legged robot sways left and right with every step, and a head that sways with it makes the picture hard to watch. So the neck turns against the sway, 50 times a second, with one short formula in `steady.py`. It takes which way is down and how fast the body turns, both from the motion sensor, and the direction somebody wants to look in.

- **The head leans the same way as the body, only a bit less:** about 70 % of it, at the same moment. When the body leans only 2 or 3 degrees, as with walk v3.2, it's more, 80 to 98 %. It should never lean the other way, because that looks odd. A level head would be better for the picture, but it looks stiff, and it is so close to leaning the other way that a slightly quicker servo is enough to get there.
- **A lean forward or back that stays, it takes out fully.** Every walk holds the body a little forward or back: walk v3.2 up to 6 degrees forward when it walks slowly and 3 back when it walks backward, and another one we tried 8. The neck learns that lean within about 2 seconds, so slowly that nobody sees it, and looks straight ahead again.
- **The driver and the wandering stay in charge of where it looks.** The neck only counters the sway around that direction. Looking far to the side, past about 60 degrees, it can do little against leaning left and right, because no neck joint turns that way.
- It never moves the head further than [the shells allow](../hardware/body/README.md), and eases off before it gets there.
- It lets go when the body leans more than 20 degrees, and is off while the robot lies, gets up, sits or has its servos switched off. Whoever moves the neck then calls `reset()` once, and the steadying comes back within half a second of walking again.

`Settings` says how much it counters and how far ahead of the late servos it aims. The second one depends on the real servos and on the rhythm of the walk, so check it again when either changes: `uv run level_head.py` in [`training/`](../training/) measures the head's share of the lean, its timing and whether it ever leans the other way. What it costs is in [the decisions](../docs/decisions.md).

## Going straight

Every walk turns a little by itself, and differently on every floor. V3.1, for one, went straight on its soft sole, but on MuJoCo's plain floor it drifted by up to 7 degrees a second. The motion sensor feels that, and `course.py` asks the walk to turn the other way: 1 degree a second for every degree he is off course, at most 11. It does so slowly, because he also swings a little with every step and shouldn't answer that. With it he drifts 2 degrees a second at most, and it costs neither shoves nor hits on the gears.

It is off whenever he is told to turn, and when somebody turns him by hand. Then he goes on from wherever he looks. Only when he is turned very slowly, less than 23 degrees a second, he turns back afterwards, by 11 degrees at most.

## What has to be right on the real robot

The real one will differ from the simulated one. So that nobody measures what doesn't matter, one thing about the simulated one was off at a time, and it wandered through the same furnished homes as before, with rugs and door sills of 8 mm. **Nothing in this table has to be measured before he walks.** Two things clearly cost him something: a very smooth floor and worn gears. What counts is how often he falls, leans over by more than 9 degrees, turns back at the edge of a rug or a door sill, gets stuck, bumps into something hard, and hits the gears hard.

| What | Doesn't matter up to | What comes beyond that | On the real robot |
|---|---|---|---|
| **Grip of the floor.** 0.6 in the simulator | A grip of 0.4 | **Has to be right.** At 0.3 he fell 6 times in 9.5 hours, and the usual one never. He turned back at 6.1 % of the edges instead of 3.4 %, and leaned over nearly twice as often | Nothing to measure. On a floor where his feet slide while he walks he'll fall more often, so keep him off it |
| **Play in the leg joints:** how far one moves while its servo holds still | 0.5 degrees. That is the most [the maker](https://docs.waveshare.com/ST3215_Servo) allows, and [somebody who pushed three such servos by hand](https://github.com/chrisking1981/so101-bam-pendulum/tree/main/measurements/STS3215-12V/20261124-backlash-id3-id2-id6) found less than about that | **Has to be right.** At 2 degrees 65 % more hard hits on the gears, and he leaned over nearly twice as often. 4 falls in 9.5 hours instead of none, which can still be chance. First look only: at 1 degree 32 % more hard hits | Nothing to measure on new servos. Gears wear, though. 1 degree is 2 mm at the end of a part 12 cm long. When a leg wiggles that much, its servo is worn |
| **Motion sensor sits straight** | Not known. 1 degree was only tried in 9 homes each, too few to say | First look only. With 2 degrees ahead, back or left he turned back at 4.0 to 5.8 % of the edges instead of 3.0 %, and had 16 to 21 hard bumps instead of 7. With 2 degrees back he fell 3 times in 6.4 hours, left twice, ahead never | Nothing to measure: he finds it out by himself once, in simulation to 0.8 degrees or better (`level.py`, see [The real robot today](#the-real-robot-today)) |
| **Force of the servos** | 8 % less already shows | First look only. With 8 % less he turned back at 5.9 % of the edges instead of 3.0 %. With 15 % less, about what motors 40 degrees warmer have, at 7.1 %, with 21 hard bumps instead of 7 and 17 % more hard hits. He never fell | Nothing. When they are warm he turns back more often |
| **How late he feels something** | 10 ms later | First look only. 20 ms later he leaned over nearly twice as often, and nothing else showed | `round_time.py` on his own computer says whether he keeps up. That has to run anyway |
| **Depth camera sits straight,** on top of the small error it has in every simulated home | 2 degrees to the side | First look only. 2 degrees too far down he turned back at 4.9 % of the edges instead of 3.0 %, 2 degrees too far up he had 19 hard bumps instead of 7. He never fell | Nothing |
| **Several at once** | | First look only. A grip of 0.4 with servos 15 % weaker: he turned back at 9.8 % of the edges instead of 3.6 %, got stuck 9 times instead of never, and didn't fall. With 1 degree of play and 10 ms later on top he fell 6 times in 6.4 hours | A smooth floor and hot servos together are his worst case. When he keeps turning back there, give him a break |

- **Has to be right** means that it showed in 96 homes and then again in 142 others that it hadn't seen, and that it's big, such as more falls or a quarter more hard hits. **First look only** means that the second part is missing. Out of so many comparisons a few come out by chance, and the sizes are probably a little too big.
- **Doesn't matter** means that nothing showed in 96 homes, 6.4 hours. A change has to cause about 6 more falls in that time, one an hour, to be seen for sure. So something smaller can hide in every line.
- **The usual robot's own numbers differ a little from line to line,** because every change was compared with it in the same homes and on the same computer.
- **Not tried while wandering:** his weight and where it sits, a full or nearly empty battery, other soles, more grip and stronger servos. [Shoves](../training/README.md#how-the-walk-was-judged) were tried with some of them.

All of it is simulated, on the night to January 1, 2027, with walk v3.2, get-up v4 and sole v2.1, before he could find his level and forget shoes. `uv run judge_unlike.py run FOLDER --only usual "grip 0.3"` tries one, and `table` instead of `run` compares it. `--first 1096 --homes 144` takes the second homes.

## The real robot today

Nothing is built yet, so nothing here has ever moved a real part.

| Part of his program | State | What nobody has proven |
|---|---|---|
| Talking to the 14 big servos (`servos.py`) | Written, tested with pretend servos | That all 14 answer to one question, one after the other, also when one is missing. How fast. That their count grows clockwise (two sources say so). The unit of their speed. That a motor at half voltage takes half its current from the battery |
| Antennas (`antennas.py`, `extras.py`) | Written, tested with pretend servos. They sway a little while he stands, stand still while he walks, and hang limp in a fall and while he gets up. The simulated robot doesn't move his | The same, which way is forward, and whether it looks calm |
| Headlamp (`extras.py`) | Written. Goes out by itself a minute after nobody drives any more | That pin 12 switches it |
| Numbers, middle and limits (`servo_numbers.py`) | Ready for the first servo | That settings under a lock are really forgotten without power. The first servo shows it |
| Waking up and holding still (`switch_on.py`) | Ready for the first switch-on on a strap | That nothing jerks |
| When servos go silent (`servo_watch.py`) | Written, and simulated many times | How a servo behaves that has only lost its 12 V |
| Battery, fuse, heat (`care.py`) | Written, and simulated | All its limits: they come from data sheets and calculations |
| What he writes down (`diary.py`) | Written | |
| Motion sensor (`motion_sensor.py`) | Written, tested with a pretend one | Whether 60 cm of thin cable carry it without errors. How well it knows what is down while he walks: the walk was trained with 3 degrees of error. `uv run motion_sensor.py` checks by hand that it sits the right way round |
| Standing, walking, sitting, falling and getting up (`mind.py`, `hardware.py`) | Written. The same lines as in the simulator, tested against simulated hardware that only sees the bytes on the wires | That the walk works on his real legs at all. How long a round takes on the Pi 5 |
| Starting with his computer, and again after a hang (`bob.service`), with [an own core for his round](#an-own-core-for-his-round) | Written. The core and the priority work on GitHub's Linux | All of it on his own computer |
| Depth camera, for the edges and the wandering (`depth_camera.py`, `seeing.py`) | Written, tested with a pretend camera in a simulated room, with holes, sun and late pictures | That it works over USB 2 at all: its maker doesn't say. That it says when a picture was taken. `uv run depth_camera.py` shows both |
| Color camera, for the page (`color_camera.py`) | Written, tested with a stand-in for Raspberry Pi's program | That the camera is found, stands upright and shows its whole width. How late the picture is |
| Eyes, sound | Missing | |
| [Wandering](#wandering) (`wander.py`, `roaming.py`) | Written, tested in many simulated homes, and with the real robot's program in one simulated room | How well he sees real furniture. Whether [his computer keeps up](#walking-without-the-simulator). Whether he notices when somebody picks him up, or when his Wi-Fi is gone |
| Switching his computer off before the battery is empty (`care.py`, `bob.service`) | Written, tested up to the point where the program ends | That systemd then really switches it off. At how many volts the battery's own protection cuts in: the shop doesn't say |

### What he sees

The depth camera and the map have a process of their own (`seeing.py`), because putting one picture into the map takes 3 to 7 ms on a PC, and we guess 8 to 20 on the Pi. The round only copies the map, which takes less than 1 ms on a PC. For each picture the robot looks up how he stood when it was taken, from his servos, his motion sensor and his steps. In simulation that puts the camera within 4 mm and 1 degree of where it really was.

- **Without pictures for half a second he stops** and says so, and he never wanders without them. Carry on lets somebody drive him anyway, with a warning, because then nothing keeps him from walking off an edge. On a table he doesn't walk blind at all.
- When the camera's program crashes, it starts again. When pictures come back, he looks around first, as after a fall.
- `uv run depth_camera.py` shows what the camera sees, how old it is, and how much of it is empty.
- **It rests when nobody has wanted anything for 10 s.** Then it throws no infrared dots and nothing goes into the map, which we guess spares 0.8 W. It goes on sending 5 pictures a second, so a loose plug still shows. Any push on a stick wakes it, and he waits for two new pictures in his map before he walks: 0.25 s in simulation, a second at most. Where he could fall off something it never rests.

**The picture on the page** comes from the color camera: 640 x 360, 15 pictures a second, 102 degrees wide. Raspberry Pi's own program reads and encodes it, with a low priority, and his program only passes it on. A slow connection gets a third of that, 8 pictures a second. The camera is only on while somebody watches, and nothing gets saved. `uv run color_camera.py` says whether pictures come.

### His computer, once

Not tried yet. The reasons are in [pins.toml](pins.toml), [power_board.toml](power_board.toml) and the [power board's page](../hardware/power-board-v3/README.md#when-the-battery-is-empty).

- In `/boot/firmware/config.txt`: `dtoverlay=uart4-pi5`, `dtparam=i2c_arm=on,i2c_arm_baudrate=400000`, `dtparam=uart0`, and for the [color camera](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/12MP-IMX708/) `camera_auto_detect=0` and `dtoverlay=imx708`
- With `sudo rpi-eeprom-config --edit`: `POWER_OFF_ON_HALT=1` and `PSU_MAX_CURRENT=5000`
- In `/etc/systemd/system.conf`: `RuntimeWatchdogSec=5` and `CPUAffinity=0 1 2`, which keeps all other programs off [the core of his round](#an-own-core-for-his-round)
- Its Wi-Fi must not save power, or commands arrive late: `sudo nmcli connection modify "the network's name" 802-11-wireless.powersave 2`, then restart it. `iw dev wlan0 get power_save` has to say `off`
- `99-realsense-libusb.rules` from the depth camera maker's [SDK](https://github.com/realsenseai/librealsense/tree/master/config) into `/etc/udev/rules.d`
- [bob.service](bob.service), as it says there, but only once the first steps on the strap went well

### An own core for his round

His round has to be done every 20 ms, whatever else his computer does. So it has the last of the four cores for itself, and a priority that no other program gets. The page, the cameras and whatever comes later, such as [hearing and speaking](../docs/hearing-and-speaking.md), share the other three. `own_core.py` takes both, [bob.service](bob.service) allows it, and the line in `system.conf` above keeps everything else off that core. Started by hand he runs without the priority, and says so.

**Check on the bench,** before he walks for the first time. Nobody has done it on his computer yet. Neither needs a servo:

1. **Is it in time beside other work?** The first line allows the priority in this window only.

   ```
   sudo prlimit --pid $$ --rtprio=40
   uv run round_time.py --wander --busy
   ```

   It takes a minute or two, while three other programs work as hard as they can. Good is `0 of ... rounds took longer than 20 ms`, and no line that says his round couldn't get its own core. Otherwise he doesn't wander yet, and we first make the round shorter.
2. **Does his real program have it?** With him switched on by `bob.service`:

   ```
   ps -eLo psr,cls,rtprio,args | grep "[m]ain.py"
   ```

   Exactly one line begins with `3  FF     40`: his round. All others begin with 0, 1 or 2 and say `TS`.

After that his diary counts every late round (`diary.py`), also with everything running.

### Walking without the simulator

```
uv run main.py --real --strap    # the first times, while he hangs on a strap
uv run main.py --real            # he lies on the floor
uv run round_time.py             # how long he thinks in every round, on this computer. --wander: while he wanders
```

On the strap he asks before each step, on the page and in the window where the program runs. **Carry on** on the page or Enter in the window says yes, Stop and the space bar say no:

1. He wakes up limp, and holds still where his joints are.
2. He moves slowly into the pose he stands in, at most 30 degrees a second.
3. He takes steps in the air for 5 seconds.
4. Somebody lets him down onto the floor.
5. The first time he then finds his level, see below. From then on he can be driven.

After any doubt he is limp, wakes up again and asks the same question once more. On the strap he never tries to get up, because he would only kick.

- **He finds his level once** (`level.py`), because two screws easily put the motion sensor two degrees askew, and that costs him falls and the edges of rugs. He stands still on a flat floor for 10 to 25 seconds with nobody touching him, compares what the sensor says with how his legs say he stands over his flat feet, and stores the difference in `.bob/level.toml`. In simulation 24 robots had it up to 3 degrees askew, with servo zeros and the sensor's own trembling half a degree off: 0.5 degrees were left over in the middle and 0.8 at most. Above 5 degrees he refuses and says to look at the screws. After the sensor was unscrewed: `uv run main.py --real --level`. A floor that leans goes in as well, so take a flat one.
- **Only `hardware.py` holds the servos.** 50 times a second it asks them and the motion sensor, lets `mind.py` think, and tells them where to go. `servo_watch.py` decides whether they may move at all, `control.py` what the driver may do.
- **On any doubt everything goes limp:** no news from the motion sensor for 0.06 s, a missing leg servo, a program that hung for a moment, or a goal that isn't a number. Without the head's servos he stands still and says so.
- **He gets up only after somebody said Carry on,** when he was switched on lying down. After a fall while driving he gets up by himself, as in the simulator.
- **The same goals for the same readings:** a test runs the simulator's robot and the real one's program side by side through a walk, a shove, a fall, getting up and sitting, and compares what arrives in all 14 servos in every round. Walking 8 s behind the pretend wires, he gets as far as in the simulator within 2 % and sways as much.
- **A round takes 7 to 8 of the 20 ms on a PC:** 1 to 1.5 to think, depending on what else the PC does, and 6 for the bytes, which is calculated. **For the Pi 5 our estimate is 9 to 12 ms,** because we take it as 2.5 to 3.5 times slower than that PC (2.5 in Geekbench 6, and more to be careful). The slowest round in a hundred would take 11 to 16. **While he wanders it gets tight:** with the edge guard and the wandering he thinks for 1.8 ms on the PC, and for 3.6 in the slowest round in a hundred. That would be 11 to 13 ms on the Pi, and 15 to 19 in the slowest. Only the Pi itself can tell: run `round_time.py` there first. If it is too slow, the motion sensor could be read while the servos answer, which saves 1.4 ms. In simulation he walks just as well when every round takes 19 ms, and with a few lost bytes and wrong bits on top.

## The real servos

`servos.py` talks to the 14 big servos over the three thin wires to the power board. It has the same place as the simulated ones: `servo_watch.py` says what to do, and every message asks it first. `antennas.py` does it for the two small ones, on their own adapter. `joints.toml` says which number each servo has.

**Nobody has tried any of this on a real servo.** The tests talk to pretend ones (`pretend_servos.py`), which answer like the makers' documents say, lose bytes, garble their answers, go silent, have the same number as another, and forget their settings without power.

**Before anything is built, every servo gets its number,** one at a time on the loose adapter, with 12.6 V from the battery charger:

```
uv run servo_numbers.py COM5                       # the 14 big ones, and it says what to plug in next
uv run servo_numbers.py COM5 --move "neck"         # moves one that has its number slowly both ways
uv run servo_numbers.py COM5 --antennas            # the two small ones, later, on their own adapter with 5 V
uv run servo_numbers.py COM5 --only "left knee"    # a single one. --from "neck" carries on there
```

- It writes the number and what stays in the servo for good (`[stored]` in `servo_settings.toml`): most force, both ends of its joint and 5 degrees more, no waiting before it answers. Then it reads all of it back, moves the servo 15 degrees both ways, and leaves it in the middle for its horn.
- **It stops before it writes anything** when nobody answers, when two do, when the volts are wrong, or when it's the other kind of servo. An antenna servo at 12 V dies, so then it says to pull the charger at once. Two new servos have the same number: that shows because they talk at the same time, and that is garbled.
- With the first servo it also asks which way it turned, and has you pull its power once: then it must remember its number and forget the rest.

The first switch-on, with him hanging on a strap and a hand at the key:

```
uv run switch_on.py            # all 14 wake up and hold still. Ctrl+C lets go
uv run switch_on.py --stand    # then they move slowly into the pose he stands in
```

- **A round takes about 5 of the 20 ms** in a tick, by calculation: goals to all 14, their answers, and a look at the settings of one of them. When a whole hip goes silent, it takes 15 for the first tenth of a second, and then 9.
- **The force limit goes out before the goal,** so no servo hears a goal without its limit. A limp one only ever hears "off", because a goal would turn its force on.
- **A servo whose volts dipped starts again without its settings.** He looks at one servo per round, notices that within 0.3 s, and writes them again.
- **A wrong bit** shows in the checksum, but one in 256 slips through. A joint that seems to turn faster than 20 rad/s is not believed.

**He writes down how he is doing** (`diary.py`), in place of tests: once a minute the current, volts and heat of every servo, wrong answers for each plug, late rounds and how long he walked, and at once every fall, every problem and every time his feet met something while he wandered. No pictures, no sound, not where he was, and nothing leaves the robot. The files are in `bob-diary` in his home folder and never take more than 5 MB, which is about 140 hours. Then the oldest day goes. After every 20 hours of walking the page asks somebody to look at his cables and soles.

```
uv run diary.py                # what is in there
uv run diary.py --looked       # somebody has looked at cables and soles
uv run main.py --diary FOLDER  # the simulated robot keeps one only when it is told where
```

## What is where

- `mind.py`: what he does with his joints: standing, walking, sitting, letting go, getting up. The simulator and the real robot run the same lines.
- `hardware.py`: the real robot, see above. `pretend_robot.py` is the simulated hardware for its tests.
- `depth_camera.py`: the driver for the depth camera. `seeing.py`: its pictures' way into the map, in a process of its own. `pretend_camera.py` stands in for it in the tests.
- `color_camera.py`: the color camera's pictures for the page. `pretend_rpicam.py` stands in for Raspberry Pi's program in the tests.
- `extras.py`: what the antennas do, and the headlamp.
- `servos.py`, `antennas.py`: the drivers for the real servos, see above. `servo_bus.py` has the messages, `servo_numbers.py` gives servos their numbers, `switch_on.py` is the program for the first switch-on.
- `servo_watch.py`: what to do when a servo is missing, and how to wake the servos up without a jerk. `power_board.toml` has the numbers and the reasons.
- `judge_servos.py`: pulls every servo and plug in turn, 20 times each while the simulated robot stands, walks and turns, and counts what happens.
- `steps.py`: counts how fast the robot really walks, from the angles of its legs and the motion sensor. `blocked.py` uses that to notice that something is in the way, and `judge_blocked.py` tests it with walls, a door frame, a chair leg, a caught foot and a hand, and on rugs, door sills and after shoves. With `--compare` it tries other limits for the rule on the same walks.
- `falling.py`: notices a fall from the motion sensor, early enough to let go. The simulator runs the same code, and [`judge_safety.py`](../training/) tests its limits.
- `servo_settings.toml`: what the robot has to write into its servos after every power-up, with the reason and the source for each value. The driver for the real servos and the simulator both read it.
- `robot.py`: what the rest may ask of a robot. `simulated.py` answers it with the simulator, in the room from `room.py`, and `hardware.py` with the real one.
- `motion_sensor.py`: how fast he turns and which way is down, from the real sensor. When a reading is missing, late, frozen or impossible, the last one gets older, and at 0.06 s he lets go. Then it frees the wire and starts the sensor again.
- `diary.py`: what he writes down while he is used, see above. `care.py`: when he sits down or lets go, see above.
- `control.py`: the rules above. It runs in the robot's own thread, together with the walking.
- `course.py`: keeps him going straight, see above. The simulator uses the same file.
- `steady.py`: keeps the head calm, see above. The simulator and the training use the same file.
- `server.py`: the web server and one WebSocket per page. Messages are defined in [`shared/`](../shared/).
- `video.py`: the camera, encoded once as H.264 and sent to everybody watching with WebRTC. Sound can go over the same connection later.
- `nearby.py`: the map of the nearest 2 m that the next two share. `edges.py`: not falling off things, see above.
- `wander.py`: walking around by itself, see above. `roaming.py`: when it may. `network.py`: whether anybody could reach him. `senses.py` gives it what the simulated robot senses, and `judge_wander.py` tests it in many homes. `judge_edges.py` does that for the edges, `judge_stopping.py` measures how far it walks on when told to stop and how close its toes get to an edge, and `judge_rugs.py` tries thick rugs. `judge_soles.py` drives him over sills and rugs on harder and worn soles. `judge_push.py` finds out how hard a hand has to push before he falls. `judge_unlike.py` finds out what the real robot may do differently from the simulated one: the same homes with one thing about him changed at a time, such as the floor's grip, weaker servos, play in the joints or a crooked sensor (`unlike.py`).
- `processor_time.py`: how much of a processor all of this needs, here or on the Pi.
- `judge_delay.py`: how old the picture is that the driver sees, and how long a key takes to reach the robot, also over a slow network.
- `page/`: the page, in TypeScript. `main.py` builds it when it changed.

## Tests

```
uv run playwright install chromium   # once
uv run pytest
cd page && npm test
```

`test_control.py` has the safety rules, `test_servos.py` and `test_servo_numbers.py` the real servos, `test_motion_sensor.py` the motion sensor, `test_hardware.py` the real robot's whole loop, `test_seeing.py` the depth camera, `test_color_camera.py` the color camera, `test_extras.py` antennas and lamp, `test_roaming.py` what starts and ends the wandering, `test_diary.py` what he writes down, `test_care.py` when he sits down or lets go, `test_blocked.py` and `test_steps.py` noticing that something is in the way, `test_edges.py` the edges, `test_wander.py` the wandering, `test_steady.py` the calm head, `test_server.py` talks to the server like a page would or shouldn't, and `test_page.py` drives in a real browser. Windows may ask about that browser's network access. It doesn't need any.
