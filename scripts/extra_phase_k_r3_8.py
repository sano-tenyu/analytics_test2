"""Representative continuous selection, model variants, matched hypotheses, and synthetic controls."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
from scipy.optimize import minimize
from scipy.special import expit,logit
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
import run_phase_k_r3_8 as m
import run_phase_k_r3_3 as old
from bootstrap_phase_k_r3_8 import fit_offset

def synthetic(o):
    rng=np.random.default_rng(m.SEED);rows=[]
    for case in range(1,13):
        for rep in range(40):
            n=1800;S=rng.normal(size=n);A=rng.normal(size=n);T=rng.normal(size=n);W=rng.normal(size=(n,10))+.3*S[:,None]+.4*A[:,None];R=rng.normal(size=(n,10))+.25*S[:,None]+.4*T[:,None];C=(W+R)/2
            sh=C@(.25**np.arange(10));lo=C@(.9**np.arange(10));pos=np.maximum(C,0)@(.9**np.arange(10));neg=np.maximum(-C,0)@(.25**np.arange(10));sep=W@(.9**np.arange(10))+R@(.25**np.arange(10));transfer=.5*W@(.7**np.arange(10))+.4*R@(.5**np.arange(10));kernel=C@np.exp(-np.arange(10)**2/18)
            state=np.where(S>0,lo,sh);effect=[np.zeros(n),sh,lo/2,(pos-neg)/2,state/2,sep/3,transfer,np.zeros(n),np.zeros(n),np.zeros(n),kernel/2,np.where(S>0,lo/2,0)][case-1]
            baseline=S+(A if case==8 else 0)+(T if case==9 else 0)+(S*S*.5 if case==10 else 0);y=rng.binomial(1,expit(baseline+effect))
            X=np.c_[S,A,T,S*S];weak=X[:,:1]
            tr=np.arange(1200);va=np.arange(1200,1800)
            # Candidate grid chosen within training split. Include alternatives to the generating kernel.
            grid={f'rho_{m.rn(r)}':C@(r**np.arange(10)) for r in m.RHOS};grid.update(asym=(pos-neg),state=state,separate=sep,transfer=transfer,gaussian=kernel,subgroup=np.where(S>0,lo,0))
            def pred(x,train,test):
                with threadpool_limits(limits=1):a=LogisticRegression(C=1,max_iter=150).fit(x[train],y[train]);return a.predict_proba(x[test])[:,1]
            scores=[]
            for name,feat in grid.items():p=pred(np.c_[X,feat],np.arange(800),np.arange(800,1200));scores.append((m.loss(y[800:1200],p,'binary'),name))
            _,selected=min(scores);feat=grid[selected];p0=pred(X,tr,va);p1=pred(np.c_[X,feat],tr,va);pweak=pred(weak,tr,va);pweakh=pred(np.c_[weak,feat],tr,va)
            z=m.boot(y[va],p0,p1,np.arange(len(va))//6,'binary',rep=300);zw=m.boot(y[va],pweak,pweakh,np.arange(len(va))//6,'binary',rep=300)
            true_rho=.25 if case==2 else .9 if case==3 else np.nan;rho=float(selected.split('_')[1]) if selected.startswith('rho_') else np.nan
            # Oracle (known generating feature) coefficient coverage for simple S02/S03; separate from selection.
            cover=np.nan;estimate=np.nan
            if case in [2,3]:
                Z=np.c_[np.ones(n),X,sh if case==2 else lo];fit=LogisticRegression(C=1e6,fit_intercept=False,max_iter=250).fit(Z[tr],y[tr]);p=fit.predict_proba(Z[tr])[:,1];cov=np.linalg.pinv((Z[tr].T*(p*(1-p)))@Z[tr]);estimate=fit.coef_[0,-1];se=np.sqrt(cov[-1,-1]);truth=1 if case==2 else .5;cover=float(abs(estimate-truth)<=1.96*se)
            rows.append(dict(case=f'S{case:02}',rep=rep,selected=selected,true_rho=true_rho,selected_rho=rho,rho_error=abs(true_rho-rho),half_life_error=abs(abs(np.log(.5)/np.log(true_rho))-abs(np.log(.5)/np.log(rho))) if np.isfinite(true_rho) and 0<rho<1 else np.nan,oracle_beta=estimate,oracle_coverage=cover,weak_difference=zw['difference'],weak_detect=zw['ci_high']<0,detected=z['ci_high']<0,**z))
    r=pd.DataFrame(rows);m.save(r,o,'synthetic_repetition_results.csv')
    m.save(r.groupby('case').agg(reps=('rep','size'),detection_rate=('detected','mean'),weak_detection=('weak_detect','mean'),mean_loss_difference=('difference','mean'),rho_mae=('rho_error','mean'),half_life_mae=('half_life_error','mean'),oracle_coverage=('oracle_coverage','mean')).reset_index(),o,'synthetic_summary.csv')
    print('synthetic 12 processes complete',flush=True)

def continuous(d,o):
    u=d[d.eligible&d.fixed_20.notna()&d.J_Y_score_1.notna()].copy();colsW=[f'WL{k}' for k in range(1,21)];colsR=[f'RL{k}' for k in range(1,21)];u=u[u[colsW+colsR].notna().all(axis=1)]
    train=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];dates=sorted(train.game_date.unique());blocks=np.array_split(dates,5);cache=[]
    for block in blocks[3:]:
        a=train[train.game_date.lt(block[0])].copy();b=train[train.game_date.isin(block)].copy();cache.append((a,b,m.design(a,b),1/a.W.std(ddof=0),1/a.R.std(ddof=0)))
    calls=[]
    def objective(z):
        alpha,rho=z;weight=rho**np.arange(20);losses=[]
        for a,b,ab,sw,sr in cache:
            for f in [a,b]:f['cand']=alpha*sw*(f[colsW].to_numpy()@weight)+(1-alpha)*sr*(f[colsR].to_numpy()@weight)
            p=m.predict(a,b,['cand'],'J_Y_score_1','binary',ab=ab);losses.append(m.loss(b.J_Y_score_1,p,'binary'))
        result=np.mean(losses);calls.append(dict(alpha=alpha,rho=rho,loss=result));return result
    for init in [[.25,.25],[.5,.7],[.75,.95]]:minimize(objective,init,method='Powell',bounds=[(0,1),(0,1)],options={'maxfev':24,'maxiter':3,'xtol':.03})
    for a in [0,1]:
        for r in [0,1]:objective([a,r])
    result=pd.DataFrame(calls);m.save(result,o,'continuous_joint_cv.csv');best=result.sort_values('loss').iloc[0];sw=1/train.W.std(ddof=0);sr=1/train.R.std(ddof=0);w=best.rho**np.arange(20)
    for x in [train,va]:x['N08_cont20']=best.alpha*sw*(x[colsW].to_numpy()@w)+(1-best.alpha)*sr*(x[colsR].to_numpy()@w);x['exp20']=.5*(x[colsW].to_numpy()@(.7**np.arange(20)) + x[colsR].to_numpy()@(.7**np.arange(20)))
    ab=m.design(train,va);pred={name:m.predict(train,va,cols,'J_Y_score_1','binary',ab=ab) for name,cols in {'B00':[],'fixed20':['W_fixed20','R_fixed20'],'N06_20':['exp20'],'N08_cont20':['N08_cont20'],'lags20':colsW+colsR}.items()}
    rows=[]
    for a,b in [('B00','N08_cont20'),('N06_20','N08_cont20'),('B00','lags20'),('N06_20','lags20'),('fixed20','N06_20')]:rows.append(dict(baseline=a,model=b,alpha=best.alpha,rho=best.rho,train=len(train),validation=len(va),**m.boot(va.J_Y_score_1,pred[a],pred[b],va.game_pk,'binary')))
    m.save(rows,o,'continuous_and_same20.csv')
    # Strong model, equal averaging, and strict OOF offset representative score model on 5PA common.
    u=d[d.eligible&d.J_Y_score_1.notna()].copy();tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];ab=m.design(tr,va)
    preds={}
    for fam in ['linear','hist']:
        for strong in [False,True]:
            for name,cols in [('S',[]),('SF',['N06'])]:preds[f'{fam}_{strong}_{name}']=m.predict(tr,va,cols,'J_Y_score_1','binary',fam,ab,strong)
    preds['average_S']=.5*(preds['linear_False_S']+preds['hist_False_S']);preds['average_SF']=.5*(preds['linear_False_SF']+preds['hist_False_SF'])
    dates=sorted(tr.game_date.unique());blocks=np.array_split(dates,5);cal=[]
    for block in blocks[2:]:
        a=tr[tr.game_date.lt(block[0])];b=tr[tr.game_date.isin(block)].copy();b['p']=m.predict(a,b,[],'J_Y_score_1','binary');cal.append(b)
    cal=pd.concat(cal);beta,mu,sd=fit_offset(logit(np.clip(cal.p,1e-6,1-1e-6)),cal.N06.to_numpy(),cal.J_Y_score_1.to_numpy())
    preds['offset_SF']=expit(logit(np.clip(preds['linear_False_S'],1e-6,1-1e-6))+beta*(va.N06.to_numpy()-mu)/sd)
    rows=[]
    for a,b in [('linear_False_S','linear_False_SF'),('linear_True_S','linear_True_SF'),('hist_False_S','hist_False_SF'),('hist_True_S','hist_True_SF'),('average_S','average_SF'),('linear_False_S','offset_SF')]:rows.append(dict(baseline=a,model=b,train=len(tr),validation=len(va),**m.boot(va.J_Y_score_1,preds[a],preds[b],va.game_pk,'binary')))
    # Exclude opaque WE and LI from S; RE-only candidate; fixed same cohort.
    s0=[z for z in m.S if z not in ['WE','LI']];ab0=m.design(tr,va,s0);p0=m.predict(tr,va,[],'J_Y_score_1','binary',ab=ab0);p1=m.predict(tr,va,['R_rho0.7'],'J_Y_score_1','binary',ab=ab0);rows.append(dict(baseline='S_no_WE_LI',model='RE_only',train=len(tr),validation=len(va),**m.boot(va.J_Y_score_1,p0,p1,va.game_pk,'binary')))
    m.save(rows,o,'estimation_method_comparisons.csv')
    # Windows and scale normalization sensitivity from paired observed underlying lag values.
    a=tr.copy();b=va.copy();ab=m.design(a,b);p0=m.predict(a,b,[],'J_Y_score_1','binary',ab=ab);rows=[]
    for method in ['raw','N02','z','RMS','robust']:
        # Estimate normalization solely from training raw event values; apply same 5PA clock.
        w=a.WPA.dropna();r=a.RE24.dropna()
        if method=='raw':sw=sr=1.;mw=mr=0.
        elif method=='N02':sw=w.std(ddof=0);sr=r.std(ddof=0);mw=mr=0.
        elif method=='z':sw=w.std(ddof=0);sr=r.std(ddof=0);mw=w.mean();mr=r.mean()
        elif method=='RMS':sw=np.sqrt(np.mean(w*w));sr=np.sqrt(np.mean(r*r));mw=mr=0.
        else:sw=(w.quantile(.75)-w.quantile(.25))/1.349;sr=(r.quantile(.75)-r.quantile(.25))/1.349;mw=mr=0.
        # Exact signed count of prior five bundles is separately computed, accounting for runner-only and sides.
        norm0=pd.read_csv(m.P6/'normalization_comparison.csv');oldw=norm0.loc[norm0.method.eq('N02')&norm0.metric.eq('WPA'),'scale'].item();oldr=norm0.loc[norm0.method.eq('N02')&norm0.metric.eq('RE24'),'scale'].item()
        if method=='z':continue # signed-count center requires separate signed event count; handled below in diagnosis
        for x in [a,b]:x['scale_candidate']=.5*(x.W_fixed5*oldw/sw+x.R_fixed5*oldr/sr)
        pp=m.predict(a,b,['scale_candidate'],'J_Y_score_1','binary',ab=ab);rows.append(dict(method=method,scale_W=sw,scale_R=sr,**m.boot(b.J_Y_score_1,p0,pp,b.game_pk,'binary')))
    m.save(rows,o,'scale_sensitivity.csv')
    print('continuous and method comparisons complete',flush=True)

def hypotheses(d,o):
    # Representative F groups: original feature definition retained where available, target alignment marked.
    defs=[(1,'prev_offensive_inning_3up3down','Y_current_half_inning_score_flag'),(2,'prev_defensive_inning_3up3down','Y_current_half_inning_score_flag'),(3,'prev_defensive_inning_strikeouts','Y_current_half_inning_score_flag'),(4,'prev_defensive_inning_pitches','Y_current_half_inning_score_flag'),(8,'h_escaped_risp','Y_current_half_inning_score_flag'),(19,'h_prior_score_step','J_Y_score_1'),(20,'h_reach_streak','J_Y_reach_1'),(21,'h_pitcher_k_streak','J_Y_strikeout_1'),(22,'h_pitcher_walks_3','J_Y_reach_1'),(23,'h_hr_1','J_Y_score_1'),(24,'h_pitcher_last_error','J_Y_reach_1'),(26,'h_hr_1','Y_first_pitch_swing'),(27,'h_batter_two_outs','chase_rate'),(28,'h_prior_score_step','Y_first_pitch_swing'),(29,'h_pitcher_last_error','strike_rate'),(34,'h_bunt_1','J_Y_score_1')]
    # Some F features are not in H5; load exact sealed PA fields when present.
    cols=[x[1] for x in defs if x[1] not in d]
    if cols:
        chunks=[]
        for split in ['train','validation']:
            a,b,n=joblib.load(m.R/f'07_shy_reconstruction/v3/{split}_reconstructed.joblib');chunks.append(a[m.KEY+[z for z in set(cols) if z in a]].copy())
        d=d.merge(pd.concat(chunks),on=m.KEY,validate='one_to_one')
    rows=[]
    for no,H,y in defs:
        if H not in d:continue
        k='continuous' if y in ['chase_rate','strike_rate'] else 'binary';u=d[d.eligible&d[H].notna()&d[y].notna()];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
        if len(tr)<100 or len(va)<100:continue
        ab=m.design(tr,va);pred={name:m.predict(tr,va,cs,y,k,ab=ab) for name,cs in {'S':[],'SH':[H],'SF':['N06'],'SHF':[H,'N06']}.items()}
        for x,z in [('S','SH'),('S','SF'),('SH','SHF')]:rows.append(dict(hypothesis=no,history=H,target=y,baseline=x,model=z,train=len(tr),validation=len(va),scope='representative PA-origin proxy, not exact prior hypothesis',**m.boot(va[y],pred[x],pred[z],va.game_pk,k)))
    m.save(rows,o,'F_hypothesis_connections.csv')
    # P01-P12 exact event-order anchor joining, prior original support only.
    pp=[]
    for id in ['P01','P02','P03','P04','P05','P06-B','P07','P08','P12']:
        a=pd.read_csv(m.pre.PREVIOUS/f'cohort_{id}.csv.gz',low_memory=False)
        assert set(a.game_pk)<=set(pd.read_csv(o/'allowed_games.csv').game_pk)
        a=a[a.in_support].copy();cols=d.loc[d.valid_origin,['game_pk','first_order','N06','game_date']].rename(columns={'first_order':'origin_order','N06':'F_new','game_date':'F_date'})
        a=a.merge(cols,on=['game_pk','origin_order'],how='inner',validate='many_to_one');a=a[a.F_new.notna()]
        unit,ex,y,elig,H=old.SPECS[id];k='binary'
        if id=='P06-B':a['F_new']=-a.F_new
        S=old.S+(['role'] if id=='P12' else [])
        tr=a[a.dataset_split.eq('train')&a[y].notna()];va=a[a.dataset_split.eq('validation')&a[y].notna()]
        if len(tr)<50 or len(va)<20 or tr[y].nunique()<2:pp.append(dict(id=id,train=len(tr),validation=len(va),status='insufficient exact matching'));continue
        pred={name:m.pre.fit_pred(tr,va,S+cs,y,k,'linear') for name,cs in {'S':[],'SH':H,'SF':['F_new'],'SHF':H+['F_new']}.items()}
        for x,z in [('S','SH'),('S','SF'),('SH','SHF')]:pp.append(dict(id=id,train=len(tr),validation=len(va),status='exact event order matched; P07 team entry signal distinct from personal appearance history',baseline=x,model=z,**m.boot(va[y],pred[x],pred[z],va.game_pk if id!='P07' else va.pitcher,k)))
    m.save(pp,o,'P_hypothesis_connections.csv')
    print('hypothesis connections complete',flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',choices=['synthetic','continuous','hypotheses'],required=True);a=p.parse_args()
    if a.stage=='synthetic':synthetic(a.output)
    else:
        d=joblib.load(a.output/'prepared_full.joblib')
        if a.stage=='continuous':continuous(d,a.output)
        else:hypotheses(d,a.output)
if __name__=='__main__':main()
