from pathlib import Path
import pandas as pd,numpy as np,json
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');D=R/'05_reconstructed_datasets_v2';H=R/'09_pitcher_hypotheses';A=R/'13_final_audit'
def read(n):return pd.read_csv(D/(n+'.csv.gz'),low_memory=False)
def main():
 e=read('pitcher_appearance_events');a=read('pitcher_appearances');bf=read('batters_faced_definitions');pa=read('pitcher_appearance_pa_map');c=read('pitcher_appearance_context');h=read('pitcher_appearance_history')
 start=e.loc[e.is_physical_pitch|e.pa_terminal].sort_values(['game_pk','event_order']).groupby(['game_pk','at_bat_number']).head(1)
 actual=e.loc[e.appearance_id.isin(a.appearance_id)].groupby('appearance_id').batter_id.nunique()
 bf['observed_PA_starts']=bf.appearance_id.map(start.groupby('appearance_id').size()).fillna(0).astype(int)
 bf['observed_distinct_batters']=bf.appearance_id.map(actual).fillna(0).astype(int)
 bf['mixed_pitcher_PAs']=bf.appearance_id.map(pa.groupby('appearance_id').mixed_pitcher.sum()).fillna(0).astype(int)
 bf['observed_plays_without_terminal_PA']=bf.observed_play_count-bf.terminal_pa_count
 bf.to_csv(R/'03_batters_faced_repair'/'BF_all_definitions.csv.gz',index=False)
 issues=read('reconstruction_issues')
 issues.groupby('issue').size().reset_index(name='n').to_csv(A/'event_reconstruction_issue_counts.csv',index=False)
 reanchored=issues.loc[issues.issue.eq('pre_state_reanchored_to_statcast'),['game_pk','pa','event_index']].dropna().copy()
 reanchored['event_id']=reanchored.game_pk.astype(int).astype(str)+'/'+reanchored.pa.astype(int).astype(str)+'/'+reanchored.event_index.astype(int).astype(str)
 e['state_reanchored_to_statcast']=e.event_id.isin(reanchored.event_id)
 e[['game_pk','event_id','event_order','state_replay_confirmed','state_reanchored_to_statcast']].to_csv(A/'event_state_quality_flags.csv.gz',index=False)
 q=h.merge(c[['appearance_id','entry_time']],on='appearance_id',validate='one_to_one')
 q=q.merge(c[['appearance_id','exit_time']].rename(columns={'appearance_id':'prior_appearance_id','exit_time':'prior_exit'}),on='prior_appearance_id',how='left',validate='many_to_one')
 prior=pd.to_datetime(q.prior_exit,utc=True,errors='coerce',format='mixed');current=pd.to_datetime(q.entry_time,utc=True,errors='coerce',format='mixed')
 use=q.prior_appearance_id.notna()
 assert prior[use].notna().all() and current[use].notna().all() and prior[use].lt(current[use]).all()
 pd.DataFrame([{'prior_history_observed':int(use.sum()),'prior_timestamp_missing':0,'prior_time_overlap':0}]).to_csv(A/'appearance_history_timing.csv',index=False)
 # Add explicit appearance-level metric outcome scope for P06-C.
 x=pd.read_csv(H/'P06_model_ready_features_v2.csv.gz',low_memory=False)
 z=e.groupby('appearance_id').agg(terminal_PA=('pa_terminal','sum'),RE24_n=('attack_RE24_pa','count'),attack_RE24_sum=('attack_RE24_pa','sum'),WPA_n=('attack_WPA_pa','count'),attack_WPA_sum=('attack_WPA_pa','sum')).reset_index()
 z['Y_defense_RE24_pa']=-z.attack_RE24_sum.where(z.RE24_n.eq(z.terminal_PA)&z.terminal_PA.gt(0));z['Y_defense_WPA_pa']=-z.attack_WPA_sum.where(z.WPA_n.eq(z.terminal_PA)&z.terminal_PA.gt(0))
 x=x.merge(z[['appearance_id','RE24_n','WPA_n','Y_defense_RE24_pa','Y_defense_WPA_pa']],on='appearance_id',validate='one_to_one')
 x['Y_K']=x.official_strikeOuts.where(x.P06_C)
 x['Y_BF']=x.official_battersFaced.where(x.P06_C)
 x['Y_K_rate']=(x.Y_K/x.Y_BF).where(x.Y_BF.gt(0))
 x['Y_H_BB_HBP_rate']=((x.official_hits+x.official_baseOnBalls+x.official_hitByPitch)/x.Y_BF).where(x.Y_BF.gt(0))
 x['final_team_pitcher']=x.appearance_order.eq(x.groupby(['game_pk','pitching_team_id']).appearance_order.transform('max'))
 x['removed_before_team_final_pitcher']=~x.final_team_pitcher
 x.to_csv(H/'P06_final_model_ready_features.csv.gz',index=False)
if __name__=='__main__':main()
