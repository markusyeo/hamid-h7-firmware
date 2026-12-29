from emu import *
import sys
which=sys.argv[1]
if which=='bt': codes=[c*250 for c in range(-8192,8192)]; mk=lambda v:(v,v)
else: codes=[int(c*62.5) for c in range(-32768,32768,5)]; mk=lambda v:(v,v)
res={}
for p in(O,C):
    e=H7(p); res[p]=e.thermo([mk(v) for v in codes],weights=(0,0,0x55,0x41))
k=0 if which=='bt' else 1
o=[r[k] for r in res[O]]; c=[r[k] for r in res[C]]
ideal=[T(v) for v in codes]; idealo=[T(v,True) for v in codes]
print(which,len(codes),'orig vs model max err',max(abs(a-b) for a,b in zip(o,idealo)),'| patched vs exact max err',max(abs(a-b) for a,b in zip(c,ideal)))
print(' monotonic patched',all(b>a for a,b in zip(c,c[1:])),'finite',all(map(math.isfinite,c+o)))
print(' range',round(c[0],2),round(c[-1],2),'orig',round(o[0],2),round(o[-1],2))
for lo,hi in((0,100),(100,200),(200,300),(300,900),(-300,0)):
    z=[(b-a) for a,b in zip(o,c) if lo<=a<hi]; 
    if z: print(f'  {lo}..{hi}C  patched-original {min(z):.3f}..{max(z):.3f}')
for n,v in(('short 0V',0),('open/full scale',codes[-1]),('negative full',codes[0])): 
    i=codes.index(v) if v in codes else 0; print('  fault',n,'orig',round(o[i],1),'patched',round(c[i],1))
