"""The power board as data: every part, what each of its pins joins, and where to buy it.

The circuit drawing, the board, the parts list and the checks are all made from this file.

VBAT  the battery's plus wire             VF   after the fuse               VQ  after the reverse-battery transistor
VP    protected battery power, always on  VHEAD  the head's supply          VS  the servos' supply
V_J3 to V_J7  one servo socket's plus, after its own small fuse
BUS_L, BUS_R, BUS_N  data of the left leg, right leg and neck, at 3.3 V
ALIVE high while the computer keeps talking to the servos
RTN   the charging guard's own ground     QGND  the sensor cable's ground
"""

from dataclasses import dataclass, field

GND = "GND"


@dataclass(frozen=True)
class Bought:
    """One line of the parts list."""

    maker: str
    number: str
    what: str
    price: float  # US dollars for one, at 5 to 25 pieces
    also: str = ""  # other makers' parts that fit the same pads
    sheet: str = ""


@dataclass(frozen=True)
class Placed:
    ref: str
    symbol: str  # "Device:R", or one of our own from SYMBOLS
    value: str
    footprint: str
    pins: dict  # pin number -> net; None means deliberately not connected
    buy: str | None  # key of PARTS
    why: str
    fit: bool = True


# ---------------------------------------------------------------- our own symbols: (pin, name, type) on each side, None for a gap
IN, OUT, BOTH, ANY, NEEDS, GIVES, OPEN, NONE = "input", "output", "bidirectional", "passive", "power_in", "power_out", "open_collector", "no_connect"
SYMBOLS = {
    "TPS259824O": {
        "left": [("1", "IN", NEEDS), ("6", "EN/UVLO", IN), ("12", "LDSTRT", IN), ("11", "NRETRY", ANY), ("10", "RETRY_DLY", ANY)],
        "right": [("17", "OUT", GIVES), ("13", "PG", OPEN), ("8", "ILIM", ANY), ("7", "ITIMER", ANY), ("15", "dVdt", ANY), ("9", "IMON", ANY), ("4", "GND", NEEDS)],
        "same": {"1": ("2", "3", "16", "25"), "17": ("18", "19", "20", "21", "22", "23", "24"), "4": ("5", "14", "26")},
    },
    "TPS26600PWP": {
        "left": [("1", "IN", NEEDS), ("3", "UVLO", IN), ("5", "OVP", IN), ("6", "MODE", ANY), ("7", "~{SHDN}", IN), ("4", "NC", NONE)],
        "right": [("15", "OUT", GIVES), ("14", "~{FLT}", OPEN), ("10", "IMON", ANY), ("11", "ILIM", ANY), ("12", "dVdT", ANY), ("8", "RTN", ANY), ("9", "GND", NEEDS), ("13", "NC", NONE)],
        "same": {"1": ("2",), "15": ("16",), "8": ("17",)},
    },
    "FT231XQ": {
        "left": [("12", "VCC", NEEDS), ("9", "USBDM", BOTH), ("8", "USBDP", BOTH), ("11", "~{RESET}", IN), ("10", "3V3OUT", GIVES), ("20", "VCCIO", NEEDS), None, ("3", "GND", NEEDS)],
        "right": [("17", "TXD", OUT), None, None, ("1", "RXD", IN), None, None, ("15", "CBUS0:TXDEN", OUT), ("18", "~{DTR}", OUT), ("19", "~{RTS}", OUT), ("6", "~{CTS}", IN), ("4", "~{DSR}", IN), ("5", "~{DCD}", IN), ("2", "~{RI}", IN), ("14", "CBUS1", OUT), ("7", "CBUS2", OUT), ("16", "CBUS3", OUT)],
        "same": {"3": ("13", "21")},
    },
    "74LVC1G123": {
        "left": [("2", "B", IN), ("3", "~{CLR}", IN), None, ("1", "~{A}", IN)],
        "right": [("8", "VCC", NEEDS), ("7", "R/C", ANY), ("6", "C", ANY), None, None, None, ("5", "Q", OUT), ("4", "GND", NEEDS)],
    },
    "INA226": {
        "left": [("9", "IN-", IN), ("10", "IN+", IN), ("8", "VBUS", IN), ("2", "A0", IN), ("1", "A1", IN)],
        "right": [("6", "VS", NEEDS), ("4", "SDA", BOTH), ("5", "SCL", IN), ("3", "~{ALERT}", OPEN), ("7", "GND", NEEDS)],
    },
    "USBLC6-2": {"left": [("3", "I/O2", ANY), ("1", "I/O1", ANY), ("5", "VBUS", ANY), ("2", "GND", ANY)], "right": [("4", "I/O2", ANY), ("6", "I/O1", ANY)]},
    "Battery lead": {"left": [], "right": [("1", "red+", ANY), ("2", "black-", ANY)]},
    "Head socket": {"left": [], "right": [("1", "plus", ANY), ("2", "plus", ANY), ("3", "minus", ANY), ("4", "minus", ANY)]},
    "Tail socket": {"left": [], "right": [("1", "charger+", ANY), ("2", "plug-sensor", ANY), ("4", "charger-", ANY), None, ("3", "switch-in", ANY), ("6", "switch-out", ANY), ("5", "switch-ground", ANY)]},
    "Servo socket": {"left": [], "right": [("3", "S:data", ANY), None, ("2", "V:12V", ANY), ("1", "G:ground", ANY)]},
    "USB socket": {"left": [], "right": [("1", "5V", ANY), ("2", "D-", ANY), ("3", "D+", ANY), ("4", "ground", ANY), ("MP", "tabs", ANY)]},
    "Sensor socket": {"left": [], "right": [("1", "ground", ANY), ("2", "3.3V", ANY), ("3", "SDA", ANY), ("4", "SCL", ANY), ("MP", "tabs", ANY)]},
    "Mounting hole": {"left": [], "right": []},
}

