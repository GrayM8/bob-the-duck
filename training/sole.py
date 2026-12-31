"""The soft sole: how it pushes back when it is squeezed, tilted or pushed sideways.

MuJoCo's floor only gives way straight down, and by rules of its own. Here each foot stands on springs that share
the force calculated for the drawn sole (hardware/body/frame/squeeze_sole.py). judge.py does it with --sole, and the
training for thousands of robots at a time. All of it is calculated, nothing measured.
"""

from dataclasses import dataclass

import mujoco
import numpy as np


@dataclass(frozen=True)
class Sole:
    mm: tuple  # how far the whole sole is squeezed flat
    newtons: tuple  # and how hard it pushes back
    along: float  # N/mm when it is pushed along the foot
    across: float  # N/mm when it is pushed to the side
    # s/m: squeezed at this many m/s more, it pushes back twice as hard. A guess.
    damping: float = 1.0
    # N on each strip across the foot, 7 mm long, at each of these mm: one row for the middle one, then one for every pair
    # further out, up to heel and toe. Only their ratio counts. Without them all strips are alike.
    strips: tuple = ()

    def shares(self) -> np.ndarray:
        """For each spring, at each of the mm: how many times the average spring's force it has."""
        out = abs(np.arange(ROWS) - ROWS // 2).repeat(2)
        each = np.array(self.strips or np.ones((ROWS // 2 + 1, len(self.mm))), float)[out]
        return each / np.maximum(each.mean(0), 1e-9)  # at 0 mm nothing pushes yet


MM = (0, 0.25, 0.5, 0.75, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 4.75, 5)
# Made by fit_strips.py from what squeeze_sole.py calculated flat and tilted 4 and 8 degrees onto heel and toe. The sole's ends
# push harder than its middle once they are squeezed by more than 1.5 mm. Until December 31, 2026 all strips were alike, and
# tilted 8 degrees and 3 mm deep the sole pushed only half as hard as calculated. Beyond 3 mm nobody calculated the places.
# There the ribs lie on each other, so what comes on top is the same for all.
STRIPS = (
    (0, 2.1, 3.1, 3.8, 3.9, 5.1, 5.2, 5.2, 5.2, 6.5, 8.4, 11.7, 17.2, 25.8),
    (0, 2.2, 3.3, 3.8, 3.8, 5.3, 5.3, 5.3, 5.3, 6.5, 8.4, 11.7, 17.3, 25.8),
    (0, 1.6, 2.6, 3.2, 3.3, 4.1, 4.1, 4.1, 4.1, 5.3, 7.2, 10.6, 16.1, 24.6),
    (0, 1.4, 2.2, 2.3, 2.5, 4.1, 4.1, 4.1, 4.1, 5.3, 7.3, 10.6, 16.1, 24.6),
    (0, 1.7, 3.0, 3.7, 3.8, 4.2, 5.0, 5.0, 4.9, 6.2, 8.1, 11.4, 16.9, 25.5),
    (0, 2.3, 3.4, 4.4, 5.4, 7.1, 7.4, 7.4, 7.4, 8.6, 10.6, 13.9, 19.4, 27.9),
    (0, 0.8, 1.5, 2.2, 4.2, 5.6, 9.1, 12.6, 16.1, 17.3, 19.2, 22.5, 28.1, 36.6),
)
# Named as in docs/versions.md. Up to 3 mm from the whole sole, beyond that from its cross-section, where the ribs
# come to lie on each other. The plastic itself can still be half or twice as stiff as assumed.
SOLES = {
    "v2": Sole(MM, (0, 18, 27, 30, 32, 39, 45, 51, 62, 76, 90, 121, 155, 205), along=104, across=62),
    "v2.1": Sole(MM, (0, 22, 35, 43, 50, 66, 75, 82, 89, 105, 130, 173, 245, 356), along=126, across=65, strips=STRIPS),
}
IN_USE = "v2.1"
HARD = 5.5  # mm. Squeezed this far, the foot stands on a hard block.
RIM = 3.0  # mm. The sole's rounded rim rides up on edges this low, a higher one stops it.
DRAG = 30.0  # N·s/m against sliding, so that the springs don't ring
SOLE = np.array([0.015, -0.0388, 0.0195])  # m, middle of the sole in the foot's own axes: ahead, up, across
# Two rows of 13. At 8 mm to each side they resist a tilt about as much as the calculated sole.
ROWS = 13
SPRINGS = SOLE + [[x, 0, z] for x in np.linspace(-0.043, 0.043, ROWS) for z in (-0.008, 0.008)]
# The sole is shaped like a boat. When it tips further, the floor touches its flank: so many m up, further out to the
# side, and further out at both ends.
FLANK = [(0, 0, 0), (0.0007, 0.0026, 0.0029), (0.003, 0.006, 0.0058)]
STEPS = 4  # the springs are stiff, so every step of the simulation is cut into this many


class Springs:
    """The springs under both feet of one robot, or with xp=torch of thousands.

    Arrays go by robot, foot and spring. grip, stiffness and damping (times the usual) and left can be different for
    each robot, as arrays of the shape (robots, 1, 1). left: the share of its height that a worn sole still has. It
    gives way that much less, so the hard block above it (fit) must come down with it."""

    def __init__(
        self, sole: Sole, forward=0.0, robots=1, grip=0.6, stiffness=1.0, damping=1.0, xp=np, array=np.array, left=1.0
    ):
        self.xp, self.grip, self.stiffness, self.left = xp, grip, stiffness, left
        self.damping = damping * sole.damping
        ways = np.sign(np.round(SPRINGS - SOLE, 4))
        ways[2:-2, 0] = 0  # only the springs at the ends reach further along the foot
        rims = [SPRINGS + ways * [long, 0, wide] + [forward, up, 0] for up, wide, long in FLANK]
        self.places = array(np.concatenate(rims))
        mm, newtons = np.array(sole.mm, float), np.array(sole.newtons, float) * sole.shares()  # N as if all were like this one
        self.starts, self.slopes = array(mm[:-1]), array(np.diff(newtons) / np.diff(mm))  # slopes: one row for each spring
        self.lengths = array(np.append(np.diff(mm)[:-1], 1e6))
        self.along, self.across = (1000 * k * stiffness / left / len(SPRINGS) for k in (sole.along, sole.across))  # N/m each
        none = np.zeros((robots, 2, len(SPRINGS)))
        self.before = array(np.zeros((robots, 2, len(FLANK) * len(SPRINGS), 3)))
        self.rim = array(none)  # which part of the flank touches the floor
        self.lowest = array(none)  # m over the ground, without rugs
        self.hold = self.gate = array(np.stack([none] * 2, -1))  # where a spring holds on to the floor, or hit an edge
        self.held = self.stuck = array(none) > 0
        self.under = array(none)  # mm, how high the floor is there
        self.fresh = array(np.ones(robots)) > 0  # just put somewhere else
        self.slid = array(np.zeros((robots, 2, 2)))  # m along and across each foot
        self.down = self.deepest = array(np.zeros((robots, 2)))  # N, and mm at the spring squeezed the most

    def soften(self, most: float):
        """For simulations with longer steps, where hard springs ring: nowhere does the whole sole push back with more than
        this many N/mm. Every spring gives up the same share, so what they push together is the same capped curve as ever."""
        together = self.slopes.mean(-2) * self.stiffness / self.left  # (robots, 1, pieces of the curve)
        self.slopes = self.slopes * (most / together).clip(None, 1)[..., None, :]

    def push(self, place, turn, center, dt, floor=None):
        """N and N·m on each foot, as (robots, 2, 6). It wants to know where the feet are, how they
        are turned and where their middle of mass is. floor(x, y) gives its height in mm."""
        xp = self.xp
        p = place[:, :, None] + self.places @ turn.swapaxes(-1, -2)
        speed = (p - self.before) / dt
        new = (self.fresh | (abs(speed) > 6).reshape(len(p), -1).any(1))[:, None, None]
        speed = xp.where(new[..., None], 0 * speed, speed)
        self.before, self.fresh = p, self.fresh & False
        # Of every spring, only the lowest part counts. When that changes, it takes hold anew: the foot rolls.
        p, speed = (each.reshape(len(p), 2, len(FLANK), -1, 3) for each in (p, speed))
        heights, rim, lowest = p[..., 2], 0 * self.rim, p[:, :, 0, :, 2]
        point, moves = p[:, :, 0], speed[:, :, 0]
        for i in range(1, len(FLANK)):
            lower = heights[:, :, i] < lowest
            lowest, rim = xp.where(lower, heights[:, :, i], lowest), xp.where(lower, 0 * rim + i, rim)
            point = xp.where(lower[..., None], p[:, :, i], point)
            moves = xp.where(lower[..., None], speed[:, :, i], moves)
        p, speed = point, moves
        held, stuck = self.held & ~new & (rim == self.rim), self.stuck & ~new
        self.rim, self.lowest = rim, lowest
        xy, deep = p[..., :2], -1000 * p[..., 2]
        if floor:
            high = floor(p[..., 0], p[..., 1])
            over = deep + high
            enters = (high > self.under + 0.1) & (over > RIM * self.left) & ~stuck
            self.gate = xp.where(enters[..., None], xy, self.gate)
            stuck = (stuck | enters) & (high > 0) & (over > 0)
            deep = xp.where(stuck, deep, over)
            self.under = high

        # Up: every spring pushes with the force of its own strip of the sole.
        on = deep > 0
        up = (self.slopes * xp.minimum(((deep / self.left)[..., None] - self.starts).clip(0), self.lengths)).sum(-1)
        up = up * self.stiffness * (1 - self.damping * speed[..., 2]).clip(0, 2) / len(SPRINGS)

        # Along the floor: a spring holds on where it first touched, until the floor's grip gives way.
        self.hold = xp.where((on & ~held)[..., None], xy, self.hold)
        ahead = turn[..., :2, 0]
        ahead = ahead / (ahead**2).sum(-1)[..., None] ** 0.5
        ax, ay = ahead[..., :1], ahead[..., 1:]
        off, drag = (xy - self.hold) * on[..., None], DRAG / len(SPRINGS)
        a, b = off[..., 0] * ax + off[..., 1] * ay, off[..., 1] * ax - off[..., 0] * ay
        fa = -self.along * a - drag * (speed[..., 0] * ax + speed[..., 1] * ay)
        fb = -self.across * b - drag * (speed[..., 1] * ax - speed[..., 0] * ay)
        pull, most = (fa**2 + fb**2) ** 0.5, self.grip * up
        slips = on & (pull > most)
        share = xp.where(slips, most / (pull + 1e-9), 0 * pull + 1) * on
        fa, fb = fa * share, fb * share
        now_a, now_b = xp.where(slips, -fa / self.along, a), xp.where(slips, -fb / self.across, b)
        there = xp.stack([now_a * ax - now_b * ay, now_a * ay + now_b * ax], -1)
        self.hold = xp.where(slips[..., None], xy - there, self.hold)
        self.held, self.stuck = on, stuck
        self.down = up.sum(-1)
        ways = xp.stack([abs(a - now_a), abs(b - now_b)], -1)
        self.slid = self.slid + (ways * up[..., None]).sum(-2) / (self.down[..., None] + 1e-9)
        self.deepest = xp.amax(xp.where(on & ~stuck, deep, 0 * deep), -1)

        fx, fy = fa * ax - fb * ay, fa * ay + fb * ax
        if floor:
            fx = fx - (self.along * (xy - self.gate)[..., 0] + drag * speed[..., 0]) * stuck
            fy = fy - (self.along * (xy - self.gate)[..., 1] + drag * speed[..., 1]) * stuck
        force = xp.stack([fx, fy, up], -1)
        torque = xp.linalg.cross(p - center[:, :, None], force)
        return xp.concatenate([force.sum(-2), torque.sum(-2)], -1)


def fit(spec: mujoco.MjSpec, forward: float):
    """Takes the robot's soles out of MuJoCo's hands. Only a hard block stays, where the springs are at their end."""
    for name in ("foot_assembly", "foot_assembly_2"):
        foot = spec.body(name)
        for geom in foot.geoms:
            if geom.meshname == "foot_bottom_tpu":
                geom.contype = geom.conaffinity = 0
        foot.add_geom(
            name=f"{name} block",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            size=[0.0435, 0.004, 0.008],
            pos=SOLE + [forward, HARD / 1000 + 0.004, 0],
            mass=0,
            contype=2,
            conaffinity=3,
            priority=3,
            friction=[0.6, 0.005, 0.0001],
            solref=[0.003, 1],
            group=4,
        )


class SoftSoles:
    """Puts one robot of sim.py on springs. Its model comes from fit(), with steps STEPS times as short."""

    def __init__(self, bob, sole: Sole, forward: float, floor=None, stiffness=1.0, damping=1.0):
        self.bob, self.floor = bob, floor
        self.make = lambda: Springs(sole, forward, 1, bob.model.geom_friction[bob.floor, 0], stiffness, damping)
        model = bob.model
        part = model.body_weldid[model.geom_bodyid]  # the moving part that each shape belongs to, 0 for floor and walls
        self.foot = np.select([part == model.body_weldid[foot] for foot in bob.feet], [0, 1], np.where(part == 0, -1, -2))
        self.reset()

    def reset(self):
        self.springs = self.make()
        self.landings = []  # m/s, the most mm and the most N of every time a foot came down, however short
        self.down = np.zeros(2)  # N on each foot, with what besides() finds
        self.now = [None, None]

    def step(self, step):
        """What Bob.step() does, in short steps with the springs' push."""
        bob, dt, load = self.bob, self.bob.model.opt.timestep, 0
        model, data, feet, springs = bob.model, bob.data, bob.feet, self.springs
        for _ in range(STEPS):
            mujoco.mj_kinematics(model, data)  # mj_step leaves the parts where they were before it
            old = springs.lowest[0].mean(-1)
            turn = data.xmat[feet].reshape(1, 2, 3, 3)
            wrench = springs.push(data.xpos[feet][None], turn, data.xipos[feet][None], dt, self.floor)
            data.xfrc_applied[feet] = wrench[0]
            step()
            self.note((old - springs.lowest[0].mean(-1)) / dt)
            load = load + (bob.servos.load if bob.servos else 0)
        if bob.servos:
            bob.servos.load = load / STEPS  # as one longer step sees it
        data.qfrc_constraint[2] += springs.down.sum()  # so that it is the push of the whole floor again

    def besides(self) -> np.ndarray:
        """N that hold each foot up besides the springs: the hard block when the sole is squeezed flat, the toe cap and the
        foot's shell. MuJoCo knows them, for the moment that the springs pushed in as well."""
        model, data, push, force = self.bob.model, self.bob.data, np.zeros(2), np.zeros(6)
        sides = self.foot[data.contact.geom[: data.ncon]]
        for i in np.flatnonzero((sides.min(1) == -1) & (sides.max(1) >= 0)):
            mujoco.mj_contactForce(model, data, i, force)
            up = force[:3] @ data.contact.frame[i].reshape(3, 3)[:, 2]  # on the contact's second shape
            push[sides[i].max()] += up if sides[i, 1] >= 0 else -up
        return push

    def note(self, sinks):
        self.down = self.springs.down[0] + self.besides()
        for foot, (down, deep) in enumerate(zip(self.down, self.springs.deepest[0], strict=True)):
            now = self.now[foot]
            if down > 1:
                now = now or (sinks[foot], 0.0, 0.0)
                self.now[foot] = (now[0], max(now[1], deep), max(now[2], down))
            elif now:
                self.landings.append(now)
                self.now[foot] = None

    def feet_down(self) -> list[bool]:
        return [bool(down > 1) for down in self.springs.down[0]]
