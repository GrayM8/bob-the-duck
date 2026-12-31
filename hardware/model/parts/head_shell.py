"""The head: where its bought parts sit, and the printed parts and screws around them.

hardware/body/design/new_head.py draws the printed parts, and takes the places below from here.
"""

import json
import math
import sys
from functools import lru_cache, partial

import shapes
from core import Body, Part, Shape
from parts import printed
from parts.plastics import ASA, WEIGHT, cover

FRAME = printed.DESIGN.parent / "frame"
SOURCES = (printed.DESIGN / "new_head.py", printed.DESIGN / "frame_spec.py", FRAME / "bearing.py", FRAME / "outline.py", shapes.HERE / "design_rules.py", *printed.SOURCES)

# ---------------------------------------------------------------- where the bought parts sit
EYE = (107.8, 58, 208.5)  # middle of the left eye's glass, 2.2 mm behind its rim: what is on its back just clears the depth camera's base
SPIN = math.radians(50)  # the eyes' USB sockets point at the middle of the corner caps
DEPTH = (95.5, 0, 219.0)  # middle of the front of the depth camera's metal base; behind its lower edge are the tilt servo's plugs, which end at 88
LOOK_DOWN = 15  # degrees it is tilted down, to see the floor near the feet
CAMERA = (103.0, 14, 195.6)  # front of the camera's board, on the lens axis
LAMP = (96.0, -14, 195.6)  # front of the headlamp's star
REFLECTOR = 99.0  # back of the lamp's reflector. Its metal coat could short the LED's legs, so the carrier has 0.8 mm of plastic between them
COMPUTER = (34.8, -52, 204.0)  # middle of the Pi's board: its memory card comes out behind the right eye
EARS = (51.7, 56.8, 204.8)  # middle of the hearing board: its ribbon needs 6 mm above it, and the neck's wide wire tray needs the room beside it
ADAPTER = (-12, 70, 203)  # back of the antennas' adapter: it stands on the floor along the left wall, its sockets inward and its USB plug to the front
WAGOS = [(62, 29, 173), (62, -29, 173)]  # under the lever connectors for 5 V and ground, on the floor, their wires to the front. Between them the tilt servo's cable swings
HEAD_BOARD = (58, 76.4, 196)  # middle of the little board, on the side its parts are on: it stands along the left wall, its parts inward
PIN_PLUG = (61.3, -54.5, 179.55)  # middle of the open end of the plug on the computer's pins 1 to 14
PIN_GUARD = (32.07, -64.6, 178.28)  # middle of the front of the little board on the computer's pins 17 to 36
COMPUTER_USB = [(-10.7, -64.0, 202.9), (-10.7, -56.4, 202.9), (-10.7, -56.4, 185.0)]  # its sockets for the depth camera, the antennas and the hearing board
ANTENNA_PLUGS = (-27, 62.5, 192.4), (-27, 62.5, 204.65)  # the two servo sockets on that board: the left one's below, the right one's above
DEPTH_USB, ADAPTER_USB = (94.8, 6.55, 203.3), (5.4, 66.8, 214.2)  # the depth camera's own socket and the antennas' board's
REGULATOR = (-41.7, -52, 200)  # it stands across the head, its hot parts and its screws to the back, its wires to the front
RING = (43.8, 0, 234.2)  # middle of the microphone ring, on the side its parts are on
SPEAKER = (-71.0, 0, 214.6)  # middle of its front, which lies along the sloping roof; its ears end just above the antenna servos
ANTENNA = (-74.5, 194.6)  # the axis the antennas turn about: x, z
SERVO_FACE = 63.0  # top of the antenna servo's round shoulder, from the middle
BEARING_TOP = 214.6  # top of the bearing holder, where the back of the head rests on it
# What may stand in the room a part needs.
FINE_IN = {
    ("left_eye", "USB-C plug"): ("head_pad_left",),  # the corner cap is off when an eye gets new software
    ("right_eye", "USB-C plug"): ("head_pad_right",),
    ("speaker", "sound goes out"): ("head_cowl",),  # through the slots over its cone
    ("microphone_ring", "sound comes in"): ("head_hood",),  # through seven small holes over each microphone
    ("head_roll_servo", "plug a"): ("neck_blank_plug",),  # that is the plug
    ("computer", "low USB-A plugs"): ("usb_camera", "usb_antennas", "usb_ears"),  # and these are the USB plugs
    ("depth_camera", "angled USB-C plug, toward the left"): ("usb_camera_end",),
    ("antenna_adapter", "USB-C plug and cable"): ("usb_antennas_end",),
    ("antenna_adapter", "servo plug 1"): ("left_antenna_plug",),
    ("antenna_adapter", "servo plug 2"): ("right_antenna_plug",),
    ("antenna_adapter", "screwdriver on the terminal"): ("head_yaw_servo", "head_yoke", "ears_board"),  # it is wired on the bench, before the floor goes onto the head
}


# ---------------------------------------------------------------- what is drawn around them
OURS = "Our own design, so this is the exact shape."
FOAM = 0.2  # g/cm3, about, of soft foam that isn't printed


@lru_cache
def _drawing():
    """The parts of design/new_head.py. Drawing them takes half a minute."""
    sys.path.append(str(printed.DESIGN))
    import new_head

    return new_head, new_head.build()


def _bodies(name: str) -> list[Body]:
    drawing, parts = _drawing()
    if name == "heat_plate":
        return [Body(name, drawing.heat_plate(), "#aab0b5", "metal")]
    solid, color, finish, _ = parts[name]
    return [Body(name, solid, color, "plastic" if finish == "matte" else finish)]


@lru_cache
def about() -> dict:
    """How much plastic is in every printed part, in cm3, and every screw, brass insert and nut. Remembered, so only the first run draws them."""
    file, mark = shapes.CACHE / "head.json", shapes.sources(__name__).hex()
    saved = json.loads(file.read_text()) if file.exists() else {}
    if saved.get("mark") != mark:
        drawing, parts = _drawing()
        volumes = {name: round(solid.volume / 1000, 2) for name, (solid, *_) in parts.items() if not name.startswith("screw")}
        saved = {"mark": mark, "cm3": volumes, "screws": parts.screws, "inserts": parts.inserts, "nuts": parts.nuts}
        shapes.CACHE.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(saved))
    return saved


def drawn(file: str, name: str, purpose: str, layer: str = "shell", material: str = ASA, grams: float | None = None) -> Part:
    """A part from design/new_head.py, already in robot coordinates. file: its name there."""
    return Part(
        id=file,
        name=name,
        kind="printed" if material in WEIGHT else "bought",
        layer=layer,
        purpose=purpose,
        bodies=partial(_bodies, file),
        shape=Shape("maker file", tolerance=0.2, note=f"{OURS} Prints come out about 0.2 mm off."),
        grams=grams if grams is not None else cover(file) if (layer, material) == ("shell", ASA) else round(about()["cm3"][file] * WEIGHT.get(material, FOAM), 1),
        material=material,
    )
