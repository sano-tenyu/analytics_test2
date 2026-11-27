"""E-2 official supplementation. Python 3.12, pandas, numpy. Existing A-E are read-only."""
from pathlib import Path
import argparse,gzip,json,hashlib
import pandas as pd
import numpy as np
K=['game_pk','at_bat_number']
ap=argparse.ArgumentParser();ap.add_argument('--data-root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
args=ap.parse_args();D=args.data_root;B=D/'research_pa_2026_build';O=args.output;O.mkdir(parents=True,exist_ok=True)
def read(stage,name,**kw):return pd.read_csv(B/stage/name,low_memory=False,**kw)
def save(df,name):
    path=O/(name+'.csv');tmp=path.with_suffix('.tmp');df.to_csv(tmp,index=False);tmp.replace(path)
def bs(base):return ''.join('1' if base.get(i) else '0' for i in range(1,4))
def hsh(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
sources=[f for folder in ['quality_checked_20261127','sequence_build_20261127','state_build_20261127','history_build_20261127','future_outcome_build_20261127','metric_build_20261127'] for f in (B/folder).glob('*.csv')]+[D/'statcast_2026_regular_season_raw.csv']
original={str(f.relative_to(D)):hsh(f) for f in sources}
p=read('sequence_build_20261127','research_pa_2026_sequence.csv',dtype={'runner_state_before':str,'quality_runner_state_after':str}).sort_values(K).reset_index(drop=True)
idx=pd.MultiIndex.from_frame(p[K]);index={k:i for i,k in enumerate(idx)}
state=read('state_build_20261127','current_state_S_2026.csv',dtype={'runner_state':str}).set_index(K).reindex(idx).reset_index()
oldre=read('metric_build_20261127','re_re24_pa_2026.csv').set_index(K).reindex(idx).reset_index()
we=read('metric_build_20261127','we_wpa_2026.csv').set_index(K).reindex(idx).reset_index()
split=read('metric_build_20261127','game_split_2026.csv')
raw=pd.read_csv(D/'statcast_2026_regular_season_raw.csv',usecols=K+['pitch_number','description','pitcher','batter','on_1b','on_2b','on_3b','outs_when_up','home_score','away_score','home_win_exp','delta_home_win_exp'],low_memory=False).sort_values(K+['pitch_number']).reset_index(drop=True)
rgroup=raw.groupby(K).indices
completed=p.is_completed.eq(1)
manifest=pd.read_csv(O/'official_game_data_manifest.csv');assert manifest.game_pk.is_unique
assert len(manifest)==p.game_pk.nunique() and not manifest.status.eq('failed').any(),'Fetch every game successfully before building'
team_lookup=p.groupby('game_pk')[['home_team','away_team']].first().to_dict('index')
end=[];event=[];moves=[];roles=[];changes=[];subs=[];bunts=[];matches=[];lastplays={};sixmeta={};gamescores={}
raw_pitcher_rows={k:v for k,v in raw[~raw.description.isin(['automatic_ball','automatic_strike'])].groupby(['game_pk','pitcher']).indices.items()}
physical_raw=raw[~raw.description.isin(['automatic_ball','automatic_strike'])].reset_index()
raw_pitcher_global={k:physical_raw.iloc[v]['index'].to_numpy() for k,v in raw_pitcher_rows.items()}
for entry in manifest.to_dict('records'):
    game=entry['game_pk']
    cachepath=Path(entry['path'])
    if not cachepath.exists():cachepath=O/cachepath
    with gzip.open(cachepath,'rt') as f:j=json.load(f)
    if entry['kind']=='feed':box=j['liveData']['boxscore'];plays=j['liveData']['plays']['allPlays'];people=j['gameData']['players']
    else:
        box=j;people={}
        metadata=O/'official_cache'/f'{game}_players.json.gz'
        if metadata.exists():
            with gzip.open(metadata,'rt') as f:people=json.load(f).get('gameData',{}).get('players',{})
        payload=json.loads(Path(entry['pbp_path']).read_text());plays=payload.get('allPlays',payload.get('liveData',{}).get('plays',{}).get('allPlays',[]))
    lastplays[game]=plays[-1];gamescores[game]=(plays[-1]['result']['homeScore'],plays[-1]['result']['awayScore'])
    for side in ['home','away']:
        team=box['teams'][side]
        for pid in team.get('pitchers',[]):
            player=team['players'].get('ID'+str(pid),{});primary=people.get('ID'+str(pid),{}).get('primaryPosition')
            # Boxscore position denotes actual position in this game. Primary position is preserved independently.
            positions=player.get('allPositions',[]);designation=primary or player.get('position',{})
            code=designation.get('code');tw=code=='Y' or designation.get('abbreviation')=='TWP'
            flag=0 if primary and (code=='1' or tw) else 1 if primary and code in [str(v) for v in range(2,11)] else None
            roles.append(dict(game_pk=game,pitcher_id=pid,official_position=designation.get('abbreviation'),game_positions='|'.join(str(x.get('abbreviation')) for x in positions),game_pitching_role='official_pitching_appearance',position_player_pitching_flag=flag,two_way_player_flag=tw,official_source=(f'https://statsapi.mlb.com/api/v1.1/game/{game}/feed/live?fields=gameData,players,id,primaryPosition,code,name,type,abbreviation' if entry['kind']=='boxscore' and primary else entry['url']),appearance_source=entry['url'],confirmed_flag=flag is not None,uncertainty_reason='' if flag is not None else 'unrecognized_official_position',classification_source='gameData_primaryPosition' if primary else 'boxscore_position',official_earned_runs=player.get('stats',{}).get('pitching',{}).get('earnedRuns')))
    previous_base={};previous_half=None;previous_outs=0;home=away=0;current_pitcher=None
    active={}; pitcher_stats={}
    for play in plays:
        n=play['atBatIndex']+1;key=(game,n);ab=play['about'];mu=play['matchup'];res=play['result'];pes=play['playEvents'];rr=play.get('runners',[])
        half=(ab['inning'],'Top' if ab['isTopInning'] else 'Bot')
        if half!=previous_half:previous_base={};previous_outs=0
        base=previous_base.copy();outs=previous_outs
        loc=index.get(key);z=p.iloc[loc] if loc is not None else None
        rawpa=raw.iloc[rgroup[key]] if key in rgroup else raw.iloc[:0]
        # Validate the official key against identity, inning, result and terminal score.
        identity=z is not None and half==(z.inning,z.inning_topbot) and mu['batter']['id']==z.batter_end and mu['pitcher']['id']==z.pitcher_end
        result_ok=z is not None and (not z.is_completed or res.get('eventType')==z.events)
        score_ok=z is not None and res.get('homeScore')==z.home_score_after and res.get('awayScore')==z.away_score_after
        match=bool(identity and result_ok and score_ok)
        if z is not None:matches.append(dict(game_pk=game,at_bat_number=n,identity=identity,result=result_ok,score=score_ok,confirmed=match))
        obs=[pe for pe in pes if pe.get('type')=='pitch' or pe.get('details',{}).get('call',{}).get('code') in ['AB','AC']]
        aligned=len(obs)==len(rawpa) and all(pe.get('pitchNumber',int(r.pitch_number))==int(r.pitch_number) for pe,r in zip(obs,rawpa.itertuples()))
        snapshot={pe['index']:row for pe,row in zip(obs,rawpa.to_dict('records'))} if aligned and match else {}
        any_bunt=False
        pitch_before=0
        terminal_candidates=[pe['index'] for pe in obs]
        if z is not None and z.is_completed:
            terminal_candidates.extend(pe['index'] for pe in pes if 'automatic' in pe.get('details',{}).get('description','').lower() and (pe.get('count',{}).get('balls')==4 or pe.get('count',{}).get('strikes')==3))
        terminal_i=max(terminal_candidates,default=-1)
        terminal_state=None
        for pe in pes:
            order=pe['index'];details=pe.get('details',{});kind=details.get('eventType','');eid=f'mlb/{game}/{n}/{order}'
            if order in snapshot:
                r=snapshot[order];base={i:int(r[f'on_{i}b']) for i in [1,2,3] if pd.notna(r[f'on_{i}b'])};outs=int(r['outs_when_up']);home=int(r['home_score']);away=int(r['away_score'])
                known=True
            else:known=bool(match and half[0]<=9 and (previous_half==half or outs==0))
            if pe.get('details',{}).get('eventType')=='offensive_substitution' and pe.get('position',{}).get('code')=='12':
                replaced=pe.get('replacedPlayer',{}).get('id')
                for occupied,runner in list(base.items()):
                    if runner==replaced:base[occupied]=pe.get('player',{}).get('id')
            pre=base.copy();ob=outs;hb=home;awb=away
            moving=[x for x in rr if x.get('details',{}).get('playIndex')==order]
            movement_matches=True
            for movement in moving:
                start=movement['movement'].get('start')
                if start in ['1B','2B','3B'] and pre.get(int(start[0]))!=movement['details']['runner']['id']:movement_matches=False
            for m in moving:
                rid=m['details']['runner']['id']
                base={k:v for k,v in base.items() if v!=rid}
            for m in moving:
                mv=m['movement'];dd=m['details'];rid=dd['runner']['id'];dest=mv.get('end')
                if dest in ['1B','2B','3B'] and not mv.get('isOut'):base[int(dest[0])]=rid
                if mv.get('isOut') and mv.get('outNumber'):outs=max(outs,mv['outNumber'])
                if dd.get('isScoringEvent'):
                    if ab['isTopInning']:away+=1
                    else:home+=1
            outs=max(outs,pe.get('count',{}).get('outs',outs))
            if kind=='runner_placed' and pe.get('player') and pe.get('base') in [1,2,3]:base[int(pe['base'])]=pe['player']['id']
            after_known=known and movement_matches and outs in range(4) and len(base.values())==len(set(base.values()))
            codes=[kind]+[m['details'].get('eventType','') for m in moving]
            event_type='|'.join(dict.fromkeys(x for x in codes if x)) or ('pitch' if pe.get('isPitch') else 'action')
            team=team_lookup[game]['away_team' if ab['isTopInning'] else 'home_team']
            field=team_lookup[game]['home_team' if ab['isTopInning'] else 'away_team']
            rec=dict(event_id=eid,game_pk=game,at_bat_number=n,event_order=order,event_type=event_type,batting_team=team,fielding_team=field,batter_id=mu['batter']['id'],pitcher_id=mu['pitcher']['id'],outs_before=ob if known else None,outs_after=outs if after_known else None,runner_state_before=bs(pre) if known else None,runner_state_after=bs(base) if after_known else None,home_score_before=hb if known else None,home_score_after=home if after_known else None,away_score_before=awb if known else None,away_score_after=away if after_known else None,runs_scored=(home-hb+away-awb) if after_known else None,source=entry['url'],confirmed_flag=after_known,quality_flag='official_replay_raw_pitch_anchor' if after_known else 'unknown',pitch_number=pe.get('pitchNumber'),is_pitch=pe.get('isPitch',False),on_1b_after=base.get(1),on_2b_after=base.get(2),on_3b_after=base.get(3),description=details.get('description',''))
            if moving or kind or order==terminal_i:event.append(rec)
            for m in moving:
                mv=m['movement'];dd=m['details'];cause=dd.get('eventType','')
                if cause in ['single','double','triple','home_run']:method='hit'
                elif cause=='sac_bunt':method='sacrifice_bunt'
                elif cause=='sac_fly':method='sacrifice_fly'
                elif cause in ['field_out','force_out','grounded_into_double_play'] and mv.get('start') and not mv.get('isOut'):method='productive_out'
                elif cause.startswith('stolen_base'):method='stolen_base'
                elif cause in ['walk','hit_by_pitch','intent_walk']:method='forced_walk_hbp'
                elif cause in ['wild_pitch','passed_ball','field_error']:method=cause
                else:method='other'
                moves.append(dict(event_id=eid,game_pk=game,at_bat_number=n,runner_id=dd['runner']['id'],from_base=mv.get('start'),to_base=mv.get('end'),is_out=mv.get('isOut'),advance_method=method,official_event_type=cause,responsible_pitcher=dd.get('responsiblePitcher',{}).get('id') if dd.get('responsiblePitcher') else None,confirmed_flag=match,source=entry['url']))
            if kind=='pitching_substitution':
                oldpitcher=pe.get('replacedPlayer',{}).get('id') or active.get(ab['isTopInning'])
                cut=int(rawpa.index[min(pitch_before,len(rawpa)-1)]) if len(rawpa) else (int(raw[raw.game_pk.eq(game)].index.max())+1)
                observed_count=int(np.searchsorted(raw_pitcher_global.get((game,oldpitcher),np.array([])),cut)) if oldpitcher is not None else None
                stats=pitcher_stats.get(oldpitcher,{})
                changes.append({**rec,'pitcher_before':oldpitcher,'pitcher_after':pe.get('player',{}).get('id'),'pitcher_change_mid_pa':pitch_before>0,'at_half_start':n==next(q['atBatIndex']+1 for q in plays if (q['about']['inning'],q['about']['isTopInning'])==(ab['inning'],ab['isTopInning'])) and pitch_before==0,'actual_pitches_before_change':observed_count,'hits_allowed_before':stats.get('hits',0) if oldpitcher is not None else None,'walks_allowed_before':stats.get('walks',0) if oldpitcher is not None else None,'team_runs_while_pitching_before':stats.get('runs',0) if oldpitcher is not None else None})
            if kind=='pitching_substitution':active[ab['isTopInning']]=pe.get('player',{}).get('id')
            if kind=='offensive_substitution':
                code=pe.get('position',{}).get('code')
                subs.append({**rec,'player_before':pe.get('replacedPlayer',{}).get('id'),'player_after':pe.get('player',{}).get('id'),'pinch_hitter_flag':code=='11','pinch_runner_flag':code=='12'})
            description=details.get('description','').lower()
            if 'bunt' in description:any_bunt=True
            if pe.get('isPitch'):pitch_before+=1
            if order==terminal_i:terminal_state=base.copy(),outs,home,away,order,after_known
        post={i:mu[label]['id'] for i,label in enumerate(['postOnFirst','postOnSecond','postOnThird'],1) if mu.get(label)}
        eo=int(play['count']['outs'])
        # The official matchup is the play-container endpoint. Actions after terminal pitch require separation.
        later=any(pe['index']>terminal_i and (pe.get('details',{}).get('eventType') or any(m.get('details',{}).get('playIndex')==pe['index'] for m in rr)) for pe in pes)
        state_confirmed=bool(match and ab.get('isComplete') and not later)
        # Preserve stranded runners by replay when matchup removes them at the third out.
        stranded=base.copy() if eo==3 and terminal_state and terminal_state[-1] else post.copy()
        if z is not None:
            row=dict(game_pk=game,at_bat_number=n,outs_after=eo,runner_state_after=bs(post) if eo<3 else '000',runner_state_before_clear=bs(post),base_out_state_after=f'{eo}_'+(bs(post) if eo<3 else '000'),home_score_after=res.get('homeScore'),away_score_after=res.get('awayScore'),bat_score_after=res.get('awayScore') if ab['isTopInning'] else res.get('homeScore'),fld_score_after=res.get('homeScore') if ab['isTopInning'] else res.get('awayScore'),pa_end_event_order=terminal_i,pa_end_state_confirmed=state_confirmed,pa_end_state_source=entry['url'],pa_end_state_quality='official_confirmed' if state_confirmed else 'unknown',failure_reason='' if state_confirmed else 'identity_result_score_or_post_terminal_actions')
            for i in [1,2,3]:
                row[f'on_{i}b_after']=post.get(i)
                row[f'runner_on_{i}b_after']=bool(post.get(i)) if eo<3 else False
            row['runs_scored_in_pa']=row['bat_score_after']-z.bat_score_before if state_confirmed else None
            row['left_on_base']=len(stranded) if eo==3 else None
            row['risp_left_on_base']=sum(i in stranded for i in [2,3]) if eo==3 else None
            if not state_confirmed:
                row['official_endpoint_candidate_json']=json.dumps({c:row[c] for c in ['outs_after','runner_state_after','home_score_after','away_score_after']})
                for c in ['outs_after','runner_state_after','runner_state_before_clear','base_out_state_after','home_score_after','away_score_after','bat_score_after','fld_score_after','runs_scored_in_pa','left_on_base','risp_left_on_base',*[f'on_{i}b_after' for i in [1,2,3]],*[f'runner_on_{i}b_after' for i in [1,2,3]]]:row[c]=None
            end.append(row)
            bunts.append(dict(game_pk=game,at_bat_number=n,bunt_attempt_flag=any_bunt if match else None,sacrifice_bunt_flag=res.get('eventType')=='sac_bunt',bunt_hit_flag=any_bunt and res.get('eventType') in ['single','double'],bunt_failure_flag=any_bunt and res.get('eventType') not in ['single','double','sac_bunt'],bunt_result=res.get('eventType') if any_bunt else None,confirmed_flag=match))
        if half==(6,'Bot'):sixmeta[game]=(play,terminal_state)
        pid=mu['pitcher']['id'];active[ab['isTopInning']]=pid
        stats=pitcher_stats.setdefault(pid,dict(hits=0,walks=0,runs=0))
        stats['hits']+=int(res.get('eventType') in ['single','double','triple','home_run'])
        stats['walks']+=int(res.get('eventType') in ['walk','intent_walk'])
        # Team scoring during a stint is descriptive, not the individual's official responsibility.
        if z is not None:stats['runs']+=int(z.bat_score_after-z.bat_score_before)
        previous_base=post;previous_outs=eo;previous_half=half;home=res['homeScore'];away=res['awayScore']
    if len(lastplays)%100==0:print('processed official',len(lastplays),flush=True)
end=pd.DataFrame(end).set_index(K).reindex(idx).reset_index();event=pd.DataFrame(event);roles=pd.DataFrame(roles)
save(pd.DataFrame(matches),'official_pa_matching')
save(end,'pa_end_state_supplemented_2026');save(event,'event_state_supplemented_2026');save(pd.DataFrame(moves),'runner_advance_supplemented_2026');save(roles,'position_player_pitching_2026')
save(pd.DataFrame(changes),'pitcher_change_supplemented_2026');save(pd.DataFrame(subs),'pinch_hit_runner_supplemented_2026');save(pd.DataFrame(bunts),'bunt_supplemented_2026')
# Frozen E tables are retained. Every PA uses its original fold's state matrix.
matrix=read('metric_build_20261127','re24_state_matrix_2026.csv')
matrix=matrix[matrix.estimation_method.eq('regulation_three_outs')]
folds=p.game_pk.map(split.set_index('game_pk').fold_id)
newre=oldre.copy();newre['re24_E']=newre.re24
newre['end_state_source']='E_unchanged'
for fold in [-1,0,1,2,3,4]:
    mask=folds.eq(fold)&end.pa_end_state_confirmed.eq(True)&completed
    m=matrix[matrix.excluded_fold.eq(fold)].set_index('base_out_state').mean_remaining_runs
    after=end.base_out_state_after.map(m).mask(end.outs_after.eq(3),0)
    walkoff=p.game_pk.map({g:int(q['about']['inning']>=9 and not q['about']['isTopInning'] and q['result']['homeScore']>q['result']['awayScore']) for g,q in lastplays.items()}).eq(1)&p.at_bat_number.eq(p.game_pk.map({g:q['atBatIndex']+1 for g,q in lastplays.items()}))
    after=after.mask(walkoff,0)
    newre.loc[mask,'re_after']=after[mask];newre.loc[mask,'runs_in_pa']=end.loc[mask,'runs_scored_in_pa']
    newre.loc[mask,'re24']=newre.loc[mask,'runs_in_pa']+after[mask]-newre.loc[mask,'re_before']
    newre.loc[mask,'end_state_source']='E2_official_confirmed'
newre['re24_newly_available']=newre.re24_E.isna()&newre.re24.notna()
save(newre,'re24_pa_rebuilt_2026')
# Original confirmed WE stays fixed. Unconfirmed candidates require matching official endpoints.
we['wpa_batting_E']=we.wpa_batting
nextstart=p.groupby('game_pk').home_we_before.shift(-1)
candidate=we.raw_terminal_candidate
same_scores=end.home_score_after.eq(p.groupby('game_pk').home_score_before.shift(-1))&end.away_score_after.eq(p.groupby('game_pk').away_score_before.shift(-1))
same_half=p.half_inning_index.eq(p.groupby('game_pk').half_inning_index.shift(-1))
nextbase=p.groupby('game_pk').runner_state_before.shift(-1)
nextouts=p.groupby('game_pk').outs_before.shift(-1)
continuity=(same_half&end.outs_after.eq(nextouts)&end.runner_state_after.eq(nextbase))|(~same_half&end.outs_after.eq(3))
new=we.home_we_after.isna()&completed&end.pa_end_state_confirmed.eq(True)&same_scores&continuity&candidate.sub(nextstart).abs().le(1e-6)
we.loc[new,'home_we_after']=candidate[new];we.loc[new,'we_after_confirmed_flag']=True;we.loc[new,'we_after_proxy_flag']=False;we.loc[new,'we_after_source']='E2_official_endpoint_raw_delta_next_match'
we['wpa_home']=we.home_we_after-we.home_we_before
we['wpa_batting']=we.wpa_home*np.where(p.is_home_batting,1,-1)
we['wpa_away']=-we.wpa_home;we['wpa_fielding']=-we.wpa_batting
we['batting_we_after']=np.where(p.is_home_batting,we.home_we_after,1-we.home_we_after)
we['away_we_after']=1-we.home_we_after;we['fielding_we_after']=1-we.batting_we_after
save(we,'we_wpa_supplemented_2026')
six=read('metric_build_20261127','game_end_6th_we_2026.csv');six['we_E']=six.we_at_end_of_6th
# A next-PA proxy remains a proxy whenever no same-model endpoint is independently locatable.
six['E2_boundary_event']=six.game_pk.map({g:f'mlb/{g}/{pl["atBatIndex"]+1}/{st[4] if st else "unknown"}' for g,(pl,st) in sixmeta.items()})
six['E2_boundary_official_checked']=six.game_pk.isin(sixmeta)
save(six,'game_end_6th_we_supplemented_2026')
# Canonical event RE24, distinct from the PA endpoint value.
event['re_before']=np.nan;event['re_after']=np.nan
ef=event.game_pk.map(split.set_index('game_pk').fold_id)
for fold in [-1,0,1,2,3,4]:
    m=matrix[matrix.excluded_fold.eq(fold)].set_index('base_out_state').mean_remaining_runs;mask=ef.eq(fold)&event.confirmed_flag.eq(True)
    for side in ['before','after']:
        st=event['outs_'+side].astype('Int64').astype(str)+'_'+event['runner_state_'+side].astype('string')
        event.loc[mask,'re_'+side]=st[mask].map(m).mask(event.loc[mask,'outs_'+side].eq(3),0)
event['re24_event']=event.runs_scored+event.re_after-event.re_before
save(event[['event_id']+K+['event_order','re_before','re_after','runs_scored','re24_event','confirmed_flag']],'re24_event_rebuilt_2026')
# Same completed-PA order for all past windows. Unknown values propagate.
refs=read('history_build_20261127','past_history_H_2026.csv',usecols=K+['prior_pa_'+str(i) for i in range(1,6)]).set_index(K).reindex(idx)
H=pd.DataFrame(p[K]);li=read('metric_build_20261127','li_pa_2026.csv').set_index(K).reindex(idx).li_before.to_numpy()
for n in [1,3,5]:
    ids=np.stack([idx.get_indexer(pd.MultiIndex.from_arrays([p.game_pk,refs['prior_pa_'+str(i)]])) for i in range(1,n+1)],axis=1)
    assert np.all((ids<np.arange(len(p))[:,None])|(ids==-1))
    H[f'available_pa_count_last_{n}pa']=(ids>=0).sum(axis=1)
    for name,arr in [('re24',newre.re24.to_numpy()),('wpa',we.wpa_batting.to_numpy()),('li',li)]:
        vals=np.where(ids>=0,arr[np.maximum(ids,0)],np.nan);counts=np.isfinite(vals).sum(axis=1)
        H[f'{name}_last_{n}pa']=np.sum(vals,axis=1)/(n if name=='li' else 1)
        H[f'{name}_partial_sum_last_{n}pa']=np.nansum(vals,axis=1);H[f'{name}_known_count_last_{n}pa']=counts
save(H,'history_metrics_rebuilt_2026')
# Roles are attached to every pitcher observed within the PA, including mid-PA changes.
rolemap=roles.set_index(['game_pk','pitcher_id']).position_player_pitching_flag
rp=raw[K+['pitcher']].drop_duplicates()
rp['role']=pd.MultiIndex.from_arrays([rp.game_pk,rp.pitcher]).map(rolemap)
roleg=rp.groupby(K).role
position_any=roleg.max().reindex(idx).mask(roleg.count().reindex(idx)<roleg.size().reindex(idx))
position_start=pd.MultiIndex.from_arrays([p.game_pk,p.pitcher_start]).map(rolemap)
elig=p[K].copy();elig['position_player_pitching_at_start']=np.asarray(position_start);elig['position_player_pitching_any_in_pa']=position_any.to_numpy()
reasons={'not_regular':p.game_type.ne('R'),'extra':p.inning.gt(9),'large_margin':p.score_diff_before.abs().ge(6),'extreme_WE':state.batting_we_before.lt(.05)|state.batting_we_before.ge(.95),'position_player':elig.position_player_pitching_any_in_pa.eq(1),'missing_required':state.missing_required_state_flag.eq(1),'A_ineligible':p.analysis_eligible.ne(1)}
excluded=pd.DataFrame(reasons).any(axis=1);pending=elig.position_player_pitching_any_in_pa.isna()&~excluded
elig['core_analysis_eligible']=(~excluded&~pending).astype('boolean').mask(pending)
elig['core_analysis_pending']=pending
elig['core_exclusion_reasons']=['|'.join(k for k,v in reasons.items() if v.iat[i]) for i in range(len(p))]
for name,condition in [('pa_outcome',completed),('half_inning_outcome',pd.Series(True,index=p.index)),('event_outcome',end.pa_end_state_confirmed.eq(True)),('intervention_outcome',end.pa_end_state_confirmed.eq(True)),('we_analysis',we.home_we_after.notna()),('re_analysis',newre.re_before.notna()),('re24_analysis',newre.re24.notna()),('li_analysis',pd.Series(np.isfinite(li),index=p.index))]:
    elig['eligible_'+name]=(elig.core_analysis_eligible&condition).astype('boolean')
save(elig,'analysis_eligibility_2026')
# Y retains the complete pre-existing PA result/horizon table through a keyed reference.
# Endpoint-specific Y is recalculated for every newly confirmed official event.
Y=read('future_outcome_build_20261127','future_outcome_Y_2026.csv')
save(Y,'outcome_rebuilt_2026')


meta=p[K+['inning','inning_topbot','half_inning_index']].set_index(K)
event=event.merge(meta.reset_index(),on=K,how='left',validate='many_to_one')

finalscores=pd.DataFrame.from_dict(gamescores,orient='index',columns=['final_home','final_away'])
event['Y_additional_game_runs']=np.where(event.batting_team.eq(event.game_pk.map({g:v['home_team'] for g,v in team_lookup.items()})),event.game_pk.map(finalscores.final_home)-event.home_score_after,event.game_pk.map(finalscores.final_away)-event.away_score_after)
event['Y_additional_game_runs']=event.Y_additional_game_runs.where(event.confirmed_flag)
save(event[['event_id']+K+['Y_additional_game_runs','confirmed_flag']],'event_outcome_rebuilt_2026')
# Link every existing anchor to the canonical MLB event; runner anchors retain runner identity.
anchors=read('future_outcome_build_20261127','event_future_outcome_2026.csv',usecols=K+['event_id','event_order','anchor_kind'])
anchors['official_order']=np.where(anchors.anchor_kind.isin(['pa','bunt']),pd.MultiIndex.from_frame(anchors[K]).map(end.set_index(K).pa_end_event_order),anchors.event_order)
anchors['canonical_event_id']='mlb/'+anchors.game_pk.astype(str)+'/'+anchors.at_bat_number.astype(str)+'/'+anchors.official_order.astype('Int64').astype(str)
# Score anchors use a global raw-row order, not an MLB play-event index.
score=read('history_build_20261127','score_path_history_2026.csv')
unique_scores=event[event.confirmed_flag.eq(True)&event.runs_scored.gt(0)].drop_duplicates(K+['home_score_after','away_score_after'],keep=False)
scorematch=score.merge(unique_scores[K+['home_score_after','away_score_after','event_id']],on=K+['home_score_after','away_score_after'],suffixes=('_old','_official'),how='left',validate='many_to_one')
sm=anchors.anchor_kind.eq('score')
anchors.loc[sm,'canonical_event_id']=anchors.loc[sm,'event_id'].map(scorematch.set_index('event_id_old').event_id_official)
anchors['canonical_matched']=anchors.canonical_event_id.isin(event.event_id)
save(anchors,'event_anchor_mapping')
final=elig.merge(p[K+['is_completed','game_date']],on=K,validate='one_to_one').merge(split[['game_pk','dataset_split','fold_id']],on='game_pk',validate='many_to_one')
save(final,'research_pa_2026_final_candidate')
# Per-state/date selection coverage before and after supplementation.
cover=p[K+['events','inning','score_diff_before','game_date']].copy()
cover['before']=oldre.re24.notna();cover['after']=newre.re24.notna()
rows=[]
for col in ['events','inning','score_diff_before','game_date']:
    for val,q in cover[completed].groupby(col):rows.append(dict(group=col,value=val,n=len(q),before=q.before.sum(),after=q.after.sum(),before_rate=q.before.mean(),after_rate=q.after.mean()))
save(pd.DataFrame(rows),'re24_coverage_bias')
# All 36 original hypotheses retained. Updated PA eligibility is computed per required columns.
hyp=read('metric_build_20261127','hypothesis_metric_mapping_2026.csv');hyp['readiness_before']=hyp.readiness_status
shy=read('future_outcome_build_20261127','research_pa_2026_shy.csv').set_index(K).reindex(idx).reset_index()
for c in H.columns:
    if c not in K:shy[c]=H[c].to_numpy()
for i,row in hyp.iterrows():
    if row.analysis_unit=='pa':
        cols=(str(row.required_H_features)+' '+str(row.required_Y_features)).split()
        missing=[c for c in cols if c not in shy]
        good=shy[[c for c in cols if c in shy]].notna().all(axis=1) if cols else pd.Series(False,index=p.index)
        if missing:good[:]=False
        eligible=good&elig.core_analysis_eligible.eq(True).fillna(False)
        hyp.loc[i,'available_count']=good.sum();hyp.loc[i,'main_analysis_eligible_count']=eligible.sum();hyp.loc[i,'pending_count']=(good&pending).sum();hyp.loc[i,'missing_count']=(~good).sum()
        field=row.comparison_field
        if field in shy:
            q=shy.loc[eligible,field];counts=q.value_counts(dropna=False)
            hyp.loc[i,'group_A_count']=counts.iloc[0] if len(counts) else 0;hyp.loc[i,'group_B_count']=counts.iloc[1:].sum() if len(counts)>1 else 0
        hyp.loc[i,'readiness_status']='partial' if row.readiness_status!='ready' else 'ready'
    else:
        hyp.loc[i,'available_count']=row.S_H_Y_available_count;hyp.loc[i,'pending_count']=row.eligibility_pending_count
        hyp.loc[i,'missing_count']=row.population-row.S_H_Y_available_count
        hyp.loc[i,'readiness_status']='partial'
hyp['required_metrics']=hyp.related_metrics
hyp['supplement_status']='see remaining_supplement_required; non-PA hypotheses require unit-specific eligibility'
save(hyp,'hypothesis_readiness_2026');save(hyp[['hypothesis_id','analysis_unit','available_count','group_A_count','group_B_count','main_analysis_eligible_count','pending_count','missing_count']],'hypothesis_sample_counts_2026')
# Explicit remaining keys, not just aggregate counts.
remaining=[]
for name,mask in [('PA_end_state',completed&~end.pa_end_state_confirmed.eq(True)),('RE24',completed&newre.re24.isna()),('WPA',completed&we.wpa_batting.isna()),('pitcher_role',elig.position_player_pitching_any_in_pa.isna())]:
    for g,n in p.loc[mask,K].itertuples(index=False,name=None):remaining.append(dict(unit='PA',game_pk=g,at_bat_number=n,needed_information=name))
for g in six.loc[six.is_home_team.eq(1)&six.we_at_end_of_6th.isna(),'game_pk']:remaining.append(dict(unit='game',game_pk=g,needed_information='end_six_WE_same_model'))
save(pd.DataFrame(remaining),'remaining_supplement_required')
inventory=[]
for unit,frame,unknown in [('PA_end_state',end,~end.pa_end_state_confirmed.eq(True)),('WPA',we,completed&we.wpa_batting_E.isna()),('pitcher_role',elig,state.state_analysis_eligible.isna()),('event_anchor',anchors,~anchors.canonical_matched)]:
    q=frame.loc[unknown];inventory.append(dict(unit=unit,records=len(q),unique_games=q.game_pk.nunique(),unique_pa=len(q[K].drop_duplicates()),priority='highest' if unit!='event_anchor' else 'high'))
save(pd.DataFrame(inventory),'supplement_inventory_summary')
needs=[]
for stage,file in [('history_build_20261127','history_supplement_required.csv'),('future_outcome_build_20261127','outcome_supplement_required.csv'),('metric_build_20261127','metric_supplement_required.csv'),('quality_checked_20261127','pa_quality_issues_2026.csv')]:
    t=read(stage,file)
    if 'needed_information' not in t:t['needed_information']='A_quality_review'
    t['source_stage']=stage
    cols=[c for c in ['game_pk','at_bat_number','event_id','needed_information','priority','source_stage'] if c in t]
    needs.append(t[cols])
united=pd.concat(needs,ignore_index=True)
united['unit']=np.select([united.get('event_id',pd.Series(index=united.index,dtype=str)).notna(),united.at_bat_number.notna(),united.game_pk.notna()],['event','PA','game'],'aggregate')
groupcols=['unit','game_pk','at_bat_number','needed_information']
united=united.groupby(groupcols,dropna=False).agg(source_stages=('source_stage',lambda x:'|'.join(sorted(set(x))))).reset_index()
save(united,'supplement_inventory')
summary=[]
for name,before,after in [('end_state',(completed&p.quality_outs_after.notna()).sum(),(completed&end.pa_end_state_confirmed.eq(True)).sum()),('RE24',oldre.re24.count(),newre.re24.count()),('WPA',we.wpa_batting_E.count(),we.wpa_batting.count()),('role_pending_core',state.state_analysis_eligible.isna().sum(),pending.sum()),('core_eligible',state.state_analysis_eligible.eq(1).sum(),elig.core_analysis_eligible.eq(1).sum()),('six_unknown',six.loc[six.is_home_team.eq(1),'we_E'].isna().sum(),six.loc[six.is_home_team.eq(1),'we_at_end_of_6th'].isna().sum())]:
    summary.append(dict(indicator=name,before=int(before),after=int(after)))
save(pd.DataFrame(summary),'supplement_summary_2026')
save(pd.DataFrame([{'file':f,'sha256_before':v,'sha256_after':hsh(D/f)} for f,v in original.items()]),'input_integrity')
# Sample raw and official PA endpoints include all opener PA and special results/changes.
samples=set((823244,n) for n in [*range(9,18),42,73])
for result,q in p.groupby('events'):samples.add(tuple(q[K].iloc[0]))
for q in [p[p.multi_pitcher_pa.eq(1)],p[p.multi_batter_pa.eq(1)],p[p.inning.gt(9)]]:
    if len(q):samples.add(tuple(q[K].iloc[0]))
for _,role in roles[roles.position_player_pitching_flag.eq(1)|roles.two_way_player_flag.eq(True)].head(20).iterrows():
    matches_raw=raw[raw.game_pk.eq(role.game_pk)&raw.pitcher.eq(role.pitcher_id)]
    if len(matches_raw):samples.add(tuple(matches_raw[K].iloc[0]))
for frame in [pd.DataFrame(changes),pd.DataFrame(subs)]:
    for key in frame[K].head(5).itertuples(index=False,name=None):samples.add(key)
save(end[pd.MultiIndex.from_frame(end[K]).isin(samples)].merge(newre[K+['re_before','re_after','re24']],on=K).merge(we[K+['wpa_batting']],on=K),'supplement_sample_validation_2026')
print(pd.DataFrame(summary).to_string(index=False),flush=True)
