"""Check finite modeled predictions and decompose the lost legacy history slots."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from phase_kn3_data import save


def audit(out,repeat=None):
    items=[]
    def row(test,scope,detail,ok):
        items.append(dict(test=test,scope=scope,detail=detail,passed=bool(ok)))
    pred=pd.read_csv(out/'forward_predictions.csv.gz')
    for c in pred.columns[3:]:
        nonempty=pred[c].dropna()
        rows=len(nonempty)
        finite=np.isfinite(nonempty).all()
        if c.endswith('runs-h1-M2') or c.endswith('runs-h1-M4'):
            bounded=nonempty.gt(0).all()
        else:
            bounded=nonempty.between(0,1,inclusive='neither').all()
        row(c,'predictions',f'finite within support: {rows}; blank (ineligible or pre-evaluation): {len(pred)-rows}',finite and bounded)
    if repeat:
        names=['prediction_differences','prediction_performance','clock_opportunities','calibration','kn2_reproduction',
               'kn2_recomputed_baseline','pitcher_change_counts','kn2_flow','censoring']
        for name in names:
            p=pd.read_csv(out/(name+'.csv'))
            q=pd.read_csv(repeat/(name+'.csv'))
            row(name,'rerun','identical values and keys',p.equals(q))
    r=pd.read_csv(out/'PA_clocks.csv.gz',usecols=['game_pk','half_inning_index','half_inning_pa_index','at_bat_number','block',
                                                'outs_after','origin_ok','eligible','U','T01_U5'])
    target=r.origin_ok&r.block.ge(3)&r.outs_after.between(0,2)
    g=r.groupby(['game_pk','half_inning_index'],sort=False)
    full_list=pd.Series(True,index=r.index)
    known_U=pd.Series(True,index=r.index)
    clean_outcomes=pd.Series(True,index=r.index)
    for h in range(5):
        full_list&=r.half_inning_pa_index.sub(g.half_inning_pa_index.shift(h)).eq(h)&r.at_bat_number.sub(g.at_bat_number.shift(h)).eq(h)
        known_U&=g.U.shift(h).notna()
        clean_outcomes&=g.eligible.shift(h).eq(True)
    components=[
        ('eligible_start_before_3_outs',target),
        ('missing_prior_slots_or_gap',target&~full_list),
        ('all_five_slots_but_some_outcomes_ineligible',target&full_list&~clean_outcomes),
        ('all_five_slots_eligible_but_some_prior_U_missing',target&full_list&clean_outcomes&~known_U),
        ('all_five_slots_known_U',target&full_list&known_U),
    ]
    save(out,'kn2_history_loss_detail',[dict(reason=k,n=int(mask.sum()),games=r.loc[mask,'game_pk'].nunique()) for k,mask in components])
    row('legacy history decomposition','K-N2','reconstructed exact five consecutive opportunities',bool((target&full_list&known_U).equals(target&r.T01_U5.notna())))
    save(out,'numerical_audit',items)
    if not all(item['passed'] for item in items):
        raise ValueError('Review numerical audit.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--repeat',type=Path)
    a=p.parse_args()
    audit(a.out,a.repeat)
