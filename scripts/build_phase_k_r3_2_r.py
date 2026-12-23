"""Build appearance and P06 event tables using only allowed cached games."""
import argparse, gzip, hashlib, json, subprocess, sys
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
from phase_j.data import load_cache
from baseline_models.metrics import StateMetrics

def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def stamp(x):return pd.to_datetime(x,utc=True,errors='coerce')
def elapsed(a,b):
    a,b=stamp(a),stamp(b)
    return (b-a).total_seconds() if pd.notna(a) and pd.notna(b) and b>=a else None
def aid(g,t,p):return f'{g}/{t}/{p}'
def safe_opp(starter,lead,bases,known):
    if starter or (lead is not None and lead<=0):return 'ineligible'
    if lead is None or not known:return 'unknown'
    # Entry leverage proxy; official save eligibility also depends on later events.
    return 'eligible' if lead<=3 or lead<=len(bases)+2 else 'ineligible'
def streak(values):
    best=cur=0
    for v in values:
        cur=cur+1 if v else 0;best=max(best,cur)
    return best
class PitchRow(dict):
    __getattr__=dict.__getitem__
PA_RESULTS={'field_out','strikeout','single','walk','double','home_run','force_out','grounded_into_double_play','hit_by_pitch','sac_fly','field_error','sac_bunt','triple','intent_walk','fielders_choice','double_play','fielders_choice_out','strikeout_double_play','catcher_interf','sac_fly_double_play','triple_play'}
HITS={'single','double','triple','home_run'};REACH=HITS|{'walk','intent_walk','hit_by_pitch'};K={'strikeout','strikeout_double_play'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();out=args.output.resolve()
    assert subprocess.check_output(['git','branch','--show-current'],cwd=REPO,text=True).strip()=='development_14'
    assert out.name in ['05_reconstructed_datasets','05_reconstructed_datasets_v2'] and out.parent.name.startswith('phase_k_r3_2_r_reconstruction_') and not out.exists()
    venue_table=pd.read_csv(out.parent/'02_venue_repair/venue_reconstructed.csv').set_index('game_pk')
    k=(REPO/'output/phase_k_m_indicator_validation_20261216').resolve();base=k.parent;e=base/'supplement_build_20261127';j=base/'phase_j_temporal_intervention_behavior_20261216'
    splitpath=base/'metric_build_20261127/game_split_2026.csv';split=pd.read_csv(splitpath,usecols=['game_pk','game_date','dataset_split']);allowed=split[split.dataset_split.isin(['train','validation'])];assert allowed.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364}
    allowed_ids=set(allowed.game_pk);m=pd.read_csv(e/'official_game_data_manifest.csv').loc[lambda d:d.game_pk.isin(allowed_ids)];assert len(m)==2069 and m.game_pk.is_unique
    out.mkdir()
    def save(df,name):
        df=pd.DataFrame(df);df.to_csv(out/(name+'.csv.gz'),index=False,compression='gzip');return df
    def js(name,v):(out/name).write_text(json.dumps(v,ensure_ascii=False,indent=2,default=str))
    refs=subprocess.check_output(['git','for-each-ref','--format=%(refname) %(objectname)','refs/heads'],cwd=REPO,text=True)
    old_dir=REPO/'output/phase_k_r3_1_pitcher_appearance_dataset_20261218_r2'; old=json.loads((old_dir/'dataset_manifest.json').read_text());protected={str(old_dir/n):d for n,d in old.items()};assert all(sha(p)==d for p,d in protected.items());js('protected_files_manifest.json',protected)
    js('initial_environment.json',dict(refs=refs,head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),split_sha=sha(splitpath),allowed_games=sorted(allowed_ids),final_games_not_read=360))
    t,rt,nt=load_cache(k/'train_decorated.joblib');v,rv,nv=load_cache(k/'validation_decorated.joblib');tx,vx=load_cache(j/'J1/prepared_final.joblib');assert set(t.game_pk)|set(v.game_pk)==allowed_ids and not set(t.game_pk)&set(v.game_pk)
    # Reuse crossfit PA RE and LI. Event RE is available only at confirmed PA boundary; pitch WE directly observed.
    pa=pd.concat([tx,vx],ignore_index=True);raw=pd.concat([rt,rv],ignore_index=True);assert set(pa.game_pk)==allowed_ids and set(raw.game_pk)==allowed_ids
    pa_cols=['game_pk','at_bat_number','is_completed','multi_pitcher_pa','multi_batter_pa','batting_we_before','wpa_batting','re_before','re_end_key','re_terminal','re_allowed','li_before','runs_in_pa','pa_end_state_confirmed','we_after_confirmed_flag','Y_current_pa_reached','Y_current_pa_out']
    pmap={(int(z.game_pk),int(z.at_bat_number)):z for z in pa[pa_cols].itertuples(index=False)};raw_index={(int(z.game_pk),int(z.at_bat_number),int(z.pitch_number)):z._asdict() for z in raw.itertuples(index=False)}
    # Existing PA crossfit reference maps. Reconstruct RE24 only using that PA's reference fold.
    maps={int(f):StateMetrics().fit(tx[tx.fold_id.ne(f)]).re_ for f in tx.fold_id.unique()};maps['validation']=StateMetrics().fit(tx).re_
    pameta=pa.set_index(['game_pk','at_bat_number']);re24={};val_ids=set(v.game_pk)
    for z in pa.itertuples(index=False):
        key=(z.game_pk,z.at_bat_number);ref=maps['validation'] if key[0] in val_ids else maps[int(z.fold_id)]
        after=0. if z.re_terminal else ref.get(z.re_end_key,np.nan)
        re24[key]= (z.runs_in_pa+after-z.re_before,after) if z.re_allowed and pd.notna(z.runs_in_pa) else (None,None)
    nonappearance=[];app=[];ev=[];pitches=[];pam=[];moves=[];segments=[];attack=[];p06links=[];deflinks=[];context=[];outcomes=[];runnerrows=[];follow=[];acq=[];issues=[];halves_all=[]
    dates=allowed.set_index('game_pk').to_dict('index')
    for idx,row in enumerate(m.itertuples(index=False)):
        g=int(row.game_pk);assert g in allowed_ids
        path=Path(row.path);path=path if path.is_absolute() else e/path
        assert sha(path)==row.sha256
        payload=json.load(gzip.open(path,'rt'));feed=row.kind=='feed'
        if feed:box=payload['liveData']['boxscore'];plays=payload['liveData']['plays']['allPlays'];gd=payload['gameData'];venue=gd.get('venue',{}).get('id');scheduled=gd.get('datetime',{}).get('dateTime')
        else:
            box=payload;gd={};venue=None;scheduled=None;pp=Path(row.pbp_path);pp=pp if pp.is_absolute() else e/pp
            assert sha(pp)==row.pbp_sha256
            pb=json.loads(pp.read_text());plays=pb.get('allPlays',pb.get('liveData',{}).get('plays',{}).get('allPlays'))
        venue_value=venue_table.loc[g,'venue_id']; venue_name=venue_table.loc[g,'venue_name'];assert venue is None or pd.isna(venue_value) or int(venue)==int(venue_value);venue=int(venue_value) if pd.notna(venue_value) else venue
        acq.append(dict(game_pk=g,kind=row.kind,path=str(path),sha256=row.sha256,source_url=row.url,status='cached_verified'))
        teams={s:box['teams'][s]['team']['id'] for s in ['home','away']};players={};order={};active={}
        for side in ['home','away']:
            team=box['teams'][side];nonappearance.extend(dict(game_pk=g,pitcher_id=pid,appearance_id=aid(g,teams[side],pid),gamesPitched=0,source='official_boxscore') for pid in team['pitchers'] if team['players']['ID'+str(pid)].get('stats',{}).get('pitching',{}).get('gamesPitched')==0);pidlist=[pid for pid in team['pitchers'] if (team['players']['ID'+str(pid)].get('stats',{}).get('pitching',{}).get('gamesPitched')!=0)];active[side]=pidlist[0] if pidlist else None
            for n,pid in enumerate(pidlist):
                z=team['players']['ID'+str(pid)];stats=z.get('stats',{}).get('pitching',{});a=aid(g,teams[side],pid);order[a]=n+1;players[a]=dict(appearance_id=a,game_pk=g,pitcher_id=pid,pitching_team_id=teams[side],opposing_team_id=teams['away' if side=='home' else 'home'],side=side,appearance_order=n+1,pitcher_name=z.get('person',{}).get('fullName'),game_date=dates[g]['game_date'],dataset_split=dates[g]['dataset_split'],venue_id=venue,venue_name=venue_name,scheduled_start_utc=scheduled,official_starter=stats.get('gamesStarted'),**{'official_'+c:stats.get(c) for c in ['gamesPitched','numberOfPitches','battersFaced','outs','runs','earnedRuns','hits','strikeOuts','baseOnBalls','intentionalWalks','hitByPitch','homeRuns','doubles','triples','saves','holds','blownSaves','saveOpportunities','wins','losses','gamesFinished','completeGames','shutouts','inheritedRunners','inheritedRunnersScored','wildPitches','balks']})
        gameevents=[];halfrows=defaultdict(list);base_state={};home=away=outs=0;previous_half=None;event_order=0;appearance_events=defaultdict(list);pa_records=[];last_pa=None;runnerresponsibility={};runner_token={};seg_counter=defaultdict(int);seg_current={};ball=strike=0
        for play in plays:
            ab=play['about'];n=int(play['atBatIndex'])+1;half=2*(ab['inning']-1)+int(not ab['isTopInning']);side='home' if ab['isTopInning'] else 'away';bat='away' if side=='home' else 'home';batid=teams[bat];fieldid=teams[side];batter=play['matchup']['batter']['id'];result=play['result'];pes=play.get('playEvents',[]);rr=defaultdict(list)
            for runner in play.get('runners',[]):rr[runner.get('details',{}).get('playIndex')].append(runner)
            if previous_half!=half:base_state={};runner_token={};runnerresponsibility={};outs=0;previous_half=half;seg_current={}
            ball=strike=0;start_index=len(gameevents);terminal_idx=max([pe['index'] for pe in pes if pe.get('isPitch') or pe.get('details',{}).get('call',{}).get('code') in ['AB','AC']],default=-1)
            # PBP complete no-pitch PA may have a terminal action; use actual runner event index.
            if terminal_idx==-1 and ab.get('isComplete'):terminal_idx=max([pe['index'] for pe in pes if pe['index'] in rr],default=max([pe['index'] for pe in pes],default=-1))
            if result.get('eventType') not in PA_RESULTS and ab.get('isComplete'):
                terminal_idx=max([pe['index'] for pe in pes if pe['index'] in rr],default=terminal_idx)
            for pe in pes:
                d=pe.get('details',{});kind=d.get('eventType','');ix=pe['index'];pitchno=pe.get('pitchNumber');r=raw_index.get((g,n,pitchno)) if pe.get('isPitch') else None
                if r is not None:r=PitchRow(r)
                if kind=='game_advisory' and not rr[ix]:continue
                # Official substitutions carry the new pitcher. Pitch identities validated against physical Statcast mapping.
                if kind=='pitching_substitution':active[side]=pe.get('player',{}).get('id',active[side])
                if r is not None and int(r.pitcher)!=active[side]:issues.append(dict(game_pk=g,pa=n,event_index=ix,issue='pitcher_pbp_statcast_mismatch',pbp_pitcher=active[side],statcast_pitcher=int(r.pitcher)))
                pid=active[side];a=aid(g,fieldid,pid);event_order+=1;eventid=f'{g}/{n}/{ix}'
                if kind=='runner_placed' and pe.get('base') in [1,2,3]:
                    rid=pe.get('player',{}).get('id');base_state[int(pe['base'])]=rid;runner_token[rid]=eventid;runnerresponsibility[rid]=None
                if kind=='offensive_substitution' and pe.get('replacedPlayer') and pe.get('player'):
                    oldid=pe['replacedPlayer']['id'];newid=pe['player']['id']
                    for b0,rid in list(base_state.items()):
                        if rid==oldid:base_state[b0]=newid;runner_token[newid]=runner_token.get(oldid);runnerresponsibility[newid]=runnerresponsibility.get(oldid)
                known=True
                if r is not None and int(r.pitcher)==pid:
                    # Match pre-state; do not silently discard runner identity uncertainty.
                    rawbase={i:int(r[f'on_{i}b']) for i in (1,2,3) if pd.notna(r[f'on_{i}b'])}
                    if rawbase!=base_state or int(r.outs_when_up)!=outs or int(r.home_score)!=home or int(r.away_score)!=away:
                        issues.append(dict(game_pk=g,pa=n,event_index=ix,issue='pre_state_reanchored_to_statcast'))
                        if int(r.outs_when_up)>=outs:
                            base_state=rawbase;outs=int(r.outs_when_up)
                        else:
                            issues.append(dict(game_pk=g,pa=n,event_index=ix,issue='preserved_prior_pbp_outs_over_stale_statcast'))
                        home=int(r.home_score);away=int(r.away_score)
                before=base_state.copy();ob=outs;hb=home;aw=away;tokens={i:runner_token.get(rid) for i,rid in before.items()};owners={i:runnerresponsibility.get(rid) for i,rid in before.items()}
                moving_ids={q['details']['runner']['id'] for q in rr[ix]}
                base_state={b0:rid for b0,rid in base_state.items() if rid not in moving_ids}
                for q in rr[ix]:
                    rid=q['details']['runner']['id'];mv=q['movement'];start=mv.get('start');dest=mv.get('end');dd=q['details'];token=runner_token.get(rid) or eventid+'/'+str(rid);runner_token[rid]=token
                    if start in ['1B','2B','3B'] and before.get(int(start[0]))!=rid:known=False
                    runnerresponsibility[rid]=(dd.get('responsiblePitcher') or {}).get('id',runnerresponsibility.get(rid,pid if start is None else None))
                    if mv.get('isOut'):outs=max(outs,mv.get('outNumber') or outs)
                    elif dest in ['1B','2B','3B']:base_state[int(dest[0])]=rid
                    if dd.get('isScoringEvent'):
                        if bat=='home':home+=1
                        else:away+=1
                    moves.append(dict(game_pk=g,event_id=eventid,event_order=event_order,appearance_id=a,half_id=f'{g}/{half}',runner_id=rid,runner_token=token,from_base=start,to_base=dest,is_out=mv.get('isOut'),scored=dd.get('isScoringEvent'),responsible_pitcher=runnerresponsibility[rid],event_type=dd.get('eventType')))
                play_terminal=ix==terminal_idx and ab.get('isComplete',False)
                terminal=play_terminal and result.get('eventType') in PA_RESULTS
                if play_terminal:
                    # Official result/outs provide terminal boundary, discrepancy is recorded.
                    oc=play.get('count',{}).get('outs')
                    if oc is not None:outs=max(outs,int(oc))
                    if home!=result.get('homeScore',home) or away!=result.get('awayScore',away):known=False;issues.append(dict(game_pk=g,pa=n,event_index=ix,issue='terminal_score_reanchored_to_official'));home=result.get('homeScore',home);away=result.get('awayScore',away)
                else:outs=max(outs,pe.get('count',{}).get('outs',outs))
                # Defend segment keyed by appearance and contiguous half/pitcher stint.
                if seg_current.get(side,(None,None))[0]!=a:seg_counter[a]+=1;seg_current[side]=(a,f'{a}/s{seg_counter[a]}')
                sg=seg_current[side][1];pr=pmap.get((g,n));pa_first=(len(gameevents)==start_index)
                wepre=float(r.home_win_exp) if r is not None and pd.notna(r.home_win_exp) and int(r.pitcher)==pid else None;wepost=wepre+float(r.delta_home_win_exp) if wepre is not None and pd.notna(r.delta_home_win_exp) else None
                # Guard first/terminal PA metrics; not repeated on all pitch events.
                rowev=dict(game_pk=g,appearance_id=a,segment_id=sg,event_id=eventid,event_order=event_order,at_bat_number=n,pitch_number=pitchno,inning=ab['inning'],half_index=half,half_id=f'{g}/{half}',inning_half='top' if ab['isTopInning'] else 'bottom',pitcher_id=pid,batter_id=batter,batting_team_id=batid,fielding_team_id=fieldid,event_type=kind or pe.get('type'),play_result=result.get('eventType') if play_terminal else None,play_terminal=play_terminal,pa_result=result.get('eventType') if terminal else None,pa_terminal=terminal,venue_id=venue,venue_name=venue_name,is_physical_pitch=bool(pe.get('isPitch')),start_time=pe.get('startTime'),end_time=pe.get('endTime'),description=d.get('description'),home_before=hb,away_before=aw,home_after=home,away_after=away,outs_before=ob,outs_after=outs,balls_before=ball,strikes_before=strike,runner_1_before=before.get(1),runner_2_before=before.get(2),runner_3_before=before.get(3),runner_1_after=base_state.get(1),runner_2_after=base_state.get(2),runner_3_after=base_state.get(3),runner_tokens_before=json.dumps(tokens),runner_owners_before=json.dumps(owners),runner_tokens_after=json.dumps({i:runner_token.get(rid) for i,rid in base_state.items()}),runs_scored=(home-hb)+(away-aw),state_replay_confirmed=known,home_WE_before=wepre,home_WE_after=wepost,home_WPA_pitch=wepost-wepre if wepost is not None else None,attack_RE_before=pr.re_before if pr is not None and pa_first else None,attack_LI_before=pr.li_before if pr is not None and pa_first else None,attack_RE_after=re24.get((g,n),(None,None))[1] if terminal else None,attack_RE24_pa=re24.get((g,n),(None,None))[0] if terminal else None,attack_WPA_pa=pr.wpa_batting if terminal and pr is not None and pr.we_after_confirmed_flag else None,pa_metric_scope='PA_boundary_only',pitch_type=(d.get('type') or {}).get('code'),release_speed_mph=(pe.get('pitchData') or {}).get('startSpeed'),plate_x=(pe.get('pitchData') or {}).get('coordinates',{}).get('pX'),plate_z=(pe.get('pitchData') or {}).get('coordinates',{}).get('pZ'))
                if r is not None and int(r.pitcher)==pid:
                    rowev.update(statcast_matched=True,swings=int(r.swings),whiffs=int(r.whiffs),swing_trials=int(r.swing_trials),out_zone=int(r.out_zone),chases=int(r.chases),zone_known=int(r.zone_known),in_zone=int(r.in_zone),start_hand=r.p_throws,batter_hand=r.stand)
                    pitches.append(dict(appearance_id=a,segment_id=sg,game_pk=g,at_bat_number=n,pitch_number=pitchno,event_id=eventid,event_order=event_order,pitcher_id=pid))
                else:rowev['statcast_matched']=False
                gameevents.append(rowev);halfrows[half].append(rowev);appearance_events[a].append(rowev)
                ball=pe.get('count',{}).get('balls',ball);strike=pe.get('count',{}).get('strikes',strike)
            if len(gameevents)>start_index:
                events=gameevents[start_index:];aa=list(dict.fromkeys(x['appearance_id'] for x in events));terminal=next((x for x in reversed(events) if x['pa_terminal']),None)
                for a in aa:pam.append(dict(game_pk=g,at_bat_number=n,appearance_id=a,actual_terminal_pitcher=bool(terminal and terminal['appearance_id']==a),official_matchup_pitcher=play['matchup']['pitcher']['id'],official_responsibility_status='unknown_if_mixed' if len(aa)>1 else 'single_observed_pitcher',mixed_pitcher=len(aa)>1,first_event_order=min(x['event_order'] for x in events if x['appearance_id']==a),last_event_order=max(x['event_order'] for x in events if x['appearance_id']==a)))
                if terminal:
                    responsible=terminal['appearance_id']
                    if terminal['pa_result']=='walk':
                        for j in range(len(events)-1,-1,-1):
                            x=events[j]
                            if x['event_type']=='pitching_substitution' and x['appearance_id']==responsible and (x['balls_before'],x['strikes_before']) in {(2,0),(2,1),(3,0),(3,1),(3,2)} and j>0:
                                responsible=events[j-1]['appearance_id']
                    terminal['official_bf_attributed_appearance_id']=responsible
                    pa_records.append(terminal)
        # Summarize offense once per half, then reference immutable event IDs from each appearance.
        half_summary={}
        for h,rows in halfrows.items():
            first,last=rows[0],rows[-1];batid=first['batting_team_id'];homebat=batid==teams['home'];bs=lambda x,which:(x['home_'+which]-x['away_'+which])*(1 if homebat else -1)
            terminals=[x for x in rows if x['pa_terminal']];results=[x['pa_result'] for x in terminals];risp=[x for x in terminals if x['runner_2_before'] is not None or x['runner_3_before'] is not None];scoresteps=[(bs(x,'before'),bs(x,'after')) for x in rows if x['runs_scored']!=0]
            hs=dict(game_pk=g,venue_id=venue,venue_name=venue_name,half_id=first['half_id'],half_index=h,batting_team_id=batid,first_event_order=first['event_order'],last_event_order=last['event_order'],start_time=next((x['start_time'] for x in rows if x['is_physical_pitch']),first['start_time']),end_time=last['end_time'],start_margin=bs(first,'before'),end_margin=bs(last,'after'),runs=sum(x['runs_scored'] for x in rows),hits=sum(z in HITS for z in results),reached=sum(z in REACH for z in results),strikeouts=sum(z in K for z in results),walk_hbp=sum(z in {'walk','intent_walk','hit_by_pitch'} for z in results),extra_base_hits=sum(z in {'double','triple','home_run'} for z in results),max_consecutive_reach=streak([z in REACH for z in results]),max_consecutive_out=streak([x['outs_after']>x['outs_before'] and x['pa_result'] not in REACH for x in terminals]),pa_count=len(terminals),opponent_physical_pitches=sum(x['is_physical_pitch'] for x in rows),outs_end=last['outs_after'],runner_1_end=last['runner_1_after'],runner_2_end=last['runner_2_after'],runner_3_end=last['runner_3_after'],lob=sum(last[f'runner_{i}_after'] is not None for i in (1,2,3)),risp_terminal_pa_count=len(risp),risp_results=json.dumps([x['pa_result'] for x in risp]),tie_events=sum(a<0 and b==0 for a,b in scoresteps),go_ahead_events=sum(a<=0 and b>0 for a,b in scoresteps),comeback_lead_events=sum(a<0 and b>0 for a,b in scoresteps),insurance_run_events=sum(a>0 and b>a for a,b in scoresteps),completed_three_outs=last['outs_after']==3)
            hs['attack_duration_seconds']=elapsed(hs['start_time'],hs['end_time']);hs['three_up_three_down']=len(terminals)==3 and last['outs_after']==3 and not any(x[f'runner_{i}_before'] is not None or x[f'runner_{i}_after'] is not None for x in rows for i in [1,2,3]) and all(x['outs_after']>x['outs_before'] for x in terminals)
            for c in ['attack_WPA_pa','attack_RE24_pa']:
                vals=[x[c] for x in terminals];hs[c+'_sum']=sum(vals) if vals and all(vv is not None and pd.notna(vv) for vv in vals) else None;hs[c+'_n']=sum(vv is not None and pd.notna(vv) for vv in vals)
            half_summary[h]=hs;halves_all.append(hs)
        for a,info in players.items():
            rows=appearance_events.get(a,[]);app.append(info)
            if not rows:issues.append(dict(game_pk=g,appearance_id=a,issue='official_appearance_unmapped'));continue
            first,last=rows[0],rows[-1];side=info['side'];margin=lambda x,w:(x['home_'+w]-x['away_'+w])*(1 if side=='home' else -1);bases={i:first[f'runner_{i}_before'] for i in [1,2,3] if first[f'runner_{i}_before'] is not None};lead=margin(first,'before');starter=info['official_starter']==1;elig=safe_opp(starter,lead,bases,first['state_replay_confirmed']);formal=info.get('official_saveOpportunities');status='unknown' if formal is None else 'eligible' if formal>0 else 'ineligible';save_result=None if status!='eligible' else 'save' if info.get('official_saves')==1 else 'blown_save' if info.get('official_blownSaves')==1 else 'other_official_opportunity_outcome'
            prior=[hs for h,hs in half_summary.items() if hs['batting_team_id']==info['pitching_team_id'] and hs['last_event_order']<first['event_order']];prev=max(prior,key=lambda z:z['last_event_order']) if prior else None
            # P06 latest completed own attack, separate intervening defense records.
            context.append(dict(appearance_id=a,game_pk=g,venue_id=venue,venue_name=venue_name,entry_event_id=first['event_id'],entry_event_order=first['event_order'],entry_time=first['start_time'],exit_event_order=last['event_order'],exit_time=last['end_time'],entry_inning=first['inning'],entry_half=first['inning_half'],entry_margin=lead,entry_outs=first['outs_before'],entry_balls=first['balls_before'],entry_strikes=first['strikes_before'],entry_batter_id=first['batter_id'],**{f'entry_runner_{i}':first[f'runner_{i}_before'] for i in [1,2,3]},entry_pitcher_side_WE=(first['home_WE_before'] if side=='home' else 1-first['home_WE_before']) if first['home_WE_before'] is not None else None,entry_attack_RE=first['attack_RE_before'],entry_attack_LI=first['attack_LI_before'],entry_save_related_proxy_status=elig,entry_tying_runner_on_base=lead>0 and lead<=len(bases),entry_tying_runner_at_bat=lead==len(bases)+1,entry_tying_runner_on_deck=lead==len(bases)+2,previous_attack_half_id=prev['half_id'] if prev else None,previous_attack_end_order=prev['last_event_order'] if prev else None,previous_attack_status='observed' if prev else 'no_opportunity',attack_to_entry_seconds=elapsed(prev['end_time'],first['start_time']) if prev else None))
            if prev:
                attack.append(dict(appearance_id=a,**prev,attack_to_entry_seconds=elapsed(prev['end_time'],first['start_time']),available_at='before_appearance_entry'))
                p06links.extend(dict(appearance_id=a,event_id=x['event_id'],event_order=x['event_order'],half_id=x['half_id'],relation='previous_own_attack') for x in halfrows[prev['half_index']])
                deflinks.extend(dict(appearance_id=a,event_id=x['event_id'],event_order=x['event_order'],half_id=x['half_id'],relation='intervening_defense') for x in gameevents if prev['last_event_order']<x['event_order']<first['event_order'] and x['fielding_team_id']==info['pitching_team_id'])
            physical=[x for x in rows if x['is_physical_pitch']];terminal=[x for x in rows if x['pa_terminal']];score=sum(x['runs_scored'] for x in rows);endlead=margin(last,'after');maintained=all(margin(x,'after')>0 for x in rows) if lead>0 else None
            valid_runner=True;ir_scored=[]
            for relation,anchor,bs0,ts0 in [('inherited',first,bases,json.loads(first['runner_tokens_before'])),('bequeathed',last,{i:last[f'runner_{i}_after'] for i in [1,2,3] if last[f'runner_{i}_after'] is not None},json.loads(last['runner_tokens_after']))]:
                if relation=='bequeathed' and last['outs_after']==3:continue
                for b0,rid in bs0.items():
                    token=ts0.get(str(b0));trace=[x for x in moves_game if token and x['runner_token']==token and x['half_id']==anchor['half_id'] and x['event_order']>=(anchor['event_order'] if relation=='inherited' else anchor['event_order']+1)] if False else []
                    runnerrows.append(dict(appearance_id=a,game_pk=g,relation=relation,runner_id=rid,runner_token=token,base=b0,half_id=anchor['half_id'],anchor_event_order=anchor['event_order'],appearance_exit_order=last['event_order']))
            outcome=dict(appearance_id=a,game_pk=g,official_save_status=status,official_save_result=save_result,official_save=info.get('official_saves'),official_hold=info.get('official_holds'),official_blown_save=info.get('official_blownSaves'),research_entry_save_related_status=elig,observed_opponent_runs_during=score,official_zero_runs=info['official_runs']==0 if info['official_runs'] is not None else None,official_zero_earned_runs=info['official_earnedRuns']==0 if info['official_earnedRuns'] is not None else None,observed_zero_runs=score==0,entry_margin=lead,exit_margin=endlead,research_lead_maintained=maintained,reconstructed_pitches=len(physical),terminal_pa_count=len(terminal),observed_play_count=len({x['at_bat_number'] for x in rows}),terminal_play_count=sum(x['play_terminal'] for x in rows),reconstructed_outs=sum(max(0,x['outs_after']-x['outs_before']) for x in rows),final_team_score=home if side=='home' else away,final_opponent_score=away if side=='home' else home)
            for num,den in [('swings','swing_trials'),('whiffs','swings'),('chases','out_zone'),('in_zone','zone_known')]:
                nn=sum(x.get(num,0) for x in physical);dd=sum(x.get(den,0) for x in physical);outcome[num+'_numerator']=nn;outcome[num+'_denominator']=dd;outcome[num+'_rate']=nn/dd if dd else None
            outcomes.append(outcome)
            for sg in dict.fromkeys(x['segment_id'] for x in rows):
                ss=[x for x in rows if x['segment_id']==sg];f,l=ss[0],ss[-1];segments.append(dict(appearance_id=a,segment_id=sg,game_pk=g,half_id=f['half_id'],start_order=f['event_order'],end_order=l['event_order'],start_outs=f['outs_before'],end_outs=l['outs_after'],runs=sum(x['runs_scored'] for x in ss),physical_pitches=sum(x['is_physical_pitch'] for x in ss),pa_count=sum(x['pa_terminal'] for x in ss),three_up_three_down=half_summary[f['half_index']]['three_up_three_down'] and f['event_order']==half_summary[f['half_index']]['first_event_order'] and l['event_order']==half_summary[f['half_index']]['last_event_order']))
            for typ,teamid in [('next_attack',info['pitching_team_id']),('next_defense',info['opposing_team_id'])]:
                options=[z for z in half_summary.values() if z['batting_team_id']==teamid and z['first_event_order']>last['event_order']];nxt=min(options,key=lambda z:z['first_event_order']) if options else None;follow.append(dict(appearance_id=a,game_pk=g,origin='appearance_last_defensive_event',origin_event_order=last['event_order'],following_type=typ,observed=nxt is not None,**{k:v for k,v in (nxt or {}).items() if k!='game_pk'}))
        ev.extend(gameevents)
        if idx%100==0:print('GAME',idx+1,2069,flush=True)
    # tables and exact runner tracking using tokens, same half only.
    A=save(app,'pitcher_appearances');E=save(ev,'pitcher_appearance_events');save(nonappearance,'official_nonappearance_registry');save(E.loc[~E.appearance_id.isin(A.appearance_id)],'nonappearance_event_registry');assert set(E.loc[~E.appearance_id.isin(A.appearance_id),'appearance_id'])<=set(x['appearance_id'] for x in nonappearance);P=save(pitches,'pitcher_appearance_pitch_map');PA=save(pam,'pitcher_appearance_pa_map');M=save(moves,'runner_movements');S=save(segments,'pitcher_appearance_segments');C=save(context,'pitcher_appearance_context');O=save(outcomes,'pitcher_appearance_outcomes');O['scoring_rule_attributed_BF']=O.appearance_id.map(E.loc[E.pa_terminal].groupby('official_bf_attributed_appearance_id').size()).fillna(0).astype(int);save(O,'pitcher_appearance_outcomes');AT=save(attack,'pitcher_previous_attack');L=save(p06links,'pitcher_previous_attack_event_map');D=save(deflinks,'pitcher_pre_entry_defense_event_map');HALF=save(halves_all,'offensive_half_innings');F=save(follow,'pitcher_appearance_followup');save(acq,'acquisition_log');save(issues,'reconstruction_issues')
    token_groups={k:d for k,d in M.groupby(['game_pk','half_id','runner_token'],dropna=True)};last_half=HALF.set_index('half_id');R=[]
    for x in runnerrows:
        trace=token_groups.get((x['game_pk'],x['half_id'],x['runner_token']));prior=trace[trace.event_order.ge(x['anchor_event_order']+(x['relation']=='bequeathed'))] if trace is not None else None;res='unknown';resolved=None;owner=None
        if prior is not None and len(prior):
            terminal=prior[prior.scored.eq(True)|prior.is_out.eq(True)]
            if len(terminal):z=terminal.iloc[0];res='scored' if z.scored else 'out';resolved=int(z.event_order);owner=z.responsible_pitcher
        if res=='unknown' and x['runner_token'] and x['half_id'] in last_half.index and last_half.loc[x['half_id'],'completed_three_outs'] and (prior is None or prior.empty or prior.to_base.iloc[-1] in ['1B','2B','3B']):res='unknown' # do not infer stranded without confirmed identity at end
        R.append(dict(**x,runner_result=res,resolved_event_order=resolved,responsible_pitcher=owner,scored_during_appearance=(resolved<=x['appearance_exit_order'] and res=='scored') if resolved is not None else None))
    R=pd.DataFrame(R);save(R[R.relation.eq('inherited')],'pitcher_inherited_runners');save(R[R.relation.eq('bequeathed')],'pitcher_bequeathed_runners')
    # Chronological history uses only already ended games; same-date if verified event timestamps do not overlap.
    Q=A.merge(C[['appearance_id','entry_time','exit_time']],on='appearance_id',how='left');Q['start_ts']=pd.to_datetime(Q.entry_time,utc=True,errors='coerce',format='mixed');Q['end_ts']=pd.to_datetime(Q.exit_time,utc=True,errors='coerce',format='mixed');Q=Q.sort_values(['pitcher_id','game_date','start_ts','game_pk']);hist=[];nexts=[]
    for pid,z in Q.groupby('pitcher_id'):
        records=z.to_dict('records')
        for i,x in enumerate(records):
            earlier=[p for p in records[:i] if p['game_date']<x['game_date'] or (pd.notna(p['end_ts']) and pd.notna(x['start_ts']) and p['end_ts']<x['start_ts'])];prev=earlier[-1] if earlier else None;h=dict(appearance_id=x['appearance_id'],game_pk=x['game_pk'],prior_appearance_count=len(earlier),prior_history_status='observed' if earlier else 'structural_missing',prior_appearance_id=prev['appearance_id'] if prev else None,prior_date=prev['game_date'] if prev else None,prior_pitch_count=prev['official_numberOfPitches'] if prev else None,prior_official_runs=prev['official_runs'] if prev else None,prior_official_save=prev['official_saves'] if prev else None,prior_official_hold=prev['official_holds'] if prev else None,prior_official_blown_save=prev['official_blownSaves'] if prev else None,days_since_prior=(pd.Timestamp(x['game_date'])-pd.Timestamp(prev['game_date'])).days if prev else None,seconds_since_prior=elapsed(prev['exit_time'],x['entry_time']) if prev else None)
            for w in [1,3,5,7,14,30]:
                zz=[p for p in earlier if (pd.Timestamp(x['game_date'])-pd.Timestamp(p['game_date'])).days<=w];h[f'prior_{w}d_appearances']=len(zz);h[f'prior_{w}d_pitches']=sum(p['official_numberOfPitches'] for p in zz) if all(pd.notna(p['official_numberOfPitches']) for p in zz) else None
            for window,zz in [('season',earlier),('last3',earlier[-3:]),('last5',earlier[-5:]),('last10',earlier[-10:])]:
                for c in ['outs','runs','earnedRuns','hits','strikeOuts','baseOnBalls','battersFaced','numberOfPitches','homeRuns']:
                    vals=[p['official_'+c] for p in zz];h[f'{window}_{c}']=sum(vals) if zz and all(pd.notna(v) for v in vals) else None
                den=h[f'{window}_outs'];er=h[f'{window}_earnedRuns'];h[f'{window}_ERA']=27*er/den if den and er is not None else None
            tail=0
            for p in reversed(earlier):
                if p['official_runs']!=0:break
                tail+=1
            h['consecutive_prior_zero_run_appearances']=tail if earlier else None;hist.append(h)
            later=records[i+1] if i+1<len(records) else None;valid=later is not None and later['dataset_split']==x['dataset_split'] and (later['game_date']>x['game_date'] or (pd.notna(later['start_ts']) and pd.notna(x['end_ts']) and later['start_ts']>x['end_ts']));nexts.append(dict(appearance_id=x['appearance_id'],game_pk=x['game_pk'],next_appearance_id=later['appearance_id'] if valid else None,next_official_runs=later['official_runs'] if valid else None,next_official_zero_runs=later['official_runs']==0 if valid else None,next_appearance_status='observed' if valid else 'censored_partition_or_time_boundary'))
    save(hist,'pitcher_appearance_history');save(nexts,'pitcher_next_appearance');
    # trajectory is normalized event table (view, no duplicate giant physical data)
    js('trajectory_view.json',dict(table='pitcher_appearance_events.csv.gz',order=['appearance_id','event_order'],state_columns=['home_before','away_before','outs_before','runner_1_before','runner_2_before','runner_3_before','home_WE_before','attack_RE_before','attack_LI_before'],missing_values_preserved=True))
    opp=[]
    for x in O.itertuples():
        for n,status,res in [('official_save',x.official_save_status,x.official_save_result),('research_save_related',x.research_entry_save_related_status,x.research_lead_maintained if x.research_entry_save_related_status=='eligible' else None)]:opp.append(dict(appearance_id=x.appearance_id,game_pk=x.game_pk,opportunity=n,eligibility_status=status,outcome=res,opportunity_count=1 if status=='eligible' else 0 if status=='ineligible' else None))
    save(opp,'pitcher_opportunities');cmp=A.merge(O,on=['appearance_id','game_pk'],how='left');counts=E.loc[E.pa_terminal].groupby('official_bf_attributed_appearance_id').size();cmp['scoring_rule_attributed_BF']=cmp.appearance_id.map(counts).fillna(0).astype(int);checks=[]
    for official,reconstructed in [('numberOfPitches','reconstructed_pitches'),('battersFaced','scoring_rule_attributed_BF'),('outs','reconstructed_outs')]:
        z=cmp[['appearance_id','game_pk','official_'+official,reconstructed]].copy();z.columns=['appearance_id','game_pk','official_value','reconstructed_value'];z['metric']=official;z['difference']=z.reconstructed_value-z.official_value;z['status']=np.where(z.difference.isna(),'unknown',np.where(z.difference==0,'match','mismatch'));checks.append(z)
    attr=PA.loc[PA.actual_terminal_pitcher].copy();attr['attributed_appearance_id']=attr.apply(lambda x:aid(x.game_pk, int(x.appearance_id.split('/')[1]),x.official_matchup_pitcher),axis=1);counts=attr.groupby('attributed_appearance_id').size();bf=A[['appearance_id','game_pk','official_battersFaced']].merge(O[['appearance_id','observed_play_count','terminal_play_count','terminal_pa_count']],on='appearance_id',how='left');bf['matchup_attributed_completed_pa_count']=bf.appearance_id.map(counts).fillna(0).astype(int);bf['scoring_rule_attributed_BF']=bf.appearance_id.map(E.loc[E.pa_terminal].groupby('official_bf_attributed_appearance_id').size()).fillna(0).astype(int);bf['scoring_rule_difference']=bf.scoring_rule_attributed_BF-bf.official_battersFaced;bf['terminal_difference']=bf.terminal_pa_count-bf.official_battersFaced;bf['attributed_difference']=bf.matchup_attributed_completed_pa_count-bf.official_battersFaced;save(bf,'batters_faced_definitions');save(pd.concat(checks),'official_boxscore_comparison');save(pd.concat(checks).loc[lambda x:x.status.ne('match')],'official_record_mismatches')
    assert A.appearance_id.is_unique and E.event_id.is_unique and not P.duplicated(['game_pk','at_bat_number','pitch_number']).any();assert set(E.game_pk)<=allowed_ids
    assert (L.merge(C[['appearance_id','entry_event_order']],on='appearance_id').event_order<L.merge(C[['appearance_id','entry_event_order']],on='appearance_id').entry_event_order).all()
    assert (D.merge(C[['appearance_id','entry_event_order']],on='appearance_id').event_order<D.merge(C[['appearance_id','entry_event_order']],on='appearance_id').entry_event_order).all()
    js('build_complete.json',dict(appearances=len(A),games=A.game_pk.nunique(),pitchers=A.pitcher_id.nunique(),events=len(E),P06_attack_links=len(L),P06_defense_links=len(D),final_game_reads=0,prior_refs=refs))
    print('BUILD_COMPLETE',len(A),len(E),flush=True)
if __name__=='__main__':main()
