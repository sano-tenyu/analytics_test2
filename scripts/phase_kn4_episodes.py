"""Build and evaluate pre-registered event branches with separate observation clocks."""
import numpy as np
import pandas as pd

from phase_kn2_input import KEY, flag
from phase_kn2_analysis import slope as kn3_slope
from phase_kn2_models import matrix
from phase_kn3_data import CLOCKS, history, lookup, save, target_index
from phase_kn3_relationships import next_on_opposite_side
from phase_kn4_stats import CELLS, COVARIATES, exact, dose, interaction

HORIZONS=(1,2,3,5,10)
ENDPOINTS={
 'support':('zone_rate','reach','ball_rate','first_strike','first_ff','ff_rate','plate_x_first','plate_x_spread','walk',
            'strikeout','hit','long_hit','runs','run_residual'),
 'escape':('first_swing','reach','swing_rate','zone_swing','chase_rate','first_take','hit','long_hit','walk','strikeout','half_scored','half_runs'),
 'concede':('zone_rate','reach','ball_rate','first_strike','first_ff','ff_rate','plate_x_first','plate_x_spread','walk',
            'strikeout','hit','long_hit','scored','run_residual'),
}
UNITS={'plate_x_first':'feet','plate_x_spread':'feet','plate_z_mean':'feet','runs':'runs','half_runs':'runs','run_residual':'runs'}
CONDITIONS=('late','close','opening_pitcher','high_prior_workload','away')


def at(f,index,name):
    return pd.Series(f[name].reindex(index.to_numpy()).to_numpy(),index=index.index)


def before(f,i):
    return pd.DataFrame(dict(inning=at(f,i,'inning'),side=at(f,i,'home_bat'),margin=at(f,i,'offense_pre_margin'),
                             outs=at(f,i,'outs_before'),bases=at(f,i,'runner_state_before')),index=i.index)


def after(f,i):
    return pd.DataFrame(dict(inning=at(f,i,'inning'),side=at(f,i,'home_bat'),margin=at(f,i,'gap_post'),
                             outs=at(f,i,'outs_after'),bases=at(f,i,'runner_state_after')),index=i.index)


def target_at(f,i,lag,clock='T01'):
    if lag==0:
        return i
    return target_index(f,clock,lag).reindex(i.to_numpy()).set_axis(i.index)


def reference(f,indices):
    b=pd.DataFrame(index=indices.index)
    cols={'game_pk':'game_pk','batter_id':'batter_start','pitcher_id':'pitcher_start','block':'block',
          'batter_prior':'bat_prior','pitcher_prior':'pit_prior','starter':'starter','pitch_load':'pitch_load',
          'bf_load':'bf_load','same_hand':'same_hand','game_date':'game_date','origin_pitcher':'pitcher_start'}
    for name,source in cols.items():
        b[name]=at(f,indices,source)
    b['pitch_load']=b.pitch_load.fillna(-1)
    b['bf_load']=b.bf_load.fillna(-1)
    return b


def merge_episode(f,raw,name,origin,target,prev,continuing,arm,pre,post):
    data=reference(f,target)
    data['origin_index']=origin
    data['target_index']=target
    data['previous_index']=prev
    data['same_pitcher']=continuing
    data['exposure']=arm
    data['origin_pitcher']=at(f,prev,'pitcher_start')
    data['clock']='T08→T01' if name!='concede' else 'T01/T06'
    data['event']=name
    data['completed_origin']=raw
    for col in CELLS:
        data['pre_'+col]=pre[col]
        data['post_'+col]=post[col]
    data['importance_proxy']=pre.inning.ge(7)&pre.margin.abs().le(1)
    data['late']=post.inning.ge(7)
    data['close']=post.margin.abs().le(1)
    data['opening_pitcher']=data.starter.eq(1)
    data['high_prior_workload']=data.pitch_load.ge(50)
    data['away']=post.side.eq(0)
    return data


