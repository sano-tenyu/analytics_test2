"""Read explicit aggregate allowlists, build evidence joins and prepare review materials."""
import argparse
import json
from pathlib import Path
import re
import shutil

import numpy as np
import pandas as pd
from scipy.stats import norm,t

from phase_kn3_data import save
from phase_kn4c_input import K2,K3,K4,hash_file

AUDIT_NAMES=['K-N5_pre_independent_audit.md','K-N5_pre_Codex_correction_instructions.md',
             'K-N5_audit_missing_materials.md','K-N5_audit_source_inventory.md']+[
             f'K-N5_audit_CSV_addendum_{i:02}.md' for i in range(1,4)]
SAFE={
 K4:'all_comparisons multiplicity support_ess minimum_detectable_difference integrated_hypotheses legacy_specifications old_new_links pending_hypotheses source_access inputs folds event_quality input_quality kn3_direction_replay covariate_balance coverage opportunity_flow surprise_results persistence_results prediction_metrics prediction_timing condition_discovery frozen_conditions internal_evaluation synthetic_calibration numerical_audit warning_audit runtime confirmation_candidates unresolved support_results escape_results concede_results additional_sensitivities location_measure_qc action_outcome_comparison spillover_routes'.split(),
 K3:'all_comparisons effect_estimates calibration reliability surprise_distribution prediction_differences reach_probability_histogram censoring clock_opportunities event_pitch_quality fixed_training_timing hypothesis_update'.split(),
 K2:'baseline_metrics reliability training_timing history_prediction_comparison association_and_behavior input_quality folds hypothesis_update'.split(),
}
MAPPINGS={
 'IC01':('KN4-ESCAPE','G-H06','binary escape vs independently confirmed clean half, next offense first physical Swing','hold official full event and physical-pitch evidence'),
 'IC02a':('KN3-DEF-OFF','G-H08','same defending team prior five complete U, h1 Swing','candidate; same PA order and forward p required'),
 'IC02b':('KN4-ESCAPE','G-H08','prior half complete U, h1 Swing; missing guard and cell support','candidate; same exposure differs from IC02a'),
 'IC03':('ACT-01-first_swing','G-H08','prior offense history and following batter first physical Swing','conditional; no rerun this phase'),
 'IC04':('KN3-DEF-OFF','G-H01','defense history and reach/next-half scoring separately','secondary; reach is not same endpoint'),
 'IC05':('KN3-T03-TIME','G-H10','h1/3/5 fixed clock, common origin; h5 not imputed','hold precision and censoring'),
 'IC06':('KN4-ESCAPE',None,'prior actual runs allowed, next first-Swing; separate from U','candidate; measure prior-half ending score'),
 'IC07':('F21',None,'original F21 reach/strikeout denominator as defined in F, no velocity proxy','conditional; verify original grouping and follow-up denominator'),
 'A05-03':('A05',None,'terminal single out, same pitcher and half, two consecutive complete PA','formal hold exact terminal/event ancestry'),
 'A06-04':('A06','G-H06','actual continued pitcher starts next defense; official complete half','formal hold; G-H06 next offense is different'),
}


def source_audit(repo,out,audit_dir):
    items=[]
    for name in AUDIT_NAMES:
        p=audit_dir/name
        contents=p.read_text()
        items.append(dict(file=name,path=p,sha256=hash_file(p),bytes=p.stat().st_size,lines=len(contents.splitlines()),
                          version='2026-12-30 JST',precedence='addendum 03 > 02 > 01 > initial for updated status'))
    save(out,'audit_source_documents',items)
    inv=(audit_dir/'K-N5_audit_source_inventory.md').read_text()
    rows=[]
    for path,n,d in re.findall(r'^\| ([^|]+?) \| (\d+) \| `([a-f0-9]{64})` \|$',inv,re.M):
        rel=Path(path)
        if rel.is_absolute() or '..' in rel.parts or rel.parts[0]=='output':
            raise ValueError('Independent inventory unexpectedly references study data.')
        q=repo/rel
        exists=q.is_file()
        rows.append(dict(path=path,registered_sha256=d,registered_bytes=int(n),present=exists,
                         matched=exists and q.stat().st_size==int(n) and hash_file(q)==d))
    save(out,'independent_inventory_check',rows)


def package(repo,out):
    deliver=out/'review_aggregate_bundle'
    deliver.mkdir()
    records=[]
    for name,files in SAFE.items():
        manifest=pd.read_csv(repo/name/'artifact_manifest.csv').set_index('path')
        target=deliver/Path(name).name
        target.mkdir()
        for f in files:
            rel=name+'/'+f+'.csv'
            p=repo/rel
            declared=manifest.loc[rel]
            actual=hash_file(p)
            if actual!=declared.sha256 or int(declared.bytes)!=p.stat().st_size:
                raise ValueError(f'Previous aggregate integrity error: {rel}')
            # Copy existing aggregate bytes only. No archive individual records, models or paths to protected data.
            with p.open('rb') as a,(target/p.name).open('xb') as b:
                shutil.copyfileobj(a,b)
            records.append(dict(group=Path(name).name,path=rel,bytes=p.stat().st_size,sha256=actual,
                                access='2026 training aggregate or version metadata',copies=1))
    save(out,'data_provenance',records)
    save(deliver,'verified_aggregate_manifest',records)


