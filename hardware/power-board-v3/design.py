"""Power board v3 as data: every part, what each of its pins joins, and where to buy it.

The circuit drawing, the board, the price list and the checks are all made from this file.

VBAT  the battery's plus wire          VF  after the main fuse: live whenever the battery is plugged in
VQ    behind the main switch (Pololu 2815): on while the key is in. Feeds the head
VS    behind the servo switch Q1       V_J3 to V_J7  one servo socket's plus, after its own fuse
DATA  the servos' data wire, from the bought servo adapter. D_J3 to D_J7: one socket's data, after its resistor
TX    what the computer sends, from the serial cable in front of the adapter, so that no servo can pull it down. Keeps the timer running
FEED  goes out to the key on the back, which is two switches in one: ON comes back from one half and works the main switch,
ON_2 from the other and feeds the timer, so each half cuts the servos in a way of its own
"""

from dataclasses import dataclass
from pathlib import Path

GND = "GND"


@dataclass(frozen=True)
class Bought:
    """One line of the price list."""

    maker: str
    number: str
    what: str
    price: float  # US dollars for one
    seen: str  # where and when the price was read
    link: str
    also: str = ""  # what else fits
    sheet: str = ""
    spare: int = 0
    many: int = 1  # for what isn't on the drawing


@dataclass(frozen=True)
class Placed:
    ref: str
    symbol: str
    value: str
    footprint: str
    pins: dict  # pin number -> net; None means deliberately not connected
    buy: str | None  # key of PARTS
    why: str
    fit: bool = True


# ---------------------------------------------------------------- our own symbols: (pin, name, type) on each side, None for a gap
IN, OUT, ANY, NEEDS, GIVES, NONE = "input", "output", "passive", "power_in", "power_out", "no_connect"
SYMBOLS = {
    "Pololu 2815": {
        "left": [("1", "VIN", NEEDS), ("9", "ON", IN), None, ("2", "GND", NEEDS)],
        "right": [("4", "VOUT", GIVES), ("16", "SW", NONE)],
        "same": {"1": ("5", "6"), "4": ("11", "12"), "2": ("3", "7", "8", "10", "13", "14", "15")},
    },
    "74HCT123": {
        "left": [("1", "~{A}", IN), ("2", "B", IN), ("3", "~{R}", IN), None, ("9", "2~{A}", IN), ("10", "2B", IN), ("11", "2~{R}", IN), ("8", "GND", NEEDS)],
        "right": [("16", "VCC", NEEDS), ("15", "R/C", ANY), ("14", "C", ANY), ("13", "Q", OUT), ("4", "~{Q}", OUT), ("7", "2R/C", ANY), ("6", "2C", ANY), ("5", "2Q", OUT), ("12", "2~{Q}", OUT)],
    },
    "Battery wires": {"left": [], "right": [("1", "red+", ANY), ("2", "black-", ANY)]},
    "Head socket": {"left": [], "right": [("1", "plus", ANY), ("2", "plus", ANY), ("3", "minus", ANY), ("4", "minus", ANY)]},
    "Tail socket": {"left": [], "right": [("3", "charger+", ANY), ("2", "feed", ANY), ("1", "on", ANY), ("4", "on 2", ANY), ("5", "light", ANY), ("6", "ground", ANY)]},
    "Talk socket": {"left": [], "right": [("1", "tx", IN), ("2", "ground", ANY)]},
    "Adapter socket": {"left": [], "right": [("3", "S:data", ANY), None, ("2", "V:12V", ANY), ("1", "G:ground", ANY), ("4", "empty", ANY)]},
    "Servo socket": {"left": [], "right": [("3", "S:data", ANY), None, ("2", "V:12V", ANY), ("1", "G:ground", ANY)]},
    "Ground hole": {"left": [], "right": [("1", "ground", ANY)]},
    "Mounting hole": {"left": [], "right": []},
}

