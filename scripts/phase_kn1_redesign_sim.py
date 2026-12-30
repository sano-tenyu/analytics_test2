"""Synthetic-only comparison with fixed support and explicit estimands."""
import argparse
from statistics import NormalDist
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.linalg import lstsq
from pathlib import Path
ND=NormalDist()
N=1440
GAME=np.repeat(np.arange(90),16)
SPELL=np.repeat(np.arange(360),4)
def cluster(ids, scores, n):
    return (np.bincount(ids,weights=scores,minlength=n)**2).sum()*n/(n-1)

def simulate_once(rng,effect):
    pitcher=rng.integers(120,size=360)[SPELL]
    context=rng.integers(2,size=N)
    z=rng.uniform(-1,1,size=N)
    detail=rng.integers(4,size=N)
    group=rng.random(N)<expit(.1+2.5*z+1.7*context+.4*detail)
    structural=context==0
    structural &= detail==0
    group[structural]=False
    state=context*4+detail
    sub=(z>0).astype(int)
    dense=state*2+sub
    hard=~structural
    base=.27+.08*z+.065*z*z+.05*context+rng.normal(0,.022,90)[GAME]+rng.normal(0,.022,120)[pitcher]
    heterogeneous=effect*(1+z*.3)
    y=rng.random(N)<(base+group*heterogeneous)
    for name in ['exact','coarse','overlap','regression_same_support','nearest_same_context']:
        cells=dense if name in ('exact','overlap','regression_same_support') else state
        k=cells*2+group
        nb=np.bincount(k[hard],minlength=32).reshape(16,2)
        admitted=hard&(nb.min(axis=1)>=2)[cells]
        if not admitted.any():
            yield dict(method=name,status='hold')
            continue
        total=nb.sum(1)
        mass=total.astype(float)
        if name=='overlap':
            mass=nb.prod(1)/total.clip(1)
        mass[nb.min(1)<2]=0
        q=mass/mass.sum()
        contrast=np.zeros(N)
        for arm in (0,1):
            ids=admitted&(group==arm)
            sign=2*arm-1
            contrast[ids]=sign*q[cells[ids]]/nb[cells[ids],arm]
        true_q=q[cells]/total[cells].clip(1)*admitted
        if name=='regression_same_support':
            # Group-specific quadratic model, averaged over the exact-support target.
            target=np.column_stack([np.ones(N),z,z*z,context,detail])
            for arm in (0,1):
                idx=np.flatnonzero(admitted&(group==arm))
                contrast[idx]=(2*arm-1)*lstsq(target[idx].T,np.sum(target*true_q[:,None],axis=0))[0]
        if name=='nearest_same_context':
            contrast[:]=0
            pairs=[]
            for c in np.unique(cells[admitted]):
                a=np.flatnonzero(admitted&(cells==c)&group)
                b=np.flatnonzero(admitted&(cells==c)&~group)
                for i in a:
                    if not len(b):continue
                    j=b[np.argmin(abs(z[b]-z[i]))]
                    if abs(z[j]-z[i])<=.2:
                        pairs.append((i,j))
            if not pairs:
                yield dict(method=name,status='hold')
                continue
            a,b=np.asarray(pairs).T
            np.add.at(contrast,a,1/len(a));np.add.at(contrast,b,-1/len(a))
            true_q=np.bincount(a,minlength=N)/len(a)
            admitted=contrast!=0
        e=float(np.sum(contrast*y))
        truth=float(np.sum(true_q*heterogeneous))
        unsigned=contrast*np.where(group,1,-1)
        # Center the group/cell outcome. Cluster sums retain dependence in each axis.
        means=np.bincount(k[admitted],weights=y[admitted],minlength=32)/np.bincount(k[admitted],minlength=32).clip(1)
        if name=='regression_same_support':
            base_pred=np.zeros(N)
            for arm in (0,1):
                idx=admitted&(group==arm)
                coef=lstsq(target[idx],y[idx])[0]
                base_pred[idx]=np.einsum('ij,j->i',target[idx],coef)
        else: base_pred=means[k]
        score=contrast*(y-base_pred)
        var=cluster(GAME,score,90)+cluster(pitcher,score,120)
        ci=1.96*np.sqrt(var)
        ess=lambda j:1/np.sum(contrast[j]**2)
        zz=(np.sum(contrast*z))/np.std(z)
        yield dict(method=name,status='ok',estimate=e,truth=truth,bias=e-truth,coverage=abs(e-truth)<=ci,
           reject=abs(e)>ci,width=2*ci,ess_E=ess(group),ess_C=ess(~group),retained=admitted.mean(),
           abs_SMD_z_before=abs(z[group].mean()-z[~group].mean())/z.std(),abs_SMD_z_after=abs(zz),
           negative_reg_weights=bool((unsigned<-1e-10).any()))

def run(out):
    rows=[]
    for i,effect in enumerate([0,.04]):
        rng=np.random.default_rng([112916,i])
        for r in range(800):
            rows.extend(dict(effect=effect,rep=r,**record) for record in simulate_once(rng,effect))
    d=pd.DataFrame(rows)
    d.to_csv(out/'synthetic_comparison_reps.csv.gz',index=False,compression='gzip',mode='x')
    g=d.groupby(['effect','method'])
    result=g.agg(reps=('rep','size'),successful=('status',lambda x:int(x.eq('ok').sum())),
        bias=('bias','mean'),rmse=('bias',lambda x:np.sqrt((x*x).mean())),
        coverage=('coverage','mean'),reject=('reject','mean'),width=('width','mean'),ess_E=('ess_E','mean'),
        ess_C=('ess_C','mean'),retained=('retained','mean'),smd_before=('abs_SMD_z_before','mean'),
        smd_after=('abs_SMD_z_after','mean'),negative_reg_weights=('negative_reg_weights','mean')).reset_index()
    result['mcse_reject']=np.sqrt(result.reject*(1-result.reject)/result.successful)
    result.to_csv(out/'synthetic_methods.csv',index=False,mode='x')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);run(p.parse_args().out)
