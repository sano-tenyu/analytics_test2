"""Exploratory outcome/action associations and intervention documentation."""
import numpy as np
import pandas as pd

from phase_kn2_analysis import act, adjust, slope
from phase_kn2_input import FILES, KEY, AUTO, flag, location, sha
from phase_kn2_models import forward
from phase_kn3_data import CLOCKS, HORIZONS, first_next_half, lookup, save, shift, target_index

ACTION_SPECS = [
    ('self_batter','T05','first_swing','U'),('self_batter','T05','swing_rate','U'),
    ('self_batter','T05','chase_rate','U'),('self_batter','T05','first_take','U'),
    ('self_batter','T05','reach','U'),('teammate','T03','first_swing','U'),('teammate','T03','swing_rate','U'),
    ('teammate','T03','chase_rate','U'),('teammate','T03','reach','U'),
    ('self_pitcher','T06','first_ff','U'),('self_pitcher','T06','ff_rate','U'),('self_pitcher','T06','zone_rate','U'),
    ('self_pitcher','T06','plate_x_first','U'),('self_pitcher','T06','reach','U'),('self_pitcher','T06','strikeout','U'),
    ('defense_to_offense','T08','first_swing','T04'),('defense_to_offense','T08','reach','T04'),
    ('offense_to_defense','T08','first_ff','T03'),('offense_to_defense','T08','zone_rate','T03'),('offense_to_defense','T08','reach','T03'),
    ('opponent_to_offense','T08','first_swing','T03'),('opponent_to_offense','T08','reach','T03'),
]


EVENT_STATE_COLUMNS = [
    'outs_before','outs_after','runner_state_before','runner_state_after',
    'home_score_before','home_score_after','away_score_before','away_score_after',
]
EVENT_COLUMNS = KEY + ['event_id','event_order','batting_team','fielding_team',
                       'event_type','pitcher_id','batter_id','confirmed_flag'] + EVENT_STATE_COLUMNS
EXTRA_COLUMNS = {
    'event': EVENT_COLUMNS + ['pitch_number','is_pitch','source','quality_flag'],
    'sub': EVENT_COLUMNS + ['pitcher_before','pitcher_after','pitcher_change_mid_pa','at_half_start','actual_pitches_before_change'],
    'pitch': KEY + ['pitch_number','pitcher','batter','description','type','pitch_type','zone','balls','strikes',
                    'plate_x','plate_z','sz_top','sz_bot'],
}


def use_extra(base,train,alias):
    path=location(base,alias)
    if sha(path)!=FILES[alias][2]:
        raise ValueError('Sealed input changed')
    data=pd.read_csv(path,usecols=EXTRA_COLUMNS[alias],low_memory=False)
    if len(data)!=FILES[alias][3] or set(data.game_pk)!=set(train.game_pk):
        raise ValueError('Supplemental scope changed')
    return data


