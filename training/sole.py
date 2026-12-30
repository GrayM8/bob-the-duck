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


FLAT = (0, 0.25, 0.5, 0.75, 1, 1.5, 2, 2.5, 3)
# Named as in docs/versions.md. From 3.5 mm on the ribs lie on each other, which is more roughly calculated.
SOLES = {
    "v1.1": Sole(
        (*FLAT, 3.5, 4, 4.3, 4.5, 5, 5.5),
        (0, 21, 40, 55, 67, 84, 101, 127, 162, 207, 237, 284, 330, 560, 1100),
        along=165,
        across=115,
    ),
    "v2": Sole(
        (*FLAT, 3.5, 4, 4.3, 4.75, 5, 5.4, 5.6),
        (0, 21, 31, 42, 50, 61, 72, 84, 95, 118, 121, 137, 200, 260, 550, 1200),
        along=104,
        across=62,
    ),
}
IN_USE = "v2"
HARD = 5.5  # mm. Squeezed this far, the foot stands on a hard block.
RIM = 3.0  # mm. The sole's rounded rim rides up on edges this low, a higher one stops it.
DRAG = 30.0  # N·s/m against sliding, so that the springs don't ring
SOLE = np.array([0.015, -0.0388, 0.0195])  # m, middle of the sole in the foot's own axes: ahead, up, across
# Two rows of 13. At 8 mm to each side they resist small tilts like the calculated sole v1.1. V2 would resist a bit more.
SPRINGS = SOLE + [[x, 0, z] for x in np.linspace(-0.043, 0.043, 13) for z in (-0.008, 0.008)]
STEPS = 4  # the springs are stiff, so every step of the simulation is cut into this many


class Springs:
    """The springs under both feet of one robot, or with xp=torch of thousands.

    Arrays go by robot, foot and spring. grip, stiffness and damping (times the usual) can be
    different for each robot, as arrays of the shape (robots, 1, 1)."""

    def __init__(self, sole: Sole, forward=0.0, robots=1, grip=0.6, stiffness=1.0, damping=1.0, xp=np, array=np.array):
        self.xp, self.grip, self.stiffness = xp, grip, stiffness
        self.damping = damping * sole.damping
        self.places = array(SPRINGS + [forward, 0, 0])
        mm, newtons = np.array(sole.mm, float), np.array(sole.newtons, float)
        self.starts, self.slopes = array(mm[:-1]), array(np.diff(newtons) / np.diff(mm))
        self.lengths = array(np.append(np.diff(mm)[:-1], 1e6))
        self.along, self.across = (1000 * k * stiffness / len(SPRINGS) for k in (sole.along, sole.across))  # N/m each
        none = np.zeros((robots, 2, len(SPRINGS)))
        self.before = array(np.stack([none] * 3, -1))
        self.hold = self.gate = array(np.stack([none] * 2, -1))  # where a spring holds on to the floor, or hit an edge
        self.held = self.stuck = array(none) > 0
        self.under = array(none)  # mm, how high the floor is there
        self.fresh = array(np.ones(robots)) > 0  # just put somewhere else
        self.slid = array(np.zeros((robots, 2, 2)))  # m along and across each foot
        self.down = self.deepest = array(np.zeros((robots, 2)))  # N, and mm at the spring squeezed the most

    def push(self, place, turn, center, dt, floor=None):
        """N and N·m on each foot, as (robots, 2, 6). It wants to know where the feet are, how they
        are turned and where their middle of mass is. floor(x, y) gives its height in mm."""
        xp = self.xp
        p = place[:, :, None] + self.places @ turn.swapaxes(-1, -2)
        speed = (p - self.before) / dt
        new = (self.fresh | (abs(speed) > 6).reshape(len(p), -1).any(1))[:, None, None]
        speed = xp.where(new[..., None], 0 * speed, speed)
        held, stuck = self.held & ~new, self.stuck & ~new
        self.before, self.fresh = p, self.fresh & False
        xy, deep = p[..., :2], -1000 * p[..., 2]
        if floor:
            high = floor(p[..., 0], p[..., 1])
            over = deep + high
            enters = (high > self.under + 0.1) & (over > RIM) & ~stuck
            self.gate = xp.where(enters[..., None], xy, self.gate)
            stuck = (stuck | enters) & (high > 0) & (over > 0)
            deep = xp.where(stuck, deep, over)
            self.under = high

        # Up: every spring takes its share of the whole sole's force.
        on = deep > 0
        up = (self.slopes * xp.minimum((deep[..., None] - self.starts).clip(0), self.lengths)).sum(-1)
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
        self.reset()

    def reset(self):
        self.springs = self.make()
        self.landings = []  # m/s, the most mm and the most N of every time a foot came down
        self.now = [None, None]

    def step(self, step):
        """What Bob.step() does, in short steps with the springs' push."""
        bob, dt, load = self.bob, self.bob.model.opt.timestep, 0
        model, data, feet, springs = bob.model, bob.data, bob.feet, self.springs
        for _ in range(STEPS):
            mujoco.mj_kinematics(model, data)  # mj_step leaves the parts where they were before it
            old = springs.before[0, :, :, 2].mean(-1)
            turn = data.xmat[feet].reshape(1, 2, 3, 3)
            wrench = springs.push(data.xpos[feet][None], turn, data.xipos[feet][None], dt, self.floor)
            data.xfrc_applied[feet] = wrench[0]
            self.note((old - springs.before[0, :, :, 2].mean(-1)) / dt)
            step()
            load = load + (bob.servos.load if bob.servos else 0)
        if bob.servos:
            bob.servos.load = load / STEPS  # as one longer step sees it
        data.qfrc_constraint[2] += springs.down.sum()  # so that it is the push of the whole floor again

    def note(self, sinks):
        for foot, (down, deep) in enumerate(zip(self.springs.down[0], self.springs.deepest[0], strict=True)):
            now = self.now[foot]
            if down > 1:
                now = now or (sinks[foot], 0.0, 0.0)
                self.now[foot] = (now[0], max(now[1], deep), max(now[2], down))
            elif now:
                self.landings.append(now)
                self.now[foot] = None

    def feet_down(self) -> list[bool]:
        return [bool(down > 1) for down in self.springs.down[0]]
