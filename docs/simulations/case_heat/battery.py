"""Where do the batteries get their heat from, and what helps? The plate of case_heat.py with a node for each battery, which gives heat to the
core, to the screen's side and through back piece and door to the outer air. Thin layout: foam of 3 mm behind the microphone board, 3 mm more
aluminium round the computer's chip. Prints the table.

    uv run --group docs python docs/simulations/case_heat/battery.py
"""
import sys
import numpy as np

import case_heat as c
from concurrent.futures import ProcessPoolExecutor
def solve(module=5,screen=4,carrier=1.5,array=2.4,own=.15,core_h=50,out_h=3.0,cut=0,skin=.0125,film=10.,back_split=False,metal_door=0):
    """battery: one node a side. core_h: W/m2K core to battery (0.3 mm of air and a sheet: 50; 2 mm foam: 18; 5 mm: 7).
    out_h: battery through back piece and door to the outer air, per m2 of its 71 x 38 face. cut: 1 = slot in the core round the batteries"""
    nx,nz=round(c.W/c.CELL),round(c.H/c.CELL); x=(np.arange(nx)+.5)*c.CELL-c.W/2; z=(np.arange(nz)+.5)*c.CELL
    X,Z=np.meshgrid(x,z); T=c.THICK+.003*((abs(X-.006)<.035)&(Z>.095)&(Z<.155)); n=nx*nz; a=c.CELL**2; N=n+3; A=np.zeros((N,N)); q=np.zeros(N)
    def join(p,r,g): A[p,p]+=g;A[r,r]+=g;A[p,r]-=g;A[r,p]-=g
    under=abs(X)<c.BOARD/2; chip=(abs(X-.006)<.009)&(abs(Z-.1245)<.009); zone=(Z>.005)&(Z<.046)&(abs(X)>.035)&(abs(X)<.114)
    h=lambda t,u:2*t*u/(t+u)
    for j in range(nz):
        for i in range(nx):
            p=j*nx+i
            if i+1<nx: join(p,p+1,c.K_ALU*h(T[j,i],T[j,i+1]))
            if j+1<nz: join(p,p+nx,c.K_ALU*h(T[j,i],T[j+1,i])*(.15 if cut and abs(z[j]-.048)<.0021 else 1))
            A[p,p]+=a/(.003/.04+.02+1/film) if under[j,i] else a/(skin+1/film)
            A[p,p]+=film*c.RIM*c.CELL*((i in(0,nx-1))+(j in(0,nz-1)))
            if zone[j,i]: join(p,n+1+(x[i]>0),core_h*a)
            else: join(p,n,c.INSIDE*a)
            q[p]+=module*chip[j,i]/chip.sum()+.6*array*under[j,i]/under.sum()
    f=.0708*.0384
    for s in (0,1):
        b=n+1+s; q[b]+=own; A[b,b]+=out_h*f; join(b,n,(5.0*f*.45)*(0 if back_split else 1))
    A[n,n]+=a*n/(.0025/.2*.4+1/film); q[n]=screen+carrier
    t=np.linalg.solve(A,q); return t[n+1:].mean(), t[:n].reshape(nz,nx)[zone].mean(), t[n]
cases={
 'as is':{}, 'only computer 5 W':dict(screen=0,carrier=0,array=0,own=0),'only screen 4 W':dict(module=0,carrier=0,array=0,own=0),'only carrier 1.5 W':dict(module=0,screen=0,array=0,own=0),'only microphones':dict(module=0,screen=0,carrier=0,own=0),'only battery itself':dict(module=0,screen=0,carrier=0,array=0),
 '2 mm foam to the core':dict(core_h=18),'5 mm foam to the core':dict(core_h=7),
 '2 mm foam + metal door/back touching the battery':dict(core_h=18,out_h=14),'as is + metal door/back touching':dict(out_h=14),
 '5 mm foam + metal touching':dict(core_h=7,out_h=14),
 'screen at half brightness (2.5 W)':dict(screen=2.5),'slots in the core above the batteries':dict(cut=1),
 'slots + 2 mm foam + metal':dict(cut=1,core_h=18,out_h=14),
 'computer 12 W, as is':dict(module=12),'computer 12 W, 2 mm foam + metal':dict(module=12,core_h=18,out_h=14),'computer 3 W, screen 2.5 W':dict(module=3,screen=2.5)}
def job(k): return k,solve(**cases[k])
if __name__=='__main__':
    with ProcessPoolExecutor(3) as p:
        for k,(b,co,back) in p.map(job,cases): print(f'{k:52} battery +{b:5.1f}  core there +{co:5.1f}  back +{back:5.1f}')
