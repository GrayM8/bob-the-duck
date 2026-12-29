"""The stock Open Duck Mini v2 in MuJoCo, driven by its own trained walking policy.

The files in open_duck/ are used exactly as published. Everything the simulator needs on
top of them (floor, servos, motion sensor, what may collide) is added here in code.
"""

import re
from pathlib import Path

import mujoco
import numpy as np
import onnxruntime as ort

HERE = Path(__file__).parent
ROBOT = HERE / "open_duck" / "robot_motors.xml"
POLICY = HERE / "open_duck" / "BEST_WALK_ONNX_2.onnx"

SIM_DT = 0.002
STEPS_PER_TICK = 10  # the policy runs at 50 Hz
TICK = SIM_DT * STEPS_PER_TICK

# Joint order the policy expects, with the crouched pose it starts from:
# https://github.com/apirrone/Open_Duck_Mini_Runtime
HOME = {
    "left_hip_yaw": 0.002,
    "left_hip_roll": 0.053,
    "left_hip_pitch": -0.63,
    "left_knee": 1.368,
    "left_ankle": -0.784,
    "neck_pitch": 0.0,
    "head_pitch": 0.0,
    "head_yaw": 0.0,
    "head_roll": 0.0,
    "right_hip_yaw": -0.003,
    "right_hip_roll": -0.065,
    "right_hip_pitch": 0.635,
    "right_knee": 1.379,
    "right_ankle": -0.796,
}
JOINTS = list(HOME)
HOME_POSE = np.array(list(HOME.values()))

# The STS3215 servo at 7.4 V, with the values from the training project's robot model:
# https://github.com/apirrone/Open_Duck_Playground
SERVO_KP = 13.37
SERVO_DAMPING = 0.56
SERVO_FRICTION = 0.068
SERVO_ARMATURE = 0.027
SERVO_MAX_TORQUE = 3.23  # N·m
SERVO_MAX_SPEED = 5.24  # rad/s

ACTION_SCALE = 0.25
GAIT_TICKS = 27  # one full left-right step cycle, 0.54 s

# Fastest commands the policy was trained on: forward m/s, sideways m/s, turn rad/s.
MAX_COMMAND = np.array([0.15, 0.2, 1.0])


def build_model() -> mujoco.MjModel:
    # The published file has the servo bodies commented out, which leaves gaps in the neck
    # and legs. Put the small middle casing back.
    xml = re.sub(
        r"<!--\s*(<geom [^>]*middlecase_56\"\s*/>)\s*-->", r"\1", ROBOT.read_text()
    )
    spec = mujoco.MjSpec.from_string(xml)
    spec.meshdir = str(ROBOT.parent)
    spec.option.timestep = SIM_DT

    # It also lists the larger casings without using them, so we don't ship those.
    used = {geom.meshname for geom in spec.geoms}
    for mesh in list(spec.meshes):
        if mesh.name not in used:
            spec.delete(mesh)

    # Every part can touch the floor, so falls look right. Parts don't collide with each
    # other: the published shapes overlap at the joints.
    for geom in spec.geoms:
        geom.contype = 0
        geom.conaffinity = 1

    spec.add_texture(
        name="floor",
        type=mujoco.mjtTexture.mjTEXTURE_2D,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER,
        rgb1=[0.80, 0.82, 0.84],
        rgb2=[0.72, 0.74, 0.77],
        width=512,
        height=512,
    )
    spec.add_texture(
        name="sky",
        type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
        rgb1=[0.93, 0.95, 0.98],
        rgb2=[0.62, 0.70, 0.80],
        width=512,
        height=3072,
    )
    floor_material = spec.add_material(name="floor", texuniform=True, texrepeat=[5, 5])
    floor_material.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "floor"

    world = spec.worldbody
    world.add_geom(
        name="floor",
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[0, 0, 0.05],
        material="floor",
        contype=1,
        conaffinity=0,
        priority=1,
        friction=[0.6, 0.005, 0.0001],
    )
    world.add_light(
        pos=[1.0, -1.0, 3.0],
        dir=[-0.3, 0.3, -1.0],
        type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL,
        diffuse=[0.7, 0.7, 0.7],
        castshadow=True,
    )
    spec.visual.headlight.ambient = [0.35, 0.35, 0.35]
    spec.visual.headlight.diffuse = [0.35, 0.35, 0.35]
    spec.visual.global_.offwidth = 1920
    spec.visual.global_.offheight = 1080
    spec.visual.quality.shadowsize = 8192
    spec.visual.map.shadowclip = 2.0
    spec.stat.extent = 1.0

    base = spec.body("base")
    base.add_site(name="imu", pos=[-0.08, 0.0, 0.05])
    for name, kind in (
        ("gyro", mujoco.mjtSensor.mjSENS_GYRO),
        ("accelerometer", mujoco.mjtSensor.mjSENS_ACCELEROMETER),
    ):
        spec.add_sensor(
            name=name, type=kind, objtype=mujoco.mjtObj.mjOBJ_SITE, objname="imu"
        )

    for joint in spec.joints:
        if joint.type == mujoco.mjtJoint.mjJNT_HINGE:
            joint.damping = [SERVO_DAMPING, 0, 0]
            joint.frictionloss = SERVO_FRICTION
            joint.armature = SERVO_ARMATURE

    # The published motors take raw torque. Real servos take a target angle, so do that.
    for motor in spec.actuators:
        motor.set_to_position(kp=SERVO_KP)
        motor.forcelimited = True
        motor.forcerange = [-SERVO_MAX_TORQUE, SERVO_MAX_TORQUE]

    return spec.compile()


