"""K-N4 correction study, with explicit legacy versus measurement variants."""
import argparse
import json
from pathlib import Path
import platform
import traceback
import warnings

import numpy as np
import pandas as pd

from phase_kn2_analysis import adjust
from phase_kn3_data import add_clocks, save, target_index
from phase_kn4_data import add_pitch_data, episode_state
from phase_kn4_episodes import (ENDPOINTS, UNITS, at, build_episodes, comparison_frame, default_eligibility, endpoints,
                                kn3_reference, reference)
from phase_kn4_compare import pending
from phase_kn4_stats import exact
from phase_kn4c_input import K4, read_training
from phase_kn4c_measure import first_pitch_audit, half_features, histories_analysis, stricter_reach
from phase_kn4c_stats import exact_replay, intervals, residual

SCOPES=('support','escape','concede')


def compare_primary(f,half,volumes,out):
    all_rows=[]; balance=[]; diag=[]; warn=[]; clock_rows=[]; counts=[]
    allowed={'half_runs':half.runs.where(half.half_complete&half.score_valid).set_axis(half.half_id)}
    for name in SCOPES:
        d=volumes[name]
        eligible=default_eligibility(d,name)&d.block.ge(3)
        action=ENDPOINTS[name][0]
        head=endpoints(f,allowed,d.target_index,name,1)
        q=comparison_frame(d,head)
        for key in (action,'reach'):
            spec=f'{name}-A-h1-{key}'
            q['y']=head[key]
            statistics,replays,adjusted,data,validation,capture=exact_replay(q[eligible])
            all_rows.append(dict(spec=spec,variant='legacy_replay',family='primary',endpoint=key,unit='pp',**statistics))
            fixed={k:v for k,v in statistics.items() if k not in ('effect','se','df','ci_low','ci_high','p','status')}
            for variant,results in [('fixed_effect',adjusted),('matched_same_target',replays)]:
                for row in results:
                    all_rows.append(dict(spec=spec,variant=variant,endpoint=key,
                            family='adjusted' if variant=='fixed_effect' else 'variance_comparison',**fixed,**row))
            diag.extend(dict(spec=spec,**line) for line in validation)
            balance.extend(dict(spec=spec,**r) for r in data)
            for w in capture:
                warn.append(dict(spec=spec,operation='legacy exact',category=w.category.__name__,file=w.filename,line=w.lineno,message=str(w.message)))
            # Retains independently measured swing when possible; official supplemental concordance sensitivity is narrower.
            subset=eligible&at(f,d.target_index,'first_key_match').eq(True)
            if key=='reach':
                q['y']=at(f,d.target_index,'strict_Z')
                m,_,_=exact(q[eligible])
                all_rows.append(dict(spec=spec,variant='documented_outcome_gate',family='measurement_sensitivity',endpoint=key,unit='pp',**m))
            elif name=='escape':
                q['y']=head[key]
                m,_,_=exact(q[subset])
                all_rows.append(dict(spec=spec,variant='first_key_matches_supplement',family='measurement_sensitivity',endpoint=key,unit='pp',**m))
            if name=='escape':
                q['y']=head[key]
                strict=d.index.isin(half.index[half.independent_full_inventory])
                m,_,_=exact(q[eligible&strict])
                all_rows.append(dict(spec=spec,variant='full_official_strict',family='measurement_sensitivity',endpoint=key,unit='pp',**m))
        for clock,hs in [('T01',[1,2,3,5]),('T03',[1,2,3,5,10]),('T06',[1,2,3,5,10])]:
            if name=='escape' and clock=='T06':
                continue
            if name=='concede' and clock=='T03':
                continue
            follow={}
            for h in hs:
                target=d.target_index if h==1 else target_index(f,clock,h-1).reindex(d.target_index.to_numpy()).set_axis(d.index)
                in_p=at(f,target,'pitcher_start').eq(d.pitcher_id)
                in_stint=at(f,target,'pitcher_stint').eq(at(f,d.target_index,'pitcher_stint'))
                raw=target.notna()
                require=(name in ('support','concede'))
                possible=raw&in_p&in_stint if require else raw
                other=target_index(f,'T02',h-1).reindex(d.target_index.to_numpy()).set_axis(d.index) if h>1 else d.target_index
                labels=np.select([other.isna(),~raw,require&(~in_p|~in_stint)],['game_end_or_no_global_slot','clock_boundary_or_gap','changed_or_new_stint'],default='reached')
                for flag,count in pd.Series(labels[eligible]).value_counts().items():
                    counts.append(dict(origin_id=name,clock=clock,h=h,status=flag,n=int(count),origins=int(eligible.sum()),
                                       same_pitcher=require,same_stint=require,same_half=clock=='T01'))
                series={}
                panel=reference(f,target)
                a=comparison_frame(d,panel)
                for key in (action,'reach'):
                    y=at(f,target,key).where(possible)
                    a['y']=y
                    st,_,_=exact(a[eligible])
                    series[key]=(y,a.copy())
                    clock_rows.append(dict(origin_id=name,spec=f'{name}-{clock}-h{h}-{key}',clock=clock,h=h,
                         same_pitcher=require,same_stint=require,same_half=clock=='T01',origin_population='all observed at h',
                         endpoint=key,unit='pp',eligible=int(eligible.sum()),reached=int((eligible&possible).sum()),
                         result_observed=int((eligible&y.notna()).sum()),family='same_clock',**st))
                follow[h]=series
            for key in (action,'reach'):
                y1=follow[1][key][0];y3=follow[3][key][0];y5,a=follow[5][key]
                common=eligible&y1.notna()&y3.notna()&y5.notna()
                for h in (1,3,5):
                    b=follow[h][key][1]
                    s,_,_=exact(b[common])
                    clock_rows.append(dict(origin_id=name,spec=f'{name}-{clock}-common-h{h}-{key}',clock=clock,h=h,same_pitcher=require,
                         same_stint=require,same_half=clock=='T01',origin_population='common h1 h3 h5',
                         endpoint=key,unit='pp',eligible=int(eligible.sum()),reached=int(common.sum()),
                         result_observed=int(common.sum()),family='same_clock_common',**s))
                a['y']=y5-y1
                st,_,_=exact(a[common])
                clock_rows.append(dict(origin_id=name,spec=f'{name}-{clock}-common-h5-minus-h1-{key}',clock=clock,h=5,
                     same_pitcher=require,same_stint=require,same_half=clock=='T01',origin_population='paired endpoint contrast',
                     endpoint=key,unit='pp',eligible=int(eligible.sum()),reached=int(common.sum()),
                     result_observed=int(common.sum()),family='same_clock_common',**st))
    save(out,'covariate_balance_corrected',balance)
    save(out,'weighted_estimator_validation',diag)
    save(out,'censoring_and_selection',counts)
    save(out,'matrix_warning_sources',pd.DataFrame(warn,columns=['spec','operation','category','file','line','message']))
    return all_rows,clock_rows


