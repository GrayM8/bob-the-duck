"""push_look.py a.onnx newtons side moment [speed]: what he does while a hand pushes at his head, every 0.06 s"""
import sys, os; S = "SCRATCH/"; C = S + "judge-touch"; sys.path[:0] = [C + "/robot", C + "/training"]; os.chdir(C + "/robot")
import numpy as np, judge, judge_push as p
from sim import GETUP, TICK, JOINTS
f, n, side, moment = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]); v = float(sys.argv[5]) if len(sys.argv) > 5 else 0.25
p.wear("as planned"); r = judge.robot_for(judge.Setup(S + "policies/" + f, str(GETUP), servo="measured", sole="as planned")); r.reset()
for i in range(60 + moment):
    if i == 30: r.drive(v)
    r.tick()
m, d = r.model, r.data; b = m.body("head_assembly").id; sv = r.servos; names = [m.actuator(i).name for i in range(m.nu)]; ix = [names.index(f"{s}_{j}") for s in ("left", "right") for j in ("hip_pitch", "knee", "ankle")]
print("   t  speed  body pitch  head over ground | feet ahead of his middle of mass, mm (* on the floor) | hip knee ankle left, right: deg, and * at the servo's most force or speed")
for i in range(75):
    w = r.heading + side * np.pi / 4; r.push_at(b, d.xipos[b].copy(), n * np.array([np.cos(w), np.sin(w), 0]) * (i * TICK < .5)); r.tick()
    if i % 3 == 0:
        h = np.array([np.cos(r.heading), np.sin(r.heading)]); com = d.subtree_com[0][:2]; R = d.xmat[1].reshape(3, 3); q = np.degrees(d.qpos[sv.angle]); speed = d.qvel[sv.dof]; down = r.soles.feet_down(); most = m.actuator_forcerange[:, 1]; hard = np.abs(d.actuator_force) > .97 * most
        print(f"{i * TICK:5.2f} {d.qvel[:2] @ h:+.2f} {np.degrees(np.arcsin(-R[2, 0])):+6.1f} {1000 * d.xipos[b][2]:6.0f} | " + "  ".join(f"{1000 * (d.xpos[x][:2] - com) @ h:+4.0f}{'*' if on else ' '}" for x, on in zip(r.feet, down)) + " | " + " ".join(f"{q[k]:+4.0f}{'*' if hard[k] else ' '}{speed[k]:+4.1f}" for k in ix) + ("  DOWN" if r.fallen else ""))
        if r.fallen: break