def annual(repo,out):
    p=repo/'output/phase_k_n1_retrosheet_run01/qa/use_history_by_year_hypothesis.csv'
    h=pd.read_csv(p,usecols=['id','year','history_code','research_use','reference_model_use','other_workspace_history','independence','source'])
    h['third_party_blind_history_verified']=False
    h['classification']='unknown; not declared unused'
    h['gemini_reported']='submitted G audited report says 2022–25 were not used in that run; no whole-workspace ledger'
    h['confirmation_open']=False
    save(out,'annual_data_usage_registry',h)
    save(out,'velocity_lineage_audit',[
        dict(source='old core',trace='build_supplement.py:236–248; includes WE tails, role/state and old eligibility',decision='legacy replay only; no claim of strict lineage'),
        dict(source='old S and eligible_pa_outcome_analysis',trace='phase_kn2_input.py:85–90; not used to gate clean p reference',decision='tracked legacy only'),
        dict(source='strict re-fit',trace='explicit PA, actor ID, state, outcome, innings, score and dated prior reach; no old core',decision='velocity, pitch-type and WE excluded'),
        dict(source='roles and workload',trace='opening defender ID and count of B/S/X excluding AUTO, BF row count',decision='no pitch-speed threshold'),
        dict(source='vendor pitch type',trace='vendor classifier training provenance cannot exclude velocity',decision='historical label; deliberately not passed to correction analysis'),
        dict(source='target batting reach and swing',trace='terminal class and actual physical first description',decision='no velocity condition; provenance audit scoped to sealed pipelines'),
    ])


def gemini(repo,out):
    g=repo.parent/'analytics_gemini'
    comp=pd.read_csv(g/'output/G_Codex_Comparison_Table_20261230_v1.csv')
    rows=[]
    relation=['mixed published history exposure, outcome concordance only','different adjusted legacy p reconstructed by GroupKFold',
              'different intervention definition, observational','same direction for binary point estimate; different control/folds/target eligibility',
              'RE24 per raw mean-run unit; not 0.1 U', 'different half-inning history clock', 'Gemini exploratory; no transport to later PA',
              'method robustness on same development games']
    for (i,row),tag in zip(comp.iterrows(),relation):
        data=row.to_dict()
        data.update(local_version='20261230 v1',relation=tag,independent_replication=False)
        rows.append(data)
    save(out,'gemini_codex_comparison',rows)
    relevant=['output/G_Handoff_Submission_20261230_v1.md','output/G_Codex_Comparison_Table_20261230_v1.csv',
              'output/G_Empirical_Results_2026train_v1.md','output/G_Data_Audit_Report_v1.md',
              'output/G_Simulation_Results_v1.md','output/G_Checklist_v2.md','handoff/PROJECT_STATE.md',
              'output/g_stat_metrics_2026train_v1.json','output/g_dl_reach_2026train_v1.json',
              'src/g_emp/statistical.py','src/g_emp/dl_vector.py','src/g_emp/features.py']
    rows=[]
    for name in relevant:
        p=g/name
        rows.append(dict(path=name,bytes=p.stat().st_size,sha256=hash_file(p),local_reference=True,
                         scope='local aggregate or source; no experiment rerun'))
    save(out,'gemini_source_trace',rows)


def classify(spec):
    if 'support' in spec:
        return 'KN4-SUPPORT'
    if 'concede' in spec:
        return 'KN4-CONCEDE'
    if 'A05' in spec:
        return 'A05'
    if 'A06' in spec:
        return 'A06'
    if 'A01' in spec:
        return 'A01'
    if 'defense_to_offense' in spec or 'opponent_to_offense' in spec or 'five_U' in spec:
        return 'KN3-DEF-OFF'
    if any(key in spec for key in ('escape','partial','half_runs','half_average','all_actual','all_eligible','minimum_3','outcome_adjustment','inherited_core','attributed_initial')):
        return 'KN4-ESCAPE'
    if 'repeat' in spec or 'teammate' in spec or 'lowprob' in spec:
        return 'ACT-01-first_swing'
    if 'pitcher' in spec or 'official-change' in spec or 'relief' in spec:
        return 'KN3-RELIEF'
    if 'batter' in spec:
        return 'KN3-BATTER'
    if 'T03' in spec or 'T02' in spec or 'T01' in spec or 'T05' in spec or 'T06' in spec:
        return 'TEAM-01'
    return 'HST-01'


