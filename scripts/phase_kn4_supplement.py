"""Explicitly exploratory subtype, location and repeat-score diagnostics."""
import argparse
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

from phase_kn2_analysis import adjust
from phase_kn3_data import save, target_index
from phase_kn4_data import K3, KEY, prepare, read_kn3
from phase_kn4_episodes import at, build_episodes, comparison_frame, default_eligibility, endpoints
from phase_kn4_stats import exact


def supplementary(repo,out):
    with tempfile.TemporaryDirectory() as t:
        scratch=Path(t)
        f,halves,official,root=prepare(repo,scratch)
        episodes=build_episodes(f,halves,scratch)
        hashes=pd.read_csv(root/'artifact_manifest.csv').set_index('path').sha256.to_dict()
        cols=KEY+['pitch_number','pitch_type','balls','strikes','plate_x','plate_z']
        p=read_kn3(root,hashes,'physical_pitch_timeline.csv.gz',cols,set(f.game_pk))
        p=p.merge(f[KEY+['game_date','pitcher_start']],on=KEY,how='inner',validate='many_to_one')
    k=['pitch_type','balls','strikes']
    day=k+['game_date']
    valid=p[['plate_x','plate_z','pitch_type']].notna().all(axis=1)
    daily=p[valid].groupby(day).agg(n=('plate_x','size'),sum_x=('plate_x','sum'),sum_z=('plate_z','sum')).reset_index().sort_values(day)
    dcols=['n','sum_x','sum_z']
    daily[['prior_n','sum_x_prior','sum_z_prior']]=daily.groupby(k)[dcols].cumsum().to_numpy()-daily[dcols].to_numpy()
    p=p.merge(daily[day+['prior_n','sum_x_prior','sum_z_prior']],on=day,how='left',validate='many_to_one')
    p['radius']=(np.sqrt((p.plate_x-p.sum_x_prior/p.prior_n)**2+(p.plate_z-p.sum_z_prior/p.prior_n)**2)).where(p.prior_n.ge(30))
    exposure=p.groupby(KEY).radius.mean().rename('location_deviation')
    f=f.join(exposure,on=KEY,validate='one_to_one')
    f['location_deviation']=f.location_deviation.where(f.first_agrees)
    definitions=dict(half_runs=halves.runs.where(halves.half_complete&halves.score_valid).set_axis(halves.half_id))
    rows=[]
    def calculate(d,F,event,kind,y,exp=None,more=None):
        mask=d.completed_origin&d.block.ge(3)
        if event in ('support','concede'):
            mask&=d.same_pitcher
        if more is not None:
            mask&=more
        ref=comparison_frame(d,F)
        ref['y']=y
        if exp is not None:
            ref['exposure']=exp
        measure='feet' if kind=='location-height-width' else 'pp'
        effect,_,_=exact(ref[mask],display=1 if measure=='feet' else 100)
        rows.append(dict(spec=f'{event}-{kind}',event=event,units=measure,late_added_exploratory=True,**effect))

    for event,d in episodes.items():
        F=endpoints(f,definitions,d.target_index,event,1)
        if event in ('support','concede'):
            calculate(d,F,event,'location-height-width',at(f,d.target_index,'location_deviation'))
        if event=='support':
            for threshold,label in [(1,'one-run'),(2,'two-or-more'),(4,'four-or-more')]:
                treated=d.dose_runs.eq(1) if threshold==1 else d.dose_runs.ge(threshold)
                a=pd.Series(np.select([treated,d.dose_runs.eq(0)],[1.,0.],default=np.nan),index=d.index)
                for y in ('zone_rate','reach'):
                    calculate(d,F,event,f'{label}-{y}',F[y],a)
        if event=='escape':
            for label,subset in [('against-new-defender',d.pitch_changed_in_next_half),('against-continuing-defender',~d.pitch_changed_in_next_half&d.prev_exists)]:
                calculate(d,F,event,label,F.first_swing,more=subset)
        if event=='concede':
            same=default_eligibility(d,event)&d.block.ge(3)
            downstream=[]
            for h in (1,2,3,4,5):
                i=target_index(f,'T01',h-1).reindex(d.target_index.to_numpy()).set_axis(d.index) if h>1 else d.target_index
                r=at(f,i,'scored').where(at(f,i,'pitcher_stint').eq(at(f,d.target_index,'pitcher_stint')))
                downstream.append(r)
            A=pd.concat(downstream,axis=1)
            for h in (1,3,5):
                # Outcome defined only when every opportunity to h can be observed.
                y=A.iloc[:,:h].max(axis=1).where(A.iloc[:,:h].notna().all(axis=1))
                calculate(d,F,event,f'next-run-by-{h}',y)
            diagnostic=[]
            for arm in (0,1):
                ok=same&d.exposure.eq(arm)
                for h in range(1,6):
                    part=A.iloc[:,:h]
                    previous=part.iloc[:,:-1]
                    risk=ok&part.notna().all(axis=1)&(previous.max(axis=1).fillna(0).eq(0))
                    diagnostic.append(dict(arm=arm,h=h,n_at_risk=int(risk.sum()),events=int((risk&part.iloc[:,-1].eq(1)).sum()),
                                           no_observation=int((ok&part.isna().any(axis=1)).sum())))
            save(out,'time_to_next_run_descriptive',diagnostic)
    save(out,'additional_sensitivities',adjust(rows,'BH',planned=len(rows)))
    save(out,'location_measure_qc',[dict(physical_pitch=len(p),previous_dates_only=True,valid_measure=int(p.radius.notna().sum()),
              prior_min_per_type_count=30,method='distance from prior-days pooled pitch-type/count reference in feet; not catcher target')])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    supplementary(a.repo,a.out)
