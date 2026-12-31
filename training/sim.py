"""The Open Duck Mini v2 in MuJoCo, driven by its own trained walking policy.

The files in open_duck/ are used exactly as published. Everything the simulator needs on
top of them (floor, servos, motion sensor, what may collide) is added here in code. What
our robot changes is listed in our_robot.toml, and its printed body is in hardware/body/.
"""

import os
import re
import sys
import tomllib
from pathlib import Path

import mujoco
import numpy as np
import onnxruntime as ort

import servo as measured_servo

HERE = Path(__file__).parent
sys.path.append(str(HERE.parent / "robot"))  # what the real robot runs too
from falling import Falling
from steady import Settings, Steady

ROBOT = HERE / "open_duck" / "robot_motors.xml"
POLICY = HERE / "open_duck" / "BEST_WALK_ONNX_2.onnx"
WALK = HERE / "walk.onnx"
GETUP = HERE / "getup.onnx"
# Another version of the body, from hardware/body/design/export.py --try, or the one the walk is trained with
BODY = Path(os.environ.get("BOB_BODY", HERE.parent / "hardware" / "body"))
BLACK = "#17181a"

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
WITHOUT_POWER = 0.024  # damping when the motor can't brake either, from servo.py
SERVO_MAX_TORQUE = 3.23  # N·m
SERVO_MAX_SPEED = 5.24  # rad/s

ACTION_SCALE = 0.25
GAIT_TICKS = 27  # one full left-right step cycle, 0.54 s

# Our own walk, trained in learn/. It moves the legs and leaves the head to us. It stands
# taller than the stock robot, which is easier on the knees.
HEAD = ["neck_pitch", "head_pitch", "head_yaw", "head_roll"]
LEGS = [joint for joint in JOINTS if joint not in HEAD]
STAND = {
    "left_hip_yaw": 0.0,
    "left_hip_roll": 0.0,
    "left_hip_pitch": -0.541,
    "left_knee": 1.0,
    "left_ankle": -0.459,
    "right_hip_yaw": 0.0,
    "right_hip_roll": 0.0,
    "right_hip_pitch": 0.541,
    "right_knee": 1.0,
    "right_ankle": -0.459,
}
STAND_HEIGHT = 0.177  # m, floor to base
STEP_PERIOD = 0.5  # s for one left and one right step

GETUP_SCALE = 0.5  # rad the get-up policy moves a joint by for an output of 1

# How far each joint of our body turns before its own parts are in the way, measured on the
# 3D shapes. The stock robot's limits are wider. Up to there, parts can also bump into each
# other (SOLID). The links left out overlap at the joints.
LIMITS = {
    "left_hip_yaw": (-0.35, 0.35),
    "left_hip_roll": (-0.35, 0.35),
    "left_hip_pitch": (-1.222, 0.21),
    "left_knee": (-0.74, 1.571),
    "left_ankle": (-0.94, 1.04),
    "neck_pitch": (-0.349, 0.58),
    "head_pitch": (-0.785, 0.785),
    "head_yaw": (-1.9, 1.9),
    "head_roll": (-0.524, 0.524),
    "right_hip_yaw": (-0.35, 0.35),
    "right_hip_roll": (-0.35, 0.35),
    "right_hip_pitch": (-0.21, 1.222),
    "right_knee": (-0.74, 1.571),
    "right_ankle": (-0.94, 1.04),
}
# Turned together, the joints of a leg must stop earlier, or the leg gets within 3 mm of the body
# (hardware/model/leg_room.py measures it). In degrees:
#   a foot may turn up to 24, less what the leg leans out,
#   and outward up to 65, less what the thigh is swung back,
#   and knee and ankle together may bend up to 104, or the toes press into the belly.
TURN_AND_LEAN, TURN_AND_SWING, KNEE_AND_ANKLE = 24, 65, 104


def most_turn(lean_out: float, back: float) -> tuple[float, float]:
    """How far a foot may turn in and out, in degrees, for a lean and a swing of the leg."""
    most = float(np.clip(TURN_AND_LEAN - max(lean_out, 0), 0, np.degrees(LIMITS["left_hip_yaw"][1])))
    return most, float(np.clip(TURN_AND_SWING - max(back, 0), 0, most))


