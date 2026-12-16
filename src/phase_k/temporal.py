"""Full axes retain missing M, boundaries, and censoring. No flow segmentation."""
from functools import lru_cache
import numpy as np
import pandas as pd
from exploration.comparison import cluster_interval
from .design import SEED,ZERO


@lru_cache(maxsize=32)
def draws(n,seed=SEED,reps=300):return np.random.default_rng(seed).integers(n,size=(reps,n))


def correlation(x,y,games):
    x=np.asarray(x,float);y=np.asarray(y,float);g=np.asarray(games)
    keep=np.isfinite(x)&np.isfinite(y);x,y,g=x[keep],y[keep],g[keep]
    if len(x)<3 or np.std(x)==0 or np.std(y)==0:return dict(n=len(x),games=len(np.unique(g)),effect=np.nan,ci_low=np.nan,ci_high=np.nan,p_value=np.nan,spearman=np.nan,status="constant_or_insufficient")
    _,ix=np.unique(g,return_inverse=True);n=ix.max()+1
    stats=np.stack([np.bincount(ix,weights=v,minlength=n) for v in [np.ones(len(x)),x,y,x*x,y*y,x*y]],axis=1)
    def calc(a):
        nn,sx,sy,sxx,syy,sxy=np.moveaxis(a,-1,0)
        variance=(sxx-sx*sx/nn)*(syy-sy*sy/nn)
        denominator=np.sqrt(np.maximum(variance,0))
        return np.divide(sxy-sx*sy/nn,denominator,out=np.full_like(denominator,np.nan,dtype=float),where=denominator>0)
    rho=float(calc(stats.sum(axis=0)));samples=calc(stats[draws(n)].sum(axis=1))
    finite=samples[np.isfinite(samples)];lo,hi=np.quantile(finite,[.025,.975]) if len(finite) else [np.nan,np.nan]
    zx=(x-x.mean())/x.std();zy=(y-y.mean())/y.std();influence=(zx*zy-rho/2*(zx*zx+zy*zy))/len(x)
    ci=cluster_interval(influence,g,rho)
    ranksx=pd.Series(x).rank().to_numpy();ranksy=pd.Series(y).rank().to_numpy()
    return dict(n=len(x),games=n,effect=rho,ci_low=float(lo),ci_high=float(hi),p_value=ci["p_value"],spearman=float(np.corrcoef(ranksx,ranksy)[0,1]),status="estimated")


def group_columns(meta):
    if meta["axis"]=="pitcher" or meta["axis"]=="pitch" and meta["domain"]=="pitcher_behavior":return ["game_pk","J_stint"]
    return ["game_pk","batting_team"]


def lagged(full,meta,lag,column="M"):
    return full.groupby(group_columns(meta),sort=False)[column].shift(lag)


def acf(full,meta,column="M",source="observed"):
    rows=[];groups=group_columns(meta)
    for lag in range(1,11):
        other=full.groupby(groups,sort=False)[[column,"half_inning_index","pitcher_start"]].shift(lag)
        available=full[column].notna()&other[column].notna()
        same_half=full.half_inning_index.eq(other.half_inning_index)
        same_pitcher=full.pitcher_start.eq(other.pitcher_start)
        for label,mask in [("all",available),("same_half",available&same_half),("cross_half",available&~same_half),("same_pitcher",available&same_pitcher),("changed_pitcher",available&~same_pitcher)]:
            d=correlation(full.loc[mask,column],other.loc[mask,column],full.loc[mask,"game_pk"])
            d.update(lag=lag,boundary=label,source=source,n_possible=len(full),comparison_family="ACF/"+meta["domain"]+"/"+source)
            rows.append(d)
        # Center within game/team to distinguish mean heterogeneity.
        centered=full[column]-full.groupby(groups)[column].transform("mean")
        previous=centered.groupby([full[c] for c in groups],sort=False).shift(lag)
        d=correlation(centered,previous,full.game_pk);d.update(lag=lag,boundary="within_series_centered",source=source,n_possible=len(full),comparison_family="ACF_centered/"+meta["domain"]+"/"+source);rows.append(d)
    return rows


