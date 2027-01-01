"""can_he.py: how hard a hand at the head can he catch at all, by a simple sum: a mass on a leg without weight that topples like a pendulum,
and a swing foot that can go no faster than the hips turn. Steps land where they help most. Kinder than the real robot: no delay, no bending, he knows at once."""
import sys, os; S="SCRATCH/"; C=S+"judge-touch"; sys.path[:0]=[C+"/robot",C+"/training"]; os.chdir(C+"/robot")
import numpy as np, mujoco, judge, judge_push as p
from sim import GETUP, LIMITS
p.wear("as planned"); r=judge.robot_for(judge.Setup(S+"policies/avga-1.onnx",str(GETUP),servo="measured",sole="as planned")); r.reset()
for _ in range(50): r.tick()
m,d=r.model,r.data; mass=m.body_mass.sum(); h=d.subtree_com[0][2]; head=d.xipos[m.body("head_assembly").id][2]; hip=max(d.xanchor[m.joint(j).id][2] for j in ("left_hip_pitch","right_hip_pitch"))
print(f"{mass:.2f} kg, middle of mass {1000*h:.0f} mm, head {1000*head:.0f} mm, hip {1000*hip:.0f} mm high; hip limits {np.degrees(LIMITS['left_hip_pitch']).round()}")
w2=9.81/h
def falls(N, v0, hip_speed, delay, reach=0.13, touch=0.05, T=3.0, dt=0.002, foot_half=0.045):
    """x ahead of the stance foot's middle. The sole lets the push point move by foot_half. Worst moment: the swing foot has just lifted, behind."""
    x,v,stance,swing,t=0.0,v0,0.0,-0.09,0.0
    lifted=0.0
    while t<T:
        target=x+v/np.sqrt(w2)  # where the next foot has to go
        cop=np.clip(target,stance-foot_half,stance+foot_half)
        a=w2*(x-cop)+(N*head/(mass*h) if t<0.5 else 0.0); v+=a*dt; x+=v*dt
        if t>=delay:
            go=np.clip(target+0.02-swing,-1,1); s=hip_speed*hip*dt; swing+=np.clip(v*dt+np.clip(target+0.02-swing-v*dt,-s,s),-1,1); swing=min(swing,x+reach)
        else: swing+=v0*dt
        lifted+=dt
        if lifted>0.12+touch and (swing>=target-foot_half or swing>=x+reach-1e-3): stance,swing,lifted=swing,stance,0.0
        if x-stance>0.16 or x<stance-0.3: return True
        t+=dt
    return False
for hip_speed in (3.6,5.0):
  for v0 in (0.0,0.27):
    for delay in (0.0,0.1):
      top=max([N for N in np.arange(0.5,12,0.25) if not falls(N,v0,hip_speed,delay)],default=0)
      print(f"hips {hip_speed} rad/s, {'walking' if v0 else 'standing'} {v0} m/s, notices after {delay} s: catches up to {top:.2f} N ahead at the head for half a second")
print("How much that depends on my guesses, hips 3.6 rad/s, notices after 0.1 s:")
for reach in (0.10,0.13,0.16):
  for half in (0.03,0.045,0.06):
    tops=[max([N for N in np.arange(0.5,12,0.25) if not falls(N,v0,3.6,0.1,reach=reach,foot_half=half)],default=0) for v0 in (0.0,0.27)]
    print(f"  reaches {1000*reach:.0f} mm ahead, foot holds {1000*half:.0f} mm ahead of its middle: standing {tops[0]:.2f} N, walking {tops[1]:.2f} N")
