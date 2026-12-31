"""What he does with his joints: standing and walking, sitting, letting go in a fall, getting up again.

The real robot and the simulator run the very same lines, 50 times a second. This file knows nothing about either: it
gets how the body turns, which way is down, and where the joints are, and says where every joint should go and how
hard it may push. training/sim.py puts it into the simulated robot (Bob), hardware.py into the real one.
"""

import math
import tomllib
from pathlib import Path

import numpy as np
import onnxruntime as ort

from course import Course
from dozing import Dozing
from falling import Falling
from servo_watch import EASY, SLOWLY, Do, ServoWatch
from steady import Plain, Settings, Steady

TICK = 0.02  # s
WALK, GETUP = (Path(__file__).parent.parent / "training" / f"{name}.onnx" for name in ("walk", "getup"))

MAP = tomllib.loads((Path(__file__).parent / "joints.toml").read_text(encoding="utf-8"))["joints"]

# In the order the trained walk expects
JOINTS = [
    *("left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle"),
    *("neck_pitch", "head_pitch", "head_yaw", "head_roll"),
    *("right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle"),
]

# Our own walk, trained in training/learn/. It moves the legs and leaves the head to us. It stands
# taller than the stock robot, which is easier on the knees.
HEAD = ["neck_pitch", "head_pitch", "head_yaw", "head_roll"]
LEGS = [joint for joint in JOINTS if joint not in HEAD]
STAND = {joint: MAP[joint]["stand"] for joint in LEGS}  # rad
STEP_PERIOD = 0.5  # s for one left and one right step

GETUP_SCALE = 0.5  # rad the get-up policy moves a joint by for an output of 1

# How far each joint of our body turns before its own parts are in the way, measured on the
# 3D shapes. The stock robot's limits are wider. Up to there, parts can also bump into each
# other (SOLID in training/sim.py). The links left out overlap at the joints.
LIMITS = {joint: (MAP[joint]["least"], MAP[joint]["most"]) for joint in JOINTS}  # rad
# Turned together, the joints of a leg must stop earlier, or the leg gets within 3 mm of the body
# (hardware/model/leg_room.py measures it). In degrees:
#   a foot may turn up to 24, less what the leg leans out,
#   and outward up to 65, less what the thigh is swung back,
#   and knee and ankle together may bend up to 104, or the toes press into the belly.
TURN_AND_LEAN, TURN_AND_SWING, KNEE_AND_ANKLE = 24, 65, 104