def apply_families(rows):
    for family in set(r['family'] for r in rows):
        entries=[r for r in rows if r['family']==family and r.get('inference','additive') in ('additive','none')]
        if len(entries):
            adjust(entries,'BH' if family in ('same_clock','same_clock_common') else 'Holm',planned=len(entries))
    return rows


def run(repo,out,config):
    out.mkdir(parents=True)
    design=json.loads(config.read_text())
    f,p,e=read_training(repo,out)
    f['origin_ok']=f.eligible&f.outs_after.between(0,3)&f.runner_state_after.notna()&f.gap_post.notna()&f.pa_end_state_confirmed.astype(str).str.lower().isin(['true','1','1.0'])
    f['scored']=f.runs.gt(0).astype(float).where(f.runs.notna())
    add_clocks(f)
    legacy=f.copy()
    f,_=add_pitch_data(f,p.assign(pitch_type=pd.NA))
    f=first_pitch_audit(f,p,e,out)
    f=stricter_reach(f,out)
    h,ev=episode_state(f,e)
    h=half_features(f,h,ev,out)
    volumes=build_episodes(f,h,out)
    kn3_reference(legacy,repo/'output/phase_k_n3_game_clocks_run01',out)
    primary,clock=compare_primary(f,h,volumes,out)
    required=set(design['primary_replay'])
    if required!={r['spec'] for r in primary if r['family']=='primary'}:
        raise ValueError('Primary test list changed.')
    ancillary=pending(f,h,volumes,out)
    continuous_rows=histories_analysis(f,h,volumes,out)
    apply_families(primary+clock+continuous_rows+ancillary)
    save(out,'corrected_comparisons',primary+continuous_rows+ancillary)
    save(out,'persistence_by_clock',clock)
    # Explicit reproduction of the two old half-history targets and score in the same archived population.
    old=pd.read_csv(repo/K4/'all_comparisons.csv')
    p=old[old.family.eq('primary')].set_index('spec')
    for rec in primary:
        if rec['variant']=='legacy_replay':
            before=p.loc[rec['spec']]
            for k in ('n','effect','ci_low','ci_high'):
                if not np.isclose(rec[k],before[k],atol=1e-8):
                    raise ValueError('Primary exact legacy check failed '+rec['spec']+' '+k)
    save(out,'runtime',[dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,architecture=platform.machine())])
    (out/'design.json').write_bytes(config.read_bytes())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--config',type=Path,required=True)
    q=p.parse_args()
    run(q.repo,q.out,q.config)