def build_episodes(f,half,out):
    summary=[]
    start=pd.Series(f.index[f.half_first],index=pd.MultiIndex.from_frame(f.loc[f.half_first,['game_pk','half_inning_index']]))
    variants={}
    # The score at a completed half is taken before any following PA or intervening scoring.
    for name in ('support','escape'):
        i=half.next_index
        prior=target_index(f,'T04',-1).reindex(i.to_numpy()).set_axis(i.index)
        old=at(f,prior,'pitcher_end')
        new=at(f,i,'pitcher_start')
        old_stint=at(f,prior,'pitcher_stint')
        new_stint=at(f,i,'pitcher_stint')
        cont=old.eq(new)&old_stint.eq(new_stint)&at(f,prior,'clean_actor').eq(True)
        # For escape after an opponent's half, the focal defense pitcher is the terminal pitcher.
        focal=pd.Series(half.index,index=half.index) if name=='escape' else prior
        if name=='escape':
            cont=at(f,focal,'clean_actor').eq(True)
        cond=(half.half_complete&half.score_valid&half.no_gap&half.next_team_valid&
              half.has_confirmed_events&half.inning.le(9)&at(f,i,'half_first').eq(True)&at(f,i,'outs_before').eq(0)&
              at(f,i,'runner_state_before').eq(0)&at(f,i,'clean_actor').eq(True)&
              at(f,i,'home_score_before').eq(half.home_score_after)&at(f,i,'away_score_before').eq(half.away_score_after))
        # PA-level reach eligibility is evaluated separately from real first-pitch availability.
        if name=='support':
            arm=half.runs.gt(0).astype(float)
        else:
            arm=pd.Series(np.select([half.runs.eq(0)&half.risp,half.clean_three],[1.,0.],default=np.nan),index=half.index)
        pre=before(f,half.first_index)
        post=before(f,i)
        data=merge_episode(f,cond,name,pd.Series(half.index,index=half.index),i,focal,cont,arm,pre,post)
        data['dose_runs']=half.runs
        data['surprise']=half.PA_run_surprises if name=='support' else half.defensive_U
        data['loaded']=half.loaded
        data['two_out_loaded']=half.two_out_loaded
        data['risp']=half.risp
        data['clean_three']=half.clean_three
        data['pitch_changed_in_next_half']=~old.eq(new)&old.notna()
        data['prev_exists']=prior.notna()
        data['first_look']=half.inning.eq(1)&prior.isna()
        variants[name]=data
        for label,test in [('all_completed_half_rows',half.half_complete),('validated_boundary',cond),
                           ('exposure_defined',cond&arm.notna()),('following_pitcher_continues',cond&arm.notna()&cont),
                           ('opening_no_previous_pitcher',cond&arm.notna()&prior.isna()),
                           ('B3_B5',cond&arm.notna()&data.block.ge(3))]:
            summary.append(dict(event=name,step=label,n=int(test.sum())))
    # Event B compares scored vs scoreless with the same pre-state. A compares their post-states.
    origin=pd.Series(f.index,index=f.index)
    i=target_index(f,'T01',1)
    fpre=f.offense_pre_margin
    valid=(f.eligible&f.post_ok&f.runs.notna()&fpre.abs().le(1)&
           f.gap_post.sub(fpre).eq(f.runs)&f.inning.le(9)&i.notna()&
           at(f,i,'home_score_before').eq(f.home_score_after)&at(f,i,'away_score_before').eq(f.away_score_after)&
           at(f,i,'runner_state_before').eq(f.runner_state_after)&at(f,i,'outs_before').eq(f.outs_after))
    arm=f.runs.gt(0).astype(float)
    same=at(f,i,'pitcher_stint').eq(f.pitcher_stint)&at(f,i,'pitcher_start').eq(f.pitcher_start)&at(f,i,'clean_actor').eq(True)
    data=merge_episode(f,valid,'concede',origin,i,origin,same,arm,before(f,origin),after(f,origin))
    data['dose_runs']=f.runs
    data['surprise']=f.run_residual
    data['hit_hr']=f.events.eq('home_run')
    data['two_outs']=f.outs_before.eq(2)
    data['go_ahead']=fpre.le(0)&f.gap_post.gt(0)
    data['pitch_changed_in_next_half']=~at(f,i,'pitcher_start').eq(f.pitcher_start)&i.notna()
    data['prev_exists']=True
    data['first_look']=False
    variants['concede']=data
    for label,test in [('pre_close_PAs',fpre.abs().le(1)),('validated_adjacent_state',valid),('event_scored',valid&arm.eq(1)),
                      ('following_pitcher_continues',valid&same),('immediately_replaced',valid&data.pitch_changed_in_next_half),
                      ('B3_B5',valid&data.block.ge(3))]:
        summary.append(dict(event='concede',step=label,n=int(test.sum())))
    save(out,'opportunity_flow',summary)
    for label,d in variants.items():
        d.loc[d.completed_origin].to_csv(out/(label+'_episode_ledger.csv.gz'),index=False,mode='x',compression={'method':'gzip','mtime':0})
    return variants


