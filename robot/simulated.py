"""The robot in simulation, in a small living room. It stands in for the real one."""

import math
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

sys.path.append(str(Path(__file__).parent.parent / "training"))
from rooms import stand_at
from sensors import World, mount
from servo import Battery
from sim import JOINTS, LIMITS, STEPS_PER_TICK, TICK, Bob, build_model, our_robot, place_on

import room
from care import volts_at
from robot import Reading, Said, State
from senses import Senses
from servo_watch import EASY, PLUGS, SLOWLY, Do, Heard, ServoWatch

PICTURE = (960, 720)
PICTURES_PER_SECOND = 30
IN_FRONT = (0.5, 0.5, -0.5, -0.5)  # turns MuJoCo's cameras, which look down, to look ahead

# Made up, so there is something to show. Heat goes with the square of the torque, and the
# servos are taken to reach 65 °C at the torque they can hold for long.
ROOM_TEMPERATURE, WARM = 22.0, 65.0  # °C
HEATS_UP_IN = 240.0  # s
BATTERY = 38.9 * 3600  # J, three 3.5 Ah cells in a row
ELECTRONICS = 6.0  # W
FULL = 12.6  # V
WATTS_PER_TORQUE = 2.0  # W for each (N·m)², in every servo
WARMER = 8.0  # °C for each W of heat, only for the measured servo. Between 6 and 11 on other people's


class PretendBoard:
    """The servos' plugs and power, and that they forget their settings without it. How the real
    board behaves is in power_board.toml."""

    RISES = 0.2  # s from the first message until the servos have power
    HOLDS = 0.5  # s without a message until it takes the power away. The real one: 0.3 to 0.65

    def __init__(self):
        self.pulled: set[str] = set()  # plugs from PLUGS, or single joints
        self.battery = True
        self.on_for, self.quiet = self.RISES, 0.0
        self.settled = np.ones(len(JOINTS), bool)
        self.lost = {}  # V that single joints get less than the others, from a bad plug
        self.through_data = False  # a servo without its 12 V still answers. Nobody knows yet whether real ones do

    @property
    def live(self) -> np.ndarray:
        """Which servos have power."""
        without = {joint for name in self.pulled for joint in PLUGS.get(name, [name])}
        there = np.array([joint not in without for joint in JOINTS])
        return there & (self.battery and self.on_for >= self.RISES)

    def wait(self, message: bool = False):
        """A tick goes by, with a message to the servos or without."""
        self.quiet = 0.0 if message else self.quiet + TICK
        self.on_for = self.on_for + TICK if self.battery and self.quiet <= self.HOLDS else 0.0
        self.settled &= self.live

    def round(self, do: Do, watch: ServoWatch, now: float, angles: np.ndarray, volts: float, **more) -> Heard:
        """Does what it is told, and answers. volts: what the battery gives. more: for Heard."""
        do = do if do.send and watch.may_send(now) else Do(switch=False)
        self.wait(message=bool(do.send))
        live = self.live
        asked = np.full(len(JOINTS), "settings" in do.send)
        if do.apart and do.apart.settings:
            asked[JOINTS.index(do.apart.joint)] = True
        self.settled |= asked & live
        answers = (live | self.through_data) & ("read" in do.send)
        volts = np.where(live, volts - np.array([self.lost.get(joint, 0.0) for joint in JOINTS]), 4.8)
        return Heard(
            powered=self.battery and self.on_for >= self.RISES,
            angles={j: float(angle) if on else None for j, angle, on in zip(JOINTS, angles, answers, strict=True)},
            volts={j: round(float(v), 1) if on else None for j, v, on in zip(JOINTS, volts, answers, strict=True)},
            settled=bool(asked.any() and self.settled[asked].all()),
            **more,
        )