# ---------------------------------------------------------------- what to buy
DIGIKEY = "https://www.digikey.com/en/products/detail/"
SEEN, OLDER = "search result, Dec 29, 2026", "our list of Dec 29, 2026"
NOW = "search result, Dec 31, 2026"
GUESS = "guess, look it up before ordering"
PARTS = {
    "main_switch": Bought("Pololu", "2815", "Switch board, 4.5 to 32 V, blocks a backward battery", 8.49, "maker's page, Dec 29, 2026", "https://www.pololu.com/product/2815", sheet="https://www.pololu.com/file/0J1071/big-mosfet-slide-switch-schematic-diagram.pdf"),
    "servo_switch": Bought("Infineon", "IRF4905PBF", "P-channel transistor 55 V, 20 milliohm, TO-220", 3.70, SEEN, DIGIKEY + "infineon-technologies/IRF4905PBF/812139"),
    "charge_switch": Bought("UMW or onsemi", "FQP27P06", "P-channel transistor 60 V, 70 milliohm, TO-220", 1.76, SEEN, DIGIKEY + "umw/FQP27P06/24890186"),
    "timer": Bought("Texas Instruments", "CD74HCT123E", "Two timers that every pulse starts again, 16 legs", 0.88, SEEN, DIGIKEY + "texas-instruments/CD74HCT123E/38252", sheet="https://www.ti.com/lit/ds/symlink/cd74hct123.pdf"),
    "regulator": Bought("Texas Instruments", "LM78L05ACZ/NOPB", "5 V regulator 0.1 A, TO-92", 0.61, SEEN, DIGIKEY + "texas-instruments/LM78L05ACZ-NOPB/6333", "any 78L05 in TO-92"),
    "nfet": Bought("onsemi", "2N7000TA", "Small N-channel transistor, TO-92. Not a BS170: its legs are the other way round", 0.58, NOW, DIGIKEY + "onsemi/2N7000TA/976605", "any 2N7000 of onsemi"),
    "pnp": Bought("onsemi", "2N3906BU", "Small PNP transistor, TO-92", 0.27, NOW, DIGIKEY + "onsemi/2N3906BU/1414"),
    "main_fuse": Bought("Littelfuse", "029707.5WXNV", "MINI blade fuse 7.5 A, brown", 0.39, NOW, DIGIKEY + "littelfuse-inc/029707.5WXNV/146586", "any 7.5 A MINI fuse from a car parts shop", spare=1),
    "fuse_holder": Bought("Keystone", "3568", "Holder for a MINI blade fuse", 1.17, SEEN, DIGIKEY + "keystone-electronics/3568/2137306"),
    "servo_fuse": Bought("Littelfuse", "0251004.MXL", "Fast fuse 4 A with wire legs, 125 V", 1.24, NOW, DIGIKEY + "littelfuse-inc/0251004-MXL/700745", "0251004.NRT1L or .MRT1L, the same fuse on tape", spare=3),
    "adapter_fuse": Bought("Bourns", "MF-R010", "Fuse that resets itself: holds 0.1 A, opens at 0.2 A, 60 V", 0.40, NOW, DIGIKEY + "bourns-inc/MF-R010/259959", "Littelfuse 60R010"),
    "small_fuse": Bought("Bourns", "MF-R005-0", "Fuse that resets itself: holds 0.05 A, opens at 0.1 A, 60 V", 0.38, SEEN, DIGIKEY + "bourns-inc/MF-R005-0/1232764"),
    "absorber": Bought("Littelfuse", "1.5KE15A", "Spike absorber, starts at 14.3 to 15.8 V, one way", 0.70, OLDER, DIGIKEY + "littelfuse-inc/1-5KE15A/285854", "STMicroelectronics or Yageo 1.5KE15A"),
    "charge_diode": Bought("Vishay", "SB540-E3/54", "Schottky diode 40 V, 5 A", 1.37, NOW, DIGIKEY + "vishay-general-semiconductor-diodes-division/SB540-E3-54/76530", "SB560, 1N5822"),
    "zener": Bought("onsemi", "1N5243B", "Zener diode 13 V, 0.5 W", 0.17, NOW, DIGIKEY + "onsemi/1N5243B/977599"),
    "small_diode": Bought("onsemi", "1N4148", "Small diode", 0.10, NOW, DIGIKEY + "onsemi/1N4148/458603"),
    "bulk": Bought("Panasonic", "EEU-FR1E331", "Capacitor 330 uF 25 V, 8 x 11.5 mm", 0.71, NOW, DIGIKEY + "panasonic-electronic-components/EEU-FR1E331/2433549", "any 330 uF, 25 V, 8 mm wide and at most 12 tall, for switching supplies"),
    "bulk_small": Bought("Panasonic", "EEU-FR1E221", "Capacitor 220 uF 25 V, 6.3 x 11.2 mm", 0.71, NOW, DIGIKEY + "panasonic-industry/EEU-FR1E221/9921023", "any 220 uF, 25 V, 6.3 mm wide, for switching supplies"),
    "hold": Bought("Panasonic", "ECA-1EM470", "Capacitor 47 uF 25 V, 5 x 11 mm", 0.32, NOW, DIGIKEY + "panasonic-industry/ECA-1EM470/245010", "any 47 uF, 25 V or more, 5 mm wide and at most 11.5 tall"),
    "c4u7": Bought("TDK", "FG28X5R1E475KRT06", "Ceramic capacitor 4.7 uF 25 V, legs 5 mm apart, 2.5 mm thick", 0.40, NOW, "https://octopart.com/part/tdk/FG28X5R1E475KRT06", "FG28X5R1E475KRT00, the same one loose. The link shows what shops ask for it: take DigiKey's. No electrolytic: it would make the time vary"),
    "c1u": Bought("TDK", "FG24X7R1H105KRT06", "Ceramic capacitor 1 uF 50 V, legs 5 mm apart", 0.54, NOW, DIGIKEY + "tdk/FG24X7R1H105KRT06/5802988", "any 1 uF 50 V X7R with legs, at most 3 mm thick"),
    "c100n": Bought("Vishay", "K104K15X7RF5TL2", "Ceramic capacitor 100 nF 50 V, legs 2.5 mm apart", 0.29, NOW, DIGIKEY + "vishay-beyschlag-draloric-bc-components/K104K15X7RF5TL2/286538", "any 100 nF 50 V X7R with legs 2.5 mm apart"),
    "c47p": Bought("TDK", "FG18C0G1H470JNT06", "Ceramic capacitor 47 pF 50 V, legs 2.5 mm apart", 0.23, NOW, DIGIKEY + "tdk-corporation/FG18C0G1H470JNT06/445-173196-1-ND/5811801", "any 47 pF 50 V C0G with legs 2.5 mm apart"),
    "led": Bought("Kingbright", "WP710A10CGDK", "Light, 3 mm, green", 0.28, NOW, DIGIKEY + "kingbright/WP710A10CGDK/20381490", "any green 3 mm LED for about 2 V"),
    "r_half": Bought("Yageo", "MF0207FTE52-330R", "Resistor 330 ohm, 0.6 W, 6.3 mm long", 0.10, NOW, DIGIKEY + "yageo/MF0207FTE52-330R/9125688", "any 330 ohm from 1/2 W on that is no longer"),
    **{key: Bought("Yageo", number, f"Resistor {text}, 1/4 W, 1 percent", price, NOW, f"{DIGIKEY}yageo/{number}/{page}") for key, text, number, page, price in (
        ("r100", "100 ohm", "MFR-25FRF52-100R", 14795, 0.10), ("r2k2", "2.2 k", "MF0207FRE52-2K2", 9124942, 0.10), ("r3k3", "3.3 k", "MFR-25FBF52-3K3", 9138148, 0.10), ("r4k7", "4.7 k", "MF0207FTE52-4K7", 9125820, 0.10),
        ("r10k", "10 k", "MFR-25FRF52-10K", 14626, 0.10), ("r100k", "100 k", "MFR-25FRF52-100K", 14630, 0.11), ("r220k", "220 k", "MFR-25FBF52-220K", 9138096, 0.10), ("r1m", "1 M", "MFR-25FRF52-1M", "1.00MXTR-ND/15171", 0.11))},
    "servo_socket": Bought("Molex", "22-03-5035", "Servo socket, 3 pins 2.5 mm apart", 0.23, NOW, DIGIKEY + "molex/22-03-5035/WM18887-ND/403302"),
    "head_socket": Bought("Molex", "43045-0400", "Micro-Fit socket, 4 pins, lying down, locks", 1.45, NOW, DIGIKEY + "molex/0430450400/252527"),
    "tail_socket": Bought("Molex", "43045-0600", "Micro-Fit socket, 6 pins, lying down, locks", 2.04, NOW, DIGIKEY + "molex/0430450600/252528"),
    "adapter_socket": Bought("JST", "B4B-PH-K-S(LF)(SN)", "Socket, 4 pins 2 mm apart", 0.20, "search result, Dec 30, 2026", DIGIKEY + "jst-sales-america-inc/B4B-PH-K-S-LF-SN/926613"),
    "talk_socket": Bought("JST", "B2B-PH-K-S(LF)(SN)", "Socket, 2 pins 2 mm apart", 0.10, "search result, Dec 30, 2026", DIGIKEY + "jst-sales-america-inc/B2B-PH-K-S-LF-SN/926611"),
    "battery_lead": Bought("made by you:", "XT30U-M on 120 mm of 18 AWG", "Battery wires with the robot's half of the plug", 1.80, OLDER, ""),
}
EXTRAS = [  # not on the drawing, but paid for with the board
    Bought("JLCPCB", "2 layers, 84 x 44 mm, 1.6 mm, 1 oz", "Five bare boards with the slow shipping", 12.00, "guess from others' orders in 2026", "https://jlcpcb.com/", "OSH Park: three boards for $28.64, shipping free, no duty"),
    Bought("Waveshare", "Bus Servo Adapter (A)", "Joins the computer's serial port to the servos' data wire", 4.99, "maker's page, Dec 29, 2026", "https://www.waveshare.com/bus-servo-adapter-a.htm"),
    Bought("Adafruit", "3955", "Plug with four 200 mm wires for J9. Sold out there on that day, DigiKey has it too", 1.50, "maker's page, Dec 30, 2026", "https://www.adafruit.com/product/3955"),
    Bought("Molex", "50-37-5033", "Servo plug: one for that cable's other end, one that closes the adapter's second servo socket", 0.14, NOW, DIGIKEY + "molex/0050375033/280419", many=2),
    Bought("Molex", "08-70-1040", "Contact for the first of them", 0.23, NOW, DIGIKEY + "molex/0008701040/259393", many=3),
    Bought("Adafruit", "261", "Plug with 100 mm of wire for J12", 0.75, "maker's page in a search result, Dec 30, 2026", "https://www.adafruit.com/product/261"),
    Bought("Adafruit", "2003", "Silicone wire 30 AWG, 2 m. Lengthens it to the serial cable at the adapter", 0.75, "maker's page, Dec 31, 2026", "https://www.adafruit.com/product/2003"),
    Bought("Littelfuse", "1.5KE15A", "One more, only for its legs: cut each in two, and the four bits join the 2815 to the board", 0.70, OLDER, DIGIKEY + "littelfuse-inc/1-5KE15A/285854", "50 mm of bare copper wire, 1 mm thick"),
    Bought("Sullins", "PRPC006DAAN-RC", "Pins, 2 x 6. They join the 2815 to the board, too", 0.53, NOW, DIGIKEY + "sullins-connector-solutions/PRPC006DAAN-RC/2775288"),
    Bought("DigiKey", "UPS Ground", "Shipping the parts", 6.99, "shop's page, Dec 30, 2026", "https://www.digikey.com/en/help/same-day-shipping"),
    Bought("Würth", "97790603111", "Nylon screw M3 x 6 for Q1. No longer one, and its head at most 2.6 mm tall: there is little room below the board", 0.30, NOW, "https://www.digikey.com/en/products/detail/w%C3%BCrth-elektronik/97790603111/10056387"),
    Bought("Essentra", "04M030050HN", "Nylon nut M3 for it", 0.11, NOW, DIGIKEY + "essentra-components/04M030050HN/9677096"),
]

