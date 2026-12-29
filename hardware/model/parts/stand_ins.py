"""What holds a place until the real part is modeled: plain boxes, rough servos and the simple shapes
in the published Open Duck model. Every one of them says it is a placeholder or an estimate."""

from functools import partial

from core import Body, Part, Shape
from parts import printed
from parts.printed import OPEN_DUCK, SOURCES as DESIGN_FILES

SOURCES = DESIGN_FILES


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


def _servo():
    from build123d import Axis, Box, Pos, fillet

    case = Pos(12.5, 0, 0) * Box(45.23, 24.73, 32)
    case -= Pos(-10, 0, 0) * (Box(30, 30, 40) - Box(30, 30, 29))  # lower around the shaft
    return [Body("case", fillet(case.edges().filter_by(Axis.Z), 1), "#232427")]


# The shaft runs along z, driving side up. The origin is on the shaft, halfway between the mounting faces.
SERVO = Part(
    id="servo",
    name="Servo",
    kind="bought",
    layer="servo",
    purpose="Turns one joint. All 14 joints use the same kind.",
    bodies=_servo,
    shape=Shape("placeholder", "https://www.waveshare.com/st3215-servo.htm", 1, "A block as big as the case on the maker's drawing. No screw holes or sockets yet."),
    grams=55,
    maker="Feetech STS3215-C018",
)

_HORN = "The horn in the published Open Duck model. The maker's drawing for our servo says 4.5 mm tall, this one is 5.05."
DRIVE_HORN = Part(
    id="servo_horn",
    name="Servo horn",
    kind="bought",
    layer="servo",
    purpose="Metal disc on the servo's shaft. The next part bolts to it.",
    bodies=partial(printed._stock, "drive_palonier", "#a9acb1", "metal"),
    shape=Shape("estimated", OPEN_DUCK, 0.6, _HORN),
    grams=3,
    material="aluminum",
    maker="Comes with the Feetech STS3215-C018",
)
BACK_HORN = Part(
    id="servo_back_horn",
    name="Free-turning servo horn",
    kind="bought",
    layer="servo",
    purpose="Metal disc on the back of the servo. It turns freely and holds the next part from the other side.",
    bodies=partial(printed._stock, "passive_palonier", "#a9acb1", "metal"),
    shape=Shape("estimated", OPEN_DUCK, 0.1, "The horn in the published Open Duck model, within 0.1 mm of the maker's drawing."),
    grams=2,
    material="aluminum",
    maker="Comes with the Feetech STS3215-C018",
)
BEARING = Part(
    id="bearing",
    name="Ball bearing",
    kind="bought",
    layer="frame",
    purpose="Carries the load of a joint, so the servo's shaft doesn't have to.",
    bodies=partial(printed._stock, "roll_bearing", "#b9bcc1", "metal"),
    shape=Shape("estimated", OPEN_DUCK, 0.1, "A plain ring, 20 x 32 x 7 mm, from the published Open Duck model. The balls and shields are missing."),
    grams=18,
    material="steel",
    maker="6804ZZ",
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


def _drawn(name, color, finish):
    return [Body(name, printed._section("power")[name][0], color, finish)]


CHARGING_JACK = Part(
    id="charging_jack",
    name="Charging jack",
    kind="bought",
    layer="electronics",
    purpose="The round socket on the back where the charger plugs in.",
    bodies=partial(_drawn, "charging_jack", "#17181a", "metal"),
    shape=Shape("estimated", tolerance=0.5, note="Drawn from the maker's sizes while designing the cradle. Its solder tags are missing."),
    grams=5,
    maker="Same Sky PJ-005A",
)
POWER_SWITCH = Part(
    id="power_switch",
    name="Power switch",
    kind="bought",
    layer="electronics",
    purpose="Turns the whole robot on and off.",
    bodies=partial(_drawn, "switch_board", "#1f5a34", "board"),
    shape=Shape("estimated", tolerance=0.5, note="Drawn from the maker's sizes while designing the cradle. Only the board, the slider and the tallest parts."),
    grams=2.6,
    maker="Pololu 2815",
)


def _disc():
    from build123d import Cylinder, Rot

    return [Body("glass", Rot(0, 90, 0) * Cylinder(16.2, 1.3), "#08090b", "glass")]
