"""Numerically checked weighted fixed effects and predeclared variance sensitivities."""
from itertools import combinations
import warnings

import numpy as np
import pandas as pd
from scipy.linalg import lstsq
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm, t
from threadpoolctl import threadpool_limits

from phase_kn4_stats import CELLS, COVARIATES, exact, smd

KEYS=('game_pk','batter_id','pitcher_id')


def dot(x,b):
    return np.einsum('ij,j->i',x,b,optimize=False)


def residual(x,y):
    x=np.asarray(x,dtype=float)
    y=np.asarray(y,dtype=float)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('Non-finite regression inputs')
    if x.shape[1]==0:
        return y.copy(),dict(rows=len(y),columns=0,rank=0,condition=0,solver='no design')
    with threadpool_limits(limits=1):
        coef,_,rank,singular=lstsq(x,y,lapack_driver='gelsd')
    rank=int(rank)
    condition=singular[0]/singular[rank-1] if rank else np.inf
    return y-dot(x,coef),dict(rows=x.shape[0],columns=x.shape[1],rank=rank,condition=condition,
                             minimum=float(x.min()),maximum=float(x.max()),solver='LAPACK GELSD; einsum residual')


def group_demean(a,weights,cells=CELLS):
    ids=pd.MultiIndex.from_frame(a[cells])
    inputs=a.drop(columns=cells)
    weight=pd.Series(np.asarray(weights),index=a.index)
    wsum=weight.groupby(ids,sort=False).transform('sum')
    center=inputs.mul(weight,axis=0).groupby(ids,sort=False).transform('sum').div(wsum,axis=0)
    return inputs-center


def variance(score,table,method):
    ks=KEYS[:1] if method=='game' else KEYS
    min_k=min(table[k].nunique() for k in ks)
    if min_k<20:
        return np.nan,min_k-1
    total=0.0
    for n in range(1,(len(ks) if method=='multiway' else 1)+1):
        for keys in combinations(ks,n):
            ids=table[keys[0]] if len(keys)==1 else pd.MultiIndex.from_frame(table[list(keys)])
            labels,_=pd.factorize(ids,sort=False)
            if (labels<0).any():
                return np.nan,min_k-1
            v=np.bincount(labels,weights=score)
            total+=(-1)**(n+1)*np.dot(v,v)*len(v)/(len(v)-1)
    return np.sqrt(total) if total>0 else np.nan,min_k-1


def intervals(value,score,frame,unit='pp',methods=('additive','multiway','game')):
    scale=100 if unit=='pp' else 1
    results=[]
    for method in methods:
        s,df=variance(score,frame,method)
        good=np.isfinite(s) and s>0
        c=t.ppf(.975,df) if good else np.nan
        results.append(dict(inference=method,unit=unit,effect=value*scale,se=s*scale,df=df,
                            ci_low=(value-c*s)*scale,ci_high=(value+c*s)*scale,
                            p=2*t.sf(abs(value/s),df) if good else np.nan,
                            status='estimated' if good else 'hold_nonpositive_variance_or_clusters'))
    return results


def wfe(a,y='y',treatment='exposure'):
    covars=a[COVARIATES].fillna(0).copy()
    covars['pitch_load']/=50
    covars['bf_load']/=15
    block=pd.concat([a[CELLS+[y,treatment]],covars],axis=1)
    w=a.weight.to_numpy()
    center=group_demean(block,w)
    x=center[COVARIATES].to_numpy()
    r=np.sqrt(w)
    v,meta=residual(x*r[:,None],center[treatment].to_numpy()*r)
    u,_=residual(x*r[:,None],center[y].to_numpy()*r)
    den=np.dot(v,v)
    if den<1e-10:
        raise ValueError('No support after weighted fixed effects')
    coef=np.dot(u,v)/den
    return coef,v*(u-v*coef)/den,meta


def exact_replay(frame):
    # K-N4 pure exact estimator unchanged; weighted correction is applied below.
    with warnings.catch_warnings(record=True) as capture:
        warnings.simplefilter('always')
        old,packet,balance=exact(frame,diagnostics=True)
    if packet is None:
        return old,[],[],balance,[],capture
    value,score,a=packet
    corrected,adj_score,diag=wfe(a)
    method=intervals(value,score,a)
    adjust=intervals(corrected,adj_score,a)
    q=pd.get_dummies(a[CELLS].astype(str).agg('|'.join,axis=1),dtype=float)
    cols=a[COVARIATES].fillna(0).copy()
    cols['pitch_load']/=50
    cols['bf_load']/=15
    z=np.column_stack([a.exposure,cols,q])
    r=np.sqrt(a.weight.to_numpy())
    with threadpool_limits(limits=1):
        full=lstsq(z*r[:,None],a.y.to_numpy()*r,lapack_driver='gelsd')[0][0]
    if not np.isclose(full,corrected,atol=1e-10):
        raise ValueError(f'Weighted fixed effect validation failed: {corrected} vs {full}')
    return old,method,adjust,balance,[dict(**diag,beta=corrected,explicit_dummy_wls=full,
                                  difference=corrected-full)],capture


