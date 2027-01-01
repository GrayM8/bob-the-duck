# Decisions

Newest first. Parts and layouts are not final.

## 2026-12-31
- **The simulated sole pushes back at heel and toe as hard as calculated,** in the judges and in the training. Until now all its springs were alike, and tilted onto heel or toe it was only half as stiff as `squeeze_sole.py` says. Sole v2.1 itself doesn't change. A landing now counts the hard block, the toe cap and the foot's shell too, and the limit stays 90 N, however short the blow. Walk v3.2 steps softer with it than we thought, but survives 1008 of 1152 shoves, 9 too few: [before and after](../training/#how-the-walk-was-judged). It stays for now, and the next training learns on the corrected sole. Independent springs can't be right at every angle: at 4 and 8 degrees they are within 20 % of the calculated sole, at 15 degrees only half as stiff. He hardly ever loads a foot like that.

## 2026-12-30
- **Walk v3.2 instead of v2.** It falls far less and is far easier on the gears. In the same 96 simulated homes he fell twice in 6.4 hours, with walk v2 14 times, and the gears took 417 hard hits in 10 minutes instead of 4337. Over sills and rugs he fell twice in four hours on four soles, from the planned one to one four times as stiff and a worn one, with v2 25 times. The price: he survives fewer hard shoves, 3 of 100 fewer on the planned sole and 7 on a much stiffer one or a plain floor. Still, at home he meets edges all the time and a shove like that perhaps once a day. The state before it, v3.1, was not taken: it spared the gears as well, but tipped sideways over his foot at edges. [Both compared, and how it learned not to](../training/#how-the-walk-was-judged).
- **Every new walk is judged on four soles,** the planned one, twice and four times as stiff, and worn, because nobody will measure the printed one before he walks on it. And its shoves count against walk v2's on the same robot, at most 3 of 100 fewer, no longer against a fixed number: as soon as the robot weighs something else, that says nothing any more.
- **He keeps the direction he is told by himself.** Every walk turns a little on its own, differently on every floor. The motion sensor feels that, and the program asks the walk to turn back, slowly and only while he goes straight: [how](../robot/README.md#going-straight).
- **The head turns on a smaller bearing, a 6704ZZ instead of a 6804ZZ,** 20 x 27 x 4 mm. It weighs 6 g instead of 18, costs $2.00 instead of $1.50 at the same shop, and carries 720 N standing still; in the hardest fall the head puts about 450 on it. The hips keep the larger one. Titanium screws and USB cables without their jackets would save more, but cost too much money and too much sturdiness. The roof of the hood stays as thick as it is, because that is where one lifts and pats him.
- **Get-up v4 instead of v3,** approved by the owner. With every gram that came into the head, v3 failed more often. In the same 200 falls on his soft sole v3 is up after 187 and needs a second go 52 times, v4 after all 200 and 11 times. With the head as heavy as a slicer counted it v4 is up after 196. It moves the same way, and every part of the frame is loaded less while he gets up. The price: the hardest hit on the floor was 8 % higher. [Both compared](../training/#how-the-get-up-was-judged).
- **Every part is made for a bed of 256 x 256 x 256 mm,** as a Bambu Lab P1S has. No printer is chosen yet. The largest part, the head's floor, is 200 x 180 mm, and the tallest one, the back of the head, 118 mm. The carbon nylon also needs a hardened nozzle at 300 °C, and the ASA a closed printer. [How each part is printed](../hardware/model/PRINTING.md).
- **Printed parts weigh what a real slicer counts,** OrcaSlicer with [our own settings](../hardware/model/slicer). Until now the covers were guessed as 1 mm of wall with 15% infill, though their strength was calculated with 4 loops and 40%. All printed parts together stay at 1.5 kg, but the head weighs 764 g instead of 745, and the frame that much less.
- **Walk v3 is not taken, walk v2 stays.** V3 learned on springs that push back like sole v2.1 and spares the gears: 5 hard hits a minute on average instead of 384. But in simulated homes it hung for more than 2 seconds 94 times at 553 edges of 8 mm rugs (walk v2: 12 times at 485), and 258 times at door sills of 10 mm (v2: 35). Now and then it steps on the spot when told to go backward, and sideways it makes only half the speed. That weighs more in a home than the gears do. The next one, v3.1, has to keep the gears safe and get over edges as well as v2. From now on every walk has to pass all tests in one tool, `training/pick_walk.py`, before it goes in: [both walks compared](../training/#how-the-walk-was-judged).
- **Sole v2.1 instead of v2,** with thicker outer ribs. The first calculation of sole v2 was too coarse and made it look stiffer than it is. What we tested as sole v2 on December 29 was within 15 % of what v2.1 does up to 4 mm. On the real sole v2, walking squeezes the edges about 1 mm further. The simulator uses v2.1 now: [the numbers](../training/#how-the-walk-was-judged).
- **The neck takes out a lean that stays.** Every walk holds the body a little forward or back, and the head went with it. One that we tried leaned 8 degrees back, so the robot held his chin up and saw less of the floor. Now the head looks straight ahead after about 2 seconds of walking, whatever the walk does: [how](../robot/README.md#a-calm-head).
- **When he hangs at the edge of a rug or a sill while he wanders, he turns a little,** 20 degrees to the right, then to the left, before he steps back. The walks we train now spare the gears but hang there more often. In 48 simulated homes one of them turned back at 8 of 378 edges instead of 27 of 367. Walk v2 hardly hangs, so it changes nothing for it. He doesn't do it at a drop, and not while somebody drives: [how](../robot/README.md#wandering).
- **He turns in curves while he wanders,** and on the spot only where it is tight. In simulation he gets 10% further that way in the same time. It was meant to spare the gears, but with walk v2 on the soft sole it saves only 2% of the hard hits, because walking straight is almost as hard on them. That needs a softer walk. Numbers are in [`robot/`](../robot/README.md#wandering).
- **The computer is a Raspberry Pi 5 with 4 GB,** not the Radxa Zero 3W. People run depth cameras like ours on a Pi 5, and we found nobody running one on the Radxa. It costs $110 and has no hardware for encoding video, see H.264 below.
- **What gets printed from what.** For the frame, neck links and legs these are the plastics their strength was calculated with. No PLA: it goes soft at 60 °C, and the servos get that hot.

  | Plastic | Parts |
  |---|---|
  | Nylon with carbon fiber (PA612-CF15) | Trunk frame: `trunk_bottom`, `trunk_top_front`, `neck_plate`, `battery_bar`. Neck: `neck_left_plate`, `neck_right_plate`, `neck_head_link`, `nod_cheek`, `head_neck_link`, `head_yoke`, `head_servo_mount`. Hip brackets and hip blocks, all thigh and shin plates with their spacers, foot plates and foot arms |
  | ASA, never carbon nylon | `trunk_top_back`, `battery_cradle`, `wire_tray`. Carbon fiber conducts, and electronics or wires lie on them |
  | ASA | All covers of head, body, neck, thighs, shins and feet with their caps, and the parts inside the head: deck, face carrier, bearing holder, speaker clamp, antennas |
  | TPU 85A | Soles, toe caps, and the ten washers under the screws of hood and back |
  | TPU 95A | The six soft stops in hip and knee. 85A would let the knee's solid parts meet. And the soft strip at his back, where 85A would do too, but 95A keeps its shape better |

  Trunk frame and neck links get 5 walls and 100 % infill.
- **The colors of the real wires are not decided yet.** We choose them later. In the 3D model and in the wiring picture a wire may have any color that is easy to see, which says nothing about the real one. Until then we count wire by thickness and length only.
- **Few shops.** Each one ships its own parcel, which costs more than most price differences. So we buy a part where we buy others already, if it's the same part.

## 2026-12-29
- **Walk v2 and get-up v3 for the robot as it is drawn now,** with the new head, body and legs and the measured 12 V servos. He walks much calmer, steps softer, and hits the gears much less hard. The price: his top speed drops from 0.42 to 0.27 m/s, he trips over thick rugs more often, and walking takes a fifth more current. Both in simulation on that same robot, with the 3D model's weights (3.1 kg in all):

  | | Walk v1.1, get-up v1.1 | Walk v2, get-up v3 |
  |---|---|---|
  | Shoves survived, of 288 | 266 | 282 |
  | Speed when asked for 0.10, 0.25 and 0.50 m/s | 0.08, 0.22, 0.42 | 0.11, 0.26, 0.26 |
  | Body leans left and right at 0.25 m/s, end to end | 18° | 3° |
  | Hardest step at 0.25 m/s, times his weight | 4.4 | 2.6 |
  | Hits on the gears above 3 N·m, a minute: ahead at 0.25 m/s | 198 | 0 |
  | Turning on the spot at 0.8 rad/s | 282 to 366 | 132 to 216 |
  | Backward at 0.10 m/s | 396 | 438 |
  | Hottest joint at 0.25 m/s, against its long-term limit | 0.43 | 0.51 |
  | Hours of walking at 0.25 m/s on one charge | 1.7 | 1.5 |
  | Gets over a rug's edge at 0.25 m/s, of 24: 8 mm / 12 mm | 24 / 17 | 24 / 12 |
  | Gets up after a fall, of 200, with weights, servos, floor and delays varied | 200 | 200 |
  | How long that takes, middle / at worst | 2.2 / 8.2 s | 2.4 / 4.1 s |
  | Hardest push on the head while getting up | 235 N | 182 N |

  Get-up v3 keeps to all the rules that protect joints, neck and shell. V1.1 only worked without them: with them it got up in none of 120 tries.

  The full tables and what else was tried: [`training/`](../training/#how-the-walk-was-judged).
- **Sole v2 stays** (replaced by v2.1 a day later, and the numbers here are v2.1's rather than v2's, see above), tested with walk v2 and get-up v3. Against sole v1.1 it spares the gears in most directions, softens the hardest landing from 118 to 88 N, and he survives as many shoves (264 and 267 of 288, which is chance). His feet don't slip more. In simulation only: [the comparison](../training/#how-the-walk-was-judged).
- **Thick rugs are no-go zones.** He walks over rugs up to 6 mm, and over 8 mm in most tries. Thicker ones get moved or marked as places he stays out of, and the walk isn't trained for them any further. Marking places needs him to know where he is, which isn't built yet. Until then, somebody has to keep him off them. When he wanders by himself, a rug's edge counts as in the way from about 1 cm on, and that keeps him off most of them: he got onto a 12 mm rug in 3 of 17 homes, against 13 before.
- **Slower limits for driving, to spare the gears:** 0.30 m/s ahead, 0.10 backward, 0.15 sideways, 0.8 rad/s turning, and 0.25 m/s at rugs and while wandering. Walking in a curve is much easier on the gears than turning on the spot or walking backward. Nobody knows how long the gears last with that, and we don't wear out a servo to find out.
- **The simulator takes its weights from the 3D model,** and a test fails when the two differ. That came late: walk v2 was still trained for a robot 370 g lighter than the drawn one. Judged at the full weight, it survives as many shoves as at the lighter one, but gets over fewer thick rugs.
- **Changes go in through pull requests** that merge by themselves once all tests pass. Nobody has to review them. GitHub refuses pushes straight to `main`. Before that, one push in three broke a test there.
- **The whole robot gets versions with three numbers,** such as v0.1.0. 1.0.0 is the first printed one.
- **The power board is soldered at home.** Having two assembled would cost two to four times as much and still need some soldering. [Prices](../hardware/power-board-v3/prices.md)
- **A simple, cheap power board, v3,** instead of the one drawn first. That one would cost about $455 for two boards, assembled, and as much again if it needs a second round, while the rest of the robot costs about $1,120: the parts of one robot with its plastic and screws, without tools and shipping, as read on December 30, 2026. (We had thought $700. That left out most of the plastic, screws, wires and plugs, and the new head's parts.) [Board v3](../hardware/power-board-v3/) carries ready-made parts and parts with wire legs, and costs about $56, or $65 with its main switch. It gives up measuring the battery's current and cutting shorts by itself: fuses do that. The computer cuts the servos' power by going silent, and the key on the back does it in two ways. Its main fuse has 7.5 A, not 10, because with all servos stuck a 10 A one may take minutes to open. The first board is shelved, with its drawings and [price](../hardware/power-board/review/cost.md) in [`hardware/power-board/`](../hardware/power-board/).
- **Get-up v3 is approved,** from the film that shows it next to v1. The owner also picked face v4, "Calm", from the three proposals.
- **Two cables for each leg:** one for the three hip servos, one for knee and ankle, instead of one chain fed from both ends. The price: a broken cable now makes him fall, where he could have walked on before. Why it stays that way:
  - A loose end would go unnoticed, and he would walk on with half the supply. The ground at the worst servo then rises 0.29 to 0.70 V while walking and up to 1.16 V in a fall. Above 0.6 V messages can be misread. With two cables it is 0.22 and 0.40 V. (Calculated on December 30 with [`ground_rise.py`](../hardware/power-board/ground_rise.py), walk v2, the measured servo, 24 falls, worn contacts.)
  - Two 4 A fuses side by side let 8 A into a crushed cable.
  - One cable fewer has to bend at the hip and at the knee.
  - No extra ground wire for the legs. Without one the hip cable's ground rises 0.45 V at most with worn contacts, the knee's 0.30 V, and up to 0.6 V is safe. The neck has one, because it would reach 0.56 V. (Calculated with walk v2 and get-up v3, 200 tries each of being held, falling and getting up. Wire lengths and contacts are guesses.) If a hip's servos give many wrong answers, a wire gets joined to the black wire right before the third servo's plug, because the bracket closes off that servo's free socket.
- **Antenna servos Feetech SCS0009** with a $5 adapter, instead of ROBOTIS XL330: a third of the price, in stock, and they give way when someone bends an antenna. In the head the computer gets 5 V over its own wires, so nothing else can pull it down. [Why, and what to buy](../hardware/power-board/review/head-5v.md).
- **Softer servos: position gain 20 instead of the factory's 32, and no D.** Tried in simulation from 8 to 32: 20 follows the walk nearly as closely, and the joints shake 38 % less, and with walk v2 the gears take no hits above 3 N·m at 0.25 m/s, against 240 a minute with 32. The whole start-up routine is in [`robot/servo_settings.toml`](../robot/servo_settings.toml).
- **A servo model from real recordings,** which the walk and the get-up are now trained with. It moves within 0.2 to 0.4 degrees of nine real 12 V servos, the old one was 1 to 5 off. Walking takes about half the current we thought, and today's walk warms the ankles most, to half of what they can take for long. See [`training/`](../training/#the-servo).
- **Getting up stays at 60 % force.** In simulation it works as often as at 80 % and takes at most 8 A over 0.1 s instead of 12.
- **The robot lets go of its joints in a fall** and never aims its walk at their end stops, to spare the gears. In simulation with walk v2 that takes the hardest hits from 7.6 per fall to 1.5, and on springs like sole v2.1 from 4.7 to 2.2. Most of it comes from staying away from the end stops: letting go alone saves only a quarter. It survives as many shoves, 282 of 288. Not tried on real servos yet.
- **12 V servos in every joint** (Feetech STS3215-C018) instead of the 7.4 V ones. They cost the same. In simulation they walk faster and stay within what they can hold for long at 0.25 m/s, and the 7.4 V ones don't.
- **A ready-made battery pack** (three lithium cells in a row, 11.1 V, protection built in) instead of loose cells in holders. Less to wire and nothing to shake loose. The servo adapter, 5 V regulator and power switch we picked can all take the higher voltage.
- **Our own lower legs and feet,** drawn from what they have to do and not from the old parts. Nothing joined the foot to the ankle until now.
  - **The left leg mirrors the right one.** For that the left knee and ankle servos sit turned half round: the driving horn faces the other leg and the sockets face out, as on the right. The servo fits both ways, a test compares every hole, horn and socket. **Those two servos then turn the other way.** [`shared/servos.json`](../shared/servos.json) says which way each servo's horn turns when its joint's angle grows. Which way the servo itself counts still has to be measured on a real one.
  - **Frame of carbon nylon** (Polymaker Fiberon PA612-CF15), not ASA: ASA tires. The plate on the knee's driving horn takes the most. Calculated at 60 °C with careful numbers for plastic that has soaked up moisture. 1.0 is just enough, we want 1.5:

    | Plate | Weight | Reaches | Weakest in |
    |---|---|---|---|
    | Ours, carbon nylon | 15 g | **1.60** | A 10 cm drop |
    | Ours, ASA | 13 g | 0.72 | Ordinary steps, thousands an hour |
    | The same outline in 1.6 mm aluminum, without the printed cup it needs for the servo | 10 g | 1.63 | A 10 cm drop |

    So aluminum gains next to nothing here and needs one more part. It stays drawn as a fallback. The other printed parts reach 1.51 (outer shin plate), 1.80 (foot plate), 1.84 and 1.99 (foot arms). The loads themselves are only right to within x 0.65 to x 1.4.
  - **The feet sit 6 mm further forward** under the ankles (`FOOT_FORWARD` in [`frame_spec.py`](../hardware/body/design/frame_spec.py), `feet_forward` in the simulation). With 300 g more in the head, the get-up we had then worked in 40 of 40 simulated tries, against 31 of 40 with the feet where they were. Knee and ankle together may bend up to 104 degrees, or the toes press into the belly. That is `KNEE_AND_ANKLE` in `training/sim.py`.
- **The battery, charging jack and power switch stay in the body** on one printed cradle, instead of on the tail. The tail comes off without any wires on it.
- **No bigger knee servos.** The STS3250 costs several times more, and at 12 V the ankles are the hottest joint, not the knees.
- **Our own walk** replaces the borrowed one. It leaves the head free to move, so the head can look around on its own.

  Same body, in simulation:

  | | Borrowed walk, 7.4 V | Ours, 7.4 V | Ours, 12 V |
  |---|---|---|---|
  | Top speed | 0.10 m/s | 0.41 m/s | 0.50 m/s |
  | Shoves survived, of 288 | 232 | 269 | 277 |
  | Hottest servo at 0.25 m/s, against its long-term limit | 2.8x (at 0.10 m/s) | 1.7x | 0.9x |
- **A second policy for getting up after a fall**, separate from the walk. In simulation it got up from all 500 test falls on this body and walked on, 200 of them with random weights, weaker servos, delays, noisy sensors and slippery floors. It takes about 2 s, 5 s at worst. It props itself on its forehead and swings up, so the head takes about 80 N each time and up to about 180 N, mostly on the front of the hood, and has to be built for that. Now and then an eye ring touches the floor too.
- **Round screens for eyes** instead of LEDs behind plastic discs: two Waveshare ESP32-S3-Touch-AMOLED-1.32, 36.5 mm across, whose black is truly black. The head is built round them. Each has its own small processor and draws its own eye, so the robot's computer only sends short messages, over one serial wire that both eyes share. Their USB-C ports are only for loading software and sit under the black corner pads of the head, which come off as caps. A diode in each eye's 5 V wire keeps a plugged-in cable from powering the rest of the robot.
- **Joints turn less far than on the stock robot**, because our shells are in the way: the knee stops at 42 degrees backward, the ankle at 54 to 60 degrees either way and the neck at 33 degrees backward. The simulation now uses these limits, and the robot's own parts can bump into each other.
- **The geared $14 servos stay.** Brushless motors take hard landings better, but ones that are strong enough cost $106 to $182 each and weigh 3 to 6 times as much (checked December 29, 2026). Maybe for a second, bigger robot.
- **The neck steadies the head while he walks, but only a little.** The head leans the same way as the body, just a bit less. It should never tilt the other way, because that looks odd. How it works is in [`robot/`](../robot/README.md#a-calm-head).

  The new walk hardly sways: about 2° to each side at 0.25 m/s and 4° when he goes slowly. So the neck takes away only a quarter to a third of the lean. More would hardly calm the picture further, and the head would look stiff on a moving body. In simulation on the next robot (new head, feet and lower legs), with the measured 12 V servos and motion sensors that are 10 ms late and a little wrong:

  | | Still neck | Steadied |
  |---|---|---|
  | Head's lean to the sides, as a share of the body's | 100 % | 66 to 79 % |
  | Head sways left and right at 0.25 m/s, end to end | 3.9° | 2.9° |
  | The same at 0.1 m/s | 7.4° | 5.1° |
  | Leans the other way by more than 1° | never | never, not even after shoves |
  | How fast the camera's picture turns at 0.25 m/s, on average | 28°/s | 24°/s |
  | The same at 0.1 m/s | 37°/s | 27°/s |
  | Shoves survived, of 576 hard ones | 528 | 527 |
  | Crossed floors that are nearly too rough for him, of 850 | 386 | 389 |
  | Current from the battery at 0.25 m/s | 1.59 A | 1.60 A |

  So it costs next to nothing, and it doesn't change how fast he walks. It gives almost the same lean with quicker servos, a low battery or stiffer joints: 72 to 84 % at 0.25 m/s. Stronger settings depended much more on that. Looking 80° to the side it can't help, because no neck joint turns that way. Not known until there is a real robot: how loud the neck is, and the play in its gears.
- **He only lets go of everything if he would fall anyway.** Without one servo of the neck, or a hip's turn or lean, he stops and stands, and the page says which servo it is. Without the head's nod, turn or tilt he may walk on after "Carry on", with his head left as it is. Without the neck's lowest servo he may not: his neck then hangs down, and on the soft sole he fell in 6 of 15 tries when he walked on (walk v2 on sole v2.1, simulated). Without a hip's swing, a knee, an ankle, two servos or a whole plug he lets go at once. The numbers are in [`robot/power_board.toml`](../robot/power_board.toml).
- **Wires may show, but every wire needs a real path.** Never through solid parts, in any pose, and nowhere it could be pinched, stepped on or caught. Hiding them all is not a goal, and they keep their colors for now.
- **The look of our own legs is approved:** black arms carry the feet, round black caps on the ankles, and the left leg mirrors the right.
- **The new body shell is approved:** more room for the legs, a neck cover in two halves, flat thigh panels. All visible screws are steel for now; one setting in `hardware/model/screws.py` makes those in black parts black.
- **The body's covers are screwed and hooked on, and the white back comes off with one screw.** Until then they only lay on each other. No new holes in the white: the screws use the recesses that were there, and the key for the back goes through a small hole in its black catch. Three things we tried first and dropped: hooks that snap for the back, because it comes off for every change of the battery. Ribs from the back wall straight into the back cage, because a stiffer way makes the hit harder: 1,691 N became 2,262 N. And covers that lean on the battery's cradle, which is ASA and too weak for it. Now the hit goes into the front deck and the hip carrier, both carbon nylon. [How they hold](../hardware/body/README.md#how-the-bodys-covers-hold).
- **The antennas' hubs stay hard.** A cap of soft TPU that gives way at about 300 N was only calculated: it takes up to a third off the floor's push in a fall onto a hub, but nothing off the tilt joint, where the neck's turn link is weakest, and it loads the nod joint at the head up to 38% more ([`soft_hub.py`](../training/soft_hub.py)).
- **Our own hip bracket, printed solid in carbon nylon.** It holds about twice as much as the published one. Two bent aluminum sheets would be 15 g lighter and as good in ordinary steps, but a fall would bend them for good. Calculated only, so check both brackets for cracks after every 50 hours of walking. The numbers are in [`hardware/body/`](../hardware/body/README.md#how-a-hip-and-a-thigh-work).
- **The switch on the back becomes a small black key,** 11 x 7 mm with cut corners, flush with the shell, and a slit of light above it shows that he's on. Bigger metal buttons and toggles looked wrong on him. It stays in when pressed. It only gives the signal: the current runs through the switches on the power board. Pulling the battery's plug stays the sure way to cut the power, and without power he collapses.
- **The two screws at the back of the head's roof stay visible:** silver, in plain round holes, no plugs over them.
- **The new head gets the "Calm" face,** picked from three: all off-white, close to the first head, with the sensors in a tidy grid between the eyes. The eye screens stay blank in pictures until their style is designed. It is 5 mm longer than the first head (227 x 196 x 70 mm) and about 200 g heavier, at about 710 g. A thinner speaker, 2 watts instead of 5, keeps it that short. The echo cancelling was tuned for the bigger speaker, so both get tested on real parts. Its look is approved as of December 29, 2026: a lower window for the depth camera, and the eyes 3 mm further forward. Changes to the head from here on have to be invisible.
- **A bigger depth sensor:** the RealSense D421, $85.94 at DigiKey on December 29, 2026, instead of the VL53L8CX. The small one sees 64 spots, the D421 thousands of points, enough to make out the legs of a table. It costs about 54 g with its heat plate, needs USB, and has no color, so the camera for driving stays a separate part. No VL53L8CX beside it: in simulation he bumped into things about as often with it as without. The D421 looks 15 degrees down from behind the flat face, so he sees the floor from about 0.5 m ahead, and he nods a little further while wandering. The driving camera stays level.
  - The numbers for leaving out the VL53L8CX: in 480 simulated minutes each, 120 of them with the new walk, 15 bumps with the D421 alone and 24 with both, and 54 and 70 into glass doors. Both differences are within chance, so it doesn't help.
  - The D421 also keeps him from walking off things: he only walks where it has seen floor (`robot/edges.py`). In simulation with walk v2 he fell off tables, beds, steps and stairs in 2 of 240 tries, both after a shove, against 158 falls without it. Being shoved over an edge is a different matter, nothing here stops that.
- **Driving from a web page the robot serves itself**, see [`robot/`](../robot/). Python on the robot, TypeScript for the page, a WebSocket for commands and state, WebRTC for video, Tailscale from outside the home, no ROS 2. The page doesn't need the server, so it lives in `robot/`.
- **All safety is on the robot, not in the page.** It stops walking after 0.3 s without commands. That answers what it does when the link drops.
- **Video is H.264, encoded once for everybody watching,** so that a second screen costs the robot nothing. The Radxa would have had hardware for it. The Raspberry Pi 5 has none, so its processor does it. [Raspberry Pi says](<https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-010033-WP-1-H.264%20encoding%20performance%20on%20Raspberry%20Pi%205_series%20computers.pdf>) that it keeps up with 1080p at 30 pictures a second. How much time that leaves for everything else gets measured on the real one.

## 2026-12-28
- **Our own body:** closed armor in off-white and black. See [`hardware/body/`](../hardware/body/).
- **Keep six frame parts from two community mods for now**, credited in [IMPORTS.md](../IMPORTS.md). Maybe replace them with our own later. Adding screw mounts would be a good time.
- **One repo for the whole project.** No fork of Open Duck Mini or microduck. Parts of other projects are imported as they are needed.
- **Split by where code runs:** `robot/` and `server/`, with everything they must agree on in `shared/`.
- **Public from the start**, under the name `open-wigeon`. Renamed `bob-the-duck` on 2026-12-29.
- **Simulation first.** Model the robot, mock the sensors and prove the [goals](goals.md) in simulation before ordering or printing parts.
- **MIT for our own work.** Imported files keep their original license. See [IMPORTS.md](../IMPORTS.md).

## 2026-12-07
- **Robot:** Open Duck Mini v2 as the starting point for the body.
- **Stereo microphones**, no projector.
- **Depth sensor** (VL53L8CX) in the head instead of a spinning lidar.
- **More compute** than the stock Pi Zero 2W. The pick back then: Radxa Zero 3W, 4 GB. Since December 30 it's a Raspberry Pi 5.

## Open questions
- How does the robot stay awake while charging, and later use a walk-on charging mat? The charger only knows the pack is full when nothing else draws power, so the robot's computer would have to watch the battery and switch the charger off.
- How does he notice black furniture as high as his head? The depth camera hardly sees it: while wandering in simulation, he walked into black bed frames 6 times in 6 hours. Two things could help: the color camera, which sees dark shapes against a lighter wall, or noticing the touch at once, which takes more than a second now. How badly the real depth camera sees black things has to be measured first. Nobody is working on it yet.
- What do the robot and server say to each other? The page that drives it has its [messages](../shared/messages.json), the server doesn't yet.
