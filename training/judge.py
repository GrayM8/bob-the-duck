"""Put a trained policy through its paces in the simulator and print how it did.

    uv run judge.py walk                     # speed, drift, servo heat, battery current, shoves
    uv run judge.py walk new.onnx --grip 0.3 # another policy, on a slippery floor
    uv run judge.py walk --stall 1.91 --no-load 5.45 --rated 0.7 --heavier 30
    uv run judge.py walk --head 100 --foot 2   # with a head 100 g heavier than drawn, and other feet
    uv run judge.py walk --still-neck        # without the neck countering the body's sway
    uv run judge.py walk --limit 80 --weight 10 --delay 20   # weaker, heavier, slower to feel
    uv run judge.py walk --sole v2.1         # on springs like the drawn sole. Stricter, and shows slipping
    uv run judge.py walk --short             # without rugs, uneven floors and sharp curves, which take the longest
    uv run judge.py getup                    # from drops and shoves, and what the head takes
    uv run judge.py getup --hard             # each try with other weights, delays and noise
    uv run judge.py getup --getup-limit 60   # with less force until it stands again
    uv run judge.py stand                    # what each leg servo holds while standing still
"""

import argparse
import os
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from functools import cache, partial
from itertools import product
from math import acos, degrees, pi
from pathlib import Path

import mujoco
import numpy as np

from sim import GETUP, JOINTS, LEGS, SIM_DT, STAND, STEPS_PER_TICK, TICK, WALK
from servo import Battery, Servo
from sim import Bob, build_model, our_robot
from sole import SOLE, SOLES, STEPS, SoftSoles, fit
from steady import Settings

COMMANDS = {  # forward and sideways m/s, turn rad/s
    "standing": (0, 0, 0),
    "forward 0.05": (0.05, 0, 0),
    "forward 0.10": (0.10, 0, 0),
    "forward 0.15": (0.15, 0, 0),
    "forward 0.25": (0.25, 0, 0),
    "forward 0.35": (0.35, 0, 0),
    "forward 0.50": (0.5, 0, 0),
    "backward 0.10": (-0.1, 0, 0),
    "backward 0.20": (-0.2, 0, 0),
    "left 0.08": (0, 0.08, 0),
    "left 0.15": (0, 0.15, 0),
    "right 0.15": (0, -0.15, 0),
    "turn left 0.5": (0, 0, 0.5),
    "turning left": (0, 0, 1.0),
    "turning right": (0, 0, -1.0),
    "curving left": (0.25, 0, 0.7),
    "stop and go": (0.25, 0, 0),  # walks for a second, stands for a second
}
# Things that lie or stand across his way: how long their tiles are in m, and how many of them they fill.
STRIPS = {"rug": (0.2, 4), "sill": (0.06, 1), "wall": (0.1, 1)}
SHOVES = (0.3, 0.4, 0.5, 0.6)  # m/s
FAST = (0.25, 0.35, 0.5)  # m/s
FLOORS = [("rug edge", mm) for mm in (6, 8, 12)] + [("uneven", mm) for mm in (10, 15, 20)]
# Floor, m/s and degrees the nose points down. He wanders with it 13 degrees down.
RUGS_FASTER = [(("rug edge", 10), v, nod) for v in (0.35, 0.5) for nod in (0, 13)]

# To estimate the battery current. Servo: Feetech STS3215-C018 datasheet, at 12 V.
STALL_TORQUE, STALL_CURRENT, NO_LOAD_SPEED = 2.94, 2.7, 4.72  # N·m, A, rad/s
SERVO_VOLTS, BATTERY_VOLTS = 12.0, 11.1

SIDES = ["feet", "back", "belly", "left", "right", "between"]
SOLE_CORNERS = SOLE + [[x, 0, z] for x in (-0.047, 0.047) for z in (-0.0125, 0.0125)]


@dataclass(frozen=True)
class Setup:
    """The policies to judge, and what to change on the robot in our_robot.toml."""

    walk: str
    getup: str | None
    stall: float | None = None
    no_load: float | None = None
    heavier: float = 0.0  # percent added to our printed shells
    head: float = 0.0  # grams the head is heavier than drawn
    foot: float = 0.0  # mm the feet sit further forward than drawn
    inertia: float = 0.0  # percent added to what the servos' own motors and gears weigh in turning
    grip: float | None = None
    limit: float | None = None  # percent of its force a servo may use
    getup_limit: float | None = None  # the same, until it stands again
    level: Settings | None = Bob.LEVEL  # how the neck counters the sway, None: not at all
    floor: tuple[str, int] | None = None  # one of FLOORS instead of a flat one
    weight: float = 0.0  # percent added to the whole robot
    delay: float = 0.0  # ms until the robot feels something
    period: float | None = None  # s for one left and one right step
    servo: str | None = None  # "datasheet" or "measured" instead of what our_robot.toml says
    volts: float | None = None  # of the battery without load, only for the measured servo
    p: int | None = None  # the legs' position gain, only for the measured servo
    friction: float = 1.0  # times the measured friction
    hard: float | None = None  # s the floor takes to stop a foot, 0.02 if left out
    sole: str | None = None  # a version in sole.py instead of MuJoCo's soft floor
    sole_stiffness: float = 1.0  # times the calculated one
    sole_damping: float = 1.0  # times the guessed one


