"""Opportunity-weighted scores and paired game resampling, including RMSE."""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from exploration.comparison import bh_adjust,cluster_interval
from .design import SEED


def losses(y,p,metric):
    y=np.asarray(y,float);p=np.asarray(p,float)
    if metric=="mae":return abs(y-p)
    if metric in ["rmse","mse"]:return (y-p)**2
    if metric=="brier":return y*(1-p)**2+(1-y)*p*p
    p=np.clip(p,1e-12,1-1e-12);return -y*np.log(p)-(1-y)*np.log1p(-p)


def scores(y,p,w,kind):
    y,p,w=map(lambda a:np.asarray(a,float),(y,p,w))
    result=dict(mean_prediction=np.average(p,weights=w),mean_observed=np.average(y,weights=w))
    metrics=["log_loss","brier"] if kind in ["ratio","binary"] else ["mae","rmse"]
    for m in metrics:
        v=np.average(losses(y,p,m),weights=w);result[m]=float(np.sqrt(v) if m=="rmse" else v)
    if kind in ["ratio","binary"]:
        b=np.minimum((np.clip(p,0,1)*10).astype(int),9)
        result["ece"]=sum(abs(np.average(p[b==k]-y[b==k],weights=w[b==k]))*w[b==k].sum()/w.sum() for k in np.unique(b))
        positives=y*w;negatives=(1-y)*w
        try:result["auc"]=roc_auc_score(np.r_[np.ones(len(y)),np.zeros(len(y))],np.r_[p,p],sample_weight=np.r_[positives,negatives])
        except ValueError:result["auc"]=np.nan
    return result


def calibration(frame,column):
    p=frame[column];q=frame.assign(bin=np.minimum((p.clip(0,1)*10).astype(int),9),pred_n=p*frame.den,obs_n=frame.y_true*frame.den)
    a=q.groupby("bin").agg(n=("game_pk","size"),opportunities=("den","sum"),pred_n=("pred_n","sum"),obs_n=("obs_n","sum"))
    a["predicted"]=a.pred_n/a.opportunities;a["observed"]=a.obs_n/a.opportunities
    return a.reset_index()


def paired(frame,metric,reps=300,seed=SEED,cluster="game_pk"):
    y=frame.y_true.to_numpy();a=losses(y,frame.p_s,metric);b=losses(y,frame.p_h,metric);w=frame.den.to_numpy(float)
    _,ix=np.unique(frame[cluster].astype(str),return_inverse=True);ng=ix.max()+1
    total=np.bincount(ix,weights=w);sa=np.bincount(ix,weights=w*a);sb=np.bincount(ix,weights=w*b)
    rng=np.random.default_rng(seed);draw=rng.integers(ng,size=(reps,ng))
    A=sa[draw].sum(axis=1)/total[draw].sum(axis=1);B=sb[draw].sum(axis=1)/total[draw].sum(axis=1)
    aa=np.average(a,weights=w);bb=np.average(b,weights=w)
    if metric=="rmse":
        A=np.sqrt(A);B=np.sqrt(B);effect=np.sqrt(bb)-np.sqrt(aa)
        influence=w/w.sum()*((b-bb)/(2*max(np.sqrt(bb),1e-15))-(a-aa)/(2*max(np.sqrt(aa),1e-15)))
        aa,bb=np.sqrt(aa),np.sqrt(bb)
    else:
        effect=bb-aa;influence=w/w.sum()*((b-a)-effect)
    delta=B-A;lo,hi=np.quantile(delta,[.025,.975]);ci=cluster_interval(influence,frame[cluster],effect)
    return dict(s_loss=float(aa),h_loss=float(bb),difference=float(effect),ci_low=float(lo),ci_high=float(hi),p_value=ci["p_value"],games=ng,bootstrap_reps=reps)


def multiplicity(frame):
    frame=frame.copy();frame["q_value"]=np.nan
    for _,idx in frame.groupby("comparison_family").groups.items():
        p=frame.loc[idx,"p_value"];frame.loc[idx,"q_value"]=np.where(p.notna(),bh_adjust(p.fillna(1)),np.nan)
    frame["conclusion"]=np.where(frame.q_value.lt(.05)&frame.ci_high.lt(0),"lower_loss",np.where(frame.q_value.lt(.05)&frame.ci_low.gt(0),"higher_loss","not_confirmed"))
    return frame