def endpoints(f,out,i,name,h,restricted=True):
    clock='T01'
    if h==10:
        clock='T06' if name=='concede' and restricted else 'T03'
    j=target_at(f,i,h-1,clock)
    ref=reference(f,j)
    for k in ENDPOINTS[name]:
        if k in ('half_runs','half_scored'):
            # Whole team outcome for the follow-up half, counted once per origin at h1 only.
            head=at(f,i,'half_id')
            y=head.map(out['half_runs'])
            if k=='half_scored':
                y=y.gt(0).astype(float).where(y.notna())
            ref[k]=y if h==1 else np.nan
        else:
            ref[k]=at(f,j,k)
    ref['future_index']=j
    return ref


def comparison_frame(d,F,state='post'):
    q=d.copy()
    for c in CELLS:
        q[c]=d[state+'_'+c]
    # Actor and play-quality of each endpoint can differ from the first observed PA.
    for c in ('batter_id','pitcher_id'):
        q[c]=F[c]
    return q


def default_eligibility(d,name):
    good=d.completed_origin&d.exposure.notna()
    if name in ('support','concede'):
        good&=d.same_pitcher
    return good


def group_set(y,endpoint,ok):
    return y[endpoint].where(ok)


def kn3_reference(f,root,out):
    i=next_on_opposite_side(f)
    prim=f.origin_ok&f.block.ge(3)&f.outs_after.eq(3)&i.notna()
    a=f[['game_pk','batter_start','pitcher_start']].copy()
    a['U_mean5']=history(f,'T04')['means'][5]
    a['batter_start']=at(f,i,'batter_start')
    a['pitcher_start']=at(f,i,'pitcher_start')
    prior=pd.read_csv(root/'effect_estimates.csv').set_index('spec')
    rows=[]
    for endpoint in ('first_swing','reach'):
        y=at(f,i,endpoint)
        ok=prim&y.notna()
        spec='defense_to_offense-'+endpoint
        z=kn3_slope(a,matrix(f,post=True,extended=True),1,y.to_numpy(),ok.to_numpy(),spec)
        old=prior.loc[spec]
        for k in ('n','effect_pp','ci_low_pp','ci_high_pp'):
            if not np.isclose(z[k],old[k]):
                raise ValueError(f'K-N3 replay mismatch: {spec} {k}')
        rows.append(dict(**z,existing_q=old.q,family_size=old.family_size,source='K-N3 action_and_spillover'))
    save(out,'kn3_direction_replay',rows)


