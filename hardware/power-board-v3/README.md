# Power board v3

A simple board, 84 x 44 mm, that shares out Bob's power. Every part has wire legs or is a ready-made module, so a careful beginner can solder it at home. **Nothing is built or ordered yet, and it may not drive the robot before the tests below are done.**

![The finished board, drawn](handout/board.png)

![What the board does](blocks.png)

- **Shares out the power:** battery in, head, two cables for each leg, neck.
- **Protects:** a 7.5 A main fuse, a 4 A fuse for each servo cable, a block against a battery plugged in backward and against wrong chargers, a spike absorber.
- **Lets the computer cut the servos' power, by going silent.** They only have power while the computer sends messages. Program frozen, crashed or cable out: off within 0.7 s.
- **Has a second way to cut them:** the key on Bob's back is two switches in one. One half works the main switch, the other feeds the timer behind the servos' own switch. Letting go of either half is enough. If a hard step shakes a contact open, both hold on for about 0.02 s.

**About $56 for one robot, or $65 with the main switch board:** [prices.md](prices.md) has the parts, links and guesses, how to buy the boards, and what it would cost assembled.

An engineer who reviews it gets [handout/](handout/), or all of it as [handout.zip](handout.zip). What the robot's program has to do: [robot/power_board.toml](../../robot/power_board.toml).

## What could hurt, and what stands against it

Worst first. Nothing here has been tested.

| What happens | What stands against it | What remains |
|---|---|---|
| **Fire:** the battery's wires rub through before the fuse | Only 12 cm of wire, in a sleeve, under a cable tie. The battery's own protection | **The weakest spot.** Look at these wires whenever he's open. Never leave him alone with the battery in |
| **Fire:** a short on the board or in the tail | The 7.5 A fuse | Nothing known |
| **Fire:** a servo cable gets pinched | Its 4 A fuse, after about 2 ms. The main fuse and the head stay on | A half short below 4 A: no fuse sees it |
| **Fire:** a servo jams | Each servo limits itself. The program lets go above 6 A in all. All 14 stuck: the main fuse opens within 5 s | One jammed servo takes 0.9 to 1.4 A, which no fuse sees. If its own limit fails, it gets hot |
| **Fire:** a charger with the wrong voltage, or backward | 15 V or more and backward chargers up to 24 V are blocked | 13 to 14.7 V may get through. Then the battery's own protection has to stop it. Use only the 12.6 V charger |
| **Fire:** the battery while charging | Its own protection | Stay in the room, on a surface that doesn't burn |
| **A person:** the program goes wild and keeps sending | The key on his back, or the battery's plug | **The board can't notice this.** So he hangs on a strap or a stand in all first tests, with a hand at the key |
| **A person:** the main switch board fails and stays on | The key's other half still cuts the servos | The head stays on: pull the battery's plug. That is the only sure "off" |
| **A person:** he jerks when the power returns | The program wakes the servos limp and slowly, see power_board.toml | A mistake in the program. Test 6 checks it |
| **The robot:** he falls because the servos lost power | | It comes with every way of cutting them |
| **The robot:** a servo cable's 12 V touches the data wire | A resistor for each cable | That cable's servos may die, and the adapter |

**Rules:**
1. Pull the battery's plug for storage and before touching the board. The key leaves the fuse and the charging side live.
2. Never power the head's computer through its own USB-C while the board feeds it.
3. Slider on the Pololu board: always OFF. On ON the key wouldn't switch off the head.
4. Charge only with the 12.6 V, 2 A charger. The diode against wrong plugs takes a little voltage, so he fills to about 90 percent. That costs around 10 of his 90 to 100 minutes of walking, and the battery lasts longer for it.

## What it can't do that the shelved board could

[Board v2.1](../power-board/) would have cost about $455 for two, assembled in China.