def integrated(repo,out):
    previous=pd.read_csv(repo/K4/'integrated_hypotheses.csv')
    lineages=pd.read_csv(repo/K4/'legacy_specifications.csv')
    oldlinks=pd.read_csv(repo/K4/'old_new_links.csv')
    if len(previous)!=142 or len(lineages)!=87 or len(oldlinks)!=189:
        raise ValueError('Archive cardinality changed')
    save(out,'hypothesis_master',previous.assign(master_id=previous.registry+':'+previous.hypothesis_id))
    save(out,'legacy_specifications',lineages)
    save(out,'old_new_links',oldlinks)
    all_results=[];analysis=[];evidence=[];links=[]
    for rel,path,frame in [
        (K3+'/all_comparisons.csv',repo/K3/'all_comparisons.csv',pd.read_csv(repo/K3/'all_comparisons.csv')),
        (K4+'/all_comparisons.csv',repo/K4/'all_comparisons.csv',pd.read_csv(repo/K4/'all_comparisons.csv')),
        ('corrected_comparisons.csv',out/'corrected_comparisons.csv',pd.read_csv(out/'corrected_comparisons.csv')),
        ('persistence_by_clock.csv',out/'persistence_by_clock.csv',pd.read_csv(out/'persistence_by_clock.csv')),
    ]:
        stage='KN3' if rel.startswith(K3) else 'KN4' if rel.startswith(K4) else 'KN4C'
        for i,r in enumerate(frame.to_dict('records'),2):
            key=f'{stage}/{Path(rel).stem}/{r["spec"]}/{r.get("variant","main")}'
            result=f'{stage}:{Path(rel).stem}:{i}'
            if 'mirror' in str(r) or r['spec'].startswith('opponent_to_offense'):
                kind='mirror comparison'
            else:
                kind='correction sensitivity' if stage=='KN4C' else 'same-train exploratory result'
            clock=r.get('clock')
            if pd.isna(clock):
                clock='T08' if any(x in r['spec'] for x in ['escape','defense_to_offense','opponent_to_offense','half_average']) else 'see original design'
            analysis.append(dict(spec_id=key,source_spec=r['spec'],endpoint=r.get('endpoint'),clock=clock,
                                 evaluation='physical 2026 train/B3–B5 unless source records a distinct block',
                                 family=r.get('family'),method=r.get('method',r.get('inference')),variant=r.get('variant'),
                                 contrast='exact state/continuous sensitivity as identified by source spec'))
            all_results.append(dict(result_id=result,spec_id=key,source=rel,csv_row=i,version=stage,**r))
            hyp=classify(r['spec'])
            links.append(dict(hypothesis_id=hyp,spec_id=key,result_id=result,relation='method or endpoint source'))
            if stage=='KN4' and r['spec'] in ('escape-dose-surprise-all-first_swing','escape-dose-dose_runs-all-first_swing'):
                links.append(dict(hypothesis_id='KN3-DEF-OFF',spec_id=key,result_id=result,relation='related exposure; different estimand'))
            evidence.append(dict(result_id=result,evidence_type=kind,independent_replication=False,source=rel,csv_row=i,
                                 observed_scope='development 2026; no confirmation results read'))
    # Label legacy variant references without converting archived inference into new evidence.
    for i,r in enumerate(lineages.to_dict('records'),2):
        spec_id=f'legacy:{i}:{r["hypothesis_id"]}'
        result=f'ARCHIVE:{i}'
        source='legacy_specifications.csv'
        analysis.append(dict(spec_id=spec_id,source_spec=r['hypothesis_id'],endpoint=r.get('Y'),clock=r.get('horizon'),
                             evaluation=r.get('population'),family='archived',method=r.get('method'),contrast=r.get('event_origin')))
        all_results.append(dict(result_id=result,spec_id=spec_id,source=source,csv_row=i,version='ARCHIVE',
                                n=r.get('n'),effect=r.get('effect'),ci_low=r.get('ci_low'),ci_high=r.get('ci_high'),q=r.get('q'),
                                status=r.get('assessment')))
        links.append(dict(hypothesis_id=r['hypothesis_id'],spec_id=spec_id,result_id=result,relation='archive variant'))
        evidence.append(dict(result_id=result,evidence_type='archived (not newly evaluated)',independent_replication=False,
                             source=source,csv_row=i,observed_scope=r.get('source_path')))
    save(out,'analysis_specification_master',pd.DataFrame(analysis).drop_duplicates('spec_id'))
    save(out,'analysis_result_master',all_results)
    save(out,'hypothesis_result_links',links)
    save(out,'evidence_registry',evidence)
    save(out,'unified_confirmation_candidates',[
        dict(candidate_id=i,parent_codex=a,parent_gemini=b,spec=c,current_status=d,preparation='B',opening='C',
             target_population='physically isolated unseen seasons; never pool years solely for n',
             adjustment='pre-registered state, prior skills/workload, explicit start/post state',
             family='candidate draft; researcher locks before unseal; Holm with distinct exposure IDs',
             direction='two-sided with directional expectations; no effect selected by development significance',
             missing='unknown/censored remain missing; no implicit zero',
             min_difference='researcher decision; 1/2/3/5 pp sensitivity only',
             sufficient_condition='blind QA, date partition, under-use review, inference calibration, support/ESS, approval, independent re-audit')
        for i,(a,b,c,d) in MAPPINGS.items()])
    # Compare F originals using an existing safe aggregate, and preserve J linked scales.
    base=(repo/K4).resolve().parent
    F=base/'eda_hypothesis_build_20261204/f_hypothesis_uncertainty.csv'
    subt=pd.read_csv(F,usecols=['hypothesis_id','method','n_A','n_B','effect','ci_low','ci_high','q_value','classification']).query("method=='standardized'").copy()
    subt['F_id']=subt.hypothesis_id.map(lambda v:f'F{int(v):02}')
    J=base/'phase_j_temporal_intervention_behavior_20261216/J4_36_hypotheses_correspondence.csv'
    oldf=lineages[lineages.phase.eq('F')]
    merged=subt.merge(oldf,left_on='F_id',right_on='hypothesis_id',suffixes=('','_legacy'),validate='one_to_one')
    for a,b in [('effect','effect_legacy'),('ci_low','ci_low_legacy'),('ci_high','ci_high_legacy'),('q_value','q')]:
        if not np.allclose(merged[a],merged[b],equal_nan=True,atol=1e-8):
            raise ValueError('Original F safe aggregate disagrees: '+a)
    save(out,'legacy_f_recheck',merged[['F_id','n_A','n_B','effect','ci_low','ci_high','q_value','classification','later_check','source_path','source_location']])
    tab=pd.read_csv(J)
    save(out,'prior_J_crosswalk_aggregate',tab)


