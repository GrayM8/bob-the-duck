# What the frame parts have to do

Six parts of the frame still come from community mods: `trunk_bottom`, `trunk_top_front`, `trunk_top_back`, `left_shin_plate`, `right_shin_plate` and `bearing_mount`. We are replacing them with our own. This page says what the new ones must do. It never says what they should look like. **Don't open, trace or measure the old parts: everything you need is here.**

The lower legs, the feet and the head's bearing holder are drawn: see [`../frame/`](../frame/) and [the README](../README.md#our-own-frame-parts). There the left leg is the right one's mirror image, which it isn't in the published robot, and the feet have a frame of their own.

| File | What it holds |
|---|---|
| [`frame_spec.py`](frame_spec.py) | Every number on this page as data: screws, axes, faces, bearings, room to keep empty, loads. Plain Python, so any script can import it |
| [`check_frame.py`](check_frame.py) | Checks a STEP file against all of it: `uv run check_frame.py left_shin_plate=mine.step` |
| [`test_check_frame.py`](test_check_frame.py) | Plain blocks that pass, and the same blocks broken in over 30 ways that must fail |

Run `uv run design.py --no-pictures --no-check` once first. Millimeters. x forward, y to the robot's left, z up, straight-legged. "Drawn" sizes are what you put in CAD; a printed hole comes out smaller.

**How sure:** A = the maker's drawing or file, and a second source agrees. B = one good source, or two that differ a little. C = estimated, measure it first.

## Rules for all of them
- One closed solid. Walls 1.6 or more. Printable without supports is the goal; `--supports` allows them.
- Same few screws everywhere: **M3 socket head** into metal, **PA2 x 6** (comes with the servo) into servo cases, and **PA2 x 8** in the fourteen places where they pull or push hardest, **M2.5** into plain plastic for boards.
- No screw may be trapped behind something fitted earlier.
- 0.5 or more to anything that moves, at every joint angle in `LIMITS` in `training/sim.py`.
- Round the inside corners at the root of every arm and wall. Lay parts so the main load doesn't pull the layers apart.

| Drawn size | Least | Aim | Most | Why |
|---|---|---|---|---|
| M3 clearance hole | 3.3 | **3.4** | 3.8 | ISO 273 says 3.2 to 3.6, prints lose 0.1 to 0.35 |
| M3 head pocket | 6.1 | **6.5** | | Head up to 5.6 wide, 3.1 tall |
| M3 insert hole (ruthex RX-M3x5.7) | 4.0 | **4.2** | 4.3 | Maker says 4.0 true size. 6.7 deep or more, 1.6 of wall, no chamfer |
| PA2 clearance hole | 2.3 | **2.5** | 2.8 | |
| PA2 head pocket | 4.4 | **4.8** | | Head about 3.0 to 3.7 (C) |
| M2.5 pilot hole | 2.0 | **2.15** | 2.3 | 5 deep |
| Bearing bore, hips. In the head 5 less | 32.0 | **32.15** | 32.3 | The test print decides |
| Room beside a servo case | 0.15 | **0.2** | | Each side and the end |
| Between a servo's two mounting faces | 32.0 | **32.2** | 32.5 | The screws pull it closed |

## Every connection
"Grip" is the plastic between the screw's head and the face where the parts meet. All places are exact to 0.01 in the published model. The lower legs mirror each other: on both, the outer plates and arms are on the free horns and the inner ones on the splined driving horns, and the servos' sockets face out. The rows give the right leg; the left one has +y and the same x and z.

