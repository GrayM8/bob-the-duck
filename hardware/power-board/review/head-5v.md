# The head: antenna servos and 5 volts

Two open points, solved with bought parts and two little boards, soldered by hand on half a hole board each. Nothing here has been tried.

## Antenna servos: take the Feetech SCS0009

| | ROBOTIS XL330-M077-T | **Feetech SCS0009** (Waveshare sells it as SC09) | TowerPro SG92R |
|---|---|---|---|
| Price, stock | $27.49, [sold out](https://www.robotis.us/dynamixel-xl330-m077-t), $54 elsewhere | **$9**, [Waveshare](https://www.waveshare.com/sc09-servo.htm), [Seeed](https://www.seeedstudio.com/Feetech-SCS0009-Servo-p-6535.html) | about $5, everywhere |
| Talks by | one data wire, Dynamixel language | one data wire, almost the leg servos' language | pulses |
| Needs in the head | an adapter that speaks both ways on one wire, such as ROBOTIS's U2D2 (price not checked) | Waveshare's adapter, **$4.99**, the one we know from the legs | two of the Pi's pins, 12 and 13 |
| Reports its angle, load, heat | yes | yes | no |
| Somebody bends an antenna | current limit, shuts off | force limit, lets go after a set time | pushes until it burns, up to about 0.7 A |
| Current when blocked, 5 V | 1.47 A | 0.8 A | about 0.7 A, not in its data |
| Shake | fine steps | steps of 0.3 degrees, stays put between them | none from the Pi 5 if its hardware pulse pins are used, but it hums at rest |
| Gears, angle sensor | plastic, magnetic | copper and steel, a carbon track: 100,000 turns | plastic, a carbon track |
| Noise | loud when fast, from recordings | 40 to 45 dB at 30 cm, says Feetech | not known |

Facts: [ROBOTIS's manual](https://emanual.robotis.com/docs/en/dxl/x/xl330-m077/), [Feetech's data sheet](https://files.seeedstudio.com/products/Feetech/SCS0009-Specifications.pdf).

**Why:** a third of the price, in stock, and it gives way when a child bends an antenna. It is proven in this size: Pollen's [Amazing Hand](https://github.com/pollen-robotics/AmazingHand) runs eight of them on 5 V with the same kind of adapter.

**Limits to set once in each:** register 16, highest force, 50 percent. Registers 37 to 39: let go to 20 percent after 1 s of pushing.

**Watch out**
- It stands 7.4 V. Its plug also fits the neck's and legs' 12 V cables, which would kill it. Worse: a neck cable in the antenna adapter puts 12 V on the Pi's 5 V. So both sockets of the adapter hold the antennas' cables, and the free socket of the last neck servo gets a blank plug, glued in.
- Its numbers have the high byte first, the leg servos the low byte. The program must know which is which. Never put both kinds on one wire.
- It is 23 x 12 x 25 mm, the XL330 20 x 34 x 26. The head has mounts for it and for the adapter (42 x 33 x 13 mm) since head v4.2. It takes the Pi's last USB socket.

If the head should not change: keep the XL330 and wait for stock.

**To buy**

| What | How many | USD each |
|---|---|---|
| [Feetech SCS0009, sold as Waveshare SC09](https://www.waveshare.com/sc09-servo.htm) | 2 | 9.00 |
| [Waveshare Bus Servo Adapter (A)](https://www.waveshare.com/bus-servo-adapter-a.htm) and a short cable from USB-A to its USB plug | 1 | 4.99 + *5* |
| Blank plug: Molex 50-37-5033, empty, for the last neck servo's free socket | 1 | [0.13](https://www.digikey.com/en/products/detail/molex/0050375033/280419) |
| WAGO 221-415 lever connector | 2 | 1.13 |
| Resettable fuse, Littelfuse RUEF110 | 1 | *0.60* |
| Capacitor, 470 uF, 10 V | 1 | *0.70* |
| Diode 1N5817, one for each eye | 2 | 0.39 |
| Pin guard: 2 diodes BAT85, resistors 100 ohm, 470 ohm and 1 k, socket with 2 x 10 holes | 1 | *2* |
| Plug with crimp contacts for the Pi's pins 1 to 14, 2 x 7 | 1 | *1.50* |
| **In all, without wire** | | **about 36** |

*Italic = my guess or a price seen in a search.* Two XL330 alone would be $55.

## 5 volts: who gets how much

Pololu D36V50F5, 5.5 A. All in amps at 5 V.

| Load | Usual | Most | Fed through |
|---|---|---|---|
| Raspberry Pi 5 with its fan | 1.0 | 1.8 | pins 2 and 4, ground 6 and 14 |
| Depth camera | 0.3 | 0.35 | the Pi's USB |
| Hearing board and speaker | 0.25 | 0.8 | its own 5 V plug |
| Two eyes | 0.2 | 0.3 | a 1N5817 diode each |
| Headlamp | 0 | 0.32 | transistor and 5.6 ohm, 2 W |
| Pin guard's 100 ohm | 0.03 | 0.03 | the Pi's 3.3 V |
| Two antenna servos, blocked | 0.05 | 1.6 | fuse, servo board's screw terminal |
| **All** | **1.8** | **5.2** | |

It fits even with both antennas blocked. With XL330s it would be 6.5 A and wouldn't. With the force limit, the antennas stay under 0.8 A.

**How the wires split.** The regulator has two 5 V holes, 1.0 mm wide, so 20 AWG is the thickest that fits. We take 22 AWG: it is enough, and the rest of the robot uses it too.
1. **First hole: only the Pi**, 22 AWG, 240 mm. Each wire ends in two short, equally long pieces, one for each contact: pins 2 and 4, and pins 6 and 14. At 2.2 A it loses about 55 mV there and back.
2. **Second hole: everything else**, 22 AWG, 270 mm, to a pair of WAGO 221-415 lever connectors, one for 5 V and one for ground. From there 24 AWG to the hearing board and 22 AWG to the head's little board.

### What could sleep

Worked out on December 31, 2026. Nothing is measured on our parts. The minutes are what one charge lasts longer, by [`empty.py`](../../power-board-v3/empty.py): on a mixed day with 40 % standing (about 73 minutes), and when he only stands (about 100).

| Part | Takes | What could sleep | W less | Minutes: day, standing | What he loses | Do it? |
|---|---|---|---|---|---|---|
| Depth camera | [1.6 W](https://www.realsenseai.com/wp-content/uploads/2026/02/D421-Datasheet-v1.4.pdf) | Its infrared dots, and the work on the map, after 10 s of standing | *0.8* | 1, 6 | The first step comes 0.25 s later, simulated | **Done** |
| | | The whole camera while he stands | *1.3* | 2, 10 | The first step comes up to 2 s later: that's what the maker's own tests allow until the first picture. On some computers [every second start fails](https://github.com/realsenseai/librealsense/issues/15424) | No |
| Hearing board with amplifier | *1.25 W* | All of it, by leaving its plug out | *1.25* | 5, 10 | Nothing, as long as his program can't hear or speak | **Yes, until then** |
| | | The amplifier alone while he is silent, if one of the board's pins switches it, which its maker doesn't say | *0.1* | 0.4, 0.7 | Perhaps a click | With the sound program |
| Both eyes | *1.0 W* | Their chips at 80 instead of 240 MHz with the radio off ([data sheet](https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf): at least 22 mA at rest instead of 66 busy), black around the eye, half as bright | *0.4* | 2, 3 | Nothing in a room, a paler eye in the sun | With the eyes' program |
| Computer | *5 W* | Unused cores | *0* | 0 | They sleep by themselves | No |
| | | A lower clock | *0.3* | 1, 2 | His round takes longer, and it is tight already | No |
| | | Wi-Fi's power saving | *0.1* | 0.4, 0.7 | Commands arrive late, also Stop | No, it has to be off |
| | | All of it ([preview](https://www.raspberrypi.com/news/suspend-to-ram-comes-to-ras), 0.4 W) | *4.6* while he stands | 8, 47 | Nobody watches his servos, and only his button or a set time wakes him | No |
| Fan | [0.1 W](https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/) | Nothing, it runs by itself when the computer gets warm | 0 | 0 | | No |
| Color camera | | Is only on while somebody watches | | | | Done before |
| 14 servos | 3.3 to 4.7 W | Nothing: we found no setting that makes them take less | 0 | 0 | | No |

*Italic = my guess or calculated from a guess.*

- **A busy core** of the computer takes about 1.8 W: Raspberry Pi [measured](https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/) 3.1 W at rest and 10.1 with all four working. So sparing it work helps more than any setting.
- **The servos'** 4.7 W come from 30 mA each, a [dealer's number](https://www.dfrobot.com/product-2962.html). Feetech's own sheets for [two](https://akizukidenshi.com/goodsaffix/ST-3215-C046%20SEPC.pdf) [relatives](https://akizukidenshi.com/goodsaffix/ST-3215-C044%20SEPC.pdf) say 21 mA, the same at 6 and at 7.4 V. With that he lasts 5 minutes longer on a mixed day. It is their small computer and angle sensor, which run on with the force off too.
- **The regulator** is better than we calculate with: 93 % by [its maker's curve](https://www.pololu.com/product/4091) instead of 88. That's 2 minutes more on a mixed day, for nothing.
- **To decide some day:** a transistor in the 5 V of the hearing board and the eyes, so that his computer can switch both off. They stay on now even when it is off.

**The head's little board** holds what would otherwise hang loose in the wires: the antennas' fuse and capacitor, a diode for each eye, the lamp's resistor and transistor. [How to solder it](../../model/head_board.png). From it 22 AWG go to the antennas' servo board, three wires of 28 AWG to each eye (the thickest its plug takes) and a plug to the lamp.

**The hearing board** takes 5 V only through its 4-pin JST plug or its USB-C. The green terminal wants 12 V and stays empty. So one plug carries 5 V and ground from the lever connectors, and the two data wires and ground of the Pi's USB cable. The 5 V wire of that cable is cut off: the Pi and the regulator must not feed each other there. Seeed says it needs no 5 V from USB to be found.

**So the Pi's 5 V stays up.** It slows down below 4.63 V.
- The antennas' branch goes through a resettable fuse, Littelfuse RUEF110 (holds 1.1 A, opens at 2.2 A, 0.07 to 0.17 ohm), then a 470 uF, 10 V capacitor. A short there can't hold the 5 V down for longer than a few seconds.
- The speaker shares no wire with the Pi, only the regulator.
- Set `PSU_MAX_CURRENT=5000` once, or the Pi limits its USB sockets to 0.6 A in all. Never power it through its own USB-C at the same time.

**Plugs that can't be swapped.** The Pi's pins 1 to 14 (5 V, ground, sensor cable, eyes, lamp) go into one 2 x 7 housing at the end of the pin row, so nothing can shift by a pin. [robot/pins.toml](../../../robot/pins.toml) lists every pin. The hearing board, the eyes and the lamp have plugs of their own shape. The antennas' 5 V sits in a screw terminal.

**The pin guard** sits on pins 17 to 36. The servos' data comes up the neck there, and a crushed cable could bring 12.6 V. The Pi's pins stand 3.8 V. So there are 470 ohm in the wire to pin 32, 1 k in the one to pin 33, a BAT85 diode from each of these pins to 3.3 V, and 100 ohm from 3.3 V to ground. Both wires at 12.6 V bring 28 mA, and the 100 ohm take 33. [How to solder it](../../model/pin_guard.png).

## The three USB cables

All three are thin USB 2 cables, the depth camera's too. Our program takes 480 x 270 at 15 pictures a second, about 4 MB/s.

**Not certain yet: whether the depth camera, a RealSense D421, works over USB 2.** The [data sheet of its family](https://www.realsenseai.com/wp-content/uploads/2026/03/RealSense-D400-Series-Datasheet-Mar-2026.pdf) gives up to 60 of these pictures a second over USB 2 for the D410 to D435, but says that the D436 can't do USB 2 at all. The [D421's own](https://www.realsenseai.com/wp-content/uploads/2026/02/D421-Datasheet-v1.4.pdf) doesn't mention it. It gets no test of its own: we find out when he is put together. If the camera signs off or shows nothing, it gets the other cable, plan B below.

**Why not bought cables:** behind the computer's sockets there are 28 mm up to the regulator. A straight plug and the first bend of its cable need almost 50, and an angled plug runs into the regulator's wires, the roof or the shell. So each cable gets a bare plug, soldered on by hand, and leaves it sideways: it lies across the solder tails. That stands out 12 mm and needs no bend behind it.

| To | The other end | Bought as |
|---|---|---|
| Antennas' servo board | its own straight USB-C plug | [4XEM 4XUSBCUSB2A3](https://cdn.shopify.com/s/files/1/0729/6876/5722/files/4XUSBCUSB2A3_DATA_SHEET.pdf), USB-A to C, 91 cm, 3.5 mm thick, USB 2. Cut off the USB-A end |
| Depth camera | its own angled USB-C plug | [StarTech USB2AC1MR](https://www.markertek.com/Attachments/Specifications/STARTECH/USB2AC1MR-Specifications.pdf), USB-A to angled C, 1 m, USB 2. Cut off the USB-A end |
| Hearing board | its locking plug, only data and ground | what is left of the first cable |

**How they run:** up behind the computer, to the left behind the deck, down to the floor and along the left wall. The depth camera's comes to its plug from the left. The antennas' goes past its board, turns up in front and comes back to its plug. The shorter way under the deck is taken: the neck's wire tray swings through there. Four ties hold them, two through the small holes in the bearing holder and two round the low blocks on the floor. [cables.md](../../model/cables.md) has the lengths.

**Plan B, if the camera needs USB 3:** the same kind of cable with nine wires instead of four. Nothing printed changes, and the computer stays where it is.
- Cable: [Newnex U3S7AS1CR5-010](https://newnex.com/documents/U3S7AS1CR5-010.PDF), 1 m, 3.2 mm thick. Its 30 cm version costs $39 and is too short. Its angled USB-C plug is bigger, 34.5 x 15.5 x 6.5 mm, and the room for that is kept free. The camera's cable is drawn 3.5 mm thick, so this one fits its way.
- Plug at the computer: a bare one with nine contacts, such as [L-com USBCN3-A](https://www.l-com.com/usb-type-a-3.0-connector-male-plug-solder-type-single-usbcn3-a), $4.25. We haven't seen its length. The low USB 2 plug takes 10 of the 28 mm.
- It has to go into one of the two blue sockets. We think they are the pair farther from the pins, but Raspberry Pi's drawing doesn't say.
- The risk: nine joints by hand at 5 Gbit/s. Keep each twisted pair twisted up to its joint.

The bare plugs are [Adafruit 1827](https://www.adafruit.com/product/1827). Solder red to pin 1, white to 2, green to 3 and black to 4, but measure first which wire is which: not every maker keeps to these colors. Keep the white and green wires twisted up to the last centimeter, and the cables away from the regulator's coil. Then a drop of hot glue over the joints and shrink tube over everything.

## The two flat cables

- **Color camera:** Raspberry Pi's cable with 15 contacts at the camera and 22 at the computer, 300 mm. The one in the camera's box is 150 mm, and 200 mm don't reach either: the shortest way that touches nothing is about 200 mm from socket to socket. The spare 80 mm lie in five loose layers in the free corner in front of the computer. Look at the camera's socket before ordering: if it has 22 contacts, the cable needs 22 at both ends. It's folded once, 64 mm from its wide end, and then left alone. It comes out the right way round: we followed the edge with contact 1 from the camera's socket to the computer's, by [Raspberry Pi's own description](https://www.raspberrypi.com/documentation/accessories/camera.html).
- **Microphones:** 24 contacts, 0.5 mm apart, 50 mm long. The one in the box is 200 mm long, and there is no room to put the rest away. Buy the short one after a look at that one: the contacts have to be on the same sides.

**If the computer restarts by itself or gets slow:** `vcgencmd get_throttled` says whether its 5 V sagged. It has to be 0.
