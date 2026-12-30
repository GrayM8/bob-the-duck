"""The bought parts of the power button: a small switch that stays in, a light, and the piece of board they are soldered to.

All three share one origin and one direction: the middle of the board's front, z out through the key, y up the slope.
hardware/body/frame/power_button.py draws what is printed round them.
"""

from build123d import Box, Circle, Cylinder, Plane, Pos, Sphere, Vector, extrude

from core import Body, Part, Port, Shape

GREEN, WHITE, MILK, STEEL = "#1f5a34", "#e9e9e4", "#fffdf4", "#c9ccd0"
KEY_UP, LED_UP = -2.6, 5.7  # from the board's middle: up the slope to the switch and to the LED
THICK = 1.6
DATA_SHEET = "https://configured-product-images.s3.amazonaws.com/Datasheets/TL2230.pdf"


def bar(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def rod(a, b, d=0.5):
    a, b = Vector(*a), Vector(*b)
    return extrude(Plane(origin=a, z_dir=b - a) * Circle(d / 2), amount=(b - a).length)


def _switch(down=1.0):
    """down: how far the plunger is in. 1.0 when on."""
    y = KEY_UP
    plunger = bar(-2, 2, y - 2, y + 2, 7, 9.5 - down) + bar(-1.5, 1.5, y - 1, y + 1, 7, 10.5 - down) + bar(-1.3, 1.3, y - 0.8, y + 0.8, 7, 11.5 - down) + bar(-1.5, 1.5, y - 1, y + 1, 11.5 - down, 12.5 - down)
    pins = [bar(x - 0.15, x + 0.15, y + dy - 0.25, y + dy + 0.25, -3.5, 0) for x in (-2.5, 2.5) for dy in (-2, 0, 2)]
    return [Body("case", bar(-3.5, 3.5, y - 3.5, y + 3.5, 0, 7), WHITE), Body("plunger", plunger, WHITE), Body("pins", pins[0].fuse(*pins[1:]), STEEL, "metal")]


def switch() -> Part:
    return Part(
        "button_switch", "Switch that stays in", "bought", "electronics", "Behind the key on the back. Its two halves tell the power board, each on its own, that the robot is on.", _switch,
        Shape("maker drawing", DATA_SHEET, 0.25, "From E-Switch's data sheet, drawn switched on: 1.0 mm in. It goes in 1.8 mm at most. The groove round the plunger is there too: the key snaps into it. The weight is a guess."),
        0.6, maker="E-Switch TL2230EEF140", price=0.85, link="https://www.digikey.com/en/products/detail/e-switch/TL2230EEF140/4029358",
    )  # fmt: skip


def _light():
    dome = Pos(0, LED_UP, 2.4) * Cylinder(1.5, 2.8) + Pos(0, LED_UP, 3.8) * Sphere(1.5)
    foot = Pos(0, LED_UP, 0.5) * Cylinder(1.9, 1.0)
    hole = LED_UP  # drill two holes for it: between those of the board
    legs = [rod((side * 1.27, hole, 0), (side * 1.27, hole, -3)) for side in (-1, 1)]
    return [Body("lens", dome + foot, MILK, "glow"), Body("legs", legs[0].fuse(*legs[1:]), STEEL, "metal")]


def light() -> Part:
    return Part(
        "button_light", "White 3 mm LED", "bought", "electronics", "Shines through the slit over the power button while the robot is on.", _light,
        Shape("maker drawing", "https://cdn-shop.adafruit.com/product-files/4202/C815-002__FD-3WW-1.pdf", 0.3, "The weight is a guess."),
        0.2, maker="Adafruit 4202, 25 LEDs in 5 colors", price=2.95, link="https://www.adafruit.com/product/4202",
    )  # fmt: skip


def _board():
    holes = [Pos(2.54 * i, KEY_UP + 2.54 * j, -THICK / 2) * Cylinder(0.5, 3) for i in range(-2, 3) for j in (-2, -1, 0, 1, 2, 4)] + [Pos(x, LED_UP, -THICK / 2) * Cylinder(0.45, 3) for x in (-1.27, 1.27)]
    return [Body("board", bar(-7, 7, -8.5, 8.5, -THICK, 0) - holes[0].fuse(*holes[1:]), GREEN, "board")]


def board() -> Part:
    """Five wires leave it backward, through the window in the cradle's seat."""
    ports = {"feed": (0, KEY_UP, ("FEED",)), "on": (2.54, KEY_UP - 2.54, ("ON",)), "on 2": (-2.54, KEY_UP - 2.54, ("ON2",)), "light": (2.54, KEY_UP + 5.08, ("LIGHT",)), "ground": (-2.54, KEY_UP + 5.08, ("GND",))}
    return Part(
        "button_board", "Button's little board", "bought", "electronics", "A piece of perforated board that holds the switch and the LED behind the key.", _board,
        Shape("measured", tolerance=0.3, note="Our own piece, cut from any perforated board with holes 2.54 mm apart, 14 x 17 mm. The switch's middle pins fit the holes and the outer ones bend by 0.5 mm. Drill two holes of 0.9 mm for the LED, 1.27 mm left and right of the middle."),
        0.7, maker="SparkFun PRT-08811, 2 x 2 inches", price=5.75, link="https://www.sparkfun.com/protoboard-square-2.html",
        ports=tuple(Port(name, (x, y, -THICK), (0, 0, -1), "solder hole 1.0 mm", pins) for name, (x, y, pins) in ports.items()),
    )  # fmt: skip


ALL = (switch, light, board)