| Id | Part | Holes: center on the meeting face | Head to tip | Screw | Grip | Goes into |
|---|---|---|---|---|---|---|
| J1.1-2 | trunk_bottom to trunk_top_front | x 13, y ±17.5, z 44.79 | +z | M3 x 16 | 8.7 | Insert in trunk_top_front |
| J1.3-4 | trunk_bottom, through trunk_top_front's floor (4.1), to trunk_top_back | x -49, y ±13, z 44.79 | +z | M3 x 16 | 5.6 + 4.1 | Insert in trunk_top_back's feet. These two hold all three parts together |
| J2.1-2 | trunk_top_back to trunk_top_front | x -59.11, y ±12.5, z 76.5 | +x | M3 x 10 | 3 to 3.3: longer heads reach under the power board | Insert in trunk_top_front |
| J3.1-2 | trunk_top_front's floor to trunk_top_back | x -43, y ±5, z 44.79 | +z | M3 x 10 | 4.1 | Insert in trunk_top_back. The heads hang into the hollow column of trunk_bottom. The battery hangs far below J2, so its pull in a fall is doubled at the feet: J1.3-4 and these two share it |
| J4.1-4 | trunk_top_front's walls to trunk_top_back | x -53.5, y ±19.55, z 60 and 68.5 | toward the middle | M3 x 8 countersunk | 2.8, the head in it | Insert in trunk_top_back's feet. From inside the bays, before the hip servos go in, and level with the wall: the servo lies against it. When he falls on his side and tail at once, the battery twists the back part, and the pull at J1.3-4 was too much |
| YL/YR-front-a, b | trunk_top_front | x -27.3, y ±(24.75, 45.25), z 48.99 | +z | PA2 x 6 | 2.2 to 2.35 | Yaw servo, drive side |
| YL/YR-front-c, d | trunk_top_front | x -48.0, same y, z 48.99 | +z | PA2 x 6 | 2.2 to 3.0 | Yaw servo, drive side |
| YL/YR-back-c, d | trunk_top_front | x -51.75, same y, z 80.99 | -z | PA2 x 8 | 3.5 to 5.0, the heads on top of the roof | Yaw servo, rear side. In a fall the servo gets twisted, and these two push hard |
| N-front-c, d | trunk_top_front | x 11.25 and -9.25, y 16.1, z 61.0 | -y | PA2 x 8 | 4.2 to 5.0, but the heads may not stand out past y 22.6: the hip servo slides in there | Neck servo, drive side |
| N-back-c, d | trunk_top_front | x 11.25 and -9.25, y -15.9, z 57.25 | +y | PA2 x 8 | 4.0 to 5.0, and the same | Neck servo, rear side |
| C1-4 | trunk_top_back | x -73 and -101, y ±29.5, z 47.77 | -z | M3 x 16 | 7 to 11 | Inserts in the battery cradle |
| P1-4 | trunk_top_back | x -69 and -102, y ±21.5, z 79.5 | -z | M3 x 10 | the board, 1.6 | Inserts in trunk_top_back. For the power board, or a plate with ready-made modules |
| sensor | trunk_top_back | x -76.94 and -97.26, y ±10.16, z 44.79 | +z | M2.5 x 6 | | Pilot holes in our part, or slots with nuts |
| KR1-4 | right_shin_plate | 14 circle round x -35.06, z -78.72: ±7 in x, ±7 in z. y -109.35 | +y | M3 x 6, 0.5 washer | 3.3 to 4.0 with the washer, heads below the face: the ankle's cable passes over them | Knee servo's free horn |
| KRi1-4 | right_shin_inner_plate | Same circle, y -72.15 | -y | M3 x 8, 0.5 washer | 4.5 to 6.0 with the washer | Knee servo's drive horn |
| SR1-2, SRi1-2 | both plates | x -27.06 and -43.06, z -99.05 | into the spacer | M3 x 10 | 3 to 5.5 | Inserts in right_shin_spacer, 37.2 long |
| ARc, d | right_shin_plate | x -24.81 and -45.31, y -107.3, z -124.62 | +y | PA2 x 6 | 2.2 to 3.0 | Ankle servo, rear side |
| ARic, d | right_shin_inner_plate | x -24.81 and -45.31, y -75.3, z -128.37 | -y | PA2 x 6 | 2.2 to 3.0 | Ankle servo, drive side |
| FR1-4, FRi1-4 | right_foot_outer_arm, right_foot_inner_arm | 14 circle round x -35.06, z -157.37, y -109.35 and -72.15 | toward the servo | M3 x 8, 0.5 washer | As at the knee | Ankle servo's horns |
| PR1-3, PRi1-3 | both arms | x -52.56 and -17.56 at z -183.4, x -35.06 at z -178.6, y -107.4 and -75.2 | into the plate | M3 x 12 | 4 to 7 | Inserts in right_foot_plate |
| B1-2 | the posts of the new head's back | x -45.3, y ±23.5, z 214.6 | -z | M3 x 12 | | Inserts in bearing_mount, holes 8 or more deep |