def keep_head(neck, nod, tilt):
    """The nod, in rad, that keeps the head's shell off the neck, for angles as numpy or torch.

    The rule and its measurements are in hardware/body/README.md."""
    tilt = abs(tilt)
    nod = nod.clip(tilt - np.radians(60), np.radians(60) - tilt)
    return (neck + nod).clip(2 * tilt - np.radians(55), np.radians(30) - tilt / 2) - neck


def rein_in(targets: np.ndarray, angles: np.ndarray | None = None) -> np.ndarray:
    """Servo targets that keep to the rules above, in rad. angles: where the joints are now."""
    kept = targets.copy()
    for side, sign in (("left", 1), ("right", -1)):  # the right hip's joints count the other way
        turn, lean, swing, knee, ankle = (
            JOINTS.index(f"{side}_{joint}")
            for joint in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")
        )
        toe_in, toe_out = np.radians(
            most_turn(*np.degrees([-sign * kept[lean], -sign * kept[swing]]))
        )
        kept[turn] = sign * np.clip(sign * kept[turn], -toe_in, toe_out)
        bent = kept[knee] if angles is None else max(kept[knee], angles[knee])
        bent = min(bent, LIMITS[f"{side}_knee"][1])
        kept[ankle] = min(kept[ankle], np.radians(KNEE_AND_ANKLE) - bent)
    return kept


SOLID = {
    "trunk": "trunk_assembly",
    "head": "head_assembly",
    "left_thigh": "knee_and_ankle_assembly",
    "left_shin": "knee_and_ankle_assembly_2",
    "left_foot": "foot_assembly",
    "right_thigh": "knee_and_ankle_assembly_3",
    "right_shin": "knee_and_ankle_assembly_4",
    "right_foot": "foot_assembly_2",
}

# The printed frame of the published robot. Ours is in printed/, written from the 3D model.
PUBLISHED_FRAME = {
    *("roll_motor_bottom", "roll_motor_top", "left_roll_to_pitch", "right_roll_to_pitch"),
    *("leg_spacer", "left_knee_to_ankle_left_sheet", "left_knee_to_ankle_right_sheet"),
    *("foot_bottom_pla", "neck_left_sheet", "neck_right_sheet", "head_pitch_to_yaw"),
    *("head_yaw_to_roll", "head_roll_mount"),
}

# Fastest commands the policy was trained on: forward m/s, sideways m/s, turn rad/s.
MAX_COMMAND = np.array([0.15, 0.2, 1.0])


def our_robot() -> dict:
    robot = tomllib.loads((HERE / "our_robot.toml").read_text(encoding="utf-8"))
    robot["body"] = tomllib.loads((BODY / "body.toml").read_text(encoding="utf-8"))
    return robot


def place_on(spec: mujoco.MjSpec):
    """Returns a function that fixes something to a link, given where it is when the robot
    stands straight: mm from the base point, forward, left and up."""
    model = spec.compile()
    data = mujoco.MjData(model)
    data.qpos[:] = 0
    data.qpos[3] = 1
    mujoco.mj_forward(model, data)
    base = data.body("base").xpos
    # Looked up now, because MuJoCo 3 mixes bodies up once new ones are added.
    links = {body.name: body for body in spec.bodies}

    def place(link, name, at=(0, 0, 0)):
        frame = data.body(link)
        return links[link].add_body(
            name=name,
            pos=frame.xmat.reshape(3, 3).T @ (base + np.array(at) / 1000 - frame.xpos),
            quat=frame.xquat * [1, -1, -1, -1],
        )

    return place


def plastic(spec: mujoco.MjSpec, color: str) -> str:
    """The material for one filament color, like "#e6e5e0"."""
    if not spec.material(color):
        rgba = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)] + [1]
        spec.add_material(name=color, rgba=rgba, roughness=0.45, metallic=0, specular=0.3)
    return color


