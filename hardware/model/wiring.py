"""The power wiring: where its loose parts sit, what joins what and why, and how long to cut each wire.

    uv run wiring.py          writes cables.md, the list of cables to cut and crimp

Battery -> plug -> power board -> servos, head, power button and charging jack. wiring.png shows all of it. The board
(hardware/power-board-v3/) holds the fuses, the main switch, the servos' switch with its timer and the charger's guard.
The bought servo board in front of it turns what the computer sends into servo data. connections.py lists every
connection of the robot, also those that are not in the model yet. Rules that shape it:
- Each leg has two cables from the board: one feeds the three hip servos, the other the knee and the ankle. A chain
  through all five would lift the ankle's ground up to 0.8 V while walking, and its answers could be misread. Feeding
  one chain from both ends would survive a broken cable, but needs one more cable that bends at the hip and the knee.
- All five servo sockets are the same, so a cable in the wrong one does no harm. Every data wire has a 330 ohm resistor
  on the board: if a ground wire comes loose, 12 V can reach the data line, and the resistor keeps that to 23 mA.
- The servo board's socket on the power board is another kind, so none of the servos' cables fits in there.
- Each servo socket has its own fast 4 A fuse, so a crushed cable switches off its own servos and nothing else.
- The adapter has two cables to the board: one with the servos' data, and one with what the computer sends. The board's
  timer listens to the second, and takes the servos' power away 0.3 to 0.65 s after the last message.
- The head has two wires each way. If one comes loose, its current doesn't look for another way through the thin cables.
- The power button only carries signals, so its five wires and the jack's two share one thin cable. It has two halves:
  one works the main switch, the other feeds the timer. Letting go of either is enough to stop the servos.
- In the head, the computer gets 5 V over wires of its own. All else shares a second pair, so a stuck antenna or a loud
  speaker can't pull the computer's voltage down. connections.py lists them. Why: ../power-board/review/head-5v.md.
- The antenna servos run on 5 V and have the same plug as the 12 V ones, which would kill them. So both sockets of their
  adapter are in use, and the free socket of the last neck servo gets a blank plug.
  It holds one contact, for a second ground wire from the board: with one alone, the neck's ground rises by up to 0.56 V.

The fuse and the battery are enough only because the software limits the servos' force: 60 percent while getting up,
80 percent always. If it ever doesn't, the main fuse opens within 5 s, before anything gets too hot.

Places are in robot coordinates at rest. Only ideas so far: nothing here has a mount yet.
The cables through the hips have a loose loop at every joint and are tied down between them: hip_cables.py. Up the neck
the wires lie side by side in one flat bundle, with a loose loop at the neck, one in a tray at the turn joint and one at
the tilt joint: neck_cables.py and bundle.py. Some of the tail's wires bend a little too sharply behind their plug.
"""

import re
from dataclasses import replace
from itertools import product
from math import ceil
from pathlib import Path

import numpy as np

import board_cables
import connections
import head_cables
import hip_cables
import joints
import neck_cables
from core import Item, Vec, Wire, turn_for, turned
from parts import motion, power
from parts.power_board import POWER_BOARD, THICK

CABLES = Path(__file__).with_name("cables.md")
MOST_CAPACITANCE = 2000  # uF on the servos' supply. More, and switching on could trip the battery's protection

PLUG_AT: Vec = (-132.7, 14.1, 42.8)  # where the two halves of the battery's plug meet: in the free room under the power button, away from the tail's back, which bends in when he falls on it
BOARD_AT: Vec = (-85.5, 0, 79.5 + THICK)  # the middle of its top face. The mount's beams meet its underside at 79.5


