# The robot's body

- `shell/`: the 37 shell parts of the simulated robot, our own design. To try a change in the simulator before it goes in here: `uv run export.py --try`, then start the simulator with `BOB_BODY` set to `design/_out/body`.
- `frame/`: our own frame, drawn by the `.py` files there: see [below](#our-own-frame-parts). The 6 `.obj` files are from two community mods. Nothing wears them any more, and they are not for printing. See [IMPORTS.md](../../IMPORTS.md)
- `body.toml`: which part goes where, its color and its estimated weight. The simulator reads this. What a whole section weighs comes from the [3D model](../model/), though.
- `design/`: the design itself, as code. `uv run design.py` rebuilds and checks the parts, then `uv run export.py` updates everything above.
- `design/walls.py`: how thick the walls of each printed part are, thinnest first
- `design/new_head.py`: the head, with its calm face. `uv run new_head.py` draws it, `uv run check_new_head.py` checks it (clashes, poses, views, taking it apart, walls, printing) and `uv run test_new_head.py` tests its outside. [`../model/`](../model/) and `design.py` take it from there.
- `design/test_shell.py`: tests of the body and the thigh covers: the hip cap and the screws stay on their flat face, and no line or panel runs over an edge. `uv run test_shell.py`
- `pictures/`: studio photos (`uv run photo.py`) and films of it walking, getting up or racing other walks (`uv run film.py walk`), made with Blender from the [3D model](../model/). uv installs Blender's Python package by itself, about 400 MB. It needs an NVIDIA, AMD, Intel or Apple graphics card to be quick: on an RTX 4070 SUPER, a film takes a few minutes.
- `pictures/night.py`: what his camera sees in a dark home, with the headlamp's light and the camera's grain worked out in real units (`uv run night.py`). It draws on the processor, about a minute for each picture, and downloads the furniture it needs. The lamp is the 1 W LED in a silver cone, a Carclo 10170 (76 degrees).

## Battery, charging and power button

`battery_cradle` holds all three, so the tail comes off without any wires on it.

**To change the battery,** switch him off and take off the tail:

1. Find the small hole at the right end of the black catch on his back. If the head hangs in front of it, lift it a little.
2. Put a 2 mm hex key through it, 40 mm deep, and turn the screw behind it until it comes free. It stays in the tail.
3. Pull the tail back and up, along a slope of 45 degrees.
4. Unplug the battery: its yellow plug leans under the power button. Then unscrew `battery_bar`, pull it out to his left, and slide the battery out.

Back on it goes the same way. Turn the tail's screw hand-tight and no more: it sits in a brass insert, and has to last for years of this.

- The cradle hangs under the back cage on four M3x16 screws from above, into heat-set inserts in its feet. Put it in before `pan_rear`.
- The battery slides in from the back, with 1.5 mm of foam on every side. `battery_bar` goes across behind it, from the robot's left, with one M3x10 screw. The plug sits behind the bar: pull it out on its wires, then unplug it.
- The charging jack (Same Sky PJ-005A) goes through the back plate from the inside, with its washer and nut on the outside.
- The power button sits on the cradle's sloped seat: `button_housing` goes on with two M3x10 screws and holds the key, a small switch that stays in (E-Switch TL2230) and a white LED. Push the key in and he is on, flush with his back. Push it again and he is off, and it stands out by 1 mm. The slit of light above it shines while he is on.
- Its key has 0.2 mm of air all round and a rim behind it, so it can't fall out. A hard push lands on the switch's case, not on its works. Print key, housing and `light_bar` first and try them: the fit is untested on a real print.
- Keep the light off the white shell: the housing is black, with its own shaft for the LED. Blacken the pocket behind the slit with a permanent marker before the clear bead goes in.

Print the cradle standing on its back plate, without supports.

## How the body's covers hold

All screws are M3 with a round head, for a 2 mm hex key, in brass inserts. All but the tail's are reachable while he stands on his feet.

| Cover | Held by |
|---|---|
| Middle, `trunk_mid` | Four hooks that snap under the edges of the front deck's roof |
| Collar round the neck, `neck_collar` | A hook on the left under the middle's rear edge, and two tongues under the chest |
| Front and rear belly, `pan_front`, `pan_rear` | One screw each from below, into the hip carrier |
| Soft back edge, `pan_edge` | A bulb along its inside, pushed into a groove in the rear belly. No tools, and the belly stays on |
| Chest, `trunk_front` | Two screws low in front, into the front belly, and one on each side, into the middle |
| Tail, `trunk_tail` | Four tongues under the middle's edge, and one screw into the right tower of the back cage. The screw has a washer and 1 mm of play across, so that it only holds the tail back and doesn't pry on the cage in a fall |

The chest's two upper screws hold nothing, they are only there for the look: the same M3x8 as the lower two, which cut their own thread into the chest.

**The rear belly's back edge is a soft black strip of its own,** in TPU 95A, 3 mm farther out than the white tail. When he falls on his back, he nearly always lands on one of its two corners, turned 10 to 40 degrees to the side. The strip gives way there by 3 mm at about 700 N, and by 4 at 1,200. In about 860 simulated falls the hardest push of tail and belly on the frame drops from about 1,800 to about 1,500 N, and it hardly matters whether the TPU comes out half or twice as hard. A fall onto the tail alone stays as hard as before. All of that is calculated, nothing is measured. The corners are solid, and between them it has pockets that are open to the inside. It prints on its slanted outside, without supports. `SOFT_EDGE = False` in [`design.py`](design/design.py) draws the belly without it. [How it is calculated](frame/squeeze_edge.py), and [what it is worth in falls](../../training/soft_back.py).

**In a fall onto his back** the wide white face lands right after it: the catch lies 2.5 mm behind it. The push goes through the middle cover into the rear edge of the front deck's roof, and through the rear belly into the hip carrier. Next to nothing reaches the battery's cradle: the belly keeps off it, and the tail's wall touches its back plate only from a hit of about 600 N on, with 71 N at 1,000. The covers may crack in a hard fall. [`../model/cover_strength.py`](../model/cover_strength.py) calculates it, and [`../model/held.py`](../model/held.py) looks for parts that nothing real holds.

**The middle cover rests on the front deck's roof with two ribs at the back,** and each has a small notch since body v4.3, for a screw head that may stand there on the roof: middle at (-51.75, ±45.25), up to 4.5 mm wide with 1 mm of air. The notch hardly matters for the strength: in a hit of 1,000 N on the tail the plastic round the worse rib has a margin of 0.84, and 0.87 without the notch. Below 1 it starts to crack. The tail's own wall is at 0.33 then, so it cracks first. `uv run cover_strength.py FOLDER --hits back_half --round -49.7 -50 85` calculates it.

## The head in numbers

227 mm long, 196 wide and 70 tall without the antennas: x from -103.8 to 123 and z from 170 to 240, in mm from the base point with the robot standing straight-legged. About 760 g without the antennas, which add 7 g each, and its middle is at (32, -3, 206). Added up from the [3D model](../model/) on December 30, 2026, with `uv run made_of.py head` there. What the simulator counts with is in [`training/our_robot.toml`](../../training/our_robot.toml):

| | g |
|---|---|
| printed parts, in ASA, and the ten soft washers. [As the slicer counts them](../model/slicing.py) | 305 |
| electronics, with the antennas' adapter, foam and a 1 mm heat plate | 281 |
| antenna servos | 26 |
| tilt servo, its holder and the bearing | 74 |
| screws, nuts and 32 brass inserts | 46 |
| wires, estimated | 20 |

**It gives a little in a fall.** Ten rubber washers, 9.2 mm wide and 2 mm thick, printed in TPU 85A, sit under the hood's eight screws and under the two long ones in the back. Tighten those only until the washers begin to give, with a [dry coat of Vibra-Tite VC-3](frame/README.md#tightening-the-screws) on their thread. The hood has solid blocks behind the face's lower corners, and the wall round each antenna ends 0.3 mm behind the antenna's hub, so the shell takes a blow there and not the servo's shaft. [LOADS.md](../model/LOADS.md) says how strong it is.

**The wires in the head** are held with 2.5 mm cable ties: two slots at the rear and two at the front of each of the deck's rails, a small bridge in front of each lever connector, a shelf right in front of the regulator's inputs that takes the pull of the neck's wires, and a mast beside the regulator for its 5 V wires.

**The antennas** turn on two small 5 V servos, Feetech SCS0009, which hang on posts inside, so no screw shows. Their adapter stands on the floor of the head at the left, and two lever connectors, one on each side in front of the neck, share out the 5 V. All three are wired up on the bench, before the floor goes on. Their limits are in [`robot/servo_settings.toml`](../../robot/servo_settings.toml).

Boxes that match its outside, in the form `training/learn/getup.py` uses: middle, full size, degrees tipped forward. They are 1 mm off on average, and at most 5 mm too far out and 7 mm too far in.

```python
([90, 0, 208], [53, 159, 58], 11.9),
([-86, 0, 195], [1, 135, 35], -8.7),
([87, 0, 202], [44, 191, 31], -0.2),
([-56, 0, 218], [103, 105, 4], -23.9),
```

## Our own frame parts

Trunk, neck, legs, feet and the head's bearing holder, drawn in `frame/`. The [3D model](../model/) has them. The simulated robot keeps its older, simpler legs until its next walk is ready.

| File | What it draws |
|---|---|
| `frame/trunk_bottom.py`, `frame/trunk_top_front.py`, `frame/trunk_top_back.py`, `frame/battery_cradle.py`, `frame/neck_links.py` | The body's frame, the battery's cradle and the links in the neck. How to print them, put them together and change something: [frame/README.md](frame/README.md) |
| `frame/hips.py` | The hip bracket, between the servo that leans the leg and the one that swings it. The black frame round the hip is part of it |
| `frame/hips_aluminum.py` | The same bracket of two bent aluminum sheets, only to compare: [`aluminum.py`](../model/aluminum.py) says how strong it is |
| `frame/thighs.py` | Two thigh plates and the spacer between them. The outer one carries the white thigh cover on two posts |
| `frame/legs.py` | Two shin plates and the spacer between them. Also the aluminum version of the inner plate, as STEP and as a DXF for a laser cutter, and a shim for the horns |
| `frame/feet.py` | Foot plate, two arms, sole, foot cover, toe cap, ankle cap and shin guard |
| `frame/bearing.py` | The holder of the head's rear bearing |
| `frame/wires.py` | The way of the ankle's cable, and how its loop at the knee bends |

`uv run --project ../../model legs.py` in that folder writes the STEP files into `_out/`, and the same goes for the others. For photos of them: `uv run photo.py hero foot` in `pictures/`. [FRAME.md](design/FRAME.md) says what the parts have to do and [LOADS.md](../model/LOADS.md) how strong they must be.

### How a hip and a thigh work
- **The bracket is one thick part,** because the whole leg hangs on it. It prints upside down, lying on its roof, and needs support only under the two arms. Carbon nylon, solid.
- **The hip swing servo goes in from below,** with its horns, the inner thigh plate and the spacer already on it: front edge first, then tilt it up under the roof. A test follows that way.
- **Where the swing ends:** nothing touches until 3 degrees past the joint's limits. Forward, a soft pad on the outer thigh plate then lands on the bracket. Backward there is nothing to hit. Two more pads under the inner plate end the knee's travel. All six pads of the robot are the same small TPU part, `knee_pad()` in `legs.py`, held by two pegs.
- **Cables:** the one to the hip swing servo comes over the bracket's wall into the servo's upper socket. The one to the knee crosses the bracket's roof under two cable ties, hangs in a loose loop behind the hip's axis, and is tied once more to the outer thigh plate.
- The inner thigh plate slopes at its rear edge, because the body comes near there when the leg is swung back with the foot turned out.
- **How strong the bracket is,** calculated, not measured ([LOADS.md](../model/LOADS.md#our-parts-weakest-first)). The numbers say how many times the load it holds; each case needs the second column:

| | needs | published bracket | ours, v1 | ours, v1.3 | ours, v1.4 | **v1.4 now** |
|---|---|---|---|---|---|---|
| Ordinary steps, a million of them | 1.3 | 0.58 | 1.13 | 1.94 | 1.97 | **2.97** |
| Hardest moment of walking | 2 | 1.02 | 2.02 | 2.00 | 2.41 | **2.15** |
| Getting up | 2 | 1.04 | 2.52 | 1.88 | 2.15 | **2.51** |
| Blocked servo | 1.5 | 1.21 | 1.82 | 2.00 | 2.10 | **2.01** |
| Fall | 1.5 | 0.56 | 1.41 | 1.45 | 1.61 | **1.69** |
| 10 cm drop, a wish | 1.5 | 0.54 | 1.13 | 0.97 | 1.14 | **1.12** |
| 20 cm drop, a wish | 1 | 0.41 | 0.87 | 0.73 | 0.82 | **0.84** |

  All in carbon nylon. The last column is with get-up v4 and every part at its true weight, the two before it are with get-up v3 and a lighter head. The first two are with older loads, walk v1 and a hard sole, and with a coarser mesh, which was up to a tenth too kind. Walk v2 on the soft sole is much kinder in ordinary steps, but getting up and drops are harder. With the older loads ours in ASA reached 0.90 in a fall, and two bent aluminum sheets of 2.5 mm 0.28: they would stay bent.

  In v1.3 the weakest place was the hollow corner on top of the rear arm, beside the hip side servo's plugs. In v1.4 it's the plastic at the upper rear screw of the hip swing servo, where servo, screw and horn leave only 0.6 mm. By a very rough rule it lasts some thousand hours of walking.
- **The hip blocks** are carbon nylon too, solid, and both are ours. The upper one is a cap over the servo's upper end, so the servo's case takes the twisting and four small screws only hold it. The [frame's README](frame/README.md) has more on it. The lower one: the published one hangs on two small tabs behind the servo, so every push from the ground pries at two 2 mm screws, with up to 760 N in a drop. Ours holds the servo in front and behind, and its four screws carry 50 N at most. For the calculation, each countersunk head presses on a flat ring halfway down its cone. Needed, as above:

  | | needs | **our upper block, v3.1** | published lower block, older loads | **our lower block, v2.1** |
  |---|---|---|---|---|
  | Ordinary steps, a million of them | 1.3 | **10.1** | 0.57 | **4.86** |
  | Hardest moment of walking | 2 | **9.33** | 0.64 | **7.70** |
  | Getting up | 2 | **4.56** | 0.61 | **3.30** |
  | Blocked servo | 1.5 | **3.86** | 0.34 | **3.82** |
  | Fall | 1.5 | **3.08** | 0.31 | **1.98** |
  | 10 cm drop, a wish | 1.5 | **4.47** | 0.50 | **2.55** |
  | 20 cm drop, a wish | 1 | **2.94** | 0.25 | **1.89** |

- **Check both hip brackets for cracks after every 50 hours of walking,** first in the hollow corner on top of the rear arm, beside the hip side servo's plugs, then at the screws of the hip swing servo, above all the upper rear one. Take the thigh covers off for that.

### How a lower leg works
- The left leg is the mirror image of the right one. For that, the left knee and ankle servos sit turned half round, and turn the other way. The robot's software finds that in [`shared/servos.json`](../../shared/servos.json).
- The black parts carry the robot. The white ones and the round cap only cover, so a cracked cover doesn't stop him.
- **The cable to the ankle** comes from the knee servo's front socket. It makes a loose loop of 46 mm round the back of the knee, then lies in a channel in the outer shin plate, where a cable tie holds it, and turns into the ankle servo's rear plug. A test sends it, at its full size, past every part of thigh and shin over the knee's whole travel: it goes through nothing, and what moves past it stays 1.6 mm or more away. The heads of the knee's outer screws lie below the plate's face, because the cable passes right over them. A little of it may show. From plug to plug the way is 104 mm: make the cable 110 mm long, because the 150 mm one from the box would hang out.
- **The sole is hollow and soft,** so that the hits of walking reach the servos' gears weaker. Three thin ribs run along the foot. The outer two are only a little bent: they hold him steady while he stands (0.4 mm on one foot) and buckle when the foot lands, so the force rises slowly over the next 3 mm. The hollows between them are open only to the foot plate, so no dirt gets in. Size and outline are those of the published sole. Calculated, not measured:

  | Squeezed by | 0.5 mm | 1 mm | 2 mm | 3 mm |
  |---|---|---|---|---|
  | Force | 35 N | 50 N | 75 N | 89 N |

  Tilted 8 degrees onto its heel or toe it pushes back with 5 N at 1 mm, 15 N at 2 mm and 30 N at 3 mm.

  Further down, more roughly calculated: about 130 N at 4 mm and 170 N at 4.5 mm. From about 5 mm on it is hard, because the ribs then lie on each other. While he walks, an edge of the sole gets squeezed by up to 4.8 mm. That comes from the walk test with nearly these numbers.

  This is sole v2.1. Sole v2 had thinner ribs, and the first calculation for it was too coarse to let them buckle. It promised 95 N at 3 mm, but really gives about 62 N, and 32 N at 1 mm. So v2.1 was calculated a second time with twice as many pieces. That came out 5 to 7% lower at these four depths, and its numbers are in the table.

  The same TPU can be half or twice as stiff, depending on brand and heat, and nobody knows it before he walks. If he walks badly, print the soles softer or harder: thinner or thicker ribs (`RIBS`) and walls (`SIDE`, `END`) in `feet.py`. Too soft is the smaller mistake, because hard soles wear out the gears.

  **Look at both soles every 20 hours of walking, and change them as soon as one has a hole.** They wear at the heels first. The bottom is 1.6 mm thick, and once it's through, the ribs get shorter and he lands harder and harder: [how long that takes](../../training/README.md#how-the-walk-was-judged).
- **Horn height** is the one size nobody has measured. So put both horns on one servo and measure it with calipers before you print the legs: 36.85 to 37.1 mm from outside to outside is what they leave. The free horn slides 0.9 mm on its shaft, and that covers the sizes we found. If it doesn't, only the spacer has to be printed again, in another length, or a shim goes under the free horn's plate and arm.

### Printing

[PRINTING.md](../model/PRINTING.md) has every part in one table: which way up, its supports, time and weight. The sole's bottom bridges 7 mm from rib to rib. Carbon nylon means Polymaker Fiberon PA612-CF15: about 160 g for both legs, from a 1 kg spool for about $50. It takes a hardened nozzle, a dry box and 16 hours in an oven at 100 degrees C afterwards. LOADS.md has the details. The rest of the spool is for the trunk's frame, which needs it too.

### Building a leg
**Left or right?** Hip bracket, thigh plates, foot plate, foot arms, foot cover and ankle cap look nearly alike but fit only one side. On a face that ends up hidden, right parts have one small dot and left ones two. Spacer, sole and toe cap fit either foot.

1. Press in the brass inserts: four in the spacer, eight in the foot plate, three in the foot cover.
2. Inner shin plate onto the knee's driving horn, with a washer under each screw. Spacer onto it. Plug the ankle's cable into the knee servo's front socket.
3. Outer shin plate onto the free horn and the spacer.
4. Foot on the bench, round the ankle servo: both horns onto the servo, an arm onto each horn, and the foot plate up between the arms with six screws. Slide the toe cap into the cover, lower both over the servo, and put in three screws from below. Then the sole. Last the eight horn screws with their washers, four on each side: the cover doesn't get past their heads.
5. Slide the servo with the whole foot on it up between the shin plates and hold it with four of its own small screws. Lay its cable into the channel, plug it in, tie it down.
6. Ankle cap and shin guard.

**To change an ankle servo or a foot cover,** take off ankle cap and shin guard, unplug the servo, undo its four small screws, and slide it down with the whole foot. The leg stays on the robot. On the bench, undo the eight horn screws first, then the sole and the three screws under it. Now the cover lifts straight up. For the servo, undo the arms' six screws as well.

The depth camera is tilted 15 degrees down behind the flat face (`LOOK_DOWN` in `../model/parts/head_shell.py`). Standing with the head level, it sees the floor from about 0.47 m on and up to 10 degrees above level. More doesn't fit without making the head bigger: the plugs on the eyes' backs are in the way. The color camera stays level: it sees the floor from about 0.56 m on, and a standing person's face from about 1.9 m away.

## Changing the hood or the back
A fall onto a hard floor can leave a crack in the white hood or the white back of the head, on carpet hardly any does ([how often](../model/LOADS.md#the-new-head)). He works on with a hairline crack, so print a new cover when it bothers you, none ahead: 4.6 h for the hood, 4 h for the back, up to $2.50 of ASA each. One 2 mm hex key does all of it, but for the antennas' and the speaker's small screws.

- **Hood:** eight screws: four in the roof, one on each side, two from below. Then it lifts straight up, with its black corner caps on, and no wire hangs on it. The caps move over to the new one, with two screws each. The new hood needs six M3 inserts pressed in first: four under the caps and two at the bottom in front. The rubber washers stay on their posts.
- **Back:** the hood first, for it laps over the back. Then four screws, two in the roof and one on each side, and three plugs: both antenna servos and the speaker. It slides straight back. Speaker, antenna servos and antennas move over into the new one: twelve small screws, and the middle screw in each servo's horn.
- **No thread wears out by it.** Every screw that holds hood and back goes into a brass insert, in the deck, the floor, the bearing holder or the hood itself. The small screws of speaker and servos cut their thread into the back, which is new each time. Only the antennas' hubs sit on plastic horns: after a few changes a screw may turn through there, and then a new horn is the cure.

## How far the head may move

In degrees, leaning back above 0, with the head turned as far as you like:

- neck + nod: from -(55 - 2 x tilt) to 30 - tilt / 2. That is -55 to 30 with the head level, -25 to 22 at 15 of tilt and 5 to 15 at the full 30.
- nod and tilt together at most 60, whichever way they go.
- antennas at most 60 forward or back.

In 8,000 random poses inside this rule nothing touched. `head_may()` in [`model/joints.py`](../model/joints.py) is the same rule as code, and `keep_head()` in `training/sim.py` keeps the simulated robot to it. The antennas have no software yet: their limit goes into the servos themselves, before the hubs are screwed on.

## Status

The legs stay 3 mm away from the body's covers at every hip angle that the joint rules in [`training/sim.py`](../../training/sim.py) allow. Two parts of the frame inside come closer: about 1.1 mm between the hip bracket and the hip carrier's bearing ring, only with the leg leaned all the way in, and 1.9 mm at the battery cradle. `uv run leg_room.py` in [`hardware/model/`](../model/) tries some 100,000 poses. `design.py` also checks it in our own walk. The simulated robot still wears the first body, which was tighter: in 200 runs of random commands and shoves, a thigh touched the tail in 2 of them (`uv run clearance.py drive --runs 200` in [`training/`](../../training/)).

The sizes of the cameras and sensors are guesses until we have the real boards. [PRINTING.md](../model/PRINTING.md) says which parts to wait with.
