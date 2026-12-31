# Every cable of Bob

Written by `uv run wiring.py` from the 3D model, so don't change it by hand. Nothing here is built yet: cut a wire only after laying a string along its real way.

Color of the real wires: not decided yet. The lengths have room for the bends and 12 mm to strip at each end.

**22 AWG fine** is the wire with 168 thin strands, for everything that bends as he moves: [which one and why](bending_wire.md). By our calculation ordinary wire of the same thickness breaks there several times sooner. **29 AWG** is a thin one with 51 strands, for the signals up the neck. All the others can be ordinary silicone wire.

**Every cable gets the multimeter before it goes in:** each wire beeps from one end to the other, and no two of them beep together. A servo cable with plus on the data wire kills servos.

## To cut and crimp

| Cable | From | To | Wires | Cut to | First end | Second end |
|---|---|---|---|---|---|---|
| Battery to its plug, plus | Battery pack | Battery plug, battery's half | 1 x 22 AWG | its own, about 80 mm | bare wire 22 AWG | solder cup |
| Battery to its plug, minus | Battery pack | Battery plug, battery's half | 1 x 22 AWG | its own, about 80 mm | bare wire 22 AWG | solder cup |
| Plug to power board, plus | Battery plug, robot's half | Power board | 1 x 18 AWG | 80 mm | solder cup | 18 AWG wire, soldered |
| Plug to power board, minus | Battery plug, robot's half | Power board | 1 x 18 AWG | 80 mm | solder cup | 18 AWG wire, soldered |
| Charging jack, plus | Charging jack | Power board | 1 x 22 AWG | 110 mm | solder tag 2.8 mm | Micro-Fit 3.0, 6 pins |
| Charging jack, minus | Charging jack | Power board | 1 x 22 AWG | 120 mm | solder tag 2.8 mm | Micro-Fit 3.0, 6 pins |
| Power button, supply | Power board | Button's little board | 1 x 26 AWG | 110 mm | Micro-Fit 3.0, 6 pins | solder hole 1.0 mm |
| Power button, main switch | Button's little board | Power board | 1 x 26 AWG | 90 mm | solder hole 1.0 mm | Micro-Fit 3.0, 6 pins |
| Power button, timer | Button's little board | Power board | 1 x 26 AWG | 80 mm | solder hole 1.0 mm | Micro-Fit 3.0, 6 pins |
| Power button, light | Power board | Button's little board | 1 x 26 AWG | 80 mm | Micro-Fit 3.0, 6 pins | solder hole 1.0 mm |
| Power button, ground | Button's little board | Power board | 1 x 26 AWG | 70 mm | solder hole 1.0 mm | Micro-Fit 3.0, 6 pins |
| Servo board, data | Servo board | Power board | 3 x 22 AWG | 190 mm | Molex 5264 3-pin | JST PH, 4 pins |
| Servo board, what the computer sends | Servo board | Power board | 2 x 26 AWG | 220 mm | 2.54 mm pins | JST PH, 2 pins |
| Cable to the left leg | Power board | Left hip turn servo | 3 x 22 AWG fine | 90 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the left knee | Power board | Left knee servo | 3 x 22 AWG fine | 370 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the left hip side servo | Left hip turn servo | Left hip side servo | 3 x 22 AWG fine | 200 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the left hip swing servo | Left hip side servo | Left hip swing servo | 3 x 22 AWG fine | 160 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the left ankle servo | Left knee servo | Left ankle servo | 3 x 22 AWG | not cut, 150 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the right leg | Power board | Right hip turn servo | 3 x 22 AWG fine | 90 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the right knee | Power board | Right knee servo | 3 x 22 AWG fine | 370 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the right hip side servo | Right hip turn servo | Right hip side servo | 3 x 22 AWG fine | 200 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the right hip swing servo | Right hip side servo | Right hip swing servo | 3 x 22 AWG fine | 160 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the right ankle servo | Right knee servo | Right ankle servo | 3 x 22 AWG | not cut, 150 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the neck | Power board | Neck servo | 3 x 22 AWG | not cut, 150 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the head nod servo | Neck servo | Head nod servo | 3 x 22 AWG fine | 130 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the head turn servo | Head nod servo | Head turn servo | 3 x 22 AWG fine | 640 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Cable to the head tilt servo | Head turn servo | Head tilt servo | 3 x 22 AWG fine | 150 mm | Molex 5264 3-pin | Molex 5264 3-pin |
| Neck, second ground wire | Power board | Blank plug | 1 x 22 AWG fine | 590 mm | 22 AWG wire, soldered | 22 AWG wire |
| Regulator, plus (two wires) | Power board | 5 volt regulator | 2 x 22 AWG fine | 530 mm | Micro-Fit 3.0, 4 pins | two solder holes 1.02 mm, 2.54 apart |
| Regulator, minus (two wires) | Power board | 5 volt regulator | 2 x 22 AWG fine | 520 mm | Micro-Fit 3.0, 4 pins | two solder holes 1.02 mm, 2.54 apart |
| Servo board to the computer | Servo board | Pin guard | 3 x 29 AWG | 600 mm | 2.54 mm pins | 3 solder holes 1.0 mm |
| Motion sensor to the computer | Motion sensor | Raspberry Pi 5 with fan | 4 x 29 AWG | 580 mm | SH1.0 4-pin (Qwiic) | crimped contacts in a 2 x 7 housing over pins 1 to 14 |
| Regulator to computer, 5 V | 5 volt regulator | Raspberry Pi 5 with fan | 1 x 22 AWG | 270 mm | solder hole 1.02 mm | 2 crimped contacts in the 2 x 7 housing over pins 1 to 14 |
| Regulator to computer, ground | 5 volt regulator | Raspberry Pi 5 with fan | 1 x 22 AWG | 280 mm | solder hole 1.02 mm | 2 crimped contacts in the 2 x 7 housing over pins 1 to 14 |
| Regulator to lever connector, 5 V | 5 volt regulator | Head's 5 V connector | 1 x 22 AWG | 300 mm | solder hole 1.02 mm | bare wire, 11 mm, 24 to 12 AWG |
| Regulator to lever connector, ground | 5 volt regulator | Head's ground connector | 1 x 22 AWG | 260 mm | solder hole 1.02 mm | bare wire, 11 mm, 24 to 12 AWG |
| Hearing board, 5 V | Head's 5 V connector | Hearing and voice board | 1 x 26 AWG | 110 mm | bare wire, 11 mm, 24 to 12 AWG | wire in the plug, PH2.0 |
| Hearing board, ground | Head's ground connector | Hearing and voice board | 1 x 26 AWG | 160 mm | bare wire, 11 mm, 24 to 12 AWG | wire in the plug, PH2.0 |
| Head's little board, 5 V | Head's 5 V connector | Head's little board | 1 x 22 AWG | 140 mm | bare wire, 11 mm, 24 to 12 AWG | solder hole 1.0 mm |
| Head's little board, ground | Head's ground connector | Head's little board | 1 x 22 AWG | 190 mm | bare wire, 11 mm, 24 to 12 AWG | solder hole 1.0 mm |
| Antennas' servo board, 5 V | Head's little board | Antennas' servo board | 1 x 22 AWG | 80 mm | solder hole 1.0 mm | screw terminal |
| Antennas' servo board, ground | Head's little board | Antennas' servo board | 1 x 22 AWG | 100 mm | solder hole 1.0 mm | screw terminal |
| Left eye | Head's little board | Left eye screen | 3 x 28 AWG | 90 mm | 3 solder holes 1.0 mm | SH1.0 12-pin |
| Right eye | Head's little board | Right eye screen | 3 x 28 AWG | 180 mm | 3 solder holes 1.0 mm | SH1.0 12-pin |
| Headlamp | Head's little board | Headlamp | 2 x 26 AWG | 140 mm | the lamp's plug, JST PH | 2 wires, soldered flat onto the star |
| Antennas' USB cable | USB plug of the antennas' cable | Antennas' USB plug | 1 x thin USB 2 cable | 380 mm | 4 solder joints | molded on |
| Left antenna servo | Left antenna servo's plug | Left antenna servo | 3 x its own cable | its own, about 150 mm | its own 150 mm cable | its own 150 mm cable with a Molex 5264 3-pin plug |
| Right antenna servo | Right antenna servo's plug | Right antenna servo | 3 x its own cable, made longer with 3 x 26 AWG | its own, about 210 mm | its own 150 mm cable | its own 150 mm cable with a Molex 5264 3-pin plug |
| Depth camera's USB cable | USB plug of the depth camera's cable | Depth camera's USB plug | 1 x thin USB 2 cable | 360 mm | 4 solder joints | molded on |
| Color camera's flat cable | Wide camera | Raspberry Pi 5 with fan | 1 x flat cable, 300 mm | its own, about 300 mm | ribbon, 15-pin 1 mm, 16 mm wide | ribbon, 22-pin 0.5 mm |
| Hearing board's USB cable | USB plug of the hearing board's cable | Hearing and voice board | 3 x thin USB 2 cable without its jacket | 300 mm | 4 solder joints | PH2.0 4-pin, locking |
| Microphones' flat cable | Microphone ring | Hearing and voice board | 1 x flat cable, 50 mm | its own, about 50 mm | ribbon, 24-pin 0.5 mm | ribbon, 24-pin 0.5 mm |
| Speaker | Hearing and voice board | Speaker | 2 x 26 AWG | 260 mm | PH2.0 2-pin | JST GH 2-pin on its own 65 mm wire |
| Eyes' data | Raspberry Pi 5 with fan | Head's little board | 1 x 29 AWG | 240 mm | 1 crimped contact in the 2 x 7 housing over pins 1 to 14 | solder hole 1.0 mm |
| Lamp's switch | Raspberry Pi 5 with fan | Head's little board | 1 x 29 AWG | 240 mm | 1 crimped contact in the 2 x 7 housing over pins 1 to 14 | solder hole 1.0 mm |
| Cooler's fan | Raspberry Pi 5 with fan | Raspberry Pi 5 with fan | 4 x its own cable | its own, about 47 mm | SH1.0 4-pin | from inside the fan |

