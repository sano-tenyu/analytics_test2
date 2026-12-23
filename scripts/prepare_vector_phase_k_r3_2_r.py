"""Attach revised event metric series and P06 features without vector fitting."""
from pathlib import Path
import numpy as np,pandas as pd
R=Path('output/phase_k_r3_2_r_reconstruction_20261219')
D=R/'05_reconstructed_datasets_v2';M=R/'06_metric_recalculation/v2';H=R/'09_pitcher_hypotheses';V=R/'10_literature_vector_preparation'
def read(n):return pd.read_csv(D/(n+'.csv.gz'),low_memory=False)
def main():
    e=read('pitcher_appearance_events')
    metrics=pd.read_csv(M/'event_metrics_recalculated.csv.gz')
    cols=['event_id','event_RE_before','event_RE_after','event_RE24','WPA_independent']
    e=e.merge(metrics[cols],on='event_id',validate='one_to_one')
    e['score_margin_before']=(e.away_before-e.home_before).where(e.inning_half.eq('top'),e.home_before-e.away_before)
    e['score_margin_after']=(e.away_after-e.home_after).where(e.inning_half.eq('top'),e.home_after-e.away_after)
    e['batting_WE_before']=e.home_WE_before.where(e.inning_half.eq('bottom'),1-e.home_WE_before)
    e['batting_WPA_event']=e.WPA_independent.where(e.inning_half.eq('bottom'),-e.WPA_independent)
    e['batting_WE_after']=e.home_WE_after.where(e.inning_half.eq('bottom'),1-e.home_WE_after)
    fields=['game_pk','event_id','event_order','half_id','appearance_id','segment_id','at_bat_number','pitch_number','inning','inning_half','batting_team_id','fielding_team_id','start_time','end_time','event_type','play_result','pa_result','pa_terminal','is_physical_pitch','venue_id','score_margin_before','outs_before','runner_1_before','runner_2_before','runner_3_before','batting_WE_before','event_RE_before','attack_LI_before','score_margin_after','outs_after','runner_1_after','runner_2_after','runner_3_after','batting_WE_after','event_RE_after','batting_WPA_event','event_RE24','attack_WPA_pa','attack_RE24_pa','runs_scored','state_replay_confirmed']
    e[fields].to_csv(V/'event_trajectory_reconstructed.csv.gz',index=False)
    for name,output in [('pitcher_previous_attack_event_map','P06_previous_attack_metric_events'),('pitcher_pre_entry_defense_event_map','P06_intervening_defense_metric_events')]:
        link=read(name)
        frame=link.merge(e[fields],on=['event_id','event_order','half_id'],suffixes=('','_event'),validate='many_to_one')
        frame.to_csv(H/(output+'.csv.gz'),index=False)
    # Match full event coverage. Different metric grains are kept as separate sums.
    half=e.groupby('half_id').agg(event_count=('event_id','size'),event_RE24_count=('event_RE24','count'),event_RE24_sum=('event_RE24','sum'),event_WPA_count=('batting_WPA_event','count'),event_WPA_sum=('batting_WPA_event','sum')).reset_index()
    half['event_RE24_sum_complete']=half.event_RE24_sum.where(half.event_RE24_count.eq(half.event_count))
    half['event_WPA_sum_complete']=half.event_WPA_sum.where(half.event_WPA_count.eq(half.event_count))
    half.to_csv(M/'half_event_metric_aggregation.csv.gz',index=False)
    attack=read('pitcher_previous_attack').merge(half,on='half_id',validate='many_to_one')
    attack.to_csv(H/'P06_previous_attack_with_event_metrics.csv.gz',index=False)
    p06=pd.read_csv(H/'P06_cohorts.csv.gz',low_memory=False)
    prior=attack[['appearance_id','start_margin','end_margin','runs','hits','reached','strikeouts','walk_hbp','extra_base_hits','max_consecutive_reach','max_consecutive_out','three_up_three_down','lob','risp_terminal_pa_count','tie_events','go_ahead_events','insurance_run_events','pa_count','opponent_physical_pitches','attack_duration_seconds','attack_WPA_pa_sum','attack_RE24_pa_sum','event_RE24_sum_complete','event_WPA_sum_complete']]
    prior=prior.rename(columns={c:'H_attack_'+c for c in prior if c!='appearance_id'})
    inter=read('pitcher_pre_entry_defense_event_map').merge(e[['event_id','runs_scored','is_physical_pitch','pa_terminal','batting_WPA_event','event_RE24','outs_before','outs_after']],on='event_id',validate='many_to_one')
    g=inter.groupby('appearance_id').agg(H_intervening_events=('event_id','size'),H_intervening_runs=('runs_scored','sum'),H_intervening_pitches=('is_physical_pitch','sum'),H_intervening_PA=('pa_terminal','sum'),H_intervening_WPA_coverage=('batting_WPA_event','count'),H_intervening_RE24_coverage=('event_RE24','count')).reset_index()
    p06=p06.merge(prior,on='appearance_id',how='left',validate='one_to_one').merge(g,on='appearance_id',how='left',validate='one_to_one')
    z=p06.intervening_status.eq('no_intervening_events')
    for col in [c for c in g if c!='appearance_id']:p06.loc[z,col]=0
    p06['Y_save']=p06.official_save_result.eq('save').astype(float).where(p06.P06_A)
    p06['Y_lead_maintained']=p06.research_lead_maintained.astype(float).where(p06.P06_B)
    p06['Y_observed_runs']=p06.observed_opponent_runs_during.where(p06.P06_C)
    base=['entry_inning','entry_margin','entry_half','entry_outs','official_starter']
    hs=['H_attack_runs','H_attack_hits','H_attack_reached','H_attack_strikeouts','H_attack_walk_hbp','H_attack_extra_base_hits','H_attack_pa_count','H_intervening_events','H_intervening_runs','H_intervening_pitches','H_intervening_PA']
    p06['common_model_features_observed']=p06[base+hs].notna().all(axis=1)
    p06.to_csv(H/'P06_model_ready_features.csv.gz',index=False)
    stats=[]
    for name,target in [('A','Y_save'),('B','Y_lead_maintained'),('C','Y_observed_runs')]:
        for split,df in p06.groupby('dataset_split'):
            eligible=df[f'P06_{name}'];observed=eligible&df[target].notna();common=observed&df.common_model_features_observed
            stats.append(dict(spec=name,split=split,eligible=int(eligible.sum()),observed=int(observed.sum()),common_model_cohort=int(common.sum()),positive=int(df.loc[common,target].gt(0).sum()),zero=int(df.loc[common,target].eq(0).sum())))
    pd.DataFrame(stats).to_csv(H/'P06_model_common_cohort_counts.csv',index=False)
if __name__=='__main__':main()
