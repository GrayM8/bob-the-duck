"""The ways of the wires that lie still in the head.

    uv run head_cables.py                  finds all of them again and writes head_cables.json. Takes about an hour
    uv run head_cables.py lamp_cable       only this one, round all others

Run it after a change to the head or to neck_cables.py. See board_cables.py, which does the same for the body. The flat
cables of the color camera and the microphones aren't searched: they are laid by hand, see TAPES.
"""

from functools import cache
from pathlib import Path

import numpy as np

import hip_cables
import neck_cables
import one_body
from hip_cables import read
from one_body import Room, Way, Z, strands
from tape import FOLD, Laid, Turn, lay

FILE = Path(__file__).with_suffix(".json")
DOWN = (0, 0, -1)
LOW, HIGH = (-108, -95, 160), (112, 95, 250)  # the room inside the head, with its walls: what lies outside counts as free
MOVING = ("neck_yaw", "neck_upper", "neck_lower")
KEEP_FREE = {  # room for plugs, fingers and air that no wire may take
    "computer": ("low USB-A plugs", "air into the fan"),
    "ears_board": ("speaker plug and its wires",),
    "depth_camera": ("angled USB-C plug, toward the left",),
    "antenna_adapter": ("USB-C plug and cable",),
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


def on_top(x: float, z: float) -> tuple:
    """The same, for the two thin wires that lie in the grooves between those below, under the same tie."""
    return (x, 0, z), (0, 1, 0)


def behind(side: int, place: int) -> tuple:
    """In front of the bearing holder, where a tie through its hole holds the three USB cables above each other: the hearing
    board's, the camera's and the antennas'. side: 1 for the left hole, -1 for the right one."""
    thick, z = ((0.8, 208.1), (3.5, 211.3), (3.5, 214.9))[place]
    return (-39.8 + thick / 2, side * 18, z), (0, 1, 0), (1, 0, 0)


def wall(x: float, place: int) -> tuple:
    """On the low blocks along the left wall, x 10 and 52, where a tie holds the same three beside each other: the antennas',
    the camera's and the hearing board's. In between the last one crosses over the other two."""
    y, up = (((63.8, 1.85), (67.4, 1.85), (61.4, 1.3)), ((64.8, 1.85), (68.4, 1.85), (70.9, 1.3)))[x > 10][place]
    return (x, y, 177.1 + up), (1, 0, 0), (0, 1, 0)


WAYS = {
    # the lower two of the regulator's four wires bend later than usual, so that the upper two bend inside them. Not every
    # place here is a tie: some only lead the wires behind the computer, round its front edge and to its pins, or up into
    # the hearing board's plug
    "split_in_ground": Way("regulator.ground_out 2", "split_ground.2", 1.7, by=(bar(1, 1), *rail(0, 0), bridge(-1, 2, -1)), straight=4.9),
    "computer_ground": Way("regulator.ground_out 1", "computer.ground pins", 1.7, by=(bar(1, 0), *rail(0, 1), ((61, -46, 217), (1, 0.1, 0)), ((82, -51, 206), (0, -0.73, -0.68)), ((59, -81.2, 189.5), DOWN))),
    "split_in_5v": Way("regulator.out 2", "split_5v.1", 1.7, by=(bar(0, 1), *rail(1, 0), ((60, -48, 224), (0.85, 0.03, -0.52)), crossing(95.7, 1.7), bridge(1, 1, -1)), straight=4.9),
    "computer_5v": Way("regulator.out 1", "computer.5 V pins", 1.7, by=(bar(0, 0), *rail(1, 1), ((71, -47, 222), (0.93, 0, -0.37)), ((84.5, -56, 208.5), (0, -0.86, -0.5)), ((68, -81.2, 189.5), DOWN))),
    # USB: up behind the computer, over to the left in front of the bearing holder, down to the floor and along the left wall.
    # The antennas' goes on past its plug, turns up in front and comes back over the little board's fuse. The camera's is as
    # thick as the USB 3 cable it may need one day
    "usb_antennas_cable": Way("usb_antennas.cable", "usb_antennas_end.cable", 3.5, by=(behind(-1, 2), behind(1, 2), ((-18, 60, 180.6), (0.95, 0.25, -0.17)), wall(10, 0), wall(52, 0), ((79, 67.2, 196.7), Z), ((60, 66.8, 214.4), (-1, 0, 0)))),
    "usb_camera_cable": Way("usb_camera.cable", "usb_camera_end.cable", 3.5, soft=14.6, by=(behind(-1, 1), behind(1, 1), ((-18, 63.6, 180.6), (0.95, 0.25, -0.17)), wall(10, 1), wall(52, 1))),
    # The next two and the speaker's were found for wire of 1.15 mm. Today's is 1.4 thick, but soft silicone: it still fits there, even at 1.5, and
    # bends no tighter than 3.4 times its thickness
    "ears_5v": Way("split_5v.3", "ears_board.usb 5 V", 1.15, soft=4.75, by=(bridge(1, 3), ((85.2, 60.2, 172), (-0.9987, -0.0504, 0)))),
    "ears_ground": Way("split_ground.5", "ears_board.usb GND", 1.15, soft=4.65, by=(bridge(-1, 5), crossing(93.6, 1.15), ((78.3, 61.4, 171.9), (-0.9826, -0.1856, 0)))),
    "board_in_5v": Way("split_5v.2", "head_board.5 V in", 1.7, by=(bridge(1, 2), ((95.5, 34.2, 178.6), (-0.13, 0.97, 0.22)))),
    "board_in_ground": Way("split_ground.4", "head_board.ground in", 1.7, by=(bridge(-1, 4), crossing(97.7, 1.7), ((97.6, 14, 179.2), (0, 1, 0)), ((97, 21, 179.3), (-0.1, 0.995, 0)))),  # under the camera's ribbon
    "antennas_5v": Way("head_board.antennas 5 V", "antenna_adapter.power plus", 1.7),
    "antennas_ground": Way("head_board.antennas ground", "antenna_adapter.power minus", 1.7, long=60),
    "lamp_cable": Way("head_board.lamp", "headlamp.wires", 1.4, half=0.7, soft=5.65, by=(((78.2, 59.4, 189.41), (1, 0, 0)),)),
    "left_eye_cable": Way("head_board.left eye", "left_eye.wires", 0.8, half=0.8, soft=5),
    "right_eye_cable": Way("head_board.right eye", "right_eye.wires", 0.8, half=0.8, soft=5, by=(crossing(91.0, 0.8, -1),)),
    # the third USB cable lies beside those two
    "usb_ears_cable": Way("usb_ears.cable, thin side", "ears_board.usb", 0.8, half=0.8, soft=3.3, by=(behind(-1, 0), behind(1, 0), wall(10, 2), wall(52, 2), ((72.3, 66.2, 173.6), (0, -0.906, -0.423), (0, -0.423, 0.906)))),
    # the two that come up the neck
    "servo_link": Way(end="pin_guard.servo link", d=0.8, half=0.8, soft=5, **floor("servo_link")),
    "sensor_cable": Way(end="computer.sensor pins", d=0.8, half=1.2, soft=5, **floor("sensor_cable")),
    # signals. Each antenna servo's cable is long enough to plug it in while the back of the head stands beside the rest
    "fan_cable": Way("computer.fan", "computer.fan's own wires", 0.7, half=1.05, soft=3.2, long=41),
    "left_antenna_cable": Way("left_antenna_plug.cable", "left_antenna_servo.cable", 1.1, half=1.15, long=144),
    "right_antenna_cable": Way("right_antenna_plug.cable", "right_antenna_servo.cable", 1.1, half=1.15, long=204),
    "speaker_cable": Way("ears_board.speaker", "speaker.wire", 1.15, half=0.6, straight=8.1, by=(((52, 66.6, 181.5), (-1, 0, 0), Z), ((10, 65.6, 181.5), (-1, 0, 0), Z))),  # on top of the USB cables, under their two ties
    "eyes_data": Way("computer.eyes' pin", "head_board.eyes' data in", 0.8, soft=3.6, by=(on_top(92.4, 178.85),)),
    "lamp_switch": Way("computer.lamp's pin", "head_board.lamp switch in", 0.8, soft=3.8, by=(on_top(94.7, 179.2), ((94.9, 22, 179.4), (0, 1, 0)))),  # and on below the camera's ribbon
}


CAMERA, COMPUTER = (100.5, 14, 186.14), (28.6, -56.1, 223.6)  # the sockets for the color camera's flat cable
WIDE = 28  # mm at the camera's end are 16 mm wide, the rest is 11.5


@cache
def camera_ribbon() -> Laid:
    """300 mm long, and 8 of them are in the sockets. Under the depth camera's plug, up behind it, and folded once at 45 degrees
    to the right. At that height it runs level to the computer, on edge. The next shorter one is 200 mm and doesn't reach, so
    its spare length lies in loops in the free corner in front of the computer."""
    forward, back, left, right, up = (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)
    turns = [
        Turn(3.14, back, 2), Turn(10, up, 2),  # under the depth camera's plug, and up behind it
        Turn(None, right, FOLD),
        Turn(60.8, forward, 1.7), Turn(2.9, right, 1.7),  # to the front of the free corner
        Turn(18.4, back, 1.7), Turn(0, left, 1.7), Turn(15.7, back, 1.7), Turn(0, right, 1.7),  # the loops, each 3.4 mm behind the one before
        Turn(15.7, back, 1.7), Turn(0, left, 1.7), Turn(15.7, back, 1.7), Turn(0, right, 1.7),
        Turn(12.4, back, 3), Turn(None, left, 3),  # along the computer and into its socket
    ]  # fmt: skip
    return lay(CAMERA, DOWN, forward, turns, COMPUTER)


RING, EARS = (43.8, 33.8, 233.2), (51.7, 57.8, 228.4)  # the microphones' sockets. The second one is where the cable ends, inside


@cache
def microphone_ribbon() -> Laid:
    """50 mm long. The two sockets are 7.9 mm apart sideways, so it is folded twice like a Z, 11.5 and 19.4 mm from its end at the
    ring: 4 mm of it are in the socket. The ends are stiff over up to 5 mm and must not be folded. Its spare length hangs in a
    small U between the deck and the hearing board."""
    forward, left, up, down = (1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)
    turns = [Turn(7.5, forward, FOLD), Turn(None, left, FOLD), Turn(6.3, down, 1.8), Turn(2.4, left, 1.8), Turn(0, up, 1.8), Turn(2.4, left, 1.8), Turn(None, down, 1.8)]
    return lay(RING, left, up, turns, EARS)


TAPES = {"camera_ribbon": (camera_ribbon, 5.75), "microphone_ribbon": (microphone_ribbon, 6.25)}  # and mm from the middle to the edge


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
    for tape, half in TAPES.values():
        laid = tape()
        found.add(strands(laid.points, laid.thin, half), 0.2)
        if tape is camera_ribbon:
            wide = np.r_[0, np.linalg.norm(np.diff(laid.points, axis=0), axis=1).cumsum()] < WIDE
            found.add(strands(laid.points[wide], laid.thin[wide], 8), 0.2)
    return found


def way(wire: str) -> tuple:
    """A wire's way inside the head."""
    if wire in TAPES:  # without the 3 mm straight out of each socket, which every wire has by itself
        laid = TAPES[wire][0]()
        far = np.r_[0, np.linalg.norm(np.diff(laid.points, axis=0), axis=1).cumsum()]
        return tuple(("head", tuple(point.round(3).tolist()), tuple(thin.round(3).tolist())) for point, thin, at in zip(laid.points, laid.thin, far) if 3.1 < at < far[-1] - 3.1)
    return one_body.way(FILE, wire)


if __name__ == "__main__":
    one_body.find_all(WAYS, FILE, room())
