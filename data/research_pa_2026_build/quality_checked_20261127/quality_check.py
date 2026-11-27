"""Reproducible PA quality audit. Reads protected sources; never builds S/H/Y.

Run prepare.py first when inputs change. Cached MLB PBP is reused offline.
Outputs are atomic so an interrupted run can safely be repeated.
"""
from prepare import *
from collections import Counter
import numpy as np

K=['game_pk','at_bat_number']
def js(x): return json.dumps(x,ensure_ascii=False,default=lambda v: v.item() if hasattr(v,'item') else str(v))
def save(df,name):
    p=ROOT/name; tmp=p.with_suffix('.tmp');df.to_csv(tmp,index=False,encoding='utf-8-sig');tmp.replace(p)
def plays_from(j):return j.get('allPlays',j.get('liveData',{}).get('plays',{}).get('allPlays',[]))
def event_type(p):return p.get('result',{}).get('eventType','')
def nonpa(p):return event_type(p).startswith(('caught_stealing','pickoff','stolen_base')) or event_type(p) in {'other_out','wild_pitch','passed_ball','balk'}
def provenance(game,pa,checked=True):
    return dict(source='mlb_play_by_play' if checked else 'statcast_raw',source_detail=f'https://statsapi.mlb.com/api/v1/game/{game}/playByPlay#allPlays.atBatIndex={pa-1}' if checked else str(rawpath),official_pbp_checked=int(checked),confidence='confirmed' if checked else 'unknown')