def sign_runs(full,meta):
    records=[]
    for key,g in full.groupby(group_columns(meta)+["half_inning_index"],sort=False):
        values=g.M.to_numpy();start=None;sign=0;left_censored=True
        for i,v in enumerate(values):
            current=0 if not np.isfinite(v) or abs(v)<=ZERO else (1 if v>0 else -1)
            if start is not None and current!=sign:
                records.append(dict(game_pk=int(g.game_pk.iloc[0]),sign=sign,length=i-start,left_censored=left_censored,right_censored=not np.isfinite(v),end_reason="missing" if not np.isfinite(v) else "numerical_zero_or_reversal"))
                start=None
            if current and start is None:
                start=i;sign=current;left_censored=(i==0 or not np.isfinite(values[i-1]))
        if start is not None:records.append(dict(game_pk=int(g.game_pk.iloc[0]),sign=sign,length=len(g)-start,left_censored=left_censored,right_censored=True,end_reason="observed_half_or_stint_end"))
    return records


def control_series(full,meta):
    q=full.copy();rng=np.random.default_rng(SEED)
    groups=group_columns(meta)
    if meta["axis"]=="pitch":
        codes=pd.factorize(pd.MultiIndex.from_frame(q[["game_pk","at_bat_number"]]))[0]
        noise=rng.normal(size=codes.max()+1)[codes]
    else:noise=rng.normal(size=len(q))
    for window in [3,5]:
        z=pd.Series(noise,index=q.index).groupby([q[c] for c in groups],sort=False).transform(lambda x:x.rolling(window,min_periods=window).mean())
        q[f"innovation_roll{window}"]=z.where(q.M.notna())
    block=q.M.copy()
    for _,idx in q.groupby(groups,sort=False).groups.items():
        pos=np.asarray(list(idx));pieces=[pos[i:i+5] for i in range(0,len(pos),5)];order=rng.permutation(len(pieces))
        values=np.concatenate([q.loc[pieces[i],"M"].to_numpy() for i in order])
        block.loc[pos]=values
    q["block5_permutation"]=block.where(q.M.notna())
    return q


def candidates(full,meta,training_M=None):
    q=full.copy();prior=q.groupby(group_columns(meta),sort=False).M.shift();same=q.half_inning_index.eq(q.groupby(group_columns(meta)).half_inning_index.shift())
    delta=(q.M-prior).where(same);rows=[]
    for quant in [.975,.995]:
        threshold=delta.abs().quantile(quant)
        for row in q.loc[delta.abs().gt(threshold)].assign(delta=delta).itertuples():rows.append(dict(game_pk=row.game_pk,at_bat_number=row.at_bat_number,pitch_number=row.pitch_number,method="difference_rank",parameter=quant,threshold=threshold,value=row.delta,formal_flow_boundary=False))
    if training_M is None:return rows
    tr=np.asarray(training_M,float);tr=tr[np.isfinite(tr)]
    if len(tr)<10 or np.std(tr)<=ZERO:return rows
    mean,sd=np.mean(tr),np.std(tr)
    for bound in [3.,5.]:
        for _,g in q.groupby(group_columns(meta)+["half_inning_index"],sort=False):
            pos=neg=0.
            for row in g.itertuples():
                if not np.isfinite(row.M):pos=neg=0.;continue
                z=(row.M-mean)/sd;pos=max(0,pos+z-.5);neg=min(0,neg+z+.5)
                if pos>bound or neg< -bound:
                    rows.append(dict(game_pk=row.game_pk,at_bat_number=row.at_bat_number,pitch_number=row.pitch_number,method="CUSUM_training_OOF_reference",parameter=bound,threshold=bound,value=pos if pos>bound else neg,formal_flow_boundary=False));pos=neg=0.
    return rows


def matched_control_acf(full,meta,control,lag):
    previous=full.groupby(group_columns(meta),sort=False)[["M",control]].shift(lag)
    observed=full.M.notna()&previous.M.notna()
    shared=observed&full[control].notna()&previous[control].notna()
    def corr(x,y):
        return float(np.corrcoef(x,y)[0,1]) if len(x)>2 and np.std(x)>0 and np.std(y)>0 else np.nan
    return dict(lag=lag,control=control,n_observed_pairs=int(observed.sum()),n_common_pairs=int(shared.sum()),observed_rho_on_common=corr(full.loc[shared,"M"],previous.loc[shared,"M"]),control_rho_on_common=corr(full.loc[shared,control],previous.loc[shared,control]),same_endpoint_rows=True,formal_null=False)
