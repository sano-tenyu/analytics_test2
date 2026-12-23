import pandas as pd,numpy as np
from pathlib import Path
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');D=R/'05_reconstructed_datasets_v2';H=R/'09_pitcher_hypotheses'
def read(n):return pd.read_csv(D/(n+'.csv.gz'),low_memory=False)
def main():
 e=read('pitcher_appearance_events')
 c=read('pitcher_appearance_context')
 o=read('pitcher_appearance_outcomes')
 fire=read('pitcher_fireman_opportunities')
 seg=read('pitcher_appearance_segments')
 eo=e[['game_pk','event_order','inning','inning_half','home_after','away_after','outs_after','runner_1_after','runner_2_after','runner_3_after']]
 rows=[]
 def support(h,q,exp,outcome,keys):
  p=q.copy();p['exposure']=exp;p['Y']=outcome
  for sp,d in p.groupby('dataset_split'):
   known=d.dropna(subset=['exposure','Y']+keys).copy()
   known['stratum']=known[keys].astype(str).agg('|'.join,axis=1)
   ct=known.groupby(['stratum','exposure']).size().unstack(fill_value=0).reindex(columns=[0,1],fill_value=0)
   supported=known.loc[known.stratum.isin(ct.index[ct.ge(2).all(axis=1)])].copy()
   rows.append(dict(hypothesis=h,split=sp,eligible=len(d),known_Y=len(known),group0=int(known.exposure.eq(0).sum()),group1=int(known.exposure.eq(1).sum()),supported0=int(supported.exposure.eq(0).sum()),supported1=int(supported.exposure.eq(1).sum()),supported=len(supported)))
   supported.to_csv(H/f'{h}_{sp}_strict_support.csv.gz',index=False)
 def endstate(q):
  q=q.merge(eo,left_on=['game_pk','origin_event_order'],right_on=['game_pk','event_order'],validate='many_to_one')
  q['margin']=((q.home_after-q.away_after).where(q.inning_half.eq('top'),q.away_after-q.home_after)).clip(-4,4)
  return q
 p3=pd.read_csv(H/'P03_time_valid_fireman_candidates.csv.gz').sort_values('origin_event_order').groupby('appearance_id').head(1)
 p3=endstate(p3).merge(fire[['appearance_id','eligibility_status','outcome']],on='appearance_id',validate='one_to_one').merge(seg[['segment_id','runs']],on='segment_id',validate='one_to_one')
 p3=p3.loc[p3.eligibility_status.eq('eligible')&p3.outcome.isin(['success','failure'])].copy()
 support('P03',p3,(p3.outcome.eq('success')&p3.runs.eq(0)).astype(int),p3.target_runs.gt(0).astype(float).where(p3.target_runs.notna()),['inning','inning_half','margin'])
 p4=pd.read_csv(H/'P04_followup_pitch_action.csv.gz')
 p4=p4.loc[p4.trials.gt(0)].copy();p4=p4.drop(columns=[x for x in ['pa_result','outs_after'] if x in p4])
 p4=endstate(p4)
 support('P04',p4,p4.exposure.astype(int),p4.swing_rate,['inning','inning_half','margin'])
 p5=pd.read_csv(H/'P05_next_pitcher_cohort.csv.gz')
 p5=p5.merge(c[['appearance_id','entry_inning','entry_half','entry_margin','entry_outs','entry_runner_1','entry_runner_2','entry_runner_3']].rename(columns={k:'next_'+k for k in ['entry_inning','entry_half','entry_margin','entry_outs','entry_runner_1','entry_runner_2','entry_runner_3']}).rename(columns={'appearance_id':'next_pitcher_id'}),on='next_pitcher_id',validate='one_to_one')
 p5['margin']=p5.next_entry_margin.clip(-4,4);p5['base']=p5[[f'next_entry_runner_{i}' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
 support('P05',p5,p5.exposure,p5.Y,['next_entry_inning','next_entry_half','margin','next_entry_outs','base'])
 p9=pd.read_csv(H/'P09_initial_PA_followup.csv.gz');p9=p9.loc[p9.future_3_observed].copy()
 p9['margin']=(p9.home_after-p9.away_after).where(p9.inning_half.eq('top'),p9.away_after-p9.home_after).clip(-4,4)
 p9['base']=p9[[f'runner_{i}_after' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
 support('P09',p9,p9.first_PA_is_out.astype(int),p9.Y_opponent_runs_next3,['inning','inning_half','margin','outs_after','base'])
 pd.DataFrame(rows).to_csv(H/'additional_common_support_counts.csv',index=False)
 # All P06 models share exact row mask; explicate roles.
 p06=pd.read_csv(H/'P06_model_ready_features.csv.gz',nrows=0)
 entry=['entry_inning','entry_half','entry_margin','entry_outs','entry_runner_1','entry_runner_2','entry_runner_3','official_starter','pitcher_id','venue_id','prior_appearance_count','days_since_prior','prior_7d_pitches','prior_30d_pitches']
 hist_attack=[x for x in p06.columns if x.startswith('H_attack_')]
 hist_def=[x for x in p06.columns if x.startswith('H_intervening_')]
 fields=pd.DataFrame([(x,'S','entry or earlier') for x in entry]+[(x,'H_attack','previous completed attack') for x in hist_attack]+[(x,'H_defense','after previous attack and before entry') for x in hist_def]+[(x,'Y','post entry') for x in ['Y_save','Y_lead_maintained','Y_observed_runs']]+[(x,'eligibility','postgame retrospective' if x=='P06_A' else 'entry plus Y observation availability') for x in ['P06_A','P06_B','P06_C']])
 fields.columns=['column','role','availability'];fields.to_csv(H/'P06_feature_whitelist.csv',index=False)
if __name__=='__main__':main()
