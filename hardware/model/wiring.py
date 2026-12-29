"""The power wiring: where its loose parts sit, what joins what and why, and how long to cut each wire.

    uv run wiring.py          prints the list of wires to cut

Battery -> plug -> fuse -> switch -> plus connectors -> servos, servo board and 5 volt regulator, and back through
the minus connectors. Three rules shape it:
- Servo power goes straight to each chain. Only the data wire goes through the servo board, which is made for 6 A.
- Each leg gets power at both ends. Otherwise the ankle's ground rises up to 0.8 V while walking, and its answers
  could be misread.
- Each data wire runs beside its own ground and has a 330 ohm resistor. If a ground wire comes loose, 12 V can
  reach the data line, and the resistor keeps that to about 36 mA.

The 10 A fuse and the battery are enough only because the software limits the servos' force: 60 percent while
getting up, 80 percent always. At full force a get-up pulls about 22 A and could blow the fuse.

Lever connectors are for the first build. POWER_BOARD is the room for one small board that would replace them.
Places are in robot coordinates at rest. Only ideas so far: nothing here has a mount yet.
The ways of the wires were found with the robot standing still. The six that cross joints, to the ankles and up the
neck, kink when it moves: they still need a loop of slack at each joint, and the foot covers an opening.
"""

from itertools import product
from math import ceil

import numpy as np

import joints
from core import Item, Vec, Wire, turn_for
from parts import motion, power
from wiring_ways import WAYS

RED, BLACK, WHITE = "#c8201e", "#202124", "#e8e8e4"
MOST_CAPACITANCE = 2000  # uF added to the servos' supply. More, and switching on could trip the battery's protection

# A later 50 x 40 mm board with the battery input, six locking outputs, the capacitor and the data resistors:
# its middle, and its size front to back, side to side and up. It goes where the four stacked connectors are.
POWER_BOARD: tuple[Vec, Vec] = (-85.5, 0, 85.5), (40, 50, 16)


# ---------------------------------------------------------------- places
def items() -> list[Item]:
    """The parts the wires need, on top of the battery, jack, switch and regulator in robot.py."""
    lever = motion.WAGO_5
    left, right = (0, 0, 180), (0, 0, 0)
    stack = dict(on="trunk", area="body", pull=(0, 0, 1), decided=False)
    plug = turn_for((0, 1, 0), (0, 0, 1))
    fuse_at = (-103, 43.3, 44)
    return [
        # Behind the battery bar, reached through the back once the rear belly is off
        Item("battery_plug_female", power.xt30_female(), "trunk", "body", (-140.6, -11, 20.5), plug, (0, -1, 0), 7, may_touch=("battery_plug_male",), decided=False),
        Item("battery_plug_male", power.xt30_male(), "trunk", "body", (-140.6, -11, 20.5), plug, (0, 1, 0), 7, may_touch=("battery_plug_female",), decided=False),
        # Along the left side, above the battery: take the tail off and pull the lid up to change the fuse
        Item("fuse_holder", power.fuse_holder(), "trunk", "body", fuse_at, (0, 0, 0), (0, 1, 0), 7, may_touch=("fuse",), decided=False),
        Item("fuse", power.fuse(), "trunk", "body", tuple(np.add(fuse_at, power.FUSE_IN_HOLDER).tolist()), (0, 0, 0), (0, 0, 1), 6, held_by=("fuse_holder",), may_touch=("fuse_holder",), decided=False),
        # Turned so its servo sockets are on the right, beside the minus wires. Raised a little, clear of two screw heads
        Item("servo_adapter", motion.SERVO_ADAPTER, "trunk", "body", (-85.25, 0, 59.5), (0, 0, 180), (0, 0, 1), 12, may_touch=("trunk_top_back",), decided=False),
        # On a shelf over the servo board: plus on the left, minus on the right
        Item("plus_connector_1", lever, at=(-86, 9.9, 77.4), turn=left, order=5, may_touch=("plus_connector_2",), **stack),
        Item("plus_connector_2", lever, at=(-86, 9.9, 85.9), turn=left, order=4, may_touch=("plus_connector_1",), **stack),
        Item("minus_connector_1", lever, at=(-86, -9.9, 77.4), turn=right, order=5, may_touch=("minus_connector_2",), **stack),
        Item("minus_connector_2", lever, at=(-86, -9.9, 85.9), turn=right, order=4, may_touch=("minus_connector_1",), **stack),
        # Behind the shelf, facing forward
        Item("plus_connector_3", lever, at=(-123.5, 31, 71), turn=(0, 0, 90), order=4, **stack),
        Item("minus_connector_3", lever, at=(-117, -31, 71), turn=(0, 0, 90), order=4, may_touch=("data_connector",), **stack),
        # Under that, above the charging jack: the data wires stay beside the minus wires
        Item("data_connector", lever, "trunk", "body", (-117, -31, 62), (0, 0, 90), (0, 0, 1), 5, may_touch=("minus_connector_3", "left_data_resistor", "right_data_resistor", "neck_data_resistor"), decided=False),
        *[Item(f"{chain}_data_resistor", power.data_resistor(), "trunk", "body", (-99.2, y, 65), (0, 0, 0), (1, 0, 0), 3, held_by=("data_connector",), may_touch=("data_connector",), decided=False)
          for chain, y in (("left", -19.64), ("neck", -25.32), ("right", -31.0))],
        # In front of the shelf
        Item("servo_capacitor", power.servo_capacitor(), "trunk", "body", (-65.4, 10, 82), turn_for((0, 0, 1), (-1, 0, 0)), (0, 0, 1), 5, decided=False),
    ]  # fmt: skip


