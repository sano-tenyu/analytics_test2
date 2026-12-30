"""First physical pitch measurement and defense-history support."""
import numpy as np
import pandas as pd

from phase_kn2_input import AUTO, KNOWN, REACH, SWING, TAKE, flag, daily_prior
from phase_kn2_models import matrix
from phase_kn3_data import history, lookup, save, add_clocks
from phase_kn3_relationships import next_on_opposite_side
from phase_kn4_data import KEY, add_pitch_data, episode_state
from phase_kn4_episodes import at, before, after, comparison_frame, default_eligibility, endpoints, reference
from phase_kn4c_stats import forward_reach, continuous

ZONE_KNOWN={1,2,3,4,5,6,7,8,9,11,12,13,14}


def physical(p):
    return p.type.isin(['B','S','X'])&~p.description.isin(AUTO)


def zone(zone_id):
    return zone_id.between(1,9).astype(float).where(zone_id.isin(ZONE_KNOWN))


def reconstructed_swing(description):
    return description.isin(SWING).astype(float).where(description.isin(SWING | TAKE))


def half_class(complete,zero,risp,authoritative_coverage,three):
    return np.select([~complete,~zero,risp,authoritative_coverage&three,authoritative_coverage],
                     ['incomplete','with_runs','verified_RISP','verified_three','verified_no_RISP'],
                     default='unknown_no_RISP_status')


def first_pitch_audit(f,p,e,out):
    a=p.loc[physical(p)].sort_values(KEY+['pitch_number']).drop_duplicates(KEY)
    a=a.assign(zone_inside=zone(a.zone),recorded_swing=reconstructed_swing(a.description))
    official=e[flag(e.is_pitch)&e.pitch_number.notna()].sort_values(KEY+['event_order']).drop_duplicates(KEY)
    official=official[KEY+['pitch_number','pitcher_id','batter_id','confirmed_flag','event_type']]
    a=a.merge(official,on=KEY,how='left',suffixes=('','_official'),validate='one_to_one')
    in_scope=f[KEY+['batter_start','pitcher_start','clean_actor','first_swing']].merge(a,on=KEY,how='left',validate='one_to_one')
    recorded=a.recorded_swing
    id_agree=in_scope.batter.eq(in_scope.batter_start)&in_scope.pitcher.eq(in_scope.pitcher_start)&in_scope.clean_actor
    match=(in_scope.pitch_number.eq(in_scope.pitch_number_official)&in_scope.batter.eq(in_scope.batter_id)&
           in_scope.pitcher.eq(in_scope.pitcher_id))
    reasons=np.select([in_scope.pitch_number.isna(),~id_agree,in_scope.recorded_swing.isna(),
                       ~flag(in_scope.confirmed_flag),~match],
                      ['no_physical_pitch','actor_inconsistent_or_mixed','unknown_swing','supplement_missing_or_unconfirmed','first_key_not_matched'],
                      default='first_key_matched_to_supplement')
    rows=[dict(metric='all PA',n=len(in_scope)),dict(metric='physical rows',n=len(p)),dict(metric='first physical',n=len(a)),
          dict(metric='unknown first zone among physical',n=int(a.zone_inside.isna().sum())),
          dict(metric='unknown zone among physical',n=int(zone(p.zone).isna().sum())),
          dict(metric='known swing with valid actor',n=int((id_agree&in_scope.recorded_swing.notna()).sum())),
          dict(metric='legacy matching swing with valid actor',n=int((id_agree&in_scope.recorded_swing.eq(in_scope.first_swing)).sum())),
          dict(metric='independent full official swing validated',n=0)]
    rows.extend(dict(metric=k,n=int(v)) for k,v in pd.Series(reasons).value_counts().items())
    save(out,'first_pitch_quality',rows)
    save(out,'pitch_code_status',a.groupby('description',dropna=False).recorded_swing.agg(['size','count','mean']).reset_index())
    checked=in_scope[KEY].assign(first_key_match=match&flag(in_scope.confirmed_flag)&id_agree)
    return f.merge(checked,on=KEY,validate='one_to_one')


