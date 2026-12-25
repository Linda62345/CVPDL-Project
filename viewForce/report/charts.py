"""Draws the three charts of the report into fig/."""
from pathlib import Path
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'serif','font.size':8,'axes.spines.top':False,'axes.spines.right':False,
 'axes.edgecolor':'#666666','axes.labelcolor':'#191919','xtick.color':'#666666','ytick.color':'#666666','axes.grid':True,'grid.color':'#e5e5e5','grid.linewidth':0.6,'axes.axisbelow':True})
B,O,A='#257de0','#f47230','#00b894'
F=str(Path(__file__).resolve().parent/'fig')+'/'
import numpy as np
# background drift
data={'Billiards + dominoes':([0.9,3.0,7.0,10.6,13.6],[0.9,3.4,4.7,5.0,5.1]),
'Chess':([4.3,7.0,10.3,13.3,14.7],[4.3,6.3,8.3,9.5,10.7]),
'Tennis (fine texture)':([9.3,9.7,10.3,10.9,11.7],[9.3,9.9,9.8,10.1,11.6]),
'Melon':([2.0,5.0,8.9,12.6,14.0],[2.0,2.1,2.6,2.7,2.1])}
fig,axs=plt.subplots(1,4,figsize=(7.1,1.6),sharey=True)
for ax,(k,(n,l)) in zip(axs,data.items()):
    r=[1,2,3,4,5]
    ax.plot(r,n,'--s',color=O,lw=1.5,ms=4,label='Naive chaining')
    ax.plot(r,l,'-o',color=B,lw=1.5,ms=4,label='Layer 1 (ours)')
    ax.set_title(k,fontsize=8); ax.set_xticks(r); ax.set_xlabel('Round'); ax.set_ylim(0,16)
    ax.text(5.15,n[-1]+(0.9 if abs(n[-1]-l[-1])<1.5 else 0),f'{n[-1]}',fontsize=6.5,va='center'); ax.text(5.15,l[-1]-(0.9 if abs(n[-1]-l[-1])<1.5 else 0),f'{l[-1]}',fontsize=6.5,va='center')
axs[0].set_ylabel('Static-region drift')
axs[0].legend(frameon=False,fontsize=7,loc='upper left')
fig.tight_layout(); fig.savefig(F+'chart_drift.pdf'); plt.close(fig)
# moved-region dirt
fig,axs=plt.subplots(1,2,figsize=(3.45,1.75),sharey=True)
r=[2,3,4,5,6,7,8]
axs[0].plot(r,[3.3,8.6,13.6,20.3,24.0,27.7,34.7],'--s',color=O,lw=1.5,ms=3.5,label='Naive')
axs[0].plot(r,[4.5,8.9,12.9,19.0,21.6,26.0,34.3],':^',color=A,lw=1.5,ms=3.5,label='Layer 1 only')
axs[0].plot(r,[5.4,7.6,8.3,8.3,9.0,8.3,8.3],'-o',color=B,lw=1.5,ms=3.5,label='Layer 1 + patch (ours)')
axs[0].set_title('Billiards + dominoes',fontsize=8); axs[0].set_xticks(r)
r=[2,3,4,5]
axs[1].plot(r,[9.6,14.6,20.4,23.0],'--s',color=O,lw=1.5,ms=3.5)
axs[1].plot(r,[7.6,12.5,18.5,22.0],':^',color=A,lw=1.5,ms=3.5)
axs[1].plot(r,[4.2,4.5,4.8,4.3],'-o',color=B,lw=1.5,ms=3.5)
axs[1].set_title('Melon',fontsize=8); axs[1].set_xticks(r)
for ax in axs: ax.set_xlabel('Round'); ax.set_ylim(0,38)
axs[0].set_ylabel('Moved-region residual')
fig.legend(*axs[0].get_legend_handles_labels(),frameon=False,fontsize=6.5,loc='upper center',ncol=3,bbox_to_anchor=(0.55,1.02))
fig.tight_layout(rect=(0,0,1,0.9)); fig.savefig(F+'chart_moved.pdf'); plt.close(fig)

# ---- angle vs generated area ----
gen={-24:[13.15,16.29,10.04,10.14,25.74,10.2,22.96,13.28],0:[0,0,1.08,0,0.84,3.56,0,0],12:[9.8,9.2,6.23,8.94,22.78,10.45,14.82,14.7],36:[38.6,15.45,10.35,21.8,67.62,10.11,59.86,28.07]}
fig,ax=plt.subplots(figsize=(3.45,1.7))
rng=np.random.default_rng(0)
for i,(a,v) in enumerate(gen.items()):
    xs=i+rng.uniform(-0.12,0.12,len(v)); ax.scatter(xs,v,s=14,color=B,edgecolor='white',linewidth=0.6,zorder=3)
    m=float(np.median(v)); ax.plot([i-0.25,i+0.25],[m,m],color='#191919',lw=1.5,zorder=4); ax.text(i,76,f'med. {m:.0f}%',fontsize=6.5,ha='center',color='#191919')
ax.set_xticks(range(4),['$-24^\\circ$','$0^\\circ$','$+12^\\circ$','$+36^\\circ$']); ax.set_xlim(-0.5,3.5); ax.set_ylim(-3,84)
ax.set_ylabel('Inpainted area (%)'); ax.set_xlabel('View angle'); ax.grid(axis='x',visible=False)
fig.tight_layout(); fig.savefig(F+'chart_angle_area.pdf'); plt.close(fig)
