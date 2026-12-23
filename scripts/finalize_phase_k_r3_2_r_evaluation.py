"""Reuse original K/R2 comparison families and seeds over complete registered families."""
from pathlib import Path
import sys,json
import numpy as np,pandas as pd
sys.path.insert(0,str(Path('src').resolve()))
from phase_k.evaluation import paired,multiplicity,scores,calibration
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');OUT=R/'12_model_reassessment/v3';D=OUT/'affected_existing_series'
K=Path('output/phase_k_m_indicator_validation_20261216');OLD=Path('output/phase_k_r2_estimation_review_20261218')
KEY=['game_pk','at_bat_number','pitch_number']
def read(path):
    q=pd.read_csv(path,float_precision='round_trip')
    if 'pitch_number' not in q:q['pitch_number']=0
    return q
def main():
    r2=pd.read_csv(OLD/'representative_specifications.csv')
    seed=json.loads((OLD/'analysis_contract.json').read_text())['seed']
    rows=[];stability=[];score_rows=[]
    for s in r2.itertuples():
        for method in ['A_linear','A_hist','B_linear','C_linear','C_hist','D_equal']:
            path=OLD/'predictions/validation'/f'{s.id}__{method}.csv'
            a=read(path);newp=OUT/'predictions'/f'{s.id}__{method}.csv.gz';b=read(newp) if newp.exists() else a
            p=a.merge(b,on=KEY,suffixes=('_before','_after'),validate='one_to_one')
            good=np.isclose(p.y_true_before,p.y_true_after)&np.isclose(p.den_before,p.den_after)&p.target_at_bat_number_before.eq(p.target_at_bat_number_after)
            same=p.loc[good]
            stability.append(dict(specification=s.id,method=method,n=len(same),mean_abs_M_change=(same.M_after-same.M_before).abs().mean(),sign_agreement=np.mean(np.sign(same.M_before)==np.sign(same.M_after)),spearman=same.M_before.corr(same.M_after,method='spearman')))
            for stage,q in [('before',a),('after',b)]:
                family=('primary' if s.role.startswith('primary') else 'sensitivity')+'/'+s.domain
                rows.append(dict(specification=s.id,method=method,stage=stage,domain=s.domain,primary=s.role.startswith('primary'),comparison_family=stage+'/'+family,n=len(q),**paired(q,s.primary_metric,seed=seed)))
                for side in ['s','h']:
                    score_rows.append(dict(specification=s.id,method=method,stage=stage,side=side,**scores(q.y_true,q['p_'+side],q.den,s.kind)))
            for stage in ['before','after']:
                q=same[KEY].copy()
                for c in ['y_true','den','p_s','p_h']:q[c]=same[f'{c}_{stage}']
                rows.append(dict(specification=s.id,method=method,stage='common_'+stage,domain=s.domain,primary=s.role.startswith('primary'),comparison_family='common_'+stage+'/'+family,n=len(q),**paired(q,s.primary_metric,seed=seed)))
    multiplicity(pd.DataFrame(rows)).to_csv(OUT/'R2_original_families_reassessment.csv',index=False)
    pd.DataFrame(stability).to_csv(OUT/'R2_M_revision_stability.csv',index=False)
    pd.DataFrame(score_rows).to_csv(OUT/'R2_full_metrics_reassessment.csv',index=False)
    reg=pd.read_csv(K/'K_series_registry.csv').set_index('series_id')
    oldperf=pd.read_csv(K/'K_performance.csv')
    revised=oldperf.copy();revised['source']='archived_unaffected'
    stability=[];new_scores=[]
    for sid,s in reg.iterrows():
        newp=D/f'{sid}.csv.gz'
        if not newp.exists():continue
        a=read(s.path);b=read(newp)
        cp=a.merge(b,on=KEY,suffixes=('_before','_after'),validate='one_to_one')
        assert np.allclose(cp.y_true_before,cp.y_true_after) and np.allclose(cp.den_before,cp.den_after)
        stability.append(dict(series_id=sid,n=len(cp),mean_abs_M_change=(cp.M_after-cp.M_before).abs().mean(),sign_agreement=np.mean(np.sign(cp.M_before)==np.sign(cp.M_after)),spearman=cp.M_before.corr(cp.M_after,method='spearman')))
        for ix,row in revised.loc[revised.series_id.eq(sid)].iterrows():
            result=paired(b,row.metric,seed=20261204)
            for col,value in result.items():revised.loc[ix,col]=value
            revised.loc[ix,'source']='corrected_inputs_refit'
        for side in ['s','h']:
            new_scores.append(dict(series_id=sid,side=side,**scores(b.y_true,b['p_'+side],b.den,s.kind)))
    result=multiplicity(revised)
    result.to_csv(OUT/'K391_original_families_reassessment.csv',index=False)
    pd.DataFrame(stability).to_csv(OUT/'K_M_revision_stability.csv',index=False)
    pd.DataFrame(new_scores).to_csv(OUT/'K_model_scores_reassessed.csv',index=False)
    (OUT/'evaluation_contract.json').write_text(json.dumps({'K_seed':20261204,'R2_seed':seed,'families':'complete original K families and R2 stage x primary/sensitivity x domain','corrected_revision':'earlier preliminary output used narrower groups and different seed, use this table for final results'},indent=2))
    print(result.groupby(['primary','conclusion']).size().to_string())
if __name__=='__main__':main()