# ---------------------------------------------------------------- the circuit
UPRIGHT = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical"
LONG = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
CERAMIC, WIDER = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
CAN5 = "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"
TO92 = "Package_TO_SOT_THT:TO-92_Inline_Wide"
SERVO = "Connector_Molex:Molex_SPOX_5267-03A_1x03_P2.50mm_Vertical"
SOCKETS = {"3": "left hip", "4": "left knee", "5": "right hip", "6": "right knee", "7": "neck"}


def two(a, b):
    return {"1": a, "2": b}


def resistor(ref, value, a, b, buy, why, footprint=UPRIGHT):
    return Placed(ref, "Device:R", value, footprint, two(a, b), buy, why)


def capacitor(ref, value, a, b, buy, why, footprint=CERAMIC):
    return Placed(ref, "Device:C", value, footprint, two(a, b), buy, why)


def diode(ref, symbol, value, footprint, band, other, buy, why):
    return Placed(ref, f"Device:{symbol}", value, footprint, two(band, other), buy, why)


def design() -> list[Placed]:
    module = dict.fromkeys(("1", "5", "6"), "VF") | dict.fromkeys(("4", "11", "12"), "VQ") | dict.fromkeys(("2", "3", "7", "8", "10", "13", "14", "15"), GND) | {"9": "ON", "16": None}
    timer = {"1": "TRIG", "2": "P5V", "3": "P5V", "4": None, "5": None, "6": None, "7": None, "8": GND, "9": GND, "10": GND, "11": GND, "12": None, "13": "TALKING", "14": "TIMER_C", "15": "TIMER_RC", "16": "P5V"}
    return [
        # ---- battery in, main switch, button
        Placed("J1", "Battery wires", "Battery", "power-board-v3:Battery_wires", {"1": "VBAT", "2": GND}, "battery_lead", "The battery's wires lie on the board under a cable tie, so a tug never reaches the solder."),
        Placed("F1", "Device:Fuse", "7.5 A MINI", "Fuse:Fuseholder_Blade_Mini_Keystone_3568", two("VBAT", "VF"), "fuse_holder", "The main fuse. Everything on the board and in the tail is behind it."),
        Placed("U1", "Pololu 2815", "Pololu 2815", "power-board-v3:Pololu_2815", module, "main_switch", "The main switch, worked by the key on the back. Its own slider must stand on OFF, or the key does nothing. Blocks a battery wired backward."),
        Placed("F2", "Device:Polyfuse", "0.05 A", "Capacitor_THT:C_Disc_D7.5mm_W2.5mm_P5.00mm", two("VF", "FEED_F"), "small_fuse", "Makes a short in the key's cable harmless."),
        resistor("R20", "100", "FEED_F", "FEED", "r100", "Keeps the rush into C5 and C9 to 0.13 A, for the key's sake."),
        resistor("R8", "2.2k", "ON", GND, "r2k2", "Off when the key's wire breaks. Its 5 mA also keep the contact clean."),
        Placed("C9", "Device:C_Polarized", "47u 25V", CAN5, two("ON", GND), "hold", "Holds the main switch on for 0.1 s if a hard step shakes the key's contact open."),
        resistor("R9", "3.3k", "VQ", "LIGHT", "r3k3", "3 mA for the light over the key."),
        Placed("J8", "Tail socket", "Tail", "Connector_Molex:Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal", {"1": "ON", "2": "FEED", "3": "CHG_IN", "4": "ON_2", "5": "LIGHT", "6": GND}, "tail_socket", "Charging jack, key and its light on one plug. The light and the charger share pin 6."),
        Placed("J2", "Head socket", "Head 12 V", "Connector_Molex:Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal", {"1": "VQ", "2": "VQ", "3": GND, "4": GND}, "head_socket", "Two wires each way, so one loose ground wire can't send the head's current through the USB cable."),
        # ---- charging
        diode("D2", "D_Schottky", "SB540", "Diode_THT:D_DO-201AD_P5.08mm_Vertical_AnodeUp", "CHG_A", "CHG_IN", "charge_diode", "Makes a backward or shorted charger plug harmless. Costs 0.3 V, so he charges to about 90 percent."),
        Placed("Q3", "Transistor_FET:IRF9540N", "FQP27P06", "Package_TO_SOT_THT:TO-220-3_Vertical", {"1": "CHG_GATE", "2": "VF", "3": "CHG_A"}, "charge_switch", "Lets the charger in, but not from about 12.8 to 14.7 V up."),
        Placed("Q4", "Transistor_BJT:2N3906", "2N3906", TO92, {"1": "CHG_A", "2": "CHG_BASE", "3": "CHG_GATE"}, "pnp", "Shuts Q3 when D3 conducts."),
        diode("D3", "D_Zener", "1N5243B 13 V", "Diode_THT:D_DO-35_SOD27_P3.81mm_Vertical_AnodeUp", "CHG_Z", GND, "zener", "Conducts above 13 V, a wrong charger."),
        resistor("R17", "1M", "CHG_GATE", GND, "r1m", "Opens Q3. So large that it doesn't drain the battery."),
        resistor("R18", "10k", "CHG_A", "CHG_BASE", "r10k", "Keeps Q4 off until D3 really conducts."),
        resistor("R19", "4.7k", "CHG_BASE", "CHG_Z", "r4k7", "Limits D3's current with a 24 V charger to 2 mA."),
        # ---- the timer: talking keeps the servos on
        Placed("U3", "Regulator_Linear:L78L05_TO92", "78L05", TO92, {"1": "P5V", "2": GND, "3": "ON_2"}, "regulator", "5 V for the timer, straight from the key's other half: without it no timer, and without the timer no servos."),
        Placed("C5", "Device:C_Polarized", "47u 25V", CAN5, two("ON_2", GND), "hold", "Steadies U3, and feeds it for 0.02 s if the key's other contact is shaken open."),
        capacitor("C6", "100n", "P5V", GND, "c100n", "Steadies U3 and U2."),
        Placed("J9", "Adapter socket", "Servo adapter", "Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical", {"1": GND, "2": "V_J9", "3": "DATA", "4": None}, "adapter_socket", "Data, and 12 V for the adapter's own chips. Another kind of socket than the servos', so that no servo cable fits in here and this cable fits nowhere else."),
        Placed("F8", "Device:Polyfuse", "0.1 A", "Capacitor_THT:C_Disc_D7.5mm_W2.5mm_P5.00mm", two("V_J9", "VS"), "adapter_fuse", "The adapter takes about 0.03 A (a guess). If its cable gets crushed or it breaks, this lets no more than 0.1 to 0.2 A through."),
        Placed("J12", "Talk socket", "TX", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", {"1": "TX", "2": GND}, "talk_socket", "What the computer sends: joined into the serial cable from the head, next to the adapter. Another kind of plug than the servos', so that their 12 V can never get into it."),
        resistor("R10", "4.7k", "TX", "TRIG", "r4k7", "With C7: hides spikes from the motors. With R21: see there."),
        resistor("R21", "2.2k", "P5V", GND, "r2k2", "Without it, J12's signal could feed U2 through its input and keep the servos on with the key out."),
        capacitor("C7", "47p", "TRIG", GND, "c47p", "See R10.", "Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm"),
        resistor("R11", "100k", "P5V", "TRIG", "r100k", "Keeps the timer quiet while J12's cable is out."),
        Placed("U2", "74HCT123", "CD74HCT123E", "Package_DIP:DIP-16_W7.62mm", timer, "timer", "Every message the computer sends starts its 0.46 s again. Its output is high while the program talks."),
        capacitor("C8", "4.7u", "TIMER_RC", "TIMER_C", "c4u7", "With R12: 0.45 x 220k x 4.7u = 0.46 s.", WIDER),
        resistor("R12", "220k", "P5V", "TIMER_RC", "r220k", "See C8."),
        # ---- the servos' switch
        Placed("Q2", "Transistor_FET:2N7000", "2N7000", TO92, {"1": GND, "2": "TALKING", "3": "HOLD_OFF"}, "nfet", "Lets Q1 open while the timer runs."),
        resistor("R13", "100k", "TALKING", GND, "r100k", "Off if U2 is missing."),
        resistor("R14", "10k", "VQ", "HOLD_OFF", "r10k", "Shuts Q1 within 20 ms when Q2 lets go."),
        diode("D5", "D", "1N4148", "Diode_THT:D_DO-35_SOD27_P3.81mm_Vertical_AnodeUp", "GATE", "HOLD_OFF", "small_diode", "Shuts Q1 quickly, past R15."),
        resistor("R15", "1M", "GATE", "HOLD_OFF", "r1m", "With C4 and C3: opens Q1 slowly. Smaller, and a shorted servo cable at switch-on would heat Q1 more."),
        capacitor("C3", "100n", "VS", "GATE", "c100n", "See R15."),
        capacitor("C4", "1u", "VQ", "GATE", "c1u", "Keeps Q1 shut when the key is pressed.", WIDER),
        Placed("Q1", "Transistor_FET:IRF4905", "IRF4905", "power-board-v3:TO-220_lying", {"1": "GATE", "2": "VS", "3": "VQ"}, "servo_switch", "The servos' switch. Lies on copper that carries its heat away."),
        Placed("C1", "Device:C_Polarized", "220u 25V", "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", two("VS", GND), "bulk_small", "Smooths the servos' supply, in front."),
        Placed("C2", "Device:C_Polarized", "330u 25V", "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", two("VS", GND), "bulk", "Smooths the servos' supply, at the back."),
        diode("D1", "D_Zener", "1.5KE15A", "Diode_THT:D_DO-201AD_P5.08mm_Vertical_AnodeUp", "VS", GND, "absorber", "Soaks up spikes from braking servos."),
        resistor("R16", "4.7k", "VS", "LED_A", "r4k7", "2 mA for the light."),
        Placed("D4", "Device:LED", "green", "LED_THT:LED_D3.0mm", two(GND, "LED_A"), "led", "Lit while the servos have power. Don't touch a leg then."),
        # ---- servo sockets
        *[Placed(f"F{n}", "Device:Fuse", "4 A fast", LONG, two("VS", f"V_J{n}"), "servo_fuse", f"Protects the cable to the {name}.") for n, name in SOCKETS.items()],
        *[resistor(f"R{n}", "330", "DATA", f"D_J{n}", "r_half", f"Saves the other servos if 12 V gets onto the data wire of the {name}.") for n, name in SOCKETS.items()],
        *[Placed(f"J{n}", "Servo socket", name.capitalize(), SERVO, {"1": GND, "2": f"V_J{n}", "3": f"D_J{n}"}, "servo_socket", f"Cable to the {name}.") for n, name in SOCKETS.items()],
        Placed("J10", "Ground hole", "Neck ground", "power-board-v3:Ground_wire", {"1": GND}, None, "The neck's extra ground wire, 22 AWG."),
        *[Placed(f"H{i}", "Mounting hole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, None, "Screw M3, head at most 6 mm wide.") for i in range(1, 5)],
    ]


def parts() -> dict[str, Placed]:
    found = {}
    for part in design():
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


def price_list() -> list[tuple[int, Bought]]:
    """How many of each, spares included."""
    count = {}
    for part in parts().values():
        if part.buy:
            count[part.buy] = count.get(part.buy, 0) + 1
    count["main_fuse"] = 1
    return [(count[key] + bought.spare, bought) for key, bought in PARTS.items()] + [(bought.many, bought) for bought in EXTRAS]


PRICES = """# What power board v3 costs

US dollars, without sales tax. **Nothing has been ordered.** Prices in *italics* are guesses. "Search result" means that a web search showed the shop's price; the shop's own page wasn't opened, because most refuse automated reading. This page is made by `python design.py`.

**About ${without:.0f} for one robot, or ${all:.0f} with the main switch board (Pololu 2815).** Guesses make up ${guessed:.0f} of it, and ${boards:.0f} of that is the boards.

## Buying the bare boards

| Where | What you get | Price |
|---|---|---|
| [JLCPCB](https://jlcpcb.com/), China | 5 boards | *$12*, a guess. The real sum, with shipping and duty, shows at the checkout before you pay |
| [OSH Park](https://oshpark.com/), USA | 3 boards | $28.64: $5 for each square inch, shipping free, no duty |

**Take JLCPCB if its checkout shows less than $25, otherwise OSH Park.** For this simple board both are good enough. Order the slow shipping: the fast courier alone costs more than the boards.

What others paid JLCPCB in 2026: $9.59 for ten small boards without any import fee ([forum](https://tinkerdifferent.com/posts/48551/)), or about $31 with a fast courier and customs handling ([guide](https://pamfinds.pages.dev/guides/pcb-tariffs-us-makers-2026/)). To order, upload `fabrication.zip` from [handout/](handout/): 2 layers, 1.6 mm, 1 oz copper, lead-free finish.

## Parts

| | Part | Where on the board | Each | Together | Price from |
|---|---|---|---|---|---|
{rows}
| | | **All** | | **${all:.2f}** | |

Can be left out: the {spares} spare fuses (${spare:.2f}), the light "SERVOS ON" with its resistor (${light:.2f}). Tools aren't counted: a soldering iron with solder (about *$40*), a meter (about *$20*).

## Having it assembled

**Two boards by JLCPCB, the fewest they assemble: about $135 or about $270.** Their [price page](https://jlcpcb.com/help/article/pcb-assembly-price) (read December 30, 2026) doesn't say whether the fee for each kind of part also counts for parts with wire legs. One guide says no, a forum answer of theirs says yes. Their checkout shows it.

| Two boards | |
|---|---|
| Bare boards | *4* |
| Setup 8.18, stencil 1.53, labor for hand-soldering 3.58 | 13 |
| 2 x 137 solder joints at $0.0164 | 4 |
| Parts at US shop prices | *57* |
| Fee for 33 kinds of parts at $3.07 | 0 or 101 |
| Import duty, 35 percent | 27 or 63 |
| Courier | *30* |
| **In all** | **about 135 or 270** |

You'd still solder the 2815 (they don't stock it), the battery wires and the ground wire yourself, and buy those parts, the servo adapter and the spare fuses on top. The timer chip had no stock at their sister shop LCSC when we looked. We couldn't check their own list of parts.

A version with small surface parts from their free list would cost roughly *$130 to 160* for two. It needs a new layout, and a blown part is hard to change at home. Not worth it for one robot.
"""


def prices():
    listed, places = price_list(), {}
    for part in parts().values():
        places.setdefault(part.buy or "nothing", []).append(part.ref)
    keys = {id(bought): key for key, bought in PARTS.items()}
    rows, guessed = [], 0
    for n, b in listed:
        guess = "guess" in b.seen
        guessed += guess * n * b.price
        name = f"[{b.number}]({b.link})" if b.link else b.number
        spare = f" + {b.spare} spare" if b.spare else ""
        each, both = (f"*{x:.2f}*" if guess else f"{x:.2f}" for x in (b.price, n * b.price))
        rows.append(f"| {n} | {b.what}: {'' if b.maker == 'any' else b.maker + ' '}{name}{f'. Or: {b.also}' if b.also else ''} | {' '.join(places.get(keys.get(id(b)), []))}{spare} | {each} | {both} | {'*guess*' if guess else b.seen} |")
    everything = sum(n * b.price for n, b in listed)
    spares = PARTS["servo_fuse"]
    text = PRICES.format(all=everything, without=everything - PARTS["main_switch"].price, guessed=guessed, boards=EXTRAS[0].price, rows="\n".join(rows), spares=spares.spare, spare=spares.spare * spares.price, light=PARTS["led"].price + PARTS["r4k7"].price)
    (Path(__file__).parent / "prices.md").write_text(text, encoding="utf8", newline="\n")
    print(f"{len(parts())} parts, ${everything:.2f} with shipping, ${everything - PARTS['main_switch'].price:.2f} without the 2815, ${guessed:.2f} of it guessed")


if __name__ == "__main__":
    for net, ends in sorted(nets().items()):
        print(f"{net:10} {' '.join(f'{ref}.{pin}' for ref, pin in ends)}")
        assert len(ends) > 1, net
    prices()
