"""Independently validate saved Phase F outputs without loading held-out Y."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from comparison import bh_adjust


def validate_saved(output):
    output=Path(output)
    def load(name):return pd.read_csv(output/(name+'.csv'))
    checks=[]
    def check(name,passed):checks.append(dict(check=name,passed=bool(passed)))
    plans=load('f_hypothesis_analysis_plan');raw=load('f_hypothesis_unadjusted_results');adjusted=load('f_hypothesis_adjusted_results');primary=load('f_hypothesis_uncertainty')
    for name,f in [('plan',plans),('raw',raw),('primary',primary)]:
        check(name+'_36_unique',f.hypothesis_id.nunique()==36 and len(f)==36 and not f.hypothesis_id.duplicated().any())
    check('comparison_counts_do_not_increase',(adjusted.n_A.le(adjusted.n_A_before)&adjusted.n_B.le(adjusted.n_B_before)).all())
    check('CIs_match_SE',np.allclose(primary.ci_low,primary.effect-1.96*primary.se,equal_nan=True,atol=1e-10) and np.allclose(primary.ci_high,primary.effect+1.96*primary.se,equal_nan=True,atol=1e-10))
    check('BH_reproduced',np.allclose(bh_adjust(primary.p_value.where(primary.status.eq('estimated'))),primary.q_value,equal_nan=True,atol=1e-10))
    check('estimated_minimum_samples',(primary.loc[primary.status.eq('estimated'),['n_A','n_B']].ge(30).all().all() and primary.loc[primary.status.eq('estimated'),'n_games'].ge(20).all()))
    games=load('f_analysis_games');check('training_games_only',len(games)==1705 and games.game_pk.is_unique and games.dataset_split.eq('train').all())
    settings=json.loads((output/'f_analysis_settings.json').read_text())
    check('no_test_or_validation_outcome_exploration',not settings['test_outcomes_used'] and not settings['validation_outcomes_used'])
    manifest=load('f_dataset_manifest');check('only_train_analysis_partitions',manifest.partition.eq('train').all())
    balance=load('f_hypothesis_balance_diagnostics');check('balance_saved',set(primary.hypothesis_id)<=set(balance.hypothesis_id))
    exact=balance[balance.method.eq('standardized')&balance.covariate.str.match(r'^(inning|margin|outs|base|side=)')]
    check('exact_covariate_weighted_balance',exact.SMD_after.dropna().abs().le(1e-8).all())
    horizon=load('f_horizon_exploration');check('horizons_one_through_five',set(horizon.horizon)==set(range(1,6)))
    check('fixed_anchor_counts',horizon.groupby(['history','cohort']).n_anchor.nunique().le(1).all())
    metadata=plans[['hypothesis_id','outcome_unit']].merge(primary,on='hypothesis_id',validate='one_to_one')
    check('probability_difference_units',metadata.loc[metadata.outcome_unit.eq('probability'),'effect'].dropna().between(-1,1).all())
    check('count_and_run_units_separated',all((output/'figures/hypotheses'/('forest_'+unit+'.svg')).exists() for unit in ['probability','runs','count']))
    check('all_36_figures_saved',all((output/'figures/hypotheses'/f'H{n:02d}.png').exists() for n in range(1,37)))
    check('pipeline_audit_passed',load('f_validation_summary').passed.all())
    pd.DataFrame(checks).to_csv(output/'f_saved_output_validation.csv',index=False)
    failed=[r for r in checks if not r['passed']]
    if failed:raise ValueError(failed)
    return checks
