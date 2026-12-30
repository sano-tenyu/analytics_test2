"""Support, standardized risk differences, calibrated exploratory uncertainty."""
import numpy as np
import pandas as pd
from scipy.stats import norm, t
from scipy.special import expit

CELLS=['inning','side','margin','outs','bases']
COVARIATES=['batter_prior','pitcher_prior','starter','pitch_load','bf_load','same_hand']
CLUSTERS=['game_pk','batter_id','pitcher_id']


def moments(score,table,cluster=CLUSTERS):
    separate=[]
    for key in cluster:
        k=pd.DataFrame({'group':table[key].to_numpy(),'score':score}).groupby('group').score.sum()
        if len(k)<20:
            return np.nan, np.nan
        separate.append(((k*k).sum()*len(k)/(len(k)-1),len(k)))
    return np.sqrt(sum(v for v,_ in separate)),min(n for _,n in separate)-1


def interval(value,score,table,display=100):
    se,df=moments(score,table)
    result=dict(effect=value*display)
    if np.isfinite(se) and se>0:
        c=t.ppf(.975,df)
        lo,hi=(value-c*se)*display,(value+c*se)*display
        result.update(ci_low=lo,ci_high=hi,p=2*t.sf(abs(value/se),df),se=se*display,
            mde80=(c+norm.ppf(.8))*se*display,df=df,
            absolute_differences_ruled_out=';'.join(str(x) for x in (1,2,3,5) if lo>-x and hi<x) if display==100 else '',
            status='estimated')
    else:
        result.update(status='hold_cluster_variance')
    return result


def smd(x,g,w):
    take=np.isfinite(x)
    x,g,w=x[take],g[take],w[take]
    vals=[]
    for arm in (0,1):
        m=g==arm
        if not m.any():
            return np.nan
        average=np.average(x[m],weights=w[m])
        vals.append((average,np.average((x[m]-average)**2,weights=w[m])))
    pooled=np.sqrt((vals[0][1]+vals[1][1])/2)
    return (vals[1][0]-vals[0][0])/pooled if pooled>0 else 0.0 if vals[0][0]==vals[1][0] else np.nan


def exact(frame,outcome='y',diagnostics=False,adjusted=False,display=100):
    d=frame.dropna(subset=CELLS+CLUSTERS+[outcome,'exposure']).copy()
    raw=d.exposure.value_counts()
    counts=d.groupby(CELLS+['exposure'],sort=False).size().unstack(fill_value=0).reindex(columns=[0,1],fill_value=0)
    supported=counts[counts.min(axis=1)>=5]
    a=d.merge(supported.reset_index(),on=CELLS,validate='many_to_one').reset_index(drop=True)
    n=len(a)
    result=dict(observed_E=int(raw.get(1,0)),observed_C=int(raw.get(0,0)),n=n,cells=len(supported),
                games=a.game_pk.nunique(),batters=a.batter_id.nunique(),pitchers=a.pitcher_id.nunique(),
                E=int(a.exposure.eq(1).sum()),C=int(a.exposure.eq(0).sum()))
    if n==0:
        return dict(**result,status='hold_no_support'),None,[]
    out=a[outcome].to_numpy()
    group=a.exposure.to_numpy()
    w=(a[0]+a[1]).to_numpy()/n / np.where(group==1,a[1],a[0])
    a['weight']=w
    bal=[]
    for v in COVARIATES+['inning','margin','outs','bases','side']:
        raw_smd=smd(d[v].to_numpy(),d.exposure.to_numpy(),np.ones(len(d))) if diagnostics else np.nan
        common_smd=smd(a[v].to_numpy(),group,np.ones(n)) if diagnostics else np.nan
        weighted_smd=smd(a[v].to_numpy(),group,w) if diagnostics else np.nan
        bal.append(dict(covariate=v,raw_smd=raw_smd,supported_smd=common_smd,weighted_smd=weighted_smd))
    def arm_est(sel):
        u=w[sel]
        return dict(ESS=1/np.sum(u**2),p99=np.quantile(u,.99),max=u.max(),y=np.dot(u,out[sel]))
    E,C=arm_est(group==1),arm_est(group==0)
    result.update(ess_E=E['ESS'],ess_C=C['ESS'],max_weight_E=E['max'],max_weight_C=C['max'],
                  p99_weight_E=E['p99'],p99_weight_C=C['p99'],mean_E=E['y'],mean_C=C['y'])
    if n<100 or min(E['ESS'],C['ESS'])<50:
        return dict(**result,status='hold_ess'),None,bal
    if adjusted:
        # Same support and weights, with linear adjustment for measured ability and workload.
        cent=a.groupby(CELLS,sort=False)[COVARIATES+[outcome,'exposure']].transform('mean')
        centered=a[COVARIATES+[outcome,'exposure']]-cent
        x=centered[COVARIATES].fillna(0).to_numpy()
        h=centered.exposure.to_numpy()
        y=centered[outcome].to_numpy()
        root=np.sqrt(w)
        residual_h=h-x@np.linalg.lstsq(x*root[:,None],h*root,rcond=None)[0]
        residual_y=y-x@np.linalg.lstsq(x*root[:,None],y*root,rcond=None)[0]
        denom=np.sum(w*residual_h**2)
        if denom<=0:
            return dict(**result,status='hold_collinear'),None,bal
        value=np.sum(w*residual_h*residual_y)/denom
        score=w*residual_h*(residual_y-value*residual_h)/denom
    else:
        center=a.groupby(CELLS+['exposure'],sort=False)[outcome].transform('mean').to_numpy()
        value=E['y']-C['y']
        score=w*(2*group-1)*(out-center)
    return dict(**result,**interval(value,score,a,display)),(value,score,a),bal