def stricter_reach(f,out):
    # Bypass inherited core (whose extreme-WE origin is unresolved) and historic derived eligibility.
    prior=f.eligible.copy()
    accepted=(flag(f.is_completed)&f.clean_actor&~flag(f.official_result_or_identity_conflict)&~flag(f.needs_manual_review)&
              flag(f.confirmed)&flag(f.identity)&flag(f.result)&f.events.isin(KNOWN)&
              (f.quality_official_event.isna()|f.quality_official_event.eq(f.events))&
              f.inning.le(9)&f.outs_before.between(0,2)&f.runner_state_before.notna()&f.score_diff_before.abs().lt(6))
    y=f.events.isin(REACH).astype(float).where(accepted)
    frame=f.copy()
    frame['reach']=y
    frame['bat_prior']=daily_prior(frame,'batter_start','reach')
    frame['pit_prior']=daily_prior(frame,'pitcher_start','reach')
    pred,timing=forward_reach(frame,matrix(frame,extended=True),y)
    save(out,'strict_forward_timing',timing)
    f['strict_eligible']=accepted
    f['strict_Z']=y
    f['strict_U']=y-pred
    f['strict_p']=pred
    f['strict_bat_prior']=frame.bat_prior
    f['strict_pit_prior']=frame.pit_prior
    use=f.block.ge(3)&f.strict_U.notna()
    yp=y[use].to_numpy();pp=pred[use]
    save(out,'strict_forward_diagnostics',[dict(legacy_eligible=int(prior.sum()),strict_eligible=int(accepted.sum()),
                    both_eligible=int((accepted&prior).sum()),strict_forward_n=len(yp),mean_observed=yp.mean(),
                    mean_forecast=pp.mean(),log_loss=float(-(yp*np.log(pp)+(1-yp)*np.log1p(-pp)).mean()),
                    brier=float(np.mean((yp-pp)**2)))])
    return f


def half_features(f,half,e,out):
    a=half.copy()
    count=f.groupby('half_id')
    for key in ('U','strict_U','reach','p_start','strict_Z','strict_p'):
        cols=count[key].agg(['mean','count','sum'])
        for name in cols:
            a[f'{key}_{name}']=a.half_id.map(cols[name])
    a['eligible_PA']=a.half_id.map(count.eligible.sum())
    a['strict_eligible_PA']=a.half_id.map(count.strict_eligible.sum())
    a['legacy_U_not_available']=a.observed_PAs-a.U_count
    a['U_eligible_complete']=a.U_count.eq(a.eligible_PA)&a.eligible_PA.gt(0)
    a['U_all_PA_complete']=a.U_count.eq(a.observed_PAs)
    a['U_missing_rate']=1-a.U_count/a.observed_PAs
    a['strict_complete']=a.strict_U_count.eq(a.strict_eligible_PA)&a.strict_eligible_PA.gt(0)
    a['strict_all_PA']=a.strict_U_count.eq(a.observed_PAs)
    a['mixed_pitchers']=a.half_id.map(count.pitcher_start.nunique()).gt(1)
    a['no_physical_PA']=a.half_id.map(f.physical_n.isna().groupby(f.half_id).sum())
    event_checked=e[e.half_id.notna()]
    a['unconfirmed_event_rows']=a.half_id.map((~flag(event_checked.confirmed_flag)).groupby(event_checked.half_id).sum()).fillna(0)
    a['confirmed_RISP']=a.half_id.map(
       (((event_checked.runner_state_before.mod(100).gt(0))|(event_checked.runner_state_after.mod(100).gt(0)))&
        flag(event_checked.confirmed_flag)).groupby(event_checked.half_id).any()).fillna(False)
    # Neither the supplementary ledger nor PA count provides a roster of every official event.
    a['independent_full_inventory']=False
    a['measurement_class']=half_class(a.half_complete,a.runs.eq(0),a.confirmed_RISP,a.independent_full_inventory,a.clean_three)
    a['anchor_first_swing']=at(f,a.next_index,'first_swing').notna()
    flags=['U_eligible_complete','U_all_PA_complete','strict_complete','strict_all_PA','mixed_pitchers',
           'confirmed_RISP','independent_full_inventory','anchor_first_swing']
    profile=[]
    selectors={'all_complete_halves':a.half_complete,
               'one_valid_U':a.half_complete&a.U_count.eq(1),
               'partial_any_PA':a.half_complete&a.U_count.between(1,a.observed_PAs-1),
               'no_valid_U':a.half_complete&a.U_count.eq(0),
               'all_PA_valid_U':a.half_complete&a.U_all_PA_complete,
               'B3_B5_finished':a.half_complete&a.block.ge(3),
               'complete_eligible_only':a.half_complete&a.U_eligible_complete}
    for label,condition in selectors.items():
        q=a[condition]
        profile.append(dict(group=label,half_innings=len(q),total_PA=q.observed_PAs.sum(),valid_U=q.U_count.sum(),
                            missing_U=q.legacy_U_not_available.sum(),mean_missing_rate=q.U_missing_rate.mean(),
                            unconfirmed_event_rows=q.unconfirmed_event_rows.sum(),no_physical_PA=q.no_physical_PA.sum(),
                            **{k:int(q[k].sum()) for k in flags}))
    save(out,'surprise_coverage',profile)
    save(out,'event_measurement_quality',a.groupby('measurement_class').agg(halves=('half_id','size'),legacy_control=('clean_three','sum'),
                  physical_first_observed=('anchor_first_swing','sum')).reset_index())
    a['hist_bin']=pd.cut(a.U_missing_rate,[-.01,0,.20,.50,.999,1],include_lowest=True).astype(str)
    save(out,'surprise_missing_distribution',a.groupby('hist_bin').agg(n=('half_id','size'),
               u=('defensive_U','mean'),u_sd=('defensive_U','std'),valid_U=('U_count','mean')).reset_index())
    return a


