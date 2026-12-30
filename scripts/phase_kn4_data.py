"""Sealed K-N3 replay, official event review, and temporal event opportunity construction."""
from pathlib import Path
import numpy as np
import pandas as pd

from phase_kn2_input import KEY, SWING, TAKE, flag, sha
from phase_kn3_data import intake, lookup, save, shift, target_index

K3='output/phase_k_n3_game_clocks_run01'
HITS={'single','double','triple','home_run'}
LONG={'double','triple','home_run'}
HALF_STATES=['outs_before','outs_after','runner_state_before','runner_state_after','home_score_before',
             'home_score_after','away_score_before','away_score_after']
EVENT_COLUMNS=KEY+['event_id','event_order','event_type','confirmed_flag','quality_flag','pitcher_id','batter_id']+HALF_STATES
PITCH_COLUMNS=KEY+['pitch_number','pitcher','batter','type','description','pitch_type','zone','plate_x','plate_z','sz_top','sz_bot']
SCORE_POST=['home_score_after','away_score_after']


def verify_previous(repo,out):
    root=repo/K3
    manifest=pd.read_csv(root/'artifact_manifest.csv')
    for r in manifest.itertuples():
        rel=Path(r.path)
        allowed=(rel.as_posix().startswith(K3+'/') or rel.parent.name in ('docs','config','scripts','tests')
                 and ('phase_k_n3' in rel.name or 'phase_kn3' in rel.name))
        if rel.is_absolute() or '..' in rel.parts or not allowed:
            raise PermissionError(rel)
        p=repo/rel
        if p.stat().st_size!=r.bytes or sha(p)!=r.sha256:
            raise ValueError(f'K-N3 artifact differs: {p}')
    save(out,'kn3_preservation',manifest)
    return root,manifest.set_index('path').sha256.to_dict()


def read_kn3(root,hashes,name,columns,game_ids):
    p=root/name
    if sha(p)!=hashes[K3+'/'+name]:
        raise ValueError('Input changed.')
    f=pd.read_csv(p,usecols=columns,low_memory=False)
    if not set(f.game_pk)<=game_ids:
        raise ValueError('Input contains a game outside the approved partition.')
    return f


def runner_risp(s):
    # The official key is a three-place decimal encoding for occupancy 1B/2B/3B.
    return s.mod(100).gt(0)&s.notna()


def transitions(f):
    half=f.groupby('half_id',sort=False)
    starts=f.loc[half.cumcount().eq(0)]
    last=f.loc[half.cumcount(ascending=False).eq(0)]
    ids=pd.MultiIndex.from_frame(starts[['game_pk','half_inning_index']])
    startmap=pd.Series(starts.index,index=ids)
    next_keys=pd.MultiIndex.from_frame(last[['game_pk','half_inning_index']].assign(half_inning_index=last.half_inning_index+1))
    next_idx=pd.Series(next_keys.map(startmap),index=last.index,dtype=float)
    return starts,last,next_idx


def add_pitch_data(f,pitches):
    p=pitches.sort_values(KEY+['pitch_number']).copy()
    if p.duplicated(KEY+['pitch_number']).any():
        raise ValueError('Physical duplicate.')
    p['kinetic_swing']=p.description.isin(SWING).astype(float).where(p.description.isin(SWING|TAKE))
    z=p.zone
    p['zone_in']=z.between(1,9)
    p['zone_swing']=p.kinetic_swing.where(p.zone_in)
    p['ball_rate']=(p.type.eq('B') & ~p.description.eq('hit_by_pitch')).astype(float)
    p['first_strike']=(p.type.isin(['S','X'])).astype(float)
    p['pitch_location_spread']=p.groupby(KEY).plate_x.transform('std')
    first=p.drop_duplicates(KEY)
    a=p.groupby(KEY).agg(ball_rate=('ball_rate','mean'),zone_swing=('zone_swing','mean'),
                         plate_z_mean=('plate_z','mean'),plate_x_spread=('pitch_location_spread','first')).reset_index()
    first_cols=KEY+['first_strike']
    data=f.merge(a,on=KEY,how='left',validate='one_to_one').merge(first[first_cols],on=KEY,how='left',validate='one_to_one')
    for name in ('ball_rate','zone_swing','plate_z_mean','plate_x_spread','first_strike'):
        data[name]=data[name].where(data.first_agrees)
    data['hit']=data.events.isin(HITS).astype(float).where(data.eligible)
    data['long_hit']=data.events.isin(LONG).astype(float).where(data.eligible)
    data['first_take']=1-data.first_swing
    data['run_residual']=data.runs-data.p_runs_M2
    data['offense'+'_pre_margin']=(data.home_score_before-data.away_score_before)*np.where(data.home_bat.eq(1),1,-1)
    return data,p


