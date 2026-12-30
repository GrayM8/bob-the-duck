"""The two little boards you solder yourself: does each layout make the circuit it should, and can it be built like that?"""

from itertools import combinations

import pytest
from build123d import Cylinder, Pos

from parts import head_board, pin_guard
from parts.hole_board import THICK, passed

BOARDS = {"head_board": head_board.BOARD, "pin_guard": pin_guard.BOARD}
CIRCUITS = {  # every connection of each board, and all that must hang on it
    "head_board": {
        "5 V": {"5 V in", "F1 in", "D1 plain end", "D2 plain end", "R1 a"},
        "ground": {"ground in", "antennas ground", "left eye ground", "right eye ground", "C1 minus", "Q1 source", "R2 b"},
        "antennas 5 V": {"antennas 5 V", "F1 out", "C1 plus"},
        "lamp plus": {"R1 b", "J1 plus"},
        "lamp minus": {"J1 minus", "Q1 drain"},
        "lamp switch": {"lamp switch in", "Q1 gate", "R2 a"},
        "left eye 5 V": {"left eye 5 V", "D1 ringed end"},
        "right eye 5 V": {"right eye 5 V", "D2 ringed end"},
        "eyes' data": {"eyes' data in", "left eye data", "right eye data"},
    },
    "pin_guard": {  # both diodes with their ring at 3.3 V, and on the computer's side of the resistors
        "3.3 V": {"J1 pin 17", "D1 ringed end", "D2 ringed end", "R3 a"},
        "ground": {"J1 pin 34", "J1 pin 30", "ground from the neck", "R3 b"},
        "pin 32": {"J1 pin 32", "R1 b", "D1 plain end"},
        "pin 33": {"J1 pin 33", "R2 b", "D2 plain end"},
        "TX from the neck": {"TX from the neck", "R1 a"},
        "RX from the neck": {"RX from the neck", "R2 a"},
    },
}
EVERY = [(board, name) for board, circuit in CIRCUITS.items() for name in circuit]


@pytest.mark.parametrize("which,name", EVERY)
def test_everything_hangs_on_the_right_connection(which, name):
    board = BOARDS[which]
    assert {what for what, hole in {**board.legs(), **board.wires}.items() if hole in board.holes(name)} == CIRCUITS[which][name]


@pytest.mark.parametrize("which", BOARDS)
def test_the_circuit_is_complete(which):
    board, circuit = BOARDS[which], CIRCUITS[which]
    assert set(board.joined) == set(circuit)
    assert sorted(what for some in circuit.values() for what in some) == sorted({**board.legs(), **board.wires})


@pytest.mark.parametrize("which,name", EVERY)
def test_each_connection_is_in_one_piece(which, name):
    """Of bare wire, or joined by the computer: its pins 30 and 34 are both ground."""
    pieces = [set(passed(line)) for line in BOARDS[which].joined[name]]
    if (which, name) == ("pin_guard", "ground"):
        pieces.append({pin_guard.pin(30), pin_guard.pin(34)})
    whole = pieces.pop(0)
    while touching := [piece for piece in pieces if piece & whole]:
        whole |= touching[0]
        pieces.remove(touching[0])
    assert not pieces


@pytest.mark.parametrize("which", BOARDS)
def test_no_two_connections_touch(which):
    board = BOARDS[which]
    for a, b in combinations(board.joined, 2):
        assert not board.holes(a) & board.holes(b), (a, b)


@pytest.mark.parametrize("which", BOARDS)
def test_only_one_thing_in_each_hole(which):
    board = BOARDS[which]
    used = [*board.legs().values(), *board.wires.values()]
    assert len(used) == len(set(used))
    assert all(1 <= column <= board.columns and 1 <= row <= board.rows for column, row in used)


def test_no_connection_touches_a_pin_it_should_not():
    """The computer's pins come up through the guard, but only five of them may be connected. Where another connection needs a pin's hole, the socket's leg is cut off."""
    board = pin_guard.BOARD
    wanted = {pin_guard.pin(n) for n in (17, 30, 32, 33, 34)}
    joined = set().union(*(board.holes(name) for name in board.joined))
    assert joined & {pin_guard.pin(n) for n in range(17, 37) if n not in pin_guard.WITHOUT_LEG} == wanted
    assert {f"J1 pin {n}": pin_guard.pin(n) for n in (17, 30, 32, 33, 34)}.items() <= board.legs().items()


@pytest.mark.parametrize("which,make,skip,count", [
    ("head_board", head_board.head_board, ("board", "legs and bare wires"), 8), ("pin_guard", pin_guard.pin_guard, ("board", "legs and bare wires", "socket"), 5)])  # fmt: skip
def test_every_wire_can_be_soldered_and_no_two_parts_overlap(which, make, skip, count):
    """Nothing lies over a wire's hole, and there is air between the parts."""
    parts = [solid for body in make().bodies() if body.name not in skip for solid in body.solid.solids()]
    assert len(parts) == count
    for a, b in combinations(parts, 2):
        assert a.distance_to(b) > 0.3
    for name, hole in BOARDS[which].wires.items():
        thick = 0.8 if "eye" in name or "lamp" in name or "neck" in name else 1.7
        wire = Pos(*BOARDS[which].spot(*hole), 10) * Cylinder(thick / 2, 19)
        assert min(wire.distance_to(part) for part in parts) > 0, name


def test_the_guard_stands_on_the_header():
    """Its socket is where the pins are: 2 x 10 of them, from the board down."""
    socket = next(body for body in pin_guard.pin_guard().bodies() if body.name == "socket").solid.bounding_box()
    x, y = pin_guard.BOARD.spot(*pin_guard.pin(17))
    assert socket.max.X - 1.27 == pytest.approx(x) and socket.min.Z == pytest.approx(-THICK - pin_guard.SOCKET)
    assert (socket.min.Y + socket.max.Y) / 2 == pytest.approx(y - 1.27)