# ---------------------------------------------------------------- what to buy
TI, VISHAY, YAGEO, SAMSUNG, MURATA, DIODES, BOURNS, MOLEX, PANASONIC = "Texas Instruments", "Vishay", "Yageo", "Samsung", "Murata", "Diodes Incorporated", "Bourns", "Molex", "Panasonic"
PARTS = {
    "efuse": Bought(TI, "TPS259824ONRGER", "Electronic fuse 2.7 to 24 V, 15 A, 2.7 milliohm, cuts above 16.9 V, QFN-24", 3.61, "TI TPS259824ONRGET (same chip, small reel)", "https://www.ti.com/lit/ds/symlink/tps25982.pdf"),
    "charge_guard": Bought(TI, "TPS26600PWPR", "Charging guard 60 V, 2.2 A, blocks reverse plugs and back flow, HTSSOP-16", 3.48, "none: stock spares", "https://www.ti.com/lit/ds/symlink/tps2660.pdf"),
    "usb": Bought("FTDI", "FT231XQ-R", "USB to serial, up to 3 Mbps, QFN-20", 2.34, "none: stock spares", "https://cdn.sparkfun.com/assets/f/2/a/5/0/COM-27909_DS_FT231X.pdf"),
    "driver": Bought(TI, "SN74LVC1G126DCKR", "One buffer with an enable, SC-70-5", 0.30, "Nexperia 74LVC1G126GW; Diodes 74LVC1G126SE-7", "https://www.ti.com/lit/ds/symlink/sn74lvc1g126.pdf"),
    "and3": Bought("Nexperia", "74LVC1G11GW,125", "Three-input AND that takes slow edges, SC-70-6", 0.35, "none: others want steeper edges", "https://assets.nexperia.com/documents/data-sheet/74LVC1G11.pdf"),
    "timer": Bought(TI, "SN74LVC1G123DCUR", "Timer that every pulse starts again, VSSOP-8", 0.75, "Nexperia 74LVC1G123DC,125", "https://www.ti.com/lit/ds/symlink/sn74lvc1g123.pdf"),
    "or2": Bought(TI, "SN74LVC1G32DCKR", "Two-input OR, SC-70-5", 0.25, "Nexperia 74LVC1G32GW; Diodes 74LVC1G32SE-7", "https://www.ti.com/lit/ds/symlink/sn74lvc1g32.pdf"),
    "monitor": Bought(TI, "INA226AIDGSR", "Voltage and current sensor, I2C, VSSOP-10", 2.58, "TI INA226AQDGSRQ1", "https://www.ti.com/lit/ds/symlink/ina226.pdf"),
    "pfet": Bought("onsemi", "NTMFS003P03P8ZT1G", "P-channel MOSFET -30 V, 1.8 milliohm, 25 V gate, 5 x 6 mm", 2.75, "Infineon BSC030P03NS3GAUMA1; onsemi NTMFS005P03P8ZT1G", "https://www.onsemi.com/pdf/datasheet/ntmfs003p03p8z-d.pdf"),
    "nfet2": Bought(DIODES, "DMN63D8LDW-7", "Two N-channel MOSFETs 30 V, SOT-363", 0.36, "Nexperia BSS138PS", "https://www.diodes.com/assets/Datasheets/DMN63D8LDW.pdf"),
    "usb_esd": Bought("STMicroelectronics", "USBLC6-2SC6", "USB static protection, SOT-23-6", 0.45, "TECH PUBLIC, UMW and others under the same number", "https://www.st.com/resource/en/datasheet/usblc6-2.pdf"),
    "tvs_servo": Bought("Littelfuse", "SMDJ13A", "Spike absorber 13 V, 3000 W, one way, SMC", 1.03, "Yageo SMDJ13A-TR13; Bourns SMDJ13A; Vishay SMCJ13A (1500 W)", "https://www.vishay.com/docs/88394/smcj.pdf"),
    "tvs_in": Bought("Littelfuse", "SMBJ16A", "Spike absorber 16 V, 600 W, one way, SMB", 0.42, "Vishay, Bourns SMBJ16A", "https://www.vishay.com/docs/88392/smbj.pdf"),
    "schottky": Bought(DIODES, "B340A-13-F", "Schottky diode 40 V, 3 A, SMA", 0.42, "onsemi MBRA340T3G; Taiwan Semiconductor SS34A", "https://www.diodes.com/assets/Datasheets/ds30923.pdf"),
    "zener": Bought(DIODES, "BZT52C5V1-7-F", "Zener diode 5.1 V, 0.5 W, SOD-123", 0.20, "onsemi, Vishay BZT52C5V1", "https://www.diodes.com/assets/Datasheets/ds18004.pdf"),
    "led_green": Bought("Lite-On", "LTST-C190KGKT", "Green light, 0603", 0.25, "any 0603 green"),
    "led_orange": Bought("Lite-On", "LTST-C190KFKT", "Orange light, 0603", 0.25, "any 0603 orange"),
    "bulk": Bought(PANASONIC, "EEH-ZK1E331UP", "Hybrid capacitor 330 uF 25 V, 27 milliohm, 8 x 10.2 mm", 1.60, "Rubycon 25PKV330M8X10.5 (JLCPCB C6077702); Panasonic EEH-ZV1E331UV"),
    "shunt": Bought(BOURNS, "CRF1206-FZ-R002ELF", "Sensing resistor 2 milliohm 1 percent, 1 W, 1206", 0.67, "Stackpole CSNL1206FT2L00; Vishay WSLP12062L000FEA", "https://www.bourns.com/docs/product-datasheets/crf.pdf"),
    "ptc": Bought(BOURNS, "MF-NSMF012-2", "Self-resetting fuse 0.12 A, 30 V, 1206", 0.30, "Littelfuse 1206L012WR", "https://www.bourns.com/docs/product-datasheets/mfnsmf.pdf"),
    "fuse_servo": Bought("Littelfuse", "0407004.WRA", "Slow chip fuse 4 A, 32 V, 1206", 0.45, "SART S1206-S-4.0A (JLCPCB C553931); AEM F1206SB4000V032TM. Not Bourns SF-1206S400-2: it stands a third of the pulse", "https://www.littelfuse.com/products/fuses-overcurrent-protection/fuses/surface-mount-fuses/thin-film-chip-fuses/407/407004"),
    "bead": Bought(MURATA, "BLM18KG601SN1D", "Ferrite bead 600 ohm, 1.3 A, 0603", 0.12, "TDK MPZ1608S601ATA00", "https://www.murata.com/en-us/products/productdetail?partno=BLM18KG601SN1%23"),
    "c10u": Bought(SAMSUNG, "CL31B106KLHNNNE", "10 uF 35 V X7R 1206", 0.28, "Murata GRM31CR7YA106KA12L", "https://product.samsungsem.com/mlcc/CL31B106KLHNNN.do"),
    "c1u100": Bought(SAMSUNG, "CL31B105KCHNNNE", "1 uF 100 V X7R 1206", 0.18, "TDK C3216X7R2A105K160AA", "https://product.samsungsem.com/mlcc/CL31B105KCHNNN.do"),
    "c4u7": Bought(MURATA, "GRM188R61A475KE15D", "4.7 uF 10 V X5R 0603", 0.12, "Samsung CL10A475KP8NNNC", "https://www.murata.com/en-us/products/productdetail?partno=GRM188R61A475KE15%23"),
    "c100n": Bought(YAGEO, "CC0603KRX7R9BB104", "100 nF 50 V X7R 0603", 0.05, "any 100 nF 50 V X7R 0603"),
    "c220n": Bought(YAGEO, "CC0603KRX7R8BB224", "220 nF 25 V X7R 0603", 0.08, "any 220 nF 25 V X7R 0603"),
    "c1u": Bought(SAMSUNG, "CL10B105KA8NNNC", "1 uF 25 V X7R 0603", 0.06, "any 1 uF 25 V X7R 0603", "https://product.samsungsem.com/mlcc/CL10B105KA8NNN.do"),
    "c47n": Bought(YAGEO, "CC0603KRX7R9BB473", "47 nF 50 V X7R 0603", 0.05, "any 47 nF, 25 V or more, X7R 0603"),
    "c10n": Bought(YAGEO, "CC0603KRX7R9BB103", "10 nF 50 V X7R 0603", 0.05, "any 10 nF 50 V X7R 0603"),
    "c47p": Bought(YAGEO, "CC0603JRNPO9BN470", "47 pF 50 V C0G 0603", 0.05, "any 47 pF C0G 0603"),
    "r330": Bought(PANASONIC, "ERJ-P08F3300V", "330 ohm 1 percent, 0.66 W, 1206", 0.15, "Vishay CRCW1206330RFKEAHP"),
    **{f"r{name}": Bought(YAGEO, f"RC0603FR-07{code}L", f"{name} ohm 1 percent 0603", 0.04, "any 1 percent 0603")
       for name, code in (("100", "100R"), ("121", "121R"), ("300", "300R"), ("10", "10R"), ("27", "27R"), ("1k", "1K"), ("4k7", "4K7"), ("5k36", "5K36"), ("10k", "10K"),
                          ("27k", "27K"), ("47k", "47K"), ("82k", "82K"), ("100k", "100K"), ("680k", "680K"), ("820k", "820K"))},
    "fuse_holder": Bought("Keystone", "3568", "Closed holder for a MINI blade fuse, 30 A", 1.22, "none with the same holes", "https://www.keyelco.com/userAssets/file/M65p42.pdf"),
    "fuse": Bought("Littelfuse", "0297010.WXNV", "MINI blade fuse 10 A, red", 0.40, "Eaton Bussmann ATM-10; any car parts shop", "https://docs.rs-online.com/fc43/0900766b8002e90e.pdf"),
    "servo_socket": Bought(MOLEX, "22-03-5035", "Servo socket, 3 pins 2.5 mm apart, 3 A (5267 series)", 0.33, "same number at DigiKey, Mouser, Newark", "https://www.molex.com/en-us/products/part-detail/22035035"),
    "head_socket": Bought(MOLEX, "43045-0400", "Micro-Fit 3.0 socket, 4 pins, lying down, locks", 1.15, "Wurth 662004235322; Amphenol Minitek Pwr 3.0"),
    "tail_socket": Bought(MOLEX, "43045-0600", "Micro-Fit 3.0 socket, 6 pins, lying down, locks", 1.65, "Wurth 662006235322; Amphenol Minitek Pwr 3.0"),
    "usb_socket": Bought("JST", "BM04B-GHS-TBT(LF)(SN)(N)", "GH socket, 4 pins 1.25 mm apart, locks", 0.37, "same number at DigiKey and Mouser", "https://www.jst.com/wp-content/uploads/2021/08/eGH-new.pdf"),
    "sensor_socket": Bought("JST", "BM04B-SRSS-TB(LF)(SN)", "SH socket, 4 pins 1 mm apart (Qwiic)", 0.53, "same number at DigiKey and Mouser", "https://www.jst.com/wp-content/uploads/2021/01/eSH-new.pdf"),
    "battery_lead": Bought("made by you", "XT30U-M on 100 mm of 18 AWG", "Battery lead: robot's half of the XT30 plug, soldered on", 1.80, "16 AWG also fits"),
}

