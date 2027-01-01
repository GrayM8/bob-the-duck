# Power board v3

A simple board, 84 x 44 mm, that shares out Bob's power. Every part has wire legs or is a ready-made module, so a careful beginner can solder it at home. **Nothing is built or ordered yet, and it may not drive the robot before the tests below are done.**

![The finished board, drawn](handout/board.png)

![What the board does](blocks.png)

- **Shares out the power:** battery in, head, two cables for each leg, neck.
- **Protects:** a 7.5 A main fuse, a 4 A fuse for each servo cable, a block against a battery plugged in backward and against wrong chargers, a spike absorber.
- **Lets the computer cut the servos' power, by going silent.** They only have power while the computer sends messages. Program frozen, crashed or cable out: off within 0.7 s.
- **Has a second way to cut them:** the key on Bob's back is two switches in one. One half works the main switch, the other feeds the timer behind the servos' own switch. Letting go of either half is enough. If a hard step shakes a contact open, both hold on for about 0.02 s.

**About $65 for one robot, or $74 with the main switch board:** [prices.md](prices.md) has the parts, links and guesses, how to buy the boards, and what it would cost assembled.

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
| **A person:** the program goes wild and keeps sending | The key on his back, or the battery's plug | **The board can't notice this.** So he hangs on a strap at the first switch-on, with a hand at the key |
| **A person:** the main switch board fails and stays on | The key's other half still cuts the servos | The head stays on: pull the battery's plug. That is the only sure "off" |
| **A person:** he jerks when the power returns | The program wakes the servos limp and slowly, see power_board.toml | A mistake in the program. [The first switch-on](#the-first-switch-on) shows it |
| **The robot:** he falls because the servos lost power | | It comes with every way of cutting them |
| **The robot:** a servo cable's 12 V touches the data wire | A resistor for each cable | That cable's servos may die, and the adapter. The head's computer has its own guard, see below |
| **The robot:** a cable in the wrong socket | The plugs don't fit | See below |
| **The robot:** the bundle in the neck gets crushed | The serial wires have a guard at the computer | 12 V on one of the motion sensor's wires can kill the head's computer. Look at the bundle whenever he's open |

**Rules:**
1. Pull the battery's plug for storage and before touching the board. The key leaves the fuse and the charging side live.
2. Never power the head's computer through its own USB-C while the board feeds it.
3. Slider on the Pololu board: always OFF. On ON the key wouldn't switch off the head.
4. Charge only with the 12.6 V, 2 A charger. The diode against wrong plugs takes a little voltage, so he fills to about 90 percent. That costs him a few of about 54 minutes of walking, and the battery lasts longer for it.
5. When he says that his battery is empty: press the key out, and charge him within a month.

## When the battery is empty

The board has no part that switches off by itself at a low voltage. The program does it as far as it can, and the battery's own protection does the rest. Calculated by [empty.py](empty.py), with a curve that somebody measured on this kind of cell. The loads in the head are partly guesses.

| | After | Left | Volts, at rest |
|---|---|---|---|
| He walks without a break, then sits down and says why. The servos read 9.6 V | 54 minutes | 23 % | 10.4 |
| He sits, then lets go. They read 9.2 V | 12 minutes more | 11 % | 9.7 |
| His computer switches itself off, properly | 1 minute more | 11 % | 9.6 |
| **The key is still in:** hearing board, eyes and antennas stay on, because they hang on the regulator. Then the battery's own protection cuts everything off | about an hour more | 0 % | 7.5 |
| Nobody charges him. Then his cells can take harm | 1 to 3 months more | below 0 | below 7.5 |

- **The battery isn't damaged on that day.** LG allows its cells to go down to 2.5 V each, 7.5 V together, and protection like this usually stops there. **The shop doesn't say at which voltage its protection does.** Ask before ordering.
- **Left empty for a month or more, it can be.** Pressing the key out no longer helps then: the cells lose a little by themselves, and the protection takes some, too.
- The computer has to switch off by itself. Otherwise the protection would cut it off after 17 minutes in the middle of whatever it does, and its card can break from that.
- It also switches off when no servo has answered for half an hour. Only they know how full the battery is.
- The light over the key stays on after that. It means: press the key.

**Cures, the smallest first:**
1. *Software, done:* he sits, lets go and switches his computer off in time, and says so ([care.py](../../robot/care.py)).
2. *One setting, once:* `POWER_OFF_ON_HALT=1` in the computer's memory for starting up. Without it, a computer that is off still takes 1.4 W instead of 0.1.
3. *One resistor for about $0.10, only if he ever starts and dies again and again on an empty battery:* 18 k from EN to ground at the 5 V regulator. The regulator has 100 k to its input already, so it would go off at about 7.9 V and on again at 8.9. Not 15 k or less: then a hard push while he gets up could switch off his head.
4. *Not worth it:* a cutoff in the key's wire. It would add about 4 weeks to the 1 to 3 months.

## What it can't do that the shelved board could

[Board v2.1](../power-board/) would have cost about $455 for two, assembled in China.

| Missing | Does it matter? |
|---|---|
| Measuring the battery's current, and an alarm for a leak | Slightly. A damaged cable that lets less than 4 A through isn't noticed. The servos' own readings give volts and amps |
| Cutting a short within microseconds, by itself, again and again | No danger. A fuse opens instead and has to be changed |
| Telling the program whether the servos have power | No. It notices from their answers |
| Cutting the servos at once by a wire from the computer | Slightly. It tells them to go limp, which works at once, and the power follows after 0.3 to 0.7 s |
| A data driver for each leg and the neck | Unknown. All 14 share one wire, as with any bought adapter |

## Which servos are silent? A blown fuse

A blown 4 A fuse silences a whole plug at once: three servos of a hip, two of a knee, or the four of the neck. The page then says, for example, "No answer from left knee and left ankle. Check the left knee plug on the power board. If it sits well, its fuse F4 has blown." The fuses: F3 left hip, F4 left knee, F5 right hip, F6 right knee, F7 neck.

A fuse blows for a reason, so look for the damaged cable first. Then: battery out, heat one end, pull it up, then the other, and solder in one of the three spares. They lie flat and free on top for this.

## Plugs that can't be swapped

The adapter's socket (J9) is another kind than the five servo sockets, so no servo cable fits into it, and its own plug fits into none of theirs. The adapter's second servo socket gets closed with an empty plug. What still can go wrong:

| Mistake | What happens |
|---|---|
| Two servo cables swapped on the board | Nothing. All five sockets are alike, and each servo knows its own number. Only the fuse's name on the page would be wrong |
| The small TX plug (J12) in the adapter's bigger socket | He doesn't start. Without it in its own socket the servos never get power |
| An antenna's servo in a servo socket of the body | **It may die:** it wants 5 V and gets 12. Its cable doesn't reach, as long as nobody lengthens it |

By thinking it through, not tested.

## 12 V must never reach the head's computer

The adapter's serial wires lead straight to the Raspberry Pi. Its pins stand 0.5 V more than its 3.3 V (from the data sheet of the Compute Module 5, which has the same chip), and let so little current in that a resistor alone wouldn't help. So a small guard board sits on its pins, in the head:

- **470 ohm** in the wire that sends, **1 k** in the one that hears.
- Behind each, on the Pi's side, a **BAT85** diode that leads anything higher into the Pi's 3.3 V.
- **100 ohm** from there to ground. They take up more than both wires can bring, so the 3.3 V can't rise.

*Calculated:* if the adapter breaks and puts 12.6 V on both wires, the pins see at most 3.75 V, for as long as it lasts. 19 and 9 mA flow, and no part gets too hot. It also helps if these two wires get crushed against the servo cable in the neck. **It doesn't help the motion sensor's wires,** which run beside them. Their protection is the order in the bundle:

- Below, side by side: servo cable, second ground wire, the regulator's two ground wires, its two 12 V wires.
- On top: over the ground wires the sensor's SCL, 3.3 V, SDA and ground, over the 12 V wires the adapter's TX, ground and RX.

So a crushed bundle should short 12 V to ground first. *Calculated:* with good contact, up to 0.05 ohm, the servo cable's fuse opens after 2 to 3 ms and the main fuse after 35 to 50 ms, and until then no wire there has more than 3.6 V. With poor contact it can be more than the pins stand, and the computer can still die.

In the turn tray, tie both thin cables to the thick wires below them with a thread every 2 cm, or they roll over each other. At the tilt joint, where the wires part, put thin shrink tube over the sensor's four.

## Building it

From low to tall, so that the board lies flat while you solder. Printed on it: a name beside each part, a + for the capacitors, and an A where a diode's bent wire goes (its band is at the round end). Four names didn't fit: R11 is between R10 and C7, R14 between R13 and Q2, R16 between the ground wire and R8, R19 behind R18. The [layout drawing](handout/layout.pdf) shows them all.

After each step cut off the wires, 2 mm at most, and look at every joint through a magnifier: shiny, like a small cone, and no bridge to the next one. **The fuse F1 stays out, and the battery away, until step 9.**

1. **Flat parts:** the five 4 A fuses F3 to F7, 1 mm above the board, so that a cutter fits under them later. U2 with its notch to the back.
2. **Resistors, D3 and D5,** standing up. Measure each resistor first: the colors are easy to mix up.
3. **Small parts:** C3, C4, C6 to C8, F2 and F8. C3, C6 and C7 have their legs 2.5 mm apart, C4 and C8 5 mm. C7 touches R11: lean it away a little. F2 is marked for 0.05 A and F8 for 0.1 A: don't swap them. Then Q2, Q4 and U3 with their flat side as printed. They look the same, so read their names. D4 with its short leg to the square hole.
4. **Q1** lies on its back on the bare copper. Bend its legs 4 mm from the body, hold it with the nylon screw from below and the nut on top (below there are only 3 mm of room), solder the legs, then the tab's front edge. The tab carries the servos' voltage, so no metal screw.
5. **Tall parts:** D1 and D2, the capacitors C5, C9, C1 and C2 with their + side as printed (the long leg), then Q3, which stands.
6. **Sockets:** servos, J9, J12, tail, head, and the fuse holder. Solder one pin, look whether it sits flat, then the others.
7. **The main switch module, 2815:** set its slider to OFF first. Then its two rows of pins and four bits of 1 mm wire in the big holes: the legs of the second 1.5KE15A, each cut in two. It stands 2.5 mm above the board.
8. **Wires:** the neck's ground wire goes down through the bare hole behind J10, then up into its pad from below. The battery's wires go into their pads from above, then straight back over the edge, under the cable tie. Red is the one nearer the tail socket.
9. **Look for shorts, before the fuse goes in.** Meter on beep, one tip on the black battery wire:
   - It must **stay silent** at the red wire, at both fuse clips, at Q1's tab, at the middle pin of every servo socket, and at the tail socket's charger pin (3). A short chirp is only a capacitor filling.
   - It must **beep** at the ground pin of every servo socket (the square hole), of the adapter's and of the head socket.
   - Nothing may stick out over the front edge, the one with the two notches: right behind it the frame has carbon in it, which conducts.
   - Then from Q1's tab: it must **beep** at the middle pin of the five servo sockets. That checks the 4 A fuses. On ohms, the second pin of the adapter's socket shows 2 to 15: that's F8.
   - Meter on ohms, from U2's pin 16 to pin 8: 1,500 to 2,200.

   Only if all of that is right: fuse in, and on to the [checklist](#before-the-battery-goes-on), where the battery goes on through a car bulb.

**The adapter's cable:** cut the bought one's far ends off and crimp a servo plug onto three of its wires. Go by the pins, not by the colors, and check with the meter that J9's ground, 12 V and data arrive at G, V and S of that plug. Cut the fourth wire short and cover its end.

**The bought adapter** needs no soldering. Close its second servo socket with an empty plug and a drop of hot glue. Put both yellow caps on A: then it listens to the three wires from the head and not to USB. (On B while the servos get their numbers.) The board's TX plug, J12, has two wires that get joined into those three, close to the adapter:

![How the adapter is wired](adapter.png)

## What gets power when

Nobody needs a bench supply. Each thing gets its first volts from something that can't do much harm:

| For the first time | Fed by | Or an adjustable supply, set to |
|---|---|---|
| Each servo alone, to get its number | The 12.6 V charger, in the round socket of the bought adapter. It gives 2 A at most | 12 V, 1 A |
| This board alone | The battery through a **12 V, 21 W car bulb** | 12 V, 0.5 A |
| The 5 V regulator in the head, with nothing plugged in behind it | The same, by way of this board | 12 V, 0.5 A |
| The two antenna servos, one at a time | The head's 5 V, still through the bulb. The computer runs on its own USB-C charger, with its black plug off. **Never the 12.6 V charger:** 12 V kills these two | 12 V, 1 A, into this board, never into the servos |
| The computer and all the rest of the head | The battery itself. The bulb lets 6 to 9 W through, and the head usually needs about 10 | 12 V, 3 A |
| All 14 servos together | The battery itself, [on a strap](#the-first-switch-on) | None: servos that brake push current back, which a battery takes and most supplies don't |

Whoever can use **an adjustable supply with a current limit** may take it in place of the charger, the bulb and the battery, with the volts and the limit in the last column: set both before anything is connected, and when it runs into its limit, that says the same as a bulb that lights up. It goes to the adapter's green terminal for the servos, and to this board's battery plug for the rest. The check of the wrong chargers still needs the bulb.

**Never clip anything to the battery itself.** It has no switch, and only its own protection stands before a short. Pull its plug after each of these.

**The bulb's lead** goes between the battery's plug and the board's. Take one of the spare XT30 pairs and two pieces of 18 AWG wire, 10 cm each. The black one joins minus to minus. The red one gets cut close to the half that goes onto the battery, and the bulb is soldered in between. Check with the meter that plus arrives at plus. When it lights up, it gets hot: lay it on a plate.

**If the charger gives nothing without a battery:** nobody has tried it. Then the battery feeds the servos, too, through the bulb: solder two bits of wire to a spare XT30 half that fits the lead, and screw them into the adapter's green terminal, plus where it says so. A servo that pulls hard makes the bulb glow and the volts sag, which does no harm.

## Before the battery goes on

One sitting, for the finished board without servos. You need the meter, a 9 V block, the 12.6 V charger, clip leads, the bulb's lead, and a stand-in for the tail's plug: five bits of wire, each with a spare Micro-Fit contact crimped on, for the tail socket's pins 1, 2, 3, 4 and 6. "Key in" means pin 2 clipped to pin 1 and to pin 4. Let their bare ends touch nothing else.

- [ ] **The guard for the computer's pins,** before it goes onto the computer. The 9 V block's plus on the two wires that carry the servos' messages, its minus on ground: the guard's contacts for pins 32 and 33 have less than 3 V. About 9 V there means that a diode or the 100 ohm is missing or the wrong way round.
- [ ] **No short.** The battery through the bulb, then the key in: the bulb stays dark, and the head socket has the battery's volts, 10 to 12.6. With the key out it has none.
- [ ] **The timer's light.** Battery and bulb stay on, the key is in. The computer lies on the table with the guard on its pins, runs on a USB-C charger, and is joined to J12 and nothing else. Let it send messages for 20 seconds (below). "SERVOS ON" comes on, and goes out 0.3 to 0.7 s after the last one. While it's on, taking off either of the key's two clips turns it off, too.
- [ ] **Wrong chargers.** Battery off, key open. The bulb sits where the battery goes: join both pins at the free end of its lead with a clip lead. The charger goes to pin 3 (plus) and pin 6 (minus), and the bulb lights up. It stays fully dark when the 9 V block sits in between (its minus on the charger's plus, its plus on pin 3), and when the charger's two wires are swapped.
  - The charger's plug is hard to clip. In the round socket of the bought adapter it gives the same volts to the green terminal, where two bits of wire are easier.
  - If the charger gives nothing without a battery, this one can't be done. Then stay with the first charge and see with the meter that the battery's volts rise, and be all the more careful to use only this charger.

All four right: the board may go into him. If one isn't, look at the solder joints of that part first.

This sends messages from the computer, a ping to servo 1 twenty times a second:

```
uv run --with pyserial python -c "import serial, time; port = serial.Serial('/dev/ttyAMA4', 1000000); [(port.write(bytes([255, 255, 1, 2, 1, 251])), time.sleep(0.05)) for _ in range(400)]"
```

If it doesn't find `/dev/ttyAMA4`, the line `dtoverlay=uart4-pi5` is missing in the computer's `config.txt`.

## The first switch-on

Hang him on a strap so that his feet touch nothing, with a hand at the key on his back. The key takes the servos' power away at once. Press it, let the computer start, and run [`uv run switch_on.py`](../../robot/README.md#the-real-servos) in robot/: it wakes the servos and holds every joint where it is.

- [ ] **All 14 servos come on,** and the main fuse stays whole.
- [ ] **They let go when the program is frozen:** from a second window `kill -STOP` and the number the program shows, 2 seconds later `kill -CONT`. The light goes out in between, and nothing jerks when it comes back.
- [ ] **Nothing gets hot.** After five minutes, feel each servo and hold a finger close to the power board.

Then `uv run motion_sensor.py`, which has somebody tilt him by hand, and [`uv run main.py --real --strap`](../../robot/README.md#walking-without-the-simulator). It asks before each step: standing in the air, steps in the air, down onto the floor, and last his level: let go of him on a flat floor, and he stands still for up to 25 seconds and learns how crooked his motion sensor sits.

Everything else he shows in use. What to do then:

| He shows | Then |
|---|---|
| Many wrong answers from the servos | Only while the neck moves: other wires there. All the time: more adapters, one for each leg. From one leg: an extra ground wire for it, into the neck's ground pad, J10 |
| Wrong readings from the motion sensor | Slower first, 100 kHz instead of 400. If that isn't enough, its other way of talking, SPI, with two more wires. The program for that isn't written yet |
| The main fuse F1 opens while he walks or gets up | A 10 A one, and a lower limit in the program |
| He gets hot at the back while charging | A charger with 12.6 V and only 1 A |

**Will it work the first time?** My guess: about 70 percent as it is, about 90 percent after a small repair by hand (another resistor, a wire), and 10 percent that a new board is needed. The biggest doubts are the long wires to the servos and that nobody has soldered this board before.

## Numbers

*Calculated* with [simulate.py](simulate.py), [drops.py](drops.py) and [narrow_copper.py](narrow_copper.py), 45 C air:

- **Switching on:** the servos' supply comes 0.2 to 0.5 s after the first message and rises for about 0.2 s, with 1.6 A at most, even with 1000 uF in each servo.
- **A shorted servo cable:** a hard short takes 45 A at most and opens its fuse within 2 ms, and at most 7 percent of what the main fuse can take is used up. A weak one of 8 A can take seconds.
- **Switched on into a short:** 8 to 10 A for 0.12 to 0.15 s. Q1 gets 53 to 67 degrees warmer inside. From 55 C while walking that's 122 C at most, and from 80 C, after his highest allowed current, 147 C. Its limit is 175 C.
- **All servos stuck (12 A or more):** the 7.5 A fuse opens within 5 s, Q1 at 57 C. With a 10 A fuse it could take minutes, and Q1 would be at 164 C after one. That's why it's 7.5 A.
- **Highest currents in simulation, with 2.7 A for the head:** 10.2 A for 20 ms, 9.2 A for 0.1 s, 6.5 A for 1 s, 4.6 A in the mean while getting up. The fuse carries 8.25 A for hours, and 10.1 A for at least 0.75 s.
- **Volts lost on the board** at 7 A: under 0.05 V in the copper.
- **Narrow places in the wide copper:** the tightest is 0.2 mm wide, in the ground at (10.7, 26.2) on the top, and 1.3 A of 7 A run through it. It gets about 1 degree warmer than the copper around it, and 91 degrees for a moment when a servo cable is shorted. If it were missing altogether, the ground would lose 46 mV instead of 24.
- **The timer hears every message:** at least 2.9 V arrive where 2.0 are enough, and each message has a low part seven times as long as the timer needs. Servos without power can't disturb it, because J12 takes the signal off in front of the adapter. (Board v3 listened on that wire, and it was close.)
- **A shaken key contact:** the main switch holds on for 0.12 s and the timer for 0.026 s, with a nearly empty battery and the worst parts 0.085 and 0.008 s.
- **Heat,** once it has settled: F1, Q1 and U1 about 85 degrees above the air at 7 A without a break, and about 17 while he walks. While charging with 2 A, D2 about 85. That is with still air inside the body, on the careful side.
- **The long wire from the head** leaves 0.45 of the 0.5 us between a bit's edge and its middle, with 150 pF of wire and the 470 ohm. Nobody has tried it.

## For the next version

Neither is worth a new board. If it gets changed anyway:

1. **Widen the ground's bridge at (10.7, 26.2).** The wide charging wire on the top ends right below it, at (10.7, 26.9) in [copper.py](copper.py). Ending 0.5 mm earlier, with its three holes moved along, it leaves 0.7 mm instead of 0.2.
2. **Widen the ground under R13, at (27.7, 10.4).** It is 0.24 mm wide there, because a thin wire of the servos' supply passes 0.5 mm above that supply's own wide copper. Let it run inside that copper.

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
<kicad>/bin/python build_board.py --shapes              the finished board's copper as numbers, for the two that need it
uv run narrow_copper.py                                 where the wide copper is narrow, the real amps there, and whether it holds
python build_all.py <kicad>                             all of the above in one go, with KiCad's two checks
uv run simulate.py                                      switch-on, shorts, stuck servos, wrong chargers
uv run drops.py                                         volts lost and heat in the copper
cd ../model && uv run python ../power-board-v3/make_shapes.py    3D shapes
uv run adapter.py                                       the picture of the adapter
uv run handout.py <kicad>                               the handout, checked in an empty folder
```

`<kicad>` is where KiCad 10 is installed.
