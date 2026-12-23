"""Supplement hypothesis risk sets; no fitting or effect estimation."""
import pandas as pd,numpy as np
from pathlib import Path
R=Path('output/phase_k_r3_2_r_reconstruction_20261219')
D=R/'05_reconstructed_datasets_v2';O=R/'09_pitcher_hypotheses'
def read(n):return pd.read_csv(D/(n+'.csv.gz'),low_memory=False)
def main():
 a=read('pitcher_appearances');c=read('pitcher_appearance_context');y=read('pitcher_appearance_outcomes');e=read('pitcher_appearance_events');seg=read('pitcher_appearance_segments');f=read('pitcher_segment_followup');r=read('pitcher_inherited_runners')
 q=a.merge(c,on=['appearance_id','game_pk','venue_id','venue_name'],validate='one_to_one').merge(y,on=['appearance_id','game_pk'],validate='one_to_one',suffixes=('','_outcome'))
 q=q.sort_values(['game_pk','pitching_team_id','entry_event_order'])
 group=q.groupby(['game_pk','pitching_team_id'],sort=False)
 q['next_pitcher_entry']=group.entry_event_order.shift(-1);q['next_pitcher_id']=group.appearance_id.shift(-1);q['next_pitcher_zero_runs']=group.observed_zero_runs.shift(-1)
 q['next_pitcher_valid']=q.next_pitcher_entry.gt(q.exit_event_order)&q.next_pitcher_id.notna()
 p05=q.loc[q.official_starter.eq(0)&q.next_pitcher_valid].copy()
 p05['exposure']=p05.observed_zero_runs.astype(int)
 p05['Y']=p05.next_pitcher_zero_runs
 p05.to_csv(O/'P05_next_pitcher_cohort.csv.gz',index=False)
 # First PA by new pitcher must begin after entry and not be mixed.
 pa=read('pitcher_appearance_pa_map')
 pure=pa.loc[~pa.mixed_pitcher&pa.actual_terminal_pitcher,['game_pk','at_bat_number','appearance_id']]
 t=e.loc[e.pa_terminal].merge(pure,on=['game_pk','at_bat_number','appearance_id'],validate='one_to_one')
 terminal=e.loc[e.pa_terminal].sort_values(['game_pk','event_order']).copy()
 terminal['defense_seq']=terminal.groupby(['game_pk','fielding_team_id']).cumcount()
 for h in [1,2,3]:
  terminal[f'target_h{h}']=terminal.groupby(['game_pk','fielding_team_id']).event_order.shift(-h)
  terminal[f'home_h{h}']=terminal.groupby(['game_pk','fielding_team_id']).home_after.shift(-h)
  terminal[f'away_h{h}']=terminal.groupby(['game_pk','fielding_team_id']).away_after.shift(-h)
 first_actual=terminal.groupby('appearance_id').event_order.min();t=t.loc[t.event_order.eq(t.appearance_id.map(first_actual))];t=t.sort_values('event_order').groupby('appearance_id').head(1).merge(terminal[['event_id','target_h1','target_h2','target_h3','home_h3','away_h3']],on='event_id',validate='one_to_one')
 p09=q.loc[q.official_starter.eq(0),['appearance_id','game_pk','dataset_split','entry_event_order']].merge(t,on=['appearance_id','game_pk'])
 p09['first_PA_is_out']=p09.pa_result.isin(['field_out','force_out','strikeout','grounded_into_double_play','double_play','triple_play','fielders_choice_out','strikeout_double_play','sac_fly','sac_bunt','sac_fly_double_play'])
 p09['future_3_observed']=p09.target_h3.notna()
 p09['Y_opponent_runs_next3']=(p09.away_h3-p09.away_after).where(p09.inning_half.eq('top'),p09.home_h3-p09.home_after).where(p09.future_3_observed)
 p09.to_csv(O/'P09_initial_PA_followup.csv.gz',index=False)
 # P04 actual next-attack pitch action numerator/denominator.
 action=e.groupby('half_id').agg(swings=('swings',lambda x:x.sum(min_count=1)),trials=('swing_trials',lambda x:x.sum(min_count=1)),chases=('chases',lambda x:x.sum(min_count=1)),outside=('out_zone',lambda x:x.sum(min_count=1))).reset_index()
 exit=e[['game_pk','event_order','pa_result','outs_after']].rename(columns={'event_order':'origin_event_order'})
 p04=f.loc[f.direction.eq('attack')].merge(exit,on=['game_pk','origin_event_order'],validate='many_to_one').merge(a[['appearance_id','dataset_split']],on='appearance_id',validate='many_to_one').merge(action,left_on='target_half_id',right_on='half_id',how='left',validate='many_to_one')
 p04=p04.loc[p04.pa_result.notna()&p04.observed].copy()
 p04['exposure']=p04.pa_result.isin(['strikeout','strikeout_double_play'])
 p04['swing_rate']=(p04.swings/p04.trials).where(p04.trials.gt(0))
 p04.to_csv(O/'P04_followup_pitch_action.csv.gz',index=False)
 # P10 observed first lead loss among postgame official BS cases; preserve postgame selection.
 ev=e.merge(q[['appearance_id','entry_margin','official_blown_save','dataset_split']],on='appearance_id',validate='many_to_one')
 ev['fielding_margin']=(ev.home_after-ev.away_after).where(ev.inning_half.eq('top'),ev.away_after-ev.home_after)
 p10=ev.loc[ev.official_blown_save.eq(1)&ev.entry_margin.gt(0)&ev.fielding_margin.le(0)].sort_values('event_order').groupby('appearance_id').head(1)
 p10.to_csv(O/'P10_event_time_lead_loss_candidates.csv.gz',index=False)
 # P03 eligibility requires runner resolution before origin; no future-derived H.
 resolved=r.groupby('appearance_id').agg(known=('runner_result',lambda x:x.isin(['out','stranded','scored']).all()),resolved_order=('resolved_event_order','max')).reset_index()
 q3=f.loc[f.direction.eq('attack')&f.observed].merge(resolved,on='appearance_id').merge(a[['appearance_id','dataset_split']],on='appearance_id',validate='many_to_one')
 q3=q3.loc[q3.known&q3.resolved_order.le(q3.origin_event_order)]
 q3.to_csv(O/'P03_time_valid_fireman_candidates.csv.gz',index=False)
 counts=[]
 for key,frame,rule in [('P03',q3,'all inherited runners resolved by origin'),('P04',p04.loc[p04.trials.gt(0)],'observed next attack swing trial'),('P05',p05,'valid distinct next pitcher'),('P09',p09.loc[p09.future_3_observed],'first pure PA and 3 future defensive PA'),('P10',p10,'postgame BS plus event-time lead loss')]:
  for split,n in frame.groupby('dataset_split').size().items():counts.append((key,split,n,rule))
 pd.DataFrame(counts,columns=['hypothesis','split','candidate_count','rule']).to_csv(O/'additional_time_valid_cohorts.csv',index=False)
if __name__=='__main__':main()
