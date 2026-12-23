"""Independent final integrity, metric, temporal and previous-model impact audit."""
from pathlib import Path
import csv,json,hashlib,subprocess
import numpy as np
import pandas as pd
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');D=R/'05_reconstructed_datasets_v2';A=R/'13_final_audit'
OLD=Path('output/phase_k_r3_1_pitcher_appearance_dataset_20261218_r2')
REVIEW=Path('output/phase_k_r3_2_comprehensive_review_20261218')
MET=R/'06_metric_recalculation/v2';SHY=R/'07_shy_reconstruction/v2'
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(n,base=D,**kw):return pd.read_csv(base/(n+'.csv.gz'),low_memory=False,**kw)
def main():
 checks=[]
 def ck(name,value,detail=''):
  checks.append(dict(check=name,passed=bool(value),detail=str(detail)))
 venue=pd.read_csv(R/'02_venue_repair/venue_reconstructed.csv')
 allowed=set(venue.game_pk);a=read('pitcher_appearances');e=read('pitcher_appearance_events');c=read('pitcher_appearance_context');o=read('pitcher_appearance_outcomes');bf=read('batters_faced_definitions')
 ck('venue id complete and unique',len(venue)==2069 and venue.game_pk.is_unique and venue.venue_id.notna().all() and not venue.conflict.any())
 ck('split fixed',venue.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364})
 ck('appearance keys',a.appearance_id.is_unique and len(a)==17577 and set(a.game_pk)==allowed)
 ck('entry matches registry',set(c.appearance_id)==set(a.appearance_id))
 ck('event keys',e.event_id.is_unique and not e.duplicated(['game_pk','event_order']).any())
 ck('event scope',set(e.game_pk)==allowed)
 q=read('official_nonappearance_registry');orphan=e.loc[~e.appearance_id.isin(a.appearance_id)]
 ck('administrative nonappearance separate',set(orphan.appearance_id)<=set(q.appearance_id) and not orphan.is_physical_pitch.any() and not orphan.pa_terminal.any(),len(orphan))
 ck('official BF attribution',bf.scoring_rule_difference.eq(0).all(),len(bf))
 comp=read('official_boxscore_comparison');ck('official bf/outs/pitches',comp.status.eq('match').all(),comp.groupby('metric').status.value_counts().to_dict())
 ck('event out monotonic',e.outs_after.ge(e.outs_before).all(),int(e.outs_after.lt(e.outs_before).sum()))
 ck('no runner-only PA',not e.loc[e.pa_terminal,'pa_result'].str.contains('caught_stealing|pickoff|other_out|wild_pitch|stolen_base',na=False).any())
 olde=read('pitcher_appearance_events',OLD)
 ck('event count preserved',set(olde.event_id)==set(e.event_id),len(e))
 olda=read('pitcher_appearances',OLD)
 exclusion=olda.loc[~olda.appearance_id.isin(a.appearance_id)]
 exclusion.to_csv(R/'04_appearance_repair'/'nonappearance_excluded.csv',index=False)
 oldbf=read('official_record_mismatches',OLD)
 bad=oldbf.loc[oldbf.metric.eq('battersFaced')&oldbf.status.eq('mismatch')].merge(bf,on=['appearance_id','game_pk'],validate='one_to_one')
 ck('422 original BF mismatches repaired',len(bad)==422 and bad.scoring_rule_difference.eq(0).all())
 bad.to_csv(R/'03_batters_faced_repair'/'original_422_reconciliation.csv',index=False)
 # Identify the corrected runner-only and split-count-walk sources from actual event keys.
 terminal=e.loc[e.pa_terminal].copy();attr=terminal.loc[terminal.official_bf_attributed_appearance_id.ne(terminal.appearance_id)]
 attr.to_csv(R/'03_batters_faced_repair'/'scoring_rule_walk_attribution.csv',index=False)
 ck('attributed walk only',attr.pa_result.eq('walk').all(),len(attr))
 runner=e.loc[e.play_terminal&~e.pa_terminal]
 runner.to_csv(R/'03_batters_faced_repair'/'runner_only_terminal_plays.csv.gz',index=False)
 for name in ['pitcher_previous_attack_event_map','pitcher_pre_entry_defense_event_map']:
  l=read(name).merge(c[['appearance_id','entry_event_order','previous_attack_end_order']],on='appearance_id',validate='many_to_one')
  ck(name+' prior',l.event_order.lt(l.entry_event_order).all(),len(l))
  ck(name+' boundary',(l.event_order.le(l.previous_attack_end_order) if name.startswith('pitcher_previous') else l.event_order.gt(l.previous_attack_end_order)).all())
  ck(name+' unique key',not l.duplicated(['appearance_id','event_id']).any())
 # Compare PA RE24 old and independent with the boundary identified by corrected completed PA.
 metric=pd.concat([pd.read_csv(MET/f'independent_existing_{s}_PA_metrics.csv.gz') for s in ['train','validation']],ignore_index=True)
 compare=terminal[['game_pk','at_bat_number','attack_RE24_pa']].merge(metric[['game_pk','at_bat_number','RE24']],on=['game_pk','at_bat_number'],validate='one_to_one')
 both=compare.attack_RE24_pa.notna()&compare.RE24.notna();diff=compare.attack_RE24_pa-compare.RE24
 re24=dict(rows=len(compare),both=int(both.sum()),mismatch=int(diff.abs().gt(1e-10).sum()),max_abs=float(diff.abs().max()),missing_one=int((compare.attack_RE24_pa.isna()!=compare.RE24.isna()).sum()))
 ck('PA RE24 independent arithmetic match',re24['mismatch']==0,re24)
 pd.DataFrame([re24]).to_csv(MET/'RE24_PA_independent_comparison.csv',index=False)
 em=pd.read_csv(MET/'event_metrics_recalculated.csv.gz')
 # Exact telescoping only under adjacent observed values. Record coverage, gaps and arithmetic.
 em=em.sort_values(['game_pk','event_order'])
 records=[]
 for half,d in em.groupby('half_id'):
  re=d.event_RE24.notna().all() and np.allclose(d.event_RE_before.iloc[1:],d.event_RE_after.iloc[:-1],atol=1e-10)
  we=d.WPA_independent.notna().all() and np.allclose(d.home_WE_before.iloc[1:],d.home_WE_after.iloc[:-1],atol=1e-10)
  records.append({'half_id':half,'events':len(d),'RE_contiguous':re,'WE_contiguous':we,'RE24_sum':d.event_RE24.sum(min_count=len(d)),'RE_change':d.event_RE_after.iloc[-1]-d.event_RE_before.iloc[0],'WPA_sum':d.WPA_independent.sum(min_count=len(d)),'WE_change':d.home_WE_after.iloc[-1]-d.home_WE_before.iloc[0]})
 tel=pd.DataFrame(records)
 runs=e.groupby('half_id').runs_scored.sum();tel['runs']=tel.half_id.map(runs)
 tel['RE_error']=tel.RE24_sum-tel.runs-tel.RE_change;tel['WE_error']=tel.WPA_sum-tel.WE_change
 tel.to_csv(MET/'half_telescope_audit.csv.gz',index=False)
 ck('RE24 telescope on fully observed contiguous series',tel.loc[tel.RE_contiguous,'RE_error'].abs().le(1e-8).all(),int(tel.RE_contiguous.sum()))
 ck('WPA telescope on fully observed contiguous series',tel.loc[tel.WE_contiguous,'WE_error'].abs().le(1e-8).all(),int(tel.WE_contiguous.sum()))
 for s in ['train','validation']:
  for kind in ['history','future']:
   z=pd.read_csv(SHY/f'{s}_{kind}_rebuild_comparison.csv')
   ck(s+' '+kind+' rebuilt agrees',z.different.eq(0).all(),len(z))
  pa=pd.read_csv(SHY/f'{s}_PA_state.csv.gz')
  ck(s+' PA venue complete',pa.venue_id.notna().all(),len(pa))
 # Validate fixed originals by stored physical hashes, no parsing of heldout content.
 for path,manifest in [(OLD,'dataset_manifest.json'),(REVIEW,'artifact_hashes.json')]:
  for name,digest in json.loads((path/manifest).read_text()).items():
   ck('protected '+path.name+'/'+name,sha(path/name)==digest)
 oldcounts=pd.read_csv(OLD/'dataset_counts.csv')
 inventory=[]
 for row in oldcounts.itertuples():
  table=read(row.table)
  inventory.append(dict(table=row.table,old_rows=row.rows,new_rows=len(table),old_columns=row.columns,new_columns=len(table.columns),scope='reconstructed',source=str(D/(row.table+'.csv.gz'))))
 pd.DataFrame(inventory).to_csv(A/'reconstruction_table_counts.csv',index=False)
 # Inventory prior 391 specifications and explicit remaining affected models.
 reg=pd.read_csv('output/phase_k_m_indicator_validation_20261216/K_series_registry.csv')
 specs=pd.read_csv('output/phase_k_r2_estimation_review_20261218/representative_specifications.csv')
 # S0 at PA origin unchanged; NOW S0 sensitivity may have a corrected per-pitch outs field.
 reg['impact']=np.where(reg.s.isin(['S2','S3','NOW'])|reg.scope.eq('NOW'),'refit_or_reassess_required','unchanged_PA_S0_features_and_targets')
 reg['R2_representative']=reg.series_id.isin(specs.series_id)
 reg.to_csv(R/'11_impact_analysis'/'K391_impact.csv',index=False)
 pd.DataFrame(checks).to_csv(A/'independent_checks.csv',index=False)
 status=dict(checks=len(checks),failed=sum(not x['passed'] for x in checks),venue_games=len(venue),appearances=len(a),events=len(e),official_BF_match=int(bf.scoring_rule_difference.eq(0).sum()),official_outs_match=int(comp.loc[comp.metric.eq('outs'),'status'].eq('match').sum()),official_pitches_match=int(comp.loc[comp.metric.eq('numberOfPitches'),'status'].eq('match').sum()),nonappearance=len(q),terminal_PA=int(e.pa_terminal.sum()),re24=re24,RE_telescope_halves=int(tel.RE_contiguous.sum()),WE_telescope_halves=int(tel.WE_contiguous.sum()),old_391_affected=int(reg.impact.eq('refit_or_reassess_required').sum()),final360_content_reads=0)
 (A/'audit_base.json').write_text(json.dumps(status,indent=2))
 print(json.dumps(status,indent=2))
if __name__=='__main__':main()
