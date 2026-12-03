from pathlib import Path
import json, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from subprocess import run
root=Path(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
for src,name in [('gateway.dot','fig_22A_1_gateway.png'),('turn_state.dot','fig_22A_2_turn_state.png')]:
    run(['dot','-Tpng',str(Path(__file__).parent/src),'-o',str(out/name)],check=True)
rows=json.loads(root.read_text())['scenarios']
fig,ax=plt.subplots(figsize=(8,4.5)); x=list(range(len(rows))); w=.36
ax.bar([i-w/2 for i in x],[r['unfenced_stale_ms_assumption'] for r in rows],w,label='Unfenced: assumed counterfactual',color='#d97706')
ax.bar([i+w/2 for i in x],[r['fenced_stale_ms_played'] for r in rows],w,label='Fenced: simulated playback',color='#2563eb')
ax.scatter([i+w/2 for i in x],[0]*len(x),color='#2563eb',s=20,zorder=5,clip_on=False)
ax.set_xticks(x,[f"{r['queued']}+{r['late']}" for r in rows]);ax.set_xlabel('Queued + late frames (20 ms per frame)');ax.set_ylabel('Stale output duration (logical ms)');ax.set_title('Nine local interruption scenarios');ax.legend(loc='upper left',fontsize=9);ax.set_ylim(0,160);ax.grid(axis='y',alpha=.2);fig.tight_layout();fig.savefig(out/'fig_22A_3_simulation.png',dpi=180);plt.close(fig)
