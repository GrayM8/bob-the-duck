# Versions

<!-- Written by versions.py from versions.json. Don't edit this page: use the commands in versions.py. -->

Everything here has a number. **Say "head v3", never "the old head".** v2.1 is a small change to v2 that nobody would notice. "Stock" is what we took from Open Duck Mini v2 and from mods other people made for it.

Nothing is built yet. "In use" means: it is what the 3D model, the simulator and the robot's program use now. Dates are when the change was made, from git, in US Central time.

## The whole robot

"Bob v0.2.1" is one fixed set of the versions further down, checked together. The first number stays 0 until the first one is printed: that is v1.0.0. Later it goes up for a robot that has to be built anew in large parts. The middle number goes up when something bigger changed, such as the head, the walk or the frame, and the last one for small things nobody would notice from outside.

| Version | Made | What it is | Changed since the one before |
|---|---|---|---|
| **[v0.2.1](https://github.com/GrayM8/bob-the-duck/releases/tag/v0.2.1)** | Jan 1, 2027, 02:24 | The first one with no part that says don't print it yet: a soft strip and stronger plates take his falls, and one page has his 3D model, shopping list and building steps. | body v4 to v4.3, inner frame v1.8 to v1.10, battery cradle v3.4 to v3.5, hips v4.3 to v4.4, hip bracket v1.5 to v1.6 |
| [v0.2.0](https://github.com/GrayM8/bob-the-duck/releases/tag/v0.2.0) | Dec 31, 2026, 08:28, [`a7a674e`](https://github.com/GrayM8/bob-the-duck/commit/a7a674e) | The frame holds the covers of his body now, so a fall no longer pushes on the battery, and with walk v3.2 he fell once in 96 simulated homes instead of 14 times. | head v4.6 to v4.14, face v6.1 to v6.2, neck v4.1 to v4.6, neck links v2.1 to v2.7, body v3.6 to v4, tail cover v4.1 to v5, inner frame v1.5 to v1.8, battery cradle v3.2 to v3.4, hips v4.1 to v4.3, hip bracket v1.3 to v1.5, wiring v5.2 to v6.1, walk v2 to v3.2, get-up v3 to v4, power button v1.1 to v1.2 |
| [v0.1.0](https://github.com/GrayM8/bob-the-duck/releases/tag/v0.1.0) | Dec 30, 2026, 08:41, [`e319900`](https://github.com/GrayM8/bob-the-duck/commit/e319900) | The first whole robot worth keeping: every printed part is our own and strong enough on paper. Some of the head's wires are still missing. | the first one |

## In use now

| | Version | Since | What changed last |
|---|---|---|---|
| [Head](#head) | **v4.14** | Dec 31, 2026, 06:58 | The springs that hold the two lever connectors have a bent end, so the connectors can't slide out. |
| [Face](#face) | **v6.2** | Dec 30, 2026, 12:51 | The two upper screws sit a little lower and further in, because the recess of each head left a wall of only 0.1 mm at the upper edge, too thin to print. |
| [Neck](#neck) | **v4.6** | Dec 30, 2026, 23:20 | Neck links v2.6. |
| [Neck links](#neck-links) | **v2.7** | Dec 31, 2026, 00:11 | One corner of the wire tray is cut off, so that the post slides onto the turn link straight. |
| [Body](#body) | **v4.3** | Jan 1, 2027, 01:40 | The middle cover's two rear ribs have a small notch, which makes room for screw heads on top of the front deck's roof. |
| [Tail cover](#tail-cover) | **v5** | Dec 31, 2026, 06:58 | One screw holds it now. It stays in the cover, and the key goes through a small hole in the black catch. The cover goes on and off along a slope of 45 degrees, because the power button's key stands out there. The catch lies 2.5 mm behind the white face, so that the wide face lands first when he falls on his back. |
| [Inner frame](#inner-frame) | **v1.10** | Jan 1, 2027, 01:31 | The front deck is stronger where it used to break first. The two upper screws of each hip turn servo are longer, and their heads sit on top of the roof instead of in pockets, so nearly 5 mm of plastic lie under them instead of 2.7. The edge at the middle cover's front hook is closed all round. |
| [Battery cradle](#battery-cradle) | **v3.5** | Dec 31, 2026, 16:18 | A small bevel at the front upper edge, which gives the round bend in the back of hip carrier v1.9 more air. |
| [Hips](#hips) | **v4.4** | Dec 31, 2026, 19:21 | Hip bracket v1.6. |
| [Hip bracket](#hip-bracket) | **v1.6** | Dec 31, 2026, 19:21 | The rear arm is stronger where it joins the wall: v1.5 held only about 1.8 times what it gets when he walks straight backward at full speed, and 2.0 is the least. v1.6 holds 2.18. The bevel for the hip carrier's bearing ring is only as large as that ring needs, the arm is up to 4 mm thicker on the outside, below the knee's cable, and the corner inside is fuller. 1 g more, same screws. |
| [Hip blocks](#hip-blocks) | **v3.1** | Dec 30, 2026, 07:30 | A finger behind each upper block holds two of the hip's cables right above their plugs, so that they twist when the leg turns and don't bend at the plug. |
| [Legs](#legs) | **v3.2** | Dec 30, 2026, 04:04 | Inner thigh plate with more plastic under the spacer's two screws, outer one with more air in the bracket's opening. Thigh cover v4.2. |
| [Thigh cover](#thigh-cover) | **v4.2** | Dec 30, 2026, 04:04 | Thinner inside by 0.4 mm at one spot under its roof, where the hip bracket swings past. |
| [Shin plates](#shin-plates) | **v3.1** | Dec 29, 2026, 21:45 | More air at the outer plate's corner, and the inner plate's edges land flat on the soft pads at the end of the knee's travel. |
| [Feet](#feet) | **v3.4** | Dec 30, 2026, 02:06 | The toe caps are of the soles' softer plastic, so one spool does for both. The shape stays. |
| [Sole](#sole) | **v2.1** | Dec 30, 2026, 01:55 | Thicker outer ribs, 0.8 instead of 0.5 mm, because v2 gave way too easily: 89 N at 3 mm instead of 62. They are also easier to print. Outside it looks the same. Calculated, none printed yet. |
| [Wiring](#wiring) | **v6.1** | Dec 31, 2026, 06:57 | The battery's plug leans, and the wires at the back run round the places where the body's covers push and are screwed on. |
| [Power board](#power-board) | **v3.3** | Dec 30, 2026, 03:33 | The servo adapter's socket is another kind now, so no servo cable can be plugged in there by mistake. And a guard on the computer's pins keeps 12 V away from it if the adapter breaks. |
| [Walk](#walk) | **v3.2** | Dec 30, 2026, 23:58 | Hardly falls at edges and is easy on the gears: at home 2 falls in 6.4 hours (v2 14), on four soles 2 in 4 hours (v2 25), 417 hard hits in 10 minutes (v2 4337). Worse at hard shoves: 2.6 of 100 fewer survived, 6.8 on a sole four times as stiff, 7.1 on the plain floor. Up to a fifth more current when he walks slowly. The mean of five states of its training, v32j-6400 to v32k-6600. |
| [Get-up](#get-up) | **v4** | Dec 30, 2026, 16:11 | Trained on from v3 on springs like his soft sole, moving the same way. There it's up in all of 200 falls, v3 in 187, and needs a second go 11 times, not 52. With the head as heavy as a slicer counted: 196 of 200, 17 second goes. The hardest hit on the floor is 8 % harder, 511 N. |
| [Head steadying](#head-steadying) | **v4.1** | Dec 30, 2026, 04:39 | It also takes out a lean forward or back that stays, within about 2 seconds, so that he looks straight ahead however the walk holds his body. With walk v2 that is up to 5 degrees, when he walks backward. Against the sway it works as in v4. |
| [Power button](#power-button) | **v1.2** | Dec 31, 2026, 06:58 | Its housing is 1.5 mm shorter in front, so that the tail's wall can bend in without touching it. |

## Head

The whole head: covers, inside, and the parts that hold the electronics. The face has its own history below.

| v1 | v2 | v3 | v4 |
|---|---|---|---|
| ![Head v1](versions/head-v1.jpg) | ![Head v2](versions/head-v2.jpg) | ![Head v3](versions/head-v3.jpg) | ![Head v4](versions/head-v4.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v4.14 | Dec 31, 2026, 06:58, [`c01e9e0`](https://github.com/GrayM8/bob-the-duck/commit/c01e9e0) | **in use** | The springs that hold the two lever connectors have a bent end, so the connectors can't slide out. |
| v4.13 | Dec 30, 2026, 18:50, [`933f0df`](https://github.com/GrayM8/bob-the-duck/commit/933f0df) | replaced | Looks the same as v4.12. The small pad inside on the head's floor, where the thin wires from the neck are tied down, sits 3 mm farther forward, so that they pass the regulator's wires. |
| v4.12 | Dec 30, 2026, 17:38, [`a9ffa47`](https://github.com/GrayM8/bob-the-duck/commit/a9ffa47) | replaced | The two lower screws of the face sit 3.5 mm farther in, because only 2 of the 6 mm of plastic that their brass inserts need were there. The nuts of the two upper ones lie behind the carrier now and pull it against the face, instead of in front of it. The model counts all brass inserts and nuts in the head, 14 g more. |
| v4.11 | Dec 30, 2026, 16:48, [`8086f93`](https://github.com/GrayM8/bob-the-duck/commit/8086f93) | replaced | Looks the same as v4.10 and weighs 24 g less. The back turns on a 6704ZZ bearing, 20 x 27 x 4 mm, which weighs 6 g instead of 18, in a smaller holder. The deck, the carrier behind the face and the middle of the black floor lost plastic that no fall uses. In 100 hard falls a cover cracks 8 to 43 times instead of 13 to 56. |
| v4.10 | Dec 30, 2026, 14:12, [`7b54fab`](https://github.com/GrayM8/bob-the-duck/commit/7b54fab) | replaced | Looks the same as v4.9. The antennas' servo board stands 8 mm farther back, so that the plugs of both antenna servos stay clear of the neck's coming wider wire tray at every tilt. Its rear screw is 4 mm long instead of 6, one block for the USB cables moved with it, and the bearing holder's edges slope longer where those cables turn. |
| v4.9 | Dec 30, 2026, 13:18, [`341ea62`](https://github.com/GrayM8/bob-the-duck/commit/341ea62) | replaced | Looks the same as v4.8. The computer's cooler was drawn turned round and covered the camera's socket; now it sits as in the maker's drawing, and the fan is right behind the hood's vent. The pin guard has three rows of holes instead of four, because the fan begins beside it. |
| v4.8 | Dec 30, 2026, 12:51, [`1ab050b`](https://github.com/GrayM8/bob-the-duck/commit/1ab050b) | replaced | With face v6.2. |
| v4.7 | Dec 30, 2026, 11:30, [`c4945c5`](https://github.com/GrayM8/bob-the-duck/commit/c4945c5) | replaced | Looks the same as v4.6. The hearing board stands 7 mm farther out and 6 mm farther forward, and the antennas' servo board 4 mm farther out, so that the neck gets a wider wire tray whose wires last longer. Two low blocks on the floor and two small holes in the bearing holder hold the ties of the USB cables, and the holder's front edges are sloped where those cables turn. |
| v4.6 | Dec 30, 2026, 07:46, [`f22ef22`](https://github.com/GrayM8/bob-the-duck/commit/f22ef22) | replaced | Looks the same as v4.5. Thicker inside where hard falls crack it first: in the hood's lower front corners, beside the antennas, and round the two screws in the back's roof. The antenna servos' horns turn with 0.7 mm of air instead of 0.4, and the building steps say how speaker and servos fit past each other. |
| v4.5 | Dec 30, 2026, 06:58, [`eb9d4d4`](https://github.com/GrayM8/bob-the-duck/commit/eb9d4d4) | replaced | Looks the same as v4.4. A little board of its own holds what would have hung loose in the 5 V wires, a second one guards the computer's pins, and all power wires have a real way with places to tie them down. The bridges in front of the lever connectors now let a tie go round the wires, which v4.4's couldn't. |
| v4.4 | Dec 30, 2026, 00:17, [`de3eb32`](https://github.com/GrayM8/bob-the-duck/commit/de3eb32) | replaced | Looks the same as v4.3. The 5 V regulator is screwed to a mount of its own with air round it, the wires get places to be tied down, and the deck arches over the neck's upper link. |
| v4.3 | Dec 29, 2026, 23:33, [`8bef684`](https://github.com/GrayM8/bob-the-duck/commit/8bef684) | replaced | The two screws in the back of the roof sit in plain round holes and show, silver like the others, instead of half covered. Soft foam rings keep the eyes' glass off its hard rim. **Approved** Dec 29, 2026, 23:33, [`8bef684`](https://github.com/GrayM8/bob-the-duck/commit/8bef684): The two silver roof screws, picked over white plugs. |
| v4.2 | Dec 29, 2026, 22:40, [`f38013e`](https://github.com/GrayM8/bob-the-duck/commit/f38013e) | replaced | Looks the same as v4.1, but without the two small screws beside each antenna. Soft washers under the hood and the back, solid front corners, and smaller antenna servos that hang inside, with a place for their adapter and the 5 V connectors. 22 g heavier. |
| v4.1 | Dec 29, 2026, 20:35, [`8355bdc`](https://github.com/GrayM8/bob-the-duck/commit/8355bdc) | replaced | Looks the same as v4. A stiffer hood, a thin slit in the back closed, and the lamp's real silver cone with a plastic floor behind it. In the simulator since 22:36 that day. |
| v4 | Dec 29, 2026, 18:24, [`43eeffa`](https://github.com/GrayM8/bob-the-duck/commit/43eeffa) | replaced | The depth camera looks 15 degrees down, so he sees the floor from half a meter ahead. The eyes sit 3 mm further forward. In the 3D model since that evening. **Approved** Dec 29, 2026, 19:24, [`89b92c8`](https://github.com/GrayM8/bob-the-duck/commit/89b92c8): Its look, with the lower window and the eyes further forward. |
| v3 | Dec 29, 2026, 17:59, [`79f2b64`](https://github.com/GrayM8/bob-the-duck/commit/79f2b64) | replaced | 10 mm shorter than v2, with a thinner speaker (2 watts instead of 5) and without the small distance sensor. About 710 g. |
| v2 | Dec 29, 2026, 15:30, [`3660393`](https://github.com/GrayM8/bob-the-duck/commit/3660393) | replaced | Drawn from scratch as real parts with walls and screws, and with face v4. Room for round screens as eyes, the D421 depth camera and a Raspberry Pi 5. 15 mm longer, 4 mm taller and about 300 g heavier than v1. **Approved** Dec 29, 2026, 16:48, [`6322b11`](https://github.com/GrayM8/bob-the-duck/commit/6322b11): With the wish to get back to the size of v1. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | The first head of our own: off-white and black armor, with round lenses for eyes. Only covers, with guessed sizes for cameras and boards. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published Open Duck Mini v2 head. We only had it in the simulator. |

## Face

The front plate with eyes, cameras and lamp.

| v1 | v2 | v3 | v4 | v5 | v6 |
|---|---|---|---|---|---|
| ![Face v1](versions/face-v1.jpg) | ![Face v2](versions/face-v2.jpg) | ![Face v3](versions/face-v3.jpg) | ![Face v4](versions/face-v4.jpg) | ![Face v5](versions/face-v5.jpg) | ![Face v6](versions/face-v6.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v6.2 | Dec 30, 2026, 12:51, [`1ab050b`](https://github.com/GrayM8/bob-the-duck/commit/1ab050b) | **in use** | The two upper screws sit a little lower and further in, because the recess of each head left a wall of only 0.1 mm at the upper edge, too thin to print. |
| v6.1 | Dec 30, 2026, 07:46, [`f22ef22`](https://github.com/GrayM8/bob-the-duck/commit/f22ef22) | replaced | Looks the same as v6. The lip in front of the headlamp's reflector stays 0.4 mm off it instead of 0.1, so that a reflector a little too long isn't pushed onto the LED. |
| v6 | Dec 29, 2026, 18:24, [`43eeffa`](https://github.com/GrayM8/bob-the-duck/commit/43eeffa) | replaced | The window of the depth camera sits lower, because that camera looks down now, and the eyes stand 3 mm further out. **Approved** Dec 29, 2026, 19:24, [`89b92c8`](https://github.com/GrayM8/bob-the-duck/commit/89b92c8): Its look, with the lower window and the eyes further forward. |
| v5 | Dec 29, 2026, 17:59, [`79f2b64`](https://github.com/GrayM8/bob-the-duck/commit/79f2b64) | replaced | Without the small distance sensor. Lamp and camera moved to the middle. |
| v4 | Dec 29, 2026, 15:05, [`565275b`](https://github.com/GrayM8/bob-the-duck/commit/565275b) | replaced | "Calm", picked by the owner from three proposals (`d061c57`): all off-white, close to v1, with lamp, camera and sensors in a tidy grid between the eyes. |
| v3 | Dec 29, 2026, 15:05, [`565275b`](https://github.com/GrayM8/bob-the-duck/commit/565275b) | tried, not used | "Duck", one of three proposals for head v2: a small beak under a dark middle. |
| v2 | Dec 29, 2026, 15:05, [`565275b`](https://github.com/GrayM8/bob-the-duck/commit/565275b) | tried, not used | "Visor", one of three proposals for head v2: everything behind one dark plate. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | The face of head v1: two round eyes in deep rings, a slot for the small distance sensor and a hole for the camera. |

## Neck

The black cover around the neck, and the two plates under it that carry the head.

| v1 | v2 |
|---|---|
| ![Neck v1](versions/neck-v1.jpg) | ![Neck v2](versions/neck-v2.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v4.6 | Dec 30, 2026, 23:20, [`53f3997`](https://github.com/GrayM8/bob-the-duck/commit/53f3997) | **in use** | Neck links v2.6. |
| v4.5 | Dec 30, 2026, 17:56, [`1e9c44c`](https://github.com/GrayM8/bob-the-duck/commit/1e9c44c) | replaced | Neck links v2.5: a head yoke that is 6 g lighter. |
| v4.4 | Dec 30, 2026, 16:48, [`8086f93`](https://github.com/GrayM8/bob-the-duck/commit/8086f93) | replaced | Pockets inside both halves of the cover, 4.9 g together. Outside it looks the same, with 2 mm of wall there. And neck links v2.4. |
| v4.3 | Dec 30, 2026, 16:04, [`757ba03`](https://github.com/GrayM8/bob-the-duck/commit/757ba03) | replaced | Neck links v2.3. |
| v4.2 | Dec 30, 2026, 12:16, [`88e0f14`](https://github.com/GrayM8/bob-the-duck/commit/88e0f14) | replaced | Neck links v2.2. The left half of the cover is hollower inside, for the thicker plate behind it. Outside it looks the same. |
| v4.1 | Dec 30, 2026, 08:09, [`09e2ac3`](https://github.com/GrayM8/bob-the-duck/commit/09e2ac3) | replaced | Neck links v2.1. |
| v4 | Dec 30, 2026, 06:07, [`ec3c47b`](https://github.com/GrayM8/bob-the-duck/commit/ec3c47b) | replaced | Neck links v2, and a dent inside the left half of the cover for a screw head. |
| v3.1 | Dec 30, 2026, 02:15, [`5b82d75`](https://github.com/GrayM8/bob-the-duck/commit/5b82d75) | replaced | A groove inside the right half of the cover for the nod servo's two cables. |
| v3 | Dec 29, 2026, 23:02, [`c3acdaa`](https://github.com/GrayM8/bob-the-duck/commit/c3acdaa) | replaced | The cover is open behind, in the middle, up to 125 mm above the hips' axis, so that the head's wires get in without a pinch. Its edges are round there, and the two rear vents sit higher. |
| v2 | Dec 29, 2026, 16:52, [`c19902e`](https://github.com/GrayM8/bob-the-duck/commit/c19902e) | replaced | The cover is in two halves that go on last, over the plugs and screws, with one screw each. The plates under it are the published ones, with one hole more for that screw. **Approved** Dec 29, 2026, 18:30, [`bb0b5c3`](https://github.com/GrayM8/bob-the-duck/commit/bb0b5c3). |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | A black cover of our own, in one piece. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published neck, open, without a cover. |

## Neck links

The three parts between the neck plates and the head: they join the servos that nod, turn and tilt it.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v2.7 | Dec 31, 2026, 00:11, [`9797e55`](https://github.com/GrayM8/bob-the-duck/commit/9797e55) | **in use** | One corner of the wire tray is cut off, so that the post slides onto the turn link straight. |
| v2.6 | Dec 30, 2026, 23:20, [`53f3997`](https://github.com/GrayM8/bob-the-duck/commit/53f3997) | replaced | The right neck plate now holds the hardest fall 1.65 times over instead of 1.5: more plastic under the nod servo's two screws, which are 2 x 8 now, and rounded corners beside them. The turn link holds it 1.55 times over instead of 1.45, with the tilt servo's horn turned a little further. Weight and looks stay the same. |
| v2.5 | Dec 30, 2026, 17:58, [`1e9c44c`](https://github.com/GrayM8/bob-the-duck/commit/1e9c44c) | replaced | The head yoke weighs 6 g less: its ring is hollow inside, with walls of 1.8 mm, and the bearing's pin is hollow and as short as the flat 6704 bearing. As strong as before. |
| v2.4 | Dec 30, 2026, 16:48, [`8086f93`](https://github.com/GrayM8/bob-the-duck/commit/8086f93) | replaced | The head servo holder is 3.5 g lighter: two short shelves on each side instead of one long one, and thinner side walls. It still holds 1.87 times the hardest fall. The yoke's pin has a narrower shoulder for the head's smaller bearing. |
| v2.3 | Dec 30, 2026, 16:04, [`757ba03`](https://github.com/GrayM8/bob-the-duck/commit/757ba03) | replaced | The tray for the head's wires is wider on the left, where they roll as the head turns, so that they can bend less and last longer. Their new ways through it come in a change of their own. The tray hangs on four arms of the head yoke instead of two. With them the turn link still holds the hardest fall 1.6 times over. |
| v2.2 | Dec 30, 2026, 12:16, [`88e0f14`](https://github.com/GrayM8/bob-the-duck/commit/88e0f14) | replaced | The neck now holds the hardest of 439 falls 1.6 times over. A finer calculation had found as little as 1.1 in the nod and turn link: all that twists the head goes through the four screws on top of the turn servo, for the horn below turns freely. They have more plastic under them now. Also stronger: the left neck plate, the turn and tilt link and the ring to the rear bearing. |
| v2.1 | Dec 30, 2026, 08:09, [`09e2ac3`](https://github.com/GrayM8/bob-the-duck/commit/09e2ac3) | replaced | A little more plastic under two screws of the right neck plate, so that it holds 1.7 times the hardest of 439 falls instead of 1.5. |
| v2 | Dec 30, 2026, 06:07, [`ec3c47b`](https://github.com/GrayM8/bob-the-duck/commit/ec3c47b) | replaced | Our own neck plates and head servo holder join the links, so no published part is left in the neck. The turn and tilt link now has a print file of its own: it stands on a foot that is cut off afterward. |
| v1.2 | Dec 30, 2026, 05:06, [`5ce4b13`](https://github.com/GrayM8/bob-the-duck/commit/5ce4b13) | replaced | The turn and tilt link prints tilted by 45 degrees now, on two narrow strips, so that the horn's screws no longer pull its layers apart. It holds 1.5 times the hardest of 227 falls. Flat on its face it held 1.2. |
| v1.1 | Dec 30, 2026, 04:47, [`a70ea7b`](https://github.com/GrayM8/bob-the-duck/commit/a70ea7b) | replaced | The roof over the nod servo is up to 1 mm thicker, where the nod link would have broken first. It holds 1.6 times the hardest of 400 falls, before it was 1.4. |
| v1 | Dec 30, 2026, 01:37, [`5962c77`](https://github.com/GrayM8/bob-the-duck/commit/5962c77) | replaced | Drawn from scratch: a box round the nod servo with a post for the head, a box round the turn servo's front, a ring to the rear bearing, and a tray for the head's wires. The turn servo sits 6.5 mm higher. It holds 1.5 times the hardest of 400 falls, 1.3 times at one small screw. The holder of the tilt servo is still the published one. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published parts, unchanged. |

## Body

The covers of the body: chest, middle, belly, tail and neck collar.

| v2 | v3 | v4 |
|---|---|---|
| ![Body v2](versions/body-v2.jpg) | ![Body v3](versions/body-v3.jpg) | ![Body v4](versions/body-v4.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v4.3 | Jan 1, 2027, 01:40, [`2970467`](https://github.com/GrayM8/bob-the-duck/commit/2970467) | **in use** | The middle cover's two rear ribs have a small notch, which makes room for screw heads on top of the front deck's roof. |
| v4.2 | Dec 31, 2026, 21:20, [`8e9f52a`](https://github.com/GrayM8/bob-the-duck/commit/8e9f52a) | replaced | The belly's floor is 3.4 mm thick at its rear screw, not 2.8, so the hole has more to spare when he falls on his back. |
| v4.1 | Dec 31, 2026, 14:28, [`97ba840`](https://github.com/GrayM8/bob-the-duck/commit/97ba840) | replaced | The back edge of the belly is a soft black strip that lands first when he falls on his back, and the chest has all four of its screws. |
| v4 | Dec 31, 2026, 06:58, [`c01e9e0`](https://github.com/GrayM8/bob-the-duck/commit/c01e9e0) | replaced | Every cover is screwed or hooked on. Before, they only lay on each other. A hit on his back now goes into the front deck and the hip carrier, not into the battery's cradle. |
| v3.11 | Dec 31, 2026, 06:57, [`cb51a43`](https://github.com/GrayM8/bob-the-duck/commit/cb51a43) | replaced | Inner frame v1.8 and battery cradle v3.4. |
| v3.10 | Dec 30, 2026, 19:08, [`956ddf8`](https://github.com/GrayM8/bob-the-duck/commit/956ddf8) | replaced | Inner frame v1.7: a back cage that holds half as much again. |
| v3.9 | Dec 30, 2026, 16:04, [`757ba03`](https://github.com/GrayM8/bob-the-duck/commit/757ba03) | replaced | Battery cradle v3.3. |
| v3.8 | Dec 30, 2026, 12:51, [`1ab050b`](https://github.com/GrayM8/bob-the-duck/commit/1ab050b) | replaced | The three slots in the front belly rise by 45 degrees toward the inside. So they print without supports, and nobody sees in. |
| v3.7 | Dec 30, 2026, 12:16, [`88e0f14`](https://github.com/GrayM8/bob-the-duck/commit/88e0f14) | replaced | The black collar round the neck has a small round notch behind, 16 mm wide and 0.8 mm deep, so that two thin cables don't rub on its edge when he leans forward. Inner frame v1.6. |
| v3.6 | Dec 30, 2026, 06:21, [`cfabed2`](https://github.com/GrayM8/bob-the-duck/commit/cfabed2) | replaced | Battery cradle v3.2. |
| v3.5 | Dec 30, 2026, 06:11, [`529c660`](https://github.com/GrayM8/bob-the-duck/commit/529c660) | replaced | Battery cradle v3.1. |
| v3.4 | Dec 30, 2026, 04:28, [`3b7956f`](https://github.com/GrayM8/bob-the-duck/commit/3b7956f) | replaced | Tail cover v4.1 with power button v1.1. |
| v3.3 | Dec 30, 2026, 02:55, [`580c5f3`](https://github.com/GrayM8/bob-the-duck/commit/580c5f3) | replaced | Tail cover v4 with the power button, the rest as in v3.2. |
| v3.2 | Dec 29, 2026, 22:21, [`e8761c3`](https://github.com/GrayM8/bob-the-duck/commit/e8761c3) | replaced | Tail cover v3, the rest as in v3.1. In the simulator since 22:36 that day. |
| v3.1 | Dec 29, 2026, 21:41, [`9200352`](https://github.com/GrayM8/bob-the-duck/commit/9200352) | replaced | A rounded notch beside each hip, where the knee's cable rises when the leg leans out. |
| v3 | Dec 29, 2026, 18:14, [`faf045f`](https://github.com/GrayM8/bob-the-duck/commit/faf045f) | replaced | 3 mm of room for the legs at every angle the hips may turn to: a wider opening in front, a belly that leans in further, lower humps over the hips. The only body since 19:41 that day. **Approved** Dec 29, 2026, 18:30, [`bb0b5c3`](https://github.com/GrayM8/bob-the-duck/commit/bb0b5c3). |
| v2 | Dec 29, 2026, 11:36, [`801340e`](https://github.com/GrayM8/bob-the-duck/commit/801340e) | replaced | Slimmer at the hips, so that the thighs no longer rub it. The tail comes off without any wires on it. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | Closed armor of our own in off-white and black. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published body, only in the simulator. |

## Tail cover

The white back of the body, with the openings for the power button and the charging plug.

| v5 |
|---|
| ![Tail cover v5](versions/tail-cover-v5.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v5 | Dec 31, 2026, 06:58, [`c01e9e0`](https://github.com/GrayM8/bob-the-duck/commit/c01e9e0) | **in use** | One screw holds it now. It stays in the cover, and the key goes through a small hole in the black catch. The cover goes on and off along a slope of 45 degrees, because the power button's key stands out there. The catch lies 2.5 mm behind the white face, so that the wide face lands first when he falls on his back. |
| v4.2 | Dec 31, 2026, 00:11, [`9797e55`](https://github.com/GrayM8/bob-the-duck/commit/9797e55) | replaced | The black catch is screwed on from inside with two M2 x 6. Before, nothing held it. |
| v4.1 | Dec 30, 2026, 04:28, [`3b7956f`](https://github.com/GrayM8/bob-the-duck/commit/3b7956f) | replaced | 0.5 mm of air round the power button instead of 0.35, and a shallow pocket inside where the tail slides over the button's housing. The bevel you see is as big as before. |
| v4 | Dec 30, 2026, 02:55, [`580c5f3`](https://github.com/GrayM8/bob-the-duck/commit/580c5f3) | replaced | Smooth, without the dish: only the key of the power button and its slit of light look out. |
| v3 | Dec 29, 2026, 22:21, [`e8761c3`](https://github.com/GrayM8/bob-the-duck/commit/e8761c3) | replaced | A dish around the power switch, so that a fingertip reaches it instead of a fingernail. |
| v2 | Dec 29, 2026, 11:36, [`801340e`](https://github.com/GrayM8/bob-the-duck/commit/801340e) | replaced | Slides off without any wires, because battery, switch and charging jack stay in the body. A round rim for the charging jack. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | With the switch in a small hump on top and a slot for charging. The battery parts sat on it. |

## Inner frame

The black frame inside the body that holds the servos of hips and neck and carries the legs.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v1.10 | Jan 1, 2027, 01:31, [`d9e3c2a`](https://github.com/GrayM8/bob-the-duck/commit/d9e3c2a) | **in use** | The front deck is stronger where it used to break first. The two upper screws of each hip turn servo are longer, and their heads sit on top of the roof instead of in pockets, so nearly 5 mm of plastic lie under them instead of 2.7. The edge at the middle cover's front hook is closed all round. |
| v1.9 | Dec 31, 2026, 16:17, [`97ba840`](https://github.com/GrayM8/bob-the-duck/commit/97ba840) | replaced | The hip carrier has rounder corners at its two rear screws, where it breaks first when he falls backward. |
| v1.8 | Dec 31, 2026, 06:57, [`cb51a43`](https://github.com/GrayM8/bob-the-duck/commit/cb51a43) | replaced | The body's covers push on the hip carrier and the back cage now, no longer on the battery, and both have brass inserts for the covers' screws. A long steel screw lies in each foot of the back cage, like a bar in concrete, because in a fall on the back the battery pulls the feet's layers apart. All four parts hold 1.5 times what comes in 99 of 100 falls and at least 1.2 times in the hardest. |
| v1.7 | Dec 30, 2026, 19:08, [`956ddf8`](https://github.com/GrayM8/bob-the-duck/commit/956ddf8) | replaced | Four more screws hold the back cage's feet, two on each side, from the bays of the hip servos. In the hardest fall the cage now holds 1.7 times what comes. Before it was 1.05. Its corners are rounder, and the front deck has four holes for the screws. 4 g more. |
| v1.6 | Dec 30, 2026, 12:16, [`88e0f14`](https://github.com/GrayM8/bob-the-duck/commit/88e0f14) | replaced | The front deck holds the hardest fall 1.7 times over instead of 1.5, with two longer screws at the neck servo. The neck plate has no walls left that are too thin to print. |
| v1.5 | Dec 30, 2026, 08:09, [`09e2ac3`](https://github.com/GrayM8/bob-the-duck/commit/09e2ac3) | replaced | The back cage now holds the hardest of 439 falls 1.5 times over instead of 1.1. Its two feet are one block with two more screws from below, the hip carrier's two rear screws sit in the middle of the feet, and the slot for the motion sensor's cable is narrower. The shield under the power board is closed. |
| v1.4 | Dec 30, 2026, 04:04, [`ee44322`](https://github.com/GrayM8/bob-the-duck/commit/ee44322) | replaced | The hip carrier's bearing rings are slimmer outside, so that the hip bracket passes with 1.1 mm of air instead of 0.4 when the leg leans in. |
| v1.3 | Dec 30, 2026, 05:14, [`5ce4b13`](https://github.com/GrayM8/bob-the-duck/commit/5ce4b13) | replaced | A tie joins the two feet of the back cage. With its screws tight the cage holds 1.6 times the hardest of 227 newly simulated falls, 1.4 without the tie. 1 g heavier. |
| v1.2 | Dec 30, 2026, 04:47, [`a70ea7b`](https://github.com/GrayM8/bob-the-duck/commit/a70ea7b) | replaced | The back cage has higher feet that run into its shelf without a step, and wedges beside them. In a fall on the tail the battery pulls at them: they hold 1.4 to 1.7 times the hardest of 400 falls, before it was 1.0 to 1.2. 8 g heavier. |
| v1.1 | Dec 30, 2026, 02:36, [`5962c77`](https://github.com/GrayM8/bob-the-duck/commit/5962c77) | replaced | A holder of its own for the servo board, upright in front of the neck plate, and three small screw holes for it in that plate. |
| v1 | Dec 29, 2026, 19:15, [`41e8b7d`](https://github.com/GrayM8/bob-the-duck/commit/41e8b7d) | replaced | The first one of our own: hip carrier, front deck, neck plate and back cage, drawn from scratch. Every screw can be reached, no part needs supports, and the power board and the legs' cables have their places. It holds more than 1.5 times the hardest of 400 falls, except at the back cage's lower front corners, where we calculate 1.3. |
| stock | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | Three parts from Jaime Machuca's mods for Open Duck Mini v2, with four screw holes of ours for the battery cradle since `801340e`. |

## Battery cradle

Holds the battery, the charging jack and the power button in the body.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v3.5 | Dec 31, 2026, 16:18, [`97ba840`](https://github.com/GrayM8/bob-the-duck/commit/97ba840) | **in use** | A small bevel at the front upper edge, which gives the round bend in the back of hip carrier v1.9 more air. |
| v3.4 | Dec 31, 2026, 06:57, [`cb51a43`](https://github.com/GrayM8/bob-the-duck/commit/cb51a43) | replaced | Its back plate is lower and beveled, so that it is out of the tail's way when he lands on it. No cover touches it. It holds 1.5 times the hardest fall. |
| v3.3 | Dec 30, 2026, 16:04, [`757ba03`](https://github.com/GrayM8/bob-the-duck/commit/757ba03) | replaced | A strip beside the bar's slot grows out of the wall at 45 degrees now, because it would have started in the air while printing. It holds as much as before. |
| v3.2 | Dec 30, 2026, 06:21, [`cfabed2`](https://github.com/GrayM8/bob-the-duck/commit/cfabed2) | replaced | The bar's grip is round behind like the bar itself, because the thicker wall of v3.1 cut into its corner. |
| v3.1 | Dec 30, 2026, 06:11, [`529c660`](https://github.com/GrayM8/bob-the-duck/commit/529c660) | replaced | Thicker side walls behind, outside round the upper end of the bar's slot, so that it holds a hard fall on the tail. |
| v3 | Dec 30, 2026, 02:55, [`580c5f3`](https://github.com/GrayM8/bob-the-duck/commit/580c5f3) | replaced | A sloped seat for the power button instead of rails for a slide switch, a fin to tie the wires to, and thicker walls over the slot of the battery's bar. |
| v2 | Dec 29, 2026, 17:09, [`238fd54`](https://github.com/GrayM8/bob-the-duck/commit/238fd54) | replaced | Feet on its side walls, and a fork behind the battery that can't pinch its wires, in a slot with round corners. One screw lets the battery out. Fits only inner frame v1. |
| v1 | Dec 29, 2026, 11:36, [`801340e`](https://github.com/GrayM8/bob-the-duck/commit/801340e) | replaced | One printed cradle for all three, so that the tail comes off without wires. It hangs from the inner frame on four long screws. |

## Hips

Everything between the body and the thigh: bracket and hip blocks. Both have their own history below.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v4.4 | Dec 31, 2026, 19:21, [`f2e82c1`](https://github.com/GrayM8/bob-the-duck/commit/f2e82c1) | **in use** | Hip bracket v1.6. |
| v4.3 | Dec 30, 2026, 22:32, [`6065a67`](https://github.com/GrayM8/bob-the-duck/commit/6065a67) | replaced | Hip bracket v1.5. |
| v4.2 | Dec 30, 2026, 10:34, [`bb36439`](https://github.com/GrayM8/bob-the-duck/commit/bb36439) | replaced | Hip bracket v1.4. |
| v4.1 | Dec 30, 2026, 07:30, [`ac271ef`](https://github.com/GrayM8/bob-the-duck/commit/ac271ef) | replaced | Hip blocks v3.1 and hip bracket v1.3. |
| v4 | Dec 30, 2026, 06:07, [`ec3c47b`](https://github.com/GrayM8/bob-the-duck/commit/ec3c47b) | replaced | Hip blocks v3. No published part is left in the hips. |
| v3.1 | Dec 30, 2026, 04:04, [`ee44322`](https://github.com/GrayM8/bob-the-duck/commit/ee44322) | replaced | Hip bracket v1.2 and hip blocks v2.1. |
| v3 | Dec 29, 2026, 22:21, [`e8761c3`](https://github.com/GrayM8/bob-the-duck/commit/e8761c3) | replaced | Hip blocks v2, with hip bracket v1.1. |
| v2 | Dec 29, 2026, 21:06, [`5d2ce97`](https://github.com/GrayM8/bob-the-duck/commit/5d2ce97) | replaced | Hip bracket v1. The black frame is now part of the bracket. With hip blocks v1. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | The published parts, with a black frame of our own around them. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published hips. |

## Hip bracket

The thick black part between the servo that leans the leg and the one that swings it.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v1.6 | Dec 31, 2026, 19:21, [`f2e82c1`](https://github.com/GrayM8/bob-the-duck/commit/f2e82c1) | **in use** | The rear arm is stronger where it joins the wall: v1.5 held only about 1.8 times what it gets when he walks straight backward at full speed, and 2.0 is the least. v1.6 holds 2.18. The bevel for the hip carrier's bearing ring is only as large as that ring needs, the arm is up to 4 mm thicker on the outside, below the knee's cable, and the corner inside is fuller. 1 g more, same screws. |
| v1.5 | Dec 30, 2026, 22:32, [`6065a67`](https://github.com/GrayM8/bob-the-duck/commit/6065a67) | replaced | The holes in the middle of both arms are as wide as the head of the horn's middle screw, and a slanted groove lets the servo's rear shaft pass: without them the leg could not be put on in any order. As strong as v1.4 in all three cases. |
| v1.4 | Dec 30, 2026, 10:34, [`bb36439`](https://github.com/GrayM8/bob-the-duck/commit/bb36439) | replaced | About a tenth stronger, for 0.5 g more. The weakest place was the cutout for the hip side servo's plugs, where the arm's pull goes round a hollow corner and tears at the layers. That corner is much rounder now, with more plastic beside it. The thin web beside the lower screw of the hip swing servo got a foot. |
| v1.3 | Dec 30, 2026, 07:30, [`ac271ef`](https://github.com/GrayM8/bob-the-duck/commit/ac271ef) | replaced | A clip behind the wall holds the swing servo's cable where it bends the least, and the second cable tie on the roof is turned by 50 degrees. Both let the cables last much longer. The cable's slot in the wall is closed again, and the rear arm is 0.5 mm thicker. |
| v1.2 | Dec 30, 2026, 04:04, [`ee44322`](https://github.com/GrayM8/bob-the-duck/commit/ee44322) | replaced | Stronger for getting up: the rear arm is 0.9 mm thicker where it meets the wall, and there is more plastic under and beside the three small screws that hold the swing servo. The slot for that servo's cable is 2 mm wider with round edges, because the cable moves there with every step. |
| v1.1 | Dec 29, 2026, 21:35, [`6e13b1b`](https://github.com/GrayM8/bob-the-duck/commit/6e13b1b) | replaced | A fuller middle in its arms, and one dot on the right one, two on the left one, to tell them apart. |
| v1 | Dec 29, 2026, 21:06, [`5d2ce97`](https://github.com/GrayM8/bob-the-duck/commit/5d2ce97) | replaced | Our own, one thick part of solid carbon nylon. It holds about twice as much, and the cable has a real way through. Two bent aluminum sheets were only calculated: lighter, but a fall would bend them for good. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published bracket. Calculated in carbon nylon, it holds about half of what a fall puts on it. |

## Hip blocks

The upper and the lower block around the servo that leans the leg.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v3.1 | Dec 30, 2026, 07:30, [`ac271ef`](https://github.com/GrayM8/bob-the-duck/commit/ac271ef) | **in use** | A finger behind each upper block holds two of the hip's cables right above their plugs, so that they twist when the leg turns and don't bend at the plug. |
| v3 | Dec 30, 2026, 06:07, [`ec3c47b`](https://github.com/GrayM8/bob-the-duck/commit/ec3c47b) | replaced | An upper block of our own, a cap on the servo that leans the leg. It holds 3.3 times the hardest of 439 falls. |
| v2.1 | Dec 30, 2026, 04:04, [`ee44322`](https://github.com/GrayM8/bob-the-duck/commit/ee44322) | replaced | The lower block's rear wall is 0.2 mm thinner and two corners are cut further, so that the turning bracket has at least 0.5 mm of air. |
| v2 | Dec 29, 2026, 22:21, [`e8761c3`](https://github.com/GrayM8/bob-the-duck/commit/e8761c3) | replaced | A lower block of our own that holds the servo in front and behind. The published one hung on two small tabs, and every step pried at two thin screws. The upper block is still the one from v1. |
| v1 | Dec 29, 2026, 20:15, [`cf6b2b9`](https://github.com/GrayM8/bob-the-duck/commit/cf6b2b9) | replaced | The published blocks with slanted corners, so they stay 1.2 mm away from the body, and with two screws sunk in that rubbed on the bracket. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published blocks. They came as close as 0.1 mm to the body when the leg turned. |

## Legs

Thighs and lower legs with their covers. Hips and feet have their own histories.

| v1 | v2.1 |
|---|---|
| ![Legs v1](versions/legs-v1.jpg) | ![Legs v2.1](versions/legs-v2.1.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v3.2 | Dec 30, 2026, 04:04, [`ee44322`](https://github.com/GrayM8/bob-the-duck/commit/ee44322) | **in use** | Inner thigh plate with more plastic under the spacer's two screws, outer one with more air in the bracket's opening. Thigh cover v4.2. |
| v3.1 | Dec 29, 2026, 21:45, [`4255069`](https://github.com/GrayM8/bob-the-duck/commit/4255069) | replaced | The shin plate's edge is tilted, so that it lands flat on the soft pads in a fall. In the simulator since 22:36 that day. |
| v3 | Dec 29, 2026, 21:06, [`5d2ce97`](https://github.com/GrayM8/bob-the-duck/commit/5d2ce97) | replaced | Thigh plates of our own too, with soft pads where the swing of hip and knee ends, and one cable to the ankle instead of two. |
| v2.1 | Dec 29, 2026, 19:00, [`9da0801`](https://github.com/GrayM8/bob-the-duck/commit/9da0801) | replaced | The shin guard laps over the thigh cover, so no wire shows at the knee. **Approved** Dec 29, 2026, 19:31, [`ec3a6fd`](https://github.com/GrayM8/bob-the-duck/commit/ec3a6fd): The look: black arms carry the feet, round black caps on the ankles, and the left leg mirrors the right one. |
| v2 | Dec 29, 2026, 16:37, [`d380561`](https://github.com/GrayM8/bob-the-duck/commit/d380561) | replaced | Lower legs of our own in carbon nylon, and the left leg mirrors the right one. Until then nothing joined the foot to the ankle. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | White covers of our own over the published frame, with shin plates from Jaime Machuca's mods. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published legs, without covers. |

## Thigh cover

The white armor of the upper leg with its two round caps.

| v2 | v3 | v4 |
|---|---|---|
| ![Thigh cover v2](versions/thigh-cover-v2.jpg) | ![Thigh cover v3](versions/thigh-cover-v3.jpg) | ![Thigh cover v4](versions/thigh-cover-v4.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v4.2 | Dec 30, 2026, 04:04, [`ee44322`](https://github.com/GrayM8/bob-the-duck/commit/ee44322) | **in use** | Thinner inside by 0.4 mm at one spot under its roof, where the hip bracket swings past. |
| v4.1 | Dec 29, 2026, 20:34, [`5766d78`](https://github.com/GrayM8/bob-the-duck/commit/5766d78) | replaced | The caps are screwed on from inside (`b14c757`), and the rear edge is 0.8 mm higher, so that the stretched leg never lands on it. |
| v4 | Dec 29, 2026, 18:36, [`95b1d20`](https://github.com/GrayM8/bob-the-duck/commit/95b1d20) | replaced | A round lip at the knee closes the gap over the wires. The line above it is gone. |
| v3 | Dec 29, 2026, 18:14, [`faf045f`](https://github.com/GrayM8/bob-the-duck/commit/faf045f) | replaced | A smaller round cap at the hip, and caps, screws and lines all on the flat face. 3 mm to the body, and more room for the shin plates. **Approved** Dec 29, 2026, 18:30, [`bb0b5c3`](https://github.com/GrayM8/bob-the-duck/commit/bb0b5c3). |
| v2 | Dec 29, 2026, 11:36, [`801340e`](https://github.com/GrayM8/bob-the-duck/commit/801340e) | replaced | Its open side slopes back, so that it clears the body. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | The first one. It rubbed on the body when he turned. |

## Shin plates

The two black plates that join the knee to the ankle.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v3.1 | Dec 29, 2026, 21:45, [`4255069`](https://github.com/GrayM8/bob-the-duck/commit/4255069) | **in use** | More air at the outer plate's corner, and the inner plate's edges land flat on the soft pads at the end of the knee's travel. |
| v3 | Dec 29, 2026, 19:34, [`1643279`](https://github.com/GrayM8/bob-the-duck/commit/1643279) | replaced | Straight edges like the rest of the body, and sunk screw heads in the outer plate, so that nothing rubs the cable. |
| v2 | Dec 29, 2026, 17:40, [`9176c27`](https://github.com/GrayM8/bob-the-duck/commit/9176c27) | tried, not used | The inner plate cut from aluminum. It weighs 5 g less and holds about as much, but needs one more part. Its drawing stays as a fallback. |
| v1 | Dec 29, 2026, 15:53, [`01266c0`](https://github.com/GrayM8/bob-the-duck/commit/01266c0) | replaced | Our own pair in carbon nylon, because ASA would tire. |
| stock | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | The published inner plates, and outer ones from Jaime Machuca's mods. |

## Feet

Foot plate, two arms, sole and covers.

| v1 | v2.1 |
|---|---|
| ![Feet v1](versions/feet-v1.jpg) | ![Feet v2.1](versions/feet-v2.1.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v3.4 | Dec 30, 2026, 02:06, [`d9822c0`](https://github.com/GrayM8/bob-the-duck/commit/d9822c0) | **in use** | The toe caps are of the soles' softer plastic, so one spool does for both. The shape stays. |
| v3.3 | Dec 30, 2026, 01:55, [`d65348a`](https://github.com/GrayM8/bob-the-duck/commit/d65348a) | replaced | With sole v2.1, the rest as in v3.2. |
| v3.2 | Dec 29, 2026, 23:05, [`bb28118`](https://github.com/GrayM8/bob-the-duck/commit/bb28118) | replaced | With sole v2, the rest as in v3.1. |
| v3.1 | Dec 29, 2026, 21:16, [`9c79125`](https://github.com/GrayM8/bob-the-duck/commit/9c79125) | replaced | Sole v1.1, and one length of screw for both arms. |
| v3 | Dec 29, 2026, 20:02, [`b6128d5`](https://github.com/GrayM8/bob-the-duck/commit/b6128d5) | replaced | Sole v1, and lighter covers. |
| v2.1 | Dec 29, 2026, 17:25, [`6d9ca5c`](https://github.com/GrayM8/bob-the-duck/commit/6d9ca5c) | replaced | The foot sits 6 mm further forward (`b1b2f25`), which helps him get up with the heavier head. The heel is closed. **Approved** Dec 29, 2026, 19:31, [`ec3a6fd`](https://github.com/GrayM8/bob-the-duck/commit/ec3a6fd): The look: black arms carry the feet, round black caps on the ankles, and the left leg mirrors the right one. |
| v2 | Dec 29, 2026, 16:08, [`3b86aa7`](https://github.com/GrayM8/bob-the-duck/commit/3b86aa7) | replaced | Feet of our own: a stiff plate, two black arms on the ankle servo, white covers and a round cap on the ankle. |
| v1 | Dec 28, 2026, 23:16, [`30d7718`](https://github.com/GrayM8/bob-the-duck/commit/30d7718) | replaced | White covers and black toes over the published feet. Nothing joined them to the ankle. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published feet. |

## Sole

The soft bottom of the foot.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v2.1 | Dec 30, 2026, 01:55, [`d65348a`](https://github.com/GrayM8/bob-the-duck/commit/d65348a) | **in use** | Thicker outer ribs, 0.8 instead of 0.5 mm, because v2 gave way too easily: 89 N at 3 mm instead of 62. They are also easier to print. Outside it looks the same. Calculated, none printed yet. |
| v2 | Dec 29, 2026, 23:05, [`bb28118`](https://github.com/GrayM8/bob-the-duck/commit/bb28118) | replaced | Softer when the foot lands. Two thin, nearly straight ribs hold him while he stands and buckle in a landing. It is softer than we meant: about 62 N at 3 mm, not the 95 we first wrote here, because that calculation was too coarse. All calculated, none printed yet. |
| v1.1 | Dec 29, 2026, 21:16, [`9c79125`](https://github.com/GrayM8/bob-the-duck/commit/9c79125) | replaced | Its screws sit deeper, so that their heads never meet the floor. |
| v1 | Dec 29, 2026, 20:02, [`b6128d5`](https://github.com/GrayM8/bob-the-duck/commit/b6128d5) | replaced | Our own, hollow, with three thin bent ribs of soft plastic. It gives way by 3 mm in a hard step, so that the servos' gears get softer hits. Same size and outline as the published one. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The published sole. |

## Wiring

What is joined to what, and the way of every cable. The picture of it is on the front page of the repo.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v6.1 | Dec 31, 2026, 06:57, [`cb51a43`](https://github.com/GrayM8/bob-the-duck/commit/cb51a43) | **in use** | The battery's plug leans, and the wires at the back run round the places where the body's covers push and are screwed on. |
| v6 | Dec 30, 2026, 18:50, [`933f0df`](https://github.com/GrayM8/bob-the-duck/commit/933f0df) | replaced | All wires have a real way now, also the seven thin ones from the motion sensor and the servo board to the computer. The four cables that cross where the head tilts pass each other without touching, and those up the neck no longer go through the collar when he leans his neck far back. None bends too sharply any more. In the wider tray each lasts at least 119,000 looks to both sides, by calculation. |
| v5.7 | Dec 30, 2026, 15:00, [`db81710`](https://github.com/GrayM8/bob-the-duck/commit/db81710) | replaced | The head's last six wires are drawn: both antenna servos' cables, the speaker's, the fan's, and the signals for the eyes and the lamp. The microphones' flat cable lies as a real one can, folded twice. Only the ends of the seven thin wires from the neck are still missing there. The simulator weighs the head's wires one by one now, 26 g in all, where a guess of 20 g stood before. |
| v5.6 | Dec 30, 2026, 14:12, [`7b54fab`](https://github.com/GrayM8/bob-the-duck/commit/7b54fab) | replaced | The three USB cables in the head go round the antennas' servo board at its new place, 8 mm farther back. |
| v5.5 | Dec 30, 2026, 13:18, [`341ea62`](https://github.com/GrayM8/bob-the-duck/commit/341ea62) | replaced | The color camera's flat cable has a way that a real one can take: 300 mm long, folded once, its spare length in loops in front of the computer. The tilt servo's loop runs farther right to stay clear of it, and three thin wires in the head make room for it. |
| v5.4 | Dec 30, 2026, 11:30, [`c4945c5`](https://github.com/GrayM8/bob-the-duck/commit/c4945c5) | replaced | All three USB cables in the head and the microphones' flat cable have a real way, with their plugs. The color camera's flat cable is still open. The USB cables run behind the deck and along the left wall, where the neck's wire tray leaves room. Their plugs at the computer are bare ones, soldered on by hand. The tilt servo's loop is shorter and stays clear of the depth camera's plug. |
| v5.3 | Dec 30, 2026, 11:08, [`a654ce0`](https://github.com/GrayM8/bob-the-duck/commit/a654ce0) | replaced | The battery's plug stands upright on the left, so that its wires bend softly and are half as long. The knee's cable passes under the hip swing servo's without pressing on it. Of 18 wires that bent too sharply, two are left, both in the head. A new check also finds wires that go through each other. |
| v5.2 | Dec 30, 2026, 07:30, [`ac271ef`](https://github.com/GrayM8/bob-the-duck/commit/ac271ef) | replaced | The cables through the hips and to the knees have loops that bend as little as possible at every step, made of wire with thin strands. By calculation they last at least 1,500 hours of walking. Before, the first broke after 2. |
| v5.1 | Dec 30, 2026, 06:58, [`eb9d4d4`](https://github.com/GrayM8/bob-the-duck/commit/eb9d4d4) | replaced | All power wires in the head have real ways too, 13 of them, from the regulator to everything that needs 5 V. USB cables, ribbons and signals in the head come next. |
| v5 | Dec 30, 2026, 05:49, [`7290155`](https://github.com/GrayM8/bob-the-duck/commit/7290155) | replaced | Every wire in the body has a real way around the parts, to power board v3.3 with its own plugs, and one list names all connections of the robot. The two thin cables up the neck and the wires in the head come next. |
| v4 | Dec 30, 2026, 02:15, [`5b82d75`](https://github.com/GrayM8/bob-the-duck/commit/5b82d75) | replaced | The neck's wires have real ways: clear of every part however neck and head move, with one flat loop in the tray for turning. The cables to the nod, turn and tilt servos are made to length. |
| v3.2 | Dec 29, 2026, 22:41, [`1e6fe0b`](https://github.com/GrayM8/bob-the-duck/commit/1e6fe0b) | replaced | Short cables at the hip instead of the 15 cm ones from the servos' boxes, and the knee's cable goes around them, held at every plug. |
| v3.1 | Dec 29, 2026, 21:31, [`555aea8`](https://github.com/GrayM8/bob-the-duck/commit/555aea8) | replaced | The cables to hips and knees run past everything solid, with a loose loop at every joint of the hip. |
| v3 | Dec 29, 2026, 20:55, [`03cc25c`](https://github.com/GrayM8/bob-the-duck/commit/03cc25c) | replaced | Two cables for each leg, one for the three hip servos and one for knee and ankle, with nothing fed from both ends. A loose end would go unnoticed there, and one cable fewer has to bend at hip and knee. |
| v2 | Dec 29, 2026, 17:57, [`4601290`](https://github.com/GrayM8/bob-the-duck/commit/4601290) | replaced | Everything runs to our own power board. Still one chain for each leg, fed from both ends. |
| v1 | Dec 29, 2026, 15:11, [`d270da9`](https://github.com/GrayM8/bob-the-duck/commit/d270da9) | replaced | Loose parts: fuse, connectors, servo adapter and capacitors, each on its own wires. Each leg got its power from both ends. |

## Power board

One small board in place of most loose wiring. Nothing is ordered.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v3.3 | Dec 30, 2026, 03:33, [`61fb4bc`](https://github.com/GrayM8/bob-the-duck/commit/61fb4bc) | **in use** | The servo adapter's socket is another kind now, so no servo cable can be plugged in there by mistake. And a guard on the computer's pins keeps 12 V away from it if the adapter breaks. |
| v3.2 | Dec 30, 2026, 03:14, [`61fb4bc`](https://github.com/GrayM8/bob-the-duck/commit/61fb4bc) | replaced | The servo adapter listens to the computer over three thin wires, because a USB cable doesn't fit through the neck. So its socket gets 12 V, through a small fuse of its own and behind the servos' switch. Nothing has to be soldered on the adapter any more. |
| v3.1 | Dec 30, 2026, 01:35, [`2d4bec9`](https://github.com/GrayM8/bob-the-duck/commit/2d4bec9) | replaced | The timer listens to what the computer sends and no longer to the servos' wire, where servos without power might have drowned out the first message. The key's contacts may be shaken open for a moment. The servos' power comes on more slowly, so that a shorted cable heats its switch less. About $56, or $65 with its main switch. |
| v3 | Dec 29, 2026, 23:04, [`2fc7d15`](https://github.com/GrayM8/bob-the-duck/commit/2fc7d15) | replaced | A simple one with ready-made parts that can be soldered at home. Circuit, layout, price and tests written down. |
| v2.1 | Dec 29, 2026, 20:57, [`10668ce`](https://github.com/GrayM8/bob-the-duck/commit/10668ce) | tried, not used | After the second review: one capacitor back to 47 nF, a ground wire for the neck and other parts to buy if some are sold out. Shelved on December 29 because two boards would cost about $455 (`2fc7d15`). The 3D model still shows it. |
| v2 | Dec 29, 2026, 20:01, [`5c9f524`](https://github.com/GrayM8/bob-the-duck/commit/5c9f524) | replaced | After the first review: a slower start for the servos, a fuse for each servo cable, a timer that notices a frozen program, and the first full layout. |
| v1 | Dec 29, 2026, 16:20, [`84daf6b`](https://github.com/GrayM8/bob-the-duck/commit/84daf6b) | replaced | The circuit. Its shape and the places of its parts followed 48 minutes later (`1b385a1`). |

## Walk

The trained program that moves the legs, `training/walk.onnx`.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v3.2 | Dec 30, 2026, 23:58, [`7b135e2`](https://github.com/GrayM8/bob-the-duck/commit/7b135e2) | **in use** | Hardly falls at edges and is easy on the gears: at home 2 falls in 6.4 hours (v2 14), on four soles 2 in 4 hours (v2 25), 417 hard hits in 10 minutes (v2 4337). Worse at hard shoves: 2.6 of 100 fewer survived, 6.8 on a sole four times as stiff, 7.1 on the plain floor. Up to a fifth more current when he walks slowly. The mean of five states of its training, v32j-6400 to v32k-6600. |
| v3.1 | Dec 30, 2026, 23:58, [`7b135e2`](https://github.com/GrayM8/bob-the-duck/commit/7b135e2) | tried, not used | v3 trained on until it keeps up with v2 at rugs and sills: 45 hard gear hits a minute in the worst direction, v2 648. Not taken: on harder soles it tips sideways over a foot that has just come off an edge, 28 falls in 4 hours on the soles against 25 with v2. It made its training's mistakes at edges visible. In training/tried/. |
| v3 | Dec 30, 2026, 04:49, [`80d32b5`](https://github.com/GrayM8/bob-the-duck/commit/80d32b5) | tried, not used | Trained on springs like sole v2.1: 5 hard gear hits a minute instead of 384, and softer steps. Not taken, because he hangs at rugs and door sills more than twice as often as v2, sometimes steps on the spot when told to go back, and is slow sideways (0.07 for 0.15 m/s). Also 60 hits a minute turning left, a shakier picture (33 for 25 degrees a second) and a drift at 0.30 m/s. In training/tried/. |
| v2 | Dec 29, 2026, 22:36, [`45a3916`](https://github.com/GrayM8/bob-the-duck/commit/45a3916) | replaced | Trained again with the measured servo and with our own head, legs and feet, though still for a robot 370 g lighter than drawn. He sways 3 degrees instead of 18, steps softer, and walking ahead no longer hits the gears hard. The price: 0.27 m/s at most, and he trips over thick rugs more often. |
| v1.1 | Dec 29, 2026, 18:57, [`3717438`](https://github.com/GrayM8/bob-the-duck/commit/3717438) | replaced | The same training, but it never aims at a joint's end stop, to spare the gears. The servos were held to 80 % of their force since `0a62a98`. |
| v1 | Dec 29, 2026, 02:19, [`80cd6d5`](https://github.com/GrayM8/bob-the-duck/commit/80cd6d5) | replaced | Our own, trained on our own body and for 12 V servos. It leaves the head free to look around. Up to 0.5 m/s in simulation, but he swayed 18 degrees from side to side and stepped hard. |
| stock | Dec 28, 2026, 19:09, [`f77c96f`](https://github.com/GrayM8/bob-the-duck/commit/f77c96f) | replaced | The walk published with Open Duck Mini v2. On our body it reached 0.10 m/s. |

## Get-up

The trained program that puts him back on his feet after a fall, `training/getup.onnx`.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v4 | Dec 30, 2026, 16:11, [`a3130f7`](https://github.com/GrayM8/bob-the-duck/commit/a3130f7) | **in use** | Trained on from v3 on springs like his soft sole, moving the same way. There it's up in all of 200 falls, v3 in 187, and needs a second go 11 times, not 52. With the head as heavy as a slicer counted: 196 of 200, 17 second goes. The hardest hit on the floor is 8 % harder, 511 N. **Approved** Dec 30, 2026, 16:11. |
| v3 | Dec 29, 2026, 23:05, [`3e58122`](https://github.com/GrayM8/bob-the-duck/commit/3e58122) | replaced | The finished state of v2's training, with a calmer last part, so that he walks on afterward even with servos that react late: 200 of 200 in the hard test, against 46 of 100 before that part. About 2.4 seconds, 4.1 at worst. The head takes up to 182 N, against 235 with v1. **Approved** Dec 29, 2026, 23:16, [`10cbea3`](https://github.com/GrayM8/bob-the-duck/commit/10cbea3). |
| v2 | Dec 29, 2026, 22:36, [`45a3916`](https://github.com/GrayM8/bob-the-duck/commit/45a3916) | replaced | Trained again with the measured servo and the weight of our own head and legs, and gentler: hard knocks, jerks and loads on the gears cost more. It keeps to the rules for how far head and legs may bend. An unfinished state. |
| v1.1 | Dec 29, 2026, 17:08, [`0a62a98`](https://github.com/GrayM8/bob-the-duck/commit/0a62a98) | replaced | The same training with 60 % of the servos' force. It works as often as with 80 % and takes at most 8 A instead of 12. |
| v1 | Dec 29, 2026, 11:36, [`801340e`](https://github.com/GrayM8/bob-the-duck/commit/801340e) | replaced | The first one. In simulation it got up from all 500 test falls, in about 2 seconds. He props himself on his forehead and swings up. |

## Head steadying

How the neck keeps the head calm while he walks, `robot/steady.py`.

| Version | Made | State | What changed and why |
|---|---|---|---|
| v4.1 | Dec 30, 2026, 04:39, [`804e475`](https://github.com/GrayM8/bob-the-duck/commit/804e475) | **in use** | It also takes out a lean forward or back that stays, within about 2 seconds, so that he looks straight ahead however the walk holds his body. With walk v2 that is up to 5 degrees, when he walks backward. Against the sway it works as in v4. |
| v4 | Dec 29, 2026, 22:19, [`7a2fb03`](https://github.com/GrayM8/bob-the-duck/commit/7a2fb03) | replaced | Only a little: the head leans about 70 % as far as the body. Walk v2 hardly sways, and more would look stiff. The easing off from v3.1 wasn't needed any more and is gone. |
| v3.1 | Dec 29, 2026, 20:50, [`9ddcfc1`](https://github.com/GrayM8/bob-the-duck/commit/9ddcfc1) | replaced | He notices when his head leans less than it should, and eases off by himself. |
| v3 | Dec 29, 2026, 19:40, [`6e1b16c`](https://github.com/GrayM8/bob-the-duck/commit/6e1b16c) | replaced | The head leans with the body, about 40 % as far, and never the other way, because that looks odd. |
| v2 | Dec 29, 2026, 18:20, [`7f3f81a`](https://github.com/GrayM8/bob-the-duck/commit/7f3f81a) | replaced | One short formula for the robot and the simulator, made to keep the head as level as possible. |
| v1 | Dec 29, 2026, 13:57, [`e1b0372`](https://github.com/GrayM8/bob-the-duck/commit/e1b0372) | tried, not used | A simple test in the simulator that kept the head level. It cut the sway from 19 to about 3 degrees and never ran on the robot's own program. |

## Power button

The key on his back that turns him on and off, with its switch, its light and what holds them.

| v1 |
|---|
| ![Power button v1](versions/power-button-v1.jpg) |

| Version | Made | State | What changed and why |
|---|---|---|---|
| v1.2 | Dec 31, 2026, 06:58, [`c01e9e0`](https://github.com/GrayM8/bob-the-duck/commit/c01e9e0) | **in use** | Its housing is 1.5 mm shorter in front, so that the tail's wall can bend in without touching it. |
| v1.1 | Dec 30, 2026, 04:28, [`3b7956f`](https://github.com/GrayM8/bob-the-duck/commit/3b7956f) | replaced | The housing sits 0.2 mm further in and the LED has more room in its hole, so that parts that come out a little too big still fit. |
| v1 | Dec 30, 2026, 02:55, [`580c5f3`](https://github.com/GrayM8/bob-the-duck/commit/580c5f3) | replaced | A small black key, 11 x 7 mm with cut corners, flush with the back while he is on, and a slit of light over it. It stays in when pressed, sits in its own guide, and can't fall out. **Approved** Dec 30, 2026, 00:04, [`29e85db`](https://github.com/GrayM8/bob-the-duck/commit/29e85db): The look. |
