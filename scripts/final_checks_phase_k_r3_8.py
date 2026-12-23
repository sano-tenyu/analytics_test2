"""Exact updated-vs-fixed targets, 20-PA time comparability and decision availability."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
import run_phase_k_r3_8 as m

def main(o):
 d=joblib.load(o/'prepared_full.joblib').sort_values(['game_pk','first_order']).reset_index(drop=True)
 d['row_index']=d.index;done=d[d.completed].copy()
 f=pd.read_csv(o/'fixed_origin_predictions.csv.gz',usecols=m.KEY+['domain','h','Y','p_SF'])
 rows=[]
 for domain in ['score','reach','strikeout']:
    one=f[f.domain.eq(domain)&f.h.eq(1)][m.KEY+['Y','p_SF']].rename(columns={'Y':'updated_Y','p_SF':'updated_p'})
    for h in [3,5]:
        ptr=done.groupby(['game_pk','home_sign']).row_index.shift(1-h)
        idx=done[m.KEY].copy();idx['future_row']=ptr.to_numpy();idx=idx[idx.future_row.notna()]
        target=d.loc[idx.future_row.astype(int),['at_bat_number']].to_numpy().ravel();idx['future_atbat']=target
        a=f[f.domain.eq(domain)&f.h.eq(h)].merge(idx[m.KEY+['future_atbat']],on=m.KEY,validate='one_to_one')
        a=a.merge(one.rename(columns={'at_bat_number':'future_atbat'}),on=['game_pk','future_atbat'],validate='one_to_one')
        assert np.allclose(a.Y,a.updated_Y),'target misalignment'
        rows.append(dict(domain=domain,h=h,n=len(a),**m.boot(a.Y,a.p_SF,a.updated_p,a.game_pk,'binary')))
 m.save(rows,o,'fixed_vs_updated_new.csv')
 # Same 20 complete PA information, actual elapsed seconds versus count weighting.
 u=d[d.eligible&d.fixed_20.notna()&d['time_5'].notna()&d.J_Y_score_1.notna()].copy()
 colsW=[f'WL{k}' for k in range(1,21)];colsR=[f'RL{k}' for k in range(1,21)]
 u=u[u[colsW+colsR].notna().all(axis=1)]
 u['exp20']=.5*((u[colsW].to_numpy()+u[colsR].to_numpy())@(.7**np.arange(20)));tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];ab=m.design(tr,va)
 p=m.predict(tr,va,['exp20'],'J_Y_score_1','binary',ab=ab);q=m.predict(tr,va,['time_5'],'J_Y_score_1','binary',ab=ab)
 rows=[dict(comparison='elapsed five-minute vs count exponential, same 20 PA',train=len(tr),validation=len(va),**m.boot(va.J_Y_score_1,p,q,va.game_pk,'binary'))]
 a=d[d.eligible&d.cumulative_full.notna()&d.J_Y_score_1.notna()];tr=a[a.dataset_split.eq('train')];va=a[a.dataset_split.eq('validation')];ab=m.design(tr,va)
 p=m.predict(tr,va,[],'J_Y_score_1','binary',ab=ab);q=m.predict(tr,va,['cumulative_full'],'J_Y_score_1','binary',ab=ab)
 rows.append(dict(comparison='full game cumulative known prefix vs S',train=len(tr),validation=len(va),**m.boot(va.J_Y_score_1,p,q,va.game_pk,'binary')))
 m.save(rows,o,'same_window_and_prefix.csv')
 e=pd.read_csv(m.R/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',usecols=['game_pk','event_type','play_result'])
 v=pd.read_csv(o/'allowed_games.csv');assert set(e.game_pk)==set(v.game_pk)
 c=__import__('json').loads((o/'analysis_contract.json').read_text());e=e.merge(v,on='game_pk');e=e[e.game_date.gt(c['reference_through'])]
 m.save(e.groupby(['dataset_split','event_type']).size().reset_index(name='n'),o,'decision_event_counts.csv')
 print('fixed/updated and decision availability complete',flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
