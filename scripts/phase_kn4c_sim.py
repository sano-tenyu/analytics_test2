"""Held-seed simulation with the failures retained in every denominator."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, stdtr
from concurrent.futures import ProcessPoolExecutor
from scipy.stats import norm,t

SCENARIOS=('true_null','immediate_only','short_persistence','long_persistence','continuous_supported','rare_event','history_missing',
           'actor_heterogeneity','crossed_dependencies','continued_selection','forecast_error','overlapping_targets',
           'raw_success_not_U')
METHODS=('additive','multiway','game')
T975={i:t.ppf(.975,i) for i in range(1,1900)}


def build(rng,n,scenario,size):
    i=np.arange(n)
    games=i//20
    pitch=rng.integers(max(55,n//28),size=n)
    batter=rng.integers(max(65,n//25),size=n)
    cell=rng.integers(10,size=n)
    g=rng.normal(0,.27,games.max()+1)[games]
    pp=rng.normal(0,.38,pitch.max()+1)[pitch]
    bb=rng.normal(0,.20,batter.max()+1)[batter]
    dep=np.zeros(n)
    if scenario in ('actor_heterogeneity','crossed_dependencies','continued_selection','overlapping_targets'):
        dep=.65*pp+.4*bb+.5*g
    continuous=scenario in ('continuous_supported','history_missing','forecast_error','raw_success_not_U')
    raw=None
    if continuous:
        latent=expit(-.6+.18*cell+.7*pp)
        raw=(rng.random((5,n))<latent).mean(axis=0)
        predictor=latent if scenario!='forecast_error' else np.clip(latent+.11*rng.normal(size=n),.02,.98)
        treatment=(raw-predictor)*.55
    else:
        odds=-.35+.28*(cell%3)-2.0*(scenario=='rare_event')+(1.1*pp if scenario=='continued_selection' else 0)
        treatment=(rng.random(n)<expit(odds)).astype(float)
    base=expit(-.85+.035*cell+.60*pp+.5*g+.50*bb)
    if scenario=='raw_success_not_U':
        base=np.clip(base+.08*(raw-raw.mean()),.03,.92)
    if scenario=='true_null' or scenario in ('rare_event','continued_selection','crossed_dependencies','actor_heterogeneity','raw_success_not_U','overlapping_targets'):
        truth=np.zeros(3)
    elif scenario=='immediate_only':
        truth=np.array([size,0,0])
    elif scenario=='short_persistence':
        truth=np.array([size,size*.75,0])
    else:
        truth=np.repeat(size,3)
    support=np.ones((3,n),dtype=bool)
    if scenario=='history_missing':
        support &= (rng.random(n)<expit(1.5-.6*raw-.60*g))[None,:]
    if scenario=='continued_selection':
        for j in (1,2):
            support[j] &= rng.random(n)<expit(.5-.9*j+.7*pp-.5*treatment)
    if scenario=='rare_event':
        support[2] &= rng.random(n)<.20
    latent_event=rng.random(n)
    shifted=(np.roll(latent_event,1) if scenario=='overlapping_targets' else latent_event)
    y=[]
    for j,h in enumerate(truth):
        p=np.clip(base+h*(treatment/.1 if continuous else treatment)+dep*.08,.002,.998)
        p2=np.clip(base*.94+dep*.08,.002,.998)
        chance=shifted if scenario=='overlapping_targets' else rng.random(n)
        y.append(np.stack(((chance<p).astype(float),(rng.random(n)<p2).astype(float)),axis=1))
    return list(zip(y,support)),treatment,cell,(games,pitch,batter),truth,raw


def group_sum(code,w):
    return np.bincount(code,weights=w,minlength=10)[code]


def vcomponents(groups,score):
    a,b,c=groups
    n=len(a)
    dims=(a,b,c,a*(b.max()+1)+b,a*(c.max()+1)+c,b*(c.max()+1)+c)
    out=[]
    for index in dims:
        if index.max()<n*7:
            counts=np.bincount(index,weights=score)
            k=np.count_nonzero(np.bincount(index))
        else:
            _,mapping=np.unique(index,return_inverse=True)
            counts=np.bincount(mapping,weights=score)
            k=len(counts)
        if k<=1:
            return [np.nan]*3
        out.append(np.dot(counts,counts)*k/(k-1))
    joint=(a.astype('int64')*(b.max()+1)+b)*(c.max()+1)+c
    _,inverse=np.unique(joint,return_inverse=True)
    combined=np.bincount(inverse,weights=score)
    k=len(combined)
    v3=np.dot(combined,combined)*k/(k-1) if k>1 else np.nan
    return [sum(out[:3]),sum(out[:3])-sum(out[3:])+v3,out[0]]


def estimate(y,u,cell,groups,mask,continuous):
    x=u[mask]; y=y[mask]; c=cell[mask]; k=[a[mask] for a in groups]
    if len(x)<100 or min(len(np.unique(v)) for v in k)<20:
        return np.nan,[np.nan]*3,np.nan,0
    if continuous:
        lo,hi=np.quantile(x,[.05,.95])
        m=(x>=lo)&(x<=hi)
        for j in range(10):
            values=x[m&(c==j)]
            if len(values)<20 or np.quantile(values,.9)-np.quantile(values,.1)<.1:
                m[c==j]=False
        x=x[m];y=y[m];c=c[m];k=[a[m] for a in k]
        if len(x)<200:
            return np.nan,[np.nan]*3,np.nan,0
        ncell=group_sum(c,np.ones(len(x)))
        v=x-group_sum(c,x)/ncell
        z=y-group_sum(c,y)/ncell
        den=np.dot(v,v)
        if den<1e-8:
            return np.nan,[np.nan]*3,np.nan,0
        beta=np.dot(v,z)/den
        score=.1*v*(z-beta*v)/den
        est=.1*beta
        ess=1/np.sum((v*v/den)**2)
    else:
        E=group_sum(c,x);C=group_sum(c,1-x)
        valid=(E>=5)&(C>=5)
        x=x[valid]; y=y[valid]; c=c[valid];k=[a[valid] for a in k]
        if len(x)<100:
            return np.nan,[np.nan]*3,np.nan,0
        E=E[valid]; C=C[valid]
        w=(E+C)/len(x)/np.where(x==1,E,C)
        ss=(1/np.sum(w[x==1]**2),1/np.sum(w[x==0]**2))
        ess=min(ss)
        if ess<50:
            return np.nan,[np.nan]*3,ess,0
        code=c*2+x.astype(int)
        mu=group_sum(code,y)/group_sum(code,np.ones(len(c)))
        est=np.dot(w*(2*x-1),y)
        score=w*(2*x-1)*(y-mu)
    df=min(len(np.unique(v)) for v in k)-1
    if df<19:
        return np.nan,[np.nan]*3,ess,df
    v=vcomponents(k,score)
    return est,[np.sqrt(s) if s>0 else np.nan for s in v],ess,df


def simulate(seed,rounds,selection=False,shard=0,shards=1):
    schemes=[]
    for scenario in SCENARIOS:
        at=[0] if scenario in ('true_null','rare_event','crossed_dependencies','actor_heterogeneity','continued_selection','raw_success_not_U','overlapping_targets') else [.03]
        for value in at:
            schemes.append((scenario,value,1600))
    if not selection:
        schemes.extend(('long_persistence',x,n) for n in (1600,6400) for x in (.01,.02,.03,.05) if (x,n)!=(.03,1600))
        schemes.extend(('continuous_supported',x,n) for n in (1600,6400) for x in (0,.01,.02,.03,.05) if (x,n)!=(.03,1600))
    rows=[]
    for index,(s,value,n) in enumerate(schemes):
        if index%shards!=shard:
            continue
        rng=np.random.default_rng(np.random.SeedSequence([seed,index]))
        for run in range(rounds):
            paths,expo,c,cluster,true,raw=build(rng,n,s,value)
            probes=[estimate(y[:,endpoint],expo,c,cluster,observed,raw is not None)
                    for y,observed in paths for endpoint in range(2)]
            for j,method in enumerate(METHODS):
                est=np.array([item[0] for item in probes]);sd=np.array([item[1][j] for item in probes])
                df=np.array([max(item[3],1) for item in probes])
                target=np.ravel(np.column_stack([true,np.zeros(3)]))
                estimated=np.isfinite(est)&np.isfinite(sd)
                pval=2*stdtr(df,-np.divide(np.abs(est),sd,out=np.repeat(np.nan,6),where=estimated))
                # In the fixed six-test family a missing hypothesis still counts as a non-rejection.
                ptest=np.where(estimated,pval,1)
                order=np.argsort(ptest)
                holm=np.zeros(6,bool)
                holm[order]=np.cumprod(ptest[order]<=.05/np.arange(6,0,-1)).astype(bool)
                crit=np.array([T975.get(x,1.96) for x in df])
                for e in range(6):
                    rows.append((s,value,n,run,method,e//2,e%2,target[e],estimated[e],est[e],sd[e],
                                 estimated[e] and abs(est[e]-target[e])<=crit[e]*sd[e],
                                 holm[e],abs(est[e]/sd[e])>crit[e] if estimated[e] else False,probes[e][2],
                                 bool((holm&(target==0)).any()),bool(holm[[2,4]].any())))
    return pd.DataFrame(rows,columns=['scenario','input_effect','sample_n','rep','method','step','endpoint','truth','estimated',
            'estimate','se','covered','holm','single','ess','any_false_in_family','declared_later_effect'])


def summary(f):
    def bounds(k,n,z=1.96):
        if not n:
            return (np.nan,np.nan)
        p=k/n
        d=z*np.sqrt((p*(1-p)+z*z/(4*n))/n)
        return ((p+z*z/(2*n)-d)/(1+z*z/n),(p+z*z/(2*n)+d)/(1+z*z/n))
    result=[]
    keys=['scenario','input_effect','sample_n','method','step','endpoint']
    for k,g in f.groupby(keys):
        valid=g[g.estimated]
        n=len(g);m=len(valid);success=int(g.holm.sum());fails=g.any_false_in_family.sum()
        diff=valid.estimate-valid.truth
        pp=valid.se.mean()
        md=(norm.isf(.05/12)+norm.ppf(.8))*pp
        result.append(dict(zip(keys,k),reps=n,estimable=m,success_rate=m/n,rejected_holm=success,
                           holm_all=success/n,holm_conditional=success/m if m else np.nan,
                           single_all=g.single.mean(),coverage_all=g.covered.mean(),coverage_conditional=valid.covered.mean(),
                           bias=diff.mean(),rmse=np.sqrt(np.mean(diff**2)),mean_ci_width=3.92*pp,mean_ess=valid.ess.mean(),
                           family_fwer=fails/n,wilson_fwer_upper=bounds(fails,n)[1],mde80_family=md,
                           later_rejection=g.declared_later_effect.mean(),
                           wilson_later_upper=bounds(g.declared_later_effect.sum(),n)[1],
                           modeled_power_at_nominal=float(norm.sf(norm.isf(.05/12)-g.truth.iloc[0]/pp)+
                                                         norm.cdf(-norm.isf(.05/12)-g.truth.iloc[0]/pp)) if pp>0 else np.nan))
    return pd.DataFrame(result)


def completion(shard):
    return summary(simulate(202606,2000,False,shard,3))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True)
    small=simulate(202605,100,selection=True)
    summary(small).to_csv(a.out/'simulation_method_selection.csv',index=False,mode='x')
    with ProcessPoolExecutor(max_workers=3) as pool:
        held=list(pool.map(completion,range(3)))
    pd.concat(held,ignore_index=True).to_csv(a.out/'synthetic_calibration_corrected.csv',index=False,mode='x')
