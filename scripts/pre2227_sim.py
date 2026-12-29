"""Synthetic-only crossed game/player experiment. Run from the project root."""
import json
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t, norm

CFG=json.loads(Path('config/pre2227.json').read_text())
H=np.array([1,3,5])
GAME=np.repeat(np.arange(48),32)
SPELL=np.repeat(np.arange(192),8)
POS=np.tile(np.arange(8),192)
NORMAL=norm.ppf(1-.05/8)
CRITICAL=t.ppf(1-.05/8,np.arange(1,65))

def generate(rng, case):
    player=rng.integers(64,size=192)[SPELL]
    ability=player%2
    role=(SPELL%4!=0).astype(int)
    state=2*ability+role
    exposure=rng.random(len(GAME)) < (.15+.2*state)
    if case=='A05':
        exposure &= state!=0  # two outs impossible for histories starting with an out, same half
    if case=='A01_rare':
        exposure=rng.random(len(GAME))<.98
    hidden=rng.integers(2,size=len(GAME))
    continuation=np.ones(len(GAME),bool)
    if case.startswith('A06'):
        chance=.2+.6*(ability==exposure)
        if case=='A06_hidden':
            chance*=np.where(hidden==exposure,.9,.3)
        continuation=rng.random(len(GAME))<chance
    end=rng.integers(8,13,size=48)[GAME]
    change=rng.integers(8,13,size=192)[SPELL]
    clock=POS[:,None]+H-1
    game_end=clock>=end[:,None]
    replaced=(~continuation[:,None])|(clock>=change[:,None])
    missing=rng.random(clock.shape)<.01
    obs=(~game_end)&(~replaced)&(~missing)
    base=.20+.06*ability+.04*role+rng.uniform(-.045,.045,64)[player]+rng.uniform(-.045,.045,48)[GAME]
    base+=.10*hidden
    effect=np.zeros((len(GAME),3))
    if case=='immediate': effect[:,0]=.10
    if case=='decay': effect[:]=[.10,.075,.05]
    if case=='opposite': effect[:]=(.08*(2*role-1))[:,None]
    prob=base[:,None]+exposure[:,None]*effect
    assert prob.min()>0 and prob.max()<1
    # A common endpoint innovation induces overlapping-window dependence.
    innovation=rng.random((192,12))[SPELL[:,None],clock]
    y=innovation<prob
    assoc=effect+(.05 if case=='A06_hidden' else 0)
    return player,state,exposure,obs,y,assoc,[game_end.sum(),((~game_end)&replaced).sum(),((~game_end)&(~replaced)&missing).sum()]

def collect(ids, influence, n):
    return np.stack([np.bincount(ids,weights=v,minlength=n) for v in influence.T],axis=1)

def contrasts(data):
    player,state,x,obs,y,assoc,loss=data
    estimate=[];truth=[];scores=[];guard=True
    for h in range(3):
        key=2*state+x
        n=np.bincount(key[obs[:,h]],minlength=8).reshape(4,2)
        supported=n.min(1)>=2
        keep=obs[:,h]&supported[state]
        if not keep.any(): return None
        guard &= n[supported].min()>=10 and all(len(np.unique(player[keep&(x==g)]))>=20 for g in (0,1))
        means=np.bincount(key[keep],weights=y[keep,h],minlength=8)/np.maximum(n.ravel(),1)
        weights=n.sum(1)/keep.sum()
        w=(2*x.astype(float)-1)*weights[state]/np.maximum(n.ravel()[key],1)*keep
        estimate.append(np.sum(w*y[:,h]))
        truth.append(assoc[keep,h].mean())
        scores.append(w*(y[:,h]-means[key]))
    scores=np.column_stack(scores)
    scores=np.column_stack((scores,scores[:,1:].mean(axis=1)))
    def extend(v): return np.r_[v,np.mean(v[1:])]
    return extend(estimate),extend(truth),scores,guard

def evaluate(rng,case):
    data=generate(rng,case)
    player=data[0]
    result=contrasts(data)
    for method in CFG['methods']:
        start=time.perf_counter()
        row=dict(method=method,game_end=data[-1][0],replaced=data[-1][1],missing=data[-1][2])
        row.update({f'obs{h}':data[3][:,i].mean() for i,h in enumerate(H)})
        if result is None or (method=='guarded_t' and not result[3]):
            yield dict(row,status='hold',ms=(time.perf_counter()-start)*1000)
            continue
        est,true,score,_=result
        g=collect(GAME,score,48);p=collect(player,score,64)
        both=collect(SPELL,score,192) if len(set(zip(GAME[::8],player[::8])))==192 else collect(GAME*64+player,score,3072)
        count=lambda a:max(2,np.any(a!=0,axis=1).sum())
        variance=lambda a:(a*a).sum(0)*count(a)/(count(a)-1)
        if method=='player_normal':
            se=np.sqrt(variance(p));crit=NORMAL
        elif method=='wild_additive':
            # Independent wild multipliers on game and player influences. Conservative intersection counted twice.
            boot=np.einsum('ij,jk->ik',rng.choice([-1.,1.],(CFG['bootstrap'],48)),g) + np.einsum('ij,jk->ik',rng.choice([-1.,1.],(CFG['bootstrap'],64)),p)
            se=np.sqrt(variance(p)+variance(g))
            crit=np.quantile(np.max(abs(boot)/np.maximum(se,1e-12),axis=1),.95,method='higher')
        else:
            se=np.sqrt(np.maximum(variance(p)+variance(g)-variance(both),0))
            crit=CRITICAL[min(count(p),count(g))-2]
        if (se<=0).any():
            yield dict(row,status='variance_failure',ms=(time.perf_counter()-start)*1000)
            continue
        bound=crit*se
        sig=abs(est)>bound
        for i,label in enumerate(['1','3','5','late']):
            for k,v in [('est',est),('truth',true),('halfwidth',bound),('reject',sig)]:
                row[k+label]=v[i]
        row.update(false_any=bool((sig&np.isclose(true,0)).any()),cover_all=bool((abs(est-true)<=bound).all()),
            persistent=bool(sig[0] and sig[3] and (est*est[0]>0).all()),status='ok',ms=(time.perf_counter()-start)*1000)
        yield row

if __name__=='__main__':
    folder=Path(sys.argv[1])
    folder.mkdir()
    started=time.perf_counter()
    for stage,seed in [('pilot',CFG['selection_seed']),('evaluation',CFG['evaluation_seed'])]:
        rows=[]
        for idx,case in enumerate(CFG['cases']):
            n=CFG['pilot'] if stage=='pilot' else CFG['null_reps'] if case in CFG['cases'][:5] else CFG['other_reps']
            rng=np.random.default_rng([seed,idx])
            for rep in range(n):
                for row in evaluate(rng,case): rows.append(dict(case=case,rep=rep,**row))
        pd.DataFrame(rows).to_csv(folder/(stage+'.csv.gz'),index=False)
    (folder/'elapsed.txt').write_text(str(time.perf_counter()-started))
