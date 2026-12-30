"""Execute registered study on physically sealed 2026 training games."""
import argparse
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn

from phase_kn2_analysis import adjust
from phase_kn2_models import matrix
from phase_kn3_data import CLOCKS, intake, history, kn2_audit, save
from phase_kn3_models import calibration, model_comparison, opportunities
from phase_kn3_relationships import associations, changes, event_ledgers


def run(repo, out, design):
    specification = json.loads(design.read_text())
    if specification['version'] != 'K-N3-v1' or specification['source_games'] != 1705:
        raise ValueError('Wrong design.')
    out.mkdir(parents=True)
    with (out/'analysis_design.json').open('xb') as f:
        f.write(design.read_bytes())
    base=(repo/'output/phase_k_n2_exploration_run01').resolve(strict=True).parent
    frame, _=intake(repo,base,out)
    kn2_audit(frame,out,repo)
    x=matrix(frame,post=True,extended=True)
    clocks={clock:history(frame,clock) for clock in CLOCKS}
    calibration(frame,out)
    opportunities(frame,out,clocks)
    sub=event_ledgers(frame,base,out)
    effects=associations(frame,out,clocks,x)
    pitcher_history=pd.DataFrame({'defense_U':clocks['T06']['means'][5]})
    effects.extend(changes(frame,out,sub,pitcher_history,matrix(frame,extended=True)))
    registry=model_comparison(frame,out,clocks,x)
    for row in registry:
        row['kind']='prediction'
    for row in effects:
        row['kind']='association'
    comparisons=registry+effects
    for family in dict.fromkeys(row['family'] for row in comparisons):
        group=[row for row in comparisons if row['family']==family]
        adjust(group,'Holm' if family=='main' else 'BH',planned=len(group))
    save(out,'all_comparisons',comparisons)
    save(out,'effect_estimates',effects)
    save(out,'prediction_differences',registry)
    export=frame[['game_pk','at_bat_number','game_date','block','game_ordinal','half_inning_index','half_inning_pa_index',
                  'batting_team','fielding_team','pitcher_stint','batter_start','pitcher_start','pitcher_end',
                  'outs_before','outs_after','runner_state_before','runner_state_after','home_score_before','away_score_before',
                  'home_score_after','away_score_after','events','eligible','origin_ok','U','p_start','unknown_edge']].copy()
    for axis,L in clocks.items():
        export[f'{axis}_U5']=L['means'][5]
        export[f'{axis}_partial_U']=L['partial']
        export[f'{axis}_partial_length']=L['length']
    export.to_csv(out/'PA_clocks.csv.gz',index=False,compression={'method':'gzip','mtime':0},mode='x')
    save(out,'runtime',[dict(python=platform.python_version(),executable=sys.executable,pandas=pd.__version__,numpy=np.__version__,
           scipy=scipy.__version__,sklearn=sklearn.__version__,seed=specification['analysis_seed'])])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--design',type=Path,required=True)
    args=p.parse_args()
    run(args.repo,args.out,args.design)
