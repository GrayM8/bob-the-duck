"""The ways of the wires that lie still in the head. So far only the last bit of the two thin cables that come up the
neck: from the tie on the head's floor to the computer's pins.

    uv run head_cables.py                  finds all of them again and writes head_cables.json
    uv run head_cables.py servo_link       only this one, round all others

Run it after a change to the head or to neck_cables.py. See board_cables.py, which does the same for the body.
"""

from pathlib import Path

import neck_cables
import one_body
from hip_cables import read
from one_body import Room, Way, Z

FILE = Path(__file__).with_suffix(".json")
LOW, HIGH = (-60, -95, 160), (112, 95, 250)  # the room inside the head
MOVING = ("neck_yaw", "neck_upper", "neck_lower")


def _floor(wire: str) -> dict:
    """The tie on the pad on the head's floor, where a cable comes over from the neck."""
    x = neck_cables.LOOPS[f"window to floor, {wire}"].end[1][0]
    return {"start": (x, -61, neck_cables.PAD + 0.6), "out": (0, -1, 0), "sides": (Z, None)}


WAYS = {
    "sensor_cable": Way(end="computer.sensor pins", d=0.8, half=1.2, soft=6, **_floor("sensor_cable")),
    "servo_link": Way(end="computer.servo pins", d=0.8, half=0.8, soft=6, **_floor("servo_link")),
}


def room() -> Room:
    """The space inside the head, with the loose loops at the tilt joint in it."""
    found = Room("head", LOW, HIGH, MOVING)
    for name, one in read(neck_cables.FILE).items():
        if one.get("joints") == ["head_roll"]:
            found.add_loop(one, 1.7)
    return found


def way(wire: str) -> tuple:
    """A wire's way inside the head."""
    return one_body.way(FILE, wire)


if __name__ == "__main__":
    one_body.find_all(WAYS, FILE, room())
