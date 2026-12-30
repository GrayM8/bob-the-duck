# The head: antenna servos and 5 volts

Two open points, solved with bought parts. No second board of our own is needed. Nothing here has been tried.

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
| Resettable fuse, Littelfuse 60R110XU | 1 | *0.80* |
| Capacitor, 470 uF, 10 V | 1 | *0.40* |
| Diode 1N5817, one for each eye | 2 | 0.39 |
| Socket housings with crimp contacts for the Pi's pins: 2 x 7 for 1 to 14, and 2 x 2 for 31 to 34 | 1 each | *2* |
| **In all, without wire** | | **about 34.50** |

*Italic = my guess or a price seen in a search.* Two XL330 alone would be $55.

## 5 volts: who gets how much

Pololu D36V50F5, 5.5 A. All in amps at 5 V.

| Load | Usual | Most | Fed through |
|---|---|---|---|
| Raspberry Pi 5 with its fan | 1.0 | 1.8 | pins 2 and 4, ground 6 and 14 |
| Depth camera | 0.3 | 0.35 | the Pi's USB |
| Hearing board and speaker | 0.25 | 0.8 | its own 5 V plug |
| Two eyes | 0.2 | 0.3 | a 1N5817 diode each |
| Headlamp | 0 | 0.32 | transistor and 5.6 ohm |
| Two antenna servos, blocked | 0.05 | 1.6 | fuse, adapter's screw terminal |
| **All** | **1.8** | **5.2** | |

It fits even with both antennas blocked. With XL330s it would be 6.5 A and wouldn't. With the force limit, the antennas stay under 0.8 A.

**How the wires split.** The regulator has two 5 V holes, 1.0 mm wide, so 20 AWG is the thickest that fits. 22 AWG is enough and spares us an order at another shop.
1. **First hole: only the Pi**, 22 AWG, 100 mm, split at the end into pins 2 and 4. At 2.2 A it loses 23 mV.
2. **Second hole: everything else**, 22 AWG to a pair of WAGO 221-415 lever connectors, one for 5 V and one for ground. From there 24 AWG to the hearing board, the eyes and the lamp, and 22 AWG to the antennas.

**So the Pi's 5 V stays up.** It slows down below 4.63 V.
- The antennas' branch goes through a resettable fuse, Littelfuse 60R110XU (holds 1.1 A, opens at 2.2 A), then a 470 uF, 10 V capacitor at the adapter. A short there can't hold the 5 V down for longer than a few seconds.
- The speaker shares no wire with the Pi, only the regulator.
- Set `PSU_MAX_CURRENT=5000` once, or the Pi limits its USB sockets to 0.6 A in all. Never power it through its own USB-C at the same time.

**Plugs that can't be swapped.** The Pi's pins 1 to 14 (5 V, ground, sensor cable, eyes, lamp) go into one 2 x 7 housing at the end of the pin row, so nothing can shift by a pin. The servos' three wires go into a 2 x 2 housing on pins 31 to 34, where a shifted plug meets no power. [robot/pins.toml](../../../robot/pins.toml) lists every pin. The hearing board and the eyes have plugs of their own shape. The lamp is soldered. The antennas' 5 V sits in a screw terminal.

**To measure:** everything on, both antennas held still by hand, speaker loud. `vcgencmd get_throttled` must stay 0, and the 5 V at the Pi's pins above 4.8 V.
