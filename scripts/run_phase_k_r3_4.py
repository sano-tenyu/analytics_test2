"""K-R3-4. Train-only vector geometry and matched, fixed-origin validation."""
from pathlib import Path
import argparse,json,subprocess
import numpy as np
import pandas as pd
import joblib
from sklearn.decomposition import PCA
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.covariance import LedoitWolf
from threadpoolctl import threadpool_limits
import run_phase_k_r3_8 as m
import run_phase_k_r3_3 as old

P=m.BASE/'phase_k_r3_8_full_formula_validation_20261224'
KEY=m.KEY; S=m.S; H=m.H; SEED=m.SEED
BV={}
def save(x,o,n):m.save(x,o,n)
def register(o):
 assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='development_19'
 assert subprocess.run(['git','merge-base','--is-ancestor','development_18','HEAD']).returncode==0
 o.mkdir(exist_ok=False)
 v=pd.read_csv(P/'allowed_games.csv'); sp=pd.read_csv(m.BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split'])
 assert sp.game_pk.is_unique and sp.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364,'test':360}
 assert v.game_pk.is_unique and len(v.merge(sp[sp.dataset_split.ne('test')],on=['game_pk','dataset_split']))==2069 and not set(v.game_pk)&set(sp.loc[sp.dataset_split.eq('test'),'game_pk'])
 prior=json.loads((P/'analysis_contract.json').read_text());assert json.loads((P/'final_audit.json').read_text())['final360_content_reads']==0
 hashes={str(f):old.sha(f) for f in P.rglob('*') if f.is_file()}
 for f,h in {**prior['protected'],**prior['upstream']}.items():assert old.sha(Path(f))==h
 c=dict(branch='development_19',head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),reference=prior['reference_through'],protected=hashes,upstream=prior['upstream'],seed=SEED,bootstrap=1000,main='5 h1 outcomes, linear and hist; BM05 vs BM00/BM01/BM02, BM13 vs BM01, BM14 vs BM02, BM10/BM11 vs BM09; BH family',secondary='all BM variants linear, 3 additional outcomes; fixed-origin h1-5 and h6-10 separate BH; subgroup and state conditional exploratory',geometry='strict previous five completed PA, runner events counted once; cumulative W/R from earliest to latest relative zero; train standardization, LedoitWolf, PCA(4), KMeans k in 3/4/5; DTW constrained radius 1 deterministic sample',threshold='train quantiles only; no equivalence margin established',split={'train':1705,'validation':364,'protected':360})
 (o/'analysis_contract.json').write_text(json.dumps(c,indent=2));v.to_csv(o/'allowed_games.csv',index=False)
 hypotheses=['same state different history','order','direction','strength','positive versus negative accumulation','win versus run','trajectory class','offense defense','fixed-origin persistence','context and dynamics']
 save([dict(id=f'BQ{i:02}',question=x,null='no difference under registered comparison',alternative='nonzero adjusted difference or negative paired loss difference',population='eligible strict five completed PA; fixed split',origin='before first physical pitch',adjustment='S and S+H where specified',target='representative five domains; score for geometry',test='game-cluster 1000 draws / BH; matched-state sandwich',practical='no established margin; CI/MDE',limit='observational, validation reused') for i,x in enumerate(hypotheses,1)],o,'BQ_registry.csv')
 return v,c
def vectors(d):
 w=d[[f'WL{k}' for k in range(5,0,-1)]].to_numpy(dtype=float);r=d[[f'RL{k}' for k in range(5,0,-1)]].to_numpy(dtype=float);z=np.stack([w,r],axis=2)
 assert np.isfinite(z).all()
 history=np.cumsum(z,axis=1); steps=z; n=np.linalg.norm(steps,axis=2);length=n.sum(1);end=history[:,-1];mag=np.linalg.norm(end,axis=1)
 dot=np.sum(steps[:,1:]*steps[:,:-1],axis=2);den=n[:,1:]*n[:,:-1];cos=np.divide(dot,den,out=np.full_like(dot,np.nan),where=den>0)
 turn=np.arccos(np.clip(cos,-1,1)); tc=np.isfinite(turn).sum(1)
 extra=dict(norm05=mag,path_length=length,path_eff=np.divide(mag,length,out=np.zeros_like(mag),where=length>0),path_speed=length/5,path_acceleration=(n[:,-1]-n[:,0])/4,turn_mean=np.divide(np.nansum(turn,1),tc,out=np.full(len(d),np.nan),where=tc>0),turn_reverse=(cos<0).sum(1),crossing=((history[:,1:]*history[:,:-1])<0).sum((1,2)),W_end=end[:,0],R_end=end[:,1],W_peak=history[:,:,0].max(1),R_peak=history[:,:,1].max(1),W_trough=history[:,:,0].min(1),R_trough=history[:,:,1].min(1))
 for j,k in enumerate(['W','R']):
    x=z[:,:,j];extra[k+'_positive']=np.maximum(x,0).sum(1);extra[k+'_negative']=np.maximum(-x,0).sum(1);extra[k+'_sd']=x.std(1);extra[k+'_max']=x.max(1);extra[k+'_min']=x.min(1);extra[k+'_last']=x[:,-1];extra[k+'_reversals']=((x[:,1:]*x[:,:-1])<0).sum(1)
 # Past bundle endpoints: same game, strictly earlier, fixed focal team orientation.
 return pd.concat([d,pd.DataFrame(extra,index=d.index)],axis=1),history