def swap_body(spec: mujoco.MjSpec, robot: dict):
    """Take off all that the stock robot has printed but the soles, and put our shell and frame on."""
    body, place = robot["body"], place_on(spec)
    for name, link in body["link"].items():
        bare = spec.body(name)
        bare.mass, bare.ipos = link["mass"], link["center"]
        bare.inertia, bare.iquat = link["inertia"], link["turn"]
        for geom in list(bare.geoms):
            if geom.meshname in link["replaces"]:
                spec.delete(geom)
    for geom in list(spec.geoms):
        if geom.meshname in PUBLISHED_FRAME:
            spec.delete(geom)
    drop_unused_meshes(spec)

    # What is left of the stock robot are servos, horns, bearings and soles.
    for geom in spec.geoms:
        geom.material = plastic(spec, BLACK)
        geom.rgba = [0.5, 0.5, 0.5, 1]  # MuJoCo's "not set", so the material decides

    def put(name, file, on, grams, color, at=(0, 0, 0)):
        spec.add_mesh(
            name=name,
            file=str(file),
            scale=[0.001] * 3,
            inertia=mujoco.mjtMeshInertia.mjMESH_INERTIA_EXACT,
        )
        place(on, name, at).add_geom(
            type=mujoco.mjtGeom.mjGEOM_MESH,
            meshname=name,
            mass=grams / 1000,
            material=plastic(spec, color),
        )

    newer = {part["name"] for part in robot["printed"]}
    for name, part in body["part"].items():
        if part["file"].startswith("shell/") and name not in newer:
            put(name, BODY / part["file"], part["on"], part["grams"], part["color"])
    for part in robot["printed"]:
        # The model has its feet where they belong. move_feet brings all that is on them there later.
        on_foot = part["on"] in (SOLID["left_foot"], SOLID["right_foot"])
        at = (-robot["feet_forward"], 0, 0) if on_foot else (0, 0, 0)
        file = HERE / "printed" / f"{part['name']}.obj"
        put(part["name"], file, part["on"], part["grams"], part["color"], at)

    for i, servo in enumerate(body["servos"]):
        place(servo["on"], f"servo {i}", servo["at"]).add_geom(
            type=mujoco.mjtGeom.mjGEOM_BOX,
            size=np.array(servo["size"]) / 2000,
            mass=0,
            material=plastic(spec, BLACK),
        )


def add_parts(spec: mujoco.MjSpec, parts: list[dict]):
    """Put in the electronics. They only show through the openings in the face."""
    place = place_on(spec)
    for part in parts:
        link = {"body": "trunk_assembly"}.get(part["on"]) or SOLID[part["on"]]
        place(link, part["name"], part["at"]).add_geom(
            type=mujoco.mjtGeom.mjGEOM_BOX,
            size=np.array(part["size"]) / 2000,
            mass=part["grams"] / 1000,
            material=plastic(spec, BLACK),
        )


def move_feet(spec: mujoco.MjSpec, forward: float):
    """Shift both feet, with everything on them, by some mm relative to the ankles."""
    for name in (SOLID["left_foot"], SOLID["right_foot"]):
        foot = spec.body(name)  # its own x points forward
        foot.ipos = foot.ipos + [forward / 1000, 0, 0]
        for thing in [*foot.geoms, *foot.bodies]:
            thing.pos = thing.pos + [forward / 1000, 0, 0]


def weigh(spec: mujoco.MjSpec, sections: dict):
    """Give every moving section the weight and the middle the 3D model has for it, with all its
    screws, wires and small parts. The stock part of the section takes the difference."""
    model = spec.compile()
    data = mujoco.MjData(model)
    data.qpos[:] = 0
    data.qpos[3] = 1
    mujoco.mj_forward(model, data)
    for name, section in sections.items():
        id = model.body(name).id
        others = [i for i in range(model.nbody) if i != id and model.body_weldid[i] == model.body_weldid[id]]
        mass = section["grams"] / 1000 - model.body_mass[others].sum()
        if mass <= 0:
            raise ValueError(f"the parts on {name} weigh more than {section['grams']} g")
        middle = data.body("base").xpos + np.array(section["at"]) / 1000
        middle = middle * section["grams"] / 1000 - model.body_mass[others] @ data.xipos[others]
        link = spec.body(name)
        link.explicitinertial = True
        link.inertia = model.body_inertia[id] * mass / model.body_mass[id]
        link.iquat = model.body_iquat[id]
        link.mass = mass
        link.ipos = data.xmat[id].reshape(3, 3).T @ (middle / mass - data.xpos[id])


def moving_part(body: mujoco.MjsBody) -> str:
    """The link that something is fixed to."""
    while not body.joints and body.name != "trunk_assembly":
        body = body.parent
    return body.name


def drop_unused_meshes(spec: mujoco.MjSpec):
    used = {geom.meshname for geom in spec.geoms}
    for mesh in list(spec.meshes):
        if mesh.name not in used:
            spec.delete(mesh)