def power(repo,out):
    before=pd.read_csv(repo/K4/'minimum_detectable_difference.csv')
    variable=before.units.eq('pp')
    fields=[c for c in before if c.startswith('ratio_needed_')]
    count=int(before.loc[~variable,fields].notna().sum().sum())
    before.loc[~variable,fields]=np.nan
    if count!=32:
        raise ValueError('Unexpected unit mismatch count')
    save(out,'minimum_detectable_difference_corrected',before)
    revised=pd.read_csv(out/'corrected_comparisons.csv')
    fixed=pd.read_csv(out/'persistence_by_clock.csv')
    fixed.loc[fixed.status.eq('estimated'),'inference']='additive'
    fixed['variant']='clock_specific'
    references=pd.concat([revised,fixed],ignore_index=True)
    spec_set=['known_all_actual-first_swing','known_all_actual-reach','half_runs_supported-first_swing',
              'escape-A-h1-first_swing','old_partial-first_swing','full_five_common-first_swing','escape-T01-h3-first_swing',
              'escape-T01-h5-first_swing','concede-T01-h3-zone_rate','concede-T01-h5-zone_rate']
    selected=references[references.spec.isin(spec_set)&(
              references.inference.eq('additive')|references.variant.isin(['legacy_replay','full_official_strict']))]
    quantities=[]
    for row in selected.itertuples(index=False):
        for family in (1,6,8):
            for effect in (1,2,3,5):
                for year_yield in (.50,.75,1.0):
                    for v in (1.0,1.5):
                        c=t.isf(.05/(2*family),row.df) if np.isfinite(row.df) and row.df>0 else np.nan
                        mde=(c+norm.ppf(.8))*row.se
                        trial=1036*(mde/effect)**2*v/year_yield if np.isfinite(mde) else np.nan
                        quantities.append(dict(spec=row.spec,variant=row.variant,unit='pp',target=effect,family=family,
                          multiplicity='Bonferroni lower per-test alpha for planning',yield_ratio=year_yield,variance_ratio=v,
                          baseline_games=1036,observed_n=row.n,mde=mde,equivalent_games=trial,
                          status='analytic sensitivity; not eligibility or validated power' if np.isfinite(trial) else 'hold estimate'))
    quantities.extend(dict(spec=k,variant='formal',unit='pp',status='hold: official coverage, equivalence and support insufficient')
                      for k in ('A05-03','A06-04'))
    save(out,'sample_size_corrected',quantities)


def main(repo,out,audits):
    source_audit(repo,out,audits)
    package(repo,out)
    annual(repo,out)
    gemini(repo,out)
    integrated(repo,out)
    power(repo,out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--audits',type=Path,required=True)
    a=p.parse_args()
    main(a.repo,a.out,a.audits)