| Bearing | Part | Shoulder, center | Comes out | Seat |
|---|---|---|---|---|
| Hip, left and right, 6804ZZ | trunk_bottom | x -19, y ±35, z -20.38 (-0.15, +0.05) | +z | Bore 5 deep or more, opening behind it 25 to 30 so only the outer ring is held, wall 2 |
| Head roll, 6704ZZ | bearing_mount | x -45.0 to -43.2, y 0.1, z 193.85 | +x | Bore 3.3 deep or more, opening behind it 24 to 25.6, wall 2 |

**Whole holes only:** the ring under every screw head has to be closed all the way round, 1.6 thick or more. On top of the yaw servos the raised rear cover slides through where holes a and b would be, so those two screws are left out: solved with six and with eight screws, the leg moves the same.

**How deep into a servo:** every screw reaches 3 to 3.8 mm into its case. Nearly all are the PA2 x 6 from its box. Four each at the neck servo and the nod servo, and two each at the head's turn servo and both hip turn servos are PA2 x 8, and there the plastic under the head is 2 mm thicker. A PA2 x 8 anywhere else would reach the gears.

J1, J2, J3, J4 and C join our own parts, so they can move if both sides agree: give the checker `--moved`. So can the motion sensor and B.

## Part by part
The three trunk parts are drawn: [`../frame/`](../frame/README.md). What they have to do:

**trunk_bottom** carries the two hip bearings under the trunk. The bearings only take sideways push: 75 N walking, about 163 N in a fall, 60 below the J1 joint. So it is a stiff lever: 4.5 N m at J1 walking, about 10 in a fall. Nearly all the give in the hips comes from here.
- The hip bracket swings very close to the bearing seat. `HIP_SWING` lists the free radius by height. Behind the bearing it is only 17.8 at the rim, less 0.5, so the wall is thinnest there and its rim is lower. In front there is 19.1, outboard 21, toward the middle nothing.
- J1's screws go in from below, before the legs are swung back. It must come off on its own, without touching the servos.
- The bearings go in by thumb, with no squeeze, so there is nothing that could creep loose. Under them is a shoulder, and the leg's own lower hip block sits right above them: once the leg is on they can't leave. To take one out, push it up from below with a finger. If one ever gets loose, one turn of thin polyimide tape round it helps.
- When he falls backward, two ribs of the rear belly push on the foot's rear face: x -43, y ±5 to ±12.5, z -26 to -14, up to about 900 N forward. Beside it and in front of the tube is an insert for each belly's screw, from below.

**trunk_top_front** holds the two hip-yaw servos and the neck servo, and everything else in the trunk hangs on it. The yaw servos push up on the **roof** of their bays (114 N walking, about 237 N falling). The neck pulls 2.9 N m, about 8.8 in a fall.
- Yaw servo bays: floor z 48.99, roof z 80.99, case x -54.11 to -8.89 and 12.36 either side of y ±35. The servo comes in from the front with its driven horn on, so the floor needs a slot 21 wide open to the front. The free horn goes on after.
- Two plates on the servo stand proud and slide through on the way in: label (14 wide, down to z 47.89) and rear cover (18.5 wide, up to z 82.89). The cover and the end of the shaft slide in **under** the roof, in channels. The roof stays closed to the front.
- The hip part below has a cone round the horn: 21.6 wide at z 44.79, 20.6 at 45.5. Open the floor to 22.6 at the bottom.
- The heads of the front screws (x -27.3) pass 0.5 from that cone, so they must sit at z 46.64 or higher.
- Neck servo: case x -11.36 to 13.36, y ±16, bottom at z 54.89. It comes in from above, and `neck_plate` closes the pocket in front. Label and rear cover are proud here too. All four of its lower screws are used. The two at the back can only be reached before the hip servos are in. With the front two alone the pocket held only half as much: 0.4 of a hard fall instead of 0.9, in ASA.
- Plugs: yaw servos on top, x -36 to -30, y ±(25 to 45). Neck servo on the robot's right side, z 73 to 78.6. Keep both open so a plug (9.9 x 5 x 9) goes in by hand.
- When he lands on his back, the middle cover pushes on the roof's rear edge (x -59.1, y ±38 to ±44.6, z 81.6 to 85.6). It also hooks into the bays' side openings, under the roof's corners (x -54 to -49.5 and -16.5 to -12, y ±47.6 to ±49.8). Leave these places as they are.