Wire in all, without anything spare: 0.2 m of 18 AWG, 2.4 m of 22 AWG, 10.4 m of 22 AWG fine, 1.9 m of 26 AWG, 0.8 m of 28 AWG, 4.6 m of 29 AWG, 0.7 m of thin USB 2 cable, 0.9 m of thin USB 2 cable without its jacket.

## What to watch for

- **Battery to its plug, plus:** carries 11.1 V. The battery's own wire, about 80 mm and 22 AWG in our notes: measure it. Shorten it to 50 mm when you solder the plug on. Do one wire after the other, so that two bare ends can never touch: this battery has no switch.
- **Battery to its plug, minus:** carries ground. The battery's own wire, about 80 mm and 22 AWG in our notes: measure it. Shorten it to 50 mm when you solder the plug on. Do one wire after the other, so that two bare ends can never touch: this battery has no switch.
- **Plug to power board, plus:** carries 11.1 V. Soldered to the board, with the robot's half of the plug on its end. Keep it this short: nothing before the fuse protects it.
- **Plug to power board, minus:** carries ground. Soldered to the board, with the robot's half of the plug on its end. Keep it this short: nothing before the fuse protects it.
- **Charging jack, plus:** carries 11.1 V. On the tail's locking plug. Charging works while he is switched off.
- **Charging jack, minus:** carries ground. On the tail's locking plug. Solder the button's ground wire onto it a little before the plug: two wires are too thick for one contact.
- **Power button, supply:** carries signal. On the tail's locking plug. It only carries a few thousandths of an ampere. Solder it to the little board behind the key. Fold its other bare end double before you press the plug's contact on, because the contact is made for thicker wire, and pull on it afterward.
- **Power button, main switch:** carries signal. On the tail's locking plug. It only carries a few thousandths of an ampere. Solder it to the little board behind the key. Fold its other bare end double before you press the plug's contact on, because the contact is made for thicker wire, and pull on it afterward.
- **Power button, timer:** carries signal. On the tail's locking plug. It only carries a few thousandths of an ampere. Solder it to the little board behind the key. Fold its other bare end double before you press the plug's contact on, because the contact is made for thicker wire, and pull on it afterward.
- **Power button, light:** carries signal. On the tail's locking plug. It only carries a few thousandths of an ampere. Solder it to the little board behind the key. Fold its other bare end double before you press the plug's contact on, because the contact is made for thicker wire, and pull on it afterward.
- **Power button, ground:** carries ground. It only carries a few thousandths of an ampere. Solder one end to the little board behind the key, the other onto the charging jack's ground wire, a little before the tail's plug.
- **Servo board, data:** carries 11.1 V, ground and servo data. Plug with four wires for the power board (Adafruit 3955), the fourth cut short, and a servo plug crimped onto the other end. Its 11.1 V only feeds the servo board: at most 0.1 A, and only while the servos have power.
- **Servo board, what the computer sends:** carries signal and ground. Plug with two wires for the board (Adafruit 261), lengthened. Join its two wires into the sending wire and the ground of servo_link, close to the servo board's plug.
- **Cable to the left leg:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move.
- **Cable to the left knee:** carries 11.1 V, ground and servo data. Feeds the knee and, through it, the ankle. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. If it breaks or comes loose, both go limp and he falls, so tie it down close to both plugs.
- **Cable to the left hip side servo:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. It bends at every step, and nobody says how thin the strands in a servo's own cable are.
- **Cable to the left hip swing servo:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move.
- **Cable to the left ankle servo:** carries 11.1 V, ground and servo data. 
- **Cable to the right leg:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move.
- **Cable to the right knee:** carries 11.1 V, ground and servo data. Feeds the knee and, through it, the ankle. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. If it breaks or comes loose, both go limp and he falls, so tie it down close to both plugs.
- **Cable to the right hip side servo:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. It bends at every step, and nobody says how thin the strands in a servo's own cable are.
- **Cable to the right hip swing servo:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move.
- **Cable to the right ankle servo:** carries 11.1 V, ground and servo data. 
- **Cable to the neck:** carries 11.1 V, ground and servo data. A servo's own 15 cm cable, not cut.
- **Cable to the head nod servo:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move.
- **Cable to the head turn servo:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. A servo's own 15 cm cable is too short for the way. It goes down to the front deck and from there up again with the head's other wires. Straight up from the nod servo, it would get pinched when he nods.
- **Cable to the head tilt servo:** carries 11.1 V, ground and servo data. Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs. A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move.
- **Neck, second ground wire:** carries ground. Soldered to the board. At the other end one contact in the blank plug, held by a drop of hot glue.
- **Regulator, plus (two wires):** carries 11.1 V. Lies in the flat bundle up the neck. Both pairs share one locking plug at the board. The regulator sits beside the computer, so its 5 volts don't sag on a long wire.
- **Regulator, minus (two wires):** carries ground. Lies in the flat bundle up the neck. Both pairs share one locking plug at the board. The regulator sits beside the computer, so its 5 volts don't sag on a long wire.
- **Servo board to the computer:** carries what the computer sends, ground and what the servos answer. The wire with 51 thin strands (bending_wire.md), side by side and flat all the way through the neck. Not twisted: that would be too thick for the tray. Tie them with thread every 2 cm, loosely, so that they can slide a little. In the turn tray they are tied to the regulator's plus wires. If one breaks, the servos lose their power within 0.7 s and he falls.
- **Motion sensor to the computer:** carries clock, 3.3 V, data and ground. The wire with 51 thin strands (bending_wire.md), side by side and flat all the way through the neck. Not twisted: that would be too thick for the tray. Tie them with thread every 2 cm, loosely, so that they can slide a little. In this order, so that the two signals don't touch, and with ground beside the 11.1 V wires. In the turn tray they are tied to the regulator's ground wires. The first plug is cut off a ready-made cable, PRT-17258.
- **Regulator to computer, 5 V:** carries 5 V. Goes up in front of the bar over the regulator and along the right rail of the deck, then round the computer's front edge to its pins. Solder two pieces of the same wire, both 25 mm long, to its end, one for each pin. Like that both pins carry the same. Put a tie round both wires behind the computer, so they can't swing.
- **Regulator to computer, ground:** carries ground. Goes up in front of the bar over the regulator and along the right rail of the deck, then round the computer's front edge to its pins. Solder two pieces of the same wire, both 25 mm long, to its end, one for each pin. Like that both pins carry the same. Put a tie round both wires behind the computer, so they can't swing.
- **Regulator to lever connector, 5 V:** carries 5 V. Goes up in front of the bar over the regulator, along the right rail of the deck and down in front.
- **Regulator to lever connector, ground:** carries ground. Goes up in front of the bar over the regulator, along the right rail of the deck and down in front.
- **Hearing board, 5 V:** carries 5 V. Silicone wire, at most 1.5 mm thick, so measure it first: the plug points down, only a thin wire can turn between it and the floor, and its contacts take no thicker one. Fold the bare end double for the lever connector. In the green terminal of this board 5 V would do nothing: it wants 12 V. That terminal stays empty.
- **Hearing board, ground:** carries ground. Silicone wire, at most 1.5 mm thick, so measure it first: the plug points down, only a thin wire can turn between it and the floor, and its contacts take no thicker one. Fold the bare end double for the lever connector. In the green terminal of this board 5 V would do nothing: it wants 12 V. That terminal stays empty.
- **Head's little board, 5 V:** carries 5 V. For the eyes, the lamp and the antennas.
- **Head's little board, ground:** carries ground. For the eyes, the lamp and the antennas.
- **Antennas' servo board, 5 V:** carries 5 V. After the fuse. The board says 9 to 12.6 V, but it only passes this voltage on to the servos, and they want 5 V.
- **Antennas' servo board, ground:** carries ground. After the fuse. The board says 9 to 12.6 V, but it only passes this voltage on to the servos, and they want 5 V.
- **Left eye:** carries 5 V, ground and eye data. Three thin wires side by side. A cable with this plug comes with the eye: keep the wires of pins 1 (ground), 2 (5 V) and 12 (data), and pull the other nine out of the plug. If it is too short, solder on wire of 28 AWG, the thickest that fits this plug.
- **Right eye:** carries 5 V, ground and eye data. Three thin wires side by side. A cable with this plug comes with the eye: keep the wires of pins 1 (ground), 2 (5 V) and 12 (data), and pull the other nine out of the plug. If it is too short, solder on wire of 28 AWG, the thickest that fits this plug.
- **Headlamp:** carries lamp plus and lamp minus. A bought plug with two wires, soldered to the lamp. If you make it longer, start 60 mm or more from the plug: before that there is no room for a joint. The solder may stand up 2 mm at most, or it touches the reflector's metal coat.
- **Antennas' USB cable:** carries USB 2. Bought with its USB-C plug, the other end cut off. Solder the low USB-A plug onto the four wires, as ../power-board/review/head-5v.md says.
- **Left antenna servo:** carries 5 V, ground and servo data. Long enough to plug it in while the back of the head stands beside the rest. Both plugs fit both sockets, and either way works: each servo has its own number.
- **Right antenna servo:** carries 5 V, ground and servo data. Long enough to plug it in while the back of the head stands beside the rest. Both plugs fit both sockets, and either way works: each servo has its own number. This one needs about 60 mm more than its own 150: solder three short wires in, at three different places. There is room for the joints 75 to 105 and 125 to 165 mm from the plug.
- **Depth camera's USB cable:** carries USB 2. Bought with its USB-C plug, the other end cut off. Solder the low USB-A plug onto the four wires, as ../power-board/review/head-5v.md says. Drawn as thick as the USB 3 cable that the camera may need one day. Plug it into the computer before the back goes on.
- **Color camera's flat cable:** carries the camera's picture. Raspberry Pi's cable for the Pi 5, the 22 narrow contacts at the computer. It has 15 contacts at the camera: look at the camera's socket first, for if that has 22, the cable needs 22 at both ends. The first 3 cm at the camera are 16 mm wide. Fold it over once at 45 degrees, 64 mm from its wide end, and press the fold flat with a finger, not with a tool. The spare length lies in five loose layers in the corner in front of the computer.
- **Hearing board's USB cable:** carries USB data plus, USB data minus and ground. What is left of the antennas' cable, with its jacket and shield taken off. The white and green wires go to the two middle contacts of the locking plug and stay twisted up to there. The black one is soldered onto the ground wire 3 cm before the plug. The red one is cut off at both ends: the regulator feeds this board, and its 5 V must not meet the computer's.
- **Microphones' flat cable:** carries the four microphones. 24 contacts, 0.5 mm apart. Fold it twice at 45 degrees, 11.5 and 19.5 mm from its end at the microphones, first forward and then to the left again, like a Z: the two sockets are 8 mm apart sideways. Never fold the 5 mm at its ends. The one in the box is 200 mm long, too much for the 25 mm between the two boards. Look at it first: a short one has to have its contacts on the same sides.
- **Speaker:** carries speaker plus and speaker minus. The speaker's own wire is 65 mm long and has a plug that doesn't fit. Cut that plug off and solder on longer wires with a PH plug, as for the lamp. It can be plugged in from above while the hood is off.
- **Eyes' data:** carries eye data. For both eyes. Soldered to the little board. Its other end gets a crimped contact and goes into the black housing on the computer's pins 1 to 14.
- **Lamp's switch:** carries lamp switch. Switches the lamp. Soldered to the little board. Its other end gets a crimped contact and goes into the black housing on the computer's pins 1 to 14.
- **Cooler's fan:** carries 5 V, ground, speed and how fast it turns. Hangs on the cooler's fan. Its plug goes into the small socket beside the pins.

## Not in the 3D model yet

| From | To | Wire | Length | Why |
|---|---|---|---|---|
