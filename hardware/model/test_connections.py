"""No connection may be forgotten: each has its wires in the 3D model, or a reason why not."""

import connections
import wiring
from robot import robot

WIRES = {wire.id for wire in robot().wires}
NAMES = {  # electric parts, and what connections.py calls them
    "amoled_eye": "left eye", "battery": "battery", "button_board": "power button", "button_light": "power button", "button_switch": "power button", "depth_camera": "depth camera",
    "ears_board": "hearing board", "head_board": "head's little board", "headlamp": "headlamp", "reflector": "headlamp", "jack": "charging jack", "microphone_ring": "microphone ring", "motion_sensor": "motion sensor",
    "pin_guard": "guard on its pins", "pin_plug": "pins 2, 4, 6 and 14", "power_board": "power board", "raspberry_pi_5": "computer", "regulator": "5 v regulator", "servo_adapter": "servo board", "speaker": "speaker", "wago_5": "5 v split",
    "wide_camera": "color camera", "xt30_female": "battery's plug", "xt30_male": "battery's plug",
}  # fmt: skip


def test_every_connection_has_its_wires_in_the_model_or_says_why_not():
    for one in connections.ALL:
        assert bool(one.wires) != bool(one.open), f"{one.id}: give it wires or a reason, and only one of the two"
        assert set(one.wires) <= WIRES, f"{one.id}: not in the 3D model: {set(one.wires) - WIRES}"


def test_every_wire_in_the_model_belongs_to_one_connection():
    assert sorted(wire for one in connections.ALL for wire in one.wires) == sorted(WIRES)
    assert len(connections.BY_ID) == len(connections.ALL)


def test_every_electric_part_is_connected():
    """So a new board, motor or light can't come in without its cable."""
    words = " ".join(f"{one.start} {one.end}" for one in connections.ALL).lower()
    electric = {item.part.id for item in robot().items if item.part.layer == "electronics" and item.part.kind == "bought"}
    assert not electric - set(NAMES), "new in the robot: add its cable to connections.py, and what it is called there to NAMES"
    for part in electric:
        assert NAMES[part] in words, part


def test_colors_come_from_one_place():
    for wire in robot().wires:
        assert wire.color == connections.color(wire.id), wire.id
    assert len({color for color, _ in connections.COLORS.values()}) == len(connections.COLORS)


def test_the_cable_list_is_up_to_date():
    assert wiring.CABLES.read_text(encoding="utf8") == wiring.cable_list(), "run `uv run wiring.py` and commit cables.md"