**trunk_top_back** carries the battery cradle (four screws), the power board (four posts) and the motion sensor.
- The power board touches only its four posts, up to 7.5 wide. Between them stay 3 below it: the leg sockets' solder joints are on the same line. Two battery wires go straight down at (-102, 1.2) and (-102, -4.8).
- **ASA only, no carbon fiber:** it conducts. A closed plate below the board keeps loose screws away from it.
- The motion sensor hangs under the shelf. It must not rattle or bend: a loose mount gives the robot a wrong idea of down. Its cable goes up through the shelf.
- Top of the shelf to z 47.77 is the C grip.
- When he lands on his tail, its two ribs push on the rear ends of the beams: x -109.5, y ±17.7 to ±25, z 67 to 76.4. Both ends are solid for that, and a bar ties them together, because the tail also pushes them sideways. The right one holds the insert for the tail's screw.
- **Nothing from outside may push on the battery cradle.** It carries the battery and nothing else, so belly and tail stay at least 3 mm away from it.

**The shin plates** tie the knee horns, the spacer and the ankle servo together on both sides of the lower leg.
- The inner plate takes the knee's whole twist, the outer one steadies and carries the ankle's cable.
- Horn and spacer touch one plane. The ankle servo sits 3.15 further in on the inside, 2.05 on the outside.
- The knee servo's two plugs swing past the outer plate, from 83 degrees behind straight up to 131 in front of it. There it must stay within 11.1 of the axis. Between it and the thigh cover are 7 mm of room, out to 22 from the axis.
- Beside the knee the plates may reach 26 back, but only up to 95 degrees behind straight down, and 18 forward between 45 and 95 degrees. The outer one is pinched at z -102 by the thigh cover's rear wall.
- Clear 7 wide, 2.6 deep for the end of the knee's center screw inside, and 8.2 wide, 3 deep for the rear shaft and its screw outside.

**The foot's plate and arms** hold the ankle servo's two horns like a fork.
- Outside, the ankle's plugs swing past from 100 degrees behind straight up to 106 in front of it: stay within 11.1 of the axis there.
- `FOOT_FORWARD` in `frame_spec.py` is how far the whole foot sits forward of the published one: 6 mm. The arms stay with the servo.

**Horn height** is the one size nobody has measured. The free horn slides 0.9 on its shaft, so parts that are 37.2 apart fit horns that stand 36.3 to 37.2 apart when pushed in. The sources below give 36.3 to 37.25, so only the two largest sizes together would be 0.05 too tight, which the plates give. If yours don't fit, print the spacer in another length, or put `horn_shim` under the free horn's plate and arm.

**bearing_mount** holds the back of the head on its roll bearing. In a fall it takes about 380 N, 450 in the worst one ([LOADS.md](../../model/LOADS.md), newer than the table below). That is the head's highest load. Two long screws come down through the back of the head into its inserts. The speaker is 2.5 behind it and the head's link 1 in front.

## Loads
Largest single moment in our simulation (`LOADS`). The simulated floor is hard, so the fall numbers are rough: design for twice the walking number and at least the fall number.

