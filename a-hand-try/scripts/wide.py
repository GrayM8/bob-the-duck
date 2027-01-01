"""wide.py a.onnx ...: how far apart his feet are sideways while he walks at 0.25 m/s, in mm, and how far he sways and turns his toes"""
import sys, os; S="SCRATCH/"; C=S+"judge-touch"; sys.path[:0]=[C+"/robot",C+"/training"]; os.chdir(C+"/robot")
import numpy as np, judge, judge_push as p
from sim import GETUP
p.wear("as planned")
for f in sys.argv[1:]:
    for v in (0.1, 0.25):
        r=judge.robot_for(judge.Setup(S+"policies/"+f,str(GETUP),servo="measured",sole="as planned")); r.reset(); got=[]
        for i in range(400):
            if i==30: r.drive(v)
            r.tick()
            if i>150:
                left=np.array([-np.sin(r.heading),np.cos(r.heading)]); a,b=(r.data.xpos[k][:2] for k in r.feet); d=r.data.body("base").xmat.reshape(3,3)[2]; got.append([1000*(a-b)@left, np.degrees(np.arcsin(d[1]))])
        g=np.array(got); print(f"{f:18} told {v}: feet {g[:,0].mean():.0f} mm apart, least {g[:,0].min():.0f}, sways {np.ptp(g[:,1]):.1f} deg")
