"""A small living room for the simulated robot to walk around in, made of simple shapes.

Sizes and places are in metres. The robot starts at 0, 0 and looks along x.
"""

import mujoco

from rooms import Home, Thing

BOX = mujoco.mjtGeom.mjGEOM_BOX
CYLINDER = mujoco.mjtGeom.mjGEOM_CYLINDER
BALL = mujoco.mjtGeom.mjGEOM_SPHERE
ELLIPSOID = mujoco.mjtGeom.mjGEOM_ELLIPSOID

WALL, TRIM, WOOD, DARK = "#d9d5cc", "#f3f1ec", "#a9794f", "#2b2d31"
GREEN, BLUE, RED, YELLOW, CLAY = "#4f6f5b", "#3f6486", "#a8453a", "#d9a441", "#b5654a"

# shape, color, middle (x, y, z), size: a box's length, width and height, a cylinder's
# diameter and height, a ball's diameter
THINGS = [
    # walls, with a skirting board
    (BOX, WALL, (3.05, 0, 1.2), (0.1, 5.2, 2.4)),
    (BOX, WALL, (-2.05, 0, 1.2), (0.1, 5.2, 2.4)),
    (BOX, WALL, (0.5, 2.55, 1.2), (5.0, 0.1, 2.4)),
    (BOX, WALL, (0.5, -2.55, 1.2), (5.0, 0.1, 2.4)),
    (BOX, TRIM, (2.99, 0, 0.05), (0.02, 5.0, 0.1)),
    (BOX, TRIM, (-1.99, 0, 0.05), (0.02, 5.0, 0.1)),
    (BOX, TRIM, (0.5, 2.49, 0.05), (5.0, 0.02, 0.1)),
    (BOX, TRIM, (0.5, -2.49, 0.05), (5.0, 0.02, 0.1)),
    # door and window
    (BOX, WOOD, (2.98, 1.7, 1.0), (0.04, 0.85, 2.0)),
    (BALL, DARK, (2.94, 1.38, 0.95), (0.06,)),
    (BOX, "#bcd3e2", (2.99, -0.3, 1.35), (0.03, 1.3, 1.0)),
    (BOX, TRIM, (2.98, -0.3, 1.35), (0.05, 0.05, 1.0)),
    # pictures
    (BOX, DARK, (-1.99, 0.5, 0.95), (0.03, 0.7, 0.5)),
    (BOX, YELLOW, (-1.98, 0.5, 0.95), (0.03, 0.6, 0.4)),
    (BOX, DARK, (-1.99, -0.6, 0.95), (0.03, 0.5, 0.7)),
    (BOX, BLUE, (-1.98, -0.6, 0.95), (0.03, 0.4, 0.6)),
    (BOX, DARK, (-0.5, -2.49, 0.95), (1.0, 0.03, 0.6)),
    (BOX, CLAY, (-0.5, -2.48, 0.95), (0.9, 0.03, 0.5)),
    # sofa
    (BOX, GREEN, (0.6, 2.05, 0.21), (1.8, 0.8, 0.3)),
    (BOX, GREEN, (0.6, 2.36, 0.5), (1.8, 0.18, 0.5)),
    (BOX, GREEN, (-0.38, 2.05, 0.3), (0.18, 0.8, 0.5)),
    (BOX, GREEN, (1.58, 2.05, 0.3), (0.18, 0.8, 0.5)),
    (BOX, YELLOW, (0.1, 2.2, 0.5), (0.4, 0.14, 0.34)),
    # low table
    (BOX, WOOD, (1.4, 0.75, 0.43), (0.6, 0.6, 0.04)),
    *((BOX, WOOD, (1.4 + x, 0.75 + y, 0.205), (0.04, 0.04, 0.41))
      for x in (-0.26, 0.26) for y in (-0.26, 0.26)),
    # bookshelf
    (BOX, DARK, (1.7, -2.46, 0.6), (1.2, 0.03, 1.2)),
    *((BOX, DARK, (x, -2.33, 0.6), (0.03, 0.3, 1.2)) for x in (1.1, 2.3)),
    *((BOX, DARK, (1.7, -2.33, z), (1.2, 0.3, 0.03)) for z in (0.05, 0.43, 0.81, 1.19)),
    *((BOX, color, (1.2 + 0.07 * i, -2.33, 0.19 + tall / 2), (0.05, 0.2, 0.25 + tall))
      for i, (color, tall) in enumerate(
          [(RED, 0.05), (BLUE, 0.02), (TRIM, 0.06), (GREEN, 0.0), (YELLOW, 0.04),
           (BLUE, 0.05), (CLAY, 0.0), (TRIM, 0.03), (RED, 0.02)])),
    *((BOX, color, (1.6 + 0.07 * i, -2.33, 0.57 + tall / 2), (0.05, 0.2, 0.25 + tall))
      for i, (color, tall) in enumerate(
          [(YELLOW, 0.0), (GREEN, 0.05), (CLAY, 0.02), (BLUE, 0.06), (TRIM, 0.0), (RED, 0.04)])),
    # plant
    (CYLINDER, CLAY, (2.6, -1.0, 0.14), (0.28, 0.28)),
    (ELLIPSOID, GREEN, (2.6, -1.0, 0.55), (0.45, 0.45, 0.6)),
    # moving box, and a book left on the floor that is just high enough to trip over
    (BOX, "#b98d5e", (0.5, -1.5, 0.15), (0.4, 0.3, 0.3)),
    (BOX, RED, (-1.2, -0.9, 0.015), (0.24, 0.17, 0.03)),
]
RUG = (BLUE, (0.9, -0.2, 0.001), (1.8, 1.2, 0.002))
TABLE = (WOOD, (-0.7, 0.9, 0.36), (1.4, 0.9, 0.72))  # to stand on, see main.py --table
TOY = (YELLOW, (1.9, -0.35, 0.07), 0.14, 0.05)  # a light ball: color, place, diameter, kg


def color(spec: mujoco.MjSpec, name: str) -> str:
    if not spec.material(name):
        rgb = [int(name[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        spec.add_material(name=name, rgba=[*rgb, 1], specular=0.1, shininess=0.1)
    return name


# What the depth camera takes these colors for
STUFF = {WALL: "wall paint", TRIM: "wall paint", WOOD: "light wood", DARK: "black plastic"}


def things(table: bool) -> list:
    return THINGS + [(BOX, *TABLE)] * table


def home(table: bool) -> Home:
    """The same room, the way the depth camera sees it."""
    seen = [
        Thing("thing", shape, STUFF.get(paint, "green fabric"), at,
              tuple(length / 2 for length in size) + (0,) * (3 - len(size)))
        for shape, paint, at, size in things(table)
    ]
    return Home(things=seen)


def furnish(spec: mujoco.MjSpec, table: bool = False):
    world = spec.worldbody
    for shape, paint, at, size in things(table):
        half = [length / 2 for length in size]
        world.add_geom(type=shape, pos=at, size=half + [0] * (3 - len(half)),
                       material=color(spec, paint), contype=1, conaffinity=0)
    paint, at, size = RUG
    world.add_geom(type=BOX, pos=at, size=[length / 2 for length in size],
                   material=color(spec, paint), contype=0, conaffinity=0)
    paint, at, across, weight = TOY
    ball = world.add_body(name="ball", pos=at)
    ball.add_freejoint()
    ball.add_geom(type=BALL, size=[across / 2, 0, 0], mass=weight, material=color(spec, paint),
                  contype=1, conaffinity=3, condim=6, friction=[0.8, 0.005, 0.002])