MOST_TURN = math.degrees(LIMITS["left_hip_yaw"][1])
LEG = [[JOINTS.index(f"{side}_{joint}") for joint in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")] for side in ("left", "right")]


def most_turn(lean_out: float, back: float) -> tuple[float, float]:
    """How far a foot may turn in and out, in degrees, for a lean and a swing of the leg."""
    most = min(max(TURN_AND_LEAN - max(lean_out, 0.0), 0.0), MOST_TURN)
    return most, min(max(TURN_AND_SWING - max(back, 0.0), 0.0), most)


def keep_head(neck, nod, tilt):
    """The nod, in rad, that keeps the head's shell off the neck, for angles as numpy or torch.

    The rule and its measurements are in hardware/body/README.md."""
    tilt = abs(tilt)
    nod = nod.clip(tilt - np.radians(60), np.radians(60) - tilt)
    return (neck + nod).clip(2 * tilt - np.radians(55), np.radians(30) - tilt / 2) - neck


def rein_in(targets: np.ndarray, angles: np.ndarray | None = None) -> np.ndarray:
    """Servo targets that keep to the rules above, in rad. angles: where the joints are now."""
    kept = targets.tolist()
    for (turn, lean, swing, knee, ankle), sign in zip(LEG, (1, -1)):  # the right hip's joints count the other way
        toe_in, toe_out = most_turn(math.degrees(-sign * kept[lean]), math.degrees(-sign * kept[swing]))
        kept[turn] = sign * min(max(sign * kept[turn], -math.radians(toe_in)), math.radians(toe_out))
        bent = kept[knee] if angles is None else max(kept[knee], float(angles[knee]))
        bent = min(bent, LIMITS[JOINTS[knee]][1])
        kept[ankle] = min(kept[ankle], math.radians(KNEE_AND_ANKLE) - bent)
    return np.array(kept)


def load_policy(path: Path) -> ort.InferenceSession:
    """On one thread. With more, they keep whole processor cores busy waiting for each other."""
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    return ort.InferenceSession(str(path), options)


class Mind:
    """One robot's. The body it sits in gives it sense(), and does what targets and share say."""

    TOP_SPEED = np.array([0.5, 0.15, 1.2])
    STUCK = 5.0  # s, then it lets itself drop and tries again
    CALM = 0.5  # rad/s, turning slower than this counts as holding still
    CLOSE = 0.2  # rad, how near the walk's stance every joint must be to walk on
    LEVEL = Settings()  # how the neck counters the body's sway while walking, None: not at all
    ROOM = np.radians(3)  # it aims no nearer than this to a joint's end stop
    HOLD_COURSE = True  # keeps to the direction it is told, see course.py
    LET_GO = True  # takes the force out of its servos in a fall, see falling.py
    DOZES = True  # his legs hold still while nobody wants anything, see dozing.py
    ACTION_SCALE = 0.25
    STEP_PERIOD = STEP_PERIOD
    MEMORY = 4  # how many past ticks the policies see, now included
    CROUCH = {"hip_pitch": 0.74, "knee": 1.48, "ankle": -0.78}  # rad, where he rests: 25 mm lower, just as steady
    CROUCHES_IN = 2.0  # s
    GETUP_FORCE = 0.75  # of the most force the servos may use, so 60 % of what they have, to go easy on the battery

    def __init__(self, policy: Path = WALK, getup: Path | None = GETUP):
        """getup: None leaves it lying there after a fall."""
        self.legs = np.array([JOINTS.index(joint) for joint in LEGS])
        self.head = np.array([JOINTS.index(joint) for joint in HEAD])
        self.low, self.high = np.array([LIMITS[joint] for joint in JOINTS]).T
        self.policy = load_policy(policy)
        self.getup = load_policy(getup) if getup else None
        self.fall = Falling()

    def begin(self):
        """Standing, with nothing wrong and nothing to do."""
        self.stand = np.array([STAND.get(joint, 0.0) for joint in JOINTS])
        self.command = np.zeros(3)  # forward, sideways, turn
        self.hold = False  # True keeps it from getting up, even halfway
        self.rest = False  # True lets it crouch and hold still, once it stands, until it is False again
        self.quiet = 0.0  # s since somebody wanted it to walk
        self.crouch = self.stand.copy()
        for joint, angle in self.CROUCH.items():
            for side in ("left", "right"):
                away = -1 if (side, joint) == ("left", "hip_pitch") else 1
                self.crouch[JOINTS.index(f"{side}_{joint}")] = away * angle
        self.limp = False  # True takes the force out of all its servos until it is False again
        self.strength = 1.0  # share of its usual force, or one for each. It only gets up with all
        self.slowly = np.inf  # rad/s, no goal moves faster than this until it stands again
        self.easy = {}  # the same for single joints, by their place in JOINTS
        self.instead = {}  # rad, goals for single joints whatever it wants to do with them
        self.hung = False  # True while it hangs on a strap: it moves slowly into its stance instead of getting up
        self.targets = self.stand.copy()  # rad, where every joint should go
        self.start("walking")

    # --- What the body it sits in has to give

    def sense(self) -> list[np.ndarray]:
        """How it turns (rad/s), which way is down, and the angle and speed of every joint."""
        raise NotImplementedError

    def surely(self) -> tuple[np.ndarray, np.ndarray]:
        """How it turns, and the angle of every joint, for deciding what to do. The simulator knows better than its sensors."""
        turning, _, angles, _ = self.sense()
        return turning, angles

    @property
    def upright(self) -> float:
        """1 when standing straight, 0 on its side, -1 upside down."""
        return -float(self.sense()[1][2])

    @property
    def fallen(self) -> bool:
        return self.upright < 0.5

    # --- What it wants

    @property
    def effort(self) -> float:
        """How hard the servos may push for what it is doing. In a fall not at all: then the motors only brake."""
        return {"walking": 1.0, "sitting": 1.0, "falling": 0.0}.get(self.doing, self.GETUP_FORCE)

    @property
    def share(self) -> np.ndarray:
        """The same for each servo, and with what ServoWatch allows. 0 while limp."""
        return np.zeros(len(JOINTS)) if self.limp else self.effort * self.strength * np.ones(len(JOINTS))

    @property
    def down(self) -> bool:
        """Fallen, sitting, or not done getting up."""
        return self.fallen or self.doing != "walking"

    def drive(self, forward=0.0, sideways=0.0, turn=0.0):
        self.command[:] = np.clip([forward, sideways, turn], -self.TOP_SPEED, self.TOP_SPEED)

    def obey(self, do: Do):
        """What ServoWatch wants comes first."""
        if self.limp and "hold" in do.send:
            self.limp = False
            self.start("lying")  # it stays the way it lies, and gets up once it has all its force
            self.targets = np.array([do.hold[joint] for joint in JOINTS])
            self.slowly = SLOWLY
        elif not do.force:
            self.limp = True
        self.strength = np.full(len(JOINTS), do.force)
        self.instead = {i: self.instead.get(i, self.targets[i]) for i in map(JOINTS.index, do.still)}
        self.easy = {JOINTS.index(joint): EASY[0] for joint in do.easy}
        if do.apart:
            joint = JOINTS.index(do.apart.joint)
            self.strength[joint] = do.apart.force
            if do.apart.hold is not None:
                self.instead[joint] = do.apart.hold
        if do.stay:
            self.drive()

    def start(self, doing: str):
        """Walking (or standing), sitting, falling, lying still after a fall, or getting up."""
        self.doing = doing
        self.fall.reset()
        self.head_pose = np.zeros(4)  # in the order of HEAD, ours to set while walking
        self.action = np.zeros(len(LEGS) if doing == "walking" else len(JOINTS))
        self.time = 0.0
        self.steady = 0.0  # s
        self.sunk = 0.0  # how far down it is while sitting, up to 1
        self.seen = None
        self.leveler = Steady(self.LEVEL, Plain) if self.LEVEL else None
        self.course = Course()
        self.dozing = Dozing()

    def observe(self) -> np.ndarray:
        walking = self.doing == "walking"
        joints = self.legs if walking else slice(None)
        turning, down, angles, speeds = self.sense()
        now = [turning, down, (angles - self.stand)[joints], speeds[joints], self.action]
        if walking:
            moving = np.linalg.norm(self.command[:2]) > 0.03 or abs(self.command[2]) > 0.1
            phase = 2 * np.pi * self.time / self.STEP_PERIOD
            clock = np.array([np.sin(phase), np.cos(phase)]) * moving
            command = self.command.copy()
            if moving and self.HOLD_COURSE:
                command[2] = self.course.step(command[2], turning[2])
            else:
                self.course = Course()
            now += [command, self.head_pose, clock]
        now = [np.array(part, dtype=np.float32) for part in now]
        self.seen = (self.seen or [now] * self.MEMORY)[1:] + [now]
        return np.concatenate([part for each in zip(*self.seen, strict=True) for part in each])

    def in_stance(self) -> bool:
        return bool(np.abs(self.targets - self.stand)[self.legs].max() < 0.02)

    def keep_off_the_stops(self, targets: np.ndarray) -> np.ndarray:
        """Without this it slams its joints into them while it tries to catch itself."""
        return np.clip(targets, self.low + self.ROOM, self.high - self.ROOM)

    def think(self):
        """Run the right policy once and move the servo targets."""
        if self.getup:
            self.choose()
        before = self.targets
        if self.doing == "walking":
            self.slowly = np.inf
            seen = self.observe()
            still = self.doze() if self.DOZES else None
            if still is None:
                self.action = self.policy.run(None, {"obs": seen[None]})[0][0]
            self.targets = self.stand.copy()
            self.targets[self.legs] += self.ACTION_SCALE * self.action
            self.targets = self.keep_off_the_stops(self.targets)
            if still is not None:
                self.targets[self.legs] = still
            self.targets[self.head] = self.head_pose
            if self.leveler:
                turning, down = self.seen[-1][:2]
                self.targets[self.head] = self.leveler.step(
                    self.head_pose, down, turning, self.command[2]
                )
        elif self.doing == "getting up":
            self.action = self.getup.run(None, {"obs": self.observe()[None]})[0][0]
            self.targets = self.keep_off_the_stops(self.stand + GETUP_SCALE * self.action)
            step = self.slowly * TICK
            self.targets = np.clip(self.targets, before - step, before + step)
        elif self.doing == "sitting":
            step = TICK / self.CROUCHES_IN
            self.sunk = float(np.clip(self.sunk + (step if self.rest else -step), 0.0, 1.0))
            goal = self.stand + (self.crouch - self.stand) * (0.5 - 0.5 * np.cos(np.pi * self.sunk))
            step = (0.5 if self.hung else 1.0) * TICK
            self.targets = np.clip(goal, before - step, before + step)
        for joint, slowly in self.easy.items():
            step = slowly * TICK
            self.targets[joint] = np.clip(self.targets[joint], before[joint] - step, before[joint] + step)
        if self.doing in ("walking", "getting up"):
            self.targets = rein_in(self.targets, self.surely()[1])
            neck, nod, _, tilt = self.head
            self.targets[nod] = keep_head(*self.targets[[neck, nod, tilt]])
        for joint, goal in self.instead.items():
            self.targets[joint] = goal
        self.time += TICK

    def doze(self) -> np.ndarray | None:
        """Goals for his legs while they hold still. None: the walk has them."""
        wanted = np.abs(self.command).max() > 0 or self.rest
        well = not self.instead and not self.easy and np.min(self.strength) >= 1
        turning, down, angles, _ = self.sense()
        return self.dozing.step(well and not wanted, down, turning, angles[self.legs], self.head_pose, self.targets[self.legs])

    def choose(self):
        """In a fall: let go until it has come to rest, hold still, get up, then walk on."""
        self.quiet = self.quiet + TICK if np.abs(self.command).max() < 0.03 else 0.0
        turning, angles = self.surely()
        turning = np.linalg.norm(turning)
        if self.limp:
            if self.doing != "falling":
                self.start("falling")
            self.steady = 0.0
        elif self.doing in ("walking", "sitting") and self.LET_GO:
            spin, down, *_ = self.sense()
            if self.fall.step(down, spin) or self.fallen:
                self.start("falling")
            elif self.doing == "walking" and self.rest and self.quiet > 1.0:
                self.start("sitting")
            elif self.doing == "sitting" and not self.rest and self.sunk == 0 and self.in_stance():
                self.start("walking")
        elif self.doing == "falling":
            self.steady = self.steady + TICK if turning < self.CALM else 0.0
            if self.steady > 0.1 or self.time > 1.5:
                self.start("lying")
                self.targets = np.clip(angles, self.low, self.high)
        elif self.doing == "walking" and self.fallen:
            self.start("lying")
            self.targets = np.clip(angles, self.low, self.high)
        elif self.hold and self.doing != "walking":
            if self.doing == "getting up":
                self.start("lying")
                self.targets = np.clip(angles, self.low, self.high)
        elif self.doing == "lying":
            self.steady = self.steady + TICK if turning < self.CALM else 0.0
            rested = min(self.steady, self.time - 0.3) > 0.2 or self.time > 1.5
            if rested and np.min(self.strength) >= 1:
                self.start("sitting" if self.hung else "getting up")
        elif self.doing == "getting up":
            standing = self.upright > 0.98 and np.abs(angles - self.stand).max() < self.CLOSE
            self.steady = self.steady + TICK if standing and turning < self.CALM else 0.0
            if self.steady > 0.4:
                self.start("walking")
            elif self.time > self.STUCK:
                self.start("lying")
                self.targets = self.stand.copy()


class Commanded:
    """What control.py may ask for, the same for the real and the simulated robot."""

    mind: Mind
    watch: ServoWatch

    @property
    def doing(self) -> str:
        """In the words of robot.State."""
        mind = self.mind
        if mind.doing == "getting up":
            return "getting up"
        if mind.doing == "sitting" and not mind.fallen:
            return "sitting"
        if mind.down:
            return "fallen"
        return "walking" if np.abs(mind.command).max() > 0.03 else "standing"

    def drive(self, forward: float, left: float, turn_left: float):
        if self.mind.hold:  # after a stop, so somebody had a look
            self.watch.try_again()
        self.mind.hold = self.mind.rest = False
        self.mind.drive(forward, left, turn_left)

    def look(self, up: float, left: float):
        if not self.mind.down:
            self.mind.head_pose[1:3] = up, left

    def stop(self):
        self.mind.drive()
        self.mind.hold = True

    def sit(self):
        self.stop()
        self.mind.rest = True

    def let_go(self):
        self.stop()
        self.watch.give_up()
