"""The way of the ankle's wires down the lower leg, and how their loop at the knee moves. In millimeters, right leg.

Two servo cables of three thin wires each go to the ankle: one from the knee servo, and one straight from the power
board that feeds the leg from its far end. Both ends of the loop are held: on the thigh by the plugs in the knee servo, on the shin by a
cable tie in the channel of the outer shin plate. Between them lie LOOP mm that nothing holds, in the 7 mm of room
between that plate and the thigh cover. The loop goes round the back of the knee, the one from the knee servo on top;
in the channel they lie side by side. At the ankle nothing moves: servo, plugs and wires all sit on the shin, and the
foot's cap turns round them.

u is forward and w up from the knee's axis, h is the distance from the robot's middle plane.
"""

from functools import lru_cache

import numpy as np

LOOP = 46.0  # from the middle of the plug to the start of the channel
START, END = (4.95, 13.3), (0.0, -16.5)  # u, w: the knee servo's front socket, and the channel's mouth on the shin
REACH = 19.5  # farthest the middle of the bundle may get from the axis: the thigh cover's inside is at 22.4
WIRE = 1.7  # thick: 22 AWG with silicone round it
LANES = {"servo cable": (-2.6, 0.85), "second cable": (2.5, -0.85)}  # sideways in the channel, and higher or lower in the loop
LEVEL, CHANNEL, PLUG = 119.1, 114.65, 111.4  # h of the loop, of the wires in the channel, and of a plug's end
OVER = PLUG + 4 * WIRE  # h where they turn down into the ankle's plugs, under the ankle cap: no sharper than a wire should bend
ANKLE_PLUGS = 4.95, -65.35  # u to each side, w
DIVE = 31.0, 55.5  # mm from the plug: between these the loop sinks from LEVEL to CHANNEL, so it is low before it passes under the thigh cover's edge
PIECES = 30


def _bent(knee: float, guess: np.ndarray) -> np.ndarray:
    """The headings of a springy strand's pieces: the least bent way between its two held ends."""
    from scipy.optimize import minimize

    piece, a = LOOP / PIECES, np.radians(knee)
    end = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) @ END  # a bent knee swings the shin forward
    first, last = np.pi, 1.5 * np.pi + a  # backward out of the plug, down the shin into the channel
    steps = lambda way: np.diff(np.concatenate([[first], way, [last]]))
    weight = np.ones(PIECES + 1)
    weight[[0, -1]] = 2  # half a piece from each end

    def slope(way):
        pull = 2 * weight * steps(way)
        return pull[:-1] - pull[1:]

    rules = [
        {"type": "eq", "fun": lambda way: _points(way)[-1] - end},
        {"type": "ineq", "fun": lambda way: (REACH**2 - (_points(way)[1:-1] ** 2).sum(1)) / 10},
    ]
    return minimize(lambda way: (weight * steps(way) ** 2).sum(), guess, jac=slope, method="SLSQP", constraints=rules, options={"maxiter": 500, "ftol": 1e-9}).x


def _points(way: np.ndarray) -> np.ndarray:
    piece = LOOP / PIECES
    return np.array(START) + np.vstack([[0, 0], np.cumsum(np.c_[np.cos(way), np.sin(way)], 0) * piece])


@lru_cache
def _loops() -> dict[int, np.ndarray]:
    """The loop every 6 degrees, each found from the one before."""
    middle = _bent(18, np.linspace(np.pi, 1.5 * np.pi + 0.3, PIECES))
    found = {18: middle}
    for step, last in ((6, 90), (-6, -42)):
        way = middle
        for knee in range(18 + step, last + step, step):
            found[knee] = way = _bent(knee, way)
    return dict(sorted(found.items()))


def loop(knee: float) -> np.ndarray:
    """(u, w) points of the bundle's middle as the thigh sees it, for a knee angle in degrees."""
    known = _loops()
    ways = np.array(list(known.values()))
    return _points(np.array([np.interp(knee, list(known), column) for column in ways.T]))


def tightest(points: np.ndarray) -> float:
    """The smallest bending radius along evenly spaced points."""
    ways = np.diff(points, axis=0)
    long = np.linalg.norm(ways, axis=1)
    turn = np.arccos(np.clip((ways[:-1] * ways[1:]).sum(1) / long[:-1] / long[1:], -1, 1))
    return float((long[:-1] / np.maximum(turn, 1e-9)).min())


def _smooth(a, b, share):
    return a + (b - a) * (1 - np.cos(np.pi * np.clip(share, 0, 1))) / 2


def way(knee: float = 0.0) -> list[tuple[str, np.ndarray]]:
    """The whole way in space, from plug to plug: which section each point rides on, and (u, w, h) with the shin at rest."""
    flat, a = loop(knee), np.radians(-knee)
    back = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    along = np.linspace(0, LOOP, PIECES + 1)
    turn = LEVEL - PLUG  # out of the plug and over, a quarter circle
    height = np.where(along < turn, PLUG + np.sqrt(np.maximum(turn**2 - (turn - np.minimum(along, turn)) ** 2, 0)), LEVEL) - (LEVEL - CHANNEL) * _smooth(0, 1, (along - DIVE[0]) / (DIVE[1] - DIVE[0]))
    points = [("thigh", np.array([*flat[k], height[k]])) if along[k] < LOOP / 2 else ("shin", np.array([*(back @ flat[k]), height[k]])) for k in range(PIECES + 1)]
    for w in np.linspace(END[1] - 1.5, -31, 8):
        points.append(("shin", np.array([0, w, _smooth(LEVEL, CHANNEL, (LOOP + END[1] - w - DIVE[0]) / (DIVE[1] - DIVE[0]))])))
    for w in np.linspace(-34, ANKLE_PLUGS[1] + OVER - PLUG, 10):
        points.append(("shin", np.array([0, w, _smooth(CHANNEL, OVER, (-45.3 - w) / 12.5)])))
    for a in np.linspace(0, np.pi / 2, 6)[1:]:
        points.append(("shin", np.array([0, ANKLE_PLUGS[1] + (OVER - PLUG) * (1 - np.sin(a)), PLUG + (OVER - PLUG) * np.cos(a)])))
    return points


def cable(name: str) -> list[tuple[str, np.ndarray]]:
    """The way of one of the two cables, with the knee straight."""
    sideways, higher = LANES[name]
    whole = way()
    points = np.array([point for _, point in whole])
    apart = _smooth(0, 1, (END[1] - points[:, 1]) / 13) * (np.arange(len(points)) >= PIECES)  # 0 in the loop, 1 in the channel
    points[:, 0] += apart * sideways + (np.sign(sideways) * ANKLE_PLUGS[0] - sideways) * _smooth(0, 1, (-48 - points[:, 1]) / 14)
    points[:, 2] += (1 - apart) * higher
    return [(on, point) for (on, _), point in zip(whole, points)]


def main():
    for knee in (-42, 0, 57, 90):
        flat = loop(knee)
        print(f"knee {knee:4}: bends to {tightest(flat):.1f} mm at the tightest, {np.hypot(*flat.T).max():.1f} from the axis at the farthest")
    whole = np.array([point for _, point in way()])
    print(f"{np.linalg.norm(np.diff(whole, axis=0), axis=1).sum():.0f} mm from plug to plug")


if __name__ == "__main__":
    main()