class TestBob(Bob):
    """Can feel things late, and stand on soft soles."""

    LATE = 0  # simulation steps until the policy gets to see what the sensors felt
    FEET_FORWARD = 0.0  # m
    soles = None

    def reset(self):
        if self.soles:
            self.soles.reset()
        self.felt = deque(maxlen=self.LATE + 1)
        super().reset()

    def feet_down(self) -> list[bool]:
        return self.soles.feet_down() if self.soles else super().feet_down()

    def step(self):
        if self.soles:
            self.soles.step(super().step)
        else:
            super().step()
        if self.LATE:
            self.felt.append(super().sense())

    def sense(self) -> list[np.ndarray]:
        return [part.copy() for part in self.felt[0]] if self.felt else super().sense()


def heights(floor: tuple[str, int]) -> np.ndarray:
    """In mm, for every tile of lay_floor()."""
    kind, most = floor
    if kind in STRIPS:
        long, tiles = STRIPS[kind]
        high = np.zeros((round(3 / long), 1))
        high[:tiles] = most
        return high
    return np.random.default_rng(0).uniform(1, most, (30, 20)) if kind == "uneven" else np.array([[float(most)]])


def height_at(x, y, high: np.ndarray):
    """The same in mm at some places, 0 beside the tiles."""
    i, j = np.floor((x - 0.3) * len(high) / 3).astype(int), np.floor((y + 1) * len(high[0]) / 2).astype(int)
    on = (i >= 0) & (i < len(high)) & (j >= 0) & (j < len(high[0]))
    return np.where(on, high[i * on, j * on], 0.0)


def lay_floor(spec: mujoco.MjSpec, floor: tuple[str, int] | None):
    """From 0.3 m ahead: a rug of some mm, or tiles of 10 cm that are up to so many mm high."""
    if floor is None:
        return
    high = heights(floor)
    long, wide = 3 / len(high), 2 / len(high[0])
    for i, row in enumerate(high):
        for j, mm in enumerate(row):
            if not mm:
                continue
            spec.worldbody.add_geom(
                type=mujoco.mjtGeom.mjGEOM_BOX,
                size=[long / 2, wide / 2, mm / 2000],
                pos=[0.3 + (i + 0.5) * long, (j + 0.5) * wide - 1, mm / 2000],
                contype=1,
                conaffinity=0,
                priority=1,
                friction=[0.6, 0.005, 0.0001],
            )


@cache  # once for each process
def robot_for(setup: Setup) -> TestBob:
    robot = our_robot()
    robot["section"]["head_assembly"]["grams"] += setup.head
    robot["feet_forward"] += setup.foot
    servo = robot["servo"]
    servo["stall_torque"] = setup.stall or servo["stall_torque"]
    servo["no_load_speed"] = setup.no_load or servo["no_load_speed"]
    if setup.limit:
        servo["force_limit"] = setup.limit / 100
    servo["model"] = setup.servo or servo["model"]
    servo["volts"] = setup.volts or BATTERY_VOLTS
    for part in robot["body"]["part"].values():
        if part["file"].startswith("shell"):
            robot["section"][part["on"]]["grams"] += part["grams"] * setup.heavier / 100
    forward = robot["feet_forward"] / 1000

    def change(spec):
        lay_floor(spec, setup.floor)
        if setup.sole:
            fit(spec, forward)

    model = build_model(robot, change)
    if setup.sole:
        model.opt.timestep = SIM_DT / STEPS
    if setup.grip:
        model.geom("floor").friction[0] = setup.grip
    model.body_mass[:] *= 1 + setup.weight / 100
    model.body_inertia[:] *= 1 + setup.weight / 100
    model.dof_armature[:] *= 1 + setup.inertia / 100
    if setup.hard:
        model.geom_solref[:, 0] = setup.hard
    bob = TestBob(model, Path(setup.walk), Path(setup.getup) if setup.getup else None, robot)
    mujoco.mj_setConst(model, bob.data)
    bob.LATE = round(setup.delay / 1000 / SIM_DT)
    bob.LEVEL = setup.level
    bob.FEET_FORWARD = forward
    if setup.sole:
        floor = partial(height_at, high=heights(setup.floor)) if setup.floor else None
        bob.soles = SoftSoles(bob, SOLES[setup.sole], forward, floor, setup.sole_stiffness, setup.sole_damping)
    bob.STEP_PERIOD = setup.period or bob.STEP_PERIOD
    if setup.getup_limit:
        bob.GETUP_FORCE = setup.getup_limit / 100 / servo["force_limit"]
    if bob.servos:
        legs = [JOINTS.index(joint) for joint in LEGS]
        bob.servos.p[bob.ctrl[legs]] = setup.p or bob.servos.p[bob.ctrl[legs]]
        bob.servos.rough[:] = setup.friction
        bob.servos.servo = replace(bob.servos.servo, inertia=model.dof_armature[bob.qvel[0]])
    bob.TOP_SPEED = np.full(3, 9.0)  # judge what was asked for, not what drive() allows
    return bob


