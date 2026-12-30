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

**The head's little board** holds what would otherwise hang loose in the wires: the antennas' fuse and capacitor, a diode for each eye, the lamp's resistor and transistor. [How to solder it](../../model/head_board.png). From it 22 AWG go to the antennas' servo board, three wires of 28 AWG to each eye (the thickest its plug takes) and a plug to the lamp.

**The hearing board** takes 5 V only through its 4-pin JST plug or its USB-C. The green terminal wants 12 V and stays empty. So one plug carries 5 V and ground from the lever connectors, and the two data wires and ground of the Pi's USB cable. The 5 V wire of that cable is cut off: the Pi and the regulator must not feed each other there. Seeed says it needs no 5 V from USB to be found.

**So the Pi's 5 V stays up.** It slows down below 4.63 V.
- The antennas' branch goes through a resettable fuse, Littelfuse RUEF110 (holds 1.1 A, opens at 2.2 A, 0.07 to 0.17 ohm), then a 470 uF, 10 V capacitor. A short there can't hold the 5 V down for longer than a few seconds.
- The speaker shares no wire with the Pi, only the regulator.
- Set `PSU_MAX_CURRENT=5000` once, or the Pi limits its USB sockets to 0.6 A in all. Never power it through its own USB-C at the same time.

**Plugs that can't be swapped.** The Pi's pins 1 to 14 (5 V, ground, sensor cable, eyes, lamp) go into one 2 x 7 housing at the end of the pin row, so nothing can shift by a pin. [robot/pins.toml](../../../robot/pins.toml) lists every pin. The hearing board, the eyes and the lamp have plugs of their own shape. The antennas' 5 V sits in a screw terminal.

**The pin guard** sits on pins 17 to 36. The servos' data comes up the neck there, and a crushed cable could bring 12.6 V. The Pi's pins stand 3.8 V. So there are 470 ohm in the wire to pin 32, 1 k in the one to pin 33, a BAT85 diode from each of these pins to 3.3 V, and 100 ohm from 3.3 V to ground. Both wires at 12.6 V bring 28 mA, and the 100 ohm take 33. [How to solder it](../../model/pin_guard.png).

**To measure:** everything on, both antennas held still by hand, speaker loud. `vcgencmd get_throttled` must stay 0, and the 5 V at the Pi's pins above 4.8 V.
