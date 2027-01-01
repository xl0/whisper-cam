"""Where do the batteries get their heat from, and what helps? The plate of case_heat.py with a node for each battery, which gives heat to the
core or, where that is cut out, through well and front to the air; to the screen's side; through back piece and door to the air. Thin layout: foam of
3 mm behind the microphone board, 3 mm more aluminium round the computer's chip. Prints the table.

    uv run --group docs python docs/simulations/case_heat/battery.py
"""
import numpy as np

import case_heat as c
from concurrent.futures import ProcessPoolExecutor
def solve(module=5,screen=4,carrier=1.5,array=2.4,own=.15,core_h=50,out_h=3.0,cut=0,skin=.0125,film=10.,back_split=False,metal_door=0,floor=1.0,well=False,edge=0.):
    """battery: one node a side. core_h: W/m2K core to battery (0.3 mm of air and a sheet: 50; 2 mm foam: 18; 5 mm: 7).
    out_h: battery through back piece and door to the outer air, per m2 of its 71 x 38 face. cut: 1 = slot in the core round the batteries"""
    nx,nz=round(c.W/c.CELL),round(c.H/c.CELL); x=(np.arange(nx)+.5)*c.CELL-c.W/2; z=(np.arange(nz)+.5)*c.CELL
    X,Z=np.meshgrid(x,z); T=c.THICK+.003*((abs(X-.006)<.035)&(Z>.095)&(Z<.155)); n=nx*nz; a=c.CELL**2; N=n+3; A=np.zeros((N,N)); q=np.zeros(N)
    def join(p,r,g): A[p,p]+=g;A[r,r]+=g;A[p,r]-=g;A[r,p]-=g
    under=abs(X)<c.BOARD/2; chip=(abs(X-.006)<.009)&(abs(Z-.1245)<.009); zone=(Z>.005)&(Z<.046)&(abs(X)>.035)&(abs(X)<.114); T=np.where(zone,T*floor+1e-7,T); wr=.002/.2 if well else 0.; gone=floor==0
    h=lambda t,u:2*t*u/(t+u)
    for j in range(nz):
        for i in range(nx):
            p=j*nx+i
            if i+1<nx: join(p,p+1,c.K_ALU*h(T[j,i],T[j,i+1]))
            if j+1<nz: join(p,p+nx,c.K_ALU*h(T[j,i],T[j+1,i])*(.15 if cut and abs(z[j]-.048)<.0021 else 1))
            if not(zone[j,i] and gone): A[p,p]+=a/(.003/.04+.02+1/film) if under[j,i] else a/(skin+1/film)
            A[p,p]+=film*c.RIM*c.CELL*((i in(0,nx-1))+(j in(0,nz-1)))
            if zone[j,i] and gone:
                b=n+1+(x[i]>0); A[p,p]+=1e-3; rf=(.003/.04+.02+1/film) if under[j,i] else (skin+1/film); A[p,p]-=0
                A[b,b]+=a/(rf+wr+1/core_h)                         # its front: through well, foam and board, or through the skin
            elif zone[j,i]: join(p,n+1+(x[i]>0),a/(1/core_h+wr))
            else: join(p,n,c.INSIDE*a)
            q[p]+=module*chip[j,i]/chip.sum()+.6*array*under[j,i]/under.sum()
    f=.0708*.0384
    for s in (0,1):
        b=n+1+s; q[b]+=own; A[b,b]+=1/(1/(out_h*f)+wr/f); join(b,n,(1/(1/5.0+wr)*(f*.45+.07*.02))*(0 if back_split else 1)); A[b,b]+=0
    ring=((abs(Z-.048)<.003)|(Z<.005))&(abs(X)>.035)&(abs(X)<.114)|((Z<.046)&(Z>.005)&((abs(X)>.114)|((abs(X)<.035)&(abs(X)>.030))))
    for s in (0,1):
        w=np.argwhere(ring&((X>0)==bool(s)))
        for j,i in w: join(n+1+s,j*nx+i,edge/len(w))
    A[n,n]+=a*n/(.0025/.2*.4+1/film); q[n]=screen+carrier
    t=np.linalg.solve(A,q); P=t[:n].reshape(nz,nx); return t[n+1:].mean(), P[~zone].mean(), P[chip].max()+module*c.PAD[0]/c.PAD[1]/c.CHIP_SIZE**2
Z0 = dict(module=0, screen=0, carrier=0, array=0, own=0)
W = dict(well=True, floor=0, edge=.02)                       # 1.5 mm of air between well and core, rim open below
cases = {"against the core": {}, "  of it by computer": dict(Z0, module=5), "  screen": dict(Z0, screen=4), "  carrier": dict(Z0, carrier=1.5),
         "  microphone board": dict(Z0, array=2.4), "  batteries themselves": dict(Z0, own=.15), "metal door": dict(out_h=8),
         "plastic well, core whole": dict(well=True), "well, core 1 mm there": dict(well=True, floor=.4), "well, core cut out": W,
         "well, cut out, but touching all round": dict(W, edge=.1), "well, cut out, metal door": dict(W, out_h=8),
         "computer 3 W, screen dimmed": dict(W, module=3, screen=2.5), "12 W, against the core": dict(module=12), "12 W, well, cut out": dict(W, module=12)}
def job(k): return k,solve(**cases[k])
if __name__=='__main__':
    with ProcessPoolExecutor(3) as p:
        for k,(b,co,back) in p.map(job,cases): print(f'{k:52} battery +{b:5.1f}  core (rest) +{co:5.1f}  computer chip +{back:5.1f}')
