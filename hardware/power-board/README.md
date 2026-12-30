# Power board v2.1: shelved

> **Shelved on December 29, 2026.** Two of these, assembled, would cost about $455, and as much again for a second round, while the rest of the robot costs about $1,120. [Board v3](../power-board-v3/) takes its place: simpler, soldered at home, about $55 to $63. This one stays here because v3 uses its drawing tools, and in case its extras are ever needed: measuring the battery's current, cutting shorts within microseconds, a data driver for each leg.

One small board, 50 x 40 mm, in place of most of Bob's loose wiring. **Nothing is built or ordered yet, and it may not drive the robot before the bench plan below is done.**

![What the board does](blocks.png)

- **Shares out the power:** battery in, head, two legs, neck. Each leg has two cables: one for the three hip servos, one for knee and ankle.
- **Protects:** a 10 A car fuse, a small fuse for each servo cable, two electronic fuses that cut a short in microseconds, a block against a battery plugged in backward, and spike absorbers.
- **Lets the computer cut the servos' power.** They have it only while the program holds the USB port, allows it, and keeps talking. Port closed, crash, freeze or cable out: off within a second.
- **Talks to the servos,** as a bought servo adapter would.
- **Measures the battery,** read over the motion sensor's cable.
- **Guards the charging,** also with Bob switched off.

