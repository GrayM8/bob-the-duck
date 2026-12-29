"""What holds a place until the real part is modeled: plain boxes, and the simple shapes in the
published Open Duck model. Every one of them says it is a placeholder."""

from functools import partial

from core import Body, Part, Shape
from parts import printed
from parts.printed import OPEN_DUCK


def _box(size, color, finish, round_front):
    from build123d import Axis, Box, Cylinder, Rot, fillet

    if round_front:
        return [Body("box", Rot(0, 90, 0) * Cylinder(size[1] / 2, size[0]), color, finish)]
    box = Box(*size)
    return [Body("box", fillet(box.edges().filter_by(Axis.Z), min(size) * 0.12), color, finish)]


def box(id, name, purpose, size, grams, color="#3f7d5a", finish="plastic", layer="electronics", maker="", round_front=False, note="", kind="bought"):
    """A box as big as the room the design keeps for a part."""
    return Part(
        id=id,
        name=name,
        kind=kind,
        layer=layer,
        purpose=purpose,
        bodies=partial(_box, size, color, finish, round_front),
        shape=Shape("placeholder", note=note or "Only the room kept for it, not its real shape."),
        grams=grams,
        maker=maker,
    )


SERVO_ADAPTER = Part(
    id="servo_adapter",
    name="Servo adapter",
    kind="bought",
    layer="electronics",
    purpose="Lets the computer talk to the servos over USB, and passes them the battery's power.",
    bodies=partial(printed._stock, "board", "#1c3f7a", "board"),
    shape=Shape("placeholder", OPEN_DUCK, 8, "Only the bare board from the published Open Duck model. Its sockets stand up several mm and are missing."),
    grams=16,
    maker="Waveshare Bus Servo Adapter (A)",
)
MOTION_SENSOR = Part(
    id="motion_sensor",
    name="Motion sensor",
    kind="bought",
    layer="electronics",
    purpose="Feels which way is up and how fast the body turns, so the robot can balance.",
    bodies=partial(printed._stock, "bno055", "#1d5fa8", "board"),
    shape=Shape("placeholder", OPEN_DUCK, 3, "The simple shape in the published Open Duck model."),
    grams=3,
    maker="Adafruit 2472 (BNO055)",
)
ANTENNA_SERVO = Part(
    id="antenna_servo",
    name="Antenna servo",
    kind="bought",
    layer="servo",
    purpose="Moves one antenna.",
    bodies=partial(printed._stock, "sg90", "#2b5fb3", "plastic"),
    shape=Shape("placeholder", OPEN_DUCK, 2, "The simple shape in the published Open Duck model."),
    grams=9,
    maker="TowerPro SG92R",
)
