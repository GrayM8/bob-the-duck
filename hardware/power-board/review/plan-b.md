# Plan B: walk without the power board

![Plate with the bought parts](plan-b.png)

If the board is late or fails, these bought parts on one printed plate take over. The plate goes on the board's four holes. All five servo cables and the head's cable stay as they are. Only the tail gets new, thicker wires. It has not been built, and the plate still has to be drawn.

**Room:** 76 x 40 mm. In the model, the space there is empty from the mount up to 14 mm above it (checked in the new body, nothing closer than that on either side). The adapter with its plugs is about 13 mm tall, so it fits, barely. Its USB cable needs a plug that bends to the side.

**Order of work:** screw the plate down first. The adapter and the small soldered board go on top and hide the screws.

| Part | Number | Price |
|---|---|---|
| Servo adapter | Waveshare Bus Servo Adapter (A), 42 x 33 mm | $4.99 |
| Fuse holder in the wire, with a 10 A MINI fuse | Littelfuse 0FHM0003ZXJS and 0297010 | $7.36 |
| Board with holes every 2.54 mm, cut to 30 x 38 mm | any | $3 |
| 5 servo sockets | Molex 22-03-5035 | $2 |
| 5 slow 4 A fuses with wire ends, one for each socket's 12 V | Littelfuse 0473004 | $5 |
| 5 resistors 330 ohm, 1/2 W, one for each socket's data | any | $0.50 |
| Capacitor 1,000 uF, 25 V, lying down | Panasonic EEU-FR1E102 | $0.80 |
| Spike absorber, band to plus | 1.5KE15A | $0.70 |
| Plug for the head's cable | Molex Micro-Fit 43020-0401 with 4 contacts 43031-0007 | $2 |
| XT30 plug pair, 18 AWG wire, printed plate | as in the robot | $4 |

About $30. The slide switch (Pololu 2815), the jack and the charger are the robot's own.

**On the soldered board:** two bare 18 AWG wires run along its underside, one for plus and one for ground. Each socket's V goes through its fuse to plus, its G straight to ground, its S through its resistor to one data wire. That wire goes to the S pin of the adapter.

## What it can't do

- **The computer can't cut the servos' power.** If the program freezes or goes wild, only the slide switch stops Bob. Keep a hand on it, or hold him by a strap.
- **No quick cut-off in a short.** The fuse needs up to a second at 15 A, and the battery's own protection has to do the rest.
- **Charging isn't guarded.** A wrong charger goes straight to the battery. Use only the 12.6 V, 2 A one.
- **The battery's current isn't measured.** The servos still report their voltage.
- The switch turns the head and the servos off together.