def fit_into(others: list[Item]) -> list[Item]:
    """The robot's items with these added. Where both have the same id, the one here counts."""
    mine = {item.id: item for item in items()}
    return [item for item in others if item.id not in mine] + list(mine.values())


# ---------------------------------------------------------------- wires
OWN = "The battery's own wire. About 80 mm and 22 AWG in our notes: measure it."
FUSE_OWN = "The fuse holder's own wire, 94 mm give or take 5. It is black: mark it red."
LINK = "Joins two connectors into one bigger one."
HALF = "Half of a servo cable, cut. Its thickness isn't published: 22 AWG or thinner."
DATA = "Half of a servo cable. It runs beside its own ground, and its resistor sits right at the connector."
ANKLE = ("Feeds the leg from its far end too. The ankle's ground stays put, the first plug carries less than half, and one loose "
         "ground can't send 12 V into the data line. Ends in half a servo cable with its data wire pulled out.")
NECK = "Up through the neck in a braided sleeve. The regulator sits beside the computer, so its 5 volts don't sag on a long wire."


def wires() -> list[Wire]:
    def wire(id, name, start, end, carries="11.1 V", note="", gauge="18 AWG", long=None, part=None):
        color = {"11.1 V": RED, "ground": BLACK, "servo data": WHITE}[carries]
        d = {"18 AWG": power.WIRE_18, "22 AWG": 1.7}.get(gauge, 1.3)
        return Wire(id, name, start, end, WAYS[id], d, color=color, carries=carries, gauge=gauge, part=part, long=long, decided=False, note=note)

    def servo(id, name, start, end, carries, note=HALF):
        return wire(id, name, start, end, carries, note, "not published", 140, motion.SERVO_CABLE)

    plus, minus, data = "11.1 V", "ground", "servo data"
    return [
        wire("battery_plus", "Battery to its plug, plus", "battery.plus", "battery_plug_female.plus", plus, OWN, "22 AWG", 80),
        wire("battery_minus", "Battery to its plug, minus", "battery.minus", "battery_plug_female.minus", minus, OWN, "22 AWG", 80),
        wire("plug_to_fuse", "Plug to fuse", "battery_plug_male.plus", "fuse_holder.in", plus, FUSE_OWN + " The fuse comes first, so everything after the plug is protected.", long=94),
        wire("fuse_to_switch", "Fuse to switch", "fuse_holder.out", "power_switch.in", plus, FUSE_OWN + " This way takes 92 of it: a short one needs a piece added.", long=94),
        wire("jack_plus", "Charging jack, plus", "charging_jack.plus", "power_switch.in", plus,
             "Soldered to the fuse's wire just before the switch, under heat-shrink: the hole takes only one wire this thick. Charging works with the switch off, and goes through the fuse."),
        wire("jack_minus", "Charging jack, minus", "charging_jack.minus", "power_switch.ground_in", minus, "Meets the other minus wires on the switch, which saves a place in the connectors."),
        wire("switch_ground", "Switch ground", "power_switch.ground_out", "minus_connector_1.2", minus, "The switch doesn't work without it. Apart from that it only carries the charger's current."),
        wire("main_plus", "Switch to connectors", "power_switch.out", "plus_connector_1.5", plus, "Everything the robot uses goes through here."),
        wire("main_minus", "Plug to connectors, minus", "battery_plug_male.minus", "minus_connector_1.1", minus, "Everything comes back through here. The switch only cuts plus."),
        *[wire(f"{sign}_link_{n}", f"Link between {sign} connectors, {n}", f"{sign}_connector_{a}", f"{sign}_connector_{b}", carries, LINK)
          for sign, carries, rear in (("plus", plus, 5), ("minus", minus, 1)) for n, a, b in ((1, "1.3", "2.3"), (2, f"2.{rear}", "3.3"))],
        # Straight from the connectors to each chain
        *[servo(f"{chain}_{kind}", f"{name}, {kind}", socket, end, carries, note)
          for chain, name, socket, to_plus, to_minus in (("left", "Left leg", "left_hip_yaw_servo.a", "1.2", "1.4"), ("right", "Right leg", "right_hip_yaw_servo.b", "1.1", "1.5"), ("neck", "Neck", "neck_pitch_servo.b", "2.2", "2.4"))
          for kind, end, carries, note in (("plus", f"plus_connector_{to_plus}", plus, HALF), ("minus", f"minus_connector_{to_minus}", minus, HALF), ("data", f"{chain}_data_resistor.out", data, DATA))],
        *[wire(f"{side}_ankle_{sign}", f"{side.capitalize()} ankle, {sign}", f"{sign}_connector_3.{place}", f"{side}_ankle_servo.{socket}", carries, ANKLE)
          for side, sign, place, socket, carries in (("left", "plus", 5, "b", plus), ("left", "minus", 2, "b", minus), ("right", "plus", 4, "a", plus), ("right", "minus", 1, "a", minus))],
        # The servo board
        servo("board_data", "Servo board, data", "servo_adapter.servo 1", "data_connector.2", data,
              "Half of a servo cable. Pull its plus and minus wires out of the plug, or servo current would flow through the board."),
        wire("board_plus", "Servo board, plus", "plus_connector_1.4", "servo_adapter.power", plus, "Only runs the board itself."),
        wire("board_minus", "Servo board, minus", "minus_connector_3.4", "servo_adapter.power", minus, "Also the ground its data wire needs."),
        # Everything else
        wire("regulator_plus", "Regulator, plus", "plus_connector_2.1", "regulator.in", plus, NECK),
        wire("regulator_minus", "Regulator, minus", "minus_connector_2.5", "regulator.ground_in", minus, NECK),
        wire("capacitor_plus", "Servo capacitor, plus", "servo_capacitor.plus", "plus_connector_2.4", plus, f"Smooths the servos' supply. Keep it to {MOST_CAPACITANCE} uF in all."),
        wire("capacitor_minus", "Servo capacitor, minus", "servo_capacitor.minus", "minus_connector_2.2", minus, "Solder the wires to its short legs and cover them with heat-shrink."),
    ]  # fmt: skip


# ---------------------------------------------------------------- lengths
def longest(wire: Wire, places: dict[str, Item]) -> float:
    """The longest the way gets as the joints between its ends move, in mm. places: every item by its id."""
    import check

    used = {}
    for body in {body for body, _ in check.way_points(wire, places)}:
        used |= {joint["name"]: joint for joint in _joints(body)}
    ends = [[(name, joint[end]) for end in ("min", "max")] + [(name, 0)] for name, joint in used.items()]
    return max(check.length(check.path(wire, places, joints.pose(dict(angles)))) for angles in product(*ends))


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

    places = {item.id: item for item in fit_into(robot().items)}
    total = {}
    for wire in wires():
        long = cut_length(wire, places)
        key = wire.gauge, wire.carries
        total[key] = total.get(key, 0) + long
        print(f"{wire.name:34} {wire.gauge:14} {long:4} mm  {wire.start} -> {wire.end}")
    print()
    for (gauge, carries), long in total.items():
        print(f"{gauge:14} {carries:11} {long / 1000:.2f} m")


if __name__ == "__main__":
    main()