def event_ledgers(f,base,out):
    train=f[['game_pk']].drop_duplicates()
    events,subs,pitches=(use_extra(base,train,alias) for alias in ('event','sub','pitch'))
    save(out,'extra_inputs',[dict(alias=alias,path=location(base,alias),sha256=sha(location(base,alias)),rows=len(data),
                                  columns=' '.join(data.columns)) for alias,data in [('event',events),('sub',subs),('pitch',pitches)]])
    chronology=events.merge(f[KEY+['game_date','inning','inning_topbot','half_inning_index']].rename(columns={'inning':'PA_inning'}),
                            on=KEY,how='left',validate='many_to_one')
    sort=KEY+['event_order','event_id']
    if events.duplicated(['game_pk','event_id']).any() or chronology[sort].isna().any(axis=None):
        raise ValueError('Official event keys/order invalid')
    chronology=chronology.sort_values(sort)
    chronology['same_PA_event_order_tie']=chronology.duplicated(KEY+['event_order'],keep=False)
    chronology['official_record_ordinal']=chronology.groupby('game_pk').cumcount()
    chronology.to_csv(out/'official_event_timeline.csv.gz',index=False,compression={'method':'gzip','mtime':0},mode='x')
    physical=pitches.type.isin(['B','S','X'])&~pitches.description.isin(AUTO)
    r=pitches[physical].copy()
    first=r.sort_values(KEY+['pitch_number']).drop_duplicates(KEY)
    pitches_in=f[['game_pk','at_bat_number','pitcher_stint','pitcher_start','pitcher_end','clean_actor']]
    r=r.merge(pitches_in,on=KEY,how='left',validate='many_to_one')
    # The research stint describes pure PA attributions. Unresolved mixed PA stay in raw ledgers.
    r['eligible_stint_ref']=r.pitcher_stint.where(r.clean_actor.fillna(False)&r.pitcher.eq(r.pitcher_start))
    r['stint_pitch_ordinal']=r.sort_values(KEY+['pitch_number']).groupby('eligible_stint_ref').cumcount()
    r.to_csv(out/'physical_pitch_timeline.csv.gz',index=False,compression={'method':'gzip','mtime':0},mode='x')
    event_sub=events[events.event_type.eq('pitching_substitution')][['game_pk','event_id','event_type','event_order']]
    checked=subs.merge(event_sub,on=['game_pk','event_id','event_type','event_order'],how='left',validate='one_to_one',indicator=True)
    confirmed=checked._merge.eq('both')&flag(checked.confirmed_flag)
    if (r.balls.dropna().lt(0)|r.balls.dropna().gt(3)).any() or (r.strikes.dropna().lt(0)|r.strikes.dropna().gt(2)).any():
        count_problem=int((~r.balls.between(0,3)|~r.strikes.between(0,2)).sum())
    else:
        count_problem=int((r.balls.isna()|r.strikes.isna()).sum())
    save(out,'event_pitch_quality',[dict(official_rows=len(chronology),official_confirmed=int(flag(events.confirmed_flag).sum()),
          official_single_event_key=int(chronology.duplicated(['game_pk','event_id']).sum()),
          event_order_ties=int(chronology.same_PA_event_order_tie.sum()),official_without_PA=int(chronology.PA_inning.isna().sum()),
          event_outs_before_missing=int(events.outs_before.isna().sum()),event_outs_after_missing=int(events.outs_after.isna().sum()),
          number_gap_edges=int(f.unknown_edge.sum()),events_with_pitch_ref=int(flag(events.is_pitch).sum()),
          official_changes=len(subs),official_change_confirmed=int(confirmed.sum()),
          first_pitch_count_missing_or_outlier=int((~first.balls.between(0,3)|~first.strikes.between(0,2)).sum()),
          bad_or_missing_count=int(count_problem),pitch_type_missing=int(r.pitch_type.isna().sum()),
          known_zone=int(r.zone.isin(list(range(1,10))+[11,12,13,14]).sum()),
          missing_geometry=int(r[['plate_x','plate_z','sz_top','sz_bot']].isna().any(axis=1).sum()),
          physical_stint_unresolved=int(r.eligible_stint_ref.isna().sum()))])
    return checked


def next_on_opposite_side(f):
    idx=first_next_half(f)
    valid=lookup(f,idx,'fielding_team').eq(f.batting_team)&lookup(f,idx,'gap_epoch').eq(f.gap_epoch)
    return idx.where(valid)