R, C, CP = "Device:R", "Device:C", "Device:C_Polarized"
F06, F12 = "Resistor_SMD:R_0603_1608Metric", "Resistor_SMD:R_1206_3216Metric"
C06, C12 = "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_1206_3216Metric"
SC70_5, SC70_6 = "Package_TO_SOT_SMD:SOT-353_SC-70-5", "Package_TO_SOT_SMD:SOT-363_SC-70-6"
CHAINS = {"BUS_L": "left leg", "BUS_R": "right leg", "BUS_N": "neck"}
TEST_POINTS = ("VP", "VHEAD", "VS", GND, "HEAD_EN", "SERVO_EN", "SERVO_GOOD", "3V3", "USB_VCC", "DTR_N", "RTS_N", "TXDEN", "HEARD", "BUS_L", "BUS_R", "BUS_N", "CBUS3")
SERVOS = {"J3": "left hip", "J4": "left knee", "J5": "right hip", "J6": "right knee", "J7": "neck"}


def two(a, b):
    return {"1": a, "2": b}


def efuse(ref, inp, out, enable, good, timer, limit, slope, why):
    pins = {n: inp for n in ("1", "2", "3", "16", "25")} | {n: out for n in map(str, range(17, 25))} | {n: GND for n in ("4", "5", "14", "26", "9", "10", "11", "12")}  # 10 to 12 on ground: stays off after a fault. 9 is an unused output current
    return Placed(ref, "TPS259824O", "TPS259824O", "power-board:TI_RGE0024M", pins | {"6": enable, "13": good, "7": timer, "8": limit, "15": slope}, "efuse", why)


