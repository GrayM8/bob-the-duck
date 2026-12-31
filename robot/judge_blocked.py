"""Puts things in the simulated robot's way while somebody drives it, and counts how often it
notices, and how often it would stop although nothing is there.

    uv run judge_blocked.py                       # both, about half an hour
    uv run judge_blocked.py --tries 8 --minutes 5
    uv run judge_blocked.py --walk new.onnx
    uv run judge_blocked.py --compare             # would other limits do better?
    uv run judge_blocked.py --tries 0 --minutes 16 --only rugs sills --sole v2.1   # on soft soles, 9 times slower

The rule is in blocked.py. For the second part the robot walks on when the rule says stop. If it
gets going again by itself within 2 s, that would have been a stop for nothing. "Got nowhere"
is what really happened: against a wall at an angle it often just slides along.
With --compare he never stops, and the rule with each of the limits only watches the same walks.
"""

import argparse
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import cache
from itertools import product
from pathlib import Path

import mujoco
import numpy as np

from blocked import Blocked
from control import FASTEST, Control
from robot import State
from steps import LEGS, Steps

sys.path.append(str(Path(__file__).parent.parent / "training"))
from judge import TestBob
from rooms import paint, stand_at
from servo import Battery
from sim import GETUP, JOINTS, SIM_DT, STEPS_PER_TICK, TICK, WALK, Bob, build_model, our_robot
from sole import SOLES, STEPS, SoftSoles, fit

HOLDS = (
    "held", "foot caught", "wall ahead", "wall at an angle", "wall at the side", "door frame",
    "chair leg", "pushed from the side",
)
FREE = ("flat", "rugs", "sills", "turning", "shoves")
SPEEDS = 0.10, 0.25, 0.30  # m/s. Sideways never more than 0.15
RUGS, SILLS = 30.0, 60.0  # m, where in the simulated world those are
RUG, SILL = (1.3, 0.4, 0.004), (1.0, 0.03, 0.005)  # m: from one to the next, half as wide, half as high
GRIP = (0.4, 1.0)  # of rugs and sills. A guess: nobody seems to have measured soft plastic on varnished wood.
AWAY = 5.0  # m under the floor, for what isn't needed
STUCK = 2.0  # s
IN_USE = Blocked.SHARE, Blocked.FOR
OTHERS = tuple(product((0.2, 0.3, 0.4), (0.6, 1.0, 1.5)))


@dataclass(frozen=True)
class Try:
    scene: str
    speed: float  # m/s
    seed: int
    seconds: float = 0.0  # only for FREE
    limits: tuple = (IN_USE,)  # SHARE and FOR of each rule that watches
    walk: str = str(WALK)
    getup: str = str(GETUP)
    sole: str | None = None  # None: as MuJoCo has it


def lay_out(spec: mujoco.MjSpec):
    box, solid = mujoco.mjtGeom.mjGEOM_BOX, {"contype": 1, "conaffinity": 0}
    wood, plush = paint(spec, "light wood"), paint(spec, "blue rug")
    for name, kind, size in (
        ("wall", box, [0.03, 0.8, 0.3]),
        ("post", box, [0.03, 0.05, 0.3]),
        ("leg", mujoco.mjtGeom.mjGEOM_CYLINDER, [0.018, 0.3, 0]),
    ):
        body = spec.worldbody.add_body(name=name, mocap=True, pos=[0, 0, -AWAY])
        body.add_geom(name=name, type=kind, size=size, material=wood, **solid)
    for start, (apart, half, high), stuff in ((RUGS, RUG, plush), (SILLS, SILL, wood)):
        for i in range(-4, 5):
            spec.worldbody.add_geom(
                type=box, size=[half, 4, high], pos=[start + apart * i, 0, high], material=stuff, priority=1, **solid
            )