def associations(f,out,clocks,x):
    b_eval=f.block.ge(3)
    rows,fit_records=[],[]
    minimal=f[['game_pk','pitcher_start','batter_start']].copy()
    def estimate(label, exposure, y, valid, idx, family, h, stage='origin_fixed',units='pp'):
        actors=minimal.copy()
        for k in ('batter_start','pitcher_start'):
            actors[k]=lookup(f,idx,k)
        actors['U_mean5']=exposure
        entry=slope(actors,x,h,np.asarray(y,dtype=float),valid.to_numpy().copy(),label)
        entry.update(family=family,h=h,stage=stage,units=units,
                     exposure_step=.10,denominator=int(valid.sum()),dependence='game plus target batter and pitcher')
        if units=='feet':
            for key in ('effect','ci_low','ci_high'):
                if key+'_pp' in entry:
                    entry[key+'_feet']=entry.pop(key+'_pp')/100
        rows.append(entry)
    for clock in CLOCKS:
        if clock=='T04':
            # Same target PA as T03 in a two-team game. Conceded reach uses the signed defense history.
            continue
        at=f.eligible&f.post_ok if clock=='T01' else f.origin_ok
        own=clocks[clock]['means'][5]
        saved={}
        for h in HORIZONS:
            idx=target_index(f,clock,h)
            y=lookup(f,idx,'reach').where(at)
            exp,_,timing=forward(f,y,x)
            fit_records.extend(dict(clock=clock,h=h,**r) for r in timing)
            saved[h]=(idx,y-exp,y)
            family='main' if clock=='T03' and h==1 else 'fixed_horizon'
            valid=at&b_eval&idx.notna()&y.notna()
            estimate(f'{clock}-reach-h{h}',own,y-exp,valid,idx,family,h)
        if clock in ('T01','T03','T05','T06'):
            idx_1,r1,y1=saved[1];idx_5,r5,y5=saved[5]
            both=at&b_eval&y1.notna()&saved[3][2].notna()&y5.notna()
            # Sensitivity: same origin rows across h, target identities vary.
            for h,(idx,res,y) in saved.items():
                estimate(f'{clock}-common-h{h}',own,res,both&y.notna(),idx,'fixed_common',h,'common_through_h5')
            estimate(f'{clock}-common-h5-minus-h1',own,r5-r1,both,idx_5,'fixed_common',5,'paired_fixed_origin_h5-h1')
        if clock=='T03':
            index,residual,y=saved[1]
            target_half=lookup(f,index,'half_id')
            target_pitcher=lookup(f,index,'pitcher_start')
            observed=b_eval&at&y.notna()
            for label,m in [('same-half',target_half.eq(f.half_id)),('cross-half',target_half.ne(f.half_id)),
                            ('same-pitcher',target_pitcher.eq(f.pitcher_start)),('different-pitcher',target_pitcher.ne(f.pitcher_start))]:
                estimate(f'T03-h1-{label}',own,residual,observed&m,index,'crossing_descriptive',1,'conditioned_on_observed_transition')
            estimate('T03-reach-direct',own,y,observed,index,'shape_secondary',1,'same-origin state adjusted linear probability')
            for value in (0,1):
                estimate(f'T03-reach-origin-Z{value}',own,residual,observed&f.reach.eq(value),index,'shape_secondary',1)
            shape=pd.DataFrame(dict(u=own[observed],residual=residual[observed],game=f.game_pk[observed])).dropna()
            shape['bin']=pd.qcut(shape.u,10,duplicates='drop').astype(str)
            save(out,'nonlinear_shape',shape.groupby('bin',sort=False).agg(n=('u','size'),u=('u','mean'),mean_residual=('residual','mean'),games=('game','nunique')).sort_values('u').reset_index())
    save(out,'fixed_training_timing',fit_records)

    for actor,clock,endpoint,exposure_clock in ACTION_SPECS:
        idx=next_on_opposite_side(f) if clock=='T08' else target_index(f,clock,1)
        valid=b_eval&f.origin_ok&idx.notna()
        if clock=='T08':
            valid &= f.outs_after.eq(3)
        if actor=='teammate':
            valid &= ~lookup(f,idx,'batter_start').eq(f.batter_start)
        if actor in ('offense_to_defense','opponent_to_offense'):
            # Following PA switches sides. The same observed game transition can be viewed from two sides.
            exposure=clocks['T03']['means'][5]
        elif actor=='defense_to_offense':
            exposure=clocks['T04']['means'][5]
        else:
            exposure=clocks[clock]['means'][5]
        observed_mask=valid&lookup(f,idx,endpoint).notna()
        estimate(f'{actor}-{endpoint}',exposure,lookup(f,idx,endpoint),observed_mask,idx,'action_and_spillover',1,
                 'origin-only direct adjustment; observed opportunities','feet' if endpoint=='plate_x_first' else 'pp')

    # Short-personal history follow-up was registered as a window sensitivity.
    idx=target_index(f,'T05',1)
    for endpoint in ('first_swing','swing_rate','chase_rate','first_take','reach'):
        y=lookup(f,idx,endpoint)
        observed=b_eval&f.origin_ok&idx.notna()&y.notna()
        estimate(f'self_batter-one-PA-{endpoint}',clocks['T05']['means'][1],y,observed,idx,
                 'short_history_secondary',1,'origin-only direct adjustment; one observed PA')
    # Target-time adjustment answers a different, exploratory question and never enters a forecast.
    from phase_kn2_models import matrix
    idx=next_on_opposite_side(f)
    registered=x
    target_x=pd.DataFrame(matrix(f,extended=True),index=f.index).reindex(idx.to_numpy()).fillna(0).to_numpy()
    x=np.column_stack((registered,target_x))
    for endpoint in ('first_swing','reach'):
        y=lookup(f,idx,endpoint)
        observed=b_eval&f.origin_ok&f.outs_after.eq(3)&y.notna()
        estimate(f'defense_to_offense-target-state-{endpoint}',clocks['T04']['means'][5],y,observed,idx,
                 'target_state_sensitivity',1,'exploratory, also adjusts observed target state and actor proxies')
    x=registered

    # Matched binary teammate comparison, preserving the original lookback and using next-PA actor uncertainty.
    for clock in ('T01','T03'):
        idx=target_index(f,clock,1)
        histories=clocks[clock]
        past=f.copy()
        past['last_reach']=histories['z1']
        past['post_ok']=f.post_ok if clock=='T01' else f.origin_ok
        past['batter_start']=lookup(f,idx,'batter_start')
        past['pitcher_start']=lookup(f,idx,'pitcher_start')
        valid=b_eval&f.origin_ok&idx.notna()
        for endpoint in ('first_swing','reach','strikeout','scored'):
            y=lookup(f,idx,endpoint).where(valid)
            spec=f'repeat-{clock}-{endpoint}'
            effect,_=act(past,y,spec)
            effect.update(family='main' if clock=='T03' and endpoint=='first_swing' else 'binary_repeat_secondary',
                          h=1,stage='direct standardized same origin state',units='pp',denominator=int(y.notna().sum()))
            rows.append(effect)
        # Low base-rate action comparison is unchanged; show whether widening the clock alone recovers support.
        low=f.reach.eq(1)&f.p_start.lt(.25)
        rest=f.reach.eq(1)&f.p_start.ge(.25)
        effect,_=act(past,lookup(f,idx,'first_swing').where(valid),f'lowprob-{clock}-first_swing',(low,rest))
        effect.update(family='binary_repeat_secondary',h=1,stage='direct standardized same origin state',units='pp')
        rows.append(effect)
    return rows