def robot_spec(robot: dict | None = None) -> mujoco.MjSpec:
    """The robot on its own, with its servos and motion sensor. Training uses this too."""
    # The published file has the servo bodies commented out, which leaves gaps in the neck
    # and legs. Put the small middle casing back.
    xml = re.sub(
        r"<!--\s*(<geom [^>]*middlecase_56\"\s*/>)\s*-->", r"\1", ROBOT.read_text()
    )
    spec = mujoco.MjSpec.from_string(xml)
    spec.meshdir = str(ROBOT.parent)
    spec.option.timestep = SIM_DT

    # It also lists the larger casings without using them, so we don't ship those.
    drop_unused_meshes(spec)

    if robot:
        swap_body(spec, robot)
        move_feet(spec, robot["feet_forward"])
        add_parts(spec, robot["part"])
        weigh(spec, robot["section"])

    base = spec.body("base")
    base.add_site(name="imu", pos=[-0.08, 0.0, 0.05])
    for name, kind in (
        ("gyro", mujoco.mjtSensor.mjSENS_GYRO),
        ("accelerometer", mujoco.mjtSensor.mjSENS_ACCELEROMETER),
    ):
        spec.add_sensor(
            name=name, type=kind, objtype=mujoco.mjtObj.mjOBJ_SITE, objname="imu"
        )

    max_torque, damping = SERVO_MAX_TORQUE, SERVO_DAMPING
    if robot:
        # A servo loses torque as it speeds up, down to none at its no-load speed.
        servo = robot["servo"]
        max_torque = servo["stall_torque"] * servo["force_limit"]
        damping = servo["stall_torque"] / servo["no_load_speed"]

    # The published motors take raw torque. Real servos take a target angle, so do that.
    for motor in spec.actuators:
        joint = spec.joint(motor.target)
        joint.damping = [damping, 0, 0]
        joint.frictionloss = SERVO_FRICTION
        joint.armature = SERVO_ARMATURE
        motor.set_to_position(kp=SERVO_KP)
        motor.forcelimited = True
        motor.forcerange = [-max_torque, max_torque]
        if robot:
            joint.range = LIMITS.get(joint.name, joint.range)
    if robot and measured_servo.measured(robot):
        measured_servo.fit(spec, robot)

    return spec


def build_model(robot: dict | None = None, furnish=None) -> mujoco.MjModel:
    """The stock robot, or ours with build_model(our_robot()), on an endless floor.

    furnish(spec) can put more things in the world before it is built."""
    spec = robot_spec(robot)

    # Every part can touch the floor, so falls look right. The stock robot's parts don't
    # collide with each other: the published shapes overlap at the joints.
    for geom in spec.geoms:
        geom.contype = 0
        geom.conaffinity = 1
        if robot and moving_part(geom.parent) in SOLID.values():
            geom.contype, geom.conaffinity = 2, 3
        elif robot and geom.meshname.endswith("antenna"):
            geom.conaffinity = 0  # the antennas are thin and bend out of the way

    spec.add_texture(
        name="floor",
        type=mujoco.mjtTexture.mjTEXTURE_2D,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER,
        rgb1=[0.80, 0.77, 0.73],
        rgb2=[0.76, 0.73, 0.69],
        width=512,
        height=512,
    )
    spec.add_texture(
        name="sky",
        type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
        rgb1=[0.76, 0.73, 0.69],
        rgb2=[0.60, 0.57, 0.54],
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
        pos=[0.9, 0.8, 3.0],
        dir=[-0.3, -0.27, -1.0],
        type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL,
        diffuse=[0.4, 0.4, 0.4],
        specular=[0.1, 0.1, 0.1],
        castshadow=True,
    )
    spec.visual.headlight.ambient = [0.55, 0.55, 0.55]
    spec.visual.headlight.diffuse = [0.25, 0.25, 0.25]
    spec.visual.headlight.specular = [0.0, 0.0, 0.0]
    spec.visual.rgba.haze = [0.76, 0.73, 0.69, 1]
    spec.visual.global_.offwidth = 1920
    spec.visual.global_.offheight = 1080
    spec.visual.quality.shadowsize = 8192
    spec.visual.map.shadowclip = 8.0
    spec.stat.extent = 1.0

    if furnish:
        furnish(spec)
    return spec.compile()


def load_policy(path: Path) -> ort.InferenceSession:
    """On one thread. With more, they keep whole processor cores busy waiting for each other."""
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    return ort.InferenceSession(str(path), options)


