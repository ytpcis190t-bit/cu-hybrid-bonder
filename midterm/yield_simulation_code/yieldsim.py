import numpy as np, json
from model import area
rng=np.random.default_rng(2026)
W=150; EE=3; DIE=10; R=W/2-EE
xs=np.arange(-W/2,W/2,DIE)
dies=[(x+DIE/2,y+DIE/2) for x in xs for y in xs if all(np.hypot(x+dx,y+dy)<=R for dx in (0,DIE) for dy in (0,DIE))]
dies=np.array(dies); N=len(dies)
A_TH=0.80; D0=0.05; ADIE=(DIE/10)**2; CV=0.15; DT_EDGE=5.0
def wafer(Rq,f,T,t,seed=None,D0=D0):
    g=np.random.default_rng(seed)
    rho=np.hypot(dies[:,0],dies[:,1])/R
    s=np.sqrt(np.log(1+CV**2))
    Rq_d=Rq*np.exp(g.normal(-s*s/2,s,N))
    T_d=T-DT_EDGE*rho**2+g.normal(0,1.0,N)
    f_d=np.clip(g.normal(f,0.02,N),0,1)
    A=area(Rq_d,f_d,T_d,t)
    part=g.random(N)<np.exp(-D0*ADIE)
    ok=(A>=A_TH)&part
    return A,ok
def Y(Rq,f,T,t,n=200,D0=D0):
    ys=[wafer(Rq,f,T,t,seed=i,D0=D0)[1].mean() for i in range(n)]
    return float(np.mean(ys)), float(np.percentile(ys,2.5)), float(np.percentile(ys,97.5))
if __name__=='__main__':
    print('N dies',N)
    out={}
    sc=[('A 기존: 무배향 ECD Cu, CMP 없음',11.6,0.26),('B CMP만 적용',3.2,0.26),('C (111) 막만 적용',11.6,0.97),('D 본 설계: CMP+(111) 막',3.2,0.97),('E 본 설계+정밀 CMP',1.4,0.97)]
    for T,t in [(250,30),(250,60),(200,60)]:
        for nm,Rq,f in sc:
            print(T,t,nm,[round(v*100,1) for v in Y(Rq,f,T,t)], round(float(area(Rq,f,T,t)),3))
