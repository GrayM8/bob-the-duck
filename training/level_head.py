"""Can the neck keep the head level while the robot walks? Tries it in the simulator.

    uv run level_head.py                    # a still neck against a few ways to counter the sway
    uv run level_head.py --speed 0.35 --look 45
    uv run level_head.py --share 0.7 --ahead 25

The neck counters a share of the body's lean, aimed at where the body will be a little later,
because servos follow late. Swings are from the 5th to the 95th percentile, after 3 s.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

import mujoco
import numpy as np

from sim import HEAD, LIMITS, TICK, Bob

NECK = HEAD[1:]  # nod, turn and tilt. The joint at the bottom of the neck stays put.
SECONDS = 12


@dataclass(frozen=True)
class Try:
    share: float  # of the lean to counter, 0 keeps the neck still
    ahead: float  # ms
    speed: float  # m/s
    look: float  # degrees the head looks left and right on the way


class Leveler:
    """Finds the neck angles that keep the head level and facing where it should."""

    def __init__(self, bob: Bob):
        self.bob, self.model = bob, bob.model
        self.data = mujoco.MjData(self.model)
        self.angles = [self.model.joint(joint).qposadr[0] for joint in NECK]
        self.speeds = [self.model.joint(joint).dofadr[0] for joint in NECK]
        self.low, self.high = np.array([LIMITS[joint] for joint in NECK]).T
        self.head = self.model.body("head_assembly").id
        self.data.qpos[3] = 1
        mujoco.mj_kinematics(self.model, self.data)
        self.level = self.data.xmat[self.head].reshape(3, 3).copy()
        self.found = np.zeros(3)

    def solve(self, look: float, ahead: float) -> np.ndarray:
        """The neck's angles in rad, looking `look` rad to the left of where the body faces."""
        gyro = self.bob.data.sensor("gyro").data
        body = self.bob.data.body("base").xmat.reshape(3, 3) @ rotation(gyro * ahead)
        facing = np.arctan2(body[1, 0], body[0, 0])
        wanted = rotation(np.array([0, 0, facing + look])) @ self.level
        mujoco.mju_mat2Quat(self.data.qpos[3:7], body.flatten())
        for _ in range(4):
            self.data.qpos[self.angles] = self.found
            mujoco.mj_kinematics(self.model, self.data)
            mujoco.mj_comPos(self.model, self.data)
            quat, off, turns = np.zeros(4), np.zeros(3), np.zeros((3, self.model.nv))
            now = self.data.xmat[self.head].reshape(3, 3)
            mujoco.mju_mat2Quat(quat, (wanted @ now.T).flatten())
            mujoco.mju_quat2Vel(off, quat, 1)
            mujoco.mj_jacBody(self.model, self.data, None, turns, self.head)
            step = np.linalg.lstsq(turns[:, self.speeds], off, rcond=0.05)[0]
            self.found = np.clip(self.found + step, self.low, self.high)
        return self.found


def rotation(vector: np.ndarray) -> np.ndarray:
    """The turn about this axis by its length in rad."""
    angle = np.linalg.norm(vector)
    quat, matrix = np.zeros(4), np.zeros(9)
    mujoco.mju_axisAngle2Quat(quat, vector / max(angle, 1e-9), angle)
    mujoco.mju_quat2Mat(matrix, quat)
    return matrix.reshape(3, 3)


def lean(turn: np.ndarray) -> tuple[float, float]:
    """Nod and tilt, in degrees."""
    return np.degrees(np.arcsin(-turn[2, 0])), np.degrees(np.arctan2(turn[2, 1], turn[2, 2]))


def swing(values: list) -> np.ndarray:
    return np.percentile(values, 95, 0) - np.percentile(values, 5, 0)


def walk(job: Try) -> dict | None:
    bob = Bob()
    leveler = Leveler(bob)
    heads, bodies, heights, start = [], [], [], None
    for i in range(round(SECONDS / TICK)):
        if i == 50:
            bob.drive(job.speed)
        look = np.radians(job.look) * np.sin(i * TICK * 1.5)
        still = np.array([0, look, 0])
        pose = still
        if job.share:
            pose = still + job.share * (leveler.solve(look, job.ahead / 1000) - still)
        bob.head_pose = np.array([0, *pose])
        bob.tick()
        if bob.fallen:
            return None
        if i >= 150:
            start = bob.position if start is None else start
            head = bob.data.xmat[leveler.head].reshape(3, 3) @ leveler.level.T
            heads.append(lean(head))
            bodies.append(lean(bob.data.body("base").xmat.reshape(3, 3)))
            heights.append(bob.data.xpos[leveler.head][2] * 1000)
    walked = np.linalg.norm((bob.position - start)[:2])
    return {
        "head": swing(heads),
        "body": swing(bodies),
        "bob": swing(heights),
        "speed": walked / (len(heads) - 1) / TICK,
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--speed", type=float, default=0.25, help="m/s")
    parser.add_argument("--look", type=float, default=0, help="degrees to look left and right")
    parser.add_argument("--share", type=float, help="try only this share of the lean, 0 to 1")
    parser.add_argument("--ahead", type=float, help="try only this many ms ahead")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 4))
    args = parser.parse_args()

    still = Try(0, 0, args.speed, args.look)
    shares = (0.6, 0.8, 1.0) if args.share is None else (args.share,)
    aheads = (20, 40, 60, 80, 100) if args.ahead is None else (args.ahead,)
    tries = [still] + [replace(still, share=s, ahead=a) for s in shares if s for a in aheads]
    print(f"{'neck':>22}   head nod  tilt   body nod  tilt   head up-down   walks at")
    print(f"{'':22}        deg   deg        deg   deg             mm        m/s")
    with ProcessPoolExecutor(args.jobs) as pool:
        for job, r in zip(tries, pool.map(walk, tries), strict=True):
            name = f"{job.share:.0%}, {job.ahead:g} ms ahead" if job.share else "still"
            if r is None:
                print(f"{name:>22}   FELL")
                continue
            print(
                f"{name:>22} {r['head'][0]:10.1f} {r['head'][1]:5.1f} {r['body'][0]:10.1f}"
                f" {r['body'][1]:5.1f} {r['bob']:14.0f} {r['speed']:10.2f}"
            )


if __name__ == "__main__":
    main()