def continuous(a,exposure='u',step=.10,strict=True,control=(),preselected=False):
    data=a.dropna(subset=CELLS+list(KEYS)+[exposure,'y']+list(control)).copy()
    data['_origin']=data.index
    before=len(data)
    meta=[]
    if before<200:
        return [],dict(n=before,status='hold_size'),meta
    x=data[exposure]
    lo,hi=x.quantile([.05,.95])
    if not preselected:
        data=data[x.between(lo,hi)].copy()
    limits=data.groupby(CELLS,sort=False)[exposure].agg(n='size',low=lambda s:s.quantile(.1),high=lambda s:s.quantile(.9),
                                                      sd='std',median='median').reset_index()
    limits['range']=limits.high-limits.low
    limits['count_low']=data.merge(limits,on=CELLS).assign(near=lambda t:t[exposure]<=t['median']-step/2).groupby(CELLS,sort=True).near.sum().reindex(pd.MultiIndex.from_frame(limits[CELLS])).to_numpy()
    limits['count_high']=data.merge(limits,on=CELLS).assign(near=lambda t:t[exposure]>=t['median']+step/2).groupby(CELLS,sort=True).near.sum().reindex(pd.MultiIndex.from_frame(limits[CELLS])).to_numpy()
    limits['use_cell']=limits.n.ge(20)&limits['range'].ge(step)&limits.count_low.ge(5)&limits.count_high.ge(5)
    if strict:
        data=data.merge(limits.loc[limits.use_cell,CELLS+['low','high']],on=CELLS,validate='many_to_one')
        data=data[data[exposure].between(data.low,data.high)].copy()
    if len(data)<200:
        return [],dict(n=len(data),observed=before,status='hold_cell_support'),limits
    cols=COVARIATES+list(control)
    clean=data[CELLS+[exposure,'y']+cols].copy()
    clean[cols]=clean[cols].fillna(0)
    clean['pitch_load']/=50
    clean['bf_load']/=15
    centered=group_demean(clean,np.ones(len(clean)))
    x=centered[cols].to_numpy()
    u,diag=residual(x,centered[exposure])
    y,_=residual(x,centered.y)
    den=np.dot(u,u)
    if den<1e-10:
        return [],dict(n=len(data),observed=before,status='hold_variation'),limits
    beta=np.dot(u,y)/den
    influence=u*(y-u*beta)/den*step
    values=intervals(beta*step,influence,data)
    leverage=u*u/den
    # Two alternating quantities summarize both exposure variation and concentration.
    m=dict(n=len(data),observed=before,games=data.game_pk.nunique(),
           batters=data.batter_id.nunique(),pitchers=data.pitcher_id.nunique(),step=step,raw_sd=data[exposure].std(),
           residual_sd=np.std(u),information_equivalent_n=1/np.sum(leverage**2),
           max_game_info=pd.Series(leverage).groupby(data.game_pk.to_numpy()).sum().max(),
           max_player_info=max(pd.Series(leverage).groupby(data.batter_id.to_numpy()).sum().max(),
                               pd.Series(leverage).groupby(data.pitcher_id.to_numpy()).sum().max()),
           support_cells=int(limits.use_cell.sum()),strict_cell_support=strict,lower_support=lo,upper_support=hi,
           status='estimated',**diag)
    limits.attrs['supported_origins']=data['_origin'].tolist()
    return values,m,limits


def fit_logit(x,y,c=1):
    x=np.asarray(x,dtype=float)
    y=np.asarray(y,dtype=float)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('Non-finite logistic input')
    x=np.column_stack([np.ones(len(y)),x])
    reg=np.r_[0,np.repeat(1/c,x.shape[1]-1)]
    def objective(b):
        z=dot(x,b)
        error=expit(z)-y
        return np.logaddexp(0,z).sum()-np.dot(y,z)+.5*np.dot(reg*b,b),np.einsum('ij,i->j',x,error)+reg*b
    opt=minimize(objective,np.zeros(x.shape[1]),jac=True,method='L-BFGS-B',
                 options=dict(maxiter=500,gtol=1e-6,ftol=1e-12))
    if not opt.success:
        raise RuntimeError(f'Stable logistic solver: {opt.message}')
    return opt.x,dict(optimizer='scipy L-BFGS-B; stable logistic; no matmul',
                       iterations=opt.nit,objective=float(opt.fun),gradient_max=float(abs(opt.jac).max()))


def forward_reach(f,cols,y):
    y=y.to_numpy(dtype=float)
    val=np.isfinite(y)
    p=np.full(len(y),np.nan)
    rows=[]
    dates=f.game_date.to_numpy()
    block=f.block.to_numpy()
    warm=np.array_split(np.unique(dates[block==1]),4)
    splits=[]
    for j in range(1,len(warm)):
        splits.append((f'B1.{j}',np.isin(dates,np.concatenate(warm[:j])),np.zeros(len(f),bool),np.isin(dates,warm[j])))
    for j in range(2,6):
        fits=block<(j-1 if j>=3 else j)
        cal=block==j-1 if j>=3 else np.zeros(len(f),bool)
        splits.append((f'B{j}',fits,cal,block==j))
    for label,a,b,c in splits:
        a=a&val;b=b&val;c=c&val
        par,stats=fit_logit(cols[a],y[a])
        if b.any():
            lc=par[0]+dot(cols[b],par[1:])
            q,_=fit_logit(lc[:,None],y[b],c=100)
            p[c]=expit(q[0]+q[1]*(par[0]+dot(cols[c],par[1:])))
        else:
            p[c]=expit(par[0]+dot(cols[c],par[1:]))
        assert max(dates[a])<min(dates[c]) and (not b.any() or max(dates[a])<min(dates[b])<=max(dates[b])<min(dates[c]))
        rows.append(dict(block=label,training=int(a.sum()),calibration=int(b.sum()),evaluation=int(c.sum()),
                         train_end=max(dates[a]),cal_end=max(dates[b]) if b.any() else '',evaluation_start=min(dates[c]),**stats))
    return p,rows
