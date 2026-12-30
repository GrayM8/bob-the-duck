"""The power wiring: where its loose parts sit, what joins what and why, and how long to cut each wire.

    uv run wiring.py          prints the list of wires to cut

Battery -> plug -> power board -> servos, head, slide switch and charging jack. wiring.png shows all of it. The board
(hardware/power-board/) holds the fuses, the electronic switches, the capacitors, the servos' data circuit and the
battery monitor. Rules that shape it:
- Each leg has two cables from the board: one feeds the three hip servos, the other the knee and the ankle. A chain
  through all five would lift the ankle's ground up to 0.8 V while walking, and its answers could be misread. Feeding
  one chain from both ends would survive a broken cable, but needs one more cable that bends at the hip and the knee.
- All five servo sockets are the same, so a cable in the wrong one does no harm. Every data wire has a 330 ohm resistor
  on the board: if a ground wire comes loose, 12 V can reach the data line, and the resistor keeps that to 23 mA.
- Each servo socket has its own slow 4 A fuse, for a crushed cable that leaks too little for the board's main switch.
- The head has two wires each way. If one comes loose, its current doesn't look for another way through the thin cables.
- The slide switch only carries a signal, so its wires and the jack's share one thin cable.
- In the head, the computer gets 5 V over wires of its own. All else shares a second pair, so a stuck antenna or a loud
  speaker can't pull the computer's voltage down. HEAD lists them. Why: ../power-board/review/head-5v.md.
- The antenna servos run on 5 V and have the same plug as the 12 V ones, which would kill them. So both sockets of their
  adapter are in use, and the free socket of the last neck servo gets a blank plug.
  It holds one contact, for a second ground wire from the board: with one alone, the neck's ground rises by up to 0.56 V.

The fuse and the battery are enough only because the software limits the servos' force: 60 percent while getting up,
80 percent always. If it ever doesn't, the board cuts the servos' power: above 12 A after 0.1 s, before the fuse melts.

Places are in robot coordinates at rest. Only ideas so far: nothing here has a mount yet.
The cables through the hips have a loose loop at every joint and are tied down between them: hip_cables.py. Up the neck
the wires lie side by side in one flat bundle, with a loose loop at the neck, one in a tray at the turn joint and one at
the tilt joint: neck_cables.py and bundle.py. Some of the tail's wires bend a little too sharply behind their plug.
"""

from itertools import product
from math import ceil

import numpy as np

import hip_cables
import joints
import neck_cables
from core import Item, Vec, Wire, turn_for, turned
from parts import motion, power
from parts.power_board import POWER_BOARD, THICK
from wiring_ways import WAYS

RED, BLACK, WHITE, GRAY = "#c8201e", "#202124", "#e8e8e4", "#8a8f98"
MOST_CAPACITANCE = 2000  # uF on the servos' supply. More, and switching on could trip the battery's protection

BOARD_AT: Vec = (-85.5, 0, 79.5 + THICK)  # the middle of its top face. The mount's beams meet its underside at 79.5


# ---------------------------------------------------------------- places
def items() -> list[Item]:
    """The parts the wires need, on top of the battery, jack, switch and regulator in robot.py."""
    plug = turn_for((0, 1, 0), (0, 0, 1))
    return [
        # Behind the battery bar, reached through the back once the rear belly is off. Pull the pair out on its wires, then unplug it
        Item("battery_plug_female", power.xt30_female(), "trunk", "body", (-140.6, -8.9, 20.5), plug, (0, -1, 0), 7, may_touch=("battery_plug_male",), decided=False, rides="battery_plug_male"),
        Item("battery_plug_male", power.xt30_male(), "trunk", "body", (-140.6, -8.9, 20.5), plug, (-1, 0, 0), 7, may_touch=("battery_plug_female",), decided=False),
        # Over the rear deck. Its fuse and servo sockets are on top, the head's and the tail's sockets at the back
        Item("power_board", POWER_BOARD, "trunk", "body", BOARD_AT, (0, 0, 0), (0, 0, 1), 5, may_touch=("trunk_top_back",)),
    ]  # fmt: skip


BLANK = "neck_blank_plug"


def blank_plug(servo: Item) -> Item:
    """Closes the last neck servo's free socket. An antenna plugged in there would get 12 V, and so would the computer
    through the antennas' adapter."""
    out = tuple((-turned(servo.turn)[:, 2]).round(6).tolist())  # its sockets are on its back
    return Item(BLANK, motion.BLANK_PLUG, servo.on, servo.area, servo.at, servo.turn, out, 1, held_by=(servo.id,), may_touch=(servo.id,), rides=servo.id)


