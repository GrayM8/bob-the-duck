# Answers to the first review

An independent reviewer checked the board on December 29, 2026. Each finding with what became of it. *Calculated* means [simulate.py](../simulate.py), [heat.py](../heat.py) or [ground_rise.py](../ground_rise.py): nothing has been measured.

## Fixed

| Finding | Answer |
|---|---|
| **A1. A half-shorted leg cable burns unnoticed** | Each servo socket has its own slow 4 A fuse (F4 to F8). 4 and not 3, because the neck takes up to 4.0 A for 0.1 s. **Not fully closed:** such a fuse can carry 5 A for ever and opens at 8 A only after seconds to minutes. So the program also compares the battery's current with what the servos report ([power_board.toml](../../../robot/power_board.toml), "leak"). |
| **A2. Battery copper too close to ground before the fuse** | The net VBAT now keeps 0.6 mm from everything on all four layers. KiCad checks it. The minus pad is ground itself, so only the plus pad needs it. |
| **B1. U1 may overheat at switch-on** | C10 is 150 nF, so the servos' supply rises in 0.41 s. See below. |
| **B2. When does the USB chip let go of the wire?** | Can't be settled on paper. It is test 1 in the [README](../README.md), before anything is ordered. If it fails, R35 and R36 come out and a bought adapter takes over on J11. |
| **B3. What the software must know** | Written down in [robot/power_board.toml](../../../robot/power_board.toml). |
| **C1. A frozen computer leaves the servos on** | A timer chip (U11) runs for 0.7 s after each message to the servos. See below. |
| **C2. Old USB chips can stall** | Pin 16 has a test point (17), so the cure, a wire to ground, is possible. Order chips with revision letter D or later. |
| **C3. Slow edges at the AND gate** | Nexperia's 74LVC1G11, made for slow edges, is now the only choice. |
| **C4. Both plugs of a leg must be in** | Not any more. Each leg now has two cables of its own: one for the three hip servos, one for knee and ankle. No servo is fed from two sides, so a loose plug can't hide: its servos go limp and silent at once, and the program stops. The price: a broken cable, survived before, now makes Bob fall. *Calculated* ([ground_rise.py](../ground_rise.py), 24 falls, 24 get-ups, 24 caught feet), with worn contacts of 20 milliohm: a servo's ground rises 0.26 V at most while walking and 0.51 V with a caught foot. Up to 0.6 V is safe. Knee and ankle take 1.0 A rms and 2.8 A for 0.1 s at worst, so plug and fuse are fine. Test 5 in the [README](../README.md) measures it and says what to do if it's worse. |
| **C5. Wrong replacement for Q2** | Removed. |
| **C6. 1 oz copper** | Taken. See below. The narrow piece of VP beside U1 is 1.75 mm wide now, up from 1.2. |
| **C10. Charger limit** | The texts now say 14 to 15.3 V. The value stays. |
| **D. Printed names** | All sockets, both lights, the test points and the bridges have one. |
| **D. C20 and C21** | On the cable's side of the resistors, as FTDI draws them. |
| **F. Q1 is not at JLCPCB** | Infineon BSC030P03NS3G is the second source there. The first page of its sheet says its gate stands 25 V. It gets 12.6 V, and up to 20 V for some microseconds at plugging in. I only saw that page's text in a search, so check the sheet when ordering. |
| **F. Capacitor may be discontinued** | Any 330 uF, 25 V, 8 x 10 mm, low resistance part fits. |
| **Pin 1 of JST and Micro-Fit** | Confirmed on the makers' own drawings: Molex SD-43045, JST eGH and eSH. All four sockets are right. |

## Not changed, and why

| Finding | Answer |
|---|---|
| **C7. Few supply capacitors at the small chips** | U8, U9 and U10 now have one within about 3 mm. U5 and U7 share one 7 mm away: there is no room. *Calculated:* they switch 10 mA, and 7 mm of wire then drops about 0.05 V. |
| **C8. Head supply fed backward** | Still only a rule: never power the Pi separately. |
| **C9. Don't talk to servos without power** | A rule for the program, except for the pings that start the timer. |
| **D. Ground pad under U4** | Harmless, left. |
| **G. Two boards instead of one** | Not now. Either half can be left out on this one. If a second version is needed, the data part gets its own board. |

## The three decisions behind this

**Can U1 start the servos?** It turns the missing volts into heat while the supply rises. TI's figure 8-2 says how long it can take that. *Calculated* for 14 servos that already draw 30 mA each from 4 V on, 12.6 V:

| C10 | supply rises in | largest capacitor in each servo, 25 C | 45 C |
|---|---|---|---|
| 10 nF, before | 0.03 s | 140 uF | 105 uF |
| 47 nF, the reviewer's | 0.13 s | 285 uF | 205 uF |
| **150 nF, now** | 0.41 s | **465 uF** | **255 uF** |

More than 150 nF gains nothing: then the servos' own idle current does the heating. 470 uF in each servo at 45 C is **not** proven: U1 would reach 170 C and switch off at 150. If the measured servo has more than 250 uF, leave out C12 and start the legs with the head still cool, or change the circuit. The slow start doesn't clash with the other limits: at most 0.64 A flows, far below 12 A, so the 0.1 s timer never starts, and the battery stays above the 6.5 V where U1 gives up.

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
| Short at a servo socket | Cut in 0.4 to 5 us. The battery peaks at 41 A, the board's input swings between 0 and 15 V and stands 30. *Calculated.* The 10 A fuse survives. |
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
2. U1's shutdown curve is read off a printed graph, and the battery's 0.2 ohm is partly a guess.
3. Nobody has built it. Our own estimate: three in four that the first board works fully once both tests have passed.
