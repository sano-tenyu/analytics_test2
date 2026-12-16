"""Opportunity-weighted common support, clustered intervals and multiplicity."""
from statistics import NormalDist
import numpy as np
import pandas as pd
from exploration.comparison import bh_adjust,cluster_interval
from .design import MIN_GROUP,MIN_GAMES


def states(p,s="S0"):
    x=p[["inning","inning_topbot","score_diff","outs_before","runner_state"]].copy()
    if s in ("S2","S3"):
        for c,width in [("batting_we_before",.1),("re_before",.25),("li_before",.5),("pitcher_pitch_count_before",20)]:
            x[c]=np.floor(pd.to_numeric(p[c],errors="coerce")/width)
        for c in ["stand","p_throws","venue_id","is_home_batting","bat_score_before","fld_score_before"]:x[c]=p[c]
    if s=="S3":
        for c in ["batter_start","pitcher_start"]:x[c]=p[c]
    return x


def standardized(data,state_cols):
    d=data.dropna(subset=["exposure","num","den","game_pk",*state_cols]).copy()
    d=d[d.den.gt(0)]
    out=dict(n_A_before=int(d.exposure.eq(1).sum()),n_B_before=int(d.exposure.eq(0).sum()))
    if d.empty:d["_stratum"]=pd.Series(dtype=str)
    else:d["_stratum"]=d[state_cols].astype(str).agg("|".join,axis=1) if state_cols else "all"
    count=pd.crosstab(d._stratum,d.exposure).reindex(columns=[0,1],fill_value=0)
    keep=count.index[count.ge(2).all(axis=1)]
    d=d[d._stratum.isin(keep)].copy()
    out.update(n_A=int(d.exposure.eq(1).sum()),n_B=int(d.exposure.eq(0).sum()),n_strata=len(keep),excluded_support=out["n_A_before"]+out["n_B_before"]-len(d),n_games=d.game_pk.nunique(),den_A=float(d.loc[d.exposure.eq(1),"den"].sum()),den_B=float(d.loc[d.exposure.eq(0),"den"].sum()))
    if d.empty:return dict(out,status="insufficient_overlap",effect=np.nan,ci_low=np.nan,ci_high=np.nan,p_value=np.nan),d
    g=d.groupby(["_stratum","exposure"])[["num","den"]].sum()
    rates=(g.num/g.den).unstack();den=g.den.unstack()
    pooled=den.sum(axis=1)/den.to_numpy().sum()
    means={v:float((pooled*rates[v]).sum()) for v in [0,1]}
    d["_weight"]=[pooled.at[s]/den.at[s,v] for s,v in zip(d._stratum,d.exposure)]
    r=np.array([rates.at[s,v] for s,v in zip(d._stratum,d.exposure)])
    influence=np.where(d.exposure.eq(1),1.,-1.)*d._weight*(d.num-r*d.den)
    effect=means[1]-means[0]
    out.update(cluster_interval(influence,d.game_pk,effect),mean_A=means[1],mean_B=means[0])
    if "actor" in d:
        def var(keys):
            z=pd.Series(influence.to_numpy()).groupby(np.asarray(keys)).sum();n=len(z)
            return float((z*z).sum()*n/(n-1)) if n>1 else np.nan
        v=var(d.game_pk)+var(d.actor)-var(d.game_pk.astype(str)+"/"+d.actor.astype(str))
        out["two_way_variance"]=v
        if np.isfinite(v) and v>0:
            se=np.sqrt(v);out.update(two_way_ci_low=effect-1.96*se,two_way_ci_high=effect+1.96*se,two_way_p=2*NormalDist().cdf(-abs(effect/se)))
    out["status"]="estimated" if min(out["n_A"],out["n_B"])>=MIN_GROUP and out["n_games"]>=MIN_GAMES else "insufficient_data"
    return out,d


def correct(frame,family="family"):
    frame=frame.copy();frame["q_value"]=np.nan
    for _,ix in frame.groupby(family,dropna=False).groups.items():
        p=frame.loc[ix,"p_value"].where(frame.loc[ix,"status"].eq("estimated"))
        adjusted=bh_adjust(p.fillna(1.))
        frame.loc[ix,"q_value"]=np.where(p.notna(),adjusted,np.nan)
    frame["decision"]=np.where(~frame.status.eq("estimated"),frame.status,np.where(frame.q_value.lt(.05),"BH_association","no_clear_difference"))
    return frame
