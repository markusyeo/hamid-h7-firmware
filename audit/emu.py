"""Run the firmware's own thermometry code in an emulator. ROM maths, ADC, timing and PWM calls are stubbed."""
import struct,math,sys
from unicorn import *; from unicorn.riscv_const import *
import os
O=os.environ['H7_ORIGINAL']; C=os.environ['H7_PATCHED']
X=[UC_RISCV_REG_X0+i for i in range(32)]
u32=lambda v:v&0xffffffff
s32=lambda v:(v&0xffffffff)-((v&0x80000000)<<1)
def d(lo,hi): return struct.unpack('<d',struct.pack('<II',u32(lo),u32(hi)))[0]
def ud(x): return struct.unpack('<II',struct.pack('<d',x))
def f(a): return struct.unpack('<f',struct.pack('<I',u32(a)))[0]
def uf(x):
    try: return struct.unpack('<I',struct.pack('<f',x))[0]
    except OverflowError: return 0x7f800000 if x>0 else 0xff800000
def fix(x): 
    if math.isnan(x): return 0
    return u32(max(-2**31,min(2**31-1,int(x)))) if math.isfinite(x) else (0x7fffffff if x>0 else 0x80000000)
def div(a,b):
    if b==0: return math.nan if a==0 or a!=a else math.copysign(math.inf,a)*math.copysign(1,b)
    return a/b
cmp=lambda a,b:(a>b)-(a<b)
class Fault(Exception):pass
class H7:
    def __init__(s,path,bf=0.0,ef=0.0):
        s.d=open(path,'rb').read(); u=s.u=Uc(UC_ARCH_RISCV,UC_MODE_RISCV32)
        for b,n in((0x3c130000,0x60000),(0x3fc80000,0x60000),(0x40380000,0x20000),(0x42000000,0x130000),(0x40000000,0x10000),(0x50000000,0x10000)): u.mem_map(b,n)
        p=24
        for _ in range(s.d[1]):
            a,n=struct.unpack_from('<II',s.d,p); u.mem_write(a,s.d[p+8:p+8+n]); p+=8+n
        s.gp=0x3fc92000; s.pwm=[]; s.ms=1000; s.loops=0; s.calls={}; s.rets=0
        s.dbl(s.gp-0x620,bf); s.dbl(s.gp-0x618,ef)
        H=s.H={}
        D2=lambda fn:(lambda r:ud(fn(d(r[0],r[1]),d(r[2],r[3]))))
        F2=lambda fn:(lambda r:(uf(fn(f(r[0]),f(r[1]))),))
        H.update({0x4000076c:D2(lambda a,b:a+b),0x40000894:D2(lambda a,b:a-b),0x40000848:D2(lambda a,b:a*b),0x400007b0:D2(div),
          0x40000770:F2(lambda a,b:a+b),0x40000898:F2(lambda a,b:a-b),0x40000854:F2(lambda a,b:a*b),0x400007bc:F2(div),
          0x400007fc:lambda r:ud(float(s32(r[0]))),0x4000080c:lambda r:ud(float(r[0])),0x40000800:lambda r:(uf(float(s32(r[0]))),),
          0x400007cc:lambda r:ud(f(r[0])),0x400008a4:lambda r:(uf(d(r[0],r[1])),),
          0x400007dc:lambda r:(fix(d(r[0],r[1])),),0x400007e4:lambda r:(fix(f(r[0])),),0x400007e8:lambda r:(u32(int(max(0,d(r[0],r[1])))),)})
        for a in(0x40000818,0x40000820,0x40000828,0x40000834,0x400007c4,0x40000864): H[a]=lambda r:(u32(cmp(d(r[0],r[1]),d(r[2],r[3]))),)
        def adc(r):
            ch=2 if s.nadc%2 else 1; s.nadc+=1; return (u32(s.inp[ch]),)
        s.nadc=0
        H.update({0x4038bece:lambda r:(0,),0x4202b49c:lambda r:(0,),0x4202b58a:lambda r:(0,),0x4201cb00:lambda r:(0,),0x4201cc8e:adc,
          0x42020348:lambda r:(s.ms,),0x42020368:lambda r:(0,),0x4200234c:lambda r:(0,),0x42002464:lambda r:(0,),0x4038c94e:lambda r:(0,),
          0x4201e1ac:lambda r:(u32(int((s32(r[0])-s32(r[1]))*(s32(r[4])-s32(r[3]))/(s32(r[2])-s32(r[1]))+s32(r[3]))),),
          0x42003b56:lambda r:(s.pwm.append((r[0],r[1])),(0,))[1]})
        def tick(r):
            s.loops+=1; s.ms+=1000
            if s.loops>s.n: u.emu_stop()
            else: s.snap()
            return (0,)
        H[0x4038c8a6]=tick
        for a in H:
            u.mem_write(a,b'\x82\x80'); u.hook_add(UC_HOOK_CODE,s.hk,None,a,a)
        s.out=[]
    def hk(s,u,a,sz,_):
        r=[u.reg_read(X[10+i]) for i in range(6)]; s.calls[a]=s.calls.get(a,0)+1
        for i,v in enumerate(s.H[a](r)): u.reg_write(X[10+i],u32(v))
    def dbl(s,a,v=None):
        if v is None: return struct.unpack('<d',s.u.mem_read(a,8))[0]
        s.u.mem_write(a,struct.pack('<d',v))
    def snap(s):
        if s.loops>1: s.out.append(s.read())
        i=s.loops-1; s.inp={1:s.seq[i][0],2:s.seq[i][1]}
    def read(s): return (s.dbl(0x3fc9ad48),s.dbl(0x3fc9ad58),s.dbl(0x3fc9ae00))
    def thermo(s,seq,weights=(0x41,0x41,0x55,0x41)):
        """run the real thermometry task over a sequence of (BT uV, ET uV)"""
        for a,w in zip((0x3fc9584c,0x3fc958b8,0x3fc95974,0x3fc95980),weights): s.u.mem_write(a,struct.pack('<IIB',w,0,1))
        s.u.mem_write(s.gp-0x7d9,b'\1'); s.seq=seq; s.n=len(seq); s.loops=0; s.out=[]; s.nadc=0
        s.u.reg_write(X[3],s.gp); s.u.reg_write(X[2],0x3fcd0000); s.u.reg_write(X[1],0x50000000)
        try: s.u.emu_start(0x42002514,0x50000000)
        except UcError as e: raise Fault(f'{e} pc={s.u.reg_read(UC_RISCV_REG_PC):#x}')
        s.out.append(s.read()); return s.out
def T(uv,bits_mv=False):
    v=int(uv/1000) if bits_mv else uv/1000
    return (1000*v/(3300-v)-100)/.38
