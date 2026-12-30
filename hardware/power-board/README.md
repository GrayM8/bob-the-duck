# Power board

One small board, 50 x 40 mm, in place of most of Bob's loose wiring. **Nothing is built or ordered yet, and it may not drive the robot before the bench plan below is done.**

![What the board does](blocks.png)

- **Shares out the power:** battery in, head, two legs (each fed at the hip and at the ankle), neck.
- **Protects:** a 10 A car fuse, a small fuse for each servo cable, two electronic fuses that cut a short in microseconds, a block against a battery plugged in backward, and spike absorbers.
- **Lets the computer cut the servos' power.** They have it only while the program holds the USB port, allows it, and keeps talking. Port closed, crash, freeze or cable out: off within a second.
- **Talks to the servos,** as a bought servo adapter would.
- **Measures the battery,** read over the motion sensor's cable.
- **Guards the charging,** also with Bob switched off.

What the robot's program has to do for this: [robot/power_board.toml](../../robot/power_board.toml).

## Look at it

| For | Open |
|---|---|
| An engineer who reviews it | [handout/](handout/), or all of it as [handout.zip](handout.zip) |
| A picture of the finished board | [handout/board.png](handout/board.png) |
| How the first review was answered | [review/answers.md](review/answers.md) |
| The price | [review/cost.md](review/cost.md) |
| Walking without this board | [review/plan-b.md](review/plan-b.md) |
| Antenna servos and the head's 5 volts | [review/head-5v.md](review/head-5v.md) |

## Rules for building it in

1. **Battery wires:** 18 AWG, soldered in with the fuse out. Each goes up through its bare hole first and then down into its pad, so a tug pulls on the board and not on the solder. Slip a sleeve over both, from the board to the plug. Nothing before the fuse protects them.
2. Put a drop of hot glue over the battery's two solder joints on the underside, and keep a cover over the board: a dropped screw is the likeliest short.
3. Mounting screws M3, heads and washers at most 6 mm wide.
4. The spare holes J11 stay empty, and the bridges JP1 to JP5 stay open on the robot.
5. Unplug the battery's XT30 for storage and before touching the board. The slide switch leaves the board's input live.
6. Never power the Pi through its own USB-C while the board feeds the head.
7. Charge only with the 12.6 V, 2 A charger.

## Order of tests

The first two come **before anything is ordered**.

**1. The data circuit on a breadboard, about $40.** This settles the biggest open question: when the USB chip lets go of the data wire.
Parts: a SparkFun FT231X breakout (COM-27909, all pins brought out), one 74LVC1G126 and one 74LVC1G32 on small adapter boards, resistors 330 ohm and 4.7 k, one servo with its own 12 V.
Wire: CBUS0 (set to TXDEN) to the 126's enable; TXD to its input; its output to the data wire with 4.7 k up to 3.3 V, then 330 ohm to the servo; data wire and TXDEN into the 32, and its output to RXD. Grounds together.
Pass: 10,000 pings at 1 Mbit/s without an error, and on a scope TXDEN falls at the *end* of the last stop bit. If it fails: a bought adapter on J11, see "Leave a half out".

**2. One servo's capacitor.** Measure between V and G with a capacitance meter, servo unplugged. Up to 250 uF is fine. Above that, talk about C10 or C12 first: U1 might switch itself off from heat at every start.

**3. The board alone, with a bench supply.** Stop at the first value that is clearly off.

| Step | Do | Must see |
|---|---|---|
| a | No power, fuse out, meter | Pin 1 of all servo sockets on ground. Pin 3 to its L, R or N point: 330 ohm. Test points VP, VS, VHEAD, 8 and the battery's plus to ground: over 1 kohm after a moment |
| b | Fuse in, supply **reversed**, 12 V, limit 0.1 A | No current, VP at 0 |
| c | Right way round, 0.1 A, nothing plugged in | Under 0.2 mA. VP 12 V, VHEAD and VS 0 |
| d | Join pins 3 and 6 of the tail socket | Green light, VHEAD 12 V, point 5 about 2.5 V, point 6 under 0.05 V, VS 0 |
| e | Supply off, USB in | Point 8: 3.0 to 3.6 V. The computer finds 0403:6015. Points 10, 11, L, R, N, H at 3.3 V, TX at 0 |
| f | Both on. Open the port, clear RTS, send pings | Orange light, VS up in 0.4 s. Set RTS: off at once. Stop the pings: off after 0.5 to 0.9 s. Close the port, pull the USB: off |
| g | 10 ohm, 25 W at a servo socket | 1.2 A, VS sags under 0.05 V, the sensor agrees within 5 % |
| h | Charger pins, 0.3 A limit, battery lead empty: -12, 16.8, 24, then 12.6 V | Only 12.6 V reaches VP, and only with the jack's plug signal |

**4. With servos and the real battery.**

| Step | Do | Must see |
|---|---|---|
| i | One servo at the neck, scope on TX and N | Low under 0.4 V, high over 2.4 V, 10,000 pings without an error |
| j | All 14 servos, limp. Switch on 20 times, cold and with the board at 50 C | Every time. This tests U1's start |
| k | Glasses on: short a servo socket with a thick wire | Servos off, head stays on, both fuses whole, and all back after the port is opened again |
| l | 10 minutes on a stand, then walking | Fuse, Q1 and U1 under 70 C |
| m | Pull one ankle plug while standing | The count of bad answers rises and the program says which leg |
| n | Charge for 20 minutes | U3 under 90 C |

## Test points and bridges

Top: VP, VHEAD, VS, GND by name; 5 head's on signal, 6 servos' on signal, 7 "servos have power".
Underside: L, R, N the three data wires; H what the board hears; TX high while it sends; 8 3.3 V; 9 USB's 5 V; 10 DTR, 11 RTS (both low when set); 17 a spare pin of the USB chip.

| Bridge | Closed means |
|---|---|
| JP1 | Servos on without a computer |
| JP2, JP3 | Goes around the electronic fuse of the servos, of the head |
| JP4 | Joins the three data wires |
| JP5 | Doesn't wait for messages: the stop then works only by DTR and RTS |

**Leave a half out.** If one half doesn't work, the other is still useful:
- *Power only:* leave out U4 to U11 without U6, and their small parts. Close JP1 and JP4, and put a bought servo adapter on J11 (data and ground only). The computer can't stop the servos then.
- *Data only:* leave out U1 and U2 and their small parts, close JP2 and JP3. Then everything is live while the battery is plugged in: bench only.

The exact lists are `HALVES` in [design.py](design.py).

## Change it

Everything is made from a few text files, so don't edit the KiCad files by hand.

| File | Holds |
|---|---|
| design.py | Every part, what its pins join, and where to buy it |
| drawing.py | How the circuit drawing is laid out |
| layout.py, copper.py | Where parts, wide copper and printed names sit |
| routed.ses | The thin wires, found by [Freerouting](https://github.com/freerouting/freerouting) 2.6 |

```
python make_schematic.py <kicad>/share/kicad/symbols      circuit drawing
<kicad>/bin/python make_board.py                          board without thin wires, and a plan for the router
<kicad>/bin/python make_board.py routed.ses               board with them. Then run KiCad's two checks: 0 errors, 0 warnings
uv run simulate.py                                        switch-on, shorts, plugging in, braking servos, data wire
uv run heat.py                                            heat in the copper
uv run handout.py <kicad>                                 the handout, checked in an empty folder
```

`<kicad>` is where KiCad 10 is installed.
