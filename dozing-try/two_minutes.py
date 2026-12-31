"""two_minutes.py <awake|frozen|drawn|drawn after the walk|eased> <seconds>: motor heat and lean over two minutes of standing on sole v2.1"""
import pathlib, sys
R = str(pathlib.Path(__file__).parent.parent)
sys.path[:0] = [R + "/training", R + "/robot"]
import numpy as np
from judge import Setup, robot_for
from sim import GETUP, WALK
how, seconds = sys.argv[1], float(sys.argv[2])
b = robot_for(Setup(str(WALK), str(GETUP), servo="measured", sole="v2.1")); b.DOZES = how == "eased"; b.reset(); sv = b.servos; heat = []; line = []; fixed = None
def hold(): b.targets = fixed.copy(); b.data.ctrl[b.ctrl] = b.targets
if how == "drawn": fixed = b.stand.copy(); b.think = hold
for t in range(1, int(seconds / .02) + 1):
    if how in ("frozen", "drawn after the walk") and t == 200: fixed = b.targets.copy() if how == "frozen" else b.stand.copy(); b.think = hold
    b.tick(); heat.append((sv.motor() ** 2).sum() / sv.servo.kt ** 2 * sv.servo.ohms)
    if t % 500 == 0: line.append(f"{np.mean(heat[-100:]):.2f} ({np.degrees(np.arcsin(b.sense()[1][0])):.1f})")
    if b.fallen: line.append("FELL"); break
print(f"{how:22} W (lean, deg) every 10 s:", " ".join(line), flush=True)
