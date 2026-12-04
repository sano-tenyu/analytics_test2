"""Game-cluster uncertainty and pooled common-support standardization."""
from statistics import NormalDist
import numpy as np
import pandas as pd


def bh_adjust(pvalues):
    values=np.asarray(pvalues,dtype=float)
    result=np.full(len(values),np.nan)
    known=np.flatnonzero(np.isfinite(values))
    order=known[np.argsort(values[known])]
    if len(order):
        ranked=values[order]*len(order)/np.arange(1,len(order)+1)
        result[order]=np.minimum(1,np.minimum.accumulate(ranked[::-1])[::-1])
    return result


def cluster_interval(influence,games,effect):
    clustered=pd.Series(influence).groupby(np.asarray(games)).sum()
    n=len(clustered)
    se=np.sqrt((clustered**2).sum()*n/(n-1)) if n>1 else np.nan
    pvalue=2*NormalDist().cdf(-abs(effect/se)) if np.isfinite(se) and se>0 else np.nan
    return dict(effect=effect,se=se,ci_low=effect-1.96*se,ci_high=effect+1.96*se,p_value=pvalue,n_games=n)


def compare(frame,state_columns,method='unadjusted',minimum_cell=2):
    data=frame.dropna(subset=['exposure','outcome','game_pk',*state_columns]).copy()
    before=data.exposure.value_counts().to_dict()
    result=dict(method=method,n_A_before=int(before.get(1,0)),n_B_before=int(before.get(0,0)))
    if data.empty:data['_stratum']=pd.Series(index=data.index,dtype=str)
    elif method=='unadjusted':data['_stratum']='all'
    else:data['_stratum']=data[state_columns].astype(str).agg('|'.join,axis=1)
    counts=pd.crosstab(data._stratum,data.exposure).reindex(columns=[0,1],fill_value=0)
    valid=counts.ge(minimum_cell).all(axis=1)
    support=counts.index[valid]
    retained=data[data._stratum.isin(support)].copy()
    counts=counts.loc[support]
    result.update(n_A=int(retained.exposure.eq(1).sum()),n_B=int(retained.exposure.eq(0).sum()),
                  excluded_support=len(data)-len(retained),n_strata=len(support))
    if retained.empty:
        result.update(status='insufficient_data' if min(result['n_A_before'],result['n_B_before'])==0 else 'insufficient_overlap',effect=np.nan,se=np.nan,ci_low=np.nan,ci_high=np.nan,p_value=np.nan,n_games=0,mean_A=np.nan,mean_B=np.nan,max_weight=np.nan)
        return result,pd.DataFrame(),counts.reset_index()
    pooled=counts.sum(axis=1)/counts.to_numpy().sum()
    for group in [0,1]:
        select=retained.exposure.eq(group)
        retained.loc[select,'_weight']=retained.loc[select,'_stratum'].map(pooled/counts[group])
    assert np.allclose(retained.groupby('exposure')._weight.sum().to_numpy(),1)
    assert retained._weight.gt(0).all()
    groupmeans=retained.groupby(['_stratum','exposure']).outcome.mean().unstack()
    means={group:float((groupmeans[group]*pooled).sum()) for group in [0,1]}
    predicted=np.array([groupmeans.at[s,g] for s,g in zip(retained._stratum,retained.exposure)])
    signed=np.where(retained.exposure.eq(1),1,-1)
    # Fixed pooled-support target, with first-order uncertainty clustered by game.
    influence=signed*retained._weight.to_numpy()*(retained.outcome.to_numpy()-predicted)
    effect=means[1]-means[0]
    result.update(cluster_interval(influence,retained.game_pk,effect))
    result.update(mean_A=means[1],mean_B=means[0],max_weight=float(retained._weight.max()),
                  max_relative_weight_A=float(retained.loc[retained.exposure.eq(1),'_weight'].max()*result['n_A']),
                  max_relative_weight_B=float(retained.loc[retained.exposure.eq(0),'_weight'].max()*result['n_B']),
                  effective_n_A=1/float((retained.loc[retained.exposure.eq(1),'_weight']**2).sum()),
                  effective_n_B=1/float((retained.loc[retained.exposure.eq(0),'_weight']**2).sum()))
    result['status']='estimated' if min(result['n_A'],result['n_B'])>=30 and result['n_games']>=20 else 'insufficient_data'
    return result,retained,counts.reset_index()


def balance(before,after,columns):
    records=[]
    for column in columns:
        if column not in before:continue
        numeric=pd.to_numeric(before[column],errors='coerce')
        values=[(column,numeric)] if numeric.notna().sum()==before[column].notna().sum() else [(column+'='+str(k),before[column].eq(k).astype(float)) for k in sorted(before[column].dropna().unique(),key=str)]
        for name,series in values:
            def smd(frame,weights=None):
                v=series.reindex(frame.index);group=frame.exposure
                groups=[v[group.eq(g)].dropna() for g in [0,1]]
                if any(len(x)<2 for x in groups):return np.nan
                denominator=np.sqrt((groups[0].var()+groups[1].var())/2)
                if not denominator:return 0. if groups[0].mean()==groups[1].mean() else np.inf
                means=[]
                for g in [0,1]:
                    good=group.eq(g)&v.notna();means.append(np.average(v[good],weights=frame.loc[good,weights] if weights else None))
                return (means[1]-means[0])/denominator
            records.append(dict(covariate=name,SMD_before=smd(before),SMD_after=smd(after,'_weight') if len(after) else np.nan))
    return records
