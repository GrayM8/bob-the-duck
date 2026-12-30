# Answers to the review

An independent reviewer checked the board twice on December 29, 2026. Each finding with what became of it. *Calculated* means [simulate.py](../simulate.py), [heat.py](../heat.py) or [ground_rise.py](../ground_rise.py): nothing has been measured.

## Second look

No wrong pin, and circuit and board are the same. Eight things to correct:

| Finding | Answer |
|---|---|
| **C10 = 150 nF went too far** | True. It counted on a typical chip and on servos that take 30 mA. Now 47 nF, and test 2 measures one servo before it is final. See "Can U1 start the servos?" below. |
| **Power can come back by itself, and the servos may jerk** | A rule for the program, with its steps and numbers: `power_came_back` in [power_board.toml](../../../robot/power_board.toml), and test k. A latch on the board was compared and left out, see below. |
| **The wiring plan still fed each leg from both ends** | Changed to two cables for each leg, in the model and in the wiring picture. |
| **Two bench tests would fail a good board** | Corrected: the short goes through 0.1 ohm, once, and may cost that socket's small fuse. U3 may reach 115 C. |
| **The neck's ground rises 0.57 V** | It gets a ground wire of its own, from the board to its last servo: 0.17 V. *Calculated.* |
| **The leak check adds up the wrong current** | Now current x duty. |
| **VP beside U1 isn't 1.75 mm wide** | True, that was wrong here: 1.36 to 1.52 mm, as before. It takes 0.06 W at 10 A, so it stays. |
| **Stock of the 4 A fuses, C11, C12 and Q1** | The parts list has a second maker for each now, two of them in JLCPCB's shop: SART S1206-S-4.0A, Rubycon 25PKV330M8X10.5, Infineon BSC030P03NS3G. The SART fuse melts at 2.5 A2s instead of 4.2. The servos' worst pulse is about 0.5. |
| **Handout** | Smallest ring 0.10 mm, the air inside, the check that is off, and a last question: what didn't we ask? |

## First look: fixed

| Finding | Answer |
|---|---|
| **A1. A half-shorted leg cable burns unnoticed** | Each servo socket has its own slow 4 A fuse (F4 to F8). 4 and not 3, because the neck takes up to 4.0 A for 0.1 s. **Not fully closed:** such a fuse can carry 5 A for ever and opens at 8 A only after seconds to minutes. So the program also compares the battery's current with what the servos report ([power_board.toml](../../../robot/power_board.toml), "leak"). |
| **A2. Battery copper too close to ground before the fuse** | The net VBAT now keeps 0.6 mm from everything on all four layers. KiCad checks it. The minus pad is ground itself, so only the plus pad needs it. |
| **B1. U1 may overheat at switch-on** | C10 is 47 nF, so the servos' supply rises in 0.13 s. See below. |
| **B2. When does the USB chip let go of the wire?** | Can't be settled on paper. It is test 1 in the [README](../README.md), before anything is ordered. If it fails, R35 and R36 come out and a bought adapter takes over on J11. |
| **B3. What the software must know** | Written down in [robot/power_board.toml](../../../robot/power_board.toml). |
| **C1. A frozen computer leaves the servos on** | A timer chip (U11) runs for 0.7 s after each message to the servos. See below. |
| **C2. Old USB chips can stall** | Pin 16 has a test point (17), so the cure, a wire to ground, is possible. Order chips with revision letter D or later. |
| **C3. Slow edges at the AND gate** | Nexperia's 74LVC1G11, made for slow edges, is now the only choice. |
| **C4. Both plugs of a leg must be in** | Not any more. Each leg now has two cables of its own: one for the three hip servos, one for knee and ankle. No servo is fed from two sides, so a loose plug can't hide: its servos go limp and silent at once, and the program stops. The price: a broken cable, survived before, now makes Bob fall. *Calculated* ([ground_rise.py](../ground_rise.py), 24 falls, 24 get-ups, 24 caught feet), with worn contacts of 20 milliohm: a servo's ground rises 0.26 V at most while walking and 0.52 V with a caught foot. Up to 0.6 V is safe. Knee and ankle take 1.0 A rms and 2.8 A for 0.1 s at worst, so plug and fuse are fine. Test 5 in the [README](../README.md) measures it and says what to do if it's worse. |
| **C5. Wrong replacement for Q2** | Removed. |
| **C6. 1 oz copper** | Taken. See below. The narrow piece of VP beside U1 stays at 1.36 to 1.52 mm. |
| **C10. Charger limit** | The texts now say 14 to 15.3 V. The value stays. |
| **D. Printed names** | All sockets, both lights, the test points and the bridges have one. |
| **D. C20 and C21** | On the cable's side of the resistors, as FTDI draws them. |
| **F. Q1 is not at JLCPCB** | Infineon BSC030P03NS3G is the second source there. DigiKey lists its gate at 25 V. It gets 12.6 V, and up to 20 V for some microseconds at plugging in. |
| **F. Capacitor may be discontinued** | Rubycon 25PKV330M8X10.5 fits too, and so does any 330 uF, 25 V, 8 x 10 mm part with low resistance. |
| **Pin 1 of JST and Micro-Fit** | Confirmed on the makers' own drawings: Molex SD-43045, JST eGH and eSH. All four sockets are right. |

