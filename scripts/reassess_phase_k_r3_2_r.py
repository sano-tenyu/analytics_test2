"""Fixed archived R2 representative specs; refit only changed input/cohort pairs."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache,save_cache
from phase_k.data import attach_targets,restore_now_metadata
from phase_k_r2.core import cols,pipeline,outcome,predict,pair_frame,OffsetCorrection
from phase_k.evaluation import scores,paired,multiplicity
from threadpoolctl import threadpool_limits
from sklearn.base import clone
ROOT=Path('output/phase_k_r3_2_r_reconstruction_20261219')
OUT=ROOT/'12_model_reassessment/v3'
OLD=Path('output/phase_k_r2_estimation_review_20261218')
K=Path('output/phase_k_m_indicator_validation_20261216')
J=Path('output/phase_j_temporal_intervention_behavior_20261216')
SHY=ROOT/'07_shy_reconstruction/v3'
KEY=['game_pk','at_bat_number','pitch_number']

def unchanged(a,b,columns):
    if len(a)!=len(b):return False
    for c in columns:
        x,y=a[c].reset_index(drop=True),b[c].reset_index(drop=True)
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            if not np.allclose(x,y,equal_nan=True,atol=1e-10,rtol=0):return False
        elif not (x.eq(y)|(x.isna()&y.isna())).all():return False
    return True

def fit(tr,va,spec,hist,family,variant,tag):
    path=OUT/'models'/f'{tag}.joblib'
    if path.exists():return predict(load_cache(path),va,spec,hist)
    model=pipeline(spec,hist,family,variant)
    features=cols(spec,hist)
    with threadpool_limits(limits=4):
        if spec['kind']=='ratio':
            x=pd.concat([tr[features],tr[features]],ignore_index=True)
            weight=np.r_[tr.y_true*tr.den,(1-tr.y_true)*tr.den]
            model.fit(x,np.repeat([1,0],len(tr)),estimator__sample_weight=weight)
        else:model.fit(tr[features],tr.y_true,estimator__sample_weight=tr.den)
    save_cache(model,path)
    return predict(model,va,spec,hist)

def main():
    for folder in ['models','predictions','fold_predictions']: (OUT/folder).mkdir(exist_ok=True)
    specs=pd.read_csv(OLD/'representative_specifications.csv').to_dict('records')
    selection=json.loads((OLD/'frozen_hyperparameters.json').read_text())['selection']
    plan={'specs':[s['id'] for s in specs],'method':['A_linear','A_hist','B_linear','C_linear','C_hist','D_equal'],'fixed_selection':selection,'seed':20261204,'training_only_fit':True,'refit_if':'feature or cohort changes, same frozen estimator; no retuning','comparison':'archived R2 vs new on same Y and keys, corresponding S/H pairs; 300 paired game bootstrap'}
    planpath=OUT/'frozen_reassessment_plan.json'
    if not planpath.exists():planpath.write_text(json.dumps(plan,indent=2))
    else:assert json.loads(planpath.read_text())==plan
    ot,ov=load_cache(J/'J1/prepared_final.joblib')
    t0,r0,n0=restore_now_metadata(load_cache(K/'train_decorated.joblib'))
    v0,rv0,nv0=restore_now_metadata(load_cache(K/'validation_decorated.joblib'))
    ot=attach_targets(ot,t0);ov=attach_targets(ov,v0)
    t,r,n=load_cache(SHY/'train_reconstructed.joblib');v,rv,nv=load_cache(SHY/'validation_reconstructed.joblib')
    assert not set(t.game_pk)&set(v.game_pk) and t.game_pk.nunique()==1705 and v.game_pk.nunique()==364
    venue=t.groupby('game_pk').venue_id.first().to_dict()
    results=[];impact=[];scores_rows=[]
    for spec in specs:
        id=spec['id']; scope=spec['scope']=='NOW'
        oldtr,oldva=outcome(n0 if scope else ot,spec),outcome(nv0 if scope else ov,spec)
        tr,va=outcome(n if scope else t,spec),outcome(nv if scope else v,spec)
        feature_cols=list(dict.fromkeys(KEY+['y_true','den','target_at_bat_number']+cols(spec,spec['history'])))
        same=unchanged(oldtr,tr,feature_cols) and unchanged(oldva,va,feature_cols)
        changed=[c for c in feature_cols if not unchanged(oldtr,tr,[c]) or not unchanged(oldva,va,[c])]
        impact.append({'specification':id,'changed_columns':','.join(changed),'status':'reused_identical_inputs' if same else 'refit','n_old_train':len(oldtr),'n_new_train':len(tr),'n_old_val':len(oldva),'n_new_val':len(va)})
        pairs={}
        if not same:
            for family in ['linear','hist']:
                for method in ['A','C']:
                    preds=[]
                    for side,hist in [('s','none'),('h',spec['history'])]:
                        variant='base' if method=='A' else selection[id][family][side]
                        preds.append(fit(tr,va,spec,hist,family,variant,f'{id}__full__{family}__{variant}__{side}'))
                    pairs[method+'_'+family]=pair_frame(va,*preds)
            q=pairs['A_linear'].copy()
            q[['p_s','p_h']]=(q[['p_s','p_h']]+pairs['A_hist'][['p_s','p_h']])/2
            q['M']=q.p_h-q.p_s;pairs['D_equal']=q
            # Forward-fold baseline for shared offset residual method. Keep old fold metric references.
            corr_frames=[];oof=[]
            for f in [1,2,3]:
                ft,fv=load_cache(J/f'J1/prepared_fold{f}.joblib')
                if scope:
                    ft=n[n.game_pk.isin(ft.game_pk)];fv=n[n.game_pk.isin(fv.game_pk)]
                else:
                    ft=attach_targets(ft,t0);fv=attach_targets(fv,t0)
                    ft['venue_id']=ft.game_pk.map(venue);fv['venue_id']=fv.game_pk.map(venue)
                ft=outcome(ft,spec);fv=outcome(fv,spec)
                assert ft.game_date.max()<fv.game_date.min()
                base=fit(ft,fv,spec,'none','linear','base',f'{id}__fold{f}__linear__base__s')
                corr_frames.append(fv);oof.append(base)
                q=fv[KEY+['game_date','y_true','den']].copy();q['p_s_oof']=base
                q.to_csv(OUT/'fold_predictions'/f'{id}_fold{f}.csv.gz',index=False)
            corr=pd.concat(corr_frames,ignore_index=True);base_oof=np.concatenate(oof);base_eval=pairs['A_linear'].p_s.to_numpy()
            preds=[]
            for side,hist in [('s','none'),('h',spec['history'])]:
                path=OUT/'models'/f'{id}__B_full__{side}.joblib'
                if path.exists():model=load_cache(path)
                else:
                    model=OffsetCorrection(clone(pipeline(spec,hist,'linear')['preprocessing']),spec['kind'])
                    with threadpool_limits(limits=4):model.fit(corr[cols(spec,hist)],corr.y_true,corr.den,base_oof)
                    save_cache(model,path)
                with threadpool_limits(limits=4):preds.append(model.predict(va[cols(spec,hist)],base_eval))
            pairs['B_linear']=pair_frame(va,*preds)
        for method in plan['method']:
            oldpath=OLD/'predictions/validation'/f'{id}__{method}.csv'
            oldpair=pd.read_csv(oldpath,float_precision='round_trip')
            assert set(oldpair.game_pk)<=set(v.game_pk)
            newpair=oldpair if same else pairs[method]
            if not same:newpair.to_csv(OUT/'predictions'/f'{id}__{method}.csv.gz',index=False)
            common=oldpair.merge(newpair,on=KEY,suffixes=('_old','_new'),validate='one_to_one')
            good=np.isclose(common.y_true_old,common.y_true_new,atol=1e-12)&np.isclose(common.den_old,common.den_new,atol=1e-12)&common.target_at_bat_number_old.eq(common.target_at_bat_number_new)
            cp=common.loc[good];metric=spec['primary_metric']
            for stage,data in [('before',oldpair),('after',newpair)]:
                evalrow=paired(data,metric)
                results.append(dict(specification=id,method=method,stage=stage,domain=spec['domain'],comparison_family=f"{method}_{spec['domain']}_{spec['role']}",n=len(data),common_n=len(cp),mean_M=data.M.mean(),median_M=data.M.median(),std_M=data.M.std(),mean_abs_M=data.M.abs().mean(),**evalrow))
                for side in ['s','h']:
                    scores_rows.append(dict(specification=id,method=method,stage=stage,side=side,**scores(data.y_true,data['p_'+side],data.den,spec['kind'])))
            if len(cp):
                for stage,suffix in [('common_before','old'),('common_after','new')]:
                    data=cp[KEY].copy()
                    for c in ['y_true','den','p_s','p_h','M']:data[c]=cp[f'{c}_{suffix}']
                    results.append(dict(specification=id,method=method,stage=stage,domain=spec['domain'],comparison_family=f"{method}_{spec['domain']}_{spec['role']}",n=len(data),common_n=len(cp),mean_M=data.M.mean(),median_M=data.M.median(),std_M=data.M.std(),mean_abs_M=data.M.abs().mean(),**paired(data,metric)))
        pd.DataFrame(impact).to_csv(OUT/'model_impact.csv',index=False)
        metrics=pd.DataFrame(results)
        metrics['comparison_family']=metrics.stage+'_'+metrics.comparison_family
        multiplicity(metrics).to_csv(OUT/'paired_reassessment.csv',index=False)
        pd.DataFrame(scores_rows).to_csv(OUT/'model_scores.csv',index=False)
        print('REASSESS',id,'reuse' if same else changed,flush=True)
if __name__=='__main__':main()
