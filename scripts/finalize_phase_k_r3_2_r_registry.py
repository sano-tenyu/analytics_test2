from pathlib import Path
import pandas as pd,numpy as np,json
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');D=R/'05_reconstructed_datasets_v2';H=R/'09_pitcher_hypotheses';A=R/'13_final_audit'
def main():
 old=pd.read_csv('output/phase_k_r3_1_pitcher_appearance_dataset_20261218_r2/data_dictionary.csv')
 data=[]
 for p in sorted(D.glob('*.csv.gz')):
    d=pd.read_csv(p,low_memory=False)
    for c in d:
        data.append(dict(table_name=p.name.removesuffix('.csv.gz'),column_name=c,dtype=str(d[c].dtype),rows=len(d),missing=int(d[c].isna().sum()),missing_rate=float(d[c].isna().mean()) if len(d) else np.nan))
 q=pd.DataFrame(data).merge(old,on=['table_name','column_name'],how='left')
 desc={'venue_id':'MLB公式scheduleの試合ID単位の開催球場ID','venue_name':'MLB公式開催球場名','play_terminal':'PBP playの終端。走者だけの終端も含む','play_result':'PBP play結果。PA結果と別','official_bf_attributed_appearance_id':'ルール9.16(h)に基づくBF帰属投手の登板ID','scoring_rule_attributed_BF':'PBP完了PAを規則9.16(h)で帰属したBF件数','terminal_pa_count':'実際に当該投手が終了させた完了PA数','terminal_play_count':'走者だけの終了も含むPBP play数','observed_play_count':'当該投手に紐づいたplay ID数','official_gamesPitched':'boxscore公式登板数','gamesPitched':'公式登板数0の別名簿'}
 for col,text in desc.items():q.loc[q.column_name.eq(col),'description']=text
 q.to_csv(A/'reconstructed_data_dictionary.csv',index=False)
 p06=pd.read_csv(H/'P06_model_ready_features.csv.gz',low_memory=False)
 p06['S_runner_state']=p06[[f'entry_runner_{b}' for b in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
 p06.to_csv(H/'P06_model_ready_features_v2.csv.gz',index=False)
 entry=['entry_inning','entry_half','entry_margin','entry_outs','S_runner_state']
 attack=['H_attack_runs','H_attack_hits','H_attack_reached','H_attack_strikeouts','H_attack_walk_hbp','H_attack_extra_base_hits','H_attack_pa_count']
 defense=['H_intervening_events','H_intervening_runs','H_intervening_pitches','H_intervening_PA']
 (H/'P06_model_feature_contract.json').write_text(json.dumps({'origin':'appearance entry','S':entry,'H_attack':attack,'H_intervening_defense':defense,'model0':entry,'model1':entry+attack,'model2':entry+defense,'model3':entry+attack+defense,'Y_A':'Y_save','Y_B':'Y_lead_maintained','Y_C':'Y_observed_runs','cohort':'same eligibility and common_model_features_observed for all; missing occupancy is represented by the reconstructed base flags; optional prior ability and WE/RE/LI sensitivity with explicit coverage'},indent=2))
 # Four-cell overlap for role × defensive success interaction.
 x=pd.read_csv(H/'P12_support_cohort.csv.gz')
 x['role_run_group']=2*x.official_starter.astype(int)+x.runs.eq(0).astype(int)
 result=[]
 for sp,d in x.groupby('dataset_split'):
    tab=d.groupby(['stratum','role_run_group']).size().unstack(fill_value=0).reindex(columns=[0,1,2,3],fill_value=0)
    z=d[d.stratum.isin(tab.index[tab.ge(2).all(axis=1)])]
    for g in range(4):result.append({'split':sp,'group':g,'count':int(z.role_run_group.eq(g).sum())})
 pd.DataFrame(result).to_csv(H/'P12_interaction_support.csv',index=False)
 h=pd.read_csv(H/'pitcher_hypothesis_specifications.csv')
 h['final_readiness']=h.hypothesis_id.map({'P01':'B','P02':'B','P03':'B','P04':'B','P05':'B','P06':'B','P07':'B','P08':'B','P09':'C','P10':'C','P11':'B','P12':'B'})
 h['final_constraint']=h.hypothesis_id.map({'P01':'full defensive half; next attack exists','P02':'full zero-run half; next attack exists','P03':'all inherited runners resolved by origin, one qualifying segment per appearance','P04':'terminal strikeout; next attack swing-trial denominator >0','P05':'distinct next pitcher with valid later entry; observed runs history','P06':'A retrospective official selection; B/C fixed entry proxy; common feature cohort','P07':'prior >=2 appearances, current result observed','P08':'zero-run segment, mean known LI >=1 vs <1','P09':'post PA current-state support zero, defer','P10':'retrospective selection and event-time lead loss counts only; control not established','P11':'confirmed complete PA-boundary RE24; event RE24 sensitivity separate','P12':'role × zero-run four-cell support, role interaction not causal'})
 h.to_csv(H/'pitcher_hypothesis_final_readiness.csv',index=False)
if __name__=='__main__':main()