| Missing | Does it matter? |
|---|---|
| Measuring the battery's current, and an alarm for a leak | Slightly. A damaged cable that lets less than 4 A through isn't noticed. The servos' own readings give volts and amps |
| Cutting a short within microseconds, by itself, again and again | No danger. A fuse opens instead and has to be changed |
| Telling the program whether the servos have power | No. It notices from their answers |
| Cutting the servos at once by a wire from the computer | Slightly. It tells them to go limp, which works at once, and the power follows after 0.3 to 0.7 s |
| A data driver for each leg and the neck | Unknown. All 14 share one wire, as with any bought adapter. Test 5 decides |

## Which servos are silent? A blown fuse

A blown 4 A fuse silences a whole plug at once: three servos of a hip, two of a knee, or the four of the neck. The page then says, for example, "No answer from left knee and left ankle. Check the left knee plug on the power board." If the plug is fine, it's the fuse: F3 left hip, F4 left knee, F5 right hip, F6 right knee, F7 neck.

A fuse blows for a reason, so look for the damaged cable first. Then: battery out, heat one end, pull it up, then the other, and solder in one of the three spares. They lie flat and free on top for this.

## Building it

Solder the low parts first. Printed on the board: a name beside each part, a + for the capacitors, and an A where a diode's bent wire goes (its band is at the round end). Four names didn't fit: R11 is between R10 and C7, R14 between R13 and Q2, R16 between the ground wire and R8, R19 behind R18. The [layout drawing](handout/layout.pdf) shows them all.

1. Resistors, the small diodes D3 and D5, the ceramic capacitors, F2.
2. U2 with its notch to the back. Q2, Q4 and U3 as printed.
3. The five 4 A fuses, 1 mm above the board, so that a cutter fits under them.
4. Servo sockets, the small TX socket J12, tail and head sockets, fuse holder, D4 (its short leg to the square pad).
5. Q1 lies on its back on the bare copper. Bend its legs 4 mm from the body, hold it with the nylon screw, then solder its legs and the tab's front edge. The tab carries the servos' voltage, so no metal screw.
6. Q3 stands upright, D1 and D2 too. C5, C9, C1 and C2 last.
7. The 2815: set its slider to OFF first. Solder the two rows of pins and four bits of 1 mm copper wire in the big holes. It stands 2.5 mm above the board.
8. The battery's wires, with the fuse out: into the pads from above, then straight back over the edge, under the cable tie.
9. The neck's ground wire: down through the bare hole behind J10, then up into its pad from below.
10. **On the bought adapter,** the yellow caps stay on B (USB). With them there, its TX pin is cut off from the USB chip, so solder one small bridge on its underside: find the yellow cap's pin column that beeps with the TX pin on a meter, and join that column's A pin with the middle one. Then plug J12's cable onto TX and GND: red to TX. The board's timer listens there.

## Tests

Only those that decide something. Costs are guesses.

| | Test | It decides | Cost |
|---|---|---|---|
| **1** | **Before ordering boards.** Breadboard: adapter with its bridge, U2 with U3, R10 to R12, R21, C5 to C8, a light on U2 pin 13. A 9 V block feeds U3. Send pings, stop them, send them again, then take the 9 V off | Does the timer work as drawn? The light must stay on with the pings, go 0.3 to 0.7 s after the last one, and go when the 9 V go although the pings carry on | $8 for a breadboard, the rest is on the list |
| **2** | The finished board, no servos, a 12 V, 21 W car bulb in the battery's plus wire. Key in, then pings, then stop them | The bulb stays dark: no short. The head socket has 12 V with the key in. "SERVOS ON" comes with the pings and goes 0.3 to 0.7 s after the last one. Use two clip wires in place of the key: taking off either one must turn that light off | $4 |
| **3** | The bulb where the battery goes, the key's wires open. First the 12.6 V charger, then a 9 V block in series with it, then the charger backward | The bulb lights up only with the 12.6 V charger alone, and stays fully dark otherwise | $3 |
| **4** | All 14 servos, limp, on the real battery. Switch on 20 times | Do they start each time, without the main fuse opening? | 0 |
| **5** | 10,000 pings to all 14 at 1 Mbit/s, then again while he walks on a stand | Under 1 wrong answer in 10,000? If not, more adapters are needed, one for each leg | 0 |
| **6** | On a strap, holding a pose: freeze the program for 2 s (`kill -STOP`, then `-CONT`), while somebody bends a knee | The light must go out although the motors are noisy, and nothing may jerk when it comes back | 0 |
| **7** | Meter on 10 A in the battery's wire, on a stand. Compare it with the servos' own readings, then log those while he walks and gets up | Is the 7.5 A fuse right? Above 7.5 A for a second, or above 9 A for 0.1 s: take a 10 A one, and lower the program's limit | 0 with the meter |
| **8** | 10 minutes of walking, then an hour of charging, shell closed. Measure F1, Q1, U1 and D2 right after | Walking under 70 C, charging under 100 C. Hotter: charge with 1 A | $15 for a thermometer without contact |

