"""The way of a flat cable whose bends can only be the real one's: straight bits, bends over a round edge, and square folds.

A flat cable is like a strip of paper. It never curves within its own plane, so the way finder in one_body.py, which lets a
line curve wherever it likes, asks too much of it. Here a way is a list of turns. The lengths left open are found, so that it
ends in its socket.
"""

from dataclasses import dataclass

import numpy as np

FOLD = 0.0  # as a radius: folded over flat at 45 degrees, so that it goes on square to the side
DRAWN = 2.2  # mm: a fold is drawn as a round corner this big, because the viewer can't draw a sharp one


@dataclass(frozen=True)
class Turn:
    after: float | None  # mm straight on before it, or None: found so that the end fits
    to: tuple  # which way it runs from there
    radius: float  # mm of the bend, at the middle of its thickness, or FOLD


@dataclass(frozen=True)
class Laid:
    points: np.ndarray  # about 1 mm apart
    thin: np.ndarray  # which way its thin side faces at each of them
    long: float  # mm from socket to socket
    turns: tuple  # how many mm along it each turn begins. For a fold: where the middles of both bits meet
    face: np.ndarray  # where the face that looked along `thin` at the start looks at the end


@dataclass
class _Bit:
    a: np.ndarray
    b: np.ndarray
    way: np.ndarray  # which way it runs at a
    up: np.ndarray  # where its face looks at a
    turn: Turn | None = None

    @property
    def long(self):
        return self.turn.radius * np.pi / 2 if self.turn else float((self.b - self.a) @ self.way)

    def drawn(self, early: float, late: float) -> tuple[np.ndarray, np.ndarray]:
        """Its points and where its face looks. early, late: mm that a fold's round corner takes off a straight bit's ends."""
        if not self.turn:
            a, b = self.a + early * self.way, self.b - late * self.way
            line = np.linspace(a, b, max(2, round(float((b - a) @ self.way)) + 1))
            return line, np.tile(self.up, (len(line), 1))
        to, r = np.array(self.turn.to, float), self.turn.radius or DRAWN
        start = self.a if self.turn.radius else self.a - DRAWN * self.way
        angle = np.linspace(0, np.pi / 2, max(5, int(r * np.pi / 2) + 1))[:, None]
        line = start + r * (np.sin(angle) * self.way + (1 - np.cos(angle)) * to)
        if not self.turn.radius:
            return line, np.tile(self.up, (len(line), 1))
        return line, (self.up @ to) * (np.cos(angle) * to - np.sin(angle) * self.way)


def _bits(start, out, thin, turns, last, lengths) -> tuple[list[_Bit], np.ndarray]:
    """Its straight bits and turns one after the other, and where its face looks at the end."""
    at, way, up, left, bits = *(np.array(v, float) for v in (start, out, thin)), iter(lengths), []
    for turn in (*turns, None):
        after = turn.after if turn else last
        after = next(left) if after is None else after
        bits.append(_Bit(at, at + after * way, way, up))
        at = at + after * way
        if not turn:
            return bits, up
        to = np.array(turn.to, float)
        assert abs(way @ to) < 1e-6, "only square turns"
        side = up @ to
        if turn.radius == FOLD:
            assert abs(side) < 1e-6, f"it can't be folded toward {turn.to} there: it has to be bent"
        else:
            assert abs(abs(side) - 1) < 1e-6, f"it can't be bent toward {turn.to} there: it would curve within its plane"
        end = at + turn.radius * (way + to)
        bits.append(_Bit(at, end, way, up, turn))
        at, way, up = end, to, -up if turn.radius == FOLD else -side * way


def lay(start, out, thin, turns, end, last=None) -> Laid:
    """From a socket at `start` to one at `end`. out, thin: which way it leaves the first one, and where one of its faces looks
    there. last: mm of the last straight bit, or None."""
    open_ = sum(turn.after is None for turn in turns) + (last is None)

    def tip(lengths):
        return _bits(start, out, thin, turns, last, lengths)[0][-1].b

    zero = tip(np.zeros(open_))
    each = np.stack([tip(row) - zero for row in np.eye(open_)], axis=1)
    lengths, _, found, _ = np.linalg.lstsq(each, np.array(end, float) - zero, rcond=None)
    assert found == open_, "too many lengths are left open"
    assert np.allclose(tip(lengths), end, atol=0.01), f"these turns can't end in the socket: {(tip(lengths) - np.array(end)).round(1)} mm off"
    assert min(lengths) >= 0, f"a straight bit would have to run backward: {lengths.round(1)}"
    bits, face = _bits(start, out, thin, turns, last, lengths)
    folded = [bit.turn is not None and bit.turn.radius == FOLD for bit in bits]
    points, faces, far, marks = [], [], 0.0, []
    for k, bit in enumerate(bits):
        if bit.turn:
            marks.append(round(far, 1))
        far += bit.long
        line, ups = bit.drawn(DRAWN if k and folded[k - 1] else 0, DRAWN if k + 1 < len(bits) and folded[k + 1] else 0)
        for point, up in zip(line, ups):
            if points and np.linalg.norm(point - points[-1]) < 0.2:
                continue  # where two bits meet
            points.append(point)
            faces.append(up if not faces or up @ faces[-1] > -0.5 else -up)  # the thin side is the same, whichever face looks there
    return Laid(np.array(points), np.array(faces), far, tuple(marks), face)