def histories_analysis(f,halves,vol,out):
    d=vol['escape']
    ref=reference(f,d.target_index)
    for c in ('inning','side','margin','outs','bases'):
        ref[c]=d[f'post_{c}']
    ref['old_U']=halves.defensive_U
    ref['new_U']=-halves.strict_U_mean
    ref['runs']=halves.runs
    ref['reach_count']=halves.reach_sum
    ref['reach_rate']=halves.reach_mean
    ref['expected_reach']=halves.p_start_mean
    ref['U_count']=halves.U_count
    ref['U_missing_rate']=halves.U_missing_rate
    ref['strict_bat_prior']=at(f,d.target_index,'strict_bat_prior')
    ref['strict_pit_prior']=at(f,d.target_index,'strict_pit_prior')
    ref['five_U']=history(f,'T04')['means'][5].reindex(d.index)
    strict_frame=f.assign(U=f.strict_U)
    ref['strict_five_U']=history(strict_frame,'T04')['means'][5].reindex(d.index)
    base=d.completed_origin&d.block.ge(3)
    legacy_kn3=f.origin_ok&f.block.ge(3)&f.outs_after.eq(3)&next_on_opposite_side(f).notna()&history(f,'T04')['means'][5].notna()
    legacy_kn3&=lookup(f,next_on_opposite_side(f),'first_swing').notna()
    origin_kn4=base&ref.old_U.notna()&at(f,d.target_index,'first_swing').notna()
    a=set(d.index[origin_kn4]);b=set(f.index[legacy_kn3])
    save(out,'surprise_overlap',[dict(group='K-N4 eligible before tail/support',n=len(a)),
        dict(group='K-N3 eligible before tail/support',n=len(b)),dict(group='common',n=len(a&b)),
        dict(group='K-N4 only',n=len(a-b)),dict(group='K-N3 only',n=len(b-a))])
    comparable=pd.Series(d.index.isin(a&b),index=d.index)
    specs=[
        ('old_partial',base,'old_U',False,()),('old_partial_supported',base,'old_U',True,()),
        ('known_all_eligible',base&halves.U_eligible_complete,'old_U',True,()),
        ('known_all_actual',base&halves.U_all_PA_complete,'old_U',True,()),
        ('minimum_3_and_80pct',base&halves.U_count.ge(3)&halves.U_missing_rate.le(.2),'old_U',True,()),
        ('full_five_common',base&comparable,'five_U',True,()),
        ('half_average_common',base&comparable,'old_U',True,()),
        ('no_inherited_core_strict_U',base&halves.strict_all_PA,'new_U',True,()),
        ('no_inherited_core_five',base,'strict_five_U',True,()),
        ('ordinary_outcome_adjustment',base,'old_U',True,('runs','reach_rate')),
        ('half_runs_old',base,'runs',False,()),('half_runs_supported',base,'runs',True,()),
        ('no_missing_and_attributed_initial_pitch',base&halves.U_all_PA_complete&at(f,d.target_index,'first_key_match').eq(True),'old_U',True,()),
    ]
    rows=[]; cells=[]; cov_rows=[]
    for endpoint in ('first_swing','reach'):
        for label,mask,x,strict,control in specs:
            q=ref[mask].copy()
            q['y']=at(f,d.target_index,endpoint)[mask]
            if 'no_inherited_core' in label:
                q['batter_prior']=q.strict_bat_prior
                q['pit_prior']=q.strict_pit_prior
                if endpoint=='reach':
                    q['y']=at(f,d.target_index,'strict_Z')[mask]
            estimates,m,c=continuous(q,x,step=1.0 if x=='runs' else .10,strict=strict,control=control)
            if not estimates:
                estimates=[dict(inference='none',status=m.get('status'),effect=np.nan)]
            m={k:v for k,v in m.items() if k!='status'}
            rows.extend(dict(spec=label+'-'+endpoint,family='coverage',endpoint=endpoint,exposure=x,
                             adjustment=';'.join(control),**m,**r) for r in estimates)
            if len(c):
                cells.append(c.assign(spec=label+'-'+endpoint))
                available=q.dropna(subset=[x,'y','U_count','runs','reach_rate'])
                for var in ('U_count','U_missing_rate','runs','reach_rate','expected_reach'):
                    corr=available[x].corr(available[var]) if len(available)>1 and available[var].std()>0 else np.nan
                    cov_rows.append(dict(spec=label+'-'+endpoint,variable=var,n=len(available),pearson=corr))
    for endpoint in ('first_swing','reach'):
        common=ref[comparable].copy()
        common['y']=at(f,d.target_index,endpoint)[comparable]
        a=[]
        for exposure in ('five_U','old_U'):
            _,_,diagnostic=continuous(common,exposure,strict=True)
            a.append(set(diagnostic.attrs.get('supported_origins',[])))
        same=common.loc[common.index.isin(a[0]&a[1])]
        for exposure in ('five_U','old_U'):
            estimates,m,_=continuous(same,exposure,strict=False,preselected=True)
            m={k:v for k,v in m.items() if k!='status'}
            rows.extend(dict(spec='same_rows_'+exposure+'-'+endpoint,family='coverage',endpoint=endpoint,
                             exposure=exposure,adjustment='intersection of both within-cell supported sets',**m,**r)
                        for r in estimates)
    save(out,'continuous_cell_support',pd.concat(cells,ignore_index=True))
    save(out,'continuous_exposure_diagnostics',cov_rows)
    return rows


def retrosheet_first_swing(play_pitch_string, actor_changed=False):
    """Candidate pitch-string decoder for synthetic/guardian fixtures only."""
    if actor_changed or not isinstance(play_pitch_string,str):
        return np.nan
    for symbol in play_pitch_string.upper():
        if symbol in '+*.123>ANV' or symbol.isspace():
            continue
        if symbol in 'F L M O Q R S T X Y'.replace(' ',''):
            return 1.0
        if symbol in 'B C H I P'.replace(' ',''):
            return 0.0
        # The first event may have been a pitch. Skipping it would change the target.
        return np.nan
    return np.nan
