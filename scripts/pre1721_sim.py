"""Standalone synthetic experiment. No input files."""
import numpy as np
import pandas as pd
from pathlib import Path
import time, sys
from statistics import NormalDist

SCENES = 'null A05 A06 rare immediate decay reverse badcal continuous'.split()
Z = NormalDist().inv_cdf(1-.05/8)

def generate(r, case):
    a = r.integers(2,size=120).repeat(16)
    b = r.integers(2,size=len(a))
    c = 2*a+b
    p = .15+.22*c
    if case=='A05': p[c==0]=0
    if case=='rare': p[:]=.98
    x = (r.random(len(a))<p).astype(float)
    if case=='continuous': x=r.uniform(-.5,.5,len(a))+.12*c
    keep = np.ones(len(a),bool)
    if case=='A06': keep=r.random(len(a))<(.15+.65*(x==a))
    m = (.20 if case=="continuous" else .12)+.09*a+.06*b+.06*a*b
    u = r.uniform(-.035,.035,120).repeat(16)
    d = np.zeros((len(a),3))
    if case=='immediate': d[:,0]=.10
    if case=='decay': d[:]=[.10,.075,.05]
    if case=='reverse': d[:]=(.08*(2*a-1))[:,None]
    if case=='continuous': d[:]=[.06,.04,.02]
    # Four separate responses, shared latent player, independent conditional draws.
    names=['reach','swing','pitch_class','strikeout'] if case=='decay' else ['reach']
    data={}
    for key,f in zip(names,[1,.6,-.5,-.75]):
        prob=(m+u)[:,None]+x[:,None]*d*f*(4 if case=='continuous' else 1)
        assert prob.min()>=0 and prob.max()<=1
        data[key]=((r.random(prob.shape)<prob).astype(float),d*f)
    return c,x,keep,m,data

def estimate(c,x,keep,m,y,d,method,case):
    cont=case=='continuous'
    masks=[keep&(c==j) for j in range(4)]
    valid=[k for k in masks if (k.sum()>=10 if cont else min(x[k].sum(),(1-x[k]).sum())>=5)]
    if not valid or (method=='full' and len(valid)<4): return None
    weights=np.array([k.sum()*(x[k].var() if method=='overlap' else 1.) for k in valid])
    weights/=weights.sum()
    truth=sum(w*d[k][0] for w,k in zip(weights,valid))
    if method=='raw':
        valid=[np.logical_or.reduce(valid)]
        weights=[1.]
    if method=='residual':
        y=y-(.5*m if case=='badcal' else m)[:,None]
    influence=np.zeros_like(y)
    contrast=np.zeros(len(x))
    for w,k in zip(weights,valid):
        z=x[k]-x[k].mean()
        coef=z/(np.sum(z**2))
        slope=(coef[:,None]*y[k]).sum(0)
        contrast[k]=w*coef*(.25 if cont else 1)
        influence[k]=contrast[k,None]*(y[k]-y[k].mean(0)-z[:,None]*slope)
    if method=='flex':
        # pooled within-cell slope via partialling out saturated state indicators
        z=np.zeros(len(x))
        for k in valid: z[k]=x[k]-x[k].mean()
        contrast=z/(np.sum(z**2))*(.25 if cont else 1)
        truth=sum((np.sum(z[k]**2))/(np.sum(z**2))*d[k][0] for k in valid)
        for k in valid:
            influence[k]=contrast[k,None]*(y[k]-y[k].mean(0)-z[k,None]*((z[:,None]*y).sum(0)/(np.sum(z**2))))
    est=(contrast[:,None]*y).sum(0)
    cluster=influence.reshape(120,16,3).sum(1)
    extend=lambda v: np.concatenate([v,v[...,1:].mean(-1,keepdims=True)],axis=-1)
    se=np.sqrt((extend(cluster)**2).sum(0)*120/119)
    ess=[v.sum()**2/(np.sum(v**2)) for v in (contrast.clip(0),(-contrast).clip(0))]
    return extend(est),extend(truth),se,ess

def simulate(n=500):
    r=np.random.default_rng(251721)
    rows=[]
    for case in SCENES:
        for rep in range(n):
            c,x,k,m,data=generate(r,case)
            for outcome,(y,d) in data.items():
                for method in ['exact','full','flex','overlap','residual','raw']:
                    t=time.perf_counter()
                    result=estimate(c,x,k,m,y,d,method,case)
                    ms=(time.perf_counter()-t)*1000
                    base=dict(kind='合成',case=case,outcome=outcome,method=method,rep=rep,ms=ms)
                    if result is None:
                        rows.append(dict(**base,h='unsupported',failed=1))
                        continue
                    e,v,se,ess=result
                    assert np.isfinite(e+v+se).all()
                    sig=abs(e)>Z*se
                    persistent=sig[0] and sig[3] and (e*e[0]>0).all()
                    for i,h in enumerate(['1','3','5','late']):
                        rows.append(dict(**base,h=h,failed=0,truth=v[i],estimate=e[i],bias=e[i]-v[i],
                            sq=(e[i]-v[i])**2,cover=abs(e[i]-v[i])<=Z*se[i],width=2*Z*se[i],
                            reject=sig[i],nominal=abs(e[i])>1.96*se[i],any_false=(sig&(v==0)).any(),
                            persistent=persistent,ess_E=ess[0],ess_C=ess[1]))
    return pd.DataFrame(rows)

def report(df,n):
    keys=['kind','case','outcome','method']
    df=df.copy()
    for col in ['cover','reject','nominal','persistent','any_false']:
        df[col]=df[col].astype(float)
    a=df.groupby(keys+['h'])
    z=a.mean(numeric_only=False).reset_index()
    z['reps']=a.size().values
    z['fail_rate']=df.groupby(keys).failed.sum().reindex(pd.MultiIndex.from_frame(z[keys])).values/n
    z['rmse']=z.sq**.5
    z['bias_mcse']=a.bias.sem().values
    for var in ['reject','cover','any_false','persistent','nominal']:
        z[var+'_mcse']=(z[var]*(1-z[var])/z.reps)**.5
    assert np.allclose(z.cover*z.reps,a.cover.sum().values,equal_nan=False,atol=1e-8,rtol=1e-8) if not df.failed.any() else np.allclose(z.cover.fillna(0)*z.reps,a.cover.sum().values)
    return z.drop(columns=['rep','sq'])

if __name__=='__main__':
    folder=Path(sys.argv[1])
    folder.mkdir()
    df=simulate()
    df.to_csv(folder/'replications.csv.gz',index=False)
    df[df.failed==1].to_csv(folder/'failures.csv',index=False)
    report(df,500).to_csv(folder/'simulation.csv',index=False)
