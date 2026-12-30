"""The ways of the wires that lie still in the head.

    uv run head_cables.py                  finds all of them again and writes head_cables.json. Takes about an hour
    uv run head_cables.py lamp_cable       only this one, round all others

Run it after a change to the head or to neck_cables.py. See board_cables.py, which does the same for the body.
"""

from pathlib import Path

import numpy as np

import hip_cables
import neck_cables
import one_body
from hip_cables import read
from one_body import Room, Way, Z

FILE = Path(__file__).with_suffix(".json")
DOWN = (0, 0, -1)
LOW, HIGH = (-60, -95, 160), (112, 95, 250)  # the room inside the head
MOVING = ("neck_yaw", "neck_upper", "neck_lower")
KEEP_FREE = {  # room for plugs, fingers and air that no wire may take
    "computer": ("right-angle USB-A plugs", "camera cable, bending away", "air into the fan"),
    "ears_board": ("speaker plug and its wires", "ribbon, bending away"),
    "microphone_ring": ("ribbon, bending away",),
    "camera": ("ribbon, bending back",),
    "depth_camera": ("right-angle USB-C plug",),
    "antenna_adapter": ("servo plug 1", "servo plug 2", "USB-C plug and cable"),
    "split_5v": ("levers open",),
    "split_ground": ("levers open",),
}


def floor(wire: str) -> dict:
    """The tie on the pad on the head's floor, where a thin cable comes over from the neck."""
    x = neck_cables.LOOPS[f"window to floor, {wire}"].end[1][0]
    return {"start": (x, -61, neck_cables.PAD + 0.6), "out": (0, -1, 0), "sides": (Z, None)}


def bar(place: int, layer: int) -> tuple:
    """Up in front of the bar over the regulator, under one tie: 5 V and ground side by side, and two more in front of them."""
    return (-27.9 + 2.2 * layer, -42.9 - 2.3 * place, 210.5), Z


def rail(place: int, layer: int) -> list[tuple]:
    """Along the deck's right rail, where two ties hold the four wires from the regulator, two beside and two above each other.
    The second one lies at 45 degrees: from there they go over the rail's edge and down behind the computer."""
    z, aside = 228.2 + 2.2 * layer, 2.2 * place - 1.1
    return [((14, -30.6 + aside, z), (1, 0, 0)), ((41.5 + 0.7 * aside, -39.5 + 0.7 * aside, z), (0.7, -0.7, 0))]


def bridge(side: int, hole: int, way: int = 1) -> tuple:
    """On the small bridge in front of a lever connector, under one tie with the others. side: 1 for 5 V on the left, -1 for ground."""
    return (86.5, side * 29 + 5.2 * (hole - 3), 177.1), (way, 0, 0)


def crossing(x: float, thick: float, way: int = 1) -> tuple:
    """On the low block in the front middle of the floor. x: 90 to 98."""
    return (x, 0, 177.25 + thick / 2), (0, way, 0), Z


WAYS = {
    # the lower two of the regulator's four wires bend later than usual, so that the upper two bend inside them. Not every
    # place here is a tie: some only lead the wires behind the computer, round its front edge and to its pins, or up into
    # the hearing board's plug
    "split_in_ground": Way("regulator.ground_out 2", "split_ground.2", 1.7, by=(bar(1, 1), *rail(0, 0), bridge(-1, 2, -1)), straight=4.9),
    "computer_ground": Way("regulator.ground_out 1", "computer.ground pins", 1.7, by=(bar(1, 0), *rail(0, 1), ((61, -46, 217), (1, 0.1, 0)), ((82, -51, 206), (0, -0.73, -0.68)), ((59, -81.2, 189.5), DOWN))),
    "split_in_5v": Way("regulator.out 2", "split_5v.1", 1.7, by=(bar(0, 1), *rail(1, 0), ((60, -48, 224), (0.85, 0.03, -0.52)), crossing(95.7, 1.7), bridge(1, 1, -1)), straight=4.9),
    "computer_5v": Way("regulator.out 1", "computer.5 V pins", 1.7, by=(bar(0, 0), *rail(1, 1), ((71, -47, 222), (0.93, 0, -0.37)), ((84.5, -56, 208.5), (0, -0.86, -0.5)), ((68, -81.2, 189.5), DOWN))),
    "ears_5v": Way("split_5v.3", "ears_board.usb 5 V", 1.15, by=(bridge(1, 3), ((79.5, 54, 172.25), (-1, -0.1, 0)))),
    "ears_ground": Way("split_ground.5", "ears_board.usb GND", 1.15, by=(bridge(-1, 5), crossing(93.6, 1.15), ((72.1, 56.5, 172.25), (-0.9, -0.4, 0)))),
    "board_in_5v": Way("split_5v.2", "head_board.5 V in", 1.7, by=(bridge(1, 2),)),
    "board_in_ground": Way("split_ground.4", "head_board.ground in", 1.7, by=(bridge(-1, 4), crossing(97.7, 1.7))),
    "antennas_5v": Way("head_board.antennas 5 V", "antenna_adapter.power plus", 1.7),
    "antennas_ground": Way("head_board.antennas ground", "antenna_adapter.power minus", 1.7),
    "lamp_cable": Way("head_board.lamp", "headlamp.wires", 1.4, half=0.7),
    "left_eye_cable": Way("head_board.left eye", "left_eye.wires", 0.8, half=0.8, soft=5),
    "right_eye_cable": Way("head_board.right eye", "right_eye.wires", 0.8, half=0.8, soft=5, by=(crossing(91.0, 0.8, -1),)),
}
LATER = {  # these two come up the neck, and their way there isn't settled yet. Then they go into WAYS, one after the other
    "sensor_cable": Way(end="computer.sensor pins", d=0.8, half=1.2, soft=6, **floor("sensor_cable")),
    "servo_link": Way(end="pin_guard.servo link", d=0.8, half=0.8, soft=6, **floor("servo_link")),
}


def room() -> Room:
    """The space inside the head, with the loose loops at the tilt joint in it."""
    import shapes

    found = Room("head", LOW, HIGH, MOVING)
    for one in read(neck_cables.FILE).values():
        if one.get("joints") == ["head_roll"]:
            found.add_loop(one, 1.7)
    items = {item.id: item for item in hip_cables.whole().items}
    for id, names in KEEP_FREE.items():
        kept = {each.name: each for each in shapes.build(items[id].part).rooms}
        for name in names:
            corners = shapes.put(items[id], kept[name].corners)
            low, high = np.maximum(corners.min(0), LOW), np.minimum(corners.max(0), HIGH)
            rows = np.stack(np.meshgrid(*(np.arange(a, b + 0.5, 1.0) for a, b in zip(low[:2], high[:2])), indexing="ij"), -1).reshape(-1, 2)
            found.add([[(*row, low[2]), (*row, high[2])] for row in rows], 0)
    return found


def way(wire: str) -> tuple:
    """A wire's way inside the head."""
    return one_body.way(FILE, wire)


if __name__ == "__main__":
    one_body.find_all(WAYS, FILE, room())
