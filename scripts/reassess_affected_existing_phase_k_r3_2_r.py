"""Reassess archived K series with S2/S3/NOW inputs using frozen model family."""
import json,sys
from pathlib import Path
import pandas as pd,numpy as np
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache,save_cache
from phase_k.data import attach_targets,restore_now_metadata
from phase_k_r2.core import cols,outcome,pair_frame
from phase_k.evaluation import scores,paired,multiplicity
from history_models.modeling import pipeline as h_pipeline
from history_models.design import HSETS, Y_SPECS
from baseline_models.design import SETS
from threadpoolctl import threadpool_limits
import reassess_phase_k_r3_2_r as base
ROOT=base.ROOT;OUT=base.OUT;D=OUT/'affected_existing_series';D.mkdir(exist_ok=True)
def main():
    registry=pd.read_csv(base.K/'K_series_registry.csv')
    affected=registry.loc[registry.s.isin(['S2','S3','NOW'])|registry.scope.eq('NOW')].copy()
    plan=D/'plan.csv'
    if not plan.exists():affected.to_csv(plan,index=False)
    ot,ov=load_cache(base.J/'J1/prepared_final.joblib')
    t0,_,n0=restore_now_metadata(load_cache(base.K/'train_decorated.joblib'))
    v0,_,nv0=restore_now_metadata(load_cache(base.K/'validation_decorated.joblib'))
    ot=attach_targets(ot,t0);ov=attach_targets(ov,v0)
    t,_,n=load_cache(base.SHY/'train_reconstructed.joblib');v,_,nv=load_cache(base.SHY/'validation_reconstructed.joblib')
    r2=pd.read_csv(base.OLD/'representative_specifications.csv')
    r2map={r.series_id:r.id for r in r2.itertuples()}
    results=[]
    for s in affected.to_dict('records'):
        sid=s['series_id'];family=s['model_family'];path=D/f'{sid}.csv.gz'
        oldpath=Path(s['path'])
        import hashlib
        with oldpath.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==s['pair_sha256']
        oldpair=pd.read_csv(oldpath,float_precision='round_trip')
        if 'pitch_number' not in oldpair:oldpair['pitch_number']=0
        assert set(oldpair.game_pk)<=set(v.game_pk)
        same=False
        if path.exists():newpair=pd.read_csv(path,float_precision='round_trip');status='refit_cached'
        elif s['scope']=='I_existing':
            # Exact I saved training and evaluation keys; keep the previously frozen common cohort.
            keys=pd.read_csv(Path('output/phase_i_existing_model_comparison_20261211')/f"i_aux_training_keys_{s['y']}_{s['s']}.csv")
            train=keys[['game_pk','at_bat_number']].merge(t,on=['game_pk','at_bat_number'],validate='one_to_one')
            valid=oldpair[['game_pk','at_bat_number']].merge(v,on=['game_pk','at_bat_number'],validate='one_to_one')
            col=Y_SPECS[s['y']]['column']
            assert np.allclose(valid[col],oldpair.y_true)
            spec={'s':s['s'],'h':'H0','family':family,'param':7}
            predictions=[]
            for side,hist in [('s','H0'),('h',s['history'])]:
                pp=D/f'{sid}__{side}.joblib'
                fcols=SETS[s['s']]+HSETS[hist]
                if pp.exists():model=load_cache(pp)
                else:
                    model=h_pipeline({**spec,'h':hist},s['kind'])
                    with threadpool_limits(limits=4):model.fit(train[fcols],train[col])
                    save_cache(model,pp)
                with threadpool_limits(limits=4):predictions.append(model.predict_proba(valid[fcols])[:,1])
            newpair=oldpair.copy();newpair['p_s'],newpair['p_h']=predictions;newpair['M']=newpair.p_h-newpair.p_s;status='refit_exact_I_saved_keys'
        else:
            now=s['scope']=='NOW'
            oldtr,oldva=outcome(n0 if now else ot,s),outcome(nv0 if now else ov,s)
            tr,va=outcome(n if now else t,s),outcome(nv if now else v,s)
            feature_cols=list(dict.fromkeys(base.KEY+['y_true','den','target_at_bat_number']+cols(s,s['history'])))
            same=base.unchanged(oldtr,tr,feature_cols) and base.unchanged(oldva,va,feature_cols)
            if same:newpair=oldpair;status='reuse_identical_inputs'
            elif sid in r2map:
                pp=OUT/'predictions'/f'{r2map[sid]}__A_{family}.csv.gz'
                if pp.exists():newpair=pd.read_csv(pp,float_precision='round_trip');status='reuse_new_R2_refit'
                else:raise ValueError('R2 affected prediction absent')
            else:
                # Shared baseline for duplicate history comparisons is only reused with same spec and exact cohort.
                preds=[]
                for side,hist in [('s','none'),('h',s['history'])]:
                    tag=f"archived__{s['scope']}_{s['y']}_h{s['h']}_{s['s']}_{family}_{hist}"
                    preds.append(base.fit(tr,va,s,hist,family,'base',tag))
                newpair=pair_frame(va,*preds);status='refit'
        if not same and not path.exists():newpair.to_csv(path,index=False)
        for stage,q in [('before',oldpair),('after',newpair)]:
            metrics=paired(q,s['primary_metric'])
            results.append(dict(series_id=sid,stage=stage,status=status,domain=s['domain'],comparison_family=f"{stage}_{s['scope']}_{s['domain']}",n=len(q),mean_M=q.M.mean(),mean_abs_M=q.M.abs().mean(),**metrics))
        multiplicity(pd.DataFrame(results)).to_csv(D/'paired_results.csv',index=False)
        print('EXISTING',sid,status,flush=True)
if __name__=='__main__':main()
