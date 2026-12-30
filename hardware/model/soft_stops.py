"""The soft pads where hip and knee stop: how far they give way under the servo's push, before solid parts meet.

    uv run soft_stops.py

First it turns each joint of the left leg on past its limit and says when it lands on its pad, and when solid parts meet.
Then it squeezes the pads by calculation, in three plastics. The stiffness of the plastics is taken from data sheets and
from what TPU usually has, not measured. `docs/decisions.md` chose TPU 95A for the pads with this.
"""

from itertools import product

import numpy as np

import check
import joints
import shapes
from core import turned
from robot import robot

ENDS = [("knee stretched", "left_knee", -1), ("knee bent", "left_knee", 1), ("hip forward", "left_hip_pitch", 1)]
PLASTICS = {"TPU 85A, a soft brand": 9.0, "TPU 85A": 12.0, "TPU 95A": 35.0}  # MPa, for small squeezes
PUSH = 3.09  # N m, a blocked servo on a full battery (LOADS.md)
HIT = 500.0  # N, a hard landing on the pad's middle
STEP, MOST = 0.25, 14  # degrees


def lands(solids: list[check.Solid], joint: dict, moves: dict, limit: float, way: int):
    """How many degrees past its limit the joint reaches the pad and then something solid, and what that is."""
    a, b = joint["parent"], joint["id"]
    at = lambda angle: check.between(*(joints.pose({joint["joint"]["name"]: angle})[side] for side in (a, b)))
    turns_with_it = [f"{joint['joint']['name']}_{part}" for part in ("servo", "horn", "free_horn")]  # these always touch what they hold
    pairs = list(product(*([solid for solid in solids if solid.item.on == side and solid.id not in turns_with_it] for side in (a, b))))
    pad = None
    for past in np.arange(0, MOST, STEP):
        for one, other in pairs:
            if check.gap(one, other, at(limit + way * past))[0] <= 0:
                soft = next((solid for solid in (one, other) if solid.item.part.id == "soft_pad"), None)
                if not soft:
                    return pad, past, f"{one.id} and {other.id}"
                pad = pad or (past, soft.item)
    return pad, None, "nothing"


def moment(degrees: np.ndarray, lever: float, size: np.ndarray, stiff: float) -> np.ndarray:
    """N m that the pad pushes back with, this far after landing. A rubber block's own formula, for each slice of its length."""
    long, wide, thick = size
    flat = long * wide / (2 * (long + wide) * thick)
    held = 1 + 0.66 * flat**2  # its faces can't slide freely, so it is stiffer than a loose block. 0.66 is between loose and glued
    x = np.linspace(lever - long / 2, lever + long / 2, 181)
    left = 1 - np.clip(np.radians(degrees)[:, None] * x / thick, 0, 0.9)
    return np.trapezoid(stiff / 3 * held * (1 / left**2 - left) * wide * x, x, axis=1) / 1000


def main():
    solids = [check.Solid(item.id, shapes.build(item.part).bodies, item) for item in robot().items if item.part.kind != "wire"]
    for name, which, way in ENDS:
        link = next(body for body in joints.bodies() if body["joint"] and body["joint"]["name"] == which)
        limit = link["joint"]["max" if way > 0 else "min"]
        pad, solid, what = lands(solids, link, joints.pose({}), limit, way)
        if not pad:
            print(f"{name}: no pad there. {what} past {limit:g}")
            continue
        start, item = pad
        room = (solid if solid is not None else MOST) - start
        corners = shapes.build(item.part).corners
        body = corners[corners[:, 2] <= 0.01]  # without the pegs
        size = np.ptp(body, 0)
        middle = shapes.put(item, (body.min(0) + body.max(0))[None] / 2)[0]
        through = turned(item.turn)[:, 2]
        lever = abs((middle - link["joint"]["at"]) @ np.cross(link["joint"]["axis"], through))
        print(f"{name}, limit {limit:g}: lands on its pad {start:g} degrees later, solid parts meet {room:g} after that ({what})")
        turn = np.linspace(0, 9, 361)
        for plastic, stiff in PLASTICS.items():
            push = moment(turn, lever, size, stiff)
            until = lambda goal: f"{turn[np.argmax(push >= goal)]:.1f}" if push.max() >= goal else "over 9"
            most = push[turn <= room][-1]
            work = np.trapezoid(push[turn <= room], np.radians(turn[turn <= room]))
            print(f"   {plastic:21} gives {until(PUSH):>6} degrees under the servo's full push, {until(HIT * lever / 1000):>6} under {HIT:g} N. "
                  f"Solid parts meet at {most / PUSH:.1f} x the servo, after {work:.2f} J")  # fmt: skip


if __name__ == "__main__":
    main()
