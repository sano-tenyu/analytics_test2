"""Fixed-origin empirical persistence, states, and matched-history analysis."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
from scipy.stats import norm
import run_phase_k_r3_8 as m
import run_phase_k_r3_7 as t
from supplement_phase_k_r3_7 import classify
import run_phase_k_r3_3 as old

def assoc(y,p,f,expected,groups,sd):
    xx=(np.asarray(f)-np.asarray(expected))/sd;yy=np.asarray(y)-np.asarray(p);den=np.dot(xx,xx)
    if den<=0:return dict(effect=np.nan,ci_low=np.nan,ci_high=np.nan,p_value=np.nan)
    beta=np.dot(xx,yy)/den;inf=xx*(yy-beta*xx)/den;z=pd.Series(inf).groupby(np.asarray(groups)).sum();se=np.sqrt(np.sum(z*z)*len(z)/max(len(z)-1,1))
    return dict(effect=beta,ci_low=beta-1.96*se,ci_high=beta+1.96*se,p_value=2*norm.sf(abs(beta/se)) if se else np.nan,clusters=len(z),MDE80=2.802*se)

def main(o):
    d=joblib.load(o/'prepared_full.joblib');v=pd.read_csv(o/'allowed_games.csv');assert set(d.game_pk)<=set(v.game_pk)
    chunks=[]
    for split in ['train','validation']:
        a,b,n=joblib.load(m.R/f'07_shy_reconstruction/v3/{split}_reconstructed.joblib');assert set(a.game_pk)==set(v.loc[v.dataset_split.eq(split),'game_pk'])
        cols=m.KEY+[f'K_first_swing_{h}_{x}' for h in range(1,11) for x in ['num','den']]
        z=a[cols].copy(); lookup=a.set_index(m.KEY)['Y_avg_velocity']
        for h in range(1,11):
            idx=pd.MultiIndex.from_arrays([a.game_pk,pd.to_numeric(a[f'J_target_{h}'],errors='coerce')],names=m.KEY);z[f'future_velocity_{h}']=lookup.reindex(idx).to_numpy()
        chunks.append(z)
    d=d.merge(pd.concat(chunks),on=m.KEY,validate='one_to_one')
    for h in range(1,11):
        for k in ['first_swing']:
            den=d[f'K_{k}_{h}_den'];d[f'future_{k}_{h}']=d[f'K_{k}_{h}_num']/den.where(den.gt(0))
    e=d[d.eligible].copy();train=e[e.dataset_split.eq('train')];val=e[e.dataset_split.eq('validation')]
    # Residualize F on S and S+H with models trained exclusively on earlier training observations.
    ab=m.design(train,val);fd={}
    for name,cols in [('S',[]),('SH',m.H)]:
        fd[name]=pd.Series(m.predict(train,val,cols,'N06','continuous',ab=ab),index=val.index)
    sd=train.N06.std(ddof=0);r=[];a=[];pts=[];counts=[]
    for domain,prefix,kind in [('score','J_Y_score','binary'),('reach','J_Y_reach','binary'),('strikeout','J_Y_strikeout','binary'),('batter_action','future_first_swing','binary'),('pitcher_action','future_velocity','continuous')]:
        for h in range(1,11):
            target=f'{prefix}_{h}';tr=train[train[target].notna()];va=val[val[target].notna()]
            if len(tr)<100 or len(va)<100:continue
            ab=m.design(tr,va)
            vv={'B00':[],'B01':m.H,'B06':['N05'],'B07':['N06'],'B08':['W_rho0.7','R_rho0.7'],'B16':m.H+['N06']}
            pred={name:m.predict(tr,va,cs,target,kind,ab=ab) for name,cs in vv.items()}
            counts.append(dict(domain=domain,h=h,train=len(tr),validation=len(va),train_games=tr.game_pk.nunique(),validation_games=va.game_pk.nunique(),validation_fraction=len(va)/len(val)))
            for base,new in [('B00','B06'),('B00','B07'),('B00','B08'),('B01','B16')]:
                r.append(dict(domain=domain,h=h,target=target,baseline=base,model=new,train=len(tr),validation=len(va),family='h1_5' if h<=5 else 'h6_10',**m.boot(va[target],pred[base],pred[new],va.game_pk,kind)))
            for base,key in [('B00','S'),('B01','SH')]:
                z=assoc(va[target],pred[base],va.N06,fd[key].loc[va.index],va.game_pk,sd)
                a.append(dict(domain=domain,h=h,adjustment=key,n=len(va),unadjusted=va[target].corr(va.N06),mean_Y=va[target].mean(),**z))
            p=va[m.KEY].copy();p['domain']=domain;p['h']=h;p['Y']=va[target];p['p_S']=pred['B00'];p['p_SH']=pred['B01'];p['p_SF']=pred['B07'];p['p_SHF']=pred['B16'];p['M_old']=p.p_SH-p.p_S;p['M_new']=p.p_SF-p.p_S;p['M_incremental']=p.p_SHF-p.p_SH;pts.append(p)
        print('persistence',domain,flush=True)
    # Same h10 observable population for score/reach/K. Compare identical targets.
    for domain in ['score','reach','strikeout']:
        cols=[f'J_Y_{domain}_{h}' for h in range(1,11)];u=e[e[cols].notna().all(axis=1)];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
        ab=m.design(tr,va)
        for h in [1,3,5,10]:
            target=f'J_Y_{domain}_{h}';p0=m.predict(tr,va,[],target,'binary',ab=ab);p1=m.predict(tr,va,['N06'],target,'binary',ab=ab)
            r.append(dict(domain=domain,h=h,target=target,baseline='B00',model='B07',train=len(tr),validation=len(va),family='h10_common',**m.boot(va[target],p0,p1,va.game_pk,'binary')))
    rr=pd.DataFrame(r);rr['q_value']=rr.groupby('family').p_value.transform(old.bh);rr['decision']=np.where(rr.q_value.lt(.05)&rr.ci_high.lt(0),'improved',np.where(rr.q_value.lt(.05)&rr.ci_low.gt(0),'worse','unconfirmed'));m.save(rr,o,'fixed_origin_comparisons.csv')
    aa=pd.DataFrame(a);aa['q_value']=aa.groupby(['adjustment','domain']).p_value.transform(old.bh);m.save(aa,o,'adjusted_associations.csv');m.save(counts,o,'horizon_observation_counts.csv');pd.concat(pts).to_csv(o/'fixed_origin_predictions.csv.gz',index=False)
    states(d,o)

def states(d,o):
    e=d[d.eligible].copy()
    # State classification fitted exclusively on train. Predict the following PA, never same event.
    thresholds=[];series=[]
    post='rho_0.7_post_home';ref=d.loc[d.dataset_split.eq('train'),post].dropna()
    for q0 in [.75,.90,.95]:
        threshold=ref.abs().quantile(q0)
        for mode,off,confirm in [('same',threshold,1),('hysteresis',threshold*.5,1),('confirm3',threshold*.5,3)]:
            ID=f'q{q0}_{mode}';thresholds.append(dict(id=ID,on=threshold,off=off,confirm=confirm))
            for game,x in d.groupby('game_pk',sort=False):
                after=classify(x[post].to_numpy(),threshold,off,confirm);before=np.r_[np.nan,after[:-1]]*x.home_sign.to_numpy();before2=np.r_[np.nan,np.nan,after[:-2]]*x.home_sign.to_numpy()
                z=x[m.KEY].copy();z['id']=ID;z['state']=before;z['prior_state']=before2;z['post_home']=after;z['split']=x.dataset_split;z['half_change']=x.half_change;z['pitcher_change']=x.pitcher_change;series.append(z)
    m.save(thresholds,o,'state_thresholds.csv');ss=pd.concat(series);ss.to_csv(o/'state_series.csv.gz',index=False)
    sr=[];groups=[]
    for ID,x in ss.groupby('id'):
        u=e.merge(x[m.KEY+['state','prior_state']].rename(columns={'state':'candidate_state'}),on=m.KEY,validate='one_to_one');u=u[u.candidate_state.notna()&u.J_Y_score_1.notna()]
        tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
        for z in [tr,va]:
            z['state_positive']=z.candidate_state.eq(1).astype(float);z['state_negative']=z.candidate_state.eq(-1).astype(float)
        ab=m.design(tr,va);p0=m.predict(tr,va,[],'J_Y_score_1','binary',ab=ab);pc=m.predict(tr,va,['N06'],'J_Y_score_1','binary',ab=ab);ps=m.predict(tr,va,['state_positive','state_negative'],'J_Y_score_1','binary',ab=ab)
        for base,new,x0,x1 in [('S','state',p0,ps),('continuous','state',pc,ps)]:sr.append(dict(id=ID,baseline=base,model=new,train=len(tr),validation=len(va),**m.boot(va.J_Y_score_1,x0,x1,va.game_pk,'binary')))
        va=va.assign(residual=va.J_Y_score_1-p0);va['transition']=np.select([va.candidate_state.eq(0)&va.prior_state.ne(0),va.candidate_state.eq(1)&va.prior_state.eq(-1),va.candidate_state.eq(-1)&va.prior_state.eq(1),va.candidate_state.ne(0)&va.prior_state.eq(0),va.candidate_state.ne(0)&va.candidate_state.eq(va.prior_state)],['end','negative_to_positive','positive_to_negative','onset','continue'],default='neutral_or_missing')
        for label,z in va.groupby('transition'):
            groups.append(dict(id=ID,transition=label,n=len(z),games=z.game_pk.nunique(),observed_mean=z.J_Y_score_1.mean(),mean_residual=z.residual.mean()))
    sr=pd.DataFrame(sr);sr['q_value']=old.bh(sr.p_value);m.save(sr,o,'state_prediction_comparisons.csv');m.save(groups,o,'transition_future_results.csv')
    # Matched state groups with comparable observed support, both train and validation.
    u=e[e.J_Y_score_1.notna()].copy();u['stratum']=u.inning.clip(upper=10).astype(str)+'|'+u.margin.clip(-3,3).astype(str)+'|'+u.outs.astype(str)+'|'+u.base.astype(str);u['group']=u.N06.gt(0).astype(int);u['Y']=u.J_Y_score_1
    support=[]
    for split,x in u.groupby('dataset_split'):
        q=x.groupby(['stratum','group']).size().unstack(fill_value=0);support.append(set(q[q.min(axis=1)>=5].index))
    keep=set.intersection(*support);z=u[u.stratum.isin(keep)&u.dataset_split.eq('validation')];res=old.adjustment(z,'group','Y')
    m.save([dict(analysis='positive vs nonpositive F; exact coarse current state',strata=len(keep),**(res or {}))],o,'matched_state_analysis.csv')
    print('persistence and state comparison complete',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--states-only',action='store_true');a=p.parse_args();states(joblib.load(a.output/'prepared_full.joblib'),a.output) if a.states_only else main(a.output)
