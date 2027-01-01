# Printing every part

How each part goes onto the printer. `uv run printing.py` writes this page from the drawings, so change `printing.py` and not this file. `uv run printing.py --files` writes a STEP file for each part into `_out/print`, **turned the right way up already**, one folder for each filament, and one with our slicer settings. Slicers open STEP directly, and round holes stay round that way.

It is worked out for a bed of 256 x 256 mm, like that of a Bambu Lab P1S, a nozzle of 0.4 mm and layers of 0.2 mm. Every part fits, brim included.

**The ways up are the ones the strength was calculated for.** Layers come apart more easily than they tear, so a frame part that lies another way can break in a fall. A test compares them.

**Time and grams are from a real slicer,** OrcaSlicer, set up for a Bambu Lab P1S. `uv run slicing.py` runs it over every part, and looks at each layer for walls that it leaves out and pieces that start in the air. Each plate takes another 6 minutes to heat up. Several parts on one plate save that.

**Our settings are in [`slicer/`](slicer),** one file for solid parts, one for covers and one for each plastic. OrcaSlicer takes them with File, Import, Import Configs. Turn supports and the brim on where the table has them. It will ask to open the printer's door for ASA, because the bed is as warm as ASA softens: leave it closed, or the part warps.

**Don't print these yet:** front deck, head yoke, nod cheek, nod and turn link, turn and tilt link and hip bracket. Front deck and hip bracket are a little too weak and get stronger. The two neck links have little to spare and are being judged once more: [our parts, weakest first](LOADS.md#our-parts-weakest-first).

| Filament | Parts | Grams, with supports and brims | Hours | How |
|---|---|---|---|---|
| Carbon nylon | 35 | 637 g | 34 | PA612-CF15. Hardened nozzle, 300 °C, bed 50 °C, dried for 10 hours at 100 °C and printed from a dry box. Afterward 16 hours at 100 °C in an oven |
| ASA, black | 31 | 484 g | 24 | 260 °C, bed 100 °C, closed and warm printer. Fan off, but at 30% where something hangs over |
| ASA, white | 11 | 484 g | 23 | 260 °C, bed 100 °C, closed and warm printer. Fan off, but at 30% where something hangs over |
| TPU 85A, black | 14 | 24 g | 3 | Slow, dry and with the printer's door open. The slicer has to vary the width of its lines: some walls are one line wide |
| TPU 95A, black | 7 | 15 g | 1 | Slow, dry and with the door open |
| Clear PETG | 1 | 0.1 g | 1 | A crumb of it. Any clear PETG will do |

**Walls:** parts marked solid get 5 loops and 100% infill, because their strength was calculated that way. Covers get 4 loops, 40% infill and 6 solid layers at the top and bottom.

**Closed screw holes:** where a screw's head sits in a pocket that faces the bed, the first layer over the pocket would have to be laid as rings in the air, and the head would get a rough seat. So the print files close these holes with a skin of one layer, 0.2 mm, and the lines go straight across. The table says how many a part has. Push each one open from the side of the head before you screw anything in. No hole for an insert, a bearing, a shaft or a wire is ever closed.