def dose(frame, exposure, step, display=100):
    d=frame.dropna(subset=CELLS+CLUSTERS+[exposure,'y']).copy()
    raw_n=len(d)
    if raw_n<200:
        return dict(n=raw_n,status='hold_ess')
    lo,hi=d[exposure].quantile([.05,.95])
    d=d[d[exposure].between(lo,hi)].copy()
    if len(d)<200 or hi-lo<1e-6:
        return dict(n=len(d),status='hold_no_variation',lower_support=lo,upper_support=hi)
    columns=COVARIATES+[exposure,'y']
    residual=d[columns]-d.groupby(CELLS,sort=False)[columns].transform('mean')
    y=residual.y.to_numpy(); u=residual[exposure].to_numpy()
    x=residual[COVARIATES].fillna(0).to_numpy()
    y=y-x@np.linalg.lstsq(x,y,rcond=None)[0]
    u=u-x@np.linalg.lstsq(x,u,rcond=None)[0]
    denom=np.dot(u,u)
    if denom<1e-8:
        return dict(n=len(d),status='hold_collinear')
    beta=np.dot(u,y)/denom
    return dict(n=len(d),observed=raw_n,lower_support=lo,upper_support=hi,effect_step=step,
                games=d.game_pk.nunique(),**interval(beta*step,u*(y-beta*u)/denom*step,d,display))


def interaction(inside,outside,display=100):
    if inside is None or outside is None:
        return dict(status='hold_no_support')
    a,x,u=inside
    b,y,v=outside
    return interval(a-b,np.r_[x,-y],pd.concat([u,v],ignore_index=True),display)


def synthetic(seed=202604,nrep=1000):
    """Exercise additive clusters under null, a known additive shift, and sparsity."""
    rng=np.random.default_rng(seed)
    records=[]
    for scenario in ('null','effect_03','rare','selected_on_unmeasured_form'):
        # Shared game, batter, pitcher factors create repeated opportunities.
        for i in range(nrep):
            n=1600
            game=np.repeat(np.arange(80),20)
            b=rng.integers(65,size=n); p=rng.integers(58,size=n)
            cell=rng.integers(10,size=n)
            actor=rng.normal(.0,.32,58)[p]
            gb=rng.normal(0,.22,80)[game]
            bb=rng.normal(0,.18,65)[b]
            tr=expit((-2.7 if scenario=='rare' else -.10)+.3*(cell%2)+(.9*actor if scenario=='selected_on_unmeasured_form' else 0))
            exposure=rng.random(n)<tr
            truth=.03 if scenario=='effect_03' else 0.
            y=rng.random(n)<np.clip(expit(-.6+.06*cell+actor+gb+bb)+exposure*truth,.001,.999)
            a=pd.DataFrame(dict(cell=cell,g=exposure.astype(int),y=y.astype(float),game_pk=game,batter_id=b,pitcher_id=p))
            groups=a.groupby(['cell','g']).y.agg(['size','mean']).unstack()
            common=groups['size'].dropna().min(axis=1).ge(5)
            rooms=common.index[common]
            a=a[a.cell.isin(rooms)].copy()
            if len(a)<100:
                records.append(dict(scenario=scenario,rep=i,status='hold'))
                continue
            G=a.g.to_numpy()
            ns=a.groupby(['cell','g']).y.transform('size').to_numpy()
            nt=a.groupby('cell').y.transform('size').to_numpy()
            w=nt/len(a)/ns
            if min(1/np.sum(w[G==1]**2),1/np.sum(w[G==0]**2))<50:
                records.append(dict(scenario=scenario,rep=i,status='hold'))
                continue
            center=a.groupby(['cell','g']).y.transform('mean').to_numpy()
            v=np.dot(w*(2*G-1),a.y)
            r=interval(v,w*(2*G-1)*(a.y.to_numpy()-center),a,1)
            contains=r.get('ci_low',np.nan)<=truth<=r.get('ci_high',np.nan)
            records.append(dict(scenario=scenario,rep=i,**r,covers_truth=contains,rejects_null=r.get('p',1)<.05))
    return pd.DataFrame(records)
