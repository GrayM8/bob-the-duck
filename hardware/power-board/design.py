"""The power board as data: every part, what each of its pins joins, and where to buy it.

The circuit drawing, the board, the parts list and the checks are all made from this file.

VBAT  the battery's plus wire             VF   after the fuse               VQ  after the reverse-battery transistor
VP    protected battery power, always on  VHEAD  the head's supply          VS  the servos' supply
BUS_L, BUS_R, BUS_N  data of the left leg, right leg and neck, at 3.3 V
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


# ---------------------------------------------------------------- our own symbols: (pin, name, type) on each side
SYMBOLS = {
    "TPS259824O": {
        "left": [("1", "IN", "power_in"), ("6", "EN/UVLO", "input"), ("12", "LDSTRT", "input"), ("11", "NRETRY", "passive"), ("10", "RETRY_DLY", "passive")],
        "right": [("17", "OUT", "power_out"), ("13", "PG", "open_collector"), ("8", "ILIM", "passive"), ("7", "ITIMER", "passive"), ("15", "dVdt", "passive"), ("9", "IMON", "passive"), ("4", "GND", "power_in")],
        "same": {"1": ("2", "3", "16", "25"), "17": ("18", "19", "20", "21", "22", "23", "24"), "4": ("5", "14", "26")},
    },
    "TPS26600PWP": {
        "left": [("1", "IN", "power_in"), ("3", "UVLO", "input"), ("5", "OVP", "input"), ("6", "MODE", "passive"), ("7", "~{SHDN}", "input"), ("4", "NC", "no_connect")],
        "right": [("15", "OUT", "power_out"), ("14", "~{FLT}", "open_collector"), ("10", "IMON", "passive"), ("11", "ILIM", "passive"), ("12", "dVdT", "passive"), ("8", "RTN", "passive"), ("9", "GND", "power_in"), ("13", "NC", "no_connect")],
        "same": {"1": ("2",), "15": ("16",), "8": ("17",)},
    },
    "FT231XQ": {
        "left": [("12", "VCC", "power_in"), ("8", "USBDP", "bidirectional"), ("9", "USBDM", "bidirectional"), ("11", "~{RESET}", "input"), ("10", "3V3OUT", "power_out"), ("20", "VCCIO", "power_in"), ("3", "GND", "power_in")],
        "right": [("17", "TXD", "output"), ("1", "RXD", "input"), ("15", "CBUS0 = TXDEN", "output"), ("18", "~{DTR}", "output"), ("19", "~{RTS}", "output"), ("6", "~{CTS}", "input"), ("4", "~{DSR}", "input"), ("5", "~{DCD}", "input"), ("2", "~{RI}", "input"), ("14", "CBUS1", "output"), ("7", "CBUS2", "output"), ("16", "CBUS3", "output")],
        "same": {"3": ("13", "21")},
    },
    "74LVC1G126": {
        "left": [("1", "OE", "input"), ("2", "A", "input")],
        "right": [("5", "VCC", "power_in"), ("4", "Y", "tri_state"), ("3", "GND", "power_in")],
    },
    "74LVC1G11": {
        "left": [("1", "A", "input"), ("3", "B", "input"), ("6", "C", "input")],
        "right": [("5", "VCC", "power_in"), ("4", "Y = A and B and C", "output"), ("2", "GND", "power_in")],
    },
    "74LVC1G32": {
        "left": [("1", "A", "input"), ("2", "B", "input")],
        "right": [("5", "VCC", "power_in"), ("4", "Y = A or B", "output"), ("3", "GND", "power_in")],
    },
    "INA226": {
        "left": [("10", "IN+", "input"), ("9", "IN-", "input"), ("8", "VBUS", "input"), ("2", "A0", "input"), ("1", "A1", "input")],
        "right": [("6", "VS", "power_in"), ("4", "SDA", "bidirectional"), ("5", "SCL", "input"), ("3", "~{ALERT}", "open_collector"), ("7", "GND", "power_in")],
    },
    "USBLC6-2": {
        "left": [("1", "I/O1", "passive"), ("3", "I/O2", "passive"), ("2", "GND", "passive")],
        "right": [("6", "I/O1", "passive"), ("4", "I/O2", "passive"), ("5", "VBUS", "passive")],
    },
    "Dual N-channel MOSFET": {
        "left": [("2", "G1", "input"), ("5", "G2", "input")],
        "right": [("6", "D1", "passive"), ("1", "S1", "passive"), ("3", "D2", "passive"), ("4", "S2", "passive")],
    },
    "P-channel MOSFET": {
        "left": [("5", "D", "passive"), ("4", "G", "input")],
        "right": [("1", "S", "passive")],
        "same": {"1": ("2", "3")},
    },
    "Battery lead": {"left": [], "right": [("1", "red, plus", "passive"), ("2", "black, minus", "passive")]},
    "Head socket": {"left": [], "right": [("1", "plus", "passive"), ("2", "plus", "passive"), ("3", "minus", "passive"), ("4", "minus", "passive")]},
    "Tail socket": {"left": [], "right": [("1", "charger plus", "passive"), ("2", "plug sensor", "passive"), ("3", "switch in", "passive"), ("4", "charger minus", "passive"), ("5", "switch ground", "passive"), ("6", "switch out", "passive")]},
    "Servo socket": {"left": [], "right": [("1", "ground (G)", "passive"), ("2", "12 V (V)", "passive"), ("3", "data (S)", "passive")]},
    "USB socket": {"left": [], "right": [("1", "5 V", "passive"), ("2", "D-", "passive"), ("3", "D+", "passive"), ("4", "ground", "passive"), ("MP", "tabs", "passive")]},
    "Sensor socket": {"left": [], "right": [("1", "ground", "passive"), ("2", "3.3 V", "passive"), ("3", "SDA", "passive"), ("4", "SCL", "passive"), ("MP", "tabs", "passive")]},
    "Mounting hole": {"left": [], "right": []},
}

# ---------------------------------------------------------------- what to buy
TI, VISHAY, YAGEO, SAMSUNG, MURATA, DIODES, BOURNS, MOLEX, PANASONIC = "Texas Instruments", "Vishay", "Yageo", "Samsung", "Murata", "Diodes Incorporated", "Bourns", "Molex", "Panasonic"
PARTS = {
    "efuse": Bought(TI, "TPS259824ONRGER", "Electronic fuse 2.7 to 24 V, 15 A, 2.7 milliohm, cuts above 16.9 V, QFN-24", 3.61, "TI TPS259824ONRGET (same chip, small reel); TI TPS259827ONRGER (does not cut above 16.9 V)", "https://www.ti.com/lit/ds/symlink/tps25982.pdf"),
    "charge_guard": Bought(TI, "TPS26600PWPR", "Charging guard 60 V, 2.2 A, blocks reverse plugs and back flow, HTSSOP-16", 3.48, "none: stock spares", "https://www.ti.com/lit/ds/symlink/tps2660.pdf"),
    "usb": Bought("FTDI", "FT231XQ-R", "USB to serial, up to 3 Mbps, QFN-20", 2.34, "none: stock spares", "https://cdn.sparkfun.com/assets/f/2/a/5/0/COM-27909_DS_FT231X.pdf"),
    "driver": Bought(TI, "SN74LVC1G126DCKR", "One buffer with an enable, SC-70-5", 0.30, "Nexperia 74LVC1G126GW; Diodes 74LVC1G126SE-7", "https://www.ti.com/lit/ds/symlink/sn74lvc1g126.pdf"),
    "and3": Bought(TI, "SN74LVC1G11DCKR", "Three-input AND, SC-70-6", 0.35, "Nexperia 74LVC1G11GW", "https://www.ti.com/lit/ds/symlink/sn74lvc1g11.pdf"),
    "or2": Bought(TI, "SN74LVC1G32DCKR", "Two-input OR, SC-70-5", 0.25, "Nexperia 74LVC1G32GW; Diodes 74LVC1G32SE-7", "https://www.ti.com/lit/ds/symlink/sn74lvc1g32.pdf"),
    "monitor": Bought(TI, "INA226AIDGSR", "Voltage and current sensor, I2C, VSSOP-10", 2.58, "TI INA226AQDGSRQ1", "https://www.ti.com/lit/ds/symlink/ina226.pdf"),
    "pfet": Bought("onsemi", "NTMFS003P03P8ZT1G", "P-channel MOSFET -30 V, 1.8 milliohm, 25 V gate, 5 x 6 mm", 2.75, "Infineon BSC030P03NS3GAUMA1; onsemi NTMFS005P03P8ZT1G", "https://www.onsemi.com/pdf/datasheet/ntmfs003p03p8z-d.pdf"),
    "nfet2": Bought(DIODES, "DMN63D8LDW-7", "Two N-channel MOSFETs 30 V, SOT-363", 0.36, "onsemi 2N7002DW; Nexperia BSS138PS", "https://www.diodes.com/assets/Datasheets/DMN63D8LDW.pdf"),
    "usb_esd": Bought("STMicroelectronics", "USBLC6-2SC6", "USB static protection, SOT-23-6", 0.45, "TECH PUBLIC, UMW and others under the same number", "https://www.st.com/resource/en/datasheet/usblc6-2.pdf"),
    "tvs_servo": Bought("Littelfuse", "SMDJ13A", "Spike absorber 13 V, 3000 W, one way, SMC", 1.03, "Yageo SMDJ13A-TR13; Bourns SMDJ13A; Vishay SMCJ13A (1500 W)", "https://www.vishay.com/docs/88394/smcj.pdf"),
    "tvs_in": Bought("Littelfuse", "SMBJ16A", "Spike absorber 16 V, 600 W, one way, SMB", 0.42, "Vishay, Bourns SMBJ16A", "https://www.vishay.com/docs/88392/smbj.pdf"),
    "schottky": Bought(DIODES, "B340A-13-F", "Schottky diode 40 V, 3 A, SMA", 0.42, "onsemi MBRA340T3G; Taiwan Semiconductor SS34A", "https://www.diodes.com/assets/Datasheets/ds30923.pdf"),
    "zener": Bought(DIODES, "BZT52C5V1-7-F", "Zener diode 5.1 V, 0.5 W, SOD-123", 0.20, "onsemi, Vishay BZT52C5V1", "https://www.diodes.com/assets/Datasheets/ds18004.pdf"),
    "led_green": Bought("Lite-On", "LTST-C190KGKT", "Green light, 0603", 0.25, "any 0603 green"),
    "led_orange": Bought("Lite-On", "LTST-C190KFKT", "Orange light, 0603", 0.25, "any 0603 orange"),
    "bulk": Bought(PANASONIC, "EEH-ZK1E331UP", "Hybrid capacitor 330 uF 25 V, 27 milliohm, 8 x 10.2 mm", 1.60, "Panasonic EEH-ZV1E331UV"),
    "shunt": Bought(BOURNS, "CRF1206-FZ-R002ELF", "Sensing resistor 2 milliohm 1 percent, 1 W, 1206", 0.67, "Stackpole CSNL1206FT2L00; Vishay WSLP12062L000FEA", "https://www.bourns.com/docs/product-datasheets/crf.pdf"),
    "ptc": Bought(BOURNS, "MF-NSMF012-2", "Self-resetting fuse 0.12 A, 30 V, 1206", 0.30, "Littelfuse 1206L012WR", "https://www.bourns.com/docs/product-datasheets/mfnsmf.pdf"),
    "bead": Bought(MURATA, "BLM18KG601SN1D", "Ferrite bead 600 ohm, 1.3 A, 0603", 0.12, "TDK MPZ1608S601ATA00"),
    "c10u": Bought(SAMSUNG, "CL31B106KLHNNNE", "10 uF 35 V X7R 1206", 0.28, "Murata GRM31CR7YA106KA12L"),
    "c1u100": Bought(SAMSUNG, "CL31B105KCHNNNE", "1 uF 100 V X7R 1206", 0.18, "TDK C3216X7R2A105K160AA"),
    "c4u7": Bought(MURATA, "GRM188R61A475KE15D", "4.7 uF 10 V X5R 0603", 0.12, "Samsung CL10A475KP8NNNC"),
    "c100n": Bought(YAGEO, "CC0603KRX7R9BB104", "100 nF 50 V X7R 0603", 0.05, "any 100 nF 50 V X7R 0603"),
    "c220n": Bought(YAGEO, "CC0603KRX7R8BB224", "220 nF 25 V X7R 0603", 0.08, "any 220 nF 25 V X7R 0603"),
    "c10n": Bought(YAGEO, "CC0603KRX7R9BB103", "10 nF 50 V X7R 0603", 0.05, "any 10 nF 50 V X7R 0603"),
    "c47p": Bought(YAGEO, "CC0603JRNPO9BN470", "47 pF 50 V C0G 0603", 0.05, "any 47 pF C0G 0603"),
    "r330": Bought(PANASONIC, "ERJ-P08F3300V", "330 ohm 1 percent, 0.66 W, 1206", 0.15, "Vishay CRCW1206330RFKEAHP"),
    **{f"r{name}": Bought(YAGEO, f"RC0603FR-07{code}L", f"{name} ohm 1 percent 0603", 0.04, "any 1 percent 0603")
       for name, code in (("100", "100R"), ("300", "300R"), ("10", "10R"), ("27", "27R"), ("820", "820R"), ("1k", "1K"), ("2k4", "2K4"), ("4k7", "4K7"), ("5k36", "5K36"), ("10k", "10K"),
                          ("27k", "27K"), ("47k", "47K"), ("82k", "82K"), ("100k", "100K"), ("820k", "820K"))},
    "fuse_clip": Bought("Keystone", "3564", "Clip for one blade of a MINI fuse, 15 A", 0.56, "none with the same holes", "https://www.keyelco.com/userAssets/file/M65p42.pdf"),
    "fuse": Bought("Littelfuse", "0297010.WXNV", "MINI blade fuse 10 A, red", 0.40, "Eaton Bussmann ATM-10; any car parts shop", "https://docs.rs-online.com/fc43/0900766b8002e90e.pdf"),
    "servo_socket": Bought(MOLEX, "22-03-5035", "Servo socket, 3 pins 2.5 mm apart, 3 A (5267 series)", 0.33, "same number at DigiKey, Mouser, Newark", "https://www.molex.com/en-us/products/part-detail/22035035"),
    "head_socket": Bought(MOLEX, "43045-0400", "Micro-Fit 3.0 socket, 4 pins, lying down, locks", 1.15, "Wurth 662004235322; Amphenol Minitek Pwr 3.0"),
    "tail_socket": Bought(MOLEX, "43045-0600", "Micro-Fit 3.0 socket, 6 pins, lying down, locks", 1.65, "Wurth 662006235322; Amphenol Minitek Pwr 3.0"),
    "usb_socket": Bought("JST", "BM04B-GHS-TBT(LF)(SN)(N)", "GH socket, 4 pins 1.25 mm apart, locks", 0.37, "same number at DigiKey and Mouser"),
    "sensor_socket": Bought("JST", "BM04B-SRSS-TB(LF)(SN)", "SH socket, 4 pins 1 mm apart (Qwiic)", 0.53, "same number at DigiKey and Mouser"),
    "battery_lead": Bought("made by you", "XT30U-M on 100 mm of 18 AWG", "Battery lead: robot's half of the XT30 plug, soldered on", 1.80, "16 AWG also fits"),
}

R, C, CP = "Device:R", "Device:C", "Device:C_Polarized"
F06, F12 = "Resistor_SMD:R_0603_1608Metric", "Resistor_SMD:R_1206_3216Metric"
C06, C12 = "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_1206_3216Metric"
SC70_5, SC70_6 = "Package_TO_SOT_SMD:SOT-353_SC-70-5", "Package_TO_SOT_SMD:SOT-363_SC-70-6"
CHAINS = {"BUS_L": "left leg", "BUS_R": "right leg", "BUS_N": "neck"}
SERVOS = {"J3": "left hip", "J4": "left ankle", "J5": "right hip", "J6": "right ankle", "J7": "neck"}


def two(a, b):
    return {"1": a, "2": b}


def efuse(ref, inp, out, enable, good, timer, limit, slope, monitor, why):
    pins = {n: inp for n in ("1", "2", "3", "16", "25")} | {n: out for n in map(str, range(17, 25))} | {n: GND for n in ("4", "5", "14", "26", "10", "11", "12")}
    return Placed(ref, "TPS259824O", "TPS259824O", "power-board:TI_RGE0024M", pins | {"6": enable, "13": good, "7": timer, "8": limit, "15": slope, "9": monitor}, "efuse", why)


def resistor(ref, value, a, b, why, buy=None, footprint=F06):
    return Placed(ref, R, value, footprint, two(a, b), buy or f"r{value}", why)


def capacitor(ref, value, a, b, buy, why, footprint=C06):
    return Placed(ref, C, value, footprint, two(a, b), buy, why)


def diode(ref, symbol, value, footprint, plus, minus, buy, why):
    """`plus` is the banded end (cathode), pin 1."""
    return Placed(ref, f"Device:{symbol}", value, footprint, two(plus, minus), buy, why)


def design() -> list[Placed]:
    return [
        # ---- battery in
        Placed("J1", "Battery lead", "Battery lead", "power-board:Battery_lead", {"1": "VBAT", "2": GND}, "battery_lead", "The battery's wires. The XT30 plug hangs on them, so no plug takes room on the board."),
        Placed("F1", "Device:Fuse", "10 A MINI", "power-board:Keystone_3564_pair", two("VBAT", "VF"), "fuse", "Melts if anything on the board fails or 12 to 20 A flows for long. The electronic fuses act first."),
        Placed("Q1", "P-channel MOSFET", "NTMFS003P03P8Z", "Package_SO:PowerPAK_SO-8_Single", {"5": "VF", "4": "Q1_GATE", "1": "VQ", "2": "VQ", "3": "VQ"}, "pfet", "Lets nothing through if the battery is wired backward. Works both ways otherwise, so braking servos and the charger can fill the battery."),
        resistor("R1", "100k", "Q1_GATE", GND, "Turns Q1 on whenever the battery is the right way round."),
        capacitor("C1", "100n", "VQ", "Q1_GATE", "c100n", "Keeps Q1 on through short dips of the battery."),
        Placed("R2", "Device:R_Shunt", "2 milliohm", "Resistor_SMD:R_1206_3216Metric", None, "shunt", "Current sensing."),
        capacitor("C2", "10u 35V", "VP", GND, "c10u", "Takes the spike when an electronic fuse cuts a short.", C12),
        capacitor("C3", "10u 35V", "VP", GND, "c10u", "Same, beside the other electronic fuse.", C12),
        diode("D1", "D_Zener", "SMBJ16A", "Diode_SMD:D_SMB", "VP", GND, "tvs_in", "Holds spikes on the battery side under 26 V. The parts there stand 30 V."),
        # ---- head
        efuse("U2", "VP", "VHEAD", "HEAD_EN", None, "U2_TIMER", "U2_LIMIT", "U2_SLOPE", "U2_MON", "Switches the head on and off with the slide switch, and cuts it off above 5 A or if shorted."),
        resistor("R3", "100k", "SW_ON", "HEAD_EN", "With R4: the head runs from about 5.6 V up."),
        resistor("R4", "27k", "HEAD_EN", GND, "Keeps the head off with the switch open or its wire broken."),
        capacitor("C4", "100n", "HEAD_EN", GND, "c100n", "Hides the switch's bouncing."),
        resistor("R5", "300", "U2_LIMIT", GND, "Sets 5.0 A."),
        resistor("R6", "2k4", "U2_MON", GND, "Load for the current output, which is only a test point."),
        capacitor("C5", "100n", "U2_TIMER", GND, "c100n", "Allows up to 10 A for about 47 ms."),
        capacitor("C6", "10n", "U2_SLOPE", GND, "c10n", "Raises the head's supply over 26 ms."),
        capacitor("C7", "10u 35V", "VHEAD", GND, "c10u", "Steadies the head's supply.", C12),
        diode("D2", "D_Schottky", "B340A", "Diode_SMD:D_SMA", "VHEAD", GND, "schottky", "Stops the head's cable from kicking below ground when a short is cut."),
        Placed("J2", "Head socket", "Head 12 V", "Connector_Molex:Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal", {"1": "VHEAD", "2": "VHEAD", "3": GND, "4": GND}, "head_socket", "Two wires each way up the neck, so one loose ground wire can't send the head's current through the USB cable."),
        resistor("R7", "4k7", "VHEAD", "LED_ON", "2 mA for the light."),
        Placed("D3", "Device:LED", "green", "LED_SMD:LED_0603_1608Metric", {"1": GND, "2": "LED_ON"}, "led_green", "Lit while the robot is on."),
        # ---- servos
        efuse("U1", "VP", "VS", "SERVO_EN", "SERVO_GOOD", "U1_TIMER", "U1_LIMIT", "U1_SLOPE", "U1_MON", "Switches the servos' power by software, and cuts it above 14.7 A for 0.1 s, above 31 A at once."),
        resistor("R8", "47k", "VHEAD", "SERVO_EN", "With R9: the servos let go when the battery sags to 6.3 V, before the computer loses power."),
        resistor("R9", "10k", "SERVO_EN", GND, "See R8. Also keeps the servos off."),
        capacitor("C8", "10n", "SERVO_EN", GND, "c10n", "Ignores spikes shorter than about 0.1 ms."),
        resistor("R10", "100", "U1_LIMIT", GND, "Sets 14.7 A."),
        resistor("R11", "820", "U1_MON", GND, "Load for the current output, which is only a test point."),
        capacitor("C9", "220n", "U1_TIMER", GND, "c220n", "Allows 14.7 to 31 A for about 0.1 s."),
        capacitor("C10", "10n", "U1_SLOPE", GND, "c10n", "Raises the servos' supply over 26 ms, so the capacitors draw under half an amp."),
        Placed("C11", CP, "330u 25V", "Capacitor_SMD:CP_Elec_8x10.5", two("VS", GND), "bulk", "Smooths the servos' supply."),
        Placed("C12", CP, "330u 25V", "Capacitor_SMD:CP_Elec_8x10.5", two("VS", GND), "bulk", "Smooths the servos' supply."),
        capacitor("C13", "10u 35V", "VS", GND, "c10u", "Fast part of the smoothing, left side.", C12),
        capacitor("C14", "10u 35V", "VS", GND, "c10u", "Fast part of the smoothing, right side.", C12),
        diode("D4", "D_Zener", "SMDJ13A", "Diode_SMD:D_SMC", "VS", GND, "tvs_servo", "Soaks up spikes from braking servos: starts at 14.4 to 15.9 V."),
        diode("D5", "D_Schottky", "B340A", "Diode_SMD:D_SMA", "VP", "VS", "schottky", "Lets braking servos push back into the battery while U1 is off."),
        resistor("R12", "4k7", "VS", "LED_SERVO", "2 mA for the light."),
        Placed("D6", "Device:LED", "orange", "LED_SMD:LED_0603_1608Metric", {"1": GND, "2": "LED_SERVO"}, "led_orange", "Lit while the servos have power: hands off."),
        *[Placed(ref, "Servo socket", f"Servo: {name}", "Connector_Molex:Molex_SPOX_5267-03A_1x03_P2.50mm_Vertical", {"1": GND, "2": "VS", "3": f"D_{ref}"}, "servo_socket", "All five are wired the same, so a cable in the wrong one does no harm.") for ref, name in SERVOS.items()],
        # ---- stop
        Placed("Q2", "Dual N-channel MOSFET", "DMN63D8LDW", SC70_6, {"1": GND, "2": "STOP", "6": "SERVO_EN", "5": "RTS_N", "4": "DTR_N", "3": "STOP_DRAIN"}, "nfet2", "First half holds the servos off. Second half releases it only while DTR is set and RTS is not."),
        resistor("R13", "100k", "VHEAD", "STOP", "Holds the servos off unless something acts against it."),
        capacitor("C15", "100n", "STOP", GND, "c100n", "Ignores noise shorter than about 1 ms."),
        resistor("R14", "1k", "STOP", "STOP_DRAIN", "Softens the discharge of C15."),
        Placed("JP1", "Jumper:SolderJumper_2_Open", "BENCH: servos on", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", {"1": "STOP", "2": GND}, None, "For tests without a computer. Leave open on the robot."),
        # ---- tail: charging and the slide switch
        Placed("J8", "Tail socket", "Tail", "Connector_Molex:Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal", {"1": "CHG_IN", "2": "CHG_SENSE", "3": "SW_FEED", "4": GND, "5": GND, "6": "SW_ON"}, "tail_socket", "One cable to the back: charging jack and slide switch."),
        Placed("U3", "TPS26600PWP", "TPS26600", "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
               {"1": "CHG_IN", "2": "CHG_IN", "3": "CHG_UV", "5": "CHG_OV", "6": "RTN", "7": "CHG_ON", "4": None, "15": "VP", "16": "VP", "14": None, "10": None, "11": "CHG_LIMIT", "12": None, "8": "RTN", "17": "RTN", "9": GND, "13": None},
               "charge_guard", "Charging works with the robot off. Blocks a wrong or backward charger and stops at 2.2 A."),
        capacitor("C16", "1u 100V", "CHG_IN", GND, "c1u100", "Calms the charger's cable when it is plugged in.", C12),
        resistor("R15", "820k", "CHG_IN", "CHG_UV", "R15, R16 and R17: charging from 6.6 V, never above 14.5 V."),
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
        capacitor("C20", "47p", "FT_DP", GND, "c47p", "From the maker's circuit."),
        capacitor("C21", "47p", "FT_DM", GND, "c47p", "From the maker's circuit."),
        Placed("U4", "FT231XQ", "FT231XQ", "Package_DFN_QFN:QFN-20-1EP_4x4mm_P0.5mm_EP2.5x2.5mm",
               {"12": "USB_VCC", "8": "FT_DP", "9": "FT_DM", "11": "3V3", "10": "3V3", "20": "3V3", "3": GND, "13": GND, "21": GND, "17": "TXD", "1": "RXD", "15": "TXDEN", "18": "DTR_N", "19": "RTS_N", "6": "SERVO_GOOD",
                "4": None, "5": None, "2": None, "14": None, "7": None, "16": None}, "usb", "Takes the place of Waveshare's servo board."),
        resistor("R22", "10k", "TXDEN", GND, "Keeps the board listening while the USB chip starts."),
        resistor("R24", "10k", "3V3", "SERVO_GOOD", "Tells the computer the servos' supply is up."),
        # Each chain gets its own driver. On one shared wire the resistors of all chains would slow every answer down
        *[Placed(chip, "74LVC1G126", "74LVC1G126", SC70_5, {"1": "TXDEN", "2": "TXD", "3": GND, "4": bus, "5": "3V3"}, "driver", f"Talks to the {name} while TXDEN is high, lets go otherwise.")
          for chip, (bus, name) in zip(("U5", "U7", "U8"), CHAINS.items())],
        Placed("U9", "74LVC1G11", "74LVC1G11", SC70_6, {"1": "BUS_L", "3": "BUS_R", "6": "BUS_N", "4": "HEARD", "5": "3V3", "2": GND}, "and3", "Listens to all three chains: a low on any of them comes through."),
        Placed("U10", "74LVC1G32", "74LVC1G32", SC70_5, {"1": "HEARD", "2": "TXDEN", "4": "RXD", "5": "3V3", "3": GND}, "or2", "Keeps the computer from hearing itself: no echo while the board talks."),
        capacitor("C22", "100n", "3V3", GND, "c100n", "Supply of the five small chips."),
        capacitor("C25", "100n", "3V3", GND, "c100n", "Supply of the five small chips."),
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
        *[Placed(f"H{i}", "Mounting hole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, None, "Screw M3.") for i in range(1, 5)],
    ]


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