def height(x, y):
    """mm that the rugs and sills of lay_out() reach up at some places, for the soft soles."""
    high = np.zeros_like(x)
    for start, (apart, half, tall) in ((RUGS, RUG), (SILLS, SILL)):
        nearest = np.clip(np.round((x - start) / apart), -4, 4)
        on = (np.abs(x - start - apart * nearest) < half) & (np.abs(y) < 4)
        high = np.where(on, 2000 * tall, high)
    return high


@cache  # once for each process
def bob_with(walk: str, getup: str, sole: str | None) -> TestBob:
    robot = our_robot()
    robot["servo"]["model"] = "measured"
    forward = robot["feet_forward"] / 1000

    def furnish(spec):
        lay_out(spec)
        if sole:
            fit(spec, forward)

    model = build_model(robot, furnish)
    if sole:
        model.opt.timestep = SIM_DT / STEPS
    bob = TestBob(model, Path(walk), Path(getup), robot)
    if sole:
        bob.soles = SoftSoles(bob, SOLES[sole], forward, height)
    bob.usual = bob.model.body_mass.copy(), bob.model.body_inertia.copy()
    return bob


class Spring:
    """Holds one spot of the robot where it is now, along the floor, like a hand."""

    DAMPED = 0.3  # of what would stop it without swinging
    WEIGHT = 2.9  # kg

    def __init__(self, bob: Bob, body: int, spot, newtons: float, most: float, way=None):
        """spot: on that body, in its own axes. newtons: for each m. way: it only pushes that way."""
        self.body, self.spot = body, np.array(spot, float)
        self.newtons, self.most, self.way = newtons, most, way
        self.at = self.last = self.place(bob)

    def place(self, bob: Bob) -> np.ndarray:
        return bob.data.xpos[self.body] + bob.data.xmat[self.body].reshape(3, 3) @ self.spot

    def pull(self, bob: Bob):
        now = self.place(bob)
        slow = 2 * self.DAMPED * math.sqrt(self.newtons * self.WEIGHT)
        pull = (self.at - now) * self.newtons - slow * (now - self.last) / SIM_DT
        self.last = now
        pull[2] = 0.0
        if self.way is not None:
            pull = max(float(pull @ self.way), 0.0) * self.way
        bob.push_at(self.body, now, np.clip(pull, -self.most, self.most))


def rule_with(share: float, lasting: float) -> Blocked:
    rule = Blocked()
    rule.SHARE, rule.FOR = share, lasting
    return rule