def episode_state(f,event):
    keys=KEY+['half_id','fielding_team','batting_team']
    ev=event.merge(f[keys],on=KEY,how='left',suffixes=('','_phase4'),validate='many_to_one')
    known=ev.half_id.notna()&flag(ev.confirmed_flag)
    ec=ev[known].copy()
    ec['risp']=runner_risp(ec.runner_state_before)|runner_risp(ec.runner_state_after)
    ec['loaded']=ec.runner_state_before.eq(111)|ec.runner_state_after.eq(111)
    ec['two_out_loaded']=(ec.outs_before.eq(2)&ec.runner_state_before.eq(111))|(ec.outs_after.eq(2)&ec.runner_state_after.eq(111))
    ec['any_runner']=ec.runner_state_before.gt(0)|ec.runner_state_after.gt(0)
    g=ec.groupby('half_id')[['risp','loaded','two_out_loaded','any_runner']].any()
    h=f.groupby('half_id',sort=False)
    rr=runner_risp(f.runner_state_before)|runner_risp(f.runner_state_after)
    occupied=f.runner_state_before.gt(0)|f.runner_state_after.gt(0)
    special=pd.DataFrame(dict(half=f.half_id,risp=rr,
        loaded=f.runner_state_before.eq(111)|f.runner_state_after.eq(111),
        two_out_loaded=(f.outs_before.eq(2)&f.runner_state_before.eq(111))|(f.outs_after.eq(2)&f.runner_state_after.eq(111)),
        any_runner=occupied)).groupby('half').max()
    observed=ec.groupby('half_id').size()
    merged=special | g.reindex(special.index,fill_value=False)
    starts,last,index=transitions(f)
    T=last[KEY+['half_id','game_date','block','inning','inning_topbot','half_inning_index','gap_epoch',
                'batting_team','fielding_team','batter_start','pitcher_start','pitcher_end','U',
                'runner_state_after','outs_after','home_score_after','away_score_after']].copy()
    T['first_index']=T.half_id.map(pd.Series(starts.index,index=starts.half_id))
    T['next_index']=index
    T['next_team_valid']=lookup(f,index,'batting_team').reindex(T.index).eq(T.fielding_team) if index.index.equals(f.index) else (
        pd.Series(f.batting_team.reindex(index.to_numpy()).to_numpy(),index=T.index).eq(T.fielding_team))
    get=lambda series,k: pd.Series(f[k].reindex(series.to_numpy()).to_numpy(),index=series.index)
    T['no_gap']=get(index,'gap_epoch').eq(T.gap_epoch)&get(T.first_index,'gap_epoch').eq(T.gap_epoch)
    T['half_complete']=last.outs_after.eq(3)&flag(last.pa_end_state_confirmed)&starts.set_index('half_id').outs_before.reindex(T.half_id).set_axis(T.index).eq(0)
    sign=np.where(last.home_bat,1,-1)
    for key in ('home','away'):
        T[f'{key}_before']=get(T.first_index,key+'_score_before')
    T['offense_margin_before']=(T.home_before-T.away_before)*sign
    T['offense_margin_after']=(T.home_score_after-T.away_score_after)*sign
    T['runs']=T.offense_margin_after-T.offense_margin_before
    opposite_before=(T.home_before-T.away_before)*(-sign)
    # The defending team's own runs must stay constant over a full opposing half.
    defense_log=np.where(last.home_bat,T.away_score_after-T.away_before,T.home_score_after-T.home_before)
    T['score_valid']=T.runs.ge(0)&(defense_log==0)
    T['observed_PAs']=T.half_id.map(h.size())
    T['completed_PAs']=T.half_id.map(flag(f.is_completed).groupby(f.half_id).sum())
    T['risp']=T.half_id.map(merged.risp)
    T['loaded']=T.half_id.map(merged.loaded)
    T['two_out_loaded']=T.half_id.map(merged.two_out_loaded)
    T['any_runner']=T.half_id.map(merged.any_runner)
    T['has_confirmed_events']=T.half_id.map(observed).fillna(0).gt(0)
    T['clean_three']=T.runs.eq(0)&~T.any_runner&T.completed_PAs.eq(3)&T.observed_PAs.eq(3)
    T['inning_start_outs']=get(T.first_index,'outs_before')
    T['inning_start_base']=get(T.first_index,'runner_state_before')
    T['expected_PA_runs_sum']=T.half_id.map(f.p_runs_M2.groupby(f.half_id).sum(min_count=1))
    T['PA_run_surprises']=T.half_id.map(f.run_residual.groupby(f.half_id).mean())
    T['defensive_U']=T.half_id.map((-f.U).groupby(f.half_id).mean())
    T['walked']=T.half_id.map(f.events.isin(['walk','intent_walk','hit_by_pitch']).groupby(f.half_id).any())
    T['ends_strikeout']=last.events.str.startswith('strikeout',na=False)
    T['double_play_end']=last.events.isin(['grounded_into_double_play','double_play','strikeout_double_play','sac_fly_double_play'])
    T['next_index']=index.where(T.no_gap&T.next_team_valid)
    return T,ev


