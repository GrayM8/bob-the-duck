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
from sim import JOINTS, TICK, Bob, build_model, our_robot, place_on

import room
from robot import State
from senses import Senses

PICTURE = (960, 720)
PICTURES_PER_SECOND = 30
IN_FRONT = (0.5, 0.5, -0.5, -0.5)  # turns MuJoCo's cameras, which look down, to look ahead

# Made up, so there is something to show. Heat goes with the square of the torque, and the
# servos are taken to reach 65 °C at the torque they can hold for long.
ROOM_TEMPERATURE, WARM = 22.0, 65.0  # °C
HEATS_UP_IN = 240.0  # s
BATTERY = 38.9 * 3600  # J, three 3.5 Ah cells in a row
ELECTRONICS = 6.0  # W
WATTS_PER_TORQUE = 2.0  # W for each (N·m)², in every servo
WARMER = 8.0  # °C for each W of heat, only for the measured servo. Between 6 and 11 on other people's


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

    def __init__(self, on_table: bool = False):
        robot = our_robot()
        self.on_table = on_table
        self.duck = Bob(build_model(robot, lambda spec: furnish(spec, robot, on_table)))
        self.put_back()
        self.senses = Senses(self.duck, World(room.home(on_table)), ["depth camera"], 0, {})
        self.new = []
        self.motors = [self.duck.data.actuator(joint).id for joint in JOINTS]
        self.rated = robot["servo"]["rated_torque"]
        self.heat = np.full(len(JOINTS), ROOM_TEMPERATURE)
        self.charge = 0.9 * BATTERY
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
        duck.tick()
        self.new += self.senses.tick()
        self.pose = duck.data.qpos.copy()

        # If it can't get up, somebody walks over and puts it back where it started.
        self.down_for = self.down_for + TICK if duck.down and not duck.hold else 0.0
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
            lifted=self.senses.lifted(),
        )

    def sights(self):
        new, self.new = self.new, []
        return new

    def drive(self, forward, left, turn_left):
        self.duck.hold = False
        self.duck.drive(forward, left, turn_left)

    def look(self, up, left):
        if not self.duck.down:
            self.duck.head_pose[1:3] = up, left

    def stop(self):
        self.duck.drive()
        self.duck.hold = True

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