## First look: not changed, and why

| Finding | Answer |
|---|---|
| **C7. Few supply capacitors at the small chips** | U8, U9 and U10 now have one within about 3 mm. U5 and U7 share one 7 mm away: there is no room. *Calculated:* they switch 10 mA, and 7 mm of wire then drops about 0.05 V. |
| **C8. Head supply fed backward** | Still only a rule: never power the Pi separately. |
| **C9. Don't talk to servos without power** | A rule for the program, except for the pings that start the timer. |
| **D. Ground pad under U4** | Harmless, left. |
| **G. Two boards instead of one** | Not now. Either half can be left out on this one. If a second version is needed, the data part gets its own board. |

## The decisions behind this

**Can U1 start the servos?** It turns the missing volts into heat while the supply rises. TI's figure 8-2 says how long it can take that. A small C10 means a fast rise and much charging current. A large one means a slow rise, and then the servos' own idle current does the heating. *Calculated* largest capacitor in each servo that still starts, 45 C air, worst chip TI allows / usual chip, in uF:

| C10 | servos take 20 mA | 30 mA, their data sheet | 40 mA | 50 mA |
|---|---|---|---|---|
| 10 nF | 109 / 117 | 102 / 105 | 94 / 94 | 82 / 82 |
| 22 nF | 156 / 184 | 141 / 156 | 121 / 129 | 78 / 102 |
| **47 nF, now** | 230 / 262 | **188 / 203** | 86 / 145 | never / 86 |
| 100 nF | 297 / 352 | 215 / 230 | never / 102 | never |
| 150 nF, for a few hours | 367 / 500 | 125 / 254 | never | never |

Nobody has published the servo's capacitor or its real idle current, so test 2 in the [README](../README.md) measures both on one servo and then picks C10. **470 uF in each servo can't be started this way.** Then the circuit has to change. The rise doesn't clash with the other limits: up to 1.1 A flows, far below 12 A, and the battery stays above the 6.5 V where U1 gives up.

**A latch, so that power comes back only when the program asks?** No. It needs one more chip, new wires between the timer and Q2 and a new layout, and brings states nobody has tried. The program would still have to do every step, because the servos have forgotten their settings. The gap it would close is small: a program that wakes up in the middle of a round sends one message, which starts the timer. The supply then needs 0.09 s or more to rise. The program looks at CTS 0.02 s later and sets RTS, with the supply still below 3 V.

**A timer on the board or a watchdog in the software?** Both. A software watchdog restarts a frozen program after some seconds, but the servos keep pushing until then, and it can't help if the kernel hangs. The timer lets the servos go after 0.5 to 0.9 s whatever the computer does. It costs six parts and about $1. If it misbehaves, a drop of solder on JP5 takes it out.

**Is 1 oz copper enough?** *Calculated*, in still air inside the body:

| | Warmer than the air, 1 oz | 2 oz |
|---|---|---|
| 3 A for ever (the servos' real mean is up to 2.7) | 8 to 12 degrees | 6 to 10 |
| 5 A for ever (worst second when stalled) | 21 to 34 | 17 to 27 |
| 10 A for ever (the fuse's limit, never seen) | 95 to 136 | 75 to 109 |
| Charging at 2.2 A | 72 to 88, at U3 | 60 to 75 |

At 10 A it would be too hot either way, but Bob would have to be stuck for many minutes: after one minute it is 14 degrees. 2 oz costs more and makes solder bridges between U6's pins likelier.

## Our own attacks on it

| Attack | What happens |
|---|---|
| Short at a servo socket | Cut in 0.4 to 5 us. The battery peaks at 41 A, the board's input swings between 0 and 15 V and stands 30. *Calculated.* The 10 A fuse survives. The socket's 4 A fuse may not: the capacitors alone can melt it. |
| **A dropped screw** on live parts | Between a servo pin and ground: as above. Between VP and ground, on R2, D1 or C2: the 10 A fuse blows, in under 0.1 s at 60 A. **Between the battery's plus pad or the wire before the fuse and ground: only the battery's own protection is left.** So the wires wear a sleeve, both joints get glue, the fuse sits in a closed holder, and a cover goes over the board. |
| Loose ground wire in a leg | 12 V comes back through the data wire. 330 ohm keeps it to 23 mA, and D8 to D10 hold the board's side at 5 V. |
| Plugging in a full battery | 34 A for some microseconds, 15 V at the input. The reviewer's sharper model says 20 V. It stands 30. |
| Servos push energy back | Most in simulation: 0.18 J. With the battery there the supply rises by 0.1 V. With the fuse blown just then: 14.4 V, held by D4. |
| Battery plugged in backward | Q1 stays shut. |
| Wrong charger, up to 60 V either way | U3 stays shut. |
| Servo cables swapped among themselves | Nothing: all five sockets are the same, and each servo has its own number. |
| Head and tail plugs swapped | Can't be: 4 and 6 pins. |

## What is still open

1. The two tests before ordering: data circuit, servo capacitor. And with the legs, how far their ground rises (test 5).
2. U1's shutdown curve is read off a printed graph that ends at 0.15 s, and the battery's 0.2 ohm is partly a guess.
3. Nobody has built it. The reviewer's estimate: four in five that the first board works fully once both tests have passed and C10 is chosen from them, and 93 percent that small repairs make it work.