class Duck:
    """One simulated robot. Call tick() 50 times per simulated second."""

    TOP_SPEED = MAX_COMMAND
    PATIENCE = 3.0  # s it may lie there before somebody should help it up
    servos = None  # the measured servo, if our_robot.toml asks for it

    def __init__(self, model: mujoco.MjModel | None = None, policy: Path = POLICY):
        self.model = model or build_model()
        self.data = mujoco.MjData(self.model)
        self.policy = load_policy(policy)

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

    def step(self):
        """One step of the simulation, SIM_DT long."""
        if self.servos:
            self.servos.step()
        else:
            mujoco.mj_step(self.model, self.data)

    def tick(self):
        self.think()
        for _ in range(STEPS_PER_TICK):
            self.step()

    def shove(self, forward=0.0, sideways=0.0):
        """Knock the body to a new speed, in m/s, as if somebody pushed it."""
        self.data.qvel[:2] += [forward, sideways]

    def push_at(self, body: int, place: np.ndarray, force: np.ndarray):
        """Pushes one body with so many N at this place in the world, until the next call for it.

        On its own, xfrc_applied pushes at the body's middle of mass. That can be far from the
        place: for "base", which weighs nothing itself, it is 17 cm above the hips."""
        self.data.xfrc_applied[body, :3] = force
        self.data.xfrc_applied[body, 3:] = np.cross(place - self.data.xipos[body], force)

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

    @property
    def down(self) -> bool:
        """Fallen, or not done getting up."""
        return self.fallen