def run():
    a,e,d,oldsample=read(); original=a.copy(deep=True)
    rawgroups=d.groupby(K,sort=False).indices
    def raw(key):return d.iloc[rawgroups[key]]
    ai={tuple(v):i for i,v in enumerate(a[K].to_numpy())}
    cache={};manifest=[]
    for game in pd.read_csv(ROOT/'target_games.csv').game_pk:
        paths=[OLD/'pbp_cache'/f'{game}.json',ROOT/'pbp_cache'/f'{game}.json']
        path=next((p for p in paths if p.exists()),None)
        if path:
            pp=plays_from(json.loads(path.read_text()));cache[int(game)]={p['atBatIndex']+1:p for p in pp}
            manifest.append(dict(game_pk=int(game),path=str(path),sha256=sha(path),plays=len(pp)))
    save(pd.DataFrame(manifest),'official_source_manifest.csv')
    def play(key):return cache.get(int(key[0]),{}).get(int(key[1]),{})
    # Check result, end identity, inning and end scores on every PA in cached games.
    official=[]
    for r in a[a.game_pk.isin(cache)].itertuples():
        p=play((r.game_pk,r.at_bat_number));m=p.get('matchup',{});v=p.get('result',{});ab=p.get('about',{})
        conflicts=[]
        if not p: conflicts.append('official_play_missing')
        else:
            if r.pa_status=='completed' and event_type(p)!=r.events: conflicts.append('terminal_result_conflict')
            if m.get('batter',{}).get('id')!=r.batter_end:conflicts.append('terminal_batter_conflict')
            if m.get('pitcher',{}).get('id')!=r.pitcher_end:conflicts.append('terminal_pitcher_conflict')
            if ab.get('inning')!=r.inning or ('Top' if ab.get('isTopInning') else 'Bot')!=r.inning_topbot:conflicts.append('inning_conflict')
            if v.get('homeScore')!=r.home_score_after or v.get('awayScore')!=r.away_score_after:conflicts.append('official_end_score_conflict')
        official.append(dict(game_pk=r.game_pk,at_bat_number=r.at_bat_number,official_event_quality=event_type(p),official_terminal_batter=m.get('batter',{}).get('id'),official_terminal_pitcher=m.get('pitcher',{}).get('id'),quality_outs_after=p.get('count',{}).get('outs'),quality_runner_state_after=''.join(str(int(bool(m.get(n)))) for n in ['postOnFirst','postOnSecond','postOnThird']) if p else None,quality_home_score_after=v.get('homeScore'),quality_away_score_after=v.get('awayScore'),official_conflicts='|'.join(conflicts),**provenance(r.game_pk,r.at_bat_number,bool(p))))
    off=pd.DataFrame(official);save(off,'official_pa_comparison.csv');oi=off.set_index(K)
    def basic(key):
        r=a.loc[ai[key]]; rr=raw(key);p=play(key); nxt=a.iloc[ai[key]+1] if ai[key]+1<len(a) and a.iloc[ai[key]+1].game_pk==key[0] else None
        return dict(**{n:r[n] for n in ['game_pk','at_bat_number','game_date','inning','inning_topbot','batter_start','batter_end','pitcher_start','pitcher_end','pa_status','events','pitches_in_pa','description_terminal','outs_before','runner_state_before','home_score_before','away_score_before','home_score_after','away_score_after']},next_at_bat_number=nxt.at_bat_number if nxt is not None else None,next_batter=nxt.batter_start if nxt is not None else None,next_pitcher=nxt.pitcher_start if nxt is not None else None,next_inning=nxt.inning if nxt is not None else None,next_half=nxt.inning_topbot if nxt is not None else None,official_event=event_type(p),official_outs=p.get('count',{}).get('outs'),official_description=p.get('result',{}).get('description'),official_actions_json=js([x for x in p.get('playEvents',[]) if x.get('type')!='pitch']),**provenance(*key,bool(p)))

    gaps=[]
    for r in pd.read_csv(ROOT/'gap_candidates.csv').to_dict('records'):
        game,n=int(r['game_pk']),int(r['missing_at_bat_number']);p=play((game,n));m=p.get('matchup',{});v=p.get('result',{})
        actual=[x for x in p.get('playEvents',[]) if x.get('type')=='pitch' and x.get('isPitch')]
        reason='non_pitch_event' if p and not actual and nonpa(p) and p.get('count',{}).get('outs')==3 else 'missing_pa' if p and not nonpa(p) and event_type(p) else 'unknown'
        r.update(pa_gap_reason=reason,official_play_exists=int(bool(p)),official_event=event_type(p),official_pitch_count=len(actual),official_outs=p.get('count',{}).get('outs'),official_inning=p.get('about',{}).get('inning'),official_half='Top' if p.get('about',{}).get('isTopInning') else 'Bot',official_batter=m.get('batter',{}).get('id'),official_pitcher=m.get('pitcher',{}).get('id'),official_home_score=v.get('homeScore'),official_away_score=v.get('awayScore'),official_description=v.get('description'),affects_completed_pa_count=int(reason!='non_pitch_event'),count_as_completed_pa_for_sequence=int(reason=='missing_pa'),official_actions_json=js(p.get('playEvents',[])),**provenance(game,n,bool(p)));gaps.append(r)
    gap=pd.DataFrame(gaps);save(gap,'pa_gap_review_2026.csv')
    save(gap[gap.pa_gap_reason.eq('missing_pa')],'missing_completed_pa_supplement.csv')
    save(gap[gap.pa_gap_reason.eq('non_pitch_event')],'gap_non_pa_events_2026.csv')

    incomplete=[]
    for r in a[a.pa_status.ne('completed')].itertuples():
        key=(r.game_pk,r.at_bat_number);b=basic(key);p=play(key)
        third_out=any(x.get('movement',{}).get('isOut') and x.get('movement',{}).get('outNumber')==3 and x.get('details',{}).get('runner',{}).get('id')!=r.batter_end for x in p.get('runners',[]))
        endbyrunner=nonpa(p) and p.get('count',{}).get('outs')==3 and third_out
        walkoff=nonpa(p) and r.inning>=9 and r.inning_topbot=='Bot' and r.at_bat_number==max(cache[r.game_pk]) and r.home_score_before<=r.away_score_before and r.home_score_after>r.away_score_after and any(x.get('details',{}).get('isScoringEvent') for x in p.get('runners',[]))
        reason=('inning_end' if r.pa_status=='truncated' else 'inning_ended_by_baserunning') if endbyrunner else 'unknown'
        if walkoff:reason='other' if r.pa_status=='truncated' else 'walkoff_before_pa_completion'
        b.update(classification=reason,classification_detail='walkoff_before_pa_completion' if walkoff else 'runner_third_out' if endbyrunner else 'unknown',count_as_completed_pa_for_sequence=0,completed_pa_confirmed_absent=int(endbyrunner or walkoff),batter_changed_in_raw=int(r.multi_batter_pa),pitcher_changed_in_raw=int(r.multi_pitcher_pa),injury_context_present=int(any('injur' in x.get('details',{}).get('description','').lower() for x in p.get('playEvents',[]))))
        if reason=='unknown':b['confidence']='unknown'
        incomplete.append(b)
    inc=pd.DataFrame(incomplete);save(inc[inc.pa_status.eq('truncated')],'truncated_pa_review_2026.csv');save(inc[inc.pa_status.eq('terminal_event_missing')],'terminal_missing_review_2026.csv')

    noncompleted_scores=[]
    for r in inc.itertuples():
        p=play((r.game_pk,r.at_bat_number))
        for x in p.get('runners',[]):
            if x.get('details',{}).get('isScoringEvent') and not x.get('movement',{}).get('isOut'):
                det=x['details'];noncompleted_scores.append(dict(game_pk=r.game_pk,at_bat_number=r.at_bat_number,pbp_event_index=det.get('playIndex'),runner_id=det.get('runner',{}).get('id'),event_type=det.get('eventType'),official_result_description=p['result'].get('description'),scoring_runs=1,already_in_pa_score_delta=int(r.home_score_after+r.away_score_after>r.home_score_before+r.away_score_before),usage='Retain in score timeline even though PA is not completed; reconcile before adding to PA score totals',runner_movement_json=js(x),**provenance(r.game_pk,r.at_bat_number)))
    save(pd.DataFrame(noncompleted_scores),'noncompleted_pa_scoring_events_2026.csv')
    multi={}
    for who in ['pitcher','batter']:
        rows=[]
        for r in a[a[f'multi_{who}_pa'].eq(1)].itertuples():
            key=(r.game_pk,r.at_bat_number);b=basic(key);rr=raw(key);p=play(key)
            changes=rr.loc[rr[who].ne(rr[who].shift())].iloc[1:]
            subs=[x for x in p.get('playEvents',[]) if x.get('details',{}).get('eventType')==('pitching_substitution' if who=='pitcher' else 'offensive_substitution') and (who=='pitcher' or str(x.get('position',{}).get('code'))=='11')]
            ids=set(rr[who].astype(int));subids={x.get('player',{}).get('id') for x in subs}
            verified=set(changes[who].astype(int)).issubset(subids)
            context=[x for x in p.get('playEvents',[]) if any(t in x.get('details',{}).get('description','').lower() for t in ['injur','eject'])]
            b.update(player_count=len(ids),raw_player_ids=js(rr[who].drop_duplicates().tolist()),change_pitch_numbers=js(changes.pitch_number.tolist()),official_substitutions_json=js(subs),official_substitution_verified=int(verified),substitution_context_json=js(context),substitution_reason='injury_or_ejection_context' if context else 'reason_unspecified',classification='substitution_verified' if verified else 'unknown',usable_for_team_pa_sequence=int(r.pa_status=='completed' and not nonpa(p)),usable_for_single_player_analysis=0)
            if who=='batter':
                # Matchup describes terminal batter, not necessarily the player charged a strikeout.
                b.update(official_result_batter=p.get('matchup',{}).get('batter',{}).get('id'),official_credited_batter=None,official_credit_status='unknown_requires_scoring_attribution',official_credit_confidence='unknown')
            rows.append(b)
        multi[who]=pd.DataFrame(rows);save(multi[who],f'multi_{who}_review_2026.csv')

    # Map raw rows to official pitch/automatic-count observations by ordinal, only
    # when count and call families agree. Do not count pickoffs or no-pitch N rows.
    def family_raw(desc):
        if desc.startswith('automatic_'):return desc
        if desc in {'ball','blocked_ball','pitchout','intentional_ball'}:return 'ball'
        if desc.startswith('hit_into_play'):return 'inplay'
        if desc=='hit_by_pitch':return 'hbp'
        if 'foul' in desc:return 'foul'
        if 'strike' in desc or desc=='missed_bunt':return 'strike'
        return desc
    def family_off(x):
        det=x.get('details',{});code=det.get('call',{}).get('code','')
        if code=='AB':return 'automatic_ball'
        if code=='AC':return 'automatic_strike'
        if det.get('isInPlay'):return 'inplay'
        if code=='H':return 'hbp'
        if code in {'F','L','T','O','R'}:return 'foul'
        if det.get('isBall'):return 'ball'
        if det.get('isStrike'):return 'strike'
        return code
    mapping={}
    def pitchmap(key):
        if key in mapping:return mapping[key]
        rr=raw(key);p=play(key)
        pp=[x for x in p.get('playEvents',[]) if (x.get('type')=='pitch' and x.get('isPitch')) or x.get('details',{}).get('call',{}).get('code') in {'AB','AC'}]
        ok=len(pp)==len(rr) and all(family_raw(str(y.description))==family_off(x) for x,y in zip(pp,rr.itertuples()))
        mapping[key]={int(y.pitch_number):x['index'] for x,y in zip(pp,rr.itertuples())} if ok else {}
        return mapping[key]
    scores=[];scorers=[]
    for interval,r in enumerate(pd.read_csv(ROOT/'score_candidates.csv').to_dict('records'),1):
        game=int(r['game_pk']);prev=int(r['prev_at_bat_number']);cur=int(r['at_bat_number'])
        low=pitchmap((game,prev)).get(int(r['prev_pitch_number']));high=pitchmap((game,cur)).get(int(r['pitch_number']))
        selected=[]
        if low is not None and high is not None:
            for n in range(prev,cur+1):
                p=play((game,n));ev={x['index']:x for x in p.get('playEvents',[])}
                for runner in p.get('runners',[]):
                    det=runner.get('details',{});idx=det.get('playIndex');mov=runner.get('movement',{})
                    if idx is None or (n==prev and idx<=low) or (n==cur and idx>=high):continue
                    if det.get('isScoringEvent') and not mov.get('isOut'):
                        event=ev.get(idx,{})
                        selected.append(dict(game_pk=game,at_bat_number=n,pbp_event_index=idx,runner_id=det.get('runner',{}).get('id'),event_type=det.get('eventType'),description=event.get('details',{}).get('description'),inning=p.get('about',{}).get('inning'),inning_topbot='Top' if p.get('about',{}).get('isTopInning') else 'Bot',associated_with_pitch=int(event.get('type')=='pitch'),official_event_score_home=event.get('details',{}).get('homeScore'),official_event_score_away=event.get('details',{}).get('awayScore'),runner_movement_json=js(runner)))
        hh=sum(x['inning_topbot']=='Bot' for x in selected);aa=sum(x['inning_topbot']=='Top' for x in selected)
        endpoint_matches=bool(selected) and selected[-1]['official_event_score_home']==r['home_score'] and selected[-1]['official_event_score_away']==r['away_score']
        ok=(hh==r['home_delta'] and aa==r['away_delta'] and len(selected)>0 and endpoint_matches)
        types={str(x['event_type']) for x in selected}
        reason=('baserunning_event' if any(t.startswith(('stolen','pickoff','caught')) for t in types) else 'non_pitch_run') if ok else 'unknown'
        r.update(interval_id=interval,score_discontinuity_reason=reason,raw_pitch_mapping_verified=int(low is not None and high is not None),previous_official_event_index=low,next_official_event_index=high,official_scoring_runner_count=len(selected),official_home_runs=hh,official_away_runs=aa,official_score_endpoint_matches=int(endpoint_matches),official_scoring_events_json=js(selected),score_delta_reconciled=int(ok),raw_missing_play_evidence=0 if ok else None,**provenance(game,cur,bool(play((game,cur)))))
        r['confidence']='confirmed' if ok else 'unknown';scores.append(r)
        if ok:
            for x in selected:
                x.update(interval_id=interval,previous_observed_pa=prev,previous_observed_pitch=int(r['prev_pitch_number']),next_observed_pa=cur,next_observed_pitch=int(r['pitch_number']),supplemental_runs=1,interval_home_before=r['prev_post_home_score'],interval_away_before=r['prev_post_away_score'],interval_home_after=r['home_score'],interval_away_after=r['away_score'],**provenance(game,x['at_bat_number']))
                scorers.append(x)
    score=pd.DataFrame(scores);save(score,'score_discontinuity_review_2026.csv');save(pd.DataFrame(scorers),'supplemental_scoring_events_2026.csv')

    flags=['pa_number_gap_before','pa_number_gap_after','score_discontinuity_before','score_discontinuity_after','unresolved_gap','unresolved_score','official_pbp_checked','needs_manual_review','official_result_or_identity_conflict']
    for f in flags:a[f]=0
    a['is_truncated']=a.pa_status.eq('truncated').astype(int)
    a['is_completed']=a.pa_status.eq('completed').astype(int)
    a['count_as_completed_pa_for_sequence']=a.is_completed
    a['quality_source']='statcast_raw';a['quality_source_detail']=str(rawpath);a['quality_confidence']='high'
    for c in ['quality_official_event','quality_outs_after','quality_runner_state_after','quality_home_score_after','quality_away_score_after']:a[c]=pd.Series([None]*len(a),dtype=object)
    for r in off.itertuples():
        i=ai[(r.game_pk,r.at_bat_number)];a.at[i,'official_pbp_checked']=r.official_pbp_checked
        a.at[i,'official_result_or_identity_conflict']=int(bool(r.official_conflicts))
        a.at[i,'quality_source']=r.source;a.at[i,'quality_source_detail']=r.source_detail;a.at[i,'quality_confidence']=r.confidence
        a.at[i,'quality_official_event']=r.official_event_quality
        for c in ['quality_outs_after','quality_runner_state_after','quality_home_score_after','quality_away_score_after']:a.at[i,c]=getattr(r,c)
    for r in gap.itertuples():
        for n,f in [(r.previous_pa,'pa_number_gap_after'),(r.next_pa,'pa_number_gap_before')]:
            i=ai[(r.game_pk,n)];a.at[i,f]=1
            if r.pa_gap_reason in {'unknown','missing_pa'}:a.at[i,'unresolved_gap']=1
    for r in score.itertuples():
        for n,f in [(r.prev_at_bat_number,'score_discontinuity_after'),(r.at_bat_number,'score_discontinuity_before')]:
            i=ai[(r.game_pk,n)];a.at[i,f]=1
            if r.score_discontinuity_reason=='unknown':a.at[i,'unresolved_score']=1
    unknown_keys=set(map(tuple,inc.loc[inc.classification.eq('unknown'),K].to_numpy()))
    for who,tab in multi.items():unknown_keys.update(map(tuple,tab.loc[tab.classification.eq('unknown'),K].to_numpy()))
    a['special_case_unresolved']=[int(tuple(key) in unknown_keys) for key in a[K].to_numpy()]
    start=['game_pk','at_bat_number','game_date','inning','inning_topbot','batter_start','pitcher_start','stand','p_throws','outs_before','runner_state_before','home_score_before','away_score_before','bat_score_before','fld_score_before','home_we_before','we_before']
    a['missing_start_state']=a[start].isna().any(axis=1).astype(int)
    a['missing_score_state']=a[['home_score_before','away_score_before','home_score_after','away_score_after']].isna().any(axis=1).astype(int)
    a['needs_manual_review']=a[['unresolved_gap','unresolved_score','official_result_or_identity_conflict','special_case_unresolved','missing_start_state','missing_score_state']].max(axis=1)
    # Credit ambiguity is documented separately; multi-batter is already excluded
    # from generic and batter/outcome analyses, but counts as one completed team PA.
    a['official_batter_credit_unresolved']=a.multi_batter_pa
    a['needs_manual_review_for_pa_quality']=a.needs_manual_review
    a['needs_manual_review']=a[['needs_manual_review_for_pa_quality','official_batter_credit_unresolved']].max(axis=1)
    a['is_completed']=((a.is_completed==1)&(a.official_result_or_identity_conflict==0)).astype(int)
    a.loc[a.official_result_or_identity_conflict.eq(1),'count_as_completed_pa_for_sequence']=0
    reasons={'truncated':a.is_truncated.eq(1),'terminal_event_missing':a.terminal_event_missing.eq(1),'multi_pitcher':a.multi_pitcher_pa.eq(1),'multi_batter':a.multi_batter_pa.eq(1),'unresolved_gap':a.unresolved_gap.eq(1),'unresolved_score':a.unresolved_score.eq(1),'missing_start_state':a.missing_start_state.eq(1),'missing_score_state':a.missing_score_state.eq(1),'official_conflict':a.official_result_or_identity_conflict.eq(1),'special_case_unresolved':a.special_case_unresolved.eq(1),'unknown_status':~a.pa_status.isin(['completed','truncated','terminal_event_missing'])}
    a['eligibility_exclusion_reasons']=['|'.join(n for n,v in reasons.items() if v.iloc[i]) for i in range(len(a))]
    base=a.is_completed.eq(1)&a.needs_manual_review_for_pa_quality.eq(0)&a.terminal_event_missing.eq(0)
    a['analysis_eligible']=(base&a.multi_pitcher_pa.eq(0)&a.multi_batter_pa.eq(0)).astype(int)
    a['eligibility_reason']=np.where(a.analysis_eligible.eq(1),'eligible_under_documented_policy','excluded_see_multiple_reasons')
    a['eligible_pa_outcome_analysis']=(base&a.multi_batter_pa.eq(0)).astype(int)
    a['eligible_batter_behavior_analysis']=a.eligible_pa_outcome_analysis
    a['eligible_pitcher_behavior_analysis']=(base&a.multi_pitcher_pa.eq(0)).astype(int)
    a['eligible_history_sequence']=(a.is_completed.eq(1)&a.unresolved_gap.eq(0)&a.official_result_or_identity_conflict.eq(0)&a.special_case_unresolved.eq(0)).astype(int)
    a['eligible_score_history_analysis']=(base&a.missing_score_state.eq(0)).astype(int)
    a.loc[a.needs_manual_review_for_pa_quality.eq(1),'quality_confidence']='unknown'
    assert a[original.columns].equals(original), 'An original column was changed'
    assert not a.duplicated(K).any()
    save(a,'research_pa_2026_quality_checked.csv')
    issue=a[a.analysis_eligible.eq(0)|a.pa_number_gap_before.eq(1)|a.pa_number_gap_after.eq(1)|a.score_discontinuity_before.eq(1)|a.score_discontinuity_after.eq(1)]
    save(issue,'pa_quality_issues_2026.csv')
    # Detailed samples retain the full raw pitch sequence and official runners.
    selections=[]
    def add(cat,keys):
        for key in keys:selections.append((cat,tuple(map(int,key))))
    add('normal_completed',a.loc[a.analysis_eligible.eq(1)&a.official_pbp_checked.eq(1),K].head(3).to_numpy())
    for status in ['truncated','terminal_event_missing']:add(status,a.loc[a.pa_status.eq(status),K].head(3).to_numpy())
    add('walkoff_truncated',inc.loc[inc.classification_detail.eq('walkoff_before_pa_completion'),K].to_numpy())
    add('scoring_incomplete',pd.DataFrame(noncompleted_scores)[K].drop_duplicates().to_numpy())
    for who in ['pitcher','batter']:add('multi_'+who,multi[who][K].head(3).to_numpy())
    add('gap_before',gap[['game_pk','previous_pa']].head(3).to_numpy());add('gap_after',gap[['game_pk','next_pa']].head(3).to_numpy())
    add('score_discontinuity',score[K].head(3).to_numpy())
    for typ in ['stolen_base','wild_pitch']:
        ev=e[e.event_type.eq(typ)].drop_duplicates(K);add(typ,ev[K].head(3).to_numpy())
    add('required_stolen_base',[(823244,42)]);add('required_wild_pitch',[(823244,73)])
    samples=[]
    for cat,key in selections:
        rr=raw(key);r=a.loc[ai[key]];p=play(key);b=basic(key)
        comparisons={
          'pitch_count':len(rr)==r.pitches_in_pa,
          'batter_start':rr.iloc[0].batter==r.batter_start,'batter_end':rr.iloc[-1].batter==r.batter_end,
          'pitcher_start':rr.iloc[0].pitcher==r.pitcher_start,'pitcher_end':rr.iloc[-1].pitcher==r.pitcher_end,
          'inning':rr.iloc[0].inning==r.inning,'half':rr.iloc[0].inning_topbot==r.inning_topbot,
          'outs_start':rr.iloc[0].outs_when_up==r.outs_before,
          'runner_start':''.join(str(int(pd.notna(rr.iloc[0][n]))) for n in ['on_1b','on_2b','on_3b'])==r.runner_state_before,
          'home_start':rr.iloc[0].home_score==r.home_score_before,'away_start':rr.iloc[0].away_score==r.away_score_before,
          'home_end':rr.iloc[-1].post_home_score==r.home_score_after,'away_end':rr.iloc[-1].post_away_score==r.away_score_after,
          'terminal_event':str(rr.iloc[-1].events)==str(r.events)}
        b.update(category=cat,raw_pa_all_fields_match=int(all(comparisons.values())),comparison_json=js(comparisons),raw_pitch_sequence_json=rr.to_json(orient='records',force_ascii=False),official_runners_json=js(p.get('runners',[])),official_comparison_conflicts=oi.loc[key,'official_conflicts'] if key in oi.index else 'not_checked');samples.append(b)
    sample=pd.DataFrame(samples);save(sample,'quality_sample_validation.csv')
    protected=json.loads((ROOT/'protected_hashes.json').read_text());unchanged={p:sha(Path(p))==h for p,h in protected.items()};assert all(unchanged.values())
    metrics=dict(baseline=json.loads((ROOT/'baseline.json').read_text()),rows=len(a),analysis_eligible=int(a.analysis_eligible.sum()),excluded=int((a.analysis_eligible==0).sum()),exclusion_rate=float((a.analysis_eligible==0).mean()),exclusion_counts={k:int(v.sum()) for k,v in reasons.items()},purpose_counts={c:int(a[c].sum()) for c in a if c.startswith('eligible_') or c=='count_as_completed_pa_for_sequence'},gap_classes=gap.pa_gap_reason.value_counts().to_dict(),score_classes=score.score_discontinuity_reason.value_counts().to_dict(),truncated_classes=inc.loc[inc.pa_status.eq('truncated'),'classification'].value_counts().to_dict(),terminal_missing_classes=inc.loc[inc.pa_status.eq('terminal_event_missing'),'classification'].value_counts().to_dict(),multi_pitcher_classes=multi['pitcher'].classification.value_counts().to_dict(),multi_batter_classes=multi['batter'].classification.value_counts().to_dict(),official_games=len(cache),official_checked_pa=int(a.official_pbp_checked.sum()),official_conflicts=int(a.official_result_or_identity_conflict.sum()),needs_manual_review=int(a.needs_manual_review.sum()),batter_credit_unknown=int(a.official_batter_credit_unresolved.sum()),supplemental_scoring_rows=len(scorers),sample_rows=len(sample),sample_raw_pa_mismatches=int(sample.raw_pa_all_fields_match.eq(0).sum()),protected_hashes_unchanged=unchanged)
    (ROOT/'quality_metrics.json').write_text(json.dumps(metrics,indent=2,ensure_ascii=False,default=int))
    print(json.dumps(metrics,ensure_ascii=False,default=int),flush=True)
if __name__=='__main__':run()
