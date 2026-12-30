"""How the circuit drawing is laid out: blocks, the parts in them, and the wires between their pins.

Everything counts in half steps (1.27 mm) from the block's corner, x to the right and y down.
parts    name x y [turn] [m]     m: mirrored. "Q2/2" is the second half of Q2
wires    from pin to pin, or from a place like 32,24. "x40" goes sideways to 40, "y30" up or down to 30. Without them
         it goes sideways first
names    net x y way             a label on a wire: the same name in another block is the same wire
grounds  x y                     a ground symbol where some wires end
Pins on ground that no wire mentions get a ground symbol of their own. make_board.py checks that the drawing joins
exactly what design.py says.
"""

PAGE = 478, 252
FLAGS = ("GND", "CHG_IN", "USB_VCC", "Q3V3", "QGND", "RTN")  # nets fed from outside, so KiCad's check knows they have power
BLOCKS = [
    dict(title="1. Battery in, and its sensor", at=(14, 14), size=(152, 64),
         note="VP has power whenever the battery is plugged in. Q1 blocks a backward battery. R2 measures the current, U6 reports it over the motion sensor's cable.",
         parts="J1 16 20; F1 40 20 90; Q1 56 22 90; R1 56 31; C1 64 23; R2 78 20 90; C2 98 23; C3 109 23; D1 121 23 270; "
               "R31 75 28; R32 81 28; C23 78 33 90; U6 106 39; J10 142 37 m; C24 121 36 180; F3 110 55",
         wires="J1.1 F1.1; F1.2 Q1.5; Q1.4 R1.1; Q1.1 R2.1; C1.1 y20 R2.1; C1.2 Q1.4; R2.2 x132; C2.1 y20; C3.1 y20; D1.1 y20; "
               "R2.1 R31.1; R2.2 R32.1; R31.2 y41 U6.10; R32.2 y39 U6.9; C23.1 R31.2; C23.2 R32.2; "
               "U6.6 J10.2; U6.4 J10.3; U6.5 J10.4; C24.1 y39; U6.2 x93 y52 x118 y47 U6.7; U6.1 x93; F3.1 y52; U6.8 x94; J10.1 x132",
         names="VBAT 32 20 right; VF 46 20 right; VQ 67 20 right; Q1_GATE 57 26 right; VP 132 20 right; SENSE_P 84 41 right; SENSE_N 84 39 right; VP 94 43 left; Q3V3 118 39 right; SDA 118 41 right; SCL 118 43 right; "
               "QGND 98 52 right; QGND 132 37 left; QGND 121 33 up"),
    dict(title="2. Head supply", at=(170, 14), size=(142, 52),
         note="U2 is an electronic fuse. The slide switch turns it on, and it cuts off above 5 A. Switch off and on to try again.",
         parts="U2 52 24; JP3 52 10; R3 15 26 90; R4 23 29; C4 30 29; R5 86 31; C5 79 33; C6 72 35; C7 92 27; D2 103 27 270; R7 113 27; D3 113 34 90; J2 132 24 m",
         wires="32,24 U2.1; JP3.1 x35 y24; JP3.2 x69 y24; R3.2 U2.6; R4.1 y26; C4.1 y26; U2.12 x35 y38; U2.11 x35; U2.10 x35; "
               "U2.17 J2.1; J2.2 x121 y24; J2.3 x121 y34; J2.4 x121; C7.1 y24; D2.1 y24; R7.1 y24; R7.2 D3.2; U2.8 R5.1; U2.7 C5.1; U2.15 C6.1; U2.9 x68 y40; U2.4 x68; 8,26 R3.1",
         names="VP 32 24 left; SW_ON 8 26 left; HEAD_EN 24 26 right; VHEAD 105 24 right; U2_LIMIT 73 28 right; U2_TIMER 70 30 right; U2_SLOPE 67 32 right; LED_ON 113 31 left",
         grounds="35 38; 121 34; 68 40"),
    dict(title="3. Servo supply", at=(14, 82), size=(152, 54),
         note="U1 is an electronic fuse too: on only while block 4 allows it, off above 12 A for 0.1 s or 25 A at once, and off until the computer asks again.",
         parts="U1 52 26; D5 52 14; JP2 52 7; R8 15 28 90; R9 23 31; C8 30 31; R10 86 33; C9 79 35; C10 72 37; C11 93 29; C12 103 29; C13 113 29; C14 123 29; D4 133 29 270; R12 142 29; D6 142 36 90",
         wires="32,26 U1.1; D5.1 x35 y26; D5.2 x69 y26; JP2.1 x35 y14; JP2.2 x69 y14; R8.2 U1.6; R9.1 y28; C8.1 y28; U1.12 x35 y40; U1.11 x35; U1.10 x35; "
               "U1.17 x148; C11.1 y26; C12.1 y26; C13.1 y26; C14.1 y26; D4.1 y26; R12.1 y26; R12.2 D6.2; U1.13 x69; U1.8 R10.1; U1.7 C9.1; U1.15 C10.1; U1.9 x68 y42; U1.4 x68; 8,28 R8.1",
         names="VP 32 26 left; VHEAD 8 28 left; SERVO_EN 24 28 right; VS 148 26 right; SERVO_GOOD 69 28 right; U1_LIMIT 73 30 right; U1_TIMER 70 32 right; U1_SLOPE 67 34 right; LED_SERVO 142 33 left",
         grounds="35 40; 68 42"),
    dict(title="4. Stop", at=(170, 70), size=(142, 66),
         note="Servos on only while the computer holds DTR on, keeps RTS off, and sends the servos something at least every 0.5 s. Everything else means off:\nport closed, program crashed or frozen, cable out.",
         parts="U11 38 28; C27 80 27; R37 60 27; C26 71 33; R38 70 40 90; R39 81 43; JP5 73 50 180; Q2/2 93 40; R14 95 31; R13 104 23; C15 111 31; JP1 118 32 270; Q2/1 126 28",
         wires="16,28 U11.2; 16,30 U11.3; U11.8 x57 y24 C27.1; R37.1 y24; U11.7 C26.1; R37.2 y30; U11.6 x56 y36 C26.2; U11.5 R38.1; R38.2 Q2.5; R39.1 y40; JP5.1 x79 y40; JP5.2 x66; "
               "Q2.3 R14.2; Q2.4 y48; R14.1 y28 Q2.2; R13.2 y28; R13.1 y17; C15.1 y28; JP1.1 y28; Q2.6 y20",
         names="TXDEN 16 28 left; RTS_N 16 30 left; 3V3 68 24 up; TIMER_RC 64 30 right; TIMER_C 58 36 right; TIMER_OUT 57 40 right; ALIVE 83 40 right; RTS_N 66 50 left; STOP_DRAIN 95 35 right; DTR_N 95 48 down; STOP 97 28 right; VHEAD 104 17 up; SERVO_EN 128 20 up"),
    dict(title="5. Tail: charging jack and slide switch", at=(316, 14), size=(148, 58),
         note="U3 stands 60 V either way round. It charges at up to 2.2 A from 6.6 to about 14.5 V, with the robot on or off. The jack's own contact holds it off while no plug is in.",
         parts="J8 20 20; F2 49 28 270; C16 68 23; R15 79 23; R16 79 29; R17 79 35; R19 69 45 90; U3 108 20; R18 130 29",
         wires="J8.1 U3.1; C16.1 y20; R15.1 y20; J8.2 x60 y45 R19.1; R19.2 x96 y28 U3.7; R15.2 x85 y22 U3.3; R16.2 x87 y24 U3.5; J8.3 F2.2; F2.1 x55; J8.6 x38; U3.15 x124; U3.11 R18.1; U3.8 x122 y36 x130 y32 R18.2; 134,36 x130; R17.2 y40; U3.6 x96",
         names="CHG_IN 70 20 right; CHG_SENSE 38 22 right; CHG_ON 84 45 right; CHG_UV 88 22 right; CHG_OV 88 24 right; SW_FEED 37 28 right; VP 55 28 right; SW_ON 38 30 right; VP 124 20 right; CHG_LIMIT 120 26 right; RTN 134 36 right; RTN 79 40 down; RTN 96 26 left"),
    dict(title="6. USB chip", at=(14, 140), size=(190, 64),
         note="Takes the place of a bought servo adapter. TXDEN is high exactly while the chip sends, so it switches the drivers by itself. The program sets its DTR and RTS wires.",
         parts="J9 14 24; L1 40 8 90; C17 52 11; C18 60 11; D7 54 26; C21 76 21; C20 84 31; R21 94 18 90; R20 94 28 90; U4 132 16; C19 108 29; R35 164 16 90; R36 164 22 270; R22 172 31; R24 166 37 180",
         wires="J9.1 x26 y8 L1.1; J9.4 x25 y36; J9.MP x25; L1.2 x112 y16 U4.12; C17.1 y8; C18.1 y8; J9.2 D7.3; J9.3 D7.1; D7.5 x42; D7.4 x68 y18 R21.1; D7.6 R20.1; C21.1 y18; C20.1 y28; R21.2 U4.9; R20.2 x102 y20 U4.8; U4.11 x113 y26; U4.10 x113; U4.20 C19.1; "
               "U4.17 R35.1; R35.2 x176; R36.2 U4.1; R36.1 x176; U4.15 x178; R22.1 y28; U4.18 x150; U4.19 x150; U4.6 x166; R24.2 y34; R24.1 y42; U4.16 x150",
         names="USB_5V 27 8 right; USB_VCC 70 8 right; USB_DM 24 26 right; USB_DP 24 28 right; USB_5V 42 30 left; USB_DM 69 18 right; USB_DP 66 28 right; FT_DM 98 18 right; FT_DP 98 28 right; 3V3 108 26 up; FT_TXD 150 16 right; TXD 176 16 right; RXD 150 22 right; ANSWER 176 22 right; TXDEN 178 28 right; "
               "DTR_N 150 30 right; RTS_N 150 32 right; SERVO_GOOD 150 34 right; 3V3 166 42 down; CBUS3 150 46 right",
         grounds="25 36"),
    dict(title="7. Servo data and sockets", at=(316, 76), size=(148, 100),
         note="One driver for each chain, so the resistors of one don't slow the answers of another. Every wire that leaves the board has a resistor and a fuse.",
         parts="U5 42 22; U7 42 50; U8 42 78; R25 64 19; R33 64 47; R34 64 75; D8 73 25 270; D9 73 53 270; D10 73 81 270; "
               "R26 94 22 90; R27 94 36 90; R28 94 50 90; R29 94 64 90; R30 94 78 90; F4 111 26 90; F5 111 40 90; F6 111 54 90; F7 111 68 90; F8 111 82 90; J3 136 22 m; J4 136 36 m; J5 136 50 m; J6 136 64 m; J7 136 78 m",
         wires="12,22 U5.2; 18,22 y50 U7.2; 18,50 y78 U8.2; 12,12 x42 U5.1; 23,12 y40 x42 U7.1; 23,40 y68 x42 U8.1; "
               "U5.4 R26.1; U7.4 R28.1; U8.4 R30.1; R25.2 y22; R33.2 y50; R34.2 y78; D8.1 y22; D9.1 y50; D10.1 y78; 84,22 y36 R27.1; 84,50 y64 R29.1; "
               "R26.2 J3.3; R27.2 J4.3; R28.2 J5.3; R29.2 J6.3; R30.2 J7.3; F4.2 J3.2; F5.2 J4.2; F6.2 J5.2; F7.2 J6.2; F8.2 J7.2; F4.1 x105; F5.1 x105; F6.1 x105; F7.1 x105; F8.1 x105; "
               "R25.1 y14; R33.1 y42; R34.1 y70; U5.5 x34; U7.5 x34; U8.5 x34",
         names="TXD 12 22 left; TXDEN 12 12 left; BUS_L 76 22 right; BUS_R 76 50 right; BUS_N 76 78 right; D_J3 99 22 right; D_J4 99 36 right; D_J5 99 50 right; D_J6 99 64 right; D_J7 99 78 right; "
               "V_J3 115 26 right; V_J4 115 40 right; V_J5 115 54 right; V_J6 115 68 right; V_J7 115 82 right; VS 105 26 left; VS 105 40 left; VS 105 54 left; VS 105 68 left; VS 105 82 left; 3V3 64 14 up; 3V3 64 42 up; 3V3 64 70 up; 3V3 34 14 left; 3V3 34 42 left; 3V3 34 70 left"),
    dict(title="8. Listening", at=(208, 140), size=(104, 64),
         note="A low on any chain comes through, but not the board's own words.",
         parts="U9 38 22; U10 69 24; C22 91 23; C25 98 23; JP4 24 46; J11 88 44 m",
         wires="18,18 U9.6; 18,22 U9.1; 18,26 U9.3; U9.4 U10.1; 54,26 U10.2; U10.4 x81; C22.1 y16 C25.1; U9.5 y12; U10.5 y14; JP4.1 x14; JP4.3 x34; JP4.2 y53; J11.3 x72; J11.2 x72",
         names="BUS_N 18 18 left; BUS_L 18 22 left; BUS_R 18 26 left; HEARD 50 22 right; TXDEN 54 26 left; ANSWER 81 24 right; 3V3 94 16 up; 3V3 38 12 up; 3V3 69 14 up; BUS_L 14 46 left; BUS_N 34 46 right; BUS_R 24 53 down; BUS_L 72 44 left; VS 72 48 left"),
    dict(title="9. Test points and holes", at=(14, 208), size=(298, 26), note="",
         parts="; ".join(f"TP{i} {i * 14 - 4} 16" for i in range(1, 18)) + "; " + "; ".join(f"H{i} {236 + 13 * i} 16" for i in range(1, 5)), wires="", names=""),
]
