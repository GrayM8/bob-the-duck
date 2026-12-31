"""Does the climbing heat come from how firmly MuJoCo's friction holds? 60 s of standing on sole v2.1, motor heat in W and lean in degrees every 10 s."""
import pathlib, sys
R = str(pathlib.Path(__file__).parent.parent)
sys.path[:0] = [R + "/training", R + "/robot"]
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from judge import Setup, robot_for
from sim import GETUP, WALK
def run(task):
    firm, how = task; b = robot_for(Setup(str(WALK), str(GETUP), servo="measured", sole="v2.1")); b.__dict__.pop("think", None)
    was = b.model.dof_solimp[8].copy(); b.model.dof_solimp[:, 0] = firm; b.model.dof_solimp[:, 1] = max(firm, .9999)
    b.reset(); sv = b.servos; heat, line, fixed = [], [], None
    def hold(): b.targets = fixed.copy(); b.data.ctrl[b.ctrl] = b.targets
    if how == "drawn": fixed = b.stand.copy(); b.think = hold
    for t in range(1, 3001):
        if how in ("frozen", "drawn after the walk") and t == 200: fixed = b.targets.copy() if how == "frozen" else b.stand.copy(); b.think = hold
        b.tick(); heat.append((sv.motor() ** 2).sum() / sv.servo.kt ** 2 * sv.servo.ohms)
        if t % 500 == 0: line.append(f"{np.mean(heat[-100:]):.2f} ({np.degrees(np.arcsin(b.sense()[1][0])):.1f})")
        if b.fallen: line.append("FELL"); break
    return f"firmness {firm} (was {was[0]}) {how:22} " + " ".join(line)
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(run, [(.99, "drawn"), (.999, "drawn"), (.9999, "drawn"), (.9999, "awake"), (.9999, "frozen"), (.9999, "drawn after the walk")]): print(line, flush=True)