def fit_into(others: list[Item]) -> list[Item]:
    """The robot's items with these added. Where both have the same id, the one here counts."""
    mine = {item.id: item for item in [*items(), *(blank_plug(item) for item in others if item.id == "head_roll_servo")]}
    return [item for item in others if item.id not in mine] + list(mine.values())


# ---------------------------------------------------------------- wires
OWN = "The battery's own wire. About 80 mm and 22 AWG in our notes: measure it."
LEAD = "Soldered to the board, with the robot's half of the plug on its end. Keep it this short: nothing before the fuse protects it."
CABLE = "A servo's own 15 cm cable, not cut."
SHORT = "Make it from fine-stranded 22 AWG silicone wire and two servo plugs. A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move."
KNEE = "Feeds the knee and, through it, the ankle. Make it from fine-stranded 22 AWG silicone wire and two servo plugs. If it breaks or comes loose, both go limp and he falls, so tie it down close to both plugs."
LONGER = "Make it from fine-stranded 22 AWG silicone wire and two servo plugs. A servo's own 15 cm cable is too short for the way."
MADE = {  # servo cables made to length, by the servo they lead to, and why
    "hip_pitch_servo": SHORT,
    "head_pitch_servo": SHORT,
    "head_roll_servo": SHORT,
    "head_yaw_servo": LONGER + " It goes down to the front deck and from there up again with the head's other wires. Straight up from the nod servo, it would get pinched when he nods.",
}
NECK = "Lies in the flat bundle up the neck. Both pairs share one locking plug at the board. The regulator sits beside the computer, so its 5 volts don't sag on a long wire."
TAIL = "One of six on the tail's locking plug."


def wires() -> list[Wire]:
    def wire(id, name, start, end, carries="11.1 V", note="", gauge="22 AWG", long=None):
        color = {"11.1 V": RED, "ground": BLACK, "signal": WHITE}[carries]
        return Wire(id, name, start, end, WAYS[id], {"18 AWG": power.WIRE_18, "22 AWG": 1.7}[gauge], color=color, carries=carries, gauge=gauge, long=long, decided=False, note=note)

    def servo(id, name, socket, end, note, part=None, long=None, way=None):
        return Wire(id, name, f"power_board.{socket}", end, way or WAYS[id], flat=(4.6, 1.5), color="#c5202a", carries="11.1 V, ground and servo data", gauge="22 AWG", part=part, long=long, decided=False, note=note)

    plus, minus = "11.1 V", "ground"
    return [
        wire("battery_plus", "Battery to its plug, plus", "battery.plus", "battery_plug_female.plus", plus, OWN, long=80),
        wire("battery_minus", "Battery to its plug, minus", "battery.minus", "battery_plug_female.minus", minus, OWN, long=80),
        wire("board_plus", "Plug to power board, plus", "battery_plug_male.plus", "power_board.battery plus", plus, LEAD, "18 AWG"),
        wire("board_minus", "Plug to power board, minus", "battery_plug_male.minus", "power_board.battery minus", minus, LEAD, "18 AWG"),
        # The tail's cable: six wires, one plug
        wire("jack_plus", "Charging jack, plus", "charging_jack.plus", "power_board.charger plus", plus, TAIL + " Charging works with the switch off."),
        wire("jack_minus", "Charging jack, minus", "charging_jack.minus", "power_board.charger minus", minus, TAIL),
        wire("jack_sense", "Charging jack, its own contact", "charging_jack.switched", "power_board.plug sensor", "signal", TAIL + " Tells the board a charger is plugged in. Without one the jack is dead."),
        wire("switch_in", "Slide switch, in", "power_switch.small_in_1", "power_board.switch in", plus, TAIL + " Only a tiny signal: the board does the switching."),
        wire("switch_ground", "Slide switch, ground", "power_switch.small_in_3", "power_board.switch ground", minus, TAIL + " The switch board doesn't work without it."),
        wire("switch_out", "Slide switch, out", "power_switch.small_out_1", "power_board.switch out", plus, TAIL),
        # Servo cables
        servo("left_cable", "Cable to the left leg", "left hip", "left_hip_yaw_servo.a", SHORT, way=hip_cables.get("board to turn", "left", 1, 1)),
        servo("right_cable", "Cable to the right leg", "right hip", "right_hip_yaw_servo.b", SHORT, way=hip_cables.get("board to turn", "right", 1, 1)),
        servo("neck_cable", "Cable to the neck", "neck", "neck_pitch_servo.b", CABLE, motion.SERVO_CABLE, 150, neck_cables.way("neck_cable")),
        servo("left_knee_cable", "Cable to the left knee", "left knee", "left_knee_servo.b", KNEE, way=hip_cables.to_the_knee("left")),
        servo("right_knee_cable", "Cable to the right knee", "right knee", "right_knee_servo.a", KNEE, way=hip_cables.to_the_knee("right")),
        # The head's cable: four wires, one plug
        *[Wire(f"regulator_{sign}", f"Regulator, {sign} (two wires)", f"power_board.head {sign}", f"regulator.{port}", neck_cables.way(f"regulator_{sign}"), flat=(3.4, 1.7), color=color, carries=carries, gauge="2 x 22 AWG", decided=False, note=NECK)
          for sign, port, carries, color in (("plus", "in", plus, RED), ("minus", "ground_in", minus, BLACK))],
        # Battery monitor
        Wire("sensor_cable", "Cable to the motion sensor", "power_board.sensor", "motion_sensor.qwiic a", WAYS["sensor_cable"], 2.6, color=GRAY, carries="3.3 V, ground and sensor data", gauge="28 AWG",
             decided=False, note="A ready-made Qwiic cable. The computer reads the battery's voltage and current over the motion sensor's second socket."),
    ]  # fmt: skip


