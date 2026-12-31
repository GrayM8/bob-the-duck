"""The ways of the wires inside the body: from the power board to the legs, the neck, the tail, the battery and the servo
board.

    uv run board_cables.py                 finds all of them again and writes board_cables.json. Takes some minutes
    uv run board_cables.py jack_plus       only this one, round all others

Run it after a change to the power board, the covers, the frame or the ways in hip_cables.py and neck_cables.py. They are
found one after the other in the order below, the stiff ones first, and each goes round those before it (one_body.py).
wire_check.py then says whether they are clear of everything.
"""

from pathlib import Path

import numpy as np

import hip_cables
import neck_cables
import one_body
from hip_cables import read
from one_body import Room, Way, Z

FILE = Path(__file__).with_suffix(".json")
LOW, HIGH = (-152, -62, 4), (48, 62, 112)  # the room inside the body
MOVING = ("neck_lower", "neck_upper", "left_hip", "right_hip", "left_bracket", "right_bracket", "left_thigh", "right_thigh")
NECK = (-20, -24, 97), (20, 24, 112)  # between the neck's plates, where nothing else may run
# Where the covers reach in: two corners of a box on the left, and on which sides it is. No wire may run there
COVERS = (
    ((-147, 17, 63.5), (-109.5, 25.5, 76.5), (1, -1)),  # the tail's ribs, which push on the back cage when he lands on it,
    ((-131, 19, 57), (-109, 23, 110), (1, -1)),  # and hold on to the tail's roof here
    ((-147, 17, 57), (-109.5, 26.6, 63.5), (-1,)),  # the way of the tail's screw
    ((-147, 11, 54), (-139.5, 27, 80), (1, -1)),  # the pocket of the tail's catch, with its screws
    ((-18, 46.3, 78), (-10, 62, 97), (1, -1)),  # the middle cover's front hooks,
    ((-20.6, 47.6, 69), (-12, 50, 81), (1, -1)),  # their lower ends
    ((-54, 47.6, 69), (-45.5, 50, 81), (1, -1)),  # and those of its rear hooks
)


def _deck(wire: str) -> dict:
    """Where the head's wires are tied to the front deck."""
    return {"end": neck_cables.deck(wire), "into": (-1, 0, 0)}


def _to_the_fin(side: int) -> dict:
    """Where the knee's cable is tied to the fin on the back cage. side: 1 for the left, -1 for the right."""
    (at, way), flip = hip_cables.KNEE_TIE, np.array([1, side, 1])
    return {"end": tuple(at * flip), "into": tuple(-np.array(way) * flip / np.linalg.norm(way)), "sides": (None, tuple(hip_cables.SLOPE * flip))}


WAYS = {
    "left_knee_cable": Way("power_board.left knee", d=1.5, half=1.55, soft=6.3, **_to_the_fin(1)),  # only as far as its first tie. On from there: hip_cables.py
    "right_knee_cable": Way("power_board.right knee", d=1.5, half=1.55, soft=6.3, **_to_the_fin(-1)),
    "left_cable": Way("power_board.left hip", "left_hip_yaw_servo.a", 1.5, half=1.55, soft=6.3),
    "right_cable": Way("power_board.right hip", "right_hip_yaw_servo.b", 1.5, half=1.55, soft=6.3, by=((-62, -27, 99),)),  # not right over the socket for the servo board
    "board_plus": Way("battery_plug_male.plus", "power_board.battery plus", 2.3, by=((-115, 4, 62), (-118.3, 1, 74), (-117.5, 0.6, 78))),
    "board_minus": Way("battery_plug_male.minus", "power_board.battery minus", 2.3, by=((-115, -1, 62), (-118.3, -3.5, 74), (-117.5, -4.1, 78))),
    "battery_minus": Way("battery.minus", "battery_plug_female.minus", 1.7),
    "battery_plus": Way("battery.plus", "battery_plug_female.plus", 1.7),
    "regulator_minus": Way("power_board.head minus", d=1.7, half=0.85, soft=6.3, sides=(Z, Z), **_deck("regulator_minus")),
    "regulator_plus": Way("power_board.head plus", d=1.7, half=0.85, soft=6.3, by=((-117.8, -9, 85.5), (-116.5, -2, 87.5), (-108, -0.5, 89.5)), long=100, sides=(Z, Z), **_deck("regulator_plus")),
    "neck_ground": Way("power_board.neck ground", d=1.7, **_deck("neck_ground")),
    "neck_cable": Way("power_board.neck", "neck_pitch_servo.b", 1.5, half=1.55, soft=6.6),
    "adapter_data": Way("servo_adapter.servo 1", "power_board.servo data", 1.5, half=1.55, soft=7.2, long=150, by=((-14, -44, 88), (-57, -33, 98))),  # a bit longer than it has to be, for a wide bend into the board's low socket
    "adapter_talk": Way("servo_adapter.serial", "power_board.talk", 1.3, half=0.65, soft=5.6),
    "servo_link": Way("servo_adapter.serial", d=0.8, half=0.8, soft=5, by=((50, 14, 80), (38, 20, 82)), sides=(None, Z), **_deck("servo_link")),  # these two go on up the neck, on top of the regulator's wires
    "sensor_cable": Way("motion_sensor.qwiic b", d=0.8, half=1.2, soft=3.4, long=78, sides=(Z, Z), **_deck("sensor_cable")),  # up through the slot in the back cage, right behind its plug: there is no room for a wider bend
    "jack_minus": Way("charging_jack.minus", "power_board.ground", 1.7),
    "jack_plus": Way("charging_jack.plus", "power_board.charger plus", 1.7),
    "button_on": Way("button_board.on", "power_board.on", 1.4, by=((-125, -6, 60), (-118, -6, 66), (-114, 0, 74), (-117, 6, 79))),
    "button_feed": Way("power_board.feed", "button_board.feed", 1.4),
    "button_on_2": Way("button_board.on 2", "power_board.on 2", 1.4, by=((-121.5, 5.5, 63.5), (-119.7, 6.8, 71), (-118.6, 7.8, 79))),
    "button_light_wire": Way("power_board.light", "button_board.light", 1.4, soft=7),
    "button_ground": Way("button_board.ground", "power_board.ground", 1.4, by=((-118, 9, 67), (-113, 13, 72))),  # not round the outside of the tail's rib
}


# ---------------------------------------------------------------- finding them
def room() -> Room:
    """The space inside the body, with the loose loops of the legs' and the neck's cables in it."""
    found, hips, neck = Room("trunk", LOW, HIGH, MOVING), read(hip_cables.FILE), read(neck_cables.FILE)
    for side in (1, -1):
        for name in ("turn to tie", "turn to lean", "knee at the hip"):
            for shape in hips[name]["points"][:: 3 if "joints" in hips[name] else 1]:
                found.add([np.array(shape) * (1, side, 1)], 2.3)
    for name in ("neck servo to nod servo", "nod servo to deck"):
        for shape in neck[name]["points"]:
            found.add([np.array(shape)], 2.3)
    for shape in neck["bundle"]["points"][::2]:  # the head's wires, side by side, with a thinner layer on top
        found.add([np.array(shape) + [0, y, 0] for y in np.linspace(-6, 6, 13)], 1.8)
    found.fill(*NECK)
    for *corners, sides in COVERS:
        for side in sides:
            box = np.array(corners) * (1, side, 1)
            found.fill(box.min(0), box.max(0))
    return found


def way(wire: str) -> tuple:
    """A wire's way inside the body."""
    return one_body.way(FILE, wire)


if __name__ == "__main__":
    one_body.find_all(WAYS, FILE, room())
