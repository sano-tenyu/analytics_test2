"""Forward fits on fixed day blocks and matched history comparisons."""
import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.linear_model import LogisticRegression,PoissonRegressor
from sklearn.metrics import log_loss,brier_score_loss,mean_poisson_deviance
from threadpoolctl import threadpool_limits

def matrix(f,post=False,extended=False):
    suffix='post' if post else 'pre'
    outs=f.outs_after if post else f.outs_before
    gap=f.gap_post if post else f.score_diff_before
    oof_state=pd.DataFrame({'inning':f.inning.clip(upper=10).fillna(-1).astype(int).astype(str),
        'half':f.home_bat.astype(str),'outs':outs.fillna(-1).astype(int).astype(str),
        'base':f['base_'+suffix].str.replace(r'\.0$','',regex=True),'gap':gap.clip(-6,6).fillna(-99).astype(int).astype(str)})
    array=pd.get_dummies(oof_state,dtype=float).to_numpy()
    if extended:
        load=f.post_pitch_load if post else f.pitch_load
        bf=f.post_bf_load if post else f.bf_load
        array=np.column_stack((array,f.bat_prior,f.pit_prior,f.starter,load.fillna(0)/50,load.isna().astype(int),bf.fillna(0)/15,f.same_hand))
    return np.ascontiguousarray(array)

def fit(x,y,poisson=False):
    m=PoissonRegressor(alpha=.002,max_iter=250) if poisson else LogisticRegression(C=1,solver='lbfgs',max_iter=300)
    with threadpool_limits(limits=1):
        m.fit(x,y)
    return m
def predict(m,x,poisson=False):
    with threadpool_limits(limits=1):
        return m.predict(x).clip(1e-6) if poisson else m.predict_proba(x)[:,1].clip(1e-6,1-1e-6)
def calibrate(raw,y,ev,weight=None):
    if len(np.unique(y))!=2:return ev
    with threadpool_limits(limits=1):
        model=LogisticRegression(C=100).fit(logit(raw).reshape(-1,1),y,sample_weight=weight)
        return model.predict_proba(logit(ev).reshape(-1,1))[:,1].clip(1e-6,1-1e-6)

def forward(f,y,x,poisson=False,weight=None,mini=False):
    y=np.asarray(y,dtype=float)
    ok=np.isfinite(y)
    prediction=np.full(len(y),np.nan)
    raw_result=prediction.copy()
    train_n=[]; block=f.block.to_numpy()
    if mini:
        first=np.array_split(np.unique(f.game_date[block==1]),4)
        for j in range(1,len(first)):
            tr=f.game_date.isin(np.concatenate(first[:j])).to_numpy()&ok
            ev=f.game_date.isin(first[j]).to_numpy()&ok
            if min(tr.sum(),ev.sum())<100 or (not poisson and len(np.unique(y[tr]))<2):continue
            model=fit(x[tr],y[tr],poisson)
            prediction[ev]=raw_result[ev]=predict(model,x[ev],poisson)
    for b in range(2,6):
        ev=(block==b)&ok
        cal=(block==b-1)&ok if b>=3 else np.zeros(len(y),dtype=bool)
        tr=(block<(b-1 if b>=3 else b))&ok
        if min(tr.sum(),ev.sum())<100 or (not poisson and len(np.unique(y[tr]))<2):continue
        if x.shape[1]:
            m=fit(x[tr],y[tr],poisson)
            raw_result[ev]=predict(m,x[ev],poisson)
            prediction[ev]=raw_result[ev]
            if cal.sum()>=100 and not poisson:
                prediction[ev]=calibrate(predict(m,x[cal]),y[cal],raw_result[ev])
        else:
            probability=float(y[tr].mean())
            prediction[ev]=raw_result[ev]=np.clip(probability,1e-6,None if poisson else 1-1e-6)
        train_n.append(dict(block=b,training=int(tr.sum()),calibration=int(cal.sum()) if x.shape[1] and not poisson else 0,evaluation=int(ev.sum()),
            latest_fit=f.game_date[tr].max(),latest_calibration=f.game_date[cal].max() if cal.any() and x.shape[1] and not poisson else '',earliest_eval=f.game_date[ev].min()))
    return prediction,raw_result,train_n

def metrics(y,p,poisson=False):
    if not len(y):return dict(n=0)
    if poisson:return dict(n=len(y),poisson_deviance=mean_poisson_deviance(y,p),observed=np.mean(y),predicted=np.mean(p))
    return dict(n=len(y),log_loss=log_loss(y,p,labels=[0,1]),brier=brier_score_loss(y,p),observed=np.mean(y),predicted=np.mean(p))

def calibration_summary(y,p):
    if len(y)<100 or len(np.unique(y))<2:return {}
    m=fit(logit(p).reshape(-1,1),y)
    return dict(calibration_slope=m.coef_[0,0],calibration_intercept=m.intercept_[0])

def targets(f,value,h,keys=('half_id',)):
    # Full sequence, ineligible observations remain in place and yield NA.
    team=f.groupby(list(keys),sort=False,dropna=False)
    seq=team[value].shift(-h)
    if keys==('half_id',):
        seq=seq.where(team.half_inning_pa_index.shift(-h).sub(f.half_inning_pa_index).eq(h))
        seq=seq.where(team.at_bat_number.shift(-h).sub(f.at_bat_number).eq(h))
    return seq

def histories(f,key,column,widths):
    gr=f.groupby(key,sort=False,dropna=False)
    for h in range(max(widths)):
        x=gr[column].shift(h)
        if key==['half_id']:
            x=x.where(f.half_inning_pa_index.sub(gr.half_inning_pa_index.shift(h)).eq(h)&f.at_bat_number.sub(gr.at_bat_number.shift(h)).eq(h))
        f[f'{column}_l{h}']=x
    for n in widths:
        mat=f[[f'{column}_l{k}' for k in range(n)]]
        f[f'{column}_mean{n}']=mat.sum(axis=1,min_count=n)/n
    return f