class Driven:
    """One robot and somebody who drives it."""

    def __init__(self, one: Try):
        self.one = one
        self.rng = rng = np.random.default_rng([one.seed, sum(map(ord, one.scene)), round(100 * one.speed)])
        self.bob = bob = bob_with(one.walk, one.getup, one.sole)
        # No two robots, batteries and floors are the same.
        heavier = rng.uniform(1.0, 1.06)
        bob.model.body_mass[:], bob.model.body_inertia[:] = (heavier * usual for usual in bob.usual)
        bob.model.geom("floor").friction[0] = rng.uniform(0.45, 0.8)
        world, floor = bob.model.geom_bodyid == 0, bob.model.geom("floor").id
        edges = np.flatnonzero(world & (np.arange(bob.model.ngeom) != floor))
        bob.model.geom_friction[edges, 0] = np.random.default_rng(one.seed).uniform(*GRIP)
        bob.servos.stiff = rng.normal(1, 0.05, bob.model.nu)
        bob.servos.rough = np.full(bob.model.nu, rng.uniform(0.8, 1.3))
        bob.servos.battery = Battery(rng.uniform(10.5, 12.4))
        self.horns = rng.normal(0, math.radians(0.4), len(JOINTS))  # none sits exactly straight
        self.lean = rng.normal(0, math.radians(0.8), 2)  # nor does the motion sensor
        self.wobble = np.zeros(2)
        self.home = {"rugs": RUGS, "sills": SILLS}.get(one.scene, 0.0) + rng.uniform(-0.6, 0.6)
        stand_at(bob, self.home, 0.0, rng.uniform(-math.pi, math.pi))
        for name in ("wall", "post", "leg"):
            self.put(name, 0, 0, 0, high=-AWAY)
        self.look = rng.uniform(-1, 1, 2) * np.radians([20, 60]) * (rng.random() < 0.5)
        self.legs = [JOINTS.index(joint) for joint in LEGS]
        self.control, self.steps, self.felt = Control(), Steps(), None
        self.spring, self.now = None, 0.0

    def put(self, name: str, ahead: float, left: float, turned: float, high: float = 0.3):
        """Something solid, seen from the robot."""
        bob, body = self.bob, self.bob.model.body(name).mocapid[0]
        c, s, (x, y, _) = math.cos(bob.heading), math.sin(bob.heading), bob.position
        bob.data.mocap_pos[body] = x + c * ahead - s * left, y + s * ahead + c * left, high
        half = (bob.heading + turned) / 2
        bob.data.mocap_quat[body] = math.cos(half), 0, 0, math.sin(half)

    def sense(self) -> tuple:
        """What the servos and the motion sensor of a real robot would say, a tick late."""
        turning, down, angles, _ = self.bob.sense()
        self.wobble += -self.wobble * TICK / 0.5 + self.rng.normal(0, math.radians(0.12), 2)
        down = down + np.array([*(self.lean + self.wobble), 0.0])
        now = (
            angles + self.horns + self.rng.normal(0, math.radians(0.05), len(JOINTS)),
            self.bob.targets.copy(), down / np.linalg.norm(down), turning + self.rng.normal(0, 0.01, 3),
        )
        before, self.felt = self.felt or now, now
        return before

    def tick(self, walk):
        bob = self.bob
        angles, goals, down, turning = self.sense()
        self.going = going = self.steps.step(angles[self.legs], goals[self.legs], down, turning)
        doing = "fallen" if bob.down else "walking"
        state = State(doing, 0, 0, 0, "", 0, (0.0, 0.0, bob.heading), tuple(going))
        self.control.wish("app", np.asarray(walk) / FASTEST, [0, 0], self.now)
        self.told = self.control.step(state, self.now).walk
        bob.drive(*self.told)
        if not bob.down:
            bob.head_pose[1:3] = self.look
        bob.think()
        for _ in range(STEPS_PER_TICK):
            if self.spring:
                self.spring.pull(bob)
            bob.step()
        self.now += TICK

    def really(self) -> np.ndarray:
        """How fast it goes, as only the simulator knows: ahead and left, in m/s."""
        c, s, (x, y) = math.cos(self.bob.heading), math.sin(self.bob.heading), self.bob.data.qvel[:2]
        return np.array([c * x + s * y, -s * x + c * y])

    def touched(self) -> bool:
        model, data = self.bob.model, self.bob.data
        pairs = data.contact.geom[: data.ncon]
        return bool(self.spring) or bool((model.body_mocapid[model.geom_bodyid[pairs]] >= 0).any())

    # --- Something is in the way

    def walk_into_it(self) -> np.ndarray:
        """Starts to walk, and then something gets in the way. Returns the walk."""
        one, rng = self.one, self.rng
        side = rng.choice([-1, 1])
        walk = np.array([one.speed, 0.0, 0.0])
        if one.scene == "wall at the side":
            walk = np.array([0.0, side * min(one.speed, 0.15), 0.0])
        for i in range(round(rng.uniform(1.8, 3.0) / TICK)):
            self.tick(walk * (i > 20))
        self.get_in_the_way(side)
        return walk

    def get_held(self) -> dict:
        """The driver pushes on for 6 s, then lets go and walks the other way."""
        bob, walk = self.bob, self.walk_into_it()
        met = noticed = None
        up, real = True, []
        for _ in range(round(6.0 / TICK)):
            self.tick(walk)
            up &= not bob.down
            if met is not None and noticed is None:
                real.append(self.really() @ walk[:2] / (walk @ walk))
            if met is None and self.touched():
                met = self.now
            if noticed is None and met is not None and self.control.blocked.way is not None:
                noticed = self.now - met
        # Without having noticed: did it really get nowhere for that long, or did it slide along?
        many = round((Blocked.FOR + 0.5) / TICK)
        steps = np.convolve(real, np.ones(Blocked.STRIDE) / Blocked.STRIDE, "valid") if len(real) > many else []
        slow = np.convolve(np.array(steps) < Blocked.SHARE, np.ones(many)) if len(steps) else np.zeros(1)
        nowhere = noticed is not None or slow.max() > many - 0.5
        self.spring = None
        bob.data.xfrc_applied[:] = 0
        for _ in range(15):
            self.tick(np.zeros(3))
        where = bob.position
        back = -walk / np.hypot(*walk[:2]) * 0.1
        for _ in range(round(3.0 / TICK)):
            self.tick(back)
            up &= not bob.down
        away = float(np.hypot(*(bob.position - where)[:2])) > 0.1
        return {"up": up, "met": met is not None, "noticed": noticed, "nowhere": bool(nowhere), "away": away}

    def watch_it_held(self) -> list[float | None]:
        """The same, but he never stops. When each of the rules notices it, in s after touching."""
        self.control.blocked.limit = lambda wanted, *_: wanted
        walk, rules = self.walk_into_it(), [rule_with(*limits) for limits in self.one.limits]
        met, noticed = None, [None] * len(rules)
        for _ in range(round(6.0 / TICK)):
            before = self.told
            self.tick(walk)
            if met is None and self.touched():
                met = self.now
            for i, rule in enumerate(rules):
                if self.bob.down:
                    rule.forget()
                else:
                    rule.limit(before, before, self.going, self.bob.heading)
                if met is not None and noticed[i] is None and rule.way is not None:
                    noticed[i] = self.now - met
        self.spring = None
        self.bob.data.xfrc_applied[:] = 0
        return noticed

    def get_in_the_way(self, side: int):
        """What the scene is named after."""
        bob, rng, scene = self.bob, self.rng, self.one.scene
        body, spot = bob.model.body("base").id, (0.0, 0.0, rng.uniform(-0.02, 0.10))  # hips to neck
        if scene == "held":
            self.spring = Spring(bob, body, spot, rng.uniform(300, 3000), 60)
        elif scene == "foot caught":
            self.spring = Spring(bob, rng.choice(bob.feet), (0, 0, 0), rng.uniform(300, 3000), 60)
        elif scene == "pushed from the side":  # a hand that comes 3 cm further and stays there
            left = bob.heading + side * math.pi / 2
            way = np.array([math.cos(left), math.sin(left), 0.0])
            self.spring = Spring(bob, body, spot, rng.uniform(300, 1000), 15, way)
            self.spring.at = self.spring.at + 0.03 * way
        elif scene == "wall ahead":
            self.put("wall", rng.uniform(0.25, 0.35), 0, math.radians(rng.uniform(-8, 8)))
        elif scene == "wall at an angle":
            self.put("wall", rng.uniform(0.3, 0.4), 0, side * math.radians(rng.uniform(25, 60)))
        elif scene == "wall at the side":
            self.put("wall", 0, side * rng.uniform(0.25, 0.32), math.pi / 2 + math.radians(rng.uniform(-10, 10)))
        elif scene == "door frame":  # only its outer few cm catch
            self.put("post", rng.uniform(0.25, 0.35), side * (0.05 + rng.uniform(0.07, 0.11)), 0)
        elif scene == "chair leg":
            self.put("leg", rng.uniform(0.2, 0.3), rng.uniform(-0.015, 0.015), 0)

    # --- Nothing is in the way

    def walk_about(self) -> dict:
        one, rng, bob = self.one, self.rng, self.bob
        self.control.blocked.limit = lambda wanted, *_: wanted
        rules = [rule_with(*limits) for limits in one.limits]
        walk, until, shove = np.zeros(3), 0.6, 3.0
        falls, crossed, x, told, real = 0, 0, bob.position[0], [], []
        stops = [[] for _ in rules]
        while self.now < one.seconds:
            if bob.fallen or abs(bob.position[0] - self.home) > 4 or abs(bob.position[1]) > 3:
                falls += bob.fallen
                stand_at(bob, self.home, 0.0, rng.uniform(-math.pi, math.pi))
                self.steps.reset()
                walk, until, x = np.zeros(3), self.now + 0.6, bob.position[0]
            if self.now >= until:
                walk, until = self.what_somebody_does(), self.now + rng.uniform(1.5, 5.0)
            if one.scene == "shoves" and self.now > shove:
                shove = self.now + rng.uniform(3, 5)
                way, fast = rng.uniform(-math.pi, math.pi), rng.uniform(0.3, 0.5)
                bob.shove(fast * math.cos(way), fast * math.sin(way))
            before = self.told if told else np.zeros(3)
            self.tick(walk)
            for rule, found in zip(rules, stops, strict=True):
                if bob.down:
                    rule.forget()
                else:
                    rule.limit(before, before, self.going, bob.heading)
                if rule.way is not None:
                    found.append(len(told))
                    rule.forget()
            told.append(self.told.copy())
            real.append(self.really())
            crossed += self.edges_between(x, bob.position[0])
            x = bob.position[0]
        told, real = np.array(told)[:, :2], np.array(real)
        nothing = np.array([sum(self.gets_going(told[i:], real[i:]) for i in found) for found in stops])
        hung = np.array([len(found) for found in stops]) - nothing
        return {"for nothing": nothing, "hung": hung, "falls": falls, "crossed": crossed}

    @staticmethod
    def gets_going(told: np.ndarray, real: np.ndarray) -> bool:
        """Whether it soon walks at half the speed it was told, for one left and one right step."""
        many, way = Blocked.STRIDE, told[0]
        for i in range(round(STUCK / TICK)):
            if i + many > len(told) or told[i + many - 1] @ way < 0.5 * way @ way:
                return False  # the driver wanted something else before that
            if real[i : i + many].mean(0) @ way > 0.5 * way @ way:
                return True
        return False

    def edges_between(self, x: float, y: float) -> int:
        """How many rugs' edges or sills lie between these two places."""
        if self.one.scene not in ("rugs", "sills"):
            return 0
        start, (apart, half, _) = (RUGS, RUG) if self.one.scene == "rugs" else (SILLS, SILL)
        sides = (-half, half) if self.one.scene == "rugs" else (0.0,)
        return sum((x - e) * (y - e) < 0 for i in range(-4, 5) for e in (start + apart * i + s for s in sides))

    def what_somebody_does(self) -> np.ndarray:
        rng, scene = self.rng, self.one.scene
        speed = rng.choice([0.1, 0.2, 0.25, 0.3])
        if scene in ("rugs", "sills"):
            return np.array([min(speed, 0.25), 0, rng.uniform(-0.3, 0.3) * (rng.random() < 0.5)])
        if scene == "turning":
            return np.array([rng.choice([0, 0, speed]), 0, rng.choice([-1, 1]) * rng.uniform(0.4, 0.8)])
        return np.array([
            (speed, 0, 0), (speed, 0, rng.uniform(-0.8, 0.8)), (0, rng.uniform(-0.15, 0.15), 0),
            (-0.1, 0, 0), (0, 0, 0), tuple(rng.uniform(-1, 1, 3) * (0.3, 0.15, 0.8)),
        ][rng.choice(6, p=[0.4, 0.2, 0.1, 0.1, 0.1, 0.1])])