def prepare(repo,out):
    root,hashes=verify_previous(repo,out)
    f,tables=intake(repo,root.resolve(strict=True).parent,out)
    del tables
    games=set(f.game_pk)
    ev=read_kn3(root,hashes,'official_event_timeline.csv.gz',EVENT_COLUMNS,games)
    pitch=read_kn3(root,hashes,'physical_pitch_timeline.csv.gz',PITCH_COLUMNS,games)
    f,pitch=add_pitch_data(f,pitch)
    half,ev=episode_state(f,ev)
    save(out,'source_access',[
        dict(source='K-N2 nine physically separated train files and fixed split identifiers',rows=len(f),games=len(games),scope='train',columns='see inputs.csv'),
        dict(source=K3+'/official_event_timeline.csv.gz',rows=len(ev),games=ev.game_pk.nunique(),scope='train',columns=' '.join(EVENT_COLUMNS)),
        dict(source=K3+'/physical_pitch_timeline.csv.gz',rows=len(pitch),games=pitch.game_pk.nunique(),scope='train',columns=' '.join(PITCH_COLUMNS)),
        dict(source='2026 validation, 2026 final, 2022–25 confirmation data bodies/hashes',rows=0,games=0,scope='no access')])
    save(out,'event_quality',[dict(train_games=len(games),PA=len(f),PBP=len(ev),eligible=int(f.eligible.sum()),
          physical_pitches=len(pitch),event_joins=int(ev.half_id.notna().sum()),confirmed_official_events=int(flag(ev.confirmed_flag).sum()),
          confirmed_missing_state=int((flag(ev.confirmed_flag)&ev[HALF_STATES].isna().any(axis=1)).sum()),
          half_rows=len(half),finished_halves=int(half.half_complete.sum()),score_valid_halves=int(half.score_valid.sum()),
          first_swing_observed=int(f.first_swing.notna().sum()),pitch_type_missing=int(pitch.pitch_type.isna().sum()),
          zone_known=int(pitch.zone.isin(list(range(1,10))+[11,12,13,14]).sum()),game_gap_edges=int(f.unknown_edge.sum()))])
    return f,half,ev,root
