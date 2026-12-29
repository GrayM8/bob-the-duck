import sys

import numpy as np
import pytest

import joints


def test_joints_move_as_in_the_simulator():
    """Bend every joint a different way and compare with MuJoCo. Our antennas turn differently on purpose."""
    sys.path += [str(joints.TRAINING), str(joints.DESIGN)]
    import kit
    import mujoco
    import sim

    model = sim.build_model()
    data = mujoco.MjData(model)

    def places(angles):
        data.qpos[:] = 0
        data.qpos[3] = 1
        for name, angle in angles.items():
            data.qpos[model.joint(name).qposadr[0]] = np.radians(angle)
        mujoco.mj_forward(model, data)
        base = data.body("base").xpos
        return {body: (data.body(link).xmat.reshape(3, 3).copy(), (data.body(link).xpos - base) * 1000) for body, link in kit.BODIES.items()}

    moving = [body["joint"] for body in joints.bodies() if body["joint"] and body["joint"]["name"] not in joints.ANTENNA]
    angles = {joint["name"]: joint["min"] + (joint["max"] - joint["min"]) * (i * 0.37 % 1) for i, joint in enumerate(moving)}
    assert len(angles) == 14
    rest, bent, ours = places({}), places(angles), joints.pose(angles)
    for body in rest:
        if "antenna" in body:
            continue
        turn = bent[body][0] @ rest[body][0].T
        assert ours[body][0] == pytest.approx(turn, abs=1e-4), body
        assert ours[body][1] == pytest.approx(bent[body][1] - turn @ rest[body][1], abs=0.05), body


def test_only_works_out_what_is_asked():
    angles = {"left_knee": 40.0, "left_hip_yaw": 10.0}
    some, everything = joints.pose(angles, ("left_shin",)), joints.pose(angles)
    assert "right_shin" not in some
    assert some["left_shin"][1] == pytest.approx(everything["left_shin"][1])