# The head's own wires, not in the model yet: from, to, thickness, about how long in mm (None: when its parts have places)
HEAD = [
    ("Regulator, first 5 V hole and ground", "Pi's pins 2 and 4, ground 6 and 9", "20 AWG", 100),
    ("Regulator, second 5 V hole and ground", "5 V split: two WAGO 221-415", "20 AWG", None),
    ("5 V split", "Hearing board's 5 V plug", "24 AWG", None),
    ("5 V split, a 1N5817 diode for each", "Left and right eye", "24 AWG", None),
    ("5 V split, 5.6 ohm", "Headlamp and its transistor", "24 AWG", None),
    ("5 V split, resettable fuse 60R110XU", "Antenna adapter's screw terminal, 470 uF across it", "22 AWG", None),
    ("Pi's last USB socket", "Antenna adapter", "USB cable", None),
    ("Antenna adapter", "Left and right antenna servo, a socket each", "their own cables", None),
]


# ---------------------------------------------------------------- lengths
def longest(wire: Wire, places: dict[str, Item]) -> float:
    """The longest the way gets as the joints between its ends move, in mm. places: every item by its id."""
    import check

    used = {}
    for body in {body for body, _ in check.way_points(wire, places)}:
        used |= {joint["name"]: joint for joint in _joints(body)}
    ends = [[(name, joint[end]) for end in ("min", "max")] + [(name, 0)] for name, joint in used.items()]
    return max(check.length(check.path(wire, places, dict(angles))) for angles in product(*ends))


def _joints(body: str) -> list[dict]:
    """The joints between the trunk and a body."""
    known, found = {b["id"]: b for b in joints.bodies()}, []
    while known[body]["joint"]:
        found.append(known[body]["joint"])
        body = known[body]["parent"]
    return found


def cut_length(wire: Wire, places: dict[str, Item]) -> int:
    """How long to cut it: the longest way, plus 5 percent for bends and 12 mm to strip at each end, up to the next 10 mm."""
    return ceil((longest(wire, places) * 1.05 + 24) / 10) * 10


def main():
    from robot import robot

    whole = robot()
    places = {item.id: item for item in fit_into(whole.items)}
    total, mine = {}, wires()
    known = {wire.id for wire in mine}
    for wire in [*mine, *(wire for wire in whole.wires if not wire.part and wire.id not in known)]:
        long = wire.long if wire.part else cut_length(wire, places)
        pair = wire.gauge.startswith("2 x ")
        key = wire.gauge.removeprefix("2 x "), "servo's own cable" if wire.part else wire.carries
        total[key] = total.get(key, 0) + long * (1 + pair)
        print(f"{wire.name:34} {wire.gauge:14} {long:4} mm  {wire.start} -> {wire.end}")
    print()
    for (gauge, carries), long in total.items():
        print(f"{gauge:14} {carries:29} {long / 1000:.2f} m")
    print("\nIn the head, not in the sums above")
    for start, end, gauge, long in HEAD:
        print(f"{gauge:16} {f'{long} mm' if long else 'to measure':10}  {start} -> {end}")


if __name__ == "__main__":
    main()
