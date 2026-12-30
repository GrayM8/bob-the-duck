"""Records how the joints move while he walks and looks around, for hardware/model/wire_life.py, which says how long his wires last.

    uv run record_joints.py

Run it after every new walk. It writes hardware/model/steps.npz: the angles of all joints in degrees, 50 times a second,
and a mark of the walk. test_wire_life.py fails when the mark is not that of walk.onnx any more.
"""

import hashlib
from pathlib import Path

import numpy as np

import sim

OUT = Path(__file__).parents[1] / "hardware" / "model" / "steps.npz"
SECONDS = 24  # three looks
LOOK = np.radians(60)  # to each side
LOOK_TIME = 8.0  # s for one look to both sides and back


def straight(t: float) -> tuple[tuple, float]:
    """The command (forward, sideways, turn) and how far to look left, at this time."""
    return (0.25, 0, 0), 0


def curves(t: float) -> tuple[tuple, float]:
    return (0.2, 0, 0.8 * np.sign(np.sin(t / 2))), 0


def look(t: float) -> tuple[tuple, float]:
    """Every look begins and ends in the middle, so that the recording holds whole ones."""
    part = t % LOOK_TIME / LOOK_TIME
    return (0, 0, 0), LOOK if 0.05 < part < 0.4 else -LOOK if 0.5 < part < 0.85 else 0


def record(plan) -> np.ndarray:
    duck = sim.Bob()
    duck.reset()
    found = []
    for tick in range(int((SECONDS + 2) / sim.TICK)):
        t = tick * sim.TICK - 2  # two seconds to get going
        command, left = plan(max(t, 0))
        duck.drive(*command)
        duck.head_pose[2] += np.clip(left - duck.head_pose[2], -0.03, 0.03)
        duck.tick()
        assert not duck.fallen, f"it fell after {t:.1f} s"
        if t >= 0:
            found.append(np.degrees(duck.data.qpos[duck.qpos]))
    return np.array(found, np.float32).round(3)


def mark() -> str:
    return hashlib.md5(sim.WALK.read_bytes()).hexdigest()


def main():
    every = {plan.__name__: record(plan) for plan in (straight, curves, look)}
    np.savez_compressed(OUT, names=np.array(sim.JOINTS), walk=np.array(mark()), rate=np.array(1 / sim.TICK), **every)
    for name, angles in every.items():
        print(name, dict(zip(sim.JOINTS, np.ptp(angles, axis=0).round().astype(int).tolist())))
    print(OUT)


if __name__ == "__main__":
    main()
