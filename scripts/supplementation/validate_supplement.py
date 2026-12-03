"""Independently reload E2 exports and verify keys, formulas, sources, chronology."""
from pathlib import Path
import argparse,json
import pandas as pd
import numpy as np
ap=argparse.ArgumentParser();ap.add_argument('--data-root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
O=a.output;B=a.data_root/'research_pa_2026_build';K=['game_pk','at_bat_number'];rows=[]
def load(name,**kw):return pd.read_csv(O/(name+'.csv'),low_memory=False,**kw)
def check(name,actual,expected=True):rows.append(dict(check=name,actual=str(actual),expected=str(expected),passed=bool(actual==expected)))
p=pd.read_csv(B/'sequence_build_20261127/research_pa_2026_sequence.csv',low_memory=False).sort_values(K).reset_index(drop=True)
for name in ['pa_end_state_supplemented_2026','re24_pa_rebuilt_2026','we_wpa_supplemented_2026','history_metrics_rebuilt_2026','analysis_eligibility_2026','research_pa_2026_final_candidate']:
    f=load(name);check(name+'_all_PA',len(f),184288);check(name+'_key_duplicates',int(f.duplicated(K).sum()),0);check(name+'_PA_order',f[K].equals(p[K]))
check('all_games',p.game_pk.nunique(),2429);check('completed_PA',p.is_completed.sum(),183849)
q=load('pa_end_state_supplemented_2026',dtype={'runner_state_after':str});m=q.pa_end_state_confirmed.eq(True)
check('official_out_range',q.loc[m,'outs_after'].between(0,3).all())
check('official_runner_values',q.loc[m,'runner_state_after'].str.fullmatch('[01]{3}').all())
check('three_out_canonical_empty',q.loc[m&q.outs_after.eq(3),'runner_state_after'].eq('000').all())
r=load('re24_pa_rebuilt_2026');check('RE24_identity',((r.re24-r.runs_in_pa-r.re_after+r.re_before).abs().dropna()<1e-8).all())
check('new_RE24_no_zero_fill',r.loc[r.re_after.isna(),'re24'].isna().all())
w=load('we_wpa_supplemented_2026');check('WPA_perspective',np.allclose(w.wpa_home,w.home_we_after-w.home_we_before,equal_nan=True));check('WE_end_range',w.home_we_after.dropna().between(0,1).all());check('WPA_bat_field_symmetry',((w.wpa_batting+w.wpa_fielding).dropna().abs()<1e-8).all())
sp=pd.read_csv(B/'metric_build_20261127/game_split_2026.csv');check('one_split_per_game',sp.game_pk.is_unique);check('same_date_same_split',sp.groupby('game_date').dataset_split.nunique().max(),1)
intg=load('input_integrity');check('old_outputs_preserved',intg.sha256_before.eq(intg.sha256_after).all())
check('unchanged_completed_order',p.groupby('game_pk').at_bat_number.diff().dropna().gt(0).all())
roles=load('position_player_pitching_2026');check('role_unique',not roles.duplicated(['game_pk','pitcher_id']).any())
check('confirmed_role_has_source',roles.loc[roles.confirmed_flag,'official_source'].notna().all())
check('two_way_not_position_player',roles.loc[roles.two_way_player_flag,'position_player_pitching_flag'].eq(0).all())
e=load('event_state_supplemented_2026',dtype={'runner_state_before':str,'runner_state_after':str});check('official_event_ids_unique',e.event_id.is_unique)
match=load('official_pa_matching');check('confirmed_end_matches_identity',match.loc[match.confirmed,'identity'].all())
h=load('history_metrics_rebuilt_2026');refs=pd.read_csv(B/'history_build_20261127/past_history_H_2026.csv',usecols=K+['prior_pa_'+str(i) for i in range(1,6)])
idx=pd.MultiIndex.from_frame(p[K]);refs=refs.set_index(K).reindex(idx).reset_index()
for n in [1,3,5]:
    ids=np.stack([idx.get_indexer(pd.MultiIndex.from_arrays([p.game_pk,refs['prior_pa_'+str(i)]])) for i in range(1,n+1)],axis=1)
    check('history_strictly_past_'+str(n),((ids<np.arange(len(p))[:,None])|(ids==-1)).all())
    vals=np.where(ids>=0,r.re24.to_numpy()[ids.clip(min=0)],np.nan).sum(axis=1)
    check('history_RE24_'+str(n),np.allclose(vals,h[f're24_last_{n}pa'],equal_nan=True))
nested=O/'rebuilt_data/research_pa_2026_build'
for stage,name in [('history_build_20261127','history_validation_2026.csv'),('future_outcome_build_20261127','outcome_validation_2026.csv')]:
    path=nested/stage/name
    if path.exists():
        audit=pd.read_csv(path)
        for col in ['errors','anomalies']:
            if col in audit:check(stage+'_saved_audit_'+col,int(audit[col].sum()),0)
ny=nested/'future_outcome_build_20261127/future_outcome_Y_2026.csv'
if ny.exists():
    y=pd.read_csv(ny,usecols=K).sort_values(K).reset_index(drop=True)
    check('rebuilt_Y_keys',y.equals(p[K]))
opener=r[p.game_pk.eq(823244)&p.at_bat_number.between(9,17)]
check('opener_nine_PA',len(opener),9)
pa15=r[p.game_pk.eq(823244)&p.at_bat_number.eq(15)].iloc[0]
check('PA15_runs',pa15.runs_in_pa,2)
check('PA15_RE24',abs(pa15.re24-1.93616160359)<1e-8)
check('PA15_WPA',abs(w.loc[p.game_pk.eq(823244)&p.at_bat_number.eq(15),'wpa_batting'].iloc[0]-.108)<1e-8)
for game_n in [42,73]:
    q0=e[e.game_pk.eq(823244)&e.at_bat_number.eq(game_n)]
    check('opener_runner_event_'+str(game_n),(q0.runner_state_before.astype(str).str.zfill(3).eq('100')&q0.runner_state_after.astype(str).str.zfill(3).eq('010')).any())
pd.DataFrame(rows).to_csv(O/'supplement_validation_2026.csv',index=False)
bad=[r for r in rows if not r['passed']]
print('checks',len(rows),'failures',bad,flush=True)
if bad:raise SystemExit(1)
