"""Little circuits you solder yourself on a piece of board full of holes: the layout as data, and the shapes that both of
the head's boards share (head_board.py and pin_guard.py).

A hole is (column, row), 2.54 mm apart. Seen from the side the parts are on, column 1 is at the left and row 1 at the
bottom. Origin: the middle of that side; x to the right, y up, z out of the board.
"""

from dataclasses import dataclass

from build123d import Box, Circle, GridLocations, Plane, Pos, Rectangle, RegularPolygon, Vector, extrude

PITCH, THICK = 2.54, 1.6
CUT = 2.0  # cut wire ends reach this far out of the back
GREEN, BLACK, WHITE, STEEL, TAN = "#1f5a34", "#1b1c1f", "#e9e9e4", "#c9ccd0", "#a5866a"
Spot = tuple[int, int]


@dataclass(frozen=True)
class Piece:
    """One part on a board. legs: which hole each one goes into."""

    name: str
    buy: str
    legs: dict[str, Spot]
    why: str


@dataclass(frozen=True)
class HoleBoard:
    columns: int
    rows: int
    size: tuple[float, float]  # mm, along the columns and the rows
    first: tuple[float, float]  # x, y of hole (1, 1)
    pieces: tuple[Piece, ...]
    wires: dict[str, Spot]  # the wires that leave it: the hole of each
    joined: dict[str, list[tuple[Spot, ...]]]  # what is connected: straight pieces of bare wire, soldered to every hole of a part or wire on their way
    screws: tuple[tuple[float, float], ...] = ()  # x, y of the holes for them

    def spot(self, column: float, row: float) -> tuple[float, float]:
        """x, y of a hole."""
        return self.first[0] + (column - 1) * PITCH, self.first[1] + (row - 1) * PITCH

    def legs(self) -> dict[str, Spot]:
        return {f"{piece.name} {leg}": hole for piece in self.pieces for leg, hole in piece.legs.items()}

    def holes(self, name: str) -> set[Spot]:
        """Every hole of one connection."""
        return {hole for line in self.joined[name] for hole in passed(line)}

    def net(self, hole: Spot) -> str:
        """Which connection a hole is on."""
        return next(name for name in self.joined if hole in self.holes(name))

    # ------------------------------------------------------------ shapes
    def sheet(self):
        """The bare board."""
        middle = [sum(both) / 2 for both in zip(self.spot(1, 1), self.spot(self.columns, self.rows))]
        flat = Rectangle(*self.size) - Pos(*middle) * GridLocations(PITCH, PITCH, self.columns, self.rows) * RegularPolygon(0.5, 8)
        if self.screws:
            flat -= [Pos(*at) * Circle(1.1) for at in self.screws]
        return extrude(flat, -THICK)

    def lying(self, name: str, long: float, thick: float, up: float):
        """A part with a leg at each end, lying `up` mm above the board: its body and its legs."""
        holes = self._legs(name)
        a, b = (Vector(*self.spot(*hole), up) for hole in holes)
        middle, way = (a + b) / 2, (b - a).normalized() * long / 2
        return rod(tuple(middle - way), tuple(middle + way), thick), [rod(tuple(a), tuple(b), 0.6), *(self.leg(hole, up + 0.5) for hole in holes)]

    def standing(self, name: str, long: float, thick: float):
        """A part that stands on its first leg. The other one comes down beside it."""
        first, second = self._legs(name)
        top = 1.0 + long + 1.2
        over = rod((*self.spot(*first), top - 0.5), (*self.spot(*second), top - 0.5), 0.6)
        return rod((*self.spot(*first), 1.0), (*self.spot(*first), 1.0 + long), thick), [self.leg(first, top), self.leg(second, top), over]

    def leg(self, hole: Spot, top: float, d: float = 0.7):
        return rod((*self.spot(*hole), -THICK - CUT), (*self.spot(*hole), top), d)

    def bare_wires(self, z: float = -THICK - 0.4) -> list:
        """Drawn square, and a bit past each end, so that they join cleanly with the legs."""
        def straight(a, b):
            (x0, x1), (y0, y1) = (sorted(both) for both in zip(self.spot(*a), self.spot(*b)))
            return block(x0 - 0.45, x1 + 0.45, y0 - 0.45, y1 + 0.45, z - 0.4, z + 0.4)

        return [straight(a, b) for lines in self.joined.values() for line in lines for a, b in zip(line, line[1:])]

    def _legs(self, name: str) -> list[Spot]:
        return list(next(piece for piece in self.pieces if piece.name == name).legs.values())


def passed(line) -> list[Spot]:
    """Every hole that a line of straight pieces passes."""
    found = [line[0]]
    for (a, b), (c, d) in zip(line, line[1:]):
        count = max(abs(c - a), abs(d - b))
        found += [(a + (c - a) * k // count, b + (d - b) * k // count) for k in range(1, count + 1)]
    return found


def rod(a, b, d):
    a, b = Vector(*a), Vector(*b)
    return extrude(Plane(origin=a, z_dir=b - a) * Circle(d / 2), amount=(b - a).length)


def block(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def one(shapes):
    return shapes[0].fuse(*shapes[1:])