class Wired(Bob):
    """Bob with plugs that can come off. He only knows what his servos answer."""

    def __init__(self, *args, **more):
        self.board = PretendBoard()
        self.watch = ServoWatch({joint: LIMITS[joint] for joint in JOINTS})
        self.watch.already_awake()
        self.do = Do(send=("goals", "read"), force=1.0, ready=True)
        self.clock = 0.0
        self.hangs = 0.0  # s that his program still hangs. Set it to see what he does
        super().__init__(*args, **more)

    def reset(self):
        self.silent = np.zeros(len(JOINTS), bool)
        self.last = None
        super().reset()

    def sense(self):
        turning, down, angles, speeds = super().sense()
        if self.last is not None and self.silent.any():  # the last it heard, and no movement
            angles, speeds = angles.copy(), speeds.copy()
            angles[self.silent], speeds[self.silent] = self.last[self.silent], 0.0
        self.last = np.array(angles)
        return [turning, down, angles, speeds]

    def tick(self):
        self.clock += TICK
        if self.hangs > 0:
            self.hangs -= TICK
            self.board.wait()
        elif self.mind_servos():
            super().tick()
            return
        # Nobody tells the servos anything. They do what they were told last, as long as they have power.
        self.live[:] = self.board.live
        self.push()
        for _ in range(STEPS_PER_TICK):
            self.step()

    def mind_servos(self) -> bool:
        """One round with the servos, before thinking about where to go. False if it said nothing to them."""
        angles, on_feet = self.data.qpos[self.qpos], self.doing in ("walking", "sitting")
        volts = self.servos.volts if self.servos else FULL
        standing = on_feet and np.abs(self.command).max() < 0.03
        heard = self.board.round(self.do, self.watch, self.clock, angles, volts, on_feet=on_feet, standing=standing)
        self.do = do = self.watch.step(self.clock, heard)
        if not do.switch and self.board.live.any():
            return False
        self.silent[:] = [heard.angles[joint] is None for joint in JOINTS]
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
        self.live[:] = self.board.live
        self.push()
        return True


