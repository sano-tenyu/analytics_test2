"""Calibrate synthetic common-support comparisons from aggregate proxy observation rates."""
import argparse
from pathlib import Path
from statistics import NormalDist
import numpy as np
import pandas as pd
from scipy.stats import norm

G=np.repeat(np.arange(96),24)
I=np.repeat(np.arange(384),6)
PITCHER_N=120
def cluster(ids,u,n):
    return np.column_stack([np.bincount(ids,weights=x,minlength=n) for x in u.T])

def once(rng, rates, case):
    pitch=rng.integers(PITCHER_N,size=384)[I]
    state=2*(pitch%6)+(I%2)
    H=rng.random(len(G))<np.clip(rates['exposed']+.04*(state-5),.035,.965)
    if case=='rare':
        H=rng.random(len(G))<.985
    if rates['hypothesis']=='A05_proxy':
        H[state==0]=False
    draw=rng.random(len(G))
    seen=draw[:,None]<np.where(H[:,None],rates['E'],rates['C'])
    base=.32+.03*(state-5)/5+rng.normal(0,.022,96)[G]+rng.normal(0,.022,PITCHER_N)[pitch]
    effect=np.array({'null':[0,0,0],'rare':[0,0,0],'immediate':[.08,0,0],'persistent':[.08,.06,.04]}[case])
    offsets=np.tile(np.arange(6),384)[:,None]+np.array([0,2,4])
    y=rng.random((384,10))[I[:,None],offsets]<(base[:,None]+H[:,None]*effect)
    key=state*2+H
    estimates=[]; influences=[]
    for k in range(3):
        n=np.bincount(key[seen[:,k]],minlength=24).reshape(12,2)
        supports=n.min(1)>=2
        eligible=seen[:,k]&supports[state]
        if not eligible.any():
            return None
        mean=np.bincount(key[eligible],weights=y[eligible,k],minlength=24)/n.ravel().clip(1)
        weights=n.sum(1)[state]/eligible.sum()/n.ravel()[key].clip(1)
        contrast=weights*(2*H-1)*eligible
        influences.append(contrast*(y[:,k]-mean[key]))
        estimates.append(np.sum(contrast*y[:,k]))
    scores=np.column_stack(influences)
    scores=np.column_stack([scores,scores[:,1:].mean(1)])
    est=np.r_[estimates,np.mean(estimates[1:])]
    truth=np.r_[effect,np.mean(effect[1:])]
    ug=cluster(G,scores,96)
    up=cluster(pitch,scores,PITCHER_N)
    se=np.sqrt((ug**2).sum(0)+(up**2).sum(0))
    if not np.isfinite(se).all() or (se<=0).any():return None
    boot=np.einsum('rg,gk->rk',rng.choice([-1,1],size=(399,96)),ug)+np.einsum('rp,pk->rk',rng.choice([-1,1],size=(399,PITCHER_N)),up)
    crit=np.quantile(abs(boot)/se,1-np.array([.025,.00625,.00625,.00625]),axis=0,method='higher').diagonal()
    # The time family uses all four contrasts, including h1 at the 8-slot level.
    time_crit=np.quantile(abs(boot)/se,1-.00625,axis=0,method='higher')
    bound=time_crit*se
    time_sig=abs(est)>bound
    primary=abs(est[0])>crit[0]*se[0]
    zero=truth==0
    return dict(primary=int(primary),false_primary=int(primary and zero[0]),false_time=int(np.any(time_sig&zero)),
      persistence=int(primary and time_sig[0] and time_sig[3] and np.all(est*est[0]>0)),
      covered=int(np.all(abs(est-truth)<=bound)),rmse_h1=(est[0]-truth[0])**2)

def run(root):
    table=pd.read_csv(root/'design/support_and_ess.csv')
    settings=[]
    for h,g in table.groupby('hypothesis',sort=True):
        group=g[g.endpoint.isin(['h1','h3','h5'])].groupby(['endpoint','arm'])[['origin','observable']].sum()
        rates={arm:[group.loc[(k,arm),'observable']/group.loc[(k,arm),'origin'] for k in ['h1','h3','h5']] for arm in ['E','C']}
        e,c=[group.loc[('h1',arm),'origin'] for arm in ['E','C']]
        settings.append(dict(hypothesis=h,exposed=e/(e+c),**rates))
    reps=[]
    for si,rates in enumerate(settings):
        for ci,case in enumerate(['null','rare','immediate','persistent']):
            rng=np.random.default_rng([11701,si,ci])
            for r in range(2000 if case in ['null','rare'] else 500):
                res=once(rng,rates,case)
                reps.append(dict(hypothesis=rates['hypothesis'],case=case,rep=r,status='hold' if res is None else 'ok',**(res or {})))
    frame=pd.DataFrame(reps)
    frame.to_csv(root/'design/synthetic_reps.csv.gz',index=False,compression='gzip',mode='x')
    out=[]
    for case,g in frame.groupby('case'):
        paired=g.pivot(index='rep',columns='hypothesis',values=['status','false_primary','false_time','covered','primary','persistence','rmse_h1'])
        ok=paired.status.eq('ok').all(axis=1)
        for label,condition in [('primary_fwer',paired.false_primary.eq(1).any(axis=1)),('time_fwer',paired.false_time.eq(1).any(axis=1)),('joint_time_coverage',paired.covered.eq(1).all(axis=1)),('both_primary',paired.primary.eq(1).all(axis=1)),('any_persistence',paired.persistence.eq(1).any(axis=1))]:
            n=int(ok.sum()); k=int((condition&ok).sum())
            p=k/n if n else np.nan; z=norm.ppf(.975)
            upper=(p+z*z/(2*n)+z*np.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n) if n else np.nan
            out.append(dict(case=case,metric=label,n=n,total=len(ok),success=n/len(ok),estimate=p,wilson_upper=upper,count=k,
                            synthetic_games=96,bootstrap=399,seed=11701,note='設計上の観測率と群比に基づく近似。実際の試合や投手に外挿しない'))
    pd.DataFrame(out).to_csv(root/'design/synthetic_calibration.csv',index=False,mode='x')
    pd.DataFrame(settings).to_json(root/'design/synthetic_settings.json',orient='records',indent=2)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    run(parser.parse_args().root)