| Where | Walking and shoves | Falls and getting up |
|---|---|---|
| Hip, up into the yaw bay's roof | 114 N, 4.5 N m | 237 N |
| Hip bearing, sideways | 75 N | 163 N |
| Neck | 45 N, 2.9 N m | 171 N, 8.8 N m |
| Knee | 137 N, 7.1 N m twist, 3.2 N m sideways | 147 N, 7.8 N m |
| Ankle | 144 N, 4.8 N m | |
| Head bearing | 11 N | 219 N |

## Bought parts
| Part | Size | Sure |
|---|---|---|
| STS3215 case | 45.23 x 24.73 x 32 over the mounting faces, 35 over the plates. Shaft 10.11 from the near end | A |
| Its 8 case holes | 1.6 wide, for PA2 self-tappers. 20.5 apart across. From the shaft: 8.3 and 29.0 on the drive side, 8.3 and **32.75** on the rear | A |
| Depth of those holes | 4.1 on the drive side with the gears 1.0 behind, 5.0 on the rear | B |
| Drive horn | 19.95 wide, 4 x M3 on a 14 circle, 2.5 of thread | A |
| Free horn | 19.95 wide, 4 x M3 on a 14 circle, 2.1 of thread, about 1.1 from the case behind it | A |
| Horn faces from the middle of the case | Drive 19.05 ± 0.25, free 17.8 ± 0.25 | C |
| Supplied screws | 8 PA2 x 6, 9 M3 x 6 with a pan head about 6 wide, 1 PA3 x 5 with a washer head about 7 wide | B |
| 7.4 V and 12 V versions | Same case drawing | B |
| 6804ZZ | 20 x 32 x 7, corner 0.3 | A |
| 6704ZZ | 20 x 27 x 4, corner 0.2. Takes 720 N standing still | A |
| Insert | 5.7 long, 4.6 wide, hole 4.0, wall 1.6 | A |
| SparkFun LSM6DSV16X | 25.4 x 25.4, holes 20.32 x 20.32, about 3.3 wide (C) | A |

**Never use a longer screw than the table says.** Waveshare warns that a screw pressing on the servo's insides burns it out. An M3 x 6 through less than 3.3 of plastic into the free horn can reach the case.

Where sources disagree:
- **Horn height:** four sources, 18.7 to 19.2 and 17.6 to 18.05. We use the published robot model because the stock parts fit it. Measure.
- **Case hole depth:** simple CAD files show 1.5 to 3. We trust the maker's case mesh and drawing (4.1 and 5.0).
- **Accessories:** Feetech's datasheet says none; its own photo and Waveshare's list show horns and screws. We trust the photo.
- **Insert hole:** ruthex says 4.0. CNC Kitchen found prints come out 0.25 small and draws 4.2.
- **Shin planes:** the model puts horn and spacer 0.2 apart. They are one plane on the real leg.

## Printing (P1S or H2S, 0.4 nozzle)
- Holes come out 0.1 to 0.35 small, small ones worst. Owners report the H2D at 0.35 smaller than the P1S; nobody has reported the H2S. Test on the printer you will use.
- Holes on their side: add a 45 degree roof (the checker allows it). Overhangs up to 45 degrees. Bridges under 5 are clean, up to 20 pass.
- Heads need a flat seat. Bridge it with one 0.2 layer to drill through, not a ring in the air.
- First layer spreads 0.1 to 0.2: chamfer the bottom edge 0.4, and never put a bearing bore there without it.
- Plastic: carbon fiber nylon (PA612-CF) for trunk_bottom, trunk_top_front, neck_plate and the shin plates, ASA for the rest. 5 walls and 100 % infill: that is how the strength was worked out. No liquid threadlocker on plastic: only a coat of Vibra-Tite VC-3 that has dried on the screw.
- STEP, not STL, into the slicer, so round holes stay round.

**Before the big parts:** print the [small fit test](../../model/FIT_TEST.md) in both hard plastics, and measure one servo with both horns on.

