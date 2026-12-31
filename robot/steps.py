"""Counts how fast the robot really walks, from its own steps.

While it walks, one foot stands on the floor. If the body moves ahead, that foot moves backward
seen from the body, just as fast. The angles of the leg's servos tell where the foot is, and the
motion sensor tells how the body turns. When something holds the robot, the foot stays where it
is, so this says 0, whatever the walk was asked for. In the simulator it is right within about
0.01 m/s ahead and 0.02 sideways. A foot that slides on the floor fools it.

    steps = Steps()
    went += steps.step(angles, goals, down, turning) * TICK  # m ahead and left, every tick

Lengths are in m, angles in rad, ahead, left and up are positive. The same few lines run on the
robot and in the simulator, 50 times a second. Plain numbers instead of numpy: for so few it is five times as fast.
"""

import math

import numpy as np

TICK = 0.02  # s between two calls of Steps.step()
LEGS = [
    f"{side}_{joint}" for side in ("left", "right")
    for joint in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")
]
X, Y, Z = 0, 1, 2

# From the hip down: where each joint is with all angles at 0, seen from the body's middle, which
# axis it turns around, and which way. test_steps.py checks them against the 3D model.
JOINTS = {
    1: [((-0.0190, 0.0350, 0.0459), Z, 1), ((0.0, 0.0350, -0.0001), X, -1),
        ((-0.0351, 0.1092, -0.0001), Y, -1), ((-0.0351, 0.1091, -0.0787), Y, -1),
        ((-0.0351, 0.1090, -0.1574), Y, -1)],
    -1: [((-0.0190, -0.0350, 0.0459), Z, 1), ((0.0, -0.0350, -0.0001), X, -1),
         ((-0.0351, -0.1092, -0.0001), Y, 1), ((-0.0351, -0.0722, -0.0787), Y, -1),
         ((-0.0351, -0.0723, -0.1574), Y, -1)],
}
SOLE = [(x, y, -0.1962) for x in (-0.062, 0.031) for y in (0.078, 0.103)]  # its corners
KNEES = LEGS.index("left_knee"), LEGS.index("right_knee")

# Which foot stands: the lower one, and the one whose knee pushes harder. Each number is a
# difference that makes one foot count about three times as much as the other.
LOWER = 0.002  # m
HARDER = 0.07  # rad that a knee is bent further than it was told
CORNER = 0.001  # m, the same for the corners of one sole
EVEN = 2.0  # s. No servo horn and no sensor sits exactly straight, so one foot always seems to
# be lower, by a few mm. On average both are equally low, so what is left after this time is that.


def sole(angles, side: int) -> list[list[float]]:
    """Where the corners of a foot's sole are. side: 1 is left, -1 right."""
    spots = [[x, side * y, z] for x, y, z in SOLE]
    for (at, axis, way), angle in zip(reversed(JOINTS[side]), reversed(angles)):
        a, b = (axis + 1) % 3, (axis + 2) % 3
        c, s = math.cos(angle), way * math.sin(angle)
        for spot in spots:
            off_a, off_b = spot[a] - at[a], spot[b] - at[b]
            spot[a], spot[b] = at[a] + c * off_a - s * off_b, at[b] + s * off_a + c * off_b
    return spots


class Steps:
    def __init__(self):
        self.lower = 0.0  # m that the left foot seems to be lower on average
        self.reset()

    def reset(self):
        """After a fall, or when somebody carried it."""
        self.last = None
        self.before = None  # how much the left foot counted a tick ago

    def step(self, angles, goals, down, turning) -> np.ndarray:
        """How fast it goes: ahead and left, in m/s.

        angles, goals: of LEGS, where they are and where they were told to be. down: which way is
        down, seen from the body, 1 long. turning: rad/s."""
        angles, goals = [float(angle) for angle in angles], [float(goal) for goal in goals]
        (dx, dy, dz), turning = map(float, down), [float(speed) for speed in turning]
        feet = [sole(angles[:5], 1), sole(angles[5:], -1)]
        deep = [[x * dx + y * dy + z * dz for x, y, z in foot] for foot in feet]
        lower = max(deep[0]) - max(deep[1])
        self.lower += (lower - self.lower) * TICK / EVEN
        harder = [angles[knee] - goals[knee] for knee in KNEES]
        left = (lower - self.lower) / LOWER + (harder[0] - harder[1]) / HARDER
        left = 1 / (1 + math.exp(-max(-50.0, min(50.0, left))))
        # A foot that has just landed still slides ahead a little, while the other one still stands. So what counts is
        # how they stood a tick ago. Without that he counts 15 % too little with walk v3, which lands on its heels.
        before, self.before = self.before, left
        left = left if before is None else before

        last, self.last = self.last, (feet, turning)
        if last is None:
            return np.zeros(2)
        a, b, c = ((now + then) / 2 for now, then in zip(turning, last[1]))
        speed = [0.0, 0.0, 0.0]
        for foot, was, depths, counts in zip(feet, last[0], deep, (left, 1 - left)):
            deepest = max(depths)
            share = [math.exp((depth - deepest) / CORNER) for depth in depths]
            counts /= sum(share)
            for (x, y, z), (x0, y0, z0), part in zip(foot, was, share):
                part *= counts
                mx, my, mz = (x + x0) / 2, (y + y0) / 2, (z + z0) / 2
                speed[0] += part * ((x0 - x) / TICK - (b * mz - c * my))
                speed[1] += part * ((y0 - y) / TICK - (c * mx - a * mz))
                speed[2] += part * ((z0 - z) / TICK - (a * my - b * mx))
        # Ahead is level, wherever he leans, and left is square to it.
        ahead = 1 - dx * dx, -dx * dy, -dx * dz
        long = math.hypot(*ahead)
        fx, fy, fz = (part / long for part in ahead)
        x, y, z = speed
        return np.array([x * fx + y * fy + z * fz, x * (fy * dz - fz * dy) + y * (fz * dx - fx * dz) + z * (fx * dy - fy * dx)])