def resistor(ref, value, a, b, why, buy=None, footprint=F06):
    return Placed(ref, R, value, footprint, two(a, b), buy or f"r{value}", why)


def capacitor(ref, value, a, b, buy, why, footprint=C06):
    return Placed(ref, C, value, footprint, two(a, b), buy, why)


def diode(ref, symbol, value, footprint, plus, minus, buy, why):
    """`plus` is the banded end (cathode), pin 1."""
    return Placed(ref, f"Device:{symbol}", value, footprint, two(plus, minus), buy, why)


def bridge(ref, a, b, why):
    return Placed(ref, "Jumper:SolderJumper_2_Open", "open", "power-board:Bridge", two(a, b), None, why)


def design() -> list[Placed]:
    return [
        # ---- battery in
        Placed("J1", "Battery lead", "Battery lead", "power-board:Battery_lead", {"1": "VBAT", "2": GND}, "battery_lead", "The battery's wires. The XT30 plug hangs on them, so no plug takes room on the board."),
        Placed("F1", "Device:Fuse", "10 A MINI", "Fuse:Fuseholder_Blade_Mini_Keystone_3568", two("VBAT", "VF"), "fuse_holder", "Melts if anything on the board fails or 14 A or more flows for long. The electronic fuses act first."),
        Placed("Q1", "Transistor_FET:Si7141DP", "NTMFS003P03P8Z", "Package_SO:PowerPAK_SO-8_Single", {"5": "VF", "4": "Q1_GATE", "1": "VQ", "2": "VQ", "3": "VQ"}, "pfet", "Lets nothing through if the battery is wired backward. Works both ways otherwise, so braking servos and the charger can fill the battery."),
        resistor("R1", "100k", "Q1_GATE", GND, "Turns Q1 on whenever the battery is the right way round."),
        capacitor("C1", "100n", "VQ", "Q1_GATE", "c100n", "Keeps Q1 on through short dips of the battery."),
        Placed("R2", "Device:R_Shunt", "2 milliohm", "Resistor_SMD:R_1206_3216Metric", None, "shunt", "Current sensing."),
        capacitor("C2", "10u 35V", "VP", GND, "c10u", "Takes the spike when an electronic fuse cuts a short.", C12),
        capacitor("C3", "10u 35V", "VP", GND, "c10u", "Same, beside the other electronic fuse.", C12),
        diode("D1", "D_Zener", "SMBJ16A", "Diode_SMD:D_SMB", "VP", GND, "tvs_in", "Holds spikes on the battery side under 26 V. The parts there stand 30 V."),
        # ---- head
        efuse("U2", "VP", "VHEAD", "HEAD_EN", None, "U2_TIMER", "U2_LIMIT", "U2_SLOPE", "Switches the head on and off with the slide switch, and cuts it off above 5 A or if shorted."),
        resistor("R3", "100k", "SW_ON", "HEAD_EN", "With R4: the head runs from about 5.6 V up."),
        resistor("R4", "27k", "HEAD_EN", GND, "Keeps the head off with the switch open or its wire broken."),
        capacitor("C4", "100n", "HEAD_EN", GND, "c100n", "Hides the switch's bouncing."),
        resistor("R5", "300", "U2_LIMIT", GND, "Sets 5.0 A."),
        capacitor("C5", "100n", "U2_TIMER", GND, "c100n", "Allows up to 10 A for about 47 ms."),
        capacitor("C6", "10n", "U2_SLOPE", GND, "c10n", "Raises the head's supply over 26 ms."),
        capacitor("C7", "10u 35V", "VHEAD", GND, "c10u", "Steadies the head's supply.", C12),
        diode("D2", "D_Schottky", "B340A", "Diode_SMD:D_SMA", "VHEAD", GND, "schottky", "Stops the head's cable from kicking below ground when a short is cut."),
        Placed("J2", "Head socket", "Head 12 V", "Connector_Molex:Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal", {"1": "VHEAD", "2": "VHEAD", "3": GND, "4": GND}, "head_socket", "Two wires each way up the neck, so one loose ground wire can't send the head's current through the USB cable."),
        resistor("R7", "4k7", "VHEAD", "LED_ON", "2 mA for the light."),
        Placed("D3", "Device:LED", "green", "LED_SMD:LED_0603_1608Metric", {"1": GND, "2": "LED_ON"}, "led_green", "Lit while the robot is on."),
        # ---- servos
        efuse("U1", "VP", "VS", "SERVO_EN", "SERVO_GOOD", "U1_TIMER", "U1_LIMIT", "U1_SLOPE", "Switches the servos' power by software, and cuts it above 12 A for 0.1 s, above 25 A at once."),
        resistor("R8", "47k", "VHEAD", "SERVO_EN", "With R9: the servos let go when the battery sags to 6.3 V, before the computer loses power."),
        resistor("R9", "10k", "SERVO_EN", GND, "See R8. Also keeps the servos off."),
        capacitor("C8", "10n", "SERVO_EN", GND, "c10n", "Ignores spikes shorter than about 0.1 ms."),
        resistor("R10", "121", "U1_LIMIT", GND, "Sets 12 A (10.7 to 13.2 with heat and spread). Simulated, the servos never need more than 9.1 A for 0.1 s."),
        capacitor("C9", "220n", "U1_TIMER", GND, "c220n", "Allows 12 to 25 A for about 0.1 s."),
        capacitor("C10", "47n", "U1_SLOPE", GND, "c47n", "Raises the servos' supply over 0.13 s. Test 2 in README.md decides its final value: too fast or too slow, and U1 overheats at switch-on."),
        Placed("C11", CP, "330u 25V", "Capacitor_SMD:CP_Elec_8x10.5", two("VS", GND), "bulk", "Smooths the servos' supply."),
        Placed("C12", CP, "330u 25V", "Capacitor_SMD:CP_Elec_8x10.5", two("VS", GND), "bulk", "Smooths the servos' supply."),
        capacitor("C13", "10u 35V", "VS", GND, "c10u", "Fast part of the smoothing, left side.", C12),
        capacitor("C14", "10u 35V", "VS", GND, "c10u", "Fast part of the smoothing, right side.", C12),
        diode("D4", "D_Zener", "SMDJ13A", "Diode_SMD:D_SMC", "VS", GND, "tvs_servo", "Soaks up spikes from braking servos: starts at 14.4 to 15.9 V."),
        diode("D5", "D_Schottky", "B340A", "Diode_SMD:D_SMA", "VP", "VS", "schottky", "Lets braking servos push back into the battery while U1 is off."),
        resistor("R12", "4k7", "VS", "LED_SERVO", "2 mA for the light."),
        Placed("D6", "Device:LED", "orange", "LED_SMD:LED_0603_1608Metric", {"1": GND, "2": "LED_SERVO"}, "led_orange", "Lit while the servos have power: hands off."),
        *[Placed(ref, "Servo socket", f"Servo: {name}", "Connector_Molex:Molex_SPOX_5267-03A_1x03_P2.50mm_Vertical", {"1": GND, "2": f"V_{ref}", "3": f"D_{ref}"}, "servo_socket", "All five are wired the same, so a cable in the wrong one does no harm.") for ref, name in SERVOS.items()],
        *[Placed(f"F{i}", "Device:Fuse", "4 A slow", "Fuse:Fuse_1206_3216Metric", two("VS", f"V_{ref}"), "fuse_servo", f"If the cable at the {name} is crushed and leaks too little for U1 to notice, this melts before the cable burns.") for i, (ref, name) in enumerate(SERVOS.items(), 4)],
        # ---- stop
        Placed("Q2", "Dual N-channel MOSFET", "DMN63D8LDW", SC70_6, {"1": GND, "2": "STOP", "6": "SERVO_EN", "5": "ALIVE", "4": "DTR_N", "3": "STOP_DRAIN"}, "nfet2", "First half holds the servos off. Second half releases it only while DTR is set and the timer U11 runs."),
        Placed("U11", "74LVC1G123", "74LVC1G123", "Package_SO:VSSOP-8_2.3x2mm_P0.5mm", {"1": GND, "2": "TXDEN", "3": "RTS_N", "4": GND, "5": "TIMER_OUT", "6": "TIMER_C", "7": "TIMER_RC", "8": "3V3"}, "timer", "Runs for 0.7 s after every message to the servos. A frozen program sends none, so the servos let go. Setting RTS stops it at once."),
        resistor("R37", "680k", "3V3", "TIMER_RC", "With C26: 0.7 s (0.5 to 0.9)."),
        capacitor("C26", "1u", "TIMER_RC", "TIMER_C", "c1u", "See R37."),
        capacitor("C27", "100n", "3V3", GND, "c100n", "U11's supply."),
        resistor("R38", "10k", "TIMER_OUT", "ALIVE", "Lets JP5 win over the timer."),
        resistor("R39", "100k", "ALIVE", GND, "Keeps the servos off while the USB chip has no power."),
        Placed("JP5", "Jumper:SolderJumper_2_Open", "open", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", {"1": "ALIVE", "2": "RTS_N"}, None, "If the timer misbehaves: closed, only DTR and RTS decide. A frozen program then leaves the servos on."),
        resistor("R13", "100k", "VHEAD", "STOP", "Holds the servos off unless something acts against it."),
        capacitor("C15", "100n", "STOP", GND, "c100n", "Ignores noise shorter than about 1 ms."),
        resistor("R14", "1k", "STOP", "STOP_DRAIN", "Softens the discharge of C15."),
        Placed("JP1", "Jumper:SolderJumper_2_Open", "open", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", {"1": "STOP", "2": GND}, None, "For tests without a computer. Leave open on the robot."),
        # ---- tail: charging and the slide switch
        Placed("J8", "Tail socket", "Tail", "Connector_Molex:Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal", {"1": "CHG_IN", "2": "CHG_SENSE", "3": "SW_FEED", "4": GND, "5": GND, "6": "SW_ON"}, "tail_socket", "One cable to the back: charging jack and slide switch."),
        Placed("U3", "TPS26600PWP", "TPS26600", "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
               {"1": "CHG_IN", "2": "CHG_IN", "3": "CHG_UV", "5": "CHG_OV", "6": "RTN", "7": "CHG_ON", "4": None, "15": "VP", "16": "VP", "14": None, "10": None, "11": "CHG_LIMIT", "12": None, "8": "RTN", "17": "RTN", "9": GND, "13": None},
               "charge_guard", "Charging works with the robot off. Blocks a wrong or backward charger and stops at 2.2 A."),
        capacitor("C16", "1u 100V", "CHG_IN", GND, "c1u100", "Calms the charger's cable when it is plugged in.", C12),
        resistor("R15", "820k", "CHG_IN", "CHG_UV", "R15, R16 and R17: charging from 6.6 V up to 14 to 15.3 V. A charger for four cells or more is locked out."),
        resistor("R16", "100k", "CHG_UV", "CHG_OV", "See R15."),
        resistor("R17", "82k", "CHG_OV", "RTN", "See R15."),
        resistor("R18", "5k36", "CHG_LIMIT", "RTN", "Sets 2.2 A."),
        resistor("R19", "1k", "CHG_SENSE", "CHG_ON", "The jack's own contact pulls this down while no plug is in, so the jack is dead and nothing drains the battery."),
        Placed("F2", "Device:Polyfuse", "0.12 A", "Fuse:Fuse_1206_3216Metric", two("VP", "SW_FEED"), "ptc", "Feeds the slide switch. A pinched switch wire can't burn."),
        # ---- USB and the servo data wire
        Placed("J9", "USB socket", "USB", "Connector_JST:JST_GH_BM04B-GHS-TBT_1x04-1MP_P1.25mm_Vertical", {"1": "USB_5V", "2": "USB_DM", "3": "USB_DP", "4": GND, "MP": GND}, "usb_socket", "A USB cable with a small plug that locks."),
        Placed("D7", "USBLC6-2", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", {"1": "USB_DP", "6": "USB_DP", "3": "USB_DM", "4": "USB_DM", "2": GND, "5": "USB_5V"}, "usb_esd", "Static protection."),
        Placed("L1", "Device:FerriteBead", "600 ohm", "Inductor_SMD:L_0603_1608Metric", two("USB_5V", "USB_VCC"), "bead", "Keeps noise off the cable."),
        capacitor("C17", "4u7", "USB_VCC", GND, "c4u7", "USB chip's supply."),
        capacitor("C18", "100n", "USB_VCC", GND, "c100n", "USB chip's supply."),
        capacitor("C19", "100n", "3V3", GND, "c100n", "USB chip's 3.3 V."),
        resistor("R20", "27", "USB_DP", "FT_DP", "Matches the USB cable."),
        resistor("R21", "27", "USB_DM", "FT_DM", "Matches the USB cable."),
        capacitor("C20", "47p", "USB_DP", GND, "c47p", "From the maker's circuit."),
        capacitor("C21", "47p", "USB_DM", GND, "c47p", "From the maker's circuit."),
        Placed("U4", "FT231XQ", "FT231XQ", "Package_DFN_QFN:QFN-20-1EP_4x4mm_P0.5mm_EP2.5x2.5mm",
               {"12": "USB_VCC", "8": "FT_DP", "9": "FT_DM", "11": "3V3", "10": "3V3", "20": "3V3", "3": GND, "13": GND, "21": GND, "17": "FT_TXD", "1": "RXD", "15": "TXDEN", "18": "DTR_N", "19": "RTS_N", "6": "SERVO_GOOD",
                "4": None, "5": None, "2": None, "14": None, "7": None, "16": "CBUS3"}, "usb", "Takes the place of Waveshare's servo board."),
        resistor("R22", "10k", "TXDEN", GND, "Keeps the board listening while the USB chip starts."),
        resistor("R24", "10k", "3V3", "SERVO_GOOD", "Tells the computer the servos' supply is up."),
        # Each chain gets its own driver. On one shared wire the resistors of all chains would slow every answer down
        *[Placed(chip, "74xGxx:74LVC1G126", "74LVC1G126", SC70_5, {"1": "TXDEN", "2": "TXD", "3": GND, "4": bus, "5": "3V3"}, "driver", f"Talks to the {name} while TXDEN is high, lets go otherwise.")
          for chip, (bus, name) in zip(("U5", "U7", "U8"), CHAINS.items())],
        Placed("U9", "74xGxx:74LVC1G11", "74LVC1G11", SC70_6, {"1": "BUS_L", "3": "BUS_R", "6": "BUS_N", "4": "HEARD", "5": "3V3", "2": GND}, "and3", "Listens to all three chains: a low on any of them comes through."),
        Placed("U10", "74xGxx:74LVC1G32", "74LVC1G32", SC70_5, {"1": "HEARD", "2": "TXDEN", "4": "ANSWER", "5": "3V3", "3": GND}, "or2", "Keeps the computer from hearing itself: no echo while the board talks."),
        resistor("R35", "100", "FT_TXD", "TXD", "Take it off to cut the talking wire, for repairs or another USB chip."),
        resistor("R36", "100", "ANSWER", "RXD", "Take it off to cut the listening wire. With R35 off too, the two can be crossed with thin wires."),
        capacitor("C22", "100n", "3V3", GND, "c100n", "Supply of the small chips."),
        capacitor("C25", "100n", "3V3", GND, "c100n", "Supply of the small chips."),
        *[resistor(ref, "4k7", "3V3", bus, f"Keeps the {name}'s data wire high while nobody talks.") for ref, (bus, name) in zip(("R25", "R33", "R34"), CHAINS.items())],
        *[diode(ref, "D_Zener", "5.1 V", "Diode_SMD:D_SOD-123", bus, GND, "zener", f"If 12 V reaches the {name}'s data wire, holds the chips at 5.1 V.") for ref, (bus, name) in zip(("D8", "D9", "D10"), CHAINS.items())],
        *[resistor(f"R{26 + i}", "330", bus, f"D_{ref}", f"Limits a 12 V fault on this data wire ({SERVOS[ref]}) to 23 mA.", "r330", F12) for i, (ref, bus) in enumerate((("J3", "BUS_L"), ("J4", "BUS_L"), ("J5", "BUS_R"), ("J6", "BUS_R"), ("J7", "BUS_N")))],
        # ---- battery monitor
        Placed("U6", "INA226", "INA226", "Package_SO:TSSOP-10_3x3mm_P0.5mm", {"10": "SENSE_P", "9": "SENSE_N", "8": "VP", "2": "QGND", "1": "QGND", "6": "Q3V3", "4": "SDA", "5": "SCL", "3": None, "7": "QGND"}, "monitor", "Battery voltage and current, in and out. Address 0x40."),
        resistor("R31", "10", "VQ", "SENSE_P", "With R32 and C23: smooths the servos' choppy current."),
        resistor("R32", "10", "VP", "SENSE_N", "See R31."),
        capacitor("C23", "100n", "SENSE_P", "SENSE_N", "c100n", "See R31."),
        capacitor("C24", "100n", "Q3V3", "QGND", "c100n", "Sensor's supply."),
        Placed("F3", "Device:Polyfuse", "0.12 A", "Fuse:Fuse_1206_3216Metric", two("QGND", GND), "ptc", "If the head's ground wires come loose, its current can't return through the thin sensor cable."),
        Placed("J10", "Sensor socket", "Sensor cable", "Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical", {"1": "QGND", "2": "Q3V3", "3": "SDA", "4": "SCL", "MP": None}, "sensor_socket", "A short Qwiic cable from the motion sensor's second socket."),
        # ---- for the bench and for repairs
        bridge("JP2", "VP", "VS", "Skips U1. The servos then have power whenever the battery is plugged in: bench only."),
        bridge("JP3", "VP", "VHEAD", "Skips U2. The head then has power whenever the battery is plugged in: bench only."),
        Placed("JP4", "Jumper:SolderJumper_3_Open", "open", "Jumper:SolderJumper-3_P1.3mm_Open_Pad1.0x1.5mm", {"1": "BUS_L", "2": "BUS_R", "3": "BUS_N"}, None, "Joins the three data wires, for a board without its USB part. Leave open otherwise."),
        Placed("J11", "Servo socket", "Spare: servo adapter", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", {"1": GND, "2": "VS", "3": "BUS_L"}, None, "Three empty holes. A bought servo adapter can take over the data here. Never a servo: this data wire has no resistor."),
        *[Placed(f"TP{i}", "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.0mm", {"1": net}, None, "Bare spot for a meter or a scope.") for i, net in enumerate(TEST_POINTS, 1)],
        *[Placed(f"H{i}", "Mounting hole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, None, "Screw M3.") for i in range(1, 5)],
    ]


# Half a board: if one half fails or its chips can't be bought, the other still works. What to leave off, and which bridges to close
HALVES = {
    "power only": ("J9 D7 L1 C17 C18 C19 C20 C21 C22 C25 R20 R21 R22 R24 R25 R33 R34 R35 R36 U4 U5 U7 U8 U9 U10 U11 R37 R38 R39 C26 C27".split(), ["JP1", "JP4"],
                   "A bought servo adapter does the talking, on J11's outer two holes. No stop by software: only the slide switch turns the servos off."),
    "data only": ("U1 R8 R9 C8 R10 C9 C10 D5 Q2 R13 C15 R14 U11 R37 R38 R39 C26 C27 U2 R3 R4 C4 R5 C5 C6 F2".split(), ["JP2", "JP3"],
                  "The 10 A fuse and Q1 still protect. No slide switch and no stop: everything has power while the battery is plugged in, so bench only."),
}


def parts() -> dict[str, Placed]:
    """Every placed part by its name, with the sensing resistor's two ends filled in."""
    found = {}
    for part in design():
        if part.ref == "R2":
            part = Placed(part.ref, "Device:R", part.value, part.footprint, two("VQ", "VP"), part.buy, part.why)
        assert part.ref not in found, part.ref
        found[part.ref] = part
    return found


def nets() -> dict[str, list[tuple[str, str]]]:
    """Net -> [(part, pin)]"""
    joined = {}
    for part in parts().values():
        for pin, net in part.pins.items():
            if net:
                joined.setdefault(net, []).append((part.ref, pin))
    return joined


if __name__ == "__main__":
    for net, ends in sorted(nets().items()):
        print(f"{net:12} {' '.join(f'{ref}.{pin}' for ref, pin in ends)}")
        assert len(ends) > 1, net
    print(len(parts()), "parts")