class SimulatedRobot:
    SIMULATED = True
    VIEW = 62
    DEPTH = True
    LOOKS_DOWN = math.radians(15)  # its depth camera
    ENCODER = (
        "libx264",
        {"preset": "veryfast", "tune": "zerolatency", "threads": "2", "level": "31",
         "maxrate": "2500k", "bufsize": "500k"},
    )

    PULLED = 15.0, 25.0  # s after the start, for the plug named by main.py --pull
    HANGS = 1.0  # s, his program with --pull program

    def __init__(self, on_table: bool = False, pull: str | None = None, percent: float = 90.0):
        """percent: how full its battery is."""
        robot = our_robot()
        self.on_table = on_table
        self.duck = Wired(build_model(robot, lambda spec: furnish(spec, robot, on_table)))
        self.board = self.duck.board  # pull its plugs to see what he does
        self.pull = pull
        self.put_back()
        self.senses = Senses(self.duck, World(room.home(on_table)), ["depth camera"], 0, {})
        self.new = []
        self.motors = [self.duck.data.actuator(joint).id for joint in JOINTS]
        self.rated = robot["servo"]["rated_torque"]
        self.heat = np.full(len(JOINTS), ROOM_TEMPERATURE)
        self.charge = percent / 100 * BATTERY
        self.speed = 0.0
        self.down_for = 0.0
        self.due = time.perf_counter()

        self.pose = self.duck.data.qpos.copy()
        self.seen = mujoco.MjData(self.duck.model)  # the camera's own copy of the world
        self.camera = None
        self.next_picture = 0.0

    def put_back(self):
        if self.on_table:
            _, (x, y, half), _ = room.TABLE
            stand_at(self.duck, x, y, 0.0, 2 * half)
        else:
            self.duck.reset()

    def tick(self):
        duck = self.duck
        if self.pull == "program":
            if self.PULLED[0] < duck.clock:
                duck.hangs, self.pull = self.HANGS, None
        elif self.pull:
            off = self.PULLED[0] < duck.clock < self.PULLED[1]
            what = self.pull if self.pull in PLUGS else self.pull.replace(" ", "_")
            self.board.battery = not (off and what == "power")
            self.board.pulled = {what} if off else set()
        duck.tick()
        self.new += self.senses.tick()
        self.pose = duck.data.qpos.copy()

        # If it can't get up, somebody walks over and puts it back where it started.
        waiting = duck.hold or not duck.do.ready
        self.down_for = self.down_for + TICK if duck.down and not waiting else 0.0
        if self.down_for > duck.PATIENCE:
            self.put_back()
            self.down_for = 0.0

        over_ground = np.linalg.norm(duck.data.qvel[:2])
        self.speed += (over_ground - self.speed) * TICK / 0.5
        if duck.servos:
            amps = duck.servos.servo.amps(duck.servos.motor()[self.motors])
            warmest = ROOM_TEMPERATURE + WARMER * duck.servos.servo.ohms * np.square(amps)
            watts = duck.servos.supply_amps * duck.servos.volts
        else:
            torque = np.square(duck.data.actuator_force[self.motors])
            warmest = ROOM_TEMPERATURE + (WARM - ROOM_TEMPERATURE) * torque / self.rated**2
            watts = WATTS_PER_TORQUE * torque.sum()
        self.heat += (warmest - self.heat) * TICK / HEATS_UP_IN
        self.charge = max(0.0, self.charge - (ELECTRONICS + watts) * TICK)
        if duck.servos:
            duck.servos.battery = Battery(volts_at(100 * self.charge / BATTERY))

        self.due += TICK
        wait = self.due - time.perf_counter()
        if wait > 0:
            time.sleep(wait)
        elif wait < -0.2:
            self.due = time.perf_counter()  # too far behind to catch up

    def read(self) -> State:
        duck = self.duck
        hottest = int(self.heat.argmax())
        if duck.doing == "getting up":
            doing = "getting up"
        elif duck.doing == "sitting" and not duck.fallen:
            doing = "sitting"
        elif duck.down:
            doing = "fallen"
        else:
            doing = "walking" if np.abs(duck.command).max() > 0.03 else "standing"
        return State(
            doing=doing,
            speed=float(self.speed),
            tilt=math.acos(min(1.0, max(-1.0, duck.upright))),
            battery=float(100 * self.charge / BATTERY),
            hottest=JOINTS[hottest].replace("_", " "),
            celsius=float(self.heat[hottest]),
            where=tuple(self.senses.where),
            going=tuple(self.senses.going),
            lifted=self.senses.lifted(),
            problem=duck.do.problem,
            warning=duck.do.warning,
            stay=duck.do.stay,
        )

    def said(self) -> Said:
        """Like the real ones, but none of them ever says anything wrong. They only go silent."""
        duck, servos = self.duck, self.duck.servos
        if not servos:
            return Said()
        amps = servos.servo.amps(servos.motor()[self.motors])
        speeds = duck.data.qvel[duck.qvel]
        load = np.abs(amps * servos.servo.ohms + servos.servo.kt * speeds) / servos.volts
        return Said({
            joint: None if duck.silent[i] else Reading(
                angle=float(duck.data.qpos[duck.qpos][i]), speed=float(speeds[i]), load=float(load[i]),
                volts=round(float(servos.volts), 1), celsius=float(self.heat[i]), amps=abs(float(amps[i])),
            )
            for i, joint in enumerate(JOINTS)
        })

    def sights(self):
        new, self.new = self.new, []
        return new

    def drive(self, forward, left, turn_left):
        if self.duck.hold:  # after a stop, so somebody had a look
            self.duck.watch.try_again()
        self.duck.hold = self.duck.rest = False
        self.duck.drive(forward, left, turn_left)

    def look(self, up, left):
        if not self.duck.down:
            self.duck.head_pose[1:3] = up, left

    def stop(self):
        self.duck.drive()
        self.duck.hold = True

    def sit(self):
        self.stop()
        self.duck.rest = True

    def let_go(self):
        self.stop()
        self.duck.watch.give_up()

    def picture(self) -> np.ndarray:
        model = self.duck.model
        if not self.camera:
            self.camera = mujoco.Renderer(model, PICTURE[1], PICTURE[0])
        self.next_picture = max(self.next_picture + 1 / PICTURES_PER_SECOND, time.perf_counter())
        time.sleep(max(0.0, self.next_picture - time.perf_counter()))
        self.seen.qpos[:] = self.pose
        mujoco.mj_kinematics(model, self.seen)
        mujoco.mj_camlight(model, self.seen)
        self.camera.update_scene(self.seen, camera="head")
        return self.camera.render()

    def camera_off(self):
        if self.camera:
            self.camera.close()
            self.camera = None


def furnish(spec: mujoco.MjSpec, robot: dict, table: bool):
    """Put the room around the robot, and a camera and a depth camera in its head."""
    room.furnish(spec, table)
    mount(spec, "depth camera", SimulatedRobot.LOOKS_DOWN)
    part = next(part for part in robot["part"] if part["name"] == "camera")
    lens = np.array(part["at"]) + [part["size"][0] / 2, 0, 0]
    width, height = PICTURE
    half = math.radians(SimulatedRobot.VIEW / 2)
    place_on(spec)("head_assembly", "lens", lens).add_camera(
        name="head",
        fovy=math.degrees(2 * math.atan(math.tan(half) * height / width)),
        quat=IN_FRONT,
    )
