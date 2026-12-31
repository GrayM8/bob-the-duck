"""The flat bundle of wires that goes up the neck into the head: where each wire lies in it, and its way along the parts.

It lies flat on the front deck, goes up the back of the nod link in one loose loop, turns to the left there and lies on
edge in the wire tray. In the tray it makes one flat turn that rolls along as the head turns, so nothing gets twisted or
pulled. Heights and distances come from ../body/frame/neck_links.py. The loose loops themselves are in neck_cables.py;
here is where they begin, and a first guess for the one in the tray.

Wires have two numbers in it. across: mm from its middle toward the robot's left. In the tray, what lay left lies low.
over: mm its thin wires lie on top of the thick ones, which is 0 for the thick ones themselves.
"""

import numpy as np

AXIS = np.array([1.0, 0.1])  # x, y the head turns about
THICK = 1.7  # mm, an ordinary 22 AWG silicone wire. There is room for a layer of them on the parts, and AIR above them
FINE = 1.4  # mm, the wire with thin strands that they are made of
AIR = 0.2
LIFT = THICK / 2 + AIR
DECK = (-46.0, 84.2)  # x of the tie on the front deck, and the deck's height
RAMP = ((-30.2, 158.5), (-25.5, 168.0), (-24.45, 171.0))  # x, z: the ramp on the nod link
TONGUE = 168.0  # the height where the wires are free again behind the tongue
POST = 25.2  # how far the channel's floor is from the axis
LEVEL = 183.3  # height of the bundle's middle in the tray, from behind the tongue to the ties. The topmost wire is just under the yoke's rail
CORNER = 15.3  # y: the wires turn from up to around to the right of here, each as wide as its height lets it
FLOOR, FLAT_BACK = 29.6, -37.4  # the tray: inner edge of its floor, and x of its flat part behind
LIP, WIDER = (44.0, 52.1), (29.0, 48.0)  # the inside of its lip, on the right and behind, and on the left, where the wires roll. It gets wider between these angles from straight back
TOUCH, KNOT = 0.15, 0.4  # mm of air to the lip, which is smooth, so the wires may touch it, and mm of thread between wire and lip at a tie
INNER = FLOOR + LIFT  # the inner strand's distance from the axis
ROLL = 76.0  # degrees from straight back to the left: where the turn stands when the head looks ahead. Its tip is 20 degrees farther


def around(far, angle):
    """x, y at this distance from the axis. 0 degrees is straight back, plus is to the robot's left."""
    a = np.radians(angle)
    return AXIS[0] - far * np.cos(a), AXIS[1] + far * np.sin(a)


def ramp(z: float, over: float) -> tuple[tuple, tuple]:
    """A wire's place on the ramp, x and z, and the way it goes there."""
    x, heights = np.array(RAMP).T
    slopes = np.diff(x) / np.diff(heights)
    slope = np.interp(z, (heights[:-1] + heights[1:]) / 2, slopes)
    lean = np.hypot(1, slope)
    return (np.interp(z, heights, x) - (LIFT + over) * lean, z), (slope / lean, 1 / lean)


def post(across: float, over: float) -> list[tuple]:
    """Up the ramp at the back of the nod link, past the tongue. The body, the place, and the way its thin side faces."""
    found = []
    for z in (163.0, 165.5, TONGUE):
        (x, z), (forward, up) = ramp(z, over)
        found.append(("neck_upper", _tidy((x, across, z)), _tidy((up, 0, -forward))))
    return found


def faces(points: np.ndarray) -> np.ndarray:
    """Which way the thin side of a cable faces that lies flat on the post: straight back on the ramp, and round the post above it."""
    out = (points - [*AXIS, 0]) * [1, 1, 0]
    ramp = np.clip((RAMP[-1][1] + 1.5 - points[:, 2]) / 3, 0, 1)[:, None]
    out = ramp * [-1, 0, 0] + (1 - ramp) * out / np.linalg.norm(out, axis=1)[:, None]
    return out / np.linalg.norm(out, axis=1)[:, None]


def _height(across: float) -> float:
    return LEVEL - across


def _outside(angle):
    """How far from the axis the middle of a wire is that lies against the lip there."""
    share = np.clip((angle - WIDER[0]) / (WIDER[1] - WIDER[0]), 0, 1)
    return LIP[0] + (LIP[1] - LIP[0]) * share**2 * (3 - 2 * share) - FINE / 2 - TOUCH


def lies(across: float):
    """How a wire lies in the tray, for lead_wire.rod(): how high at some places, how that rises along x and y, and how
    far beyond the lip they are."""

    def there(points: np.ndarray):
        out = points[:, :2] - AXIS
        far = np.linalg.norm(out, axis=1)
        most = _outside(np.degrees(np.arctan2(out[:, 1], -out[:, 0])))
        beyond = out * (np.maximum(far - most, 0) / far)[:, None]
        beyond[:, 0] += np.minimum(points[:, 0] - FLAT_BACK - LIFT, 0) * (far <= most)
        return _height(across), np.zeros((len(points), 2)), beyond

    return there


def _lip(angle: float, over: float) -> np.ndarray:
    """A wire along the inside of the lip, x and y. Behind, the lip is flat, and the wire takes the corners softly."""
    x, y = around(_outside(angle) - over, angle)
    soft = 1.5  # mm
    return np.array([soft * np.logaddexp(x / soft, (FLAT_BACK + LIFT + over) / soft), y])


def in_tray(across: float, over: float, end: float) -> np.ndarray:
    """A first guess for the rolling loop while the head looks ahead: from behind the tongue to where the wire is tied to
    the lip, `end` degrees from straight back."""
    y0, z0, line = CORNER, TONGUE, []
    for a in np.linspace(0, np.pi / 2, 15)[:-1]:  # from up to around
        y, z = y0 - (y0 - across) * np.cos(a), z0 + (y0 - across) * np.sin(a)
        line.append((AXIS[0] - np.sqrt((POST + LIFT + over) ** 2 - (y - AXIS[1]) ** 2), y, z))
    line[0] = (ramp(TONGUE, over)[0][0], across, TONGUE)
    first = np.degrees(np.arcsin((y0 - AXIS[1]) / (POST + LIFT)))
    reach = np.clip(np.linspace(0, ROLL - first, 30) / 30, 0, 1)
    near = (POST + LIFT) * (1 - reach) + INNER * reach + over
    line += [(*around(far, a), _height(across)) for a, far in zip(np.linspace(first, ROLL, 30), near)]
    outer = _outside(ROLL)
    center, half = (INNER + outer) / 2, (outer - INNER) / 2 - over
    m = np.radians(ROLL)
    outward, onward = np.array([-np.cos(m), np.sin(m)]), np.array([np.sin(m), np.cos(m)])
    for b in np.linspace(0, np.pi, 20)[1:-1]:  # the turn itself: half a circle, bulging on toward the front
        line.append((*(np.array(around(center, ROLL)) + half * (np.sin(b) * onward - np.cos(b) * outward)), _height(across)))
    line += [(*_lip(a, over), _height(across)) for a in np.linspace(ROLL, end, 80)]
    return np.array(line)


def tied(across: float, over: float, angle: float) -> list[tuple]:
    """A wire where it is tied to the lip."""
    ahead = [_lip(angle + d, over + KNOT) for d in (4, 0, -4)]
    inward = _tidy((np.cos(np.radians(angle)), -np.sin(np.radians(angle)), 0))
    return [("neck_yaw", _tidy((*at, _height(across))), inward) for at in ahead]


def _tidy(point) -> tuple[float, ...]:
    return tuple(round(float(value), 2) + 0.0 for value in point)
