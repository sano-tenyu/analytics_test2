"""Register observable risk sets and common-support counts, without fitting hypotheses."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
ROOT=Path('output/phase_k_r3_2_r_reconstruction_20261219')
D=ROOT/'05_reconstructed_datasets_v2'
O=ROOT/'09_pitcher_hypotheses'
def read(n,**kwargs):return pd.read_csv(D/(n+'.csv.gz'),low_memory=False,**kwargs)
def save(x,n):x.to_csv(O/(n+'.csv.gz'),index=False)
def count(x):return int(x.sum())
def main():
    a=read('pitcher_appearances')
    c=read('pitcher_appearance_context')
    y=read('pitcher_appearance_outcomes')
    h=read('pitcher_appearance_history')
    e=read('pitcher_appearance_events')
    f=read('pitcher_segment_followup')
    seg=read('pitcher_appearance_segments')
    halves=read('offensive_half_innings')
    fire=read('pitcher_fireman_opportunities')
    ir=read('pitcher_inherited_runners')
    p06=a.merge(c,on=['appearance_id','game_pk','venue_id','venue_name'],validate='one_to_one').merge(y,on=['appearance_id','game_pk'],validate='one_to_one',suffixes=('','_outcome')).merge(h,on=['appearance_id','game_pk'],validate='one_to_one')
    p06['official_comparison']=p06.official_save_result.isin(['save','blown_save'])
    p06['prior_attack_observed']=p06.previous_attack_half_id.notna()
    p06['research_entry_eligible']=p06.entry_save_related_proxy_status.eq('eligible')
    p06['P06_A']=p06.official_comparison & p06.prior_attack_observed
    p06['P06_B']=p06.research_entry_eligible & p06.prior_attack_observed & p06.research_lead_maintained.notna()
    p06['P06_C']=p06.research_entry_eligible & p06.prior_attack_observed
    p06['observed_ends_game']=p06.exit_event_order.eq(p06.game_pk.map(e.groupby('game_pk').event_order.max()))
    p06['exit_tied']=p06.exit_margin.eq(0);p06['exit_behind']=p06.exit_margin.lt(0)
    p06['lead_lost']=p06.research_lead_maintained.eq(False)&p06.entry_margin.gt(0)
    p06['intervening_defense_count']=p06.appearance_id.map(read('pitcher_pre_entry_defense_event_map').groupby('appearance_id').size()).fillna(0).astype(int)
    p06['intervening_status']=np.where(~p06.prior_attack_observed,'no_prior_attack',np.where(p06.intervening_defense_count.gt(0),'observed','no_intervening_events'))
    save(p06,'P06_cohorts')
    cross=p06.groupby(['dataset_split','official_comparison','entry_save_related_proxy_status'],dropna=False).size().reset_index(name='count')
    cross.to_csv(O/'P06_crosswalk.csv',index=False)
    outcome=p06.loc[p06.research_entry_eligible].groupby('dataset_split').agg(n=('appearance_id','size'),save=('official_save','sum'),blown=('official_blown_save','sum'),hold=('official_hold','sum'),lead_maintained=('research_lead_maintained',lambda x:x.eq(True).sum()),lead_lost=('lead_lost','sum'),exit_tied=('exit_tied','sum'),exit_behind=('exit_behind','sum'),ends_game=('observed_ends_game','sum'))
    outcome.to_csv(O/'P06_outcome_classification.csv')
    # Strictly pre-entry S for P06, a single common feature cohort for all nested comparisons.
    cohort=p06.loc[p06.P06_A|p06.P06_B|p06.P06_C,['appearance_id','dataset_split','P06_A','P06_B','P06_C','entry_margin','entry_inning','entry_half','entry_outs','entry_runner_1','entry_runner_2','entry_runner_3','prior_attack_observed','intervening_status']]
    save(cohort,'P06_common_candidate_cohort')
    # Project prior-official counts into lagged ability rates; division by zero stays missing.
    ability=h.copy()
    for window in ['season','last3','last5','last10']:
        bf=ability[f'{window}_battersFaced'].replace(0,np.nan);outs=ability[f'{window}_outs'].replace(0,np.nan)
        ability[f'{window}_K_pct']=ability[f'{window}_strikeOuts']/bf
        ability[f'{window}_BB_pct']=ability[f'{window}_baseOnBalls']/bf
        ability[f'{window}_K_minus_BB_pct']=ability[f'{window}_K_pct']-ability[f'{window}_BB_pct']
        ability[f'{window}_WHIP']=3*(ability[f'{window}_hits']+ability[f'{window}_baseOnBalls'])/outs
        for m in ['strikeOuts','baseOnBalls','homeRuns']:ability[f'{window}_{m}_per9']=27*ability[f'{window}_{m}']/outs
    save(ability,'prior_ability_and_load')
    # S at origin uses actual exit score and half context, not eventual future outcome.
    last=e.set_index('event_id')
    end=e.set_index(['game_pk','event_order'])
    seg=seg.merge(a[['appearance_id','dataset_split','pitching_team_id','official_starter']],on='appearance_id',validate='many_to_one')
    start=e[['game_pk','event_order','attack_LI_before','runner_1_before','runner_2_before','runner_3_before']]
    exitcols=['game_pk','event_order','inning','inning_half','home_after','away_after','fielding_team_id','pa_result','outs_after']
    exit_state=e[exitcols].rename(columns={'event_order':'end_order'})
    seg=seg.merge(exit_state,on=['game_pk','end_order'],validate='many_to_one')
    seg['fielding_margin']=(seg.home_after-seg.away_after).where(seg.inning_half.eq('top'),seg.away_after-seg.home_after)
    seg['stratum']=seg.inning.astype(str)+'|'+seg.inning_half+'|'+seg.fielding_margin.clip(-4,4).astype(str)
    full=seg.merge(halves[['half_id','first_event_order','last_event_order']],on='half_id',validate='many_to_one')
    full['full_half']=(full.start_order.eq(full.first_event_order)&full.end_order.eq(full.last_event_order))
    nxt=f.loc[f.direction.eq('attack')].merge(full,on=['segment_id','appearance_id','game_pk'],validate='one_to_one')
    # Eligible counts and overlap using only pre-outcome states. Two groups need >=2 in a stratum.
    flows=[]
    def register(hyp,raw,eligible,observed,exposure,definition):
        q=raw.loc[eligible].copy();q['exposure']=exposure.loc[q.index];q['observed']=observed.loc[q.index]
        q=q[q.exposure.notna()];support=[]
        for split,d in q.groupby('dataset_split'):
            seen=d[d.observed];groups=seen.groupby(['stratum','exposure']).size().unstack(fill_value=0).reindex(columns=[0,1],fill_value=0)
            good=groups.index[groups.ge(2).all(axis=1)]
            usable=seen[seen.stratum.isin(good)].copy()
            flows.append(dict(hypothesis=hyp,split=split,raw=int(raw.dataset_split.eq(split).sum()),eligible=len(d),history_observed=len(d),future_observed=len(seen),group_0=count(seen.exposure.eq(0)),group_1=count(seen.exposure.eq(1)),support_group_0=count(usable.exposure.eq(0)),support_group_1=count(usable.exposure.eq(1)),analysis_candidate=len(usable),status='B' if min(count(usable.exposure.eq(0)),count(usable.exposure.eq(1)))>=20 else 'C',definition=definition))
            usable['hypothesis']=hyp;support.append(usable)
        if support:save(pd.concat(support),hyp+'_support_cohort')
    yes=pd.Series(True,index=nxt.index)
    register('P01',nxt,nxt.full_half,nxt.observed,nxt.runs.eq(0).astype(int),'full defensive half: no runs versus runs; next attack scoring')
    register('P02',nxt,nxt.full_half&nxt.runs.eq(0),nxt.observed,nxt.three_up_three_down.astype(int),'full zero-run half: 3-up/3-down versus other zero-run; next attack')
    # Fireman is resolved at the completed defensive-half end, where next offense is observable.
    z=nxt.merge(fire[['appearance_id','eligibility_status','outcome']],on='appearance_id',validate='many_to_one')
    register('P03',z,z.eligibility_status.eq('eligible')&z.outcome.isin(['success','failure']),z.observed,z.outcome.eq('success').astype(int),'inherited runner success versus failure, completed segment; resolution timing needs review')
    register('P04',nxt,nxt.pa_result.notna(),nxt.observed,nxt.pa_result.isin(['strikeout','strikeout_double_play']).astype(int),'terminal strikeout versus other PA; next own offense, action-specific denominator followup')
    # P07 at next appearance entry: prior streak and current official runs.
    p07=p06.copy();p07['stratum']=p07.entry_inning.astype(str)+'|'+p07.entry_half+'|'+p07.entry_margin.clip(-4,4).astype(str)+'|'+p07.entry_outs.astype(str)+'|'+p07.official_starter.astype(str)
    register('P07',p07,p07.prior_appearance_count.ge(2),p07.official_zero_runs.notna(),p07.consecutive_prior_zero_run_appearances.ge(2).astype(int),'at least 2 prior appearances; consecutive >=2 vs <2; current appearance no runs')
    # P08 uses average confirmed PA-start empirical LI during segment; threshold 1 fixed by normalizer.
    metrics=e.groupby('segment_id').agg(mean_LI=('attack_LI_before','mean'),n_RE24=('attack_RE24_pa','count'),sum_RE24=('attack_RE24_pa','sum')).reset_index()
    q=nxt.merge(metrics,on='segment_id',validate='many_to_one')
    register('P08',q,q.runs.eq(0)&q.mean_LI.notna(),q.observed,q.mean_LI.ge(1).astype(int),'zero run segment; mean empirical LI >=1 vs <1')
    register('P11',q,q.n_RE24.eq(q.pa_count)&q.pa_count.gt(0),q.observed,q.sum_RE24.lt(0).astype(int),'complete boundary RE24, negative attack RE24 versus >=0; next attack; compare zero-run as baseline')
    register('P12',q,q.full_half,q.observed,q.official_starter.astype(int),'starter vs relief, next attack; role interactions with runs, same common support')
    pd.DataFrame(flows).to_csv(O/'hypothesis_support_counts.csv',index=False)
    registry=pd.read_csv('output/phase_k_r3_2_comprehensive_review_20261218/pitcher_hypothesis_registry.csv')
    registry['reconstruction_status']=registry.hypothesis_id.map({'P01':'B','P02':'B','P03':'C','P04':'C','P05':'C','P06':'B','P07':'B','P08':'B','P09':'C','P10':'C','P11':'B','P12':'B'})
    registry['constraint']='No hypothesis fits; compare same outcome and origin, chronological train/validation; game and pitcher cluster; BH within fixed hypothesis families; unobserved opportunities not zero; assess support before estimation'
    registry.to_csv(O/'pitcher_hypothesis_specifications.csv',index=False)
    print('P06',p06[['P06_A','P06_B','P06_C','research_entry_eligible']].sum().to_dict(),flush=True)
if __name__=='__main__':main()