How far the ground rises at the far servos is tested as described in [the shelved board's page](../power-board/README.md#order-of-tests), part 5. If a leg needs an extra ground wire, it goes into the neck's ground pad, J10.

**Will it work the first time?** My guess: about 70 percent as it is, about 90 percent after a small repair by hand (another resistor, a wire), and 10 percent that a new board is needed. The biggest doubts are test 5 and that nobody has soldered this board before.

## Numbers

*Calculated* with [simulate.py](simulate.py) and [drops.py](drops.py), 45 C air:

- **Switching on:** the servos' supply rises within 0.04 to 0.09 s after a wait of 0.07 s, with 4 A at most, even with 1000 uF in each servo.
- **A shorted servo cable:** 32 A at most, its fuse opens after 2 to 50 ms, and at most 4 percent of what the main fuse can take is used up. Switched on into a short: 0.18 s, and Q1 gets 34 degrees warmer inside.
- **All servos stuck (12 A or more):** the 7.5 A fuse opens within 5 s, Q1 at 57 C. With a 10 A fuse it could take minutes, and Q1 would be at 164 C after one. That's why it's 7.5 A.
- **Highest currents in simulation, with 2.7 A for the head:** 10.2 A for 20 ms, 9.2 A for 0.1 s, 6.5 A for 1 s, 4.6 A in the mean while getting up. The fuse carries 8.25 A for hours, and 10.1 A for at least 0.75 s.
- **Volts lost on the board** at 7 A: under 0.05 V in the copper.
- **The timer hears every message:** at least 2.9 V arrive where 2.0 are enough, and each message has a pause ten times as long as the timer needs. Servos without power can't disturb it, because J12 takes the signal off before their wire. (Board v3 listened on that wire, and it was close.)
- **A shaken key contact:** the main switch holds on for 0.12 s and the timer for 0.026 s, with a nearly empty battery and the worst parts 0.085 and 0.008 s.
- **Heat,** once it has settled: F1, Q1 and U1 about 85 degrees above the air at 7 A without a break, and about 17 while he walks. While charging with 2 A, D2 about 85. That is with still air inside the body, on the careful side. Test 8 measures it.

## Change it

Everything is made from a few text files, so don't edit the KiCad files by hand. The tools are the shelved board's, next door.

| File | Holds |
|---|---|
| design.py | Every part, what its pins join, and where to buy it |
| drawing.py | How the circuit drawing is laid out |
| layout.py, copper.py | Where parts, wide copper and printed names sit |
| routed.ses | The thin wires, found by [Freerouting](https://github.com/freerouting/freerouting) 2.6 |

```
python design.py                                        checks the list, writes prices.md
python make_footprints.py
python make_schematic.py <kicad>/share/kicad/symbols    circuit drawing
<kicad>/bin/python build_board.py                       board without thin wires, and a plan for the router
<kicad>/bin/python build_board.py routed.ses            board with them. Then run KiCad's two checks
uv run simulate.py                                      switch-on, shorts, stuck servos, wrong chargers
uv run drops.py                                         volts lost and heat in the copper
cd ../model && uv run python ../power-board-v3/make_shapes.py    3D shapes
uv run handout.py <kicad>                               the handout, checked in an empty folder
```

`<kicad>` is where KiCad 10 is installed.
