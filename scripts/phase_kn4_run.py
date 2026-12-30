"""Execute K-N4 inside the fixed 2026 training partition."""
import argparse
import json
from pathlib import Path

import pandas as pd
from scipy.stats import norm

from phase_kn2_analysis import adjust
from phase_kn3_data import save
from phase_kn4_data import prepare
from phase_kn4_episodes import build_episodes, evaluate, kn3_reference
from phase_kn4_compare import pending,prediction,registries
from phase_kn4_stats import synthetic


def execute(repo,out,config):
    design=json.loads(config.read_text())
    if design['version']!='K-N4-v1' or design['scope']!='2026 physically separated 1705 train games':
        raise ValueError('Design mismatch')
    out.mkdir(parents=True)
    (out/'design.json').write_bytes(config.read_bytes())
    f,half,event,root=prepare(repo,out)
    kn3_reference(f,root,out)
    volumes=build_episodes(f,half,out)
    rows,follow=evaluate(f,half,volumes,out)
    rows.extend(pending(f,half,volumes,out))
    rows.extend(prediction(f,volumes,follow,out))
    groups={r['family'] for r in rows}
    actual={r['spec'] for r in rows if r['family']=='primary'}
    if actual!=set(design['primary_family']):
        raise ValueError('Unexpected primary comparisons.')
    for group in sorted(groups):
        a=[r for r in rows if r['family']==group]
        adjust(a,'Holm' if group=='primary' else 'BH',planned=len(a))
    table=pd.DataFrame(rows)
    save(out,'all_comparisons',table)
    save(out,'multiplicity',table.reindex(columns=['spec','family','status','p','q','correction','family_size']))
    save(out,'support_ess',table.reindex(columns=['spec','status','n','games','batters','pitchers','observed_E','observed_C','E','C',
                                               'ess_E','ess_C','cells','max_weight_E','max_weight_C','p99_weight_E','p99_weight_C','mde80','absolute_differences_ruled_out']))
    for name in ('support','escape','concede'):
        save(out,name+'_results',table[table.spec.str.startswith(name+'-')])
    for name,families in [('surprise_results',['dose']),('persistence_results',['horizons','common_horizon']),
                          ('internal_evaluation',['internal_discovery']),('sensitivity_results',['adjusted','actor_sensitivity','pre_state','common_action_and_result','within_pitcher_change'])]:
        save(out,name,table[table.family.isin(families)])
    registries(repo,out,rows)
    sim=synthetic(nrep=400)
    save(out,'synthetic_trials',sim)
    smry=[]
    for name,s in sim.groupby('scenario'):
        ok=s.status.eq('estimated')
        n=int(ok.sum())
        x=int(s.loc[ok,'rejects_null'].sum())
        z=norm.ppf(.975)
        ceiling=((x+z*z/2)+z*((x*(1-x/n)+z*z/4)**.5))/(n+z*z) if n else None
        smry.append(dict(scenario=name,reps=len(s),estimable=n,rejects=x,reject_rate=x/n if n else None,
                         wilson95_upper=ceiling,cover=s.loc[ok,'covers_truth'].mean(),mean=s.loc[ok,'effect'].mean()))
    save(out,'synthetic_calibration',smry)
    events=volumes['concede']
    more=[
        ('run_support_1',volumes['support'].completed_origin&volumes['support'].dose_runs.eq(1)),
        ('run_support_2_plus',volumes['support'].completed_origin&volumes['support'].dose_runs.ge(2)),
        ('run_support_0',volumes['support'].completed_origin&volumes['support'].dose_runs.eq(0)),
        ('no_run_risp_escape',volumes['escape'].completed_origin&volumes['escape'].risp&volumes['escape'].dose_runs.eq(0)),
        ('bases_loaded_escape',volumes['escape'].completed_origin&volumes['escape'].loaded&volumes['escape'].dose_runs.eq(0)),
        ('clean_3_up_3_down',volumes['escape'].completed_origin&volumes['escape'].clean_three),
        ('close_concede',events.completed_origin&events.dose_runs.gt(0)),
        ('close_concede_go_ahead',events.completed_origin&events.go_ahead),
        ('close_concede_hr',events.completed_origin&events.dose_runs.gt(0)&events.hit_hr),
    ]
    save(out,'event_counts',[dict(event=label,n=int(mask.sum())) for label,mask in more])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--config',type=Path,required=True)
    args=p.parse_args()
    execute(args.repo,args.out,args.config)