The rules for the robot's program, [robot/power_board.toml](../../robot/power_board.toml), are now those of v3. This board's are in [its last version](https://github.com/GrayM8/bob-the-duck/blob/10668ce/robot/power_board.toml).

## Look at it

| For | Open |
|---|---|
| An engineer who reviews it | `uv run handout.py <kicad>` makes it again. Hand out [v3's](../power-board-v3/handout/) instead |
| How the first review was answered | [review/answers.md](review/answers.md) |
| The price | [review/cost.md](review/cost.md) |
| Walking without this board | [review/plan-b.md](review/plan-b.md) |
| Antenna servos and the head's 5 volts | [review/head-5v.md](review/head-5v.md) |

## Rules for building it in

1. **Battery wires:** 18 AWG, soldered in with the fuse out. Each goes up through its bare hole first and then down into its pad, so a tug pulls on the board and not on the solder. Slip a sleeve over both, from the board to the plug. Nothing before the fuse protects them.
2. Put a drop of hot glue over the battery's two solder joints on the underside, and keep a cover over the board: a dropped screw is the likeliest short.
3. Mounting screws M3, heads and washers at most 6 mm wide.
4. A 22 AWG ground wire goes from the spare hole G of J11 to the last neck servo's free socket. Its plug has only that one contact, so it also keeps an antenna's cable out of these 12 V. J11's other two holes stay empty, and the bridges JP1 to JP5 stay open on the robot.
5. Unplug the battery's XT30 for storage and before touching the board. The slide switch leaves the board's input live.
6. Never power the Pi through its own USB-C while the board feeds the head.
7. Charge only with the 12.6 V, 2 A charger.

## Order of tests

The first two come **before anything is ordered**.

**1. The data circuit on a breadboard, about $40.** This settles the biggest open question: when the USB chip lets go of the data wire.
Parts: a SparkFun FT231X breakout (COM-27909, all pins brought out), one 74LVC1G126 and one 74LVC1G32 on small adapter boards, resistors 330 ohm and 4.7 k, one servo with its own 12 V.
Wire: CBUS0 (set to TXDEN) to the 126's enable; TXD to its input; its output to the data wire with 4.7 k up to 3.3 V, then 330 ohm to the servo; data wire and TXDEN into the 32, and its output to RXD. Grounds together.
Pass: 10,000 pings at 1 Mbit/s without an error, and on a scope TXDEN falls at the *end* of the last stop bit. If it fails: a bought adapter on J11, see "Leave a half out".

**2. One servo's capacitor and idle current.** This decides C10, which sets how fast U1 raises the servos' supply. Too fast or too slow, and U1 gets too hot and stays off.
Measure between V and G with a capacitance meter, servo unplugged. Then run that servo limp from a bench supply at 5, 8 and 12 V, and note the highest current.

| It takes at most | and its capacitor is at most | then C10 is |
|---|---|---|
| 20 mA | 230 uF | 47 nF |
| 20 mA | 295 uF | 100 nF |
| **30 mA, as its data sheet says** | **185 uF** | **47 nF, as drawn** |
| 30 mA | 215 uF | 100 nF |
| 40 mA | 120 uF | 22 nF |
| 50 mA | 80 uF | 10 nF |

*Calculated* ([simulate.py](simulate.py)) for the slowest and the fastest chip TI allows, in 45 C air. Any more than that: leave out C12, which gives 23 uF more for each servo. If that isn't enough, the circuit has to change before anything is ordered.

**3. The board alone, with a bench supply.** Stop at the first value that is clearly off.

| Step | Do | Must see |
|---|---|---|
| a | No power, fuse out, meter | Pin 1 of all servo sockets on ground. Pin 3 to its L, R or N point: 330 ohm. Test points VP, VS, VHEAD, 8 and the battery's plus to ground: over 1 kohm after a moment |
| b | Fuse in, supply **reversed**, 12 V, limit 0.1 A | No current, VP at 0 |
| c | Right way round, 0.1 A, nothing plugged in | Under 0.2 mA. VP 12 V, VHEAD and VS 0 |
| d | Join pins 3 and 6 of the tail socket | Green light, VHEAD 12 V, point 5 about 2.5 V, point 6 under 0.05 V, VS 0 |
| e | Supply off, USB in | Point 8: 3.0 to 3.6 V. The computer finds 0403:6015. Points 10, 11, L, R, N, H at 3.3 V, TX at 0 |
| f | Both on. Open the port, clear RTS, send pings | Orange light, VS up in 0.1 to 0.3 s. Set RTS: off at once. Stop the pings: off after 0.5 to 0.9 s. Close the port, pull the USB: off |
| g | 10 ohm, 25 W at a servo socket | 1.2 A, VS sags under 0.05 V, the sensor agrees within 5 % |
| h | Charger pins, 0.3 A limit, battery lead empty: -12, 16.8, 24, then 12.6 V | Only 12.6 V reaches VP, and only with the jack's plug signal |

**4. With servos and the real battery.**

| Step | Do | Must see |
|---|---|---|
| i | One servo at the neck, scope on TX and N | Low under 0.4 V, high over 2.4 V, 10,000 pings without an error |
| j | All 14 servos, limp. Switch on 20 times, cold and with the board at 50 C | Every time. This tests U1's start |
| k | All servos holding a pose, Bob on a stand. Take their supply away in three ways: set RTS for 2 s, freeze the program for 2 s (`kill -STOP`, then `-CONT`), pull the battery's plug and put it back. Each time bend a knee by hand meanwhile | **No jerk.** Every joint stays where it is now, and its force comes slowly. See `power_came_back` in [power_board.toml](../../robot/power_board.toml) |
| l | Glasses on, **once:** short a servo socket through 2 m of 22 AWG wire (0.1 ohm) | Servos off, head stays on, the 10 A fuse whole, all back after the port is opened again. That socket's 4 A fuse may open: have spares |
| m | 10 minutes on a stand, then walking | Fuse, Q1 and U1 under 70 C |
| n | Bob on a stand, walking: pull one knee plug | Knee and ankle go limp, and within 0.2 s the program stops and says which leg |
| o | Charge for 20 minutes in the closed body | U3 under 115 C. Hotter: charge with 1 A |

**5. How far the ground rises at the servos.** Current lifts the ground at the far servos above the board's. Over 0.6 V their answers can be misread. Do this before the first steps, and q and r again after 10 hours of walking or when bad answers rise.

| Step | Do | Must see |
|---|---|---|
| p | On the table, before the servos go into the legs, with the cables they will have. Servos on and limp. Put a 5.6 ohm, 50 W resistor between V and G of the free socket of the **last servo of a cable**: the hip that swings, then the ankle. It gets hot: 5 seconds at a time. Voltmeter from the board's GND point to the back of the G contact in that servo's other plug | **Under 0.3 V.** That is 0.15 ohm at 2 A |
| q | Scope from the GND point to the back of the G contact in the plug of the last hip servo, of the ankle, then of the last neck servo. Bob runs on his battery, with no other cable to the bench. Walk at full speed, hold one foot by hand for a second, get up | Never over **0.4 V**, and with the foot held never over **0.6 V** |
| r | Walk for 10 minutes | No bad answer from any servo |

*Calculated* ([ground_rise.py](ground_rise.py)), highest volts at any servo of the cable, in 200 tries each of being held, falling and getting up, with walk v2 and get-up v3 on a full battery:

| Cable | good contacts, 8 milliohm | worn contacts, 20 milliohm |
|---|---|---|
| Hip | 0.27 | 0.45 |
| Knee and ankle | 0.18 | 0.30 |
| Neck, with its ground wire | 0.10 | 0.16 |
| *Neck without it* | *0.34* | *0.56* |

**If a leg is worse,** in this order:
1. Find the bad plug: repeat step p with the voltmeter from one servo's G to the next. More than 0.06 ohm (0.13 V) for one cable with its two plugs means a bad contact. Make that cable new.
2. Make the hip servos' three cables from 22 AWG wire. Feetech's own are probably thinner. Calculated: 0.45 V becomes 0.36.
3. **Add a ground wire,** as the neck has one. This helps most: 0.45 V becomes 0.08. From J11's hole G, soldered to the black wire of the last hip cable, right before its plug at the servo that swings. That servo's free socket is closed off by the bracket, so it can't be plugged in there.
4. Until then walk with 60 percent force instead of 80.

Thicker wire than 22 AWG doesn't fit the plugs' contacts.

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
- *Power only:* leave out U4 to U11 without U6, and their small parts. Close JP1 and JP4, and put a bought servo adapter on J11 (data and ground only; the neck's ground wire shares that hole). The computer can't stop the servos then.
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
cd ../../training && uv run python ../hardware/power-board/ground_rise.py    the legs' currents and ground
uv run handout.py <kicad>                                 the handout, checked in an empty folder
```

`<kicad>` is where KiCad 10 is installed.