class Duck:
    """One simulated robot. Call tick() 50 times per simulated second."""

    def __init__(self, model: mujoco.MjModel | None = None):
        self.model = model or build_model()
        self.data = mujoco.MjData(self.model)
        self.policy = ort.InferenceSession(str(POLICY))

        self.qpos = np.array([self.model.joint(j).qposadr[0] for j in JOINTS])
        self.qvel = np.array([self.model.joint(j).dofadr[0] for j in JOINTS])
        self.ctrl = np.array([self.model.actuator(j).id for j in JOINTS])
        self.floor = self.model.geom("floor").id
        self.feet = [
            self.model.body("foot_assembly").id,
            self.model.body("foot_assembly_2").id,
        ]
        self.reset()

    def reset(self):
        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[:7] = [0, 0, 0.15, 1, 0, 0, 0]
        self.data.qpos[self.qpos] = HOME_POSE
        self.data.ctrl[self.ctrl] = HOME_POSE
        mujoco.mj_forward(self.model, self.data)

        self.command = np.zeros(7)  # forward, sideways, turn, then four for the head
        self.actions = np.zeros((3, len(JOINTS)))  # the last three, newest first
        self.targets = HOME_POSE.copy()
        self.gait = 0

    def drive(self, forward=0.0, sideways=0.0, turn=0.0):
        self.command[:3] = np.clip(
            [forward, sideways, turn], -MAX_COMMAND, MAX_COMMAND
        )

    def feet_down(self) -> list[bool]:
        down = [False, False]
        for contact in self.data.contact[: self.data.ncon]:
            if self.floor in contact.geom:
                other = contact.geom[0] if contact.geom[1] == self.floor else contact.geom[1]
                body = self.model.geom_bodyid[other]
                if body in self.feet:
                    down[self.feet.index(body)] = True
        return down

    def observe(self) -> np.ndarray:
        phase = 2 * np.pi * self.gait / GAIT_TICKS
        return np.concatenate(
            [
                self.data.sensor("gyro").data,
                self.data.sensor("accelerometer").data,
                self.command,
                self.data.qpos[self.qpos] - HOME_POSE,
                self.data.qvel[self.qvel] * 0.05,
                *self.actions,
                self.targets,
                self.feet_down(),
                [np.cos(phase), np.sin(phase)],
            ]
        ).astype(np.float32)

    def think(self):
        """Run the policy once and move the servo targets, no faster than a real servo."""
        self.gait = (self.gait + 1) % GAIT_TICKS
        action = self.policy.run(None, {"obs": self.observe()[None]})[0][0]
        self.actions = np.vstack([action, self.actions[:2]])
        step = SERVO_MAX_SPEED * TICK
        self.targets = np.clip(
            HOME_POSE + ACTION_SCALE * action, self.targets - step, self.targets + step
        )
        self.data.ctrl[self.ctrl] = self.targets

    def tick(self):
        self.think()
        mujoco.mj_step(self.model, self.data, STEPS_PER_TICK)

    def shove(self, forward=0.0, sideways=0.0):
        """Knock the body to a new speed, in m/s, as if somebody pushed it."""
        self.data.qvel[:2] += [forward, sideways]

    @property
    def position(self) -> np.ndarray:
        return self.data.body("base").xpos.copy()

    @property
    def heading(self) -> float:
        rotation = self.data.body("base").xmat.reshape(3, 3)
        return float(np.arctan2(rotation[1, 0], rotation[0, 0]))

    @property
    def upright(self) -> float:
        """1 when standing straight, 0 on its side, -1 upside down."""
        return float(self.data.body("base").xmat[8])

    @property
    def fallen(self) -> bool:
        return self.upright < 0.5
