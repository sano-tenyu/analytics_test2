"""Independent source, temporal, paired-model and math audits."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
import run_phase_k_r3_8 as m
import run_phase_k_r3_7 as t
import run_phase_k_r3_3 as old

def main(o):
    c=json.loads((o/'analysis_contract.json').read_text());d=joblib.load(o/'prepared_full.joblib');v=pd.read_csv(o/'allowed_games.csv');sp=pd.read_csv(m.BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split']);a=[]
    def ck(name,ok,detail=''):a.append(dict(check=name,passed=bool(ok),details=detail))
    ck('fixed exact splits',len(v.merge(sp,on=['game_pk','dataset_split']))==2069 and v.game_pk.is_unique)
    ck('protected final IDs absent',not set(d.game_pk)&set(sp[sp.dataset_split.eq('test')].game_pk))
    ck('post-reference only',d.game_date.gt(c['reference_through']).all())
    ck('unique event bundle keys',not d.duplicated(m.KEY).any())
    ck('strict ordinal nonoverlap',d.groupby('game_pk').first_order.shift(-1).sub(d.last_order).dropna().gt(0).all())
    ck('known complete five history',d.loc[d.eligible,'fixed_5'].notna().all() and d.loc[d.eligible,'segment_pa'].ge(5).all())
    ck('fixed5 masks',d.W_fixed5.notna().eq(d.fixed_5.notna()).all())
    ck('paired linear equivalence',np.allclose(d.N06,d['rho_0.7'],equal_nan=True,atol=1e-10))
    ck('fixed five equivalence',np.allclose(d.N05,d.fixed_5,equal_nan=True,atol=1e-10))
    ck('W and R lag sums',np.allclose(d.W_fixed5.dropna(),d.loc[d.W_fixed5.notna(),[f'WL{k}' for k in range(1,6)]].sum(axis=1,min_count=5)))
    for name in ['swing','chase','zone_swing','whiff','FF_share']:
        col='FF_share' if name=='FF_share' else name+'_rate';den=d[f'K_{name}_1_den'];ck('denominator '+name,d.loc[den.fillna(0).le(0),col].isna().all() and d[col].dropna().between(0,1).all())
    ck('strike denominator',d.loc[d.strike_den.fillna(0).le(0),'strike_rate'].isna().all())
    scales=pd.read_csv(o/'fold_scales.csv');ck('fold time',scales.fit_through.lt(scales.validation_from).all())
    cv=pd.read_csv(o/'parameter_cv.csv');ck('fold identifiers',set(cv.fold)=={3,4})
    # Independent explicit geometric weighting with observed piece of exact PA clock.
    maxerr=0.;n=0
    for game,x in d.groupby('game_pk'):
        ws=[];rs=[];steps=[]
        for z in x.itertuples():
            if ws:
                age=np.asarray([sum(steps[j+1:]) for j in range(len(ws))]);expected=np.dot((np.asarray(ws)+np.asarray(rs))/2,.7**age)*z.home_sign
                maxerr=max(maxerr,abs(expected-z.N06));n+=1
            if np.isfinite(z.W) and np.isfinite(z.R):ws.append(z.W*z.home_sign);rs.append(z.R*z.home_sign);steps.append(int(z.completed))
            else:ws=[];rs=[];steps=[]
        if n>5000:break
    ck('independent formula',maxerr<1e-10,f'{n} origins max error {maxerr}')
    for path,h in c['protected'].items():ck('prior artifact '+Path(path).name,old.sha(Path(path))==h)
    for path,h in c['upstream'].items():ck('sealed upstream '+Path(path).name,old.sha(Path(path))==h)
    r=pd.read_csv(o/'prediction_comparisons.csv');ck('loss arithmetic',np.allclose(r.difference,r.h_loss-r.s_loss));ck('BH bounds',r.q_value.between(0,1).all());ck('1000 draws',r.bootstrap.eq(1000).all())
    f=pd.read_csv(o/'fixed_origin_predictions.csv.gz',usecols=['game_pk','at_bat_number','domain','h','p_S','p_SH','p_SF','p_SHF','M_old','M_new','M_incremental'])
    ck('fixed origin unique',not f.duplicated(m.KEY+['domain','h']).any());ck('M old',np.allclose(f.M_old,f.p_SH-f.p_S));ck('M new',np.allclose(f.M_new,f.p_SF-f.p_S));ck('M incremental',np.allclose(f.M_incremental,f.p_SHF-f.p_SH));ck('fixed prediction split',set(f.game_pk)<=set(v.loc[v.dataset_split.eq('validation'),'game_pk']))
    m.save(a,o,'independent_audit.csv');print('audit',sum(x['passed'] for x in a),'/',len(a),flush=True);assert all(x['passed'] for x in a)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