def torque(robot: Bob) -> np.ndarray:
    """What each servo puts out at its shaft, in N·m. For the measured servo: what its motor
    makes before the gears take their part."""
    if robot.servos:
        return robot.servos.motor()[robot.ctrl]
    slowing = robot.model.dof_damping[robot.qvel] * robot.data.qvel[robot.qvel]
    return robot.data.actuator_force[robot.ctrl] - slowing


def battery_current(robot: Bob) -> float:
    """A that all servos draw together, with the current going up with the torque."""
    if robot.servos:
        return float(robot.servos.supply_amps)
    force, speed = torque(robot), robot.data.qvel[robot.qvel]
    amps = np.abs(force) / STALL_TORQUE * STALL_CURRENT
    volts = amps * SERVO_VOLTS / STALL_CURRENT
    volts += np.sign(force) * speed * SERVO_VOLTS / NO_LOAD_SPEED
    return float(np.maximum(volts * amps, 0).sum() / BATTERY_VOLTS)


def steps(robot: Bob):
    """One tick, stopping after each step of the simulation."""
    robot.think()
    for _ in range(STEPS_PER_TICK):
        robot.step()
        yield


def clearance(robot: TestBob) -> list[float]:
    """How high the lowest corner of each sole is over the floor, in m."""
    data, corners = robot.data, SOLE_CORNERS + [robot.FEET_FORWARD, 0, 0]
    turns = [data.xmat[foot].reshape(3, 3) for foot in robot.feet]
    return [
        float((data.xpos[foot] + corners @ turn.T)[:, 2].min())
        for foot, turn in zip(robot.feet, turns, strict=True)
    ]


def run_all(job, tries: list, workers: int) -> list:
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(job, tries, chunksize=4))


# --- Walking


def strain(robot: Bob) -> np.ndarray:
    """N·m that the gears of each leg servo carry. Only the measured servo knows."""
    legs = robot.ctrl[[JOINTS.index(joint) for joint in LEGS]]
    return np.abs(robot.servos.load[legs]) if robot.servos else np.zeros(len(LEGS))


def fronts(robot: Bob) -> list[np.ndarray]:
    """Which way is ahead for the body and for the head, in their own axes. Ask while it stands level."""
    mujoco.mj_kinematics(robot.model, robot.data)
    body, head = (robot.data.body(part).xmat.reshape(3, 3) for part in ("base", "head_assembly"))
    return [np.array([1.0, 0, 0]), head.T @ body[:, 0]]