**First print the two small fit tests,** one in each hard plastic: [FIT_TEST.md](FIT_TEST.md). Together 9 g and half an hour. Then the turn and tilt link, because it is the only part that stands tilted and nobody has tried it yet. More on the order and on fitting the bearings is in the [frame's README](../body/frame/README.md#printing).

## Head

| Part | How many in all | Filament | Walls | Stands on | Supports | Size on the bed, mm | Time each | Grams each | Watch out for |
|---|---|---|---|---|---|---|---|---|---|
| Head hood | 1 | ASA, white | cover | Its roof, upside down | Small ones at the two slanted ledges inside, low on the sides, 7.3 g | 196 x 117, 57 tall | 4.5 h | 89 g | 4 of its screw holes are closed by a thin skin: push a 2 mm hex key through |
| Face | 1 | ASA, white | cover | Its back |  | 180 x 51, 5 tall | 40 min | 14 g |  |
| Camera cone | 1 | ASA, black | cover | Its back |  | 21 x 21, 6 tall | 5 min | 0.9 g |  |
| Face carrier | 1 | ASA, black | solid | Its front | Low, under the slanted box round the depth camera's lenses, 1.0 g | 172 x 51, 10 tall | 55 min | 15 g |  |
| Back of the head | 1 | ASA, white | cover | Its lip | Inside, under the slanted frame of the speaker, 7.5 g | 163 x 55, 118 tall | 4 h | 75 g | Use a brim |
| Speaker clamp | 1 | ASA, black | solid | Its back |  | 73 x 19, 2 tall | 5 min | 2.6 g |  |
| Head floor | 1 | ASA, black | cover | Its floor | Low, under the slanted rim all round, and under the holder that stands on the right, 9.1 g | 200 x 180, 44 tall | 4 h | 74 g | 4 of its screw holes are closed by a thin skin: push a 2 mm hex key through |
| Head deck | 1 | ASA, black | solid | Its underside | 1 to 3 mm high, under the frame in the middle, 0.8 g | 77 x 106, 12 tall | 1 h | 20 g |  |
| Head bearing holder | 1 | ASA, black | solid | Its back, the bearing's hole up |  | 57 x 37, 9 tall | 20 min | 6.5 g |  |
| Head servo holder | 1 | Carbon nylon | solid | Its lower edge, as it stands in the robot | Under the roof and the four pockets for the screws, 3.8 g | 40 x 64, 25 tall | 1 h | 14 g | 4 of its screw holes are closed by a thin skin: push a 2 mm hex key through. Its roof is a bridge of 25 mm. If it sags more than 0.3 mm, scrape it: the servo has to go in all the way |
| Soft washer | 10 | TPU 85A, black | solid | Its flat side |  | 9 x 9, 2 tall | 5 min | 0.1 g |  |
| Corner cap | 2 | ASA, black | cover | Its underside |  | 103 x 27, 2 tall | 10 min | 3.7 g |  |
| Antenna hub | 2 | ASA, black | cover | Its flat side | Low, under the rim, 0.4 g | 22 x 35, 14 tall | 20 min | 4.1 g |  |
| Antenna | 2 | ASA, black | cover | Its flat side | 1 mm high, all along the thin rod, 0.2 g | 33 x 111, 5 tall | 5 min | 1.1 g | Use a brim |

## Neck

| Part | How many in all | Filament | Walls | Stands on | Supports | Size on the bed, mm | Time each | Grams each | Watch out for |
|---|---|---|---|---|---|---|---|---|---|
| Left half of the neck cover | 1 | ASA, black | cover | Its outer face |  | 71 x 79, 32 tall | 35 min | 11 g | One of its screw holes is closed by a thin skin: push a 2 mm hex key through |
| Right half of the neck cover | 1 | ASA, black | cover | Its outer face |  | 71 x 79, 28 tall | 35 min | 11 g | One of its screw holes is closed by a thin skin: push a 2 mm hex key through |
| Left neck plate | 1 | Carbon nylon | solid | Its outer face |  | 32 x 60, 11 tall | 35 min | 12 g | 2 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Right neck plate | 1 | Carbon nylon | solid | Its outer face |  | 32 x 60, 9 tall | 25 min | 7.8 g | 6 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Head yoke | 1 | Carbon nylon | solid | Its flat top |  | 82 x 88, 19 tall | 1 h | 18 g | **Don't print it yet** |
| Wire tray | 1 | ASA, black | solid | Its floor | In the wide window, or the strip above it sags, 1.3 g | 87 x 99, 29 tall | 35 min | 8.5 g |  |
| Nod cheek | 1 | Carbon nylon | solid | Its outer face |  | 53 x 28, 5 tall | 15 min | 4.0 g | 7 of its screw holes are closed by a thin skin: push a 2 mm hex key through. **Don't print it yet** |
| Nod and turn link | 1 | Carbon nylon | solid | Its left cheek, on its side | Under the post and both arms, which hang beside the cheek, 3.3 g | 56 x 83, 41 tall | 2.5 h | 37 g | 4 of its screw holes are closed by a thin skin: push a 2 mm hex key through. **Don't print it yet** |
| Turn and tilt link | 1 | Carbon nylon | solid | A foot of its own, tilted by 45 degrees |  | 34 x 59, 55 tall | 1 h | 17 g | **Leave it as it lies in its file,** without supports or a brim: flat on its round face it would be too weak. Afterward cut the two little walls off at their teeth with side cutters, then the thin sheet round the edge it stood on. **Don't print it yet** |

## Body

| Part | How many in all | Filament | Walls | Stands on | Supports | Size on the bed, mm | Time each | Grams each | Watch out for |
|---|---|---|---|---|---|---|---|---|---|
| Tail cover | 1 | ASA, white | cover | Its slanted top, upside down | In the recess for the black catch, under its lower edge, and inside under the thicker wall beside the button and the two ribs, 8.6 g | 120 x 113, 99 tall | 4.5 h | 83 g |  |
| Tail catch | 1 | ASA, black | cover | Its outer face |  | 47 x 15, 3 tall | 5 min | 1.6 g |  |
| Chest | 1 | ASA, white | cover | Its top, upside down |  | 56 x 120, 103 tall | 2 h | 52 g | Use a brim |
| Neck collar | 1 | ASA, black | cover | Its top |  | 99 x 75, 12 tall | 25 min | 9.8 g |  |
| Middle of the body | 1 | ASA, black | cover | Its top, upside down | Low, under the slanted rear of the roof and the two blocks beside it, and under the edges of the two raised covers over the hips, 8.1 g | 106 x 116, 102 tall | 3 h | 48 g | Use a brim |
| Front belly | 1 | ASA, black | cover | Its floor, as it sits on the robot |  | 54 x 106, 90 tall | 2 h | 42 g | Use a brim |
| Rear belly | 1 | ASA, black | cover | Its slanted back |  | 105 x 100, 62 tall | 2 h | 40 g | Use a brim |
| Soft back edge | 1 | TPU 95A, black | solid | Its slanted outside, bulb up |  | 94 x 30, 9 tall | 1 h | 13 g | Use a brim |
| Battery bar | 1 | Carbon nylon | solid | Its big flat face, the one toward the battery |  | 75 x 16, 16 tall | 20 min | 6.2 g |  |
| Battery cradle | 1 | ASA, black | solid | Its back plate |  | 83 x 71, 94 tall | 2.5 h | 48 g | Use a brim. The slicer warns of a floating cantilever. It means the bridges over the two openings at its sides, 17 mm long and held at both ends: go on |
| Power button's housing | 1 | ASA, black | solid | Its open back |  | 33 x 21, 15 tall | 15 min | 3.5 g |  |
| Power button | 1 | ASA, black | solid | Its face |  | 13 x 9, 10 tall | 5 min | 0.7 g |  |
| Light bead | 1 | Clear PETG | solid | Its wide side |  | 9 x 3, 2 tall | 5 min | 0.0 g | Use a brim |
| Back cage | 1 | ASA, black | solid | Its back end |  | 83 x 36, 70 tall | 2.5 h | 57 g | Use a brim. 2 of its screw holes are closed by a thin skin: push a 2 mm hex key through |
| Neck plate | 1 | Carbon nylon | solid | Its front face |  | 44 x 29, 8 tall | 20 min | 6.2 g | 6 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Servo board's holder | 1 | ASA, black | solid | Its back |  | 44 x 36, 9 tall | 10 min | 3.2 g |  |
| Front deck | 1 | Carbon nylon | solid | Its back face |  | 100 x 41, 78 tall | 3.5 h | 63 g | Use a brim. Tall on narrow walls. **Don't print it yet** |
| Hip carrier | 1 | Carbon nylon | solid | Its foot, bearing rings down |  | 72 x 110, 72 tall | 2.5 h | 49 g | Use a brim. 4 of its screw holes are closed by a thin skin: push a 2 mm hex key through. The slicer warns that something hangs over. It means the ceilings of the four pockets for the screws' heads, bridges of 7 mm: go on |
| Upper hip block | 2 | Carbon nylon | solid | The round face on the horn, open side up |  | 47 x 30, 26 tall | 35 min | 9.3 g |  |
| Lower hip block | 2 | Carbon nylon | solid | Its round pin | Under its floor, round the pin, 1.3 g | 36 x 31, 31 tall | 40 min | 10 g | Use a brim |

## Legs

| Part | How many in all | Filament | Walls | Stands on | Supports | Size on the bed, mm | Time each | Grams each | Watch out for |
|---|---|---|---|---|---|---|---|---|---|
| Hip bracket | 2 | Carbon nylon | solid | Its roof, upside down | Under the two arms, in the round openings for the horns, and under the foot of the outer plate, 2.7 g | 60 x 90, 38 tall | 3 h | 57 g | Use a brim. **Don't print it yet** |
| Soft stop | 6 | TPU 95A, black | solid | Its flat side, pegs up |  | 9 x 5, 6 tall | 5 min | 0.2 g | Use a brim |
| Outer thigh plate | 2 | Carbon nylon | solid | The two posts for the cover's screws | 5 mm high, under the whole plate, 3.9 g | 56 x 72, 18 tall | 1 h | 15 g | Use a brim. 8 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Inner thigh plate | 2 | Carbon nylon | solid | Its inner face |  | 40 x 75, 15 tall | 40 min | 13 g | 8 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Thigh spacer | 2 | Carbon nylon | solid | Its large flat face |  | 26 x 37, 9 tall | 20 min | 8.0 g |  |
| Outer shin plate | 2 | Carbon nylon | solid | Its outer face |  | 39 x 70, 14 tall | 35 min | 11 g | 8 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Inner shin plate | 2 | Carbon nylon | solid | Its outer face |  | 45 x 70, 14 tall | 40 min | 14 g | 8 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Shin spacer | 2 | Carbon nylon | solid | Its large flat face |  | 26 x 37, 9 tall | 20 min | 8.2 g |  |
| Shin guard | 2 | ASA, white | cover | Its outer face |  | 47 x 39, 55 tall | 20 min | 3.8 g | Use a brim. 2 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Inner foot arm | 2 | Carbon nylon | solid | Its outer face |  | 52 x 48, 8 tall | 35 min | 12 g | 3 of its screw holes are closed by a thin skin: push a 2 mm hex key through |
| Outer foot arm | 2 | Carbon nylon | solid | Its outer face |  | 52 x 42, 7 tall | 25 min | 8.5 g | 3 of its screw holes are closed by a thin skin: push a 2 mm hex key through |
| Foot plate | 2 | Carbon nylon | solid | Its flat side, ribs up |  | 99 x 38, 14 tall | 1.5 h | 24 g | 3 of its screw holes are closed by a thin skin: push a 2 mm hex key through |
| Foot cover | 2 | ASA, white | cover | Its heel | A thin one under the front edge of the opening, 3.0 g | 51 x 22, 104 tall | 55 min | 13 g | Use a brim |
| Toe cap | 2 | TPU 85A, black | solid | Its rear face |  | 51 x 14, 24 tall | 40 min | 4.7 g |  |
| Ankle cap | 2 | ASA, black | cover | Its outer face |  | 37 x 37, 8 tall | 10 min | 3.5 g | 2 of its screw holes are closed by a thin skin: push a 1.5 mm hex key through |
| Sole | 2 | TPU 85A, black | solid | Its flat side, upside down |  | 101 x 41, 8 tall | 45 min | 6.7 g | Its outer ribs are two lines wide, the middle one and the walls one. Print two new ones as soon as one has a hole |
| Thigh cover | 2 | ASA, white | cover | Its top, upside down | Small ones inside, under the bosses for the caps' screws, 7.7 g | 93 x 55, 154 tall | 2.5 h | 45 g | Use a brim |
| Hip cap | 2 | ASA, black | cover | Its inner face |  | 56 x 56, 8 tall | 35 min | 12 g |  |
| Knee cap | 2 | ASA, black | cover | Its inner face |  | 34 x 34, 6 tall | 10 min | 3.8 g |  |

## Not right yet

Nothing: every part fits the bed, and no wall is thinner than the nozzle.

<!-- cm3 of every part, so that a test can tell when this page is out of date: adapter_holder 3.14, antenna_left_base 4.99, antenna_left_rod 1.10, antenna_right_base 4.99, antenna_right_rod 1.10, battery_bar 6.25, battery_cradle 48.68, battery_latch 1.59, bearing_mount 6.29, button_housing 3.54, button_key 0.72, camera_ring 0.87, face_carrier 14.80, head_cowl 76.74, head_deck 19.46, head_face 14.59, head_hood 94.27, head_neck_link 17.29, head_pad_left 3.48, head_pad_right 3.48, head_servo_mount 14.03, head_tray 75.14, head_yoke 18.73, left_hip_cap 15.58, left_hip_upper 9.41, left_knee_cap 4.56, left_thigh_shell 45.97, light_bar 0.03, neck_collar 11.25, neck_head_link 37.82, neck_left_plate 11.74, neck_plate 6.27, neck_right_plate 7.91, neck_yoke_left 11.31, neck_yoke_right 11.47, new_left_ankle_cap 3.71, new_left_foot_inner_arm 11.66, new_left_foot_outer_arm 8.53, new_left_foot_plate 24.48, new_left_foot_shell 13.22, new_left_hip_bracket 57.25, new_left_hip_lower 10.20, new_left_shin_guard 3.81, new_left_shin_inner_plate 14.32, new_left_shin_plate 10.83, new_left_shin_spacer 8.39, new_left_sole 5.87, new_left_thigh_inner_plate 13.63, new_left_thigh_outer_plate 14.72, new_left_thigh_spacer 8.04, new_left_toe_cap 4.11, new_right_ankle_cap 3.72, new_right_foot_inner_arm 11.66, new_right_foot_outer_arm 8.53, new_right_foot_plate 24.48, new_right_foot_shell 13.22, new_right_hip_bracket 57.25, new_right_hip_lower 10.20, new_right_shin_guard 3.81, new_right_shin_inner_plate 14.32, new_right_shin_plate 10.83, new_right_shin_spacer 8.39, new_right_sole 5.87, new_right_thigh_inner_plate 13.63, new_right_thigh_outer_plate 14.72, new_right_thigh_spacer 8.04, new_right_toe_cap 4.11, nod_cheek 4.04, pan_edge 10.51, pan_front 42.52, pan_rear 40.37, right_hip_cap 15.58, right_hip_upper 9.41, right_knee_cap 4.56, right_thigh_shell 45.97, soft_pad 0.18, speaker_clamp 2.51, trunk_bottom 50.14, trunk_front 53.82, trunk_mid 49.76, trunk_tail 84.50, trunk_top_back 56.22, trunk_top_front 65.06, washer_back_left 0.11, washer_back_right 0.11, washer_low_left 0.11, washer_low_right 0.11, washer_roof_0 0.11, washer_roof_1 0.11, washer_roof_2 0.11, washer_roof_3 0.11, washer_side_left 0.11, washer_side_right 0.11, wire_tray 8.73 -->