## Building order
1. Inserts and bearings in. Back part onto front part (J2, J3, J4).
2. Neck servo in from above, two screws from each side through the empty hip bays, then neck_plate with six.
3. Yaw servos in from the front with their driven horn on, five screws each, plugs in. The sixth hole, at the front and toward the middle, stays empty: the plastic beside it would be too thin.
4. Hip parts onto the yaw horns from below.
5. trunk_bottom up from below, hip shafts into the bearings, four J1 screws.
6. Sensor, then the cradle with its four long screws, then the power board. Shells last.

The lower legs and the head are built on their own and joined after.

## What the old parts get wrong
So the new ones don't repeat it.
- **trunk_bottom:** the hip bracket hits its bearing rim when hip roll and yaw are both near their limits. Only two screws 14 apart and a hook hold it. Insert holes are 5.8 deep. Cable holes leave walls of 0.5 to 1.
- **trunk_top_front:** neck screws only reach 2.3 to 2.5 into the servo. Neck screws and two of the back part's screws are trapped behind the yaw servos. Four yaw screws can't be reached once the hips are on. No room at the end of the servo or over its rear cover. Solid middle, 122 cm3.
- **trunk_top_back:** two screws from inside the bays. J2's heads touch the servo board's edge. Sensor holes fit #4646 only. Thin rims round the board's posts.
- **Shin plates:** a cable ring that nothing uses hits the thigh and foot shells. Right plate is 1.05 thick behind the cable. Left screw seats sit at three depths. Real left/right differences: which horn, and how far in the ankle servo sits. The rest is accident.
- **bearing_mount:** fastened to nothing.
- Two of them don't look closed in some programs. The solids are fine: hairline triangles in the mesh get dropped. Nothing to copy.
- **Stock parts too:** the ones that sit on a free horn, such as the left leg's inner shin sheet, are only about 3 thick there. An M3 x 6 then sticks out 0.8 to 1.05 behind the horn, and the servo's case is 1.0 to 1.2 away. Add a 0.5 washer under each head.

## Worth trying
- **Keep the three-way trunk split.** Joining front and back saves four screws, but on plain blocks it needs supports under about 860 mm2.
- **Hollow trunk_top_front's middle** into ribs: the biggest weight saving here, and a place for the wires.
- **Four J1 screws** (as in the table), 56 apart front to back, instead of two and a hook 37 apart. It also frees every trapped screw.

## Sources
[Feetech STS3215-C018](https://www.feetechrc.com/525603.html) ([drawing](https://akizukidenshi.com/goodsaffix/STS3215-C018.pdf), [older 7.4 V sheet](https://core-electronics.com.au/attachments/uploads/sts3215-smart-servo-datasheet-translated.pdf)) · Waveshare [servo model](https://files.waveshare.com/upload/5/59/ST3215-3D.zip), [servo questions](https://docs.waveshare.com/ST3215_Servo/FAQ), [board](https://docs.waveshare.com/Bus_Servo_Adapter_A) · [NSK 6804ZZ](https://www.nsk.com/engineering/6804zzp6-apn.html) · [ruthex sheet](https://www.igo3d.com/mediafiles/Sonstiges/Ruthex/ruthex_Datenblatt_RX-Serie.pdf) · CNC Kitchen on [insert holes](https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong) and [setting them](https://www.cnckitchen.com/blog/tips-and-tricks-for-heat-set-inserts) · [Adafruit #2472](https://www.adafruit.com/product/2472) · Bambu [hole size, H2D against P1S](https://forum.bambulab.com/t/undersized-holes-on-h2d-compared-to-p1s/206484), [round hole correction](https://wiki.bambulab.com/en/software/bambu-studio/manual/auto-circle-contour-compensation), [shrinkage](https://wiki.bambulab.com/en/knowledge-sharing/3d-prints-shrinkage) · [bearing fits](https://meshra.ai/blog/3d-printed-bearing-mount-that-fits) · [Open Duck Mini](https://github.com/apirrone/Open_Duck_Mini) guides and issues 3, 17 and 33 · [SO-101 build guide](https://huggingface.co/docs/lerobot/en/so101)