# ---------------------------------------------------------------- places
def items() -> list[Item]:
    """The parts the wires need, on top of the battery, jack, switch and regulator in robot.py."""
    plug = turn_for((0.6, -0.45, 0.66), (0, 1, 0))  # it leans the way to the power board, so no thick wire needs a tight turn
    return [
        # Behind the battery bar on the left, reached through the back once the tail is off. Pull the pair out on its wires, then unplug it
        Item("battery_plug_female", power.xt30_female(), "trunk", "body", PLUG_AT, plug, (-0.6, 0.45, -0.66), 7, may_touch=("battery_plug_male",), decided=False, rides="battery_plug_male"),
        Item("battery_plug_male", power.xt30_male(), "trunk", "body", PLUG_AT, plug, (-0.894, 0.447, 0), 7, may_touch=("battery_plug_female",), decided=False),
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
OWN = "The battery's own wire, about 80 mm and 22 AWG in our notes: measure it. Shorten it to 50 mm when you solder the plug on. Do one wire after the other, so that two bare ends can never touch: this battery has no switch."
LEAD = "Soldered to the board, with the robot's half of the plug on its end. Keep it this short: nothing before the fuse protects it."
CABLE = "A servo's own 15 cm cable, not cut."
THIN = "Make it from the 22 AWG wire with 168 thin strands (bending_wire.md) and two servo plugs."
SHORT = THIN + " A servo's own 15 cm cable is longer than the way, and the rest would hang about where parts move."
KNEE = "Feeds the knee and, through it, the ankle. " + THIN + " If it breaks or comes loose, both go limp and he falls, so tie it down close to both plugs."
LONGER = THIN + " A servo's own 15 cm cable is too short for the way."
MADE = {  # servo cables made to length, by the servo they lead to, and why
    "hip_roll_servo": THIN + " It bends at every step, and nobody says how thin the strands in a servo's own cable are.",
    "hip_pitch_servo": SHORT,
    "head_pitch_servo": SHORT,
    "head_roll_servo": SHORT,
    "head_yaw_servo": LONGER + " It goes down to the front deck and from there up again with the head's other wires. Straight up from the nod servo, it would get pinched when he nods.",
}
NECK = "Lies in the flat bundle up the neck. Both pairs share one locking plug at the board. The regulator sits beside the computer, so its 5 volts don't sag on a long wire."
TAIL = "On the tail's locking plug."
KEY = "On the tail's locking plug. It only carries a few thousandths of an ampere. Solder it to the little board behind the key. Fold its other bare end double before you press the plug's contact on, because the contact is made for thicker wire, and pull on it afterward."

SIGNAL = "The wire with 51 thin strands (bending_wire.md), side by side and flat all the way through the neck. Not twisted: that would be too thick for the tray. Tie them with thread every 2 cm, loosely, so that they can slide a little."


def wires() -> list[Wire]:
    def wire(id, name, start, end, carries="11.1 V", note="", gauge="22 AWG", long=None, way=None):
        return Wire(id, name, start, end, way or board_cables.way(id), {"18 AWG": power.WIRE_18, "22 AWG": 1.7, "26 AWG": 1.4}[gauge], color=connections.color(id), carries=carries, gauge=gauge, long=long, decided=False, note=note)

    def servo(id, name, socket, end, note, part=None, long=None, way=None):
        return Wire(id, name, f"power_board.{socket}", end, way or board_cables.way(id), flat=(4.6, 1.5), color=connections.color(id), carries="11.1 V, ground and servo data", gauge="22 AWG", part=part, long=long, decided=False, note=note)

    plus, minus = "11.1 V", "ground"
    return [
        wire("battery_plus", "Battery to its plug, plus", "battery.plus", "battery_plug_female.plus", plus, OWN, long=80),
        wire("battery_minus", "Battery to its plug, minus", "battery.minus", "battery_plug_female.minus", minus, OWN, long=80),
        wire("board_plus", "Plug to power board, plus", "battery_plug_male.plus", "power_board.battery plus", plus, LEAD, "18 AWG"),
        wire("board_minus", "Plug to power board, minus", "battery_plug_male.minus", "power_board.battery minus", minus, LEAD, "18 AWG"),
        # The tail's cable, with one plug: seven wires on six pins, because the two ground wires share one
        wire("jack_plus", "Charging jack, plus", "charging_jack.plus", "power_board.charger plus", plus, TAIL + " Charging works while he is switched off."),
        wire("jack_minus", "Charging jack, minus", "charging_jack.minus", "power_board.ground", minus, TAIL + " Solder the button's ground wire onto it a little before the plug: two wires are too thick for one contact."),
        wire("button_feed", "Power button, supply", "power_board.feed", "button_board.feed", "signal", KEY, "26 AWG"),
        wire("button_on", "Power button, main switch", "button_board.on", "power_board.on", "signal", KEY, "26 AWG"),
        wire("button_on_2", "Power button, timer", "button_board.on 2", "power_board.on 2", "signal", KEY, "26 AWG"),
        wire("button_light_wire", "Power button, light", "power_board.light", "button_board.light", "signal", KEY, "26 AWG"),
        wire("button_ground", "Power button, ground", "button_board.ground", "power_board.ground", minus, "It only carries a few thousandths of an ampere. Solder one end to the little board behind the key, the other onto the charging jack's ground wire, a little before the tail's plug.", "26 AWG"),
        # Servo cables
        servo("left_cable", "Cable to the left leg", "left hip", "left_hip_yaw_servo.a", SHORT),
        servo("right_cable", "Cable to the right leg", "right hip", "right_hip_yaw_servo.b", SHORT),
        servo("neck_cable", "Cable to the neck", "neck", "neck_pitch_servo.b", CABLE, motion.SERVO_CABLE, 150),
        servo("left_knee_cable", "Cable to the left knee", "left knee", "left_knee_servo.b", KNEE, way=(*board_cables.way("left_knee_cable"), *hip_cables.to_the_knee("left"))),
        servo("right_knee_cable", "Cable to the right knee", "right knee", "right_knee_servo.a", KNEE, way=(*board_cables.way("right_knee_cable"), *hip_cables.to_the_knee("right"))),
        # The head's cable: four wires, one plug
        *[Wire(f"regulator_{sign}", f"Regulator, {sign} (two wires)", f"power_board.head {sign}", f"regulator.{port}", (*board_cables.way(f"regulator_{sign}"), *neck_cables.way(f"regulator_{sign}")), flat=(3.4, 1.7), color=connections.color(f"regulator_{sign}"), carries=carries, gauge="2 x 22 AWG", decided=False, note=NECK)
          for sign, port, carries in (("plus", "in", plus), ("minus", "ground_in", minus))],
        # A second ground wire for the neck: with one alone its ground rises by up to 0.56 V
        wire("neck_ground", "Neck, second ground wire", "power_board.neck ground", "neck_blank_plug.ground", minus, "Soldered to the board. At the other end one contact in the blank plug, held by a drop of hot glue.",
             way=(*board_cables.way("neck_ground"), *neck_cables.way("neck_ground"))),
        # The two thin cables up the neck
        Wire("servo_link", "Servo board to the computer", "servo_adapter.serial", "pin_guard.servo link", (*board_cables.way("servo_link"), *neck_cables.way("servo_link"), *head_cables.way("servo_link")), flat=(2.4, 0.8), color=connections.color("servo_link"),
             carries="what the computer sends, ground and what the servos answer", gauge="29 AWG", decided=False, note=SIGNAL + " In the turn tray they are tied to the regulator's plus wires. If one breaks, the servos lose their power within 0.7 s and he falls."),
        Wire("sensor_cable", "Motion sensor to the computer", "motion_sensor.qwiic b", "computer.sensor pins", (*board_cables.way("sensor_cable"), *neck_cables.way("sensor_cable"), *head_cables.way("sensor_cable")), flat=(3.2, 0.8), color=connections.color("sensor_cable"),
             carries="clock, 3.3 V, data and ground", gauge="29 AWG", decided=False, note=SIGNAL + " In this order, so that the two signals don't touch, and with ground beside the 11.1 V wires. In the turn tray they are tied to the regulator's ground wires. The first plug is cut off a ready-made cable, PRT-17258."),
        # The servo adapter's two cables
        Wire("adapter_data", "Servo board, data", "servo_adapter.servo 1", "power_board.servo data", board_cables.way("adapter_data"), flat=(4.6, 1.5), color=connections.color("adapter_data"), carries="11.1 V, ground and servo data", gauge="22 AWG",
             decided=False, note="Plug with four wires for the power board (Adafruit 3955), the fourth cut short, and a servo plug crimped onto the other end. Its 11.1 V only feeds the servo board: at most 0.1 A, and only while the servos have power."),
        Wire("adapter_talk", "Servo board, what the computer sends", "servo_adapter.serial", "power_board.talk", board_cables.way("adapter_talk"), flat=(2.6, 1.3), color=connections.color("adapter_talk"), carries="signal and ground", gauge="26 AWG",
             decided=False, note="Plug with two wires for the board (Adafruit 261), lengthened. Join its two wires into the sending wire and the ground of servo_link, close to the servo board's plug."),
    ]  # fmt: skip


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


def many(wire: Wire) -> int:
    """How many single wires a cable has."""
    return (2 if wire.gauge.startswith("2 x ") else 1) * len(re.split(", | and ", wire.carries))


FINE_THICK = 1.4  # mm, with its cover: bending_wire.md
FINE = ("neck_ground", "regulator_plus", "regulator_minus")  # what goes through the neck beside the servo cables


def made_here(wire: Wire) -> bool:
    """A servo cable we make ourselves. The servo board's own one comes ready-made on one end."""
    return "servo data" in wire.carries and not wire.part and "its own" not in wire.gauge and "adapter" not in wire.start + wire.end


def kind(wire: Wire) -> str:
    """What to cut it from. "22 AWG fine" is the wire with 168 thin strands: for everything that bends as he moves, and
    for every servo cable we make, so that nobody has to think about which. bending_wire.md says which wire that is."""
    return wire.gauge.removeprefix("2 x ") + (" fine" if wire.id in FINE or made_here(wire) else "")


def real_size(wire: Wire) -> Wire:
    """The same cable as thick as it gets from the fine wire, which is thinner than the servos' own cable: its wires side by side."""
    if not kind(wire).endswith("fine"):
        return wire
    return replace(wire, d=FINE_THICK) if many(wire) == 1 else replace(wire, flat=(round(many(wire) * FINE_THICK, 2), FINE_THICK))


def cable_list() -> str:
    """The page to cut and crimp from, cables.md."""
    from robot import robot

    whole = robot()
    places = {item.id: item for item in fit_into(whole.items)}
    known, total = {wire.id: wire for wire in whole.wires}, {}

    def plug(end: str) -> str:
        item, _, port = end.partition(".")
        return next(one.plug for one in places[item].part.ports if one.name == port)

    lines = ["# Every cable of Bob", "", "Written by `uv run wiring.py` from the 3D model, so don't change it by hand. Nothing here is built yet: cut a wire only after laying a string along its real way.", "",
             f"Color of the real wires: {connections.UNDECIDED}. The lengths have room for the bends and 12 mm to strip at each end.", "",
             "**22 AWG fine** is the wire with 168 thin strands, for everything that bends as he moves: [which one and why](bending_wire.md). By our calculation ordinary wire of the same thickness breaks there several times sooner. **29 AWG** is a thin one with 51 strands, for the signals up the neck. All the others can be ordinary silicone wire.", "",
             "**Every cable gets the multimeter before it goes in:** each wire beeps from one end to the other, and no two of them beep together. A servo cable with plus on the data wire kills servos.", "",
             "## To cut and crimp", "", "| Cable | From | To | Wires | Cut to | First end | Second end |", "|---|---|---|---|---|---|---|"]  # fmt: skip
    notes = []
    for one in connections.ALL:
        for wire in (known[id] for id in one.wires):
            gauge = kind(wire)
            long = wire.long if wire.long else cut_length(wire, places)
            if not wire.long:
                total[gauge] = total.get(gauge, 0) + many(wire) * long
            size = "not cut, 150 mm" if wire.part else f"its own, about {long:.0f} mm" if wire.long else f"{long} mm"
            lines.append(f"| {wire.name} | {places[wire.start.partition('.')[0]].part.name} | {places[wire.end.partition('.')[0]].part.name} | {many(wire)} x {gauge} | {size} | {plug(wire.start)} | {plug(wire.end)} |")
            notes.append(f"- **{wire.name}:** carries {wire.carries}. {wire.note}")
    lines += ["", "Wire in all, without anything spare: " + ", ".join(f"{long / 1000:.1f} m of {gauge}" for gauge, long in sorted(total.items())) + ".", "", "## What to watch for", "", *notes, "",
              "## Not in the 3D model yet", "", "| From | To | Wire | Length | Why |", "|---|---|---|---|---|"]  # fmt: skip
    lines += [f"| {one.start} | {one.end} | {one.gauge} | {f'about {one.long} mm' if one.long else 'to measure'} | {one.open} |" for one in connections.ALL if one.open]
    return "\n".join(lines) + "\n"


def main():
    CABLES.write_text(cable_list(), encoding="utf8", newline="\n")
    print(CABLES)


if __name__ == "__main__":
    main()