def one_try(one: Try) -> dict:
    driven = Driven(one)
    return driven.walk_about() if one.scene in FREE else driven.get_held()


def watch(one: Try) -> list[float | None]:
    return Driven(one).watch_it_held()


def compare(tries: int, minutes: int, policies: dict, pool):
    """The same walks, watched by the rule with other limits."""
    held = [Try(scene, v, seed, limits=OTHERS, **policies) for scene in HOLDS for v in SPEEDS for seed in range(tries)]
    noticed = list(zip(*pool.map(watch, held, chunksize=2), strict=True))
    nothing = {}
    for scene in FREE:
        free = [Try(scene, 0.0, seed, 60.0, OTHERS, **policies) for seed in range(minutes)]
        nothing[scene] = sum(found["for nothing"] for found in pool.map(one_try, free))
    print(f"{len(held)} times something was in the way. Then {minutes} minutes without, on each floor")
    print(f"{'less than':>11}{'for':>7}{'noticed':>10}{'s after touching, middle':>27}   stops for nothing: {', '.join(FREE)}")
    for i, (share, lasting) in enumerate(OTHERS):
        late = [s for s in noticed[i] if s is not None]
        print(
            f"{'>' if (share, lasting) == IN_USE else ' '}{share:>9.0%}{lasting:>6.1f} s{len(late):>10}"
            f"{np.median(late) if late else math.nan:>27.1f}   {', '.join(str(nothing[scene][i]) for scene in FREE)}", flush=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--walk", default=str(WALK))
    parser.add_argument("--getup", default=str(GETUP))
    parser.add_argument("--tries", type=int, default=20, help="for each thing in its way and each speed")
    parser.add_argument("--minutes", type=int, default=30, help="with nothing in its way, on each floor")
    parser.add_argument("--only", nargs="+", choices=FREE, default=FREE, help="these floors with nothing in its way")
    parser.add_argument("--sole", choices=list(SOLES), help="stand on springs like this version of the sole. 9 times slower")
    parser.add_argument("--compare", action="store_true", help="try other limits for the rule on the same walks")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    policies = {"walk": args.walk, "getup": args.getup, "sole": args.sole}

    with ProcessPoolExecutor(args.jobs) as pool:
        if args.compare:
            return compare(args.tries, args.minutes, policies, pool)
        print(f"{args.tries} tries each, at {' / '.join(f'{v:.2f}' for v in SPEEDS)} m/s")
        print(f"{'':22}{'stayed up':>12}{'got nowhere':>14}{'noticed':>12}{'s after touching: middle, 9 of 10':>36}{'walked away after':>20}")
        for scene in HOLDS if args.tries else ():
            tries = [Try(scene, v, seed, **policies) for v in SPEEDS for seed in range(args.tries)]
            found = list(pool.map(one_try, tries, chunksize=2))
            parts = [found[i : i + args.tries] for i in range(0, len(found), args.tries)]
            late = sorted(f["noticed"] for f in found if f["noticed"] is not None) or [math.nan]
            print(
                f"{scene:22}{'/'.join(str(sum(f['up'] for f in p)) for p in parts):>12}"
                f"{'/'.join(str(sum(f['nowhere'] for f in p)) for p in parts):>14}"
                f"{'/'.join(str(sum(f['noticed'] is not None for f in p)) for p in parts):>12}"
                f"{late[len(late) // 2]:>29.1f}, {late[int(0.9 * len(late))]:.1f}"
                f"{'/'.join(str(sum(f['away'] for f in p)) for p in parts):>21}", flush=True,
            )
        print(f"\nNothing in its way, {args.minutes} minutes each")
        print(f"{'':22}{'stops for nothing':>18}{'when it really hung':>21}{'crossed':>9}{'falls':>7}")
        for scene in args.only if args.minutes else ():
            tries = [Try(scene, 0.0, seed, 60.0, **policies) for seed in range(args.minutes)]
            found = list(pool.map(one_try, tries))
            total = {key: sum(f[key] for f in found) for key in found[0]}
            print(
                f"{scene:22}{total['for nothing'][0]:>18}{total['hung'][0]:>21}"
                f"{total['crossed'] or '':>9}{total['falls']:>7}", flush=True,
            )


if __name__ == "__main__":
    main()
