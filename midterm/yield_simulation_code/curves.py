import numpy as np, json
from yieldsim import Y, wafer, N, dies, R
from model import area
res={}
Rqs=[0.5,1.0,1.4,2.0,2.5,3.2,4.0,5.0,6.5,8.0,11.6]
res['Rq']=Rqs
res['Y_Rq_30']=[Y(q,0.97,250,30,n=100)[0]*100 for q in Rqs]
res['Y_Rq_60']=[Y(q,0.97,250,60,n=100)[0]*100 for q in Rqs]
res['A_Rq_30']=[float(area(q,0.97,250,30))*100 for q in Rqs]
ts=[10,20,30,40,50,60,90,120]
res['t']=ts
for q in (11.6,6.5,3.2,1.4):
    res[f'Y_t_{q}']=[Y(q,0.97,250,t,n=100)[0]*100 for t in ts]
Ts=[150,175,200,225,250,275,300]
res['T']=Ts
for nm,q,f in [('sp',3.2,.97),('nt',6.5,1.0),('rand',11.6,.26)]:
    res[f'A_T_{nm}']=[float(area(q,f,T,30))*100 for T in Ts]
# time to reach 90% yield at 250C
def t90(q):
    lo,hi=1,600
    if Y(q,0.97,250,hi,n=60)[0]<0.9: return None
    for _ in range(14):
        mid=(lo+hi)/2
        (lo,hi)=(mid,hi) if Y(q,0.97,250,mid,n=60)[0]<0.9 else (lo,mid)
    return hi
res['t90']={q:t90(q) for q in (1.4,3.2,6.5,11.6)}
sc=[('A',11.6,0.26),('B',3.2,0.26),('C',11.6,0.97),('D',3.2,0.97),('E',1.4,0.97)]
res['sc']={k:{'30':Y(q,f,250,30),'60':Y(q,f,250,60),'A30':float(area(q,f,250,30)),'A60':float(area(q,f,250,60))} for k,q,f in sc}
json.dump(res,open('res.json','w'),indent=1,ensure_ascii=False)
print(json.dumps(res,indent=0)[:3000])