def evaluate(f,half,variants,out):
    rows,balances,descriptives,coverage,planned=[],[],[],[],[]
    out_reference={'half_runs':half.runs.where(half.half_complete&half.score_valid).set_axis(half.half_id)}
    follow={}
    def store(t,endpoint,spec,family,model='exact',diagnostics=False,display=None):
        unit=UNITS.get(endpoint,'pp')
        if display is None:
            display=100 if unit=='pp' else 1
        result,score,bal=exact(t,diagnostics=diagnostics,adjusted=model=='covariate sensitivity',display=display)
        row=dict(spec=spec,family=family,endpoint=endpoint,units=unit,method=model,**result)
        rows.append(row)
        if diagnostics:
            balances.extend(dict(spec=spec,**r) for r in bal)
        return row,score

    for name,d in variants.items():
        endpoint=ENDPOINTS[name][0]
        per_h={h:endpoints(f,out_reference,d.target_index,name,h) for h in HORIZONS}
        follow[name]=per_h
        eligible=default_eligibility(d,name)
        eval_ok=eligible&d.block.ge(3)
        for h,F in per_h.items():
            valid=F.future_index.notna()
            if name in ('support','concede'):
                valid &= F.pitcher_id.eq(d.pitcher_id)
                valid &= at(f,F.future_index,'pitcher_stint').eq(at(f,d.target_index,'pitcher_stint'))
            groups={'eligible':eval_ok,'found_future':eval_ok&valid}
            for y in (endpoint,'reach'):
                groups[y]=eval_ok&valid&F[y].notna()
            for label,keep in groups.items():
                coverage.append(dict(event=name,h=h,step=label,n=int(keep.sum()),E=int((keep&d.exposure.eq(1)).sum()),
                                     C=int((keep&d.exposure.eq(0)).sum()),games=d.loc[keep,'game_pk'].nunique()))
            q=comparison_frame(d,F)
            for y in ENDPOINTS[name] if h==1 else (endpoint,'reach'):
                q['y']=F[y]
                family='primary' if h==1 and y in (endpoint,'reach') else 'endpoints' if h==1 else 'horizons'
                store(q[eval_ok&valid],y,f'{name}-A-h{h}-{y}',family,diagnostics=h==1 and y in (endpoint,'reach'))
                if h==1 and y in (endpoint,'reach'):
                    p=comparison_frame(d,F,'pre')
                    p['y']=F[y]
                    store(p[eval_ok&valid],y,f'{name}-B-h1-{y}','pre_state')
                    store(q[eval_ok&valid],y,f'{name}-A-h1-adjusted-{y}','adjusted','covariate sensitivity')
        # A-type common-h sample and true h5−h1 within-origin contrast.
        for endpoint_name in (endpoint,'reach'):
            both=eval_ok.copy()
            for h in (1,3,5):
                F=per_h[h]
                both&=F[endpoint_name].notna()
                if name in ('support','concede'):
                    both&=F.pitcher_id.eq(d.pitcher_id)&at(f,F.future_index,'pitcher_stint').eq(at(f,d.target_index,'pitcher_stint'))
            for h in (1,3,5):
                F=per_h[h]
                q=comparison_frame(d,F)
                q['y']=F[endpoint_name]
                store(q[both],endpoint_name,f'{name}-COMMON-h{h}-{endpoint_name}','common_horizon')
            q=comparison_frame(d,per_h[5])
            q['y']=per_h[5][endpoint_name]-per_h[1][endpoint_name]
            store(q[both],endpoint_name,f'{name}-COMMON-h5-minus-h1-{endpoint_name}','common_horizon')
        F=per_h[1]
        # Shared action+result denominator as a sensitivity distinct from primary endpoints.
        both=eval_ok&F[endpoint].notna()&F.reach.notna()
        for y in (endpoint,'reach'):
            q=comparison_frame(d,F);q['y']=F[y]
            store(q[both],y,f'{name}-COMMON-ENDPOINTS-{y}','common_action_and_result')
        for variable,step in [('dose_runs',1),('surprise',.10)]:
            q=comparison_frame(d,F)
            for y in (endpoint,'reach'):
                q['y']=F[y]
                masks={'all':d.completed_origin&d.block.ge(3)}
                if name in ('support','concede'):
                    masks['all']&=d.same_pitcher
                if variable=='surprise':
                    masks.update(success=masks['all']&d.surprise.gt(0),failure=masks['all']&d.surprise.lt(0),
                                 high_proxy=masks['all']&d.importance_proxy,other_proxy=masks['all']&~d.importance_proxy)
                for branch,ok in masks.items():
                    rows.append(dict(spec=f'{name}-dose-{variable}-{branch}-{y}',family='dose',endpoint=y,units='pp',
                                     method='state strata + continuous covariates',**dose(q[ok],variable,step)))
        if name=='escape':
            alternatives={'loaded_vs_clean':d.loaded,'two_out_loaded_vs_clean':d.two_out_loaded}
            for label,exposed in alternatives.items():
                q=comparison_frame(d,F)
                q['exposure']=pd.Series(np.select([exposed&d.dose_runs.eq(0),d.clean_three],[1.,0.],default=np.nan),index=d.index)
                for y in (endpoint,'reach','half_scored'):
                    q['y']=F[y]
                    store(q[d.completed_origin&d.block.ge(3)],y,f'{name}-{label}-{y}','event_subtypes')
        else:
            for label,branch in [('new_pitcher',~d.same_pitcher&d.prev_exists),('opening',d.opening_pitcher),('relief',~d.opening_pitcher)]:
                q=comparison_frame(d,F)
                for y in (endpoint,'reach'):
                    q['y']=F[y]
                    store(q[d.completed_origin&d.block.ge(3)&branch],y,f'{name}-{label}-{y}','actor_sensitivity')
        # Before/after sketches on the same defensive pitcher. Negative steps do not include the origin PA.
        if name in ('support','concede'):
            initial=d.previous_index
            for rel in (-3,-2,-1,0,1,2,3,5):
                i=target_at(f,initial,rel if rel<0 else 0,'T06') if rel<0 else target_at(f,d.target_index,rel,'T06')
                keep=eval_ok&at(f,i,'pitcher_start').eq(d.pitcher_id)
                for y in (endpoint,'reach','ball_rate','strikeout'):
                    z=at(f,i,y)
                    for arm in (0,1):
                        v=z[keep&d.exposure.eq(arm)]
                        descriptives.append(dict(event=name,step=rel,arm=arm,endpoint=y,n=int(v.notna().sum()),mean=v.mean()))
            q=comparison_frame(d,F)
            base=target_at(f,d.previous_index,-1 if name=='concede' else 0,'T06')
            proper=eval_ok&at(f,base,'pitcher_start').eq(d.pitcher_id)
            for y in (endpoint,'reach'):
                q['y']=F[y]-at(f,base,y)
                store(q[proper],y,f'{name}-C-paired-pre-post-{y}','within_pitcher_change')

        # B3/B4 condition discovery; save all interactions, freeze only after this stage.
        for condition in CONDITIONS:
            q=comparison_frame(d,F)
            q['y']=F[endpoint]
            discovery=eligible&d.block.isin([3,4])
            iadd,ie,_=exact(q[discovery&d[condition]])
            oadd,oe,_=exact(q[discovery&~d[condition]])
            effect=interaction(ie,oe)
            planned.append(dict(event=name,condition=condition,endpoint=endpoint,n_in=iadd['n'],n_out=oadd['n'],
                                can_rank=min(iadd['n'],oadd['n'])>=200 and effect.get('status')=='estimated',**effect))
    save(out,'coverage',coverage)
    save(out,'pitcher_pre_post',descriptives)
    save(out,'covariate_balance',balances)
    candidates=pd.DataFrame(planned)
    save(out,'condition_discovery',candidates)
    chosen=candidates[candidates.can_rank].assign(rank_value=lambda x:x.effect.abs()).sort_values(['event','rank_value','condition'],ascending=[True,False,True])
    frozen=chosen.drop_duplicates('event')
    save(out,'frozen_conditions',frozen)
    for c in frozen.itertuples():
        d=variants[c.event]
        F=follow[c.event][1]
        q=comparison_frame(d,F)
        q['y']=F[c.endpoint]
        in_b5=default_eligibility(d,c.event)&d.block.eq(5)
        ia,x,_=exact(q[in_b5&d[c.condition]])
        oa,y,_=exact(q[in_b5&~d[c.condition]])
        effect=interaction(x,y) if min(ia['n'],oa['n'])>=200 else dict(status='hold_internal_support')
        rows.append(dict(spec=f'{c.event}-B5-{c.condition}',family='internal_discovery',endpoint=c.endpoint,units='pp',
                         method='frozen inside minus outside with joint clusters',event=c.event,condition=c.condition,
                         n=ia['n']+oa['n'],n_in=ia['n'],n_out=oa['n'],discovery_effect=c.effect,**effect))
    return rows,follow
