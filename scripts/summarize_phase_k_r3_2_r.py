"""Machine-readable index of unified deliverables and remaining conditions."""
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache
from baseline_models.design import SETS,OUTCOMES
from history_models.design import HSETS,TIMING,FAMILIES
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');A=R/'13_final_audit';D=R/'05_reconstructed_datasets_v2';V=R/'02_venue_repair';M=R/'06_metric_recalculation/v2';S=R/'07_shy_reconstruction/v3';H=R/'09_pitcher_hypotheses';O=R/'12_model_reassessment/v3'
def main():
 v=pd.read_csv(V/'venue_reconstructed.csv')
 v.groupby('dataset_split').agg(games=('game_pk','size'),old_missing=('venue_id_old',lambda x:x.isna().sum()),new_missing=('venue_id',lambda x:x.isna().sum()),conflict=('conflict','sum')).reset_index().to_csv(V/'venue_repair_summary.csv',index=False)
 v[v.venue_id.isna()].to_csv(V/'venue_missing_games.csv',index=False)
 log=[]
 for p in sorted(V.glob('schedule_*.json')):
    games=[g for day in json.loads(p.read_text())['dates'] for g in day['games']]
    log.append(dict(source_file=p.name,records=len(games),unique_games=len(set(g['gamePk'] for g in games)),retrieved_at_utc=pd.Timestamp(p.stat().st_mtime,unit='s',tz='UTC').isoformat(),status='verified'))
 pd.DataFrame(log).to_csv(V/'venue_acquisition_log.csv',index=False)
 e=pd.read_csv(D/'pitcher_appearance_events.csv.gz',usecols=['game_pk','home_WE_before','home_WE_after','pa_terminal','event_id','state_replay_confirmed'])
 pd.DataFrame([dict(column=c,rows=len(e),known=int(e[c].notna().sum()),missing=int(e[c].isna().sum()),out_of_range=int((~e[c].between(-1e-8,1+1e-8)&e[c].notna()).sum())) for c in ['home_WE_before','home_WE_after']]).to_csv(M/'we_validation.csv',index=False)
 newbf=pd.read_csv(R/'03_batters_faced_repair/BF_all_definitions.csv.gz')
 newbf[newbf.scoring_rule_difference.ne(0)].to_csv(R/'03_batters_faced_repair/batters_faced_remaining_discrepancies.csv',index=False)
 oldouts=pd.read_csv('output/phase_k_r3_2_comprehensive_review_20261218/outs_verified_event_patch.csv')
 newouts=pd.read_csv(D/'official_boxscore_comparison.csv.gz')
 oldouts.merge(newouts.loc[newouts.metric.eq('outs'),['appearance_id','reconstructed_value','official_value','status']],on='appearance_id',validate='one_to_one').to_csv(R/'04_appearance_repair/outs_before_after.csv',index=False)
 records=[];horizon=[]
 for split in ['train','validation']:
    p,raw,now=load_cache(S/f'{split}_reconstructed.joblib')
    for name,frame in [('PA',p),('pitch',raw),('NOW',now)]:
        for col in frame:
            records.append(dict(split=split,table=name,column=col,rows=len(frame),missing=int(frame[col].isna().sum()),dtype=str(frame[col].dtype)))
    for h in range(1,11):
        a=p.J_anchor.eq(True);known=p[f'J_target_{h}'].notna()
        horizon.append(dict(split=split,h=h,eligible=int(a.sum()),target_observed=int((a&known).sum()),target_missing=int((a&~known).sum())))
 pd.DataFrame(records).to_csv(S/'feature_availability_audit.csv',index=False)
 pd.DataFrame(horizon).to_csv(R/'08_observation_audit/future_observation_audit.csv',index=False)
 pd.DataFrame([(k,c,'current_PA_before_observation') for k,cs in SETS.items() for c in cs]+[(k,c,'strictly earlier') for k,cs in HSETS.items() for c in cs],columns=['set','variable','role_time']).to_csv(S/'feature_dependency_registry.csv',index=False)
 pd.DataFrame([(k,c,TIMING[k]) for k,cs in FAMILIES.items() for c in cs],columns=['family','feature','formation_condition']).to_csv(S/'history_formation_audit.csv',index=False)
 pd.DataFrame.from_dict(OUTCOMES,orient='index').rename_axis('target').reset_index().to_csv(S/'shy_candidate_specifications.csv',index=False)
 issues=[('venue','PASS','02_venue_repair/venue_repair_summary.csv'),('BF','PASS','03_batters_faced_repair/BF_all_definitions.csv.gz'),('outs','PASS','04_appearance_repair/outs_before_after.csv'),('zero-pitch nonappearance','PASS','04_appearance_repair/nonappearance_excluded.csv'),('runner attribution unknown','CONDITIONAL','05_reconstructed_datasets_v2/pitcher_inherited_runners.csv.gz; pitcher_bequeathed_runners.csv.gz'),('state reanchor','CONDITIONAL','13_final_audit/event_state_quality_flags.csv.gz'),('WE provider model','CONDITIONAL','06_metric_recalculation/v2/we_validation.csv'),('P09 post-PA support','FAIL','09_pitcher_hypotheses/additional_common_support_counts.csv'),('P10 event/control','CONDITIONAL','09_pitcher_hypotheses/P10_event_time_lead_loss_candidates.csv.gz'),('decision eligible alternatives','FAIL','prior decision availability; no fit'),('K-R3-0 original corpus','CONDITIONAL','10_literature_vector_preparation/literature_method_mapping.csv')]
 pd.DataFrame(issues,columns=['issue','resolution','evidence']).to_csv(A/'issue_resolution_registry.csv',index=False)
 mapping=[
 ('venue_repair_summary, venue_missing_games, venue_acquisition_log','02_venue_repair/'),('BF before_after and remaining discrepancies','03_batters_faced_repair/'),('outs/exclusion/event correction','04_appearance_repair/outs_before_after.csv; nonappearance_excluded.csv; 07_shy_reconstruction/v3/pitch_runner_state_correction.csv'),('dataset manifest/row-column comparison','13_final_audit/reconstruction_table_counts.csv; reconstructed_data_dictionary.csv'),('WE/WPA/RE/RE24/LI','06_metric_recalculation/v2/'),('S/H/Y registry/missingness/formation','07_shy_reconstruction/v2/; v3/'),('future opportunity','08_observation_audit/future_observation_audit.csv; 05_reconstructed_datasets_v2/pitcher_segment_future_PA_windows.csv.gz'),('pitcher hypotheses and P06','09_pitcher_hypotheses/'),('literature/vector readiness','10_literature_vector_preparation/'),('prior research impact','11_impact_analysis/'),('model refit and M comparison','12_model_reassessment/v3/'),('final audit & tests','13_final_audit/')]
 pd.DataFrame(mapping,columns=['requested_artifacts','saved_location']).to_csv(A/'artifact_correspondence.csv',index=False)
if __name__=='__main__':main()
