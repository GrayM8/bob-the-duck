"""He sits for 70 s with his goals fixed: how far his joints creep, and the heat, for soft and firm friction."""
import pathlib, sys
R = str(pathlib.Path(__file__).parent.parent)
sys.path[:0] = [R + "/training", R + "/robot"]
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from judge import Setup, robot_for
from sim import GETUP, JOINTS, WALK
def run(firm):
    b = robot_for(Setup(str(WALK), str(GETUP), servo="measured", sole="v2.1")); b.model.dof_solimp[:, 0] = firm; b.model.dof_solimp[:, 1] = max(firm, .9999); b.reset(); sv = b.servos; out = []
    for t in range(1, 3751):
        if t == 50: b.rest = True
        b.tick()
        if t in (400, 900, 1500, 2500, 3750): out.append((t * .02, np.degrees(b.sense()[2]), np.degrees(np.arcsin(b.sense()[1][0])), (sv.motor() ** 2).sum() / sv.servo.kt ** 2 * sv.servo.ohms))
    names = ["left_hip_pitch", "left_knee", "left_ankle"]
    return f"firmness {firm} {b.doing}: " + "; ".join(f"{t:.0f} s: " + " ".join(f"{n[5:]} {(a - out[0][1])[JOINTS.index(n)]:+.2f}" for n in names) + f" lean {l:.1f} heat {h:.2f} W" for t, a, l, h in out)
if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(run, [.99, .999, .9999]): print(line, flush=True)