def walk(task) -> dict:
    """Stand for a second, then follow one of COMMANDS. Measured from 2 s to 12 s."""
    setup, name = task
    robot = robot_for(setup)
    robot.reset()
    ahead_of, noses = fronts(robot), []
    torques, amps, pushes, strains = [], [], [], []
    feet, heights, rolls, headings = [], [], [], []
    moved, turned, lean, rubbing = np.zeros(2), 0.0, 1.0, 0
    for i in range(600):
        if i == 50 or (name == "stop and go" and i % 100 == 50):
            robot.drive(*COMMANDS[name])
        elif name == "stop and go" and i % 100 == 0:
            robot.drive()
        before, heading = robot.position, robot.heading
        now = [
            (torque(robot), battery_current(robot), robot.data.qfrc_constraint[2], strain(robot))
            for _ in steps(robot)
        ]
        if robot.fallen:
            return {"fell": (i + 1) * TICK}
        if i < 100:
            continue
        ahead = np.array([np.cos(heading), np.sin(heading)])
        step = (robot.position - before)[:2]
        moved += [step @ ahead, step @ [-ahead[1], ahead[0]]]
        turned += (robot.heading - heading + pi) % (2 * pi) - pi
        lean = min(lean, robot.upright)
        lists = (torques, amps, pushes, strains)
        for all_of, one_of in zip(lists, zip(*now, strict=True), strict=True):
            all_of += one_of
        feet.append(sum(robot.feet_down()))
        heights.append(clearance(robot))
        down = robot.data.body("base").xmat.reshape(3, 3)[2]
        rolls.append(np.arctan2(down[1], down[2]))
        headings.append(robot.heading)
        parts = [robot.data.body(part).xmat.reshape(3, 3) for part in ("base", "head_assembly")]
        noses.append([(part @ front)[2] for part, front in zip(parts, ahead_of, strict=True)])
        contacts = robot.data.contact.geom[: robot.data.ncon]
        rubbing += bool((contacts != robot.floor).all(1).any())
    window = round(0.1 / SIM_DT)
    above = np.array(strains) > 3
    cycle = round(robot.STEP_PERIOD / TICK)
    cycles = np.array(heights[: len(heights) // cycle * cycle]).reshape(-1, cycle, 2)
    headings = np.unwrap(headings)
    course = np.convolve(headings, np.ones(cycle) / cycle, "valid")  # without the steps
    swings = headings[cycle // 2 :][: len(course)] - course
    return {
        "forward": moved[0] / 10,
        "sideways": moved[1] / 10,
        "turn": turned / 10,
        "lean": degrees(acos(min(lean, 1))),
        "roll": degrees(np.subtract(*np.quantile(rolls, (0.95, 0.05)))),
        # How far their fronts point up on average, for a head that looks straight ahead.
        "body up": degrees(np.arcsin(np.mean(noses, 0)[0])),
        "head up": degrees(np.arcsin(np.mean(noses, 0)[1])),
        "swing": degrees(np.subtract(*np.quantile(swings, (0.95, 0.05)))),
        "load": np.sqrt(np.square(torques).mean(0)),
        "amps": np.mean(amps),
        "top amps": np.convolve(amps, np.ones(window) / window, "valid").max(),
        "one foot": np.mean(np.array(feet) == 1),
        "lift": cycles.max(1).mean(0).min() * 1000,
        "knock": np.quantile(pushes, 0.995) / (robot.model.body_mass.sum() * 9.81),
        "strain": np.max(strains),
        "hits": 6 * int((above[1:] & ~above[:-1]).sum()),
        "rubbing": rubbing / len(feet),
        "landings": robot.soles.landings if robot.soles else [],
        "slides": robot.soles.springs.slid[0].mean(0) * 1000 / 11 if robot.soles else None,
    }


def sets_off(task) -> float:
    """How many s it takes for the first 5 cm, 9 if more than 5. It walked ahead before and stood for a moment."""
    setup, name, stood = task
    robot = robot_for(setup)
    robot.reset()
    for i in range(120 + stood):
        robot.drive(0.25 if 20 < i < 120 else 0.0)
        robot.tick()
    start, way = robot.position[:2].copy(), np.array(COMMANDS[name][:2])
    c, s = np.cos(robot.heading), np.sin(robot.heading)
    way = np.array([[c, -s], [s, c]]) @ way / np.linalg.norm(way)
    robot.drive(*COMMANDS[name])
    for i in range(250):
        robot.tick()
        if (robot.position[:2] - start) @ way > 0.05:
            return (i + 1) * TICK
    return 9.0


def survives(task) -> tuple[bool, float]:
    """Shoved while walking slowly, at some moment of a step. And how many mm the feet slip sideways after it."""
    setup, direction, speed, moment = task
    robot = robot_for(setup)
    robot.reset()
    for i in range(60 + moment):
        if i == 30:
            robot.drive(0.15)
        robot.tick()
    robot.shove(speed * np.cos(direction), speed * np.sin(direction))
    before = robot.soles.springs.slid if robot.soles else 0
    for _ in range(150):
        robot.tick()
        if robot.fallen:
            return False, 0.0
    return True, 1000 * (robot.soles.springs.slid - before)[0, :, 1].max() if robot.soles else 0.0


def crosses(task) -> bool:
    """Walks over a floor that isn't flat, starting at some moment, and gets there."""
    setup, speed, nod, angle, moment = task
    robot = robot_for(setup)
    robot.reset()
    for i in range(30 + moment + 600):
        if i >= 30 + moment:
            robot.drive(speed, 0, np.clip(2 * (angle - robot.heading), -0.6, 0.6))
        robot.head_pose[1] = -np.radians(nod) * min(i / 30, 1)
        robot.tick()
        if robot.fallen:
            return False
    return bool(robot.position[0] > 1.5)


def curves(task) -> bool:
    """Walks and turns hard at the same time for 12 s, starting at some moment."""
    setup, speed, turn, moment = task
    robot = robot_for(setup)
    robot.reset()
    for i in range(30 + moment + 600):
        if i == 30 + moment:
            robot.drive(speed, 0, turn)
        robot.tick()
        if robot.fallen:
            return False
    return True


def judge_walk(setup: Setup, rated: float, workers: int, short=False):
    results = run_all(walk, [(setup, name) for name in COMMANDS], workers)
    legs = [joint.removeprefix("left_") for joint in JOINTS if joint.startswith("left_")]
    print("Lean is the most it tips over. Roll and swing: how far the body sways left and right and")
    print("turns around its course with every step. Knock is the hardest push of the floor.")
    print("Gears: the most a leg servo's gears carry, and how often a minute they carry over 3 N·m,")
    print("which wears them out. Only the measured servo tells.")
    print("Heat: torque squared against what a servo can hold for long, averaged. Above 1 is too hot.")
    print(f"{'':14}  forward sideways    turn  lean  roll swing  battery, top  one foot  lift knock  gears, hits  heat of the hotter side")
    print(f"{'':14}      m/s      m/s   rad/s   deg   deg   deg        A             down    mm  x weight  N·m  per min", end="")
    print("".join(f"{joint:>10}" for joint in legs))
    for name, r in zip(COMMANDS, results, strict=True):
        if "fell" in r:
            print(f"{name:14}  FELL after {r['fell']:.1f} s")
            continue
        heat = np.square(r["load"] / rated)
        hotter = [max(heat[JOINTS.index(f"{side}_{j}")] for side in ("left", "right")) for j in legs]
        print(
            f"{name:14} {r['forward']:+8.3f} {r['sideways']:+8.3f} {r['turn']:+7.2f} {r['lean']:5.0f}"
            f" {r['roll']:5.1f} {r['swing']:5.1f} {r['amps']:7.1f} {r['top amps']:5.1f} {r['one foot']:9.0%} {r['lift']:5.0f} {r['knock']:5.1f} {r['strain']:7.1f} {r['hits']:5}   "
            + "".join(f"{h:10.2f}" for h in hotter)
            + (f"   own parts touch {r['rubbing']:.0%} of the time" if r["rubbing"] else "")
        )

    if setup.sole:
        print(f"\n{'Sole ' + setup.sole:14}  landing m/s    at most N   squeezed at one edge, mm   sliding, mm/s")
        print(f"{'':14}  middle, most  middle, most   middle,  95 %,  most      along, across")
        for name, r in zip(COMMANDS, results, strict=True):
            hard = np.array([landing for landing in r.get("landings", []) if landing[2] > 10])
            if len(hard):
                (sinks, deep, push), (along, across) = hard.T, r["slides"]
                print(
                    f"{name:14} {np.median(sinks):7.2f} {max(sinks):5.2f} {np.median(push):7.0f} {max(push):5.0f}"
                    f" {np.median(deep):8.1f} {np.quantile(deep, 0.95):6.1f} {max(deep):6.1f} {along:10.0f} {across:7.0f}"
                )

    tries = list(product([setup], np.arange(8) * pi / 4, SHOVES, range(0, 27, 3)))
    stood, slips, sideways = Counter(), [], Counter()
    for (_, way, speed, _), (ok, slip) in zip(tries, run_all(survives, tries, workers), strict=True):
        stood[speed] += ok
        if abs(np.sin(way)) > 0.9:
            sideways[ok] += 1
            slips += [slip] if ok else []
    each = len(tries) // len(SHOVES)
    print(f"\nShoves survived: {sum(stood.values())} of {len(tries)}  (", end="")
    print(", ".join(f"{speed} m/s: {stood[speed]} of {each}" for speed in SHOVES) + ")")
    print(f"From the side: {sideways[True]} of {sideways.total()}", end="")
    print(f". After those the feet slip sideways by {np.median(slips):.0f} mm, {max(slips):.0f} at most" if setup.sole else "")

    if short:
        return
    starts = list(product((-0.2, 0, 0.2), range(0, 32, 4)))
    ways = [(floor, 0.25, 0) for floor in FLOORS] + RUGS_FASTER
    tries = [(replace(setup, floor=f), v, nod, *start) for f, v, nod in ways for start in starts]
    done = np.reshape(run_all(crosses, tries, workers), (len(ways), len(starts))).sum(1)
    print(f"Crossed, of {len(starts)} tries each:")
    for ((kind, mm), speed, nod), count in zip(ways, done, strict=True):
        print(f"  {kind} {mm} mm at {speed} m/s" + (f", nose {nod} degrees down" if nod else ""), count)

    starts = list(product((-1.2, 1.2), range(0, 32, 4)))
    tries = [(setup, speed, *start) for speed in FAST for start in starts]
    done = np.reshape(run_all(curves, tries, workers), (len(FAST), len(starts))).sum(1)
    print(f"Still up after 12 s of turning at 1.2 rad/s, of {len(starts)}: ", end="")
    print(", ".join(f"{speed} m/s: {count}" for speed, count in zip(FAST, done, strict=True)))


# --- Getting up


def side_down(robot: Bob) -> str:
    x, y, z = -robot.data.body("base").xmat[6:]
    tests = zip(SIDES, (z < -0.7, x < -0.7, x > 0.7, y > 0.7, y < -0.7), strict=False)
    return next((side for side, yes in tests if yes), "between")


def drop(robot: Bob, rng: np.random.Generator):
    """Let go of it in a random pose, with the servos holding on."""
    robot.reset()
    data = robot.data
    data.qpos[2] = 0.35
    turn = rng.normal(size=4)
    data.qpos[3:7] = turn / np.linalg.norm(turn)
    mujoco.mj_forward(robot.model, data)
    data.ctrl[robot.ctrl] = rng.uniform(robot.low, robot.high)
    for _ in range(round(2 / SIM_DT)):
        robot.step()
    robot.start("lying")
    robot.targets = data.ctrl[robot.ctrl].copy()


def knock_over(robot: Bob, rng: np.random.Generator) -> bool:
    """Shove it hard while it walks. False if it just won't fall."""
    for _ in range(20):
        robot.reset()
        robot.drive(*(rng.uniform(-1, 1, 3) * Bob.TOP_SPEED))
        for _ in range(int(rng.uniform(50, 150))):
            robot.tick()
        direction, speed = rng.uniform(0, 2 * pi), rng.uniform(0.8, 1.6)
        robot.shove(speed * np.cos(direction), speed * np.sin(direction))
        for _ in range(75):
            robot.tick()
            if robot.doing != "walking":
                return True
    return False


class HardBob(TestBob):
    """Never the same robot twice: other weights, servos, floor grip, delays and noisy sensors."""

    late = 0  # simulation steps before a servo hears its new target
    noise = None

    def harden(self, rng: np.random.Generator):
        model = self.model
        kept = ["body_mass", "body_inertia", "body_ipos"]
        kept += ["actuator_forcerange", "actuator_gainprm", "actuator_biasprm"]
        if not hasattr(self, "original"):
            self.original = {name: getattr(model, name).copy() for name in kept}
        for name, values in self.original.items():
            getattr(model, name)[:] = values
        scale = np.exp(rng.uniform(-0.1, 0.16, model.nbody))
        model.body_mass[:] *= scale
        model.body_inertia[:] *= scale[:, None]
        model.body_ipos[model.body("trunk_assembly").id] += rng.uniform(-1, 1, 3) * [0.02, 0.013, 0.016]
        model.actuator_forcerange[:] *= rng.uniform(0.85, 1.05)
        self.full_force = model.actuator_forcerange.copy()
        stiffness = rng.uniform(0.85, 1.15, model.nu)
        model.actuator_gainprm[:, 0] *= stiffness
        model.actuator_biasprm[:, 1] *= stiffness
        if self.servos:  # it works out the settings above by itself, from these
            servos = self.servos
            servos.battery = Battery(rng.uniform(9.9, 12.6), rng.uniform(0.15, 0.3))
            servos.stiff = rng.uniform(0.92, 1.08, model.nu)
            servos.rough = rng.uniform(0.7, 1.4) * rng.uniform(0.85, 1.15, model.nu)
        model.geom("floor").friction[0] = rng.uniform(0.35, 1.0)
        mujoco.mj_setConst(model, self.data)
        self.late = int(rng.integers(0, 11))
        self.noise, self.bias = rng, rng.uniform(-0.03, 0.03, len(JOINTS))

    def sense(self) -> list[np.ndarray]:
        felt = super().sense()
        if self.noise:
            for part, most in zip(felt, (0.15, 0.05, 0.015, 0.6), strict=True):
                part += self.noise.uniform(-most, most, len(part))
            felt[2] += self.bias
        return felt


def floor_forces(robot: Bob) -> dict[tuple[str, str], float]:
    """N on each part that touches the floor, by (link, part)."""
    model, data, force, found = robot.model, robot.data, np.zeros(6), Counter()
    for i in range(data.ncon):
        pair = data.contact[i].geom
        if robot.floor in pair:
            geom = pair[0] if pair[1] == robot.floor else pair[1]
            body, mesh = model.geom_bodyid[geom], model.geom_dataid[geom]
            link = model.body(model.body_weldid[body]).name
            part = model.mesh(mesh).name if mesh >= 0 else model.body(body).name
            mujoco.mj_contactForce(model, data, i, force)
            found[link, part] += force[0]
    return found


def get_up(task) -> dict | None:
    """Put it on the floor, wait until it walks again, then see if it can walk off."""
    setup, how, seed, hard = task
    robot = robot_for(setup)
    rng = np.random.default_rng(seed)
    if hard:
        robot.__class__ = HardBob
        robot.harden(rng)
    if how == "drop":
        drop(robot, rng)
    elif not knock_over(robot, rng):
        return None

    result = {"how": how, "side": None, "time": None, "again": False}
    time, began, torques, parts, floor, pushing = 0.0, 0.0, [], Counter(), 0.0, 0
    while robot.doing != "walking" and time < 12:
        rising = robot.doing == "getting up"
        if rising and result["side"] is None:
            result["side"], began = side_down(robot), time
        old = robot.data.ctrl.copy()
        robot.think()
        new = robot.data.ctrl.copy()
        for k in range(STEPS_PER_TICK):
            robot.data.ctrl[:] = old if k < getattr(robot, "late", 0) else new
            robot.step()
            if rising:
                forces = floor_forces(robot)
                floor = max(floor, sum(forces.values()))
                on_head = {part: f for (link, part), f in forces.items() if link == "head_assembly"}
                parts["head"] = max(parts["head"], sum(on_head.values()))
                pushing += parts["head"] > 0 and sum(on_head.values()) > 5
                for part, newtons in on_head.items():
                    parts[part] = max(parts[part], newtons)
        robot.data.ctrl[:] = new
        time += TICK
        result["again"] |= robot.doing == "getting up" and robot.time > robot.STUCK - TICK / 2
        if rising:
            torques.append(torque(robot))
    result["side"] = result["side"] or side_down(robot)
    result |= {"head": parts.pop("head", 0.0), "head parts": dict(parts), "floor": floor}
    result |= {"pushing": pushing * SIM_DT}
    result["load"] = np.sqrt(np.square(torques).mean(0)) if torques else np.zeros(len(JOINTS))
    if robot.doing != "walking":
        return result

    result["time"] = time - began
    robot.command[:] = 0
    for _ in range(50):
        robot.tick()
    start, heading = robot.position, robot.heading
    robot.drive(forward=0.25)
    stayed_up = True
    for _ in range(200):
        robot.tick()
        stayed_up &= robot.doing == "walking"
    moved = robot.position - start
    ahead = moved[0] * np.cos(heading) + moved[1] * np.sin(heading)
    result["walks off"] = bool(stayed_up and ahead > 0.5)
    return result


def judge_getup(setup: Setup, rated: float, tries: int, seed: int, hard: bool, workers: int):
    half = tries // 2
    tasks = [(setup, "drop", seed + i, hard) for i in range(half)]
    tasks += [(setup, "shove", seed + 10_000 + i, hard) for i in range(tries - half)]
    results = [r for r in run_all(get_up, tasks, workers) if r]
    print(f"{'lands on':9} tries  got up  walks off    time s     head on floor N  hottest servo")
    print(f"{'':9}                        middle, most    middle, most    x its limit, middle")
    for side in [*SIDES, "all"]:
        some = [r for r in results if side in ("all", r["side"])]
        up = [r for r in some if r["time"] is not None]
        if not some:
            continue
        line = f"{side:9} {len(some):5} {len(up):7} {sum(r['walks off'] for r in up):10}"
        if up:
            times, heads = [r["time"] for r in up], [r["head"] for r in up]
            hot = np.median([r["load"].max() for r in up]) / rated
            line += f" {np.median(times):7.2f} {max(times):5.2f} {np.median(heads):9.0f} {max(heads):5.0f}"
            line += f" {hot:12.2f}"
        print(line)
    print(f"Needed another go: {sum(r['again'] for r in results)}")
    print(f"Hardest hit on the floor, all parts together: {max(r['floor'] for r in results):.0f} N")
    used = [r["pushing"] for r in results if r["head"] > 5]
    if used:
        print(f"Pushed with its head in {len(used)} tries, for {np.median(used):.2f} s (middle)")
    parts = defaultdict(list)
    for r in results:
        for part, newtons in r["head parts"].items():
            parts[part].append(newtons)
    for part, forces in sorted(parts.items(), key=lambda item: -max(item[1])):
        print(f"  {part:18} touched the floor in {len(forces):4} tries, up to {max(forces):4.0f} N")


# --- Standing


def judge_stand(setup: Setup, rated: float):
    """How much each leg servo has to hold, from nearly straight legs to deeply bent ones."""
    model = robot_for(setup).model
    data = mujoco.MjData(model)
    base = model.body("base").id
    feet = [model.body(name).id for name in ("foot_assembly", "foot_assembly_2")]
    weight = model.body_subtreemass[base] * 9.81

    def soles():
        sole = SOLE + [setup.foot / 1000, 0, 0]
        return [data.xpos[foot] + data.xmat[foot].reshape(3, 3) @ sole for foot in feet]

    def pose(knee, hip):
        """Feet flat. Returns how far the robot's middle is ahead of the middle of its soles."""
        data.qpos[:] = 0
        data.qpos[3] = 1
        for side, sign in (("left", 1), ("right", -1)):
            data.joint(f"{side}_hip_pitch").qpos[0] = sign * hip
            data.joint(f"{side}_knee").qpos[0] = knee
            data.joint(f"{side}_ankle").qpos[0] = -hip - knee
        mujoco.mj_forward(model, data)
        return data.subtree_com[base][0] - np.mean(soles(), 0)[0]

    legs = ["left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle"]
    print("Servo load standing still, x its limit. The walk stands with the knees at", end=" ")
    print(f"{STAND['left_knee']:.2f} rad.\n")
    print(f"{'knee':>5}{'hip':>7}{'ankle':>7}{'height':>8}   on two feet / on the left foot only")
    print(f"{'rad':>5}{'rad':>7}{'rad':>7}{'mm':>8}   " + "".join(f"{j[5:]:>14}" for j in legs))
    for knee in (0.6, 0.8, 1.0, 1.2, 1.4):
        low, high = -knee, 0.0  # rad, the hip: too far forward, too far back
        at_low = np.sign(pose(knee, low))
        for _ in range(30):
            hip = (low + high) / 2
            low, high = (hip, high) if np.sign(pose(knee, hip)) == at_low else (low, hip)
        loads = []
        for share in ((0.5, 0.5), (1.0, 0.0)):
            hold = data.qfrc_bias.copy()
            for foot, sole, part in zip(feet, soles(), share, strict=True):
                push = np.zeros((3, model.nv))
                mujoco.mj_jac(model, data, push, None, sole, foot)
                hold -= push.T @ [0, 0, weight * part]
            loads.append([abs(hold[model.joint(j).dofadr[0]]) / rated for j in legs])
        height = -min(sole[2] for sole in soles()) * 1000
        print(f"{knee:5.2f}{hip:7.2f}{-hip - knee:7.2f}{height:8.0f}   ", end="")
        print("".join(f"{two:7.2f} /{one:5.2f}" for two, one in zip(*loads, strict=True)))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("what", choices=["walk", "getup", "stand"])
    parser.add_argument("policy", nargs="?", help="an .onnx file instead of the one in this folder")
    parser.add_argument("--stall", type=float, help="servo stall torque, N·m")
    parser.add_argument("--no-load", type=float, help="servo speed without load, rad/s")
    parser.add_argument("--rated", type=float, help="torque a servo can hold for long, N·m")
    parser.add_argument("--heavier", type=float, default=0, help="percent to add to the shells")
    parser.add_argument("--head", type=float, default=0, help="grams the head is heavier than drawn")
    parser.add_argument("--foot", type=float, default=0, help="mm the feet sit further forward than drawn")
    parser.add_argument("--inertia", type=float, default=0, help="percent to add to the servos' own")
    parser.add_argument("--weight", type=float, default=0, help="percent to add to all of it")
    parser.add_argument("--grip", type=float, help="floor grip, 0.6 if left out")
    parser.add_argument("--limit", type=float, help="percent of its force a servo may use, 80 if left out")
    parser.add_argument("--getup-limit", type=float, help="the same until it stands again, 60 if left out")
    parser.add_argument("--delay", type=float, default=0, help="ms until it feels something")
    parser.add_argument("--still-neck", action="store_true", help="don't let the neck counter the sway")
    parser.add_argument("--period", type=float, help="s for a left and a right step, as in training")
    parser.add_argument("--servo", choices=["datasheet", "measured"], help="which model of the servo")
    parser.add_argument("--volts", type=float, help="of the battery without load, 11.1 if left out")
    parser.add_argument("--p", type=int, help="the legs' position gain in the servos, register 21")
    parser.add_argument("--hard-floor", type=float, help="s the floor takes to stop a foot, 0.02 if left out")
    parser.add_argument("--sole", choices=list(SOLES), help="stand on springs like this version of the sole")
    parser.add_argument("--sole-stiffness", type=float, default=1, help="times the calculated one")
    parser.add_argument("--sole-damping", type=float, default=1, help="times the guessed one")
    parser.add_argument("--friction", type=float, default=1, help="times the friction of the measured servo")
    parser.add_argument("--short", action="store_true", help="only speeds, gears, landings and shoves")
    parser.add_argument("--tries", type=int, default=120, help="how many get-ups")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--hard", action="store_true", help="get-ups with a different robot each try")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()

    walk_file, getup_file = str(WALK), None
    if args.what == "walk":
        walk_file = args.policy or walk_file
    elif args.what == "getup":
        getup_file = args.policy or str(GETUP)
    setup = Setup(
        walk_file,
        getup_file,
        stall=args.stall,
        no_load=args.no_load,
        heavier=args.heavier,
        head=args.head,
        foot=args.foot,
        inertia=args.inertia,
        grip=args.grip,
        limit=args.limit,
        getup_limit=args.getup_limit,
        weight=args.weight,
        delay=args.delay,
        level=None if args.still_neck else Bob.LEVEL,
        period=args.period,
        servo=args.servo,
        volts=args.volts,
        p=args.p,
        friction=args.friction,
        hard=args.hard_floor,
        sole=args.sole,
        sole_stiffness=args.sole_stiffness,
        sole_damping=args.sole_damping,
    )
    servo = our_robot()["servo"]
    if (setup.servo or servo["model"]) == "measured":
        real = Servo(**servo.get("measured", {}))
        rated = real.rated_amps * real.kt  # torque() is the motor's, so this makes it the current
    else:
        rated = args.rated or servo["rated_torque"]
    if args.what == "walk":
        judge_walk(setup, rated, args.jobs, args.short)
    elif args.what == "getup":
        judge_getup(setup, rated, args.tries, args.seed, args.hard, args.jobs)
    else:
        judge_stand(setup, rated)


if __name__ == "__main__":
    main()
