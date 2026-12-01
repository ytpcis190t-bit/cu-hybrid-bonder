import numpy as np
kB=8.617e-5; T0=473.15; a=0.3615; d=a/np.sqrt(3)
Ea=0.338; K=1.759; r=1e-4  # cm
# Liu Table 1 (cm2/s): ratio (100)/(111)
TT=np.array([150,200,250,300])+273.15
D111=np.array([6.85e-6,9.42e-6,1.22e-5,1.51e-5]); D100=np.array([2.15e-10,1.19e-9,4.74e-9,1.48e-8])
def ratio100(T): return np.exp(np.interp(T,TT,np.log(D100/D111)))
def Ds(T,f):
    d111=1e-7*np.exp(-Ea/kB*(1/T-1/T0))
    return f*d111+(1-f)*d111*ratio100(T)
def treq(Rq,f,TC):
    T=TC+273.15; m=6.9*Rq/d; kTs=670*T/T0
    return m*kTs*r**2/(2*Ds(T,f))
def area(Rq,f,TC,tmin): return 1-np.exp(-K*tmin*60/treq(Rq,f,TC))
if __name__=='__main__':
    for nm,Rq,f in [('sp',3.2,.97),('nt',6.5,1.0),('rand',11.6,.26)]:
        print(nm,[round(float(area(Rq,f,T,30)),2) for T in (150,200,250,300)])
    print('cal 200C 60min',area(3.2,.97,200,60))
    for Rq,f in [(11.6,.26),(3.2,.26),(11.6,.97),(3.2,.97)]: print(Rq,f,round(float(area(Rq,f,250,30)),2))
    print('t_req s sp200', treq(3.2,.97,200), 'm', 6.9*3.2/d)
