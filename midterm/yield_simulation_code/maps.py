import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib import font_manager as fm
fp=[f for f in fm.findSystemFonts() if 'NotoSansCJK' in f and 'Regular' in f]
fm.fontManager.addfont(fp[0]); plt.rcParams['font.family']=fm.FontProperties(fname=fp[0]).get_name()
from yieldsim import wafer, dies, R, DIE, A_TH, D0, ADIE
import yieldsim
from model import area
sc=[('A  기존 (Rq 11.6 nm, (111) 26 %)',11.6,0.26),('D  본 설계 (Rq 3.2 nm, (111) 97 %)',3.2,0.97),('E  본 설계 + 정밀 CMP (Rq 1.4 nm)',1.4,0.97)]
fig,axs=plt.subplots(1,3,figsize=(12,4.6),dpi=200)
for ax,(nm,q,f) in zip(axs,sc):
    g=np.random.default_rng(7)
    A,ok=wafer(q,f,250,30,seed=62)
    # particle flag recompute same seed sequence
    ax.add_patch(Circle((0,0),75,fc='#F3F6F9',ec='#5D7185',lw=1.2))
    for (x,y),a,o in zip(dies,A,ok):
        c='#16A6C2' if o else ('#E07A3F' if a<A_TH else '#9AA7B4')
        ax.add_patch(Rectangle((x-DIE/2+0.4,y-DIE/2+0.4),DIE-0.8,DIE-0.8,fc=c,ec='white',lw=0.6))
    ax.set_xlim(-78,78);ax.set_ylim(-78,78);ax.set_aspect('equal');ax.axis('off')
    ax.set_title(nm,fontsize=12,color='#092958',fontweight='bold')
    ax.text(0,-90,f'수율 {ok.mean()*100:.1f} %  ({ok.sum()}/{len(ok)} 다이)',ha='center',fontsize=13,color='#092958',fontweight='bold')
from matplotlib.patches import Patch
fig.legend(handles=[Patch(color='#16A6C2',label='합격 (접합 면적률 ≥ 80 %)'),Patch(color='#E07A3F',label='불량: 접합 면적 부족'),Patch(color='#9AA7B4',label='불량: 입자 결함')],loc='lower center',ncol=3,frameon=False,fontsize=11)
plt.subplots_adjust(bottom=0.16,top=0.92,wspace=0.05)
plt.savefig('wafermaps.png',facecolor='white')