class Bob(Duck):
    """Our robot with the walk and the get-up we trained in learn/."""

    TOP_SPEED = np.array([0.5, 0.15, 1.2])
    PATIENCE = 15.0
    STUCK = 5.0  # s, then it lets itself drop and tries again
    CALM = 0.5  # rad/s, turning slower than this counts as holding still
    CLOSE = 0.2  # rad, how near the walk's stance every joint must be to walk on
    LEVEL = Settings()  # how the neck counters the body's sway while walking, None: not at all
    ROOM = np.radians(3)  # it aims no nearer than this to a joint's end stop
    LET_GO = True  # takes the force out of its servos in a fall, see robot/falling.py
    ACTION_SCALE = 0.25
    STEP_PERIOD = STEP_PERIOD
    MEMORY = 4  # how many past ticks the policies see, now included
    CROUCH = {"hip_pitch": 0.74, "knee": 1.48, "ankle": -0.78}  # rad, where he rests: 25 mm lower, just as steady
    CROUCHES_IN = 2.0  # s
    GETUP_FORCE = 0.75  # of that limit, so 60 % of full force, to go easy on the battery

    def __init__(
        self,
        model: mujoco.MjModel | None = None,
        policy: Path = WALK,
        getup: Path | None = GETUP,  # None leaves it lying there
        robot: dict | None = None,  # what the model was built from, if not our_robot()
    ):
        self.legs = np.array([JOINTS.index(joint) for joint in LEGS])
        self.head = np.array([JOINTS.index(joint) for joint in HEAD])
        self.low, self.high = np.array([LIMITS[joint] for joint in JOINTS]).T
        self.getup = load_policy(getup) if getup else None
        self.fall = Falling()
        robot = robot or our_robot()
        model = model or build_model(robot)
        self.full_force = model.actuator_forcerange.copy()
        self.full_drag = model.dof_damping.copy()
        if measured_servo.measured(robot):
            self.servos = measured_servo.Servos(model, mujoco.MjData(model), robot)
        super().__init__(model, policy)

    def reset(self):
        stand = np.array([STAND.get(joint, 0.0) for joint in JOINTS])
        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[:7] = [0, 0, STAND_HEIGHT, 1, 0, 0, 0]
        self.data.qpos[self.qpos] = stand
        self.data.ctrl[self.ctrl] = stand
        mujoco.mj_forward(self.model, self.data)
        if self.servos:
            self.servos.data = self.data
            self.servos.reset()

        self.command = np.zeros(3)  # forward, sideways, turn
        self.hold = False  # True keeps it from getting up, even halfway
        self.rest = False  # True lets it crouch and hold still, once it stands, until it is False again
        self.quiet = 0.0  # s since somebody wanted it to walk
        self.crouch = stand.copy()
        for joint, angle in self.CROUCH.items():
            for side in ("left", "right"):
                away = -1 if (side, joint) == ("left", "hip_pitch") else 1
                self.crouch[JOINTS.index(f"{side}_{joint}")] = away * angle
        self.limp = False  # True takes the force out of all its servos until it is False again
        self.strength = 1.0  # share of its usual force, or one for each. It only gets up with all
        self.slowly = np.inf  # rad/s, no goal moves faster than this until it stands again
        self.easy = {}  # the same for single joints, by their place in JOINTS
        self.instead = {}  # rad, goals for single joints whatever it wants to do with them
        self.targets = stand.copy()
        self.live = np.ones(len(JOINTS))  # 0 for a servo without power
        self.stand = stand
        self.start("walking")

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
        self.leveler = Steady(self.LEVEL) if self.LEVEL else None
        self.push()

    def push(self):
        """Sets how hard its servos may push, from what it is doing and what they are allowed."""
        share = {"walking": 1.0, "sitting": 1.0, "falling": 0.0}.get(self.doing, self.GETUP_FORCE)
        shares, live = np.zeros(self.model.nu), np.ones(self.model.nu)
        shares[self.ctrl] = 0.0 if self.limp else share * self.strength
        live[self.ctrl] = self.live
        if self.servos:
            self.servos.share, self.servos.live = shares, live
        else:
            self.model.actuator_forcerange[:] = self.full_force * (shares * live)[:, None]
            joints = self.model.actuator_trnid[:, 0]
            dof = self.model.jnt_dofadr[joints]
            self.model.dof_damping[dof] = np.where(live, self.full_drag[dof], WITHOUT_POWER)

    def drive(self, forward=0.0, sideways=0.0, turn=0.0):
        self.command[:] = np.clip([forward, sideways, turn], -self.TOP_SPEED, self.TOP_SPEED)

    def sense(self) -> list[np.ndarray]:
        """How it turns, which way is down, and the angle and speed of every joint."""
        return [
            self.data.sensor("gyro").data.copy(),
            -self.data.body("base").xmat[6:],
            self.data.qpos[self.qpos],
            self.data.qvel[self.qvel],
        ]

    def observe(self) -> np.ndarray:
        walking = self.doing == "walking"
        joints = self.legs if walking else slice(None)
        turning, down, angles, speeds = self.sense()
        now = [turning, down, (angles - self.stand)[joints], speeds[joints], self.action]
        if walking:
            moving = np.linalg.norm(self.command[:2]) > 0.03 or abs(self.command[2]) > 0.1
            phase = 2 * np.pi * self.time / self.STEP_PERIOD
            clock = np.array([np.sin(phase), np.cos(phase)]) * moving
            now += [self.command, self.head_pose, clock]
        now = [np.array(part, dtype=np.float32) for part in now]
        self.seen = (self.seen or [now] * self.MEMORY)[1:] + [now]
        return np.concatenate([part for each in zip(*self.seen, strict=True) for part in each])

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
            self.action = self.policy.run(None, {"obs": self.observe()[None]})[0][0]
            self.targets = self.stand.copy()
            self.targets[self.legs] += self.ACTION_SCALE * self.action
            self.targets = self.keep_off_the_stops(self.targets)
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
            self.targets = np.clip(goal, before - TICK, before + TICK)  # 1 rad/s
        for joint, slowly in self.easy.items():
            step = slowly * TICK
            self.targets[joint] = np.clip(self.targets[joint], before[joint] - step, before[joint] + step)
        if self.doing in ("walking", "getting up"):
            self.targets = rein_in(self.targets, self.data.qpos[self.qpos])
            neck, nod, _, tilt = self.head
            self.targets[nod] = keep_head(*self.targets[[neck, nod, tilt]])
        for joint, goal in self.instead.items():
            self.targets[joint] = goal
        self.data.ctrl[self.ctrl] = self.targets
        self.time += TICK

    @property
    def down(self) -> bool:
        return self.fallen or self.doing != "walking"

    def choose(self):
        """In a fall: let go until it has come to rest, hold still, get up, then walk on."""
        self.quiet = self.quiet + TICK if np.abs(self.command).max() < 0.03 else 0.0
        turning = np.linalg.norm(self.data.sensor("gyro").data)
        angles = self.data.qpos[self.qpos]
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
            elif self.doing == "sitting" and not self.rest and self.sunk == 0:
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
                self.start("getting up")
        elif self.doing == "getting up":
            standing = self.upright > 0.98 and np.abs(angles - self.stand).max() < self.CLOSE
            self.steady = self.steady + TICK if standing and turning < self.CALM else 0.0
            if self.steady > 0.4:
                self.start("walking")
            elif self.time > self.STUCK:
                self.start("lying")
                self.targets = self.stand.copy()