def changes(f,out,sub,team_history,x_start):
    ledger=sub.copy()
    idx=f.reset_index()[KEY+['index','half_first','block','pitcher_start','pitcher_end','previous_defending_pitcher',
                            'batter_start','game_date','inning','home_bat','origin_ok']]
    ledger=ledger.merge(idx,on=KEY,how='left',validate='many_to_one')
    ledger['mid']=flag(ledger.pitcher_change_mid_pa)
    ledger['official_confirmed']=flag(ledger.confirmed_flag)&ledger._merge.eq('both')
    ledger['id_aligned_pre_PA']=ledger.pitcher_after.eq(ledger.pitcher_start)&ledger.pitcher_before.eq(ledger.previous_defending_pitcher)&~ledger.mid
    ledger['id_aligned_mid_PA']=ledger.pitcher_after.eq(ledger.pitcher_end)&ledger.pitcher_before.eq(ledger.pitcher_start)&ledger.mid
    ledger['usable']=ledger.official_confirmed&(ledger.id_aligned_pre_PA|ledger.id_aligned_mid_PA)
    ledger['change_class']=np.select([ledger.mid,flag(ledger.at_half_start)],['mid_PA','half_opening'],default='pre_PA_within_half')
    counts=ledger.groupby('change_class').agg(n=('usable','size'),confirmed=('official_confirmed','sum'),
                                             usable=('usable','sum'),games=('game_pk','nunique')).reset_index()
    save(out,'pitcher_change_counts',counts)
    ledger.drop(columns='_merge').sort_values(KEY+['event_order']).to_csv(out/'pitcher_change_ledger.csv.gz',index=False,
                                                                        compression={'method':'gzip','mtime':0},mode='x')
    prior=target_index(f,'T04',-1)
    scoped=f.block.ge(3)&f.clean_actor&f.eligible&prior.notna()
    pre=ledger.loc[ledger.usable&~ledger.mid,'index'].dropna().astype(int)
    transition=pd.Series(f.index.isin(pre),index=f.index)
    unchanged=f.pitcher_start.eq(f.previous_defending_pitcher)
    # Unconfirmed or boundary-ambiguous ID switches are excluded from the continuation control.
    any_official=pd.Series(f.index.isin(ledger['index'].dropna().astype(int)),index=f.index)
    continuing=unchanged&~any_official
    h=team_history
    former=lookup(f,prior,'pitcher_start')
    previous_same_stint=(former.eq(f.previous_defending_pitcher))
    exploit=scoped&previous_same_stint
    last_h=lookup(h,prior,'defense_U')
    before_at=f.copy()
    before_at['outs_after']=f.outs_before
    before_at['base_post']=f.base_pre
    before_at['gap_post']=f.score_diff_before
    before_at['post_ok']=f.outs_before.between(0,2)&f.score_diff_before.notna()
    before_at['last_reach']=np.nan
    rows=[]
    for timing,group in [('all',exploit),('in_half',exploit&~f.half_first),('half_open',exploit&f.half_first)]:
        for endpoint in ('reach','first_ff','zone_rate'):
            y=f[endpoint].where(group)
            effect,_=act(before_at,y,f'official-change-{timing}-{endpoint}',(transition,continuing))
            effect.update(family='intervention',h=1,stage='same PA-start state; pre-PA official change vs continue',units='pp')
            rows.append(effect)
    description=[]
    for label,grp in [('official_change',transition),('continuation',continuing)]:
        for endpoint in ('reach','first_ff','zone_rate','strikeout','runs','plate_x_first'):
            for step in (-3,-1,0,1,3):
                selected=f[endpoint] if step==0 else lookup(f,target_index(f,'T04',step),endpoint)
                n=selected[exploit&grp].notna().sum()
                description.append(dict(group=label,endpoint=endpoint,step=step,n=n,mean=selected[exploit&grp].mean(),
                    note='defensive team clock; changes can occur again; step 0 is first PA recorded under incoming pitcher'))
        for strat,grp2 in [('preceding_pitcher_positive',last_h.gt(0)),('preceding_pitcher_negative',last_h.lt(0))]:
            y=f.reach[exploit&grp&grp2]
            description.append(dict(group=label,endpoint='reach_by_'+strat,step=0,n=y.notna().sum(),mean=y.mean(),
                note='past U is same prior pitcher stint; descriptive separate axes'))
    former_specific=before_at.copy()
    former_specific['U_mean5']=last_h
    for label,group in [('incoming',transition),('continuing',continuing)]:
        for endpoint in ('reach','first_ff','zone_rate'):
            y=f[endpoint]
            valid=exploit&group&y.notna()
            entry=slope(former_specific,x_start,1,y.to_numpy(),valid.to_numpy().copy(),f'former-U-{label}-{endpoint}')
            entry.update(family='former_pitcher_history',h=1,stage='target PA-start adjustment; observed change status',
                         units='pp',denominator=int(valid.sum()),exposure_step=.10)
            rows.append(entry)
    save(out,'pitcher_change_descriptives',description)
    return rows
