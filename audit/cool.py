from emu import *
def uv(t): r=(t*.38+100)/1000; return int(3300000*r/(1+r))
import random
random.seed(1); prof=[30+i for i in range(0,180)]+[210-i*1.3 for i in range(0,130)]+[41]*5
seq=[(uv(t+random.uniform(-.3,.3))//250*250,uv(t)) for t in prof]
for bf in(0,-3.5):
  for p in(O,C):
    e=H7(p,bf=bf,ef=bf); 
    r=e.thermo(seq); 
    # first firing index
    first=None
    print(p[-28:],'offset',bf,'pwm writes',e.pwm,'final',[round(x,2) for x in r[-1]],'RoR max',round(max(x[2] for x in r),1))
e=H7(O); print('defaults CT..EF',[e.dbl(e.gp-0x640+8*i) for i in range(6)])
# disconnected probe mid-roast
for p in(O,C):
    e=H7(p); r=e.thermo([(uv(150),uv(150))]*5+[(2047750,2047937)]*25); print(p[-28:],'open probe ->',[round(x[0]) for x in r[4::5]],'RoR',[round(x[2]) for x in r[4::5]])
    e=H7(p); r=e.thermo([(uv(150),uv(150))]*5+[(0,0)]*25); print(p[-28:],'short ->',[round(x[0]) for x in r[4::5]])
