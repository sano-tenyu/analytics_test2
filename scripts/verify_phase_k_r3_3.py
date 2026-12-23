"""Source provenance, structural checks and independent forecast replay."""
from pathlib import Path
import json,hashlib,sys
import numpy as np,pandas as pd,joblib
import run_phase_k_r3_3 as m
O=m.OUT
def main():
 checks=[];defects=[]
 def ck(n,b,d=''):checks.append(dict(check=n,passed=bool(b),detail=str(d)))
 allowed=pd.read_csv(m.OLD/'02_venue_repair/venue_reconstructed.csv',usecols=['game_pk','dataset_split'])
 ids=set(allowed.game_pk);val=set(allowed.loc[allowed.dataset_split.eq('validation'),'game_pk'])
 ck('fixed allowed list',allowed.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364})
 for f in O.glob('cohort_*.csv.gz'):
  d=pd.read_csv(f,usecols=['game_pk','dataset_split','origin_id'],low_memory=False)
  ck('scope '+f.name,set(d.game_pk)<=ids and d.origin_id.is_unique,len(d))
  ck('split '+f.name,d.dataset_split.eq(d.game_pk.map(allowed.set_index('game_pk').dataset_split)).all())
 for name in ['momentum_estimates.csv.gz','P10_momentum_estimates.csv.gz','P11_continuous_momentum.csv.gz','method_B_momentum.csv.gz','fixed_origin_point_estimates.csv.gz']:
  path=O/name
  if not path.exists():continue
  d=pd.read_csv(path)
  ck('validation only '+name,set(d.game_pk)<=val,len(d))
  ck('M arithmetic '+name,np.allclose(d.M,d.prediction_SH-d.prediction_S,atol=1e-12,rtol=0))
 reg=pd.read_csv(O/'model_registry.csv');m_est=pd.read_csv(O/'momentum_estimates.csv.gz',low_memory=False)
 for row in reg.itertuples():
  ck('model hash '+row.path,m.sha(O/'models'/row.path)==row.sha256)
 # Independent replay from original final cohort, canonical ID and base representations.
 for id in ['P01','P05','P06-B','P07','P12']:
  spec=reg.loc[reg.id.eq(id)&reg.method.eq('A')&reg.family.eq('linear')&reg.horizon.eq('main')]
  if len(spec)!=2:continue
  d=pd.read_csv(O/f'cohort_{id}.csv.gz',low_memory=False,dtype={'base':str});d.base=d.base.str.zfill(3)
  y=spec.y.iloc[0];va=d.loc[d.dataset_split.eq('validation')&d.in_support&d[y].notna()]
  pred=m_est.loc[m_est.id.eq(id)&m_est.method.eq('A')&m_est.family.eq('linear')&m_est.horizon.eq('main')].set_index('origin_id').reindex(va.origin_id)
  for row in spec.itertuples():
   model=joblib.load(O/'models'/row.path);p=m.predict(model,m.matrices(va,row.features.split('|')),'binary')
   expected=pred['prediction_'+('S' if row.side=='S' else 'SH')]
   ck('replay '+id+' '+row.side,np.allclose(p,expected,atol=1e-10,rtol=0),np.max(abs(p-expected)))
 # P06 exact candidate split and common model cohort.
 p6=pd.read_csv(O/'cohort_P06-B.csv.gz',low_memory=False)
 ck('P06 entry-only proxy denominator',len(p6)==4244)
 a=pd.read_csv(O/'cohort_P06-A.csv.gz',low_memory=False)
 ck('P06 official outcome denominator',len(a)==1674 and a.save.sum()==1072)
 ck('P05 inherited success known',pd.read_csv(O/'cohort_P05.csv.gz',usecols=['fireman','entry_event_order','previous_exit']).eval('entry_event_order > previous_exit').all())
 p9=pd.read_csv(O/'P09_strict_post_PA_five_cohort.csv.gz')
 ck('P09 no support and later outcome',not p9.in_support.any() and p9.target5_order.gt(p9.event_order).all())
 for n in ['P10_A_B1_aligned_cohort','P10_B_B1_aligned_cohort']:
  d=pd.read_csv(O/(n+'.csv.gz'),low_memory=False)
  order=d.origin_order if 'origin_order' in d else d.entry_event_order
  ck(n+' B1 not prior BS',not ((~d.BS)&d.prior_BS_order.le(order)).any())
 e=m.read('pitcher_appearance_events');u=e.loc[e.is_physical_pitch&~e.statcast_matched].copy()
 pmap=m.read('pitcher_appearance_pa_map')
 mixed=set(map(tuple,pmap.loc[pmap.mixed_pitcher,['game_pk','at_bat_number']].to_numpy()))
 u['mixed_pitcher_PA']=[(g,p) in mixed for g,p in zip(u.game_pk,u.at_bat_number)]
 change=set(map(tuple,e.loc[e.event_type.eq('pitching_substitution'),['game_pk','at_bat_number']].drop_duplicates().to_numpy()))
 u['same_PA_pitching_change']=[(g,p) in change for g,p in zip(u.game_pk,u.at_bat_number)]
 runner=set(map(tuple,e.loc[e.event_type.str.contains('steal|pickoff|wild_pitch|passed_ball|runner',case=False,na=False),['game_pk','at_bat_number']].drop_duplicates().to_numpy()))
 u['same_PA_runner_event']=[(g,p) in runner for g,p in zip(u.game_pk,u.at_bat_number)]
 u[['game_pk','inning','appearance_id','pitcher_id','batting_team_id','fielding_team_id','at_bat_number','event_id','mixed_pitcher_PA','same_PA_pitching_change','same_PA_runner_event']].to_csv(O/'unmatched_pitch_detailed_audit.csv',index=False)
 ck('293 known unmatched',len(u)==293)
 for col in ['pitcher_id','fielding_team_id','inning']:u.groupby(col).size().sort_values(ascending=False).reset_index(name='unmatched').to_csv(O/f'unmatched_by_{col}.csv',index=False)
 sensitivity=[]
 for id in ['P04','P10-A']:
  path=O/(f'cohort_{id}.csv.gz' if id=='P04' else 'P10_A_B1_aligned_cohort.csv.gz')
  d=pd.read_csv(path,low_memory=False);d=d.loc[d.in_support&d.dataset_split.eq('validation')&d.first_swing.notna()]
  q=d.loc[~d.target_half.isin(u.half_id)].copy()
  # Recheck both groups represented within each stratum.
  cells=q.groupby(['stratum','group']).size().unstack(fill_value=0).reindex(columns=[0,1],fill_value=0)
  q=q.loc[q.stratum.isin(cells.index[cells.ge(2).all(axis=1)])]
  a=m.adjustment(q,'terminal_K' if id=='P04' else 'BS','first_swing')
  if a:sensitivity.append(dict(id=id,analysis='exclude next-half unmatched pitch',**a))
 pd.DataFrame(sensitivity).to_csv(O/'unmatched_pitch_sensitivity.csv',index=False)
 # Hash previously sealed K/R2 model inputs; source path relocated by user.
 oldaudit=pd.read_csv(m.OLD/'13_final_audit/protected_core_model_inputs_and_predictions.csv')
 records=[]
 for row in oldaudit.itertuples():
  old=Path(row.path);s=str(old);marker='research_pa_2026_build/'
  if marker in s:actual=m.BASE/s.split(marker,1)[1]
  else:actual=old
  digest=m.sha(actual);records.append(dict(path=str(actual),expected=row.expected,actual=digest,match=digest==row.expected))
 prot=pd.DataFrame(records);prot.to_csv(O/'protected_files_audit.csv',index=False);ck('540 archived prediction/input hashes',prot.match.all(),len(prot))
 sources=[*m.D.glob('*.csv.gz'),m.OLD/'06_metric_recalculation/v2/event_metrics_recalculated.csv.gz',m.H/'P06_final_model_ready_features.csv.gz',m.H/'P09_initial_PA_followup.csv.gz',m.H/'P10_event_time_lead_loss_candidates.csv.gz',m.OLD/'02_venue_repair/venue_reconstructed.csv',m.OLD/'13_final_audit/final_audit.json']
 for sp in ['train','validation']:sources.append(m.OLD/'07_shy_reconstruction/v3'/f'{sp}_reconstructed.joblib')
 (O/'data_source_manifest.json').write_text(json.dumps({str(p):m.sha(p) for p in sources},indent=2))
 ck('100 bootstrap refits',len(pd.read_csv(O/'training_bootstrap_P06_B.csv'))==100)
 df=pd.DataFrame(checks);df.to_csv(O/'independent_audit_results.csv',index=False)
 result={'checks':len(df),'failures':int((~df.passed).sum()),'final360_read':0,'old_protected_hashes':len(prot),'unmatched':len(u)}
 (O/'audit_base.json').write_text(json.dumps(result,indent=2));print(result,flush=True)
 if result['failures']:print(df.loc[~df.passed].to_string(index=False))
if __name__=='__main__':main()