def prepare(v,c,o):
 d=joblib.load(P/'prepared_full.joblib');assert set(d.game_pk)<=set(v.game_pk) and d.game_date.gt(c['reference']).all()
 assert not d.duplicated(KEY).any() and d.groupby('game_pk').first_order.shift(-1).sub(d.last_order).dropna().gt(0).all()
 raw=pd.read_csv(m.R/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',usecols=['game_pk','is_physical_pitch','pa_terminal','appearance_id','event_type']);assert set(raw.game_pk)==set(v.game_pk)
 save([dict(events=len(raw),physical=raw.is_physical_pitch.sum(),completed=raw.pa_terminal.sum(),appearances=raw.appearance_id.nunique())],o,'source_counts.csv')
 save(raw.merge(v[['game_pk','dataset_split']],on='game_pk').groupby(['dataset_split','event_type']).size().reset_index(name='n'),o,'decision_counts.csv')
 ref=json.loads((m.P6/'feature_parameters.json').read_text())
 # Team-specific component histories, previous state differences and event recency.
 records=[]
 for game,x in d.groupby('game_pk',sort=False):
    s=x.home_sign.to_numpy();steps=x.completed.astype(int).to_numpy();w=x.W.to_numpy()*s;r=x.R.to_numpy()*s;valid=np.isfinite(w)&np.isfinite(r);w=np.where(valid,w,np.nan);r=np.where(valid,r,np.nan)
    z=pd.DataFrame(index=x.index)
    for perspective in [1,-1]:
       off=s==perspective
       for k,arr in [('W',w),('R',r)]:
          for label,mask in [('O',off),('D',~off)]:
             for clock,st in [('all',steps),('own',steps*mask)]:
                vec=m.t.recur(np.where(valid,np.where(mask,arr*perspective,0),np.nan),.7,st)[0]
                z.loc[x.index[off],f'{label}{k}_{clock}']=vec[off]
       for k,arr in [('W',w),('R',r)]:
          for lab,f in [('plus',np.maximum(arr*perspective,0)),('minus',np.maximum(-arr*perspective,0))]:
             z.loc[x.index[off],f'{k}_{lab}dec']=m.t.recur(f,.7,steps)[0][off]
    for k,arr in [('W',w),('R',r)]:
       for name,g in [('sqrt',np.sqrt(x.LI)),('log',np.log1p(x.LI)/np.log(2)),('clip',np.sqrt(x.LI.clip(upper=ref['LI_clip_q99'])))]:
          z[k+'LI_'+name]=m.t.recur(arr*g.to_numpy(),.7,steps)[0]*s
    for k in ['home_WE_before','RE','LI','home_before','away_before']:
       z['prev_'+k]=x[k].shift()
    z['hist_WE']=sum((x.home_WE_before-.5).shift(k) for k in range(1,6))*s/5
    z['hist_RE']=sum(x.RE.shift(k) for k in range(1,6))/5;z['hist_LI']=sum(x.LI.shift(k) for k in range(1,6))/5
    clock=np.cumsum(steps)
    for name,ev in [('HR',x.pa_result.eq('home_run')),('XBH',x.pa_result.isin(['double','triple','home_run'])),('BB',x.pa_result.isin(['walk','hit_by_pitch'])),('K',x.pa_result.isin(old.K)),('DP',x.pa_result.eq('grounded_into_double_play')),('error',x.pa_result.eq('field_error')),('run',x.runs.gt(0)),('change',x.pitcher_change),('tie',x.margin.lt(0)&(x.margin+x.runs).eq(0)),('goahead',x.margin.le(0)&(x.margin+x.runs).gt(0))]:
       last=pd.Series(np.where(ev,clock,np.nan),index=x.index).ffill().shift(); z['since_'+name]=np.r_[0,clock[:-1]]-last
    records.append(z)
 d=pd.concat([d,pd.concat(records).sort_index()],axis=1)
 d['dWE']=(d.home_WE_before-d.prev_home_WE_before)*d.home_sign;d['dRE_samehalf']=(d.RE-d.prev_RE).where(~d.half_change);d['dLI']=d.LI-d.prev_LI;d['dMargin']=(d.home_before-d.away_before-(d.prev_home_before-d.prev_away_before))*d.home_sign
 d['s_phase']=d.inning.clip(upper=10);d['s_close']=d.margin.abs().le(1).astype(int);d['s_RISP']=d.base.astype(str).str.zfill(3).str[-2:].ne('00').astype(int)
 d0=d[d.eligible].copy().reset_index(drop=True);d0,paths=vectors(d0)
 train=d0.dataset_split.eq('train').to_numpy()
 lag=[f'{k}L{i}' for i in range(5,0,-1) for k in ['W','R']]
 a=d0[lag].to_numpy()
 with threadpool_limits(limits=2):
    sc=StandardScaler().fit(a[train]);x=sc.transform(a);pca=PCA(n_components=10).fit(x[train]);p=pca.transform(x);lw=LedoitWolf().fit(x[train]);rng=np.random.default_rng(SEED);ti=np.flatnonzero(train);sample=rng.choice(ti, min(3500,len(ti)),replace=False)
    opts=[];mods={}
    for k in [3,4,5]:
       km=MiniBatchKMeans(n_clusters=k,random_state=SEED,n_init=5,batch_size=1024).fit(p[train,:4]);mods[k]=km
       opts.append(dict(k=k,silhouette=silhouette_score(p[sample,:4],km.predict(p[sample,:4]))))
    k=max(opts,key=lambda z:z['silhouette'])['k'];km=mods[k];ds=km.transform(p[:,:4]);d0['cluster']=km.predict(p[:,:4])
 for i in range(4):d0[f'PC{i+1}']=p[:,i]
 for i in range(k):d0[f'cluster_distance{i}']=ds[:,i];d0[f'cluster_{i}']=d0.cluster.eq(i).astype(int)
 d0['euclid']=np.linalg.norm(x,axis=1);d0['mahalanobis']=np.sqrt(np.maximum(lw.mahalanobis(x),0))
 # Cosine of first two and last two steps uses same W/R coordinate order.
 u=x[:,:4];z=x[:,6:];den=np.linalg.norm(u,axis=1)*np.linalg.norm(z,axis=1)
 d0['cosine_early_late']=np.divide(np.sum(u*z,axis=1),den,out=np.full(len(x),np.nan),where=den>0)
 d0['quadrant']=np.where(d0['W_rho0.7'].ge(0),'W+','W-')+np.where(d0['R_rho0.7'].ge(0),'R+','R-')
 save(opts,o,'cluster_selection.csv');save(pd.DataFrame(pca.components_,columns=lag).assign(PC=np.arange(1,11),explained=pca.explained_variance_ratio_,cumulative=np.cumsum(pca.explained_variance_ratio_)),o,'PCA_loadings.csv')
 save(d0.groupby(['dataset_split','cluster']).agg(n=('game_pk','size'),W=('W_end','mean'),R=('R_end','mean'),path=('path_length','mean'),score_mean=('J_Y_score_1','mean')).reset_index(),o,'cluster_summary.csv')
 joblib.dump(dict(scale=sc,pca=pca,cluster=km,covariance=lw,lag=lag),o/'geometry_models.joblib')
 spec=specs(d0)
 save([dict(model=k,columns='|'.join(v)) for k,v in spec.items()],o,'vector_specifications.csv')
 save([dict(feature=f,availability='PA開始前。現在状態または完了済み履歴。幾何変換は学習のみfit',role='S' if f in S else 'H' if f in H else 'BV') for f in sorted(set(S+H+sum(spec.values(),[])))],o,'feature_dictionary.csv')
 save(d0.groupby('dataset_split').agg(rows=('game_pk','size'),games=('game_pk','nunique'),score=('J_Y_score_1','count'),reach=('J_Y_reach_1','count')).reset_index(),o,'data_audit.csv')
 d0[KEY+['dataset_split','first_order','last_order','game_date','half_id','appearance_id','home_sign','cluster']+list(dict.fromkeys(sum(spec.values(),[])))].to_csv(o/'vector_features.csv.gz',index=False)
 joblib.dump(d0,o/'prepared_vectors.joblib',compress=1)

def specs(d):
 lag=[f'{k}L{i}' for i in range(1,6) for k in ['W','R']]
 v=['W_rho0.7','R_rho0.7'];geom=['path_length','path_eff','turn_mean','turn_reverse','crossing','W_peak','R_peak','W_trough','R_trough','path_acceleration']
 return {'BM00':[],'BM01':H,'BM02':['N06'],'BM03':['W_rho0.7'],'BM04':['R_rho0.7'],'BM05':v,'BM06':['W_plusdec','W_minusdec','R_plusdec','R_minusdec'],'BM07':['OW_all','OR_all','DW_all','DR_all'],'BM08':v+['W_sd','R_sd','W_max','R_max','W_min','R_min','hist_WE','hist_RE','hist_LI'],'BM09':lag,'BM10':v+geom,'BM11':[k for k in d if k.startswith(('cluster_','cluster_distance'))]+['euclid','mahalanobis','cosine_early_late'],'BM12':['PC1','PC2','PC3','PC4'],'BM13':H+v,'BM14':['N06']+v,'BM15':H+['N06']+v,'BM16':['WE_U','RE_sq','LI_sqrt','U_RE','s_close','s_RISP'],
 'BV02_fixed':['W_fixed5','R_fixed5'],'BV02_diff':['W_rho0.5','R_rho0.9'],'BV04_own':['OW_own','OR_own','DW_own','DR_own'],'BV06_multiscale':['W_fixed1','R_fixed1','W_fixed3','R_fixed3','W_fixed5','R_fixed5','W_fixed10','R_fixed10','previous_half','W_rho1','R_rho1'],'BV08_state':['dWE','dRE_samehalf','dLI','dMargin'],'BV09_LI':['W_rho0.7','RLI_sqrt'],'BV09_both':['WLI_sqrt','RLI_sqrt'],'BV09_log':['WLI_log','RLI_log'],'BV09_clip':['WLI_clip','RLI_clip'],'BV10_events':[k for k in d if k.startswith('since_')],'BV11_residual':['residual_history'],'orderless': ['W_fixed5','R_fixed5','W_max','R_max','W_min','R_min','W_sd','R_sd']}

def representative_models(d, output):
    """Persist models with the same transforms, precision, and parameters as evaluate."""
    u = d[d.J_Y_score_1.notna()]
    train = u[u.dataset_split.eq("train")]
    validation = u[u.dataset_split.eq("validation")]
    spec = specs(d)
    state_preprocessor = old.model(S, "linear", "binary").named_steps["pre"]
    state_train = np.asarray(state_preprocessor.fit_transform(old.matrices(train, S)), np.float32)
    state_validation = np.asarray(state_preprocessor.transform(old.matrices(validation, S)), np.float32)
    recorded = pd.read_csv(output / "paired_predictions.csv.gz")
    recorded = recorded.query("domain == 'score' and family == 'linear'").set_index(KEY)
    stored = {}
    for name in ["BM00", "BM05", "BM13"]:
        extra = spec[name]
        x, z = state_train, state_validation
        prep = None
        if extra:
            prep = Pipeline([
                ("impute", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
                ("scale", StandardScaler()),
            ])
            a = train[extra].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            b = validation[extra].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            x = np.column_stack((x, prep.fit_transform(a.to_numpy()))).astype(np.float32)
            z = np.column_stack((z, prep.transform(b.to_numpy()))).astype(np.float32)
        with threadpool_limits(limits=3):
            estimator = LogisticRegression(C=1, max_iter=250, random_state=SEED).fit(
                x, train.J_Y_score_1.to_numpy(dtype=float)
            )
            measured = estimator.predict_proba(z)[:, 1]
        expected = recorded.loc[pd.MultiIndex.from_frame(validation[KEY]), name].to_numpy()
        np.testing.assert_allclose(measured, expected, rtol=1e-9, atol=1e-11)
        stored[name] = dict(state_columns=S, extra_columns=extra, state_preprocessor=state_preprocessor,
                            extra_preprocessor=prep, estimator=estimator, max_prediction_error=float(np.abs(measured-expected).max()))
    joblib.dump(stored, output / "representative_models.joblib", compress=1)


def evaluate(d,o):
 ss=specs(d);rows=[];perf=[];points=[]
 primary=[('BM00',x) for x in ['BM05','BM06','BM07','BM08','BM09','BM10','BM11','BM12']]+[('BM01','BM05'),('BM02','BM05'),('BM01','BM13'),('BM02','BM14'),('BM09','BM10'),('BM09','BM11'),('BM16','BM05')]
 for domain,target,kind in m.TARGETS[:11]:
    u=d[d[target].notna()];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];ab=m.design(tr,va)
    for family in (['linear','hist'] if domain in m.MAIN else ['linear']):
       ids=list(ss) if family=='linear' and domain in ['score','reach','strikeout'] else [x for x in ss if x.startswith('BM')]
       if 'BV11_residual' in ids:ids.remove('BV11_residual')
       pp={x:m.predict(tr,va,ss[x],target,kind,family,ab) for x in ids}
       pairs=list(dict.fromkeys(primary+[('BM00',x) for x in pp if x!='BM00']+[('BM05',x) for x in ['BM06','BM07','BM08','BM10','BM12','BV09_LI','BV09_both','BV09_log','BV09_clip']]+[('orderless','BM09'),('BM02','BM15'),('BM01','BM15')]))
       for a,b in pairs:
          if a not in pp or b not in pp:continue
          group='primary' if domain in m.MAIN and (a,b) in primary else 'supplement'
          rows.append(dict(domain=domain,target=target,family=family,baseline=a,model=b,test_family=group,train=len(tr),validation=len(va),**m.boot(va[target],pp[a],pp[b],va.game_pk,kind)))
       for x,pred in pp.items():perf.append(dict(domain=domain,family=family,model=x,**old.summary_pred(va[target].to_numpy(float),pred,kind)))
       z=va[KEY+['inning','margin','LI','s_RISP','quadrant','cluster','half_change','pitcher_change']].copy();z['Y']=va[target];z['domain']=domain;z['family']=family
       for x in ['BM00','BM01','BM02','BM05','BM09','BM10','BM11','BM13','BM14','BM15']:z[x]=pp[x]
       z['M_V']=z.BM05-z.BM00;z['M_V_given_H']=z.BM13-z.BM01;z['M_V_given_F']=z.BM14-z.BM02;points.append(z)
    if domain=='score':
       u=u[u.residual_history.notna()];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];ab=m.design(tr,va);p=m.predict(tr,va,[],target,kind,ab=ab);q=m.predict(tr,va,['residual_history'],target,kind,ab=ab)
       rows.append(dict(domain=domain,target=target,family='linear',baseline='BM00',model='BV11_residual',test_family='availability',train=len(tr),validation=len(va),**m.boot(va[target],p,q,va.game_pk,kind)))
    print('domain',domain,flush=True)
 r=pd.DataFrame(rows);r['q_value']=r.groupby('test_family').p_value.transform(old.bh);r['decision']=np.where(r.q_value.lt(.05)&r.ci_high.lt(0),'improved',np.where(r.q_value.lt(.05)&r.ci_low.gt(0),'worse','unconfirmed'))
 save(r,o,'prediction_comparisons.csv');save(perf,o,'performance.csv');pd.concat(points).to_csv(o/'paired_predictions.csv.gz',index=False);representative_models(d,o)

def main():
 a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);a.add_argument('--stage',choices=['prepare','evaluate','models'],required=True);x=a.parse_args()
 if x.stage=='prepare':v,c=register(x.output);prepare(v,c,x.output)
 else:
    contract=json.loads((x.output/'analysis_contract.json').read_text())
    if subprocess.check_output(['git','branch','--show-current'],text=True).strip()!=contract['branch']:
       raise RuntimeError('Use the analysis branch recorded in the contract')
    d=joblib.load(x.output/'prepared_vectors.joblib')
    assert set(d.game_pk)<=set(pd.read_csv(x.output/'allowed_games.csv').game_pk)
    if x.stage=='evaluate':evaluate(d,x.output)
    else:representative_models(d,x.output)
if __name__=='__main__':main()
