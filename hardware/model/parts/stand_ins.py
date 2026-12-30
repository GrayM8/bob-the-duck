"""What holds a place until the real part is modeled: plain boxes. Every one of them says it is a placeholder."""

from functools import partial

from core import Body, Part, Shape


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


def _wide_screw():
    from build123d import Cylinder, Pos

    return [Body("screw", Pos(0, 0, 1) * Cylinder(3.5, 2) + Pos(0, 0, -2.5) * Cylinder(1.3, 5), "#b9bcc0", "metal")]


WIDE_SCREW = Part(
    id="screw_3x5_wide",
    name="Wide-head screw 3 x 5",
    kind="screw",
    layer="screw",
    purpose="Keeps the free horn on the back of its servo.",
    bodies=_wide_screw,
    shape=Shape("estimated", note="Its maker only says 3 x 5, self-tapping, with a wide head. The head's size is a guess."),
    grams=0.4,
    material="steel",
    maker="Comes with the Feetech STS3215",
)
