"""How the circuit drawing of power board v3 is laid out. ../power-board/drawing.py explains the notation."""

PAGE = 478, 226
FLAGS = ("GND", "VF", "ON", "ON_2")  # nets fed from outside, so KiCad's check knows they have power


def socket(n, x):
    """One servo socket with its fuse and its data resistor."""
    parts = f"R{n} {x + 14} 14 90; F{n} {x + 14} 22 90; J{n} {x + 42} 14 m"
    wires = f"{x + 8},14 R{n}.1; {x + 8},22 F{n}.1; R{n}.2 J{n}.3; F{n}.2 x{x + 26} y18 J{n}.2"
    names = f"DATA {x + 8} 14 left; VS {x + 8} 22 left; D_J{n} {x + 20} 14 right; V_J{n} {x + 19} 22 right"
    return parts, wires, names


SOCKETS = [socket(n, 4 + 58 * i) for i, n in enumerate((3, 4, 5, 6, 7))]
BLOCKS = [
    dict(title="1. Battery, main switch, tail", at=(12, 12), size=(150, 60),
         note="The key on the back joins FEED with ON and, by its other half, with ON_2. ON turns the 2815 on, whose own slider must stand on OFF. ON_2 feeds the timer in block 3.",
         parts="J1 16 16; F1 38 16 90; U1 74 16; J2 118 16 m; F2 50 24; R20 50 33; R9 96 27; J8 18 40; R8 56 47; C9 66 47",
         wires="J1.1 F1.1; F1.2 U1.1; U1.4 J2.1; J2.2 x106 y16; F2.1 y16; F2.2 R20.1; R9.1 y16; J8.1 x56; R8.1 y44; C9.1 y44 x56",
         names="VBAT 27 16 right; VF 54 16 right; VQ 88 16 right; ON 64 18 left; FEED_F 50 28.5 right; FEED 50 36 down; LIGHT 96 30 down; CHG_IN 28 40 right; FEED 28 42 right; ON 44 44 right; ON_2 28 46 right; LIGHT 28 48 right"),
    dict(title="2. Charging", at=(12, 76), size=(150, 56),
         note="Works with the robot on or off. A backward plug can't do anything, and somewhere from 12.8 to 14.7 V up Q4 shuts Q3.",
         parts="D2 22 14 m; Q3 60 16 90 m; Q4 46 22 180 m; R17 60 31; R18 34 18; R19 34 27; D3 34 35 270",
         wires="10,14 D2.2; D2.1 Q3.3; Q3.2 x84; Q4.1 y14; Q3.1 y26 Q4.3; R17.1 y26; R18.1 y14; R18.2 y22 Q4.2; R19.1 y22; R19.2 D3.1",
         names="CHG_IN 10 14 left; VF 84 14 right; CHG_A 26 14 up; CHG_GATE 50 26 right; CHG_BASE 35 22 right; CHG_Z 34 31 right"),
    dict(title="3. Talking keeps the servos on", at=(170, 12), size=(200, 68),
         note="Every message the computer sends starts U2's 0.46 s again. J12 hears it in front of the adapter, so no servo can pull it down. ON_2 is the key's other half, so the key cuts in two ways.",
         parts="U3 40 14; C5 27 17; C6 56 17; R21 69 17; J12 14 44; J9 14 54; F8 38 58 90; R10 52 44 90; C7 70 49; R11 62 33; U2 92 44; R12 114 33; C8 122 49",
         wires="11,14 U3.3; C5.1 y14; U3.1 x114; C6.1 y14; R21.1 y14; J12.1 R10.1; J9.3 x30; J9.2 F8.1; F8.2 x46; R10.2 U2.1; C7.1 y44; R11.1 y14; R11.2 y44; U2.2 x76 y14; U2.3 x76 y46; "
               "U2.9 x78 y58 U2.8; U2.10 x78; U2.11 x78; U2.16 x106 y14; R12.1 y14; U2.15 x122; R12.2 y46; C8.1 y46; U2.14 x118 y52 C8.2",
         names="ON_2 11 14 left; P5V 84 14 right; TX 32 44 right; DATA 30 54 right; V_J9 26 58 right; VS 46 58 right; TRIG 56 44 up; TALKING 102 50 right; TIMER_RC 107 46 right; TIMER_C 107 48 right",
         grounds="78 58"),
    dict(title="4. The servos' switch", at=(170, 84), size=(200, 48),
         note="C3, C4 and R15 let Q1 open slowly: the servos' supply comes after 0.2 to 0.5 s and rises for about 0.2 s. R14 and D5 shut it within 20 ms.",
         parts="Q1 70 16 90 m; C4 58 20; C3 82 20; R15 46 26 270; D5 46 34 m; R14 30 20; Q2 22 34; R13 12 38; C1 96 17; C2 108 17; D1 122 17 270; R16 136 17; D4 136 25 90",
         wires="14,14 Q1.3; C4.1 y14; C3.1 y14; Q1.2 x160; C1.1 y14; C2.1 y14; D1.1 y14; R16.1 y14; C4.2 y26 x82; C3.2 y26; Q1.1 y26; R15.1 x58; D5.1 x52 y26; D5.2 x40 y26; R15.2 x24; R14.1 y14; R14.2 y26; Q2.3 y26; 8,34 Q2.2; R13.1 y34; R16.2 D4.2",
         names="VQ 14 14 left; VS 160 14 right; GATE 72 26 right; HOLD_OFF 31 26 right; TALKING 8 34 left; LED_A 136 21 right"),
    dict(title="5. Servo sockets: a fuse and a data resistor each", at=(12, 136), size=(300, 40),
         note="Left hip, left knee, right hip, right knee, neck. The resistors save the other servos if 12 V gets onto one data wire.",
         parts="; ".join(s[0] for s in SOCKETS), wires="; ".join(s[1] for s in SOCKETS), names="; ".join(s[2] for s in SOCKETS)),
    dict(title="6. Ground wires and screws", at=(318, 136), size=(112, 40), note="J10 takes the neck's extra ground wire.",
         parts="J10 14 14; H1 48 14; H2 72 14; H3 48 26; H4 72 26", wires="", names=""),
]  # fmt: skip
