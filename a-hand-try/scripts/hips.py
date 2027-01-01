"""hips.py a.onnx ...: the hip swing's torque in stance and in the air, body lean, lift, told 0.10 m/s on the sole"""
import sys; S = "SCRATCH/"; sys.path.insert(0, S + "judge-v33/training")
import numpy as np
from judge import Setup, robot_for
from sim import JOINTS
for f in sys.argv[1:]:
    for v in (0.10, 0.25):
        b = robot_for(Setup(S + "policies/" + f, None, servo="measured", sole="v2.1")); b.reset(); b.drive(v); sv = b.servos; rows = []
        soles = b.soles.springs if hasattr(b.soles, "springs") else None
        for t in range(600):
            b.tick()
            if t > 150:
                i = sv.motor() / sv.servo.kt; k = JOINTS.index("left_hip_pitch"); n = JOINTS.index("left_knee"); a = JOINTS.index("left_ankle"); R = b.data.xmat[1].reshape(3, 3); foot = b.data.xpos[b.feet[0]][2]
                rows.append((i[k], i[n], i[a], np.degrees(np.arcsin(-R[2, 0])), foot, b.data.qvel[sv.dof][k], b.data.qpos[sv.angle][k], b.data.qpos[sv.angle][n]))
        r = np.array(rows); up = r[:, 4] > r[:, 4].min() + 0.006
        print(f"{f:18} told {v}: body leans {r[:, 3].mean():+.1f} deg, foot lifts {1000 * (r[:, 4].max() - r[:, 4].min()):.0f} mm, in the air {up.mean():.2f} | hip A mean {r[~up, 0].mean():+.2f} down, {r[up, 0].mean():+.2f} up, heat W down {4.11 * (r[~up, 0]**2).mean():.1f} up {4.11 * (r[up, 0]**2).mean():.1f} | knee A down {r[~up, 1].mean():+.2f} up {r[up, 1].mean():+.2f} | hip swings {np.degrees(np.ptp(r[:, 6])):.0f} deg, knee {np.degrees(np.ptp(r[:, 7])):.0f} | knee bent {np.degrees(r[~up, 7].mean()):.0f} deg", flush=True)
