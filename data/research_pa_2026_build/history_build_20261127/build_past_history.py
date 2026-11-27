"""Python 3.12 / pandas / numpy. All output is written beside this script."""
from pathlib import Path
from collections import defaultdict,Counter
import json,hashlib,itertools
import numpy as np
import pandas as pd
O=Path(__file__).resolve().parent
D=Path(__file__).resolve().parents[2]
B=D/'research_pa_2026_build'; A=B/'quality_checked_20261127'; S=B/'state_build_20261127'; Q=B/'sequence_build_20261127'
K=['game_pk','at_bat_number']; H=['game_pk','half_inning_index']
def save(f,n):
    p=O/(n+'.tmp');f.to_csv(p,index=False);p.replace(O/n)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
inputs=list(S.glob('*.csv'))+list(Q.glob('*.csv'))+[D/'statcast_2026_regular_season_raw.csv']
hashes={p:digest(p) for p in inputs}
for p in [S/'state_build_audit_report.md',S/'data_dictionary.md',Q/'pa_sequence_audit_report.md']:assert p.read_text()
orig=pd.read_csv(S/'research_pa_2026_state.csv',dtype=str,keep_default_na=False)
a=pd.read_csv(S/'current_state_S_2026.csv',dtype={'runner_state':str},low_memory=False)
for c in ['events','description_terminal','des_terminal','pitcher_end','batter_end','home_score_after','away_score_after','prev_team_pa_at_bat_number','quality_outs_after','quality_runner_state_after']:
    a[c]=orig[c] if c in ['events','description_terminal','des_terminal','quality_runner_state_after'] else pd.to_numeric(orig[c])
done=a.is_completed.eq(1); elig=a.analysis_eligible.eq(1);n=len(a)
ev=pd.read_csv(Q/'pa_event_sequence_mapping_2026.csv',low_memory=False)
supp=pd.read_csv(A/'supplemental_scoring_events_2026.csv'); gaps=pd.read_csv(A/'pa_gap_review_2026.csv')
assert [a.game_pk.nunique(),n,done.sum(),elig.sum(),(done&~elig).sum(),(~done).sum(),a.groupby(['game_pk','batting_team']).ngroups,a.groupby(H).ngroups,a.duplicated(K).sum(),len(supp),len(gaps)]==[2429,184288,183849,183781,68,439,4858,43203,0,41,38]
cpa=pd.read_csv(Q/'completed_pa_sequence_2026.csv',usecols=K+['team_pa_index'])
assert cpa[K].equals(a.loc[done,K].reset_index(drop=True))
assert (a.loc[done,'eligible_history_sequence']==1).all()
key_index=pd.MultiIndex.from_frame(a[K]); lookup=dict(zip(key_index,range(n)))
cols=K+['pitch_number','description','pitch_type','zone','release_speed','plate_x','plate_z','type','home_score','away_score','post_home_score','post_away_score','on_1b','on_2b','on_3b','outs_when_up','pitcher','batter','events','des','inning','inning_topbot','home_team','away_team']
r=pd.read_csv(D/'statcast_2026_regular_season_raw.csv',usecols=cols).sort_values(K+['pitch_number']).reset_index(drop=True)
r['row']=key_index.get_indexer(pd.MultiIndex.from_frame(r[K]));assert r.row.ge(0).all()
r['half_inning_index']=r.inning*2-r.inning_topbot.eq('Top').astype(int)
physical=~r.description.isin(['automatic_ball','automatic_strike'])
whiff=r.description.isin(['swinging_strike','swinging_strike_blocked','missed_bunt','swinging_pitchout'])
foul=r.description.str.contains('foul');swing=physical&(whiff|foul|r.type.eq('X'))
inside=r.zone.between(1,9)&physical;outside=r.zone.isin([11,12,13,14])&physical
pitch=pd.DataFrame(dict(actual_pitches=physical,automatic_calls=~physical,swings=swing,whiffs=whiff,fouls=foul,takes=physical&~swing,in_zone=inside,out_zone=outside,chases=outside&swing,zone_unknown=physical&~(inside|outside),balls=physical&r.type.eq('B'),speed_sum=r.release_speed.where(physical,0),speed_n=physical&r.release_speed.notna(),first_physical_strikes=physical&r.pitch_number.eq(1)&r.type.isin(['S','X']),first_physical_trials=physical&r.pitch_number.eq(1)))
for coord in ['plate_x','plate_z']:
    v=r[coord].where(physical);pitch[coord+'_sum']=v;pitch[coord+'_sq']=v*v;pitch[coord+'_n']=v.notna()
for typ in sorted(r.loc[physical,'pitch_type'].dropna().unique()):pitch['pitch_type_'+typ]=(physical&r.pitch_type.eq(typ))
P=pitch.groupby(r.row).sum().reindex(a.index)
order=r.groupby('game_pk');raw_pre=r[['home_score','away_score']].to_numpy();raw_post=r[['post_home_score','post_away_score']].to_numpy()
prev=np.vstack([[0,0],raw_post[:-1]]);prev[r.game_pk.ne(r.game_pk.shift())]=0
scores=[]
supkeys={(x.game_pk,int(x.next_observed_pa),int(x.next_observed_pitch)):x for x in supp.itertuples()}
def score_rows(mask,prior,after,boundary):
    for i in np.flatnonzero(mask):
        p=r.iloc[i];z=a.iloc[p.row];b=prior[i];e=after[i];sup=supkeys.get((p.game_pk,p.at_bat_number,p.pitch_number)) if boundary else None
        if boundary:assert sup is not None
        method=sup.event_type if sup else p.events if pd.notna(p.events) and p.events!='truncated_pa' else 'unknown'
        scores.append(dict(game_pk=p.game_pk,at_bat_number=p.at_bat_number,pitch_number=p.pitch_number,half_inning_index=z.half_inning_index,event_order=2*int(i)+int(not boundary),before_observation=int(boundary),scoring_team=z.batting_team,runs_scored=int(sum(e-b)),home_score_before=b[0],away_score_before=b[1],home_score_after=e[0],away_score_after=e[1],scoring_method=method,source='official_interval' if sup else 'raw_post_score',confidence='confirmed' if sup else 'observed',row=p.row))
score_rows((prev!=raw_pre).any(axis=1),prev,raw_pre,True);score_rows((raw_pre!=raw_post).any(axis=1),raw_pre,raw_post,False)
sc=pd.DataFrame(scores).sort_values('event_order').reset_index(drop=True)
nc=pd.read_csv(A/'noncompleted_pa_scoring_events_2026.csv')
for x in nc.itertuples():
    mask=sc.game_pk.eq(x.game_pk)&sc.at_bat_number.eq(x.at_bat_number)&sc.scoring_method.eq('unknown')
    if mask.sum()==1:sc.loc[mask,['scoring_method','source']]=[x.event_type,'official_noncompleted']
def margin(df,suffix):
    h=df['home_score_'+suffix]-df['away_score_'+suffix];return np.where(a.is_home_batting.to_numpy()[df.row],h,-h)
before=margin(sc,'before');after=margin(sc,'after')
sc['transition']=np.select([(before<0)&(after==0),(before<0)&(after>0),(before==0)&(after>0),before<0],['tie','reverse','go_ahead','narrow_deficit'],default='extend_lead')
sc['first_game_run']=sc.groupby('game_pk').cumcount().eq(0);sc['first_team_run']=sc.groupby(['game_pk','scoring_team']).cumcount().eq(0)
sc['event_id']='score/'+sc.game_pk.astype(str)+'/'+sc.event_order.astype(str)
assert len(sc[sc.before_observation.eq(1)])==41 and sc.runs_scored.gt(0).all()
assert sc.groupby('game_pk').runs_scored.sum().sort_index().equals((a.groupby('game_pk').home_score_after.last()+a.groupby('game_pk').away_score_after.last()).sort_index().rename('runs_scored'))
save(sc,'score_path_history_2026.csv')
# Official movements retained separately from unresolved raw observation intervals.
moves=[]; interventions=[];official={}; left={}; checked=set();credits={}; subs=defaultdict(list)
for file in itertools.chain((A/'pbp_cache').glob('*.json'),(B/'pbp_cache').glob('*.json')):
    game=int(file.stem)
    if game in checked:continue
    checked.add(game);j=json.loads(file.read_bytes());plays=j.get('allPlays',j.get('liveData',{}).get('plays',{}).get('allPlays',[]))
    for p in plays:
        ab=p['atBatIndex']+1;k=(game,ab);about=p['about'];half=about['inning']*2-int(about['isTopInning']);res=p['result']['eventType'];b=p['matchup']['batter']['id'];idx=lookup.get(k)
        official[k]=res
        pe={x['index']:x for x in p['playEvents']};observ=[i for i,x in pe.items() if x.get('type')=='pitch' or x.get('details',{}).get('call',{}).get('code') in ['AC','AB']]
        batter_moves=[];state={};previous=p['matchup']
        for runner in p['runners']:
            det=runner['details'];m=runner['movement'];rid=det['runner']['id'];i=det.get('playIndex');start=m.get('start') or m.get('originBase');end=m.get('end');t=det.get('eventType','');out=m.get('isOut');state[rid]=end if not out else None
            if rid==b:batter_moves.append((end,out))
            if not start or (end==start and not out):continue
            method='other'
            if t in ['single','double','triple','home_run']:method='hit'
            elif t.startswith('sac_bunt'):method='sacrifice_bunt'
            elif t.startswith('sac_fly'):method='sacrifice_fly'
            elif t.startswith('stolen_base'):method='stolen_base'
            elif t in ['wild_pitch','passed_ball']:method=t
            elif 'error' in t:method='error'
            elif t in ['walk','intent_walk','hit_by_pitch']:method='forced_advance'
            elif t in ['field_out','grounded_into_double_play','force_out'] and res=='field_out' and not out and end!=start:method='productive_out'
            moves.append(dict(game_pk=game,at_bat_number=ab,half_inning_index=half,event_order=i,runner_id=rid,advance_from_base=start,advance_to_base=end,runner_out=out,advance_event_type=t,last_runner_advance_method=method,advance_event_source='MLB.runners',advance_event_confirmed=1,pre_first=int(bool(observ) and i is not None and i<min(observ)),event_id=f'move/{game}/{ab}/{i}/{rid}/{len(moves)}'))
        if batter_moves:credits[k]=any(end in ['1B','2B','3B','score'] and not out for end,out in batter_moves)
        # Reconstruct final bases using official runner movements at the last play, anchored on incoming bases.
        if p['count'].get('outs')==3 and idx is not None and a.at[idx,'outs_before']<=2 and observ:
            # Replay from first raw observation; earlier actions already applied.
            first_index=min(observ);bases={int(a.at[idx,c]):base for c,base in [('on_1b_before','1B'),('on_2b_before','2B'),('on_3b_before','3B')] if pd.notna(a.at[idx,c])}
            valid=True
            for x in sorted(p['runners'],key=lambda x:x['details'].get('playIndex',-1)):
                det=x['details'];m=x['movement'];ix=det.get('playIndex');rid=det['runner']['id']
                if ix is None:valid=False;continue
                if ix<first_index:continue
                if m.get('start') and bases.get(rid)!=m['start']:valid=False
                bases.pop(rid,None)
                if not m.get('isOut') and m.get('end') in ('1B','2B','3B'):bases[rid]=m['end']
            if valid and len(set(bases.values()))==len(bases):left[(game,half)]=(len(bases),sum(x!='1B' for x in bases.values()))
        for i,x in pe.items():
            det=x.get('details',{});typ=det.get('eventType');pos=str(x.get('position',{}).get('code',''))
            kind='pitcher_change' if typ=='pitching_substitution' else 'pinch_hitter' if typ=='offensive_substitution' and pos=='11' else 'pinch_runner' if typ=='offensive_substitution' and pos=='12' else None
            if kind:
                rec=dict(game_pk=game,at_bat_number=ab,half_inning_index=half,event_order=i,event_type=kind,new_player_id=x.get('player',{}).get('id'),description=det.get('description'),pre_first=int(bool(observ) and i<min(observ)),source='MLB.playEvents',event_id=f'action/{game}/{ab}/{i}')
                interventions.append(rec);subs[k].append(rec)
moves=pd.DataFrame(moves);iv=pd.DataFrame(interventions)
observed=ev[(ev.record_kind=='original_event')&(ev.is_observation_only==1)].copy()
observed=observed.rename(columns={'source':'advance_event_source','event_type':'advance_event_type','runner_state_before':'advance_runner_state_before','runner_state_after':'advance_runner_state_after','outs_before':'advance_outs_before','outs_after':'advance_outs_after'})
observed['advance_event_confirmed']=0;observed['last_runner_advance_method']='unknown'
trans=pd.concat([moves,observed[[c for c in observed if c in moves or c.startswith('advance_')]]],ignore_index=True)
save(trans,'event_transition_history_2026.csv')
E=a.events
flags={'hits':E.isin(['single','double','triple','home_run']),'singles':E.eq('single'),'extra_base_hits':E.isin(['double','triple','home_run']),'home_runs':E.eq('home_run'),'walks':E.eq('walk'),'intentional_walks':E.eq('intent_walk'),'hit_by_pitch':E.eq('hit_by_pitch'),'strikeouts':E.str.startswith('strikeout'),'double_plays':E.str.contains('double_play'),'error_reach':E.eq('field_error'),'sac_bunts':E.eq('sac_bunt'),'sac_flies':E.str.startswith('sac_fly')}
F=pd.DataFrame(flags).astype(int)
F['reached']=F.hits+F.walks+F.hit_by_pitch
# Explicit textual evidence for dropped-third-strike reach; official movements override where available.
text=a.des_terminal.fillna('').str.lower()
reach=(F.reached.gt(0)|E.isin(['field_error','intent_walk','catcher_interf','fielders_choice','force_out'])|(F.strikeouts.eq(1)&text.str.contains('reaches|reached')))
for k,v in credits.items():
    if k in lookup and done.iat[lookup[k]]:reach.iat[lookup[k]]=v
F['actual_reach']=reach.astype(int);F['outs']=(done&~reach).astype(int)
F['runs']=sc.loc[~sc.before_observation.astype(bool)].groupby('row').runs_scored.sum().reindex(a.index,fill_value=0)
F=pd.concat([F,P],axis=1)
F['pa_count']=done.astype(int)
team=[a.game_pk,a.batting_team];half=[a.game_pk,a.half_inning_index]
def previous(series,by):return series.groupby(by).shift()
history={}; descriptions={}
def add(c,v,detail):
    history[c]=v;descriptions[c]=detail
def lag(src,j):
    # B gives nearest completed team index, including origins on unfinished observations.
    pos=pd.to_numeric(orig.prev_team_pa_index)-j+1
    target=pd.MultiIndex.from_arrays([a.game_pk,a.batting_team,pos])
    return pd.Series(src.loc[done].set_axis(pd.MultiIndex.from_frame(a.loc[done,['game_pk','batting_team','team_pa_index']])).reindex(target).to_numpy(),index=a.index)
for j in range(1,6):
    ref=lag(a.at_bat_number,j);add(f'prior_pa_{j}',ref,'同試合・攻撃チームで現在を含まない第%d先行完了打席の元番号'%j)
# Prior completed windows via cumulative statistics at contiguous completed ordinal positions.
completed=F[done].copy();by=[a.game_pk[done],a.batting_team[done]]
cache_index=pd.MultiIndex.from_frame(a.loc[done,['game_pk','batting_team','team_pa_index']])
near=pd.MultiIndex.from_arrays([a.game_pk,a.batting_team,pd.to_numeric(orig.prev_team_pa_index)])
for w in [1,3,5]:
    sums=completed.groupby(by,sort=False).rolling(w,min_periods=w).sum().reset_index(level=[0,1],drop=True).reindex(completed.index)
    sums.index=cache_index;vals=sums.reindex(near).set_axis(a.index)
    same=lag(a.half_inning_index,w).eq(a.half_inning_index)
    add(f'history_window_complete_{w}pa',history[f'prior_pa_{w}'].notna().astype(int),'必要数の先行完了打席あり')
    for col in vals:
        name=f'{col}_last_{w}pa';add(name,vals[col],f'先行{w}完了打席の合計（攻撃チーム。守備側は同じ対戦列）')
        add('half_'+name,vals[col].where(same),f'同じ半イニングの先行{w}完了打席の合計')
    for pct,num,den in [('swing_pct','swings','actual_pitches'),('whiff_pct','whiffs','swings'),('chase_pct','chases','out_zone'),('zone_pct','in_zone','actual_pitches'),('ball_rate','balls','actual_pitches'),('mean_speed','speed_sum','speed_n'),('first_strike_rate','first_physical_strikes','first_physical_trials')]:
        value=vals[num]/vals[den].replace(0,np.nan)
        if pct in ['chase_pct','zone_pct']:value=value.where(vals.zone_unknown.eq(0))
        add(f'{pct}_last_{w}pa',value,f'{num}/{den}。分母0は空欄')
    add(f'interval_runs_last_{w}pa',a.bat_score_before-lag(a.bat_score_before,w),'窓の最初の開始得点から現在開始得点まで。未完了・投球間得点を含む')
    add(f'we_change_last_{w}pa',a.batting_we_before-lag(a.batting_we_before,w),'同チーム開始WE間の差。相手攻撃を含む')
for col in ['events','half_inning_index','batting_we_before','pitcher_end']:
    add('last_pa_'+col,lag(a[col],1),'直前完了打席の'+col)
history['last_pa_event']=history.pop('last_pa_events');descriptions['last_pa_event']=descriptions.pop('last_pa_events')
for col in ['hits','walks','strikeouts','reached','actual_reach','outs','home_runs','error_reach','sac_bunts','sac_flies','actual_pitches']:
    add('last_pa_'+col,history[col+'_last_1pa'],'直前完了打席の'+col)
for col in ['pa_count','hits','walks','strikeouts','reached','actual_pitches']:
    add(col+'_in_half_inning_before',F[col].groupby(half).cumsum()-F[col],'同半イニング先行観測PAの累積（未完了の球を含む）')
# Raw running workload and streaks. Never count unfinished PAs as a batting outcome.
for col in ['hits','actual_reach','walks','strikeouts','outs','reached']:
    for scope,grp in [('team',team),('half',half),('pitcher',[a.game_pk,a.fielding_team])]:
        flags=F[col].eq(1)&done; reset=done&~flags
        if scope=='pitcher':reset=reset|a.pitcher_start.ne(a.pitcher_end.groupby(grp).shift())|a.multi_pitcher_pa.eq(1)
        segment=reset.astype(int).groupby(grp).cumsum()
        wins=flags & (~a.multi_pitcher_pa.eq(1) if scope=='pitcher' else True)
        val=wins.astype(int).groupby(grp+[segment]).cumsum()-wins.astype(int)
        # A reset due to current result must not erase the incoming run.
        prior=(val+wins.astype(int)).groupby(grp).shift().fillna(0)
        if scope=='pitcher':prior=prior.where(a.pitcher_start.eq(a.pitcher_end.groupby(grp).shift()),0)
        add(scope+'_consecutive_'+col,prior.astype(int),'参照前の連続完了打席数。投手は交代を境に区切る')
for col in ['hits','home_runs','actual_reach','strikeouts','error_reach','sac_bunts']:
    ords=a.team_pa_index.where(done&F[col].gt(0)).groupby(team).ffill().groupby(team).shift()
    add('pa_since_last_'+col,pd.to_numeric(orig.prev_team_pa_index)-ords,'攻撃側完了打席の経過数。直前は0、未発生は空欄')
lastreach=a.events.where(done&reach).groupby(team).ffill().groupby(team).shift()
add('last_reach_event',lastreach,'同チームの直近の観測出塁方法')
for k,v in [('hit',['single','double','triple','home_run']),('walk',['walk','intent_walk']),('error',['field_error']),('hbp',['hit_by_pitch'])]:add('last_reach_'+k+'_flag',lastreach.isin(v).astype(float).where(lastreach.notna()),'直近の出塁結果')
# Half totals: runs from canonical score ledger, independent of missing PA numbers.
agg=a[H+['inning','inning_topbot','batting_team','fielding_team']].drop_duplicates(H).set_index(H)
for c in ['hits','walks','intentional_walks','hit_by_pitch','strikeouts','actual_reach','home_runs','actual_pitches','automatic_calls','pa_count','error_reach']:
    agg[c]=F[c].groupby(half).sum()
agg=agg.rename(columns={'actual_pitches':'actual_pitch_count','automatic_calls':'automatic_call_count','pa_count':'completed_pa_count','actual_reach':'reached_count'})
agg['incomplete_pa_count']=(~done).astype(int).groupby(half).sum()
agg['runs_scored']=sc.groupby(H).runs_scored.sum().reindex(agg.index,fill_value=0)
rbase=r[['on_1b','on_2b','on_3b']].notna();rawhalf=[r.game_pk,r.half_inning_index]
for c,val in [('max_runners',rbase.sum(axis=1)),('risp',rbase.iloc[:,1:].any(axis=1)),('low_out_risp',(r.outs_when_up<2)&rbase.iloc[:,1:].any(axis=1)),('third_base',rbase.on_3b),('bases_loaded',rbase.all(axis=1))]:agg[c]=val.groupby(rawhalf).max()
agg['risp_opportunities']=a.risp_flag.groupby(half).sum()
last=a.groupby(H).tail(1).set_index(H).reindex(agg.index)
end3=last.quality_outs_after.eq(3)|agg.index.isin(set(zip(gaps.game_pk,gaps.official_inning*2-gaps.official_half.eq('Top').astype(int))))|agg.groupby(level=0).cumcount(ascending=False).gt(0)
agg['half_inning_end_reason']=np.where(end3,'three_outs',np.where((last.inning_topbot=='Bot')&(last.home_score_after>last.away_score_after)&(last.home_score_before<=last.away_score_before),'walkoff','end_unverified'))
agg['half_inning_completed']=agg.half_inning_end_reason.ne('end_unverified').astype(int)
agg['extra_runner_flag']=a.groupby(H).runner_on_2b.first()*agg.inning.gt(9)
agg['three_batters_faced_flag']=agg.completed_pa_count.eq(3).astype(int)
agg['three_up_three_down_flag']=(end3&agg.completed_pa_count.eq(3)&agg.reached_count.eq(0)&agg.incomplete_pa_count.eq(0)&agg.runs_scored.eq(0)&agg.extra_runner_flag.eq(0)).astype(float).where(agg.half_inning_completed.eq(1))
for i,c in enumerate(['runners_left_on_base','risp_left_on_base']):agg[c]=[left.get(k,(np.nan,np.nan))[i] for k in agg.index]
for c,prefix in [('stolen_bases','stolen_base'),('caught_stealing','caught_stealing'),('errors','error')]:
    subset=moves[moves.advance_event_type.str.contains(prefix,na=False)].drop_duplicates(H+['at_bat_number','event_order'] if c=='errors' else H+['at_bat_number','event_order','runner_id'])
    agg[c]=subset.groupby(H).size().reindex(agg.index,fill_value=0).where(agg.index.get_level_values(0).isin(checked))
agg['shutout']=agg.runs_scored.eq(0).astype(int)
save(agg.reset_index(),'half_inning_summary_2026.csv')
for back,label in [(1,'defensive'),(2,'offensive')]:
    keys=pd.MultiIndex.from_arrays([a.game_pk,a.half_inning_index-back]);prevhalf=agg.reindex(keys).set_axis(a.index)
    for c in ['completed_pa_count','runs_scored','hits','walks','strikeouts','actual_pitch_count','three_up_three_down_flag','runners_left_on_base','risp_left_on_base','reached_count','max_runners','risp_opportunities','bases_loaded','shutout','low_out_risp','risp','third_base']:
        name={'completed_pa_count':'pa_count','runs_scored':'runs' if back==2 else 'runs_allowed','actual_pitch_count':'pitches','three_up_three_down_flag':'3up3down','runners_left_on_base':'lob','risp_left_on_base':'risp_lob','reached_count':'reached'}.get(c,c)
        add('prev_'+label+'_inning_'+name,prevhalf[c],f'現在攻撃側から見た{back}半回前の終了済み集計')
    if back==1:
        for c in ['risp','low_out_risp','bases_loaded']:add('escaped_'+c+'_jam',(prevhalf[c].eq(1)&prevhalf.shutout.eq(1)).astype(float).where(prevhalf[c].notna()),'前回守備で該当状態を観測して無失点')
# Replay score changes before the first observation only, keeping two team perspectives.
first_raw=r.groupby('row').head(1).set_index('row').reindex(a.index)
cut=pd.Series(r.index,index=r.index).groupby(r.row).first().reindex(a.index).to_numpy()*2
paths=defaultdict(list);bygame={k:list(f.itertuples()) for k,f in sc.groupby('game_pk')}
for game,frame in a.groupby('game_pk',sort=False):
    changes=bygame.get(game,[]);j=0;first_team=None;record=defaultdict(Counter);lastscore={};maxlead=Counter();maxdef=Counter();global_last=None
    for z in frame.itertuples():
        idx=z.Index;t=z.batting_team;op=z.fielding_team
        while j<len(changes) and changes[j].event_order<=cut[idx]:
            x=changes[j];j+=1;team0=x.scoring_team;other=z.home_team if team0==z.away_team else z.away_team
            if first_team is None:first_team=team0
            margin0=x.home_score_after-x.away_score_after
            for club,mar in [(z.home_team,margin0),(z.away_team,-margin0)]:
                maxlead[club]=max(maxlead[club],mar);maxdef[club]=max(maxdef[club],-mar)
            trans_type=x.transition
            if trans_type=='tie':record[team0]['tied']+=1;record[other]['tied_by']+=1
            if trans_type in ['go_ahead','reverse']:record[team0]['lead']+=1
            if trans_type=='reverse':record[team0]['reverse']+=1
            if trans_type in ['tie','reverse']:record[other]['lost']+=1
            lastscore[team0]=x;global_last=x
        rec=record[t];ls=lastscore.get(t);la=lastscore.get(op)
        vals=dict(team_scored_first_flag=int(first_team==t) if first_team else None,team_allowed_first_score_flag=int(first_team==op) if first_team else None,times_tied_game=rec['tied'],times_game_tied_by_opponent=rec['tied_by'],times_took_lead=rec['lead'],times_lost_lead=rec['lost'],times_came_from_behind=rec['reverse'],max_lead_before=maxlead[t],max_deficit_before=maxdef[t],comeback_amount=z.score_diff+maxdef[t],lead_lost_amount=maxlead[t]-z.score_diff,last_scoring_event_type=global_last.transition if global_last else None,last_scoring_method=global_last.scoring_method if global_last else None,last_scoring_event_id=global_last.event_id if global_last else None,half_innings_since_last_run=z.half_inning_index-ls.half_inning_index if ls else None,half_innings_since_last_run_allowed=z.half_inning_index-la.half_inning_index if la else None)
        paths[idx]=vals
for c,v in pd.DataFrame.from_dict(paths,orient='index').reindex(a.index).items():add(c,v,'得点イベント順を現在の初観測直前まで再生。現在攻撃チーム視点。最大点差は0を含む')
halfstart=a.groupby(H).head(1).index
pre_half=a.groupby(H).bat_score_before.transform('first')
pre_first=sc[(sc.before_observation==1)&sc.pitch_number.eq(1)].groupby('row').runs_scored.sum().reindex(a.index,fill_value=0)
add('runs_in_half_inning_before',a.bat_score_before-(pre_half-pre_first.where(a.index.isin(halfstart),0).groupby(half).transform('max')),'半回開始から基準時点までの得点')
for c in ['scoring_half_innings_before','max_runs_in_single_half_inning_before','runs_scored_in_previous_completed_innings']:
    temp=agg.reset_index();gr=temp.groupby(['game_pk','batting_team'])
    temp['value']=gr.runs_scored.transform(lambda x: (x.gt(0).cumsum() if c.startswith('scoring') else x.cummax() if c.startswith('max') else x.cumsum()).shift(fill_value=0))
    add(c,temp.set_index(H).value.reindex(pd.MultiIndex.from_frame(a[H])).set_axis(a.index),'現在攻撃側の終了済み半回のみ')
# H6: changes are detected at first observed pitch by the incoming pitcher. Unknown exact moment is retained.
old=a.pitcher_end.groupby([a.game_pk,a.fielding_team]).shift()
change=old.notna()&old.ne(a.pitcher_start)
add('pitcher_change_flag',change.astype(int),'前回守備最終投手と開始投手の相違。初観測で判明')
add('previous_pitcher_id',old,'直前守備観測PAの終了投手')
add('new_pitcher_id',a.pitcher_start.where(change),'変更を初観測した投手ID')
add('pitcher_change_at_inning_start',(change&a.index.isin(halfstart)).astype(int),'交代を半回初観測時に認識')
add('pitcher_change_mid_inning',(change&~a.index.isin(halfstart)).astype(int),'交代を半回途中で初認識')
for c in ['pitcher_change','pinch_hitter','pinch_runner']:
    flags=pd.Series(np.nan,index=a.index);flags.loc[a.game_pk.isin(checked)]=0
    for k,items in subs.items():
        if k in lookup and any(x['event_type']==c and x['pre_first'] for x in items):flags.iat[lookup[k]]=1
    add(c+'_official_pre_first',flags,'公式PBPの初観測より前の交代アクション。未取得は不明')
    found=pd.Series(np.nan,index=a.index)
    for k,items in subs.items():
        if k in lookup and any(x['event_type']==c for x in items):found.iat[lookup[k]]=1
    # completed team ordinal at known occurrence; current pre-first change has age zero
    ord0=done.astype(int).groupby(team).cumsum()
    stamp=ord0.where(found.eq(1)).groupby(team).ffill().groupby(team).shift()
    age=(ord0-done.astype(int)-stamp).where(a.game_pk.isin(checked)).mask(flags.eq(1),0)
    add('pa_since_'+c,age,'攻撃側完了数で測る公式交代からの経過。公式取得範囲')
# Position at known movements, including verified pre-observation actions. Unknown games stay unknown.
move_groups={k:f for k,f in moves.groupby(K)}
prior_move={};progress=[];ages=defaultdict(dict)
for z in a.itertuples():
    k=(z.game_pk,z.at_bat_number);hkey=(z.game_pk,z.half_inning_index);teamkey=(z.game_pk,z.batting_team)
    rows=move_groups.get(k);current=[] if rows is None else list(rows.itertuples())
    def update(items):
        live=[x for x in items if not x.runner_out and pd.notna(x.advance_to_base) and x.advance_from_base!=x.advance_to_base]
        if live:
            ix=max(x.event_order for x in live if pd.notna(x.event_order));lastm=[x for x in live if x.event_order==ix]
            methods=sorted({x.last_runner_advance_method for x in lastm})
            prior_move[hkey]=('|'.join(methods),'|'.join(str(x.advance_from_base) for x in lastm),'|'.join(str(x.advance_to_base) for x in lastm),'|'.join(x.event_id for x in lastm))
    update([x for x in current if x.pre_first]);progress.append(prior_move.get(hkey,(None,)*4));update([x for x in current if not x.pre_first])
for j,c in enumerate(['last_runner_advance_method','advance_from_base','advance_to_base','last_advance_event_ids']):add(c,[x[j] for x in progress],'同半回・公式走者移動の直近確定アクション。複数原因は併記。欠番イベントには投球なし')
for name,b in [('two_or_more_reached_last_3pa',history['reached_last_3pa']>=2),('zero_reached_last_3pa',history['reached_last_3pa']==0)]:add(name,b.astype(float).where(history['reached_last_3pa'].notna()),'安打・非敬遠四球・死球による研究用出塁')
for name in ['hits','walks','strikeouts']:add('consecutive_'+name+'_2plus',(history['team_consecutive_'+name]>=2).astype(int),'同チーム連続2以上')
for w in [1,3]:add(f'home_run_in_last_{w}pa',history[f'home_runs_last_{w}pa'].gt(0).astype(float).where(history[f'prior_pa_{w}'].notna()),'指定窓に本塁打あり')
# Pitcher-specific observed actual pitch history across all prior pitches (including incomplete PA).
pk=[r.game_pk,r.pitcher]
for c in ['swings','whiffs','actual_pitches','in_zone','out_zone','chases','balls','speed_sum','speed_n']:
    prior=pitch[c].fillna(0).groupby(pk).cumsum()-pitch[c].fillna(0)
    vals=prior.groupby(r.row).first().reindex(a.index)
    add('pitcher_game_prior_'+c,vals,'同試合・現在投手の基準前全投球。未完了PAを含む')
# Add observed substitutions where no matching official change exists.
official_changes={(x.game_pk,x.at_bat_number,x.new_player_id) for x in iv[iv.event_type=='pitcher_change'].itertuples()}
priorpit=r.pitcher.groupby([r.game_pk,r.inning_topbot]).shift()
sw=r.loc[priorpit.notna()&priorpit.ne(r.pitcher)].copy();sw['previous_pitcher_id']=priorpit.loc[sw.index]
records=[]
for x in sw.itertuples():
    key=(x.game_pk,x.at_bat_number,x.pitcher);z=a.iloc[x.row]
    matches=iv.index[(iv.game_pk==x.game_pk)&(iv.at_bat_number==x.at_bat_number)&(iv.new_player_id==x.pitcher)&(iv.event_type=='pitcher_change')]
    fields=dict(previous_pitcher_id=x.previous_pitcher_id,observed_pitch_number=x.pitch_number,pitcher_change_mid_pa=int(x.pitch_number>1),first_observed_outs=x.outs_when_up,observed_home_score=x.home_score,observed_away_score=x.away_score,observed_runner_state=''.join(str(int(pd.notna(v))) for v in [x.on_1b,x.on_2b,x.on_3b]),pre_PA_hit_streak=history['team_consecutive_hits'][x.row],pre_PA_walk_streak=history['team_consecutive_walks'][x.row],pre_PA_WE=z.batting_we_before)
    if len(matches):
        for c,v in fields.items():iv.loc[matches,c]=v
    else:records.append(dict(game_pk=x.game_pk,at_bat_number=x.at_bat_number,event_type='pitcher_change',new_player_id=x.pitcher,source='raw_first_observed_change',event_id=f'change/{x.game_pk}/{x.at_bat_number}/{x.pitch_number}',half_inning_index=x.half_inning_index,**fields))
bunts=r[r.description.str.contains('bunt')|r.des.fillna('').str.contains(r'\bbunts?\b',case=False,regex=True)&r.events.notna()|r.events.eq('sac_bunt')].drop_duplicates(K)
for x in bunts.itertuples():records.append(dict(game_pk=x.game_pk,at_bat_number=x.at_bat_number,event_type='observed_bunt',source='raw_description_or_text',event_id=f'bunt/{x.game_pk}/{x.at_bat_number}',observed_pitch_number=x.pitch_number,half_inning_index=x.half_inning_index,bunt_result=a.events.iat[x.row]))
iv=pd.concat([iv,pd.DataFrame(records)],ignore_index=True);save(iv,'intervention_history_2026.csv')
# Additional fixed event anchors include outs on the bases (also zero-pitch gaps) and terminal outcomes.
anchors=pd.concat([sc[K+['half_inning_index','event_id','transition','event_order']].rename(columns={'transition':'event_type'}),moves[K+['half_inning_index','event_id','advance_event_type','event_order']].rename(columns={'advance_event_type':'event_type'}),iv[K+['half_inning_index','event_id','event_type','event_order']],a.loc[done,K+['half_inning_index','events']].rename(columns={'events':'event_type'}).assign(event_id=lambda f:'pa/'+f.game_pk.astype(str)+'/'+f.at_bat_number.astype(str))],ignore_index=True)
anchors['anchor_kind']=anchors.event_id.str.split('/').str[0];save(anchors,'history_event_anchors_2026.csv')
# Exact end-WE unavailable. Use first 7th observation as an expressly labelled proxy after state checks.
six=[]
for game,part in agg.reset_index().query('half_inning_index<=12').groupby('game_pk'):
    if part.half_inning_index.max()!=12 or part.iloc[-1].half_inning_completed!=1:continue
    scores6=sc[(sc.game_pk==game)&(sc.half_inning_index<=12)]
    teams=part.batting_team.drop_duplicates().tolist()
    seventh=first_raw[(first_raw.game_pk==game)&(first_raw.half_inning_index==13)].head(1)
    for club in teams:
        p=part[part.batting_team==club];defense=part[part.fielding_team==club];runs=p.runs_scored.sum();allowed=defense.runs_scored.sum()
        proxy=np.nan
        if len(seventh):
            z=a.loc[seventh.index[0]]
            if z.outs_before==0 and z.runner_state=='000' and z.home_score_before+z.away_score_before==runs+allowed:proxy=z.home_we_before if z.home_team==club else round(1-z.home_we_before,10)
        ss=scores6[scores6.scoring_team==club];end=scores6.home_score_after-scores6.away_score_after
        home=club==part.loc[part.inning_topbot.eq('Bot'),'batting_team'].iloc[0];mar=end if home else -end
        six.append(dict(game_pk=game,team=club,opponent_team=defense.batting_team.iloc[0],is_home_team=int(home),score_at_end_of_6th=runs,opponent_score_at_end_of_6th=allowed,score_diff_at_end_of_6th=runs-allowed,we_at_end_of_6th=np.nan,we_7th_first_observation_proxy=proxy,we_near_50_proxy=int(.45<=proxy<=.55) if pd.notna(proxy) else None,first_scoring_team=scores6.scoring_team.iloc[0] if len(scores6) else None,max_lead_through_6th=max([0,*mar]),max_deficit_through_6th=max([0,*-mar]),hits_through_6th=p.hits.sum(),walks_through_6th=p.walks.sum(),strikeouts_through_6th=p.strikeouts.sum(),errors_through_6th=defense.errors.sum(min_count=len(defense)),offensive_three_up_three_down_count=p.three_up_three_down_flag.sum(min_count=len(p)),defensive_three_up_three_down_count=defense.three_up_three_down_flag.sum(min_count=len(defense)),pitches_through_6th=p.actual_pitch_count.sum(),runs_by_inning_through_6th='|'.join(p.runs_scored.astype(str)),lead_change_count_through_6th=ss.transition.isin(['go_ahead','reverse']).sum(),comeback_count_through_6th=ss.transition.eq('reverse').sum()))
six=pd.DataFrame(six);save(six,'game_end_6th_history_2026.csv')
# Fixed-time ages for score events, runner outs and interventions; nearest completed count is global.
game_count=done.groupby(a.game_pk).cumsum().astype(int);before_count=game_count-done.astype(int)
team_total=done.groupby(team).cumsum().astype(int)
for feature,frame0,kind in [('last_run',sc,'score'),('last_run_allowed',sc,'allowed'),('last_tie',sc[sc.transition.eq('tie')],'score'),('last_lead_change',sc[sc.transition.isin(['reverse','go_ahead'])],'score'),('last_stolen_base',moves[moves.advance_event_type.str.startswith('stolen_base')],'move'),('last_caught_stealing',moves[moves.advance_event_type.str.contains('caught_stealing')],'move'),('last_error',moves[moves.advance_event_type.str.contains('error')],'move'),('bunt',iv[iv.event_type.eq('observed_bunt')],'bunt')]:
    data=defaultdict(list)
    for x in frame0.itertuples():
        key=(x.game_pk,x.at_bat_number);i=lookup.get(key)
        if i is None:
            if x.game_pk not in checked:continue
            positions=a.index[(a.game_pk==x.game_pk)&(a.at_bat_number<x.at_bat_number)]
            if not len(positions):continue
            i=positions[-1];pre=False
        else:pre=(x.event_order<=cut[i]) if kind in ['score','allowed'] else bool(getattr(x,'pre_first',0)) if kind=='move' else False
        club=a.fielding_team.iat[i] if kind=='allowed' else a.batting_team.iat[i]
        data[(x.game_pk,club)].append((i if pre else i+1,before_count.iat[i] if pre else game_count.iat[i]))
    result=np.full(n,np.nan)
    for key,group in a.groupby(['game_pk','batting_team']).groups.items():
        vals=sorted(data.get(key,[]))
        if not vals:continue
        x,y=np.array(vals).T;ix=np.searchsorted(x,group,side='right')-1;valid=ix>=0
        result[group[valid]]=before_count.to_numpy()[group[valid]]-y[ix[valid]]
    add('pa_since_'+feature,result,'試合全体の経過完了PA数、直後0。走塁・失策は公式観測のみ、バントは確認企図のみ')
# Team viewpoint WE benchmarks, and first response after the opponent opened scoring.
for back,label in [(1,'defensive'),(2,'offensive')]:
    ref=a.groupby(H).home_we_before.first().reindex(pd.MultiIndex.from_arrays([a.game_pk,a.half_inning_index-back])).set_axis(a.index)
    add('we_change_since_previous_'+label+'_inning',(a.home_we_before-ref).where(a.is_home_batting.eq(1),ref-a.home_we_before),'前回該当半回の最初の観測から現在まで、同チーム視点')
responses={}
for x in sc[sc.first_game_run].itertuples():
    k=(x.game_pk,x.half_inning_index+1)
    if k in agg.index:
        f=agg.loc[k];tr=sc[(sc.game_pk==x.game_pk)&(sc.half_inning_index==k[1])]
        responses[(x.game_pk,f.batting_team)]=(k[1],int(f.runs_scored),int(tr.transition.eq('tie').any()),int(tr.transition.isin(['reverse','go_ahead']).any()))
rv=[responses.get((z.game_pk,z.batting_team)) for z in a.itertuples()]
for j,col in enumerate(['response_half','first_response_runs','first_response_tied','first_response_led']):
    add(col,[v[j] if v and h>v[0] else None for v,h in zip(rv,a.half_inning_index)],'相手先制後の最初の自軍攻撃が終了してから利用')
lastbunt=F.sac_bunts.eq(1)
add('last_pa_sacrifice_bunt_flag',lag(F.sac_bunts,1),'直前完了PAで犠打')
# Missing or ambiguous official actions are separate from known zero.
# Additional score, movement and action context at the observation boundary.
for w in (1,3,5):
    add(f'we_before_prev_{w}pa',lag(a.batting_we_before,w),f'同チーム第{w}先行完了PAの開始WE')
    if w>1:add(f'we_trend_last_{w}pa',np.sign(history[f'we_change_last_{w}pa']),'同チーム開始WE差の符号')
for name,fn in [('max_we_before','cummax'),('min_we_before','cummin')]:
    home_we=a.home_we_before.groupby(a.game_pk)
    hi=home_we.cummax();lo=home_we.cummin()
    add(name,(hi.where(a.is_home_batting.eq(1),1-lo) if fn=='cummax' else lo.where(a.is_home_batting.eq(1),1-hi)),'試合開始から現在の開始観測までの同チーム視点WE極値')
add('we_range_before',history['max_we_before']-history['min_we_before'],'開始観測WEの最大−最小')
for new,oldname in {'last_pa_hit_flag':'last_pa_hits','last_pa_walk_flag':'last_pa_walks','last_pa_error_reach_flag':'last_pa_error_reach','last_pa_strikeout_flag':'last_pa_strikeouts','last_pa_sac_fly_flag':'last_pa_sac_flies','last_pa_sac_bunt_flag':'last_pa_sac_bunts','consecutive_hits_allowed':'team_consecutive_hits','consecutive_walks_allowed':'team_consecutive_walks','consecutive_strikeouts_recorded':'team_consecutive_strikeouts','consecutive_batters_retired':'team_consecutive_outs','consecutive_non_reached':'team_consecutive_outs','pa_since_last_hit':'pa_since_last_hits','pa_since_last_home_run':'pa_since_last_home_runs','pa_since_last_strikeout':'pa_since_last_strikeouts','pa_since_last_reach':'pa_since_last_actual_reach'}.items():
    add(new,history[oldname],descriptions[oldname])
add('last_half_pa_event',history['last_pa_event'].where(history['last_pa_half_inning_index']==a.half_inning_index),'直前完了PAが同半回の場合の結果')
for w in (1,3,5):
    for coord in ['plate_x','plate_z']:
        pref=lambda c:history[f'{coord}_{c}_last_{w}pa']
        denom=pref('n').replace(0,np.nan)
        add(f'{coord}_sd_last_{w}pa',np.sqrt((pref('sq')/denom-(pref('sum')/denom)**2).clip(lower=0)),f'先行{w}打席の有効測定位置の母標準偏差')
for keyname,col in [('error_in_last_3pa','error_reach_last_3pa')]:
    add(keyname,history[col].gt(0).astype(float).where(history[col].notna()),'失策出塁の観測（全守備失策とは区別）')
add('caught_stealing_recently',(history['pa_since_last_caught_stealing']<3).astype(float) if isinstance(history['pa_since_last_caught_stealing'],pd.Series) else pd.Series(history['pa_since_last_caught_stealing']).lt(3).astype(float).where(a.game_pk.isin(checked)),'公式記録の直近3試合完了打席相当以内')
# First observed chance: use raw pre-pitch states and expose milestones only after observation.
for tag,mask in [('risp',rbase.iloc[:,1:].any(axis=1)),('bases_loaded',rbase.all(axis=1))]:
    milestones=r.loc[mask].drop_duplicates(H)
    prior_pitches=physical.astype(int).groupby(rawhalf).cumsum()-physical.astype(int)
    pos=milestones.set_index(H).index
    times=pd.Series(2*milestones.index.to_numpy(),index=pos)
    refindex=pd.MultiIndex.from_frame(a[H]);visible=times.reindex(refindex).to_numpy()<=cut
    for suffix,values in [('pitches',prior_pitches.loc[milestones.index]),('completed_pa',np.asarray(history['pa_count_in_half_inning_before'])[milestones.row]),('outs',milestones.outs_when_up)]:
        field=pd.Series(np.asarray(values),index=pos).reindex(refindex).set_axis(a.index)
        add(f'first_observed_{tag}_{suffix}',field.where(visible),'半回で初めて該当状態を投球前に観測した時点（現在以前）')
# Track existing runners' origins from preceding terminal batter IDs within the half.
entry={};origins=[]
for z in a.itertuples():
    k=(z.game_pk,z.half_inning_index)
    origins.append([entry.get((k,int(rid))) if pd.notna(rid) else None for rid in [z.on_1b_before,z.on_2b_before,z.on_3b_before]])
    if done.iat[z.Index] and reach.iat[z.Index]:entry[(k,z.batter_end)]=z.events
for j in range(3):add(f'runner_{j+1}b_reach_method',[x[j] for x in origins],'同半回の走者IDと先行出塁打者を照合。代走・自動配置は不明')
for c in ['pinch_hitter','pinch_runner']:add(c+'_flag',history[c+'_official_pre_first'],'初回観測前に公式確認した交代')
# Exact timing unavailable for unverified changes; elapsed actual pitches based on observed current stint.
changed_before=change|a.multi_pitcher_pa.groupby(team).shift().eq(1)
add('pitches_since_pitcher_change',a.pitcher_pitch_count_before.where(changed_before.groupby(team).cummax()),'観測交代後の現在投手の試合内先行球数')
for c in ['pitches','hits','walks','strikeouts','reached']:
    if c=='pitches':add('pitches_in_half_inning_before',history['actual_pitches_in_half_inning_before'],'未完了PAも含む半回先行実投球数')

h=pd.concat([a[K],pd.DataFrame(history,index=a.index)],axis=1)
save(h,'past_history_H_2026.csv')
major=['last_pa_event','hits_last_3pa','reached_last_3pa','runs_last_5pa','team_consecutive_hits','prev_offensive_inning_runs','prev_defensive_inning_runs_allowed','last_runner_advance_method','last_scoring_event_id','pitcher_change_flag','pa_since_last_run']
save(pd.concat([orig,h[major]],axis=1),'research_pa_2026_history.csv')
halfcols=[c for c in history if c.startswith(('prev_offensive','prev_defensive','escaped_'))]
hs=pd.concat([a.loc[halfstart,K+['inning','half_inning_index','batting_team','fielding_team']],h.loc[halfstart,halfcols]],axis=1)
save(hs,'half_inning_start_history_2026.csv')
supprows=[]
for z in a.itertuples():
    reasons=[]
    if z.game_pk not in checked:reasons.append(('official_play_events_runners','7,9,17,24,25,29,30–36','high'))

    for need,ids,priority in reasons:supprows.append([z.game_pk,z.at_bat_number,need,ids,priority])
for z in last.itertuples():
    if (z.Index not in left):supprows.append([z.Index[0],z.at_bat_number,'official_stranded_runners','7','high'])
for z in six.drop_duplicates('game_pk').itertuples():supprows.append([z.game_pk,None,'verified_end_6_WE','12','medium'])
for z in observed.itertuples():supprows.append([z.game_pk,z.at_bat_number,'resolve_observation_interval_if_needed','9,24,25,29,36','medium'])
save(pd.DataFrame(supprows,columns=K+['needed_information','hypothesis_ids','priority']).drop_duplicates(),'history_supplement_required.csv')
# Hypothesis specifications: availability is evaluated on the stated unit and required fields.
spec=[
('前回攻撃の三者凡退','half','prev_offensive_inning_3up3down'),('前回守備の三者凡退','half','prev_defensive_inning_3up3down'),('前回守備の奪三振','half','prev_defensive_inning_strikeouts'),('前回守備の球数','half','prev_defensive_inning_pitches'),('得点直後の守備','half','prev_defensive_inning_runs_allowed'),('初得点・勝ち越し・逆転直後の守備','score','transition first_game_run'),('得点圏残塁後の守備','half','prev_defensive_inning_risp_lob'),('ピンチ脱出後の攻撃','half','escaped_risp_jam'),('暴投と打撃による進塁','move','last_runner_advance_method'),('チャンスまでの球数','PA','actual_pitches_in_half_inning_before'),('安打と失策出塁','PA','last_reach_event'),('6回終了WE50%','six','we_7th_first_observation_proxy'),('同点の両チーム','score','transition'),('先制と逆転','score','transition first_game_run'),('3点差から1点差','PA','max_deficit_before comeback_amount'),('分散得点と集中得点','half_total','runs_scored'),('本塁打・連打による同点','score','transition scoring_method'),('先制後の反撃','PA','first_response_runs'),('WE上昇・下降','PA','we_change_last_3pa'),('連続出塁','PA','team_consecutive_reached'),('連続奪三振','PA','pitcher_consecutive_strikeouts'),('連続四球・被安打','PA','team_consecutive_walks team_consecutive_hits'),('本塁打直後','PA','home_run_in_last_1pa'),('失策後の投手','PA','pa_since_last_error'),('盗塁死後の攻撃','PA','pa_since_last_caught_stealing'),('本塁打後Swing%','PA','home_run_in_last_1pa swings_last_1pa actual_pitches_last_1pa'),('連続凡退後Chase%','PA','team_consecutive_outs'),('追い上げ中Swing%','PA','comeback_amount'),('失策後の投手制球','PA','pa_since_last_error pitcher_game_prior_balls'),('連続被安打後の交代と続投','PA','pitcher_change_flag team_consecutive_hits'),('失点と投手交代','PA','pitcher_change_flag runs_in_half_inning_before'),('交代と半回開始','PA','pitcher_change_at_inning_start pitcher_change_mid_inning'),('連続凡退と代打','PA','team_consecutive_outs pinch_hitter_official_pre_first'),('バント後の攻撃','PA','pa_since_bunt'),('チャンスでの投手交代','PA','pitcher_change_flag'),('進塁打と犠打','move','last_runner_advance_method advance_from_base advance_to_base')]
limitations={7:'未確定の得点圏残塁',8:'投球間にのみ存在するピンチ',9:'未取得試合の公式進塁理由',10:'観測間で初到達したチャンスの時刻',12:'6回終了そのもののWE',17:'得点原因不明・複数進塁の識別',21:'打席途中交代時の個人への三振帰属',24:'全試合の打撃・送球失策',25:'全試合の公式走塁イベント',27:'打者が実際に出塁したか曖昧な複合プレー',29:'全試合の公式失策',30:'一部交代の厳密な決定時刻',31:'投球間の交代直前の状態',32:'未照合試合の公式交代時刻',33:'未取得試合の公式代打',34:'未記載のバント企図・失敗',35:'一部交代時の正確な走者状態',36:'全試合の公式走者移動・複合原因'}
maps=[]
for i,(desc,unit,fields) in enumerate(spec,1):
    df={'half':hs,'PA':h,'six':six,'move':trans,'score':sc,'half_total':agg}[unit];cols=fields.split();valid=df[cols].notna().all(axis=1)
    if unit=='move':valid &= df.advance_event_confirmed.eq(1)&df.last_runner_advance_method.ne('unknown')
    if i==17:valid &= df.scoring_method.ne('unknown')
    miss=limitations.get(i,'');maps.append(dict(hypothesis_id=i,hypothesis_description=desc,analysis_unit=unit,reference_time={'PA':'最初の観測直前','half':'半回開始','move':'走者イベント時','score':'得点直後','six':'6回終了（WEは7表初観測代理）','half_total':'終了半回'}[unit],required_history_features=fields,created_history_features=fields,missing_history_features=miss,source='Statcast / cached MLB PBP / quality_checked',available_count=int(valid.sum()),unavailable_count=int((~valid).sum()),additional_data_required=miss,readiness_status='partial' if miss else 'ready',notes='件数は当該観測粒度で列が揃う件数。比較条件への該当例数ではない。現在状態は作業Cをキー結合'))
mapping=pd.DataFrame(maps);save(mapping,'hypothesis_feature_mapping.csv')
catalog=[]
for c in history:
    family='H5' if any(x in c for x in ['pitch_type','speed','zone','swings','chases','whiff','plate_','fouls','takes','ball_rate','strike_rate','swing_pct','physical','pitcher_game']) else 'H1' if c.startswith(('prev_offensive','prev_defensive','escaped')) else 'H7' if c.startswith(('pa_since','half_innings_since')) else 'H6' if any(x in c for x in ['pitcher_change','pinch_','pitcher_id','bunt_flag']) else 'H3' if any(x in c for x in ['we_change','response','scoring','lead','deficit','comeback','tied','first_score','came_from','previous_completed_innings']) else 'H2' if any(x in c for x in ['advance','last_reach','in_half_inning_before','last_pa']) else 'H4'
    catalog.append(dict(column_name=c,family=family,definition=descriptions[c],reference_window=c,source='作業A/B/C・Statcast・保存済み公式記録（各定義参照）',missing_meaning='履歴不足、イベント未観測、分母ゼロ、または根拠不足',available=int(h[c].notna().sum()),missing=int(h[c].isna().sum())))
catalog=pd.DataFrame(catalog);save(catalog,'history_feature_list.csv')
# Persisted validation: independently identify prior rows by bisecting the complete team sequence.
from bisect import bisect_left
test=pd.read_csv(O/'past_history_H_2026.csv',low_memory=False)
validation=[]
def check(name,values):
    x=np.asarray(values,dtype=bool);validation.append(dict(check=name,checked=x.size,errors=int((~x).sum())));assert x.all(),name
check('PA keys',test[K].eq(a[K]).all(axis=1));check('unique PA',~test.duplicated(K))
for w in [1,3,5]:
    expected=pd.Series(np.nan,index=a.index);hit=expected.copy();halfhit=expected.copy()
    for _,f in a.groupby(['game_pk','batting_team']):
        u=f[f.is_completed.eq(1)];nums=u.at_bat_number.to_numpy();i=np.searchsorted(nums,f.at_bat_number.to_numpy())-w;valid=i>=0
        expected.loc[f.index[valid]]=nums[i[valid]]
        totals=np.r_[0,F.hits.loc[u.index].cumsum().values];cnt=totals[i[valid]+w]-totals[i[valid]]
        hit.loc[f.index[valid]]=cnt
        same=u.half_inning_index.to_numpy()[i[valid]]==f.half_inning_index.to_numpy()[valid];halfhit.loc[f.index[valid][same]]=cnt[same]
    for c,v in [(f'prior_pa_{w}',expected),(f'hits_last_{w}pa',hit),(f'half_hits_last_{w}pa',halfhit)]:check(c,np.isclose(test[c],v,equal_nan=True))
# rowwise verification of original text values in the extended exported table
offset=0
for chunk in pd.read_csv(O/'research_pa_2026_history.csv',usecols=orig.columns,dtype=str,keep_default_na=False,chunksize=10000):
    check('C原列一致',[chunk.reset_index(drop=True).equals(orig.iloc[offset:offset+len(chunk)].reset_index(drop=True))]);offset+=len(chunk)
check('preserved rows',[offset==n]);check('actual pitches',[agg.actual_pitch_count.sum()==physical.sum()]);check('score supplements',[sc.before_observation.sum()==41]);check('game score totals',[agg.runs_scored.sum()==sc.runs_scored.sum()])
for name,df0 in [('half_inning_summary_2026',agg),('half_inning_start_history_2026',hs),('score_path_history_2026',sc),('game_end_6th_history_2026',six),('event_transition_history_2026',trans),('intervention_history_2026',iv),('history_event_anchors_2026',anchors),('hypothesis_feature_mapping',mapping)]:
    check('再読込 '+name,[len(pd.read_csv(O/(name+'.csv'),usecols=[0]))==len(df0)])
check('input hashes',[all(digest(p)==x for p,x in hashes.items())]);save(pd.DataFrame(validation),'history_validation_2026.csv')
samples=[]
def sample(name,mask):
    ix=a.index[mask]
    if len(ix):samples.append((name,ix[0]))
for title,col in [('三者凡退後','prev_offensive_inning_3up3down'),('得点直後の守備','prev_defensive_inning_runs_allowed'),('得点圏残塁','prev_defensive_inning_risp_lob'),('満塁無失点','escaped_bases_loaded_jam'),('連続出塁','team_consecutive_reached'),('連続三振','pitcher_consecutive_strikeouts'),('連続四球','team_consecutive_walks'),('本塁打直後','home_run_in_last_1pa'),('途中交代','pitcher_change_mid_inning'),('代打','pinch_hitter_official_pre_first'),('多奪三振','prev_defensive_inning_strikeouts')]:sample(title,h[col].ge(2 if title.startswith('連続') or title=='多奪三振' else 1))
for title,mask in [('3人で出塁あり',h.prev_offensive_inning_pa_count.eq(3)&h.prev_offensive_inning_reached.gt(0)),('少球数守備',h.prev_defensive_inning_pitches.le(7)),('進塁打',h.last_runner_advance_method.eq('productive_out')),('犠打',h.last_pa_event.eq('sac_bunt')),('安打出塁',h.last_reach_event.eq('single')),('失策出塁',h.last_reach_event.eq('field_error')),('同点',h.last_scoring_event_type.eq('tie')),('逆転',h.last_scoring_event_type.eq('reverse')),('3点差から1点差',h.max_deficit_before.eq(3)&a.score_diff.eq(-1)),('盗塁死',h.pa_since_last_caught_stealing.eq(0)),('暴投',h.last_runner_advance_method.eq('wild_pitch')),('連打後の交代',h.pitcher_change_flag.eq(1)&h.team_consecutive_hits.ge(2)),('通常対象外打席を含む',orig.prev_3pa_contains_ineligible.eq('1')),('未完了',~done),('補完得点',a.game_pk.eq(822687)&a.at_bat_number.eq(62)),('6回終了後',a.half_inning_index.eq(13))]:sample(title,mask)
op=a.game_pk.eq(823244);samples += [('開幕戦',i) for i in a.index[op&(a.half_inning_index.eq(3)|a.at_bat_number.isin([42,73]))]]
display=K+[f'prior_pa_{i}' for i in range(1,6)]+[f'{c}_last_{w}pa' for w in [1,3,5] for c in ['reached','runs','actual_pitches']]+['prev_offensive_inning_runs','prev_defensive_inning_runs_allowed']
rows=[]
for name,i in samples:
    key=tuple(a.loc[i,K]);record=test.loc[i,display].to_dict();record.update(case=name,raw_observed_pitches=int((r.row==i).sum()),S_start_state=a.base_out_state.iat[i],source_PA_event=E.iat[i],raw_PBP_events='|'.join(moves.loc[(moves.game_pk==key[0])&(moves.at_bat_number==key[1]),'advance_event_type'].unique()),previous_PA_event=h.last_pa_event.iat[i]);rows.append(record)
save(pd.DataFrame(rows),'history_sample_validation_2026.csv')
def table(frame):return '\n'.join(['| '+' | '.join(frame.columns)+' |','|'+'---|'*len(frame.columns)]+['| '+' | '.join(str(v).replace('|',' / ') for v in row)+' |' for row in frame.itertuples(index=False,name=None)])
coverage=pd.DataFrame([[w,h[f'prior_pa_{w}'].notna().sum(),h[f'half_hits_last_{w}pa'].notna().sum(),h[f'hits_last_{w}pa'].notna().sum(),h[f'chase_pct_last_{w}pa'].notna().sum()] for w in (1,3,5)],columns=['窓','完了打席の参照あり','同半回参照あり','安打数確定','Chase率算出可'])
opener=test.loc[op&a.half_inning_index.eq(3),display]
report='''# 作業D-1　過去履歴H
基準は各打席最初の投球・自動判定の直前。全184,288観測、183,849完了、通常対象183,781、対象外完了68、未完了439を保持。対象は2,429試合、4,858試合チーム、43,203半回。基幹履歴は作成済み。判定B。作業D-2は検証済みのPA・半回・得点起点から進められます。
'''
report+=f'\n履歴列 {len(history)}、補助時系列7表。入力日程以外の追加ダウンロードなし。公式記録 {len(checked)}試合。\n\n'+table(coverage)
report+='\n\n起点は全観測PA。完了PAに直接付く得点にはraw投球post−preを用い、観測間得点はinterval_runsに含めます。current PA初回観測前の確定得点は反映。現在PAの最終結果・総球数をHへ入れません。前回攻撃は半回番号−2、前回守備は−1（現在攻撃側視点）。交代直前のチーム履歴と同一投手履歴を区別。走者状態の観測間隔は原因の確定を意味しません。\n\n'+table(mapping[['hypothesis_id','analysis_unit','readiness_status','available_count','unavailable_count','missing_history_features']])
report+='\n\n開幕戦2回表（prior_paは近い順、空欄は不足）\n\n'+table(opener.fillna(''))
report+='\n\n6回終了WEは未確定。7回初観測時に無死無走者・得点継続を確認できた場合のみ代理WEを併記。観測間の無得点の交代等の影響を完全に排除できません。個別イベントと同じ走者の移動はevent_idで位置を保存し、人数とプレー回数を区別します。LOBは公式動作を初観測から再生できた終了のみ。未確認試合・対象PAと必要情報は補完表に掲載。\n\n半回集計は終了後にのみ利用。半回起点のYは1半回1例、6回終了は試合単位で分割し両チームを独立試合にしません。参照不足や未観測をゼロにせず、打席結果Y・行動Y・得点Yごとに分母を決めてください。'
(O/'history_build_audit_report.md').write_text(report)
(O/'data_dictionary.md').write_text('# 過去履歴の定義\n\n全PA表とH表はgame_pk＋at_bat_number、半回表はgame_pk＋half_inning_indexで結合。全完了打席で履歴窓を形成。1/3/5打席は現在を含まず、直前1件ならイベント後の経過0。H専用表の列は下表。\n\n打撃結果はStatcast eventsの名称を保ち、walkは非敬遠、intent_walkは別。reachedは安打＋非敬遠四球＋死球、actual_reachは実出塁の観測分類（公式走者情報がある場合優先）。outsは打者非出塁の代理でアウト増分ではない。三振と出塁は両立し得る。公式未照合の複合プレーでは個別帰属に限界あり。three_up_three_downは3完了、出塁0、3アウト終了、未完了0、無得点、自動配置走者なし。LOBは終球直前走者ではなく公式走者移動から再構成。\n\n実投球はautomatic_ball/strike以外。空振り・ファウル・インプレーがスイング。見逃しは実投球−スイング。ゾーン1〜9が内、11〜14が外、ほかは不明。球速平均は測定球数分母。投手個人のpriorは同試合・同投手のみ。半回守備窓は対戦した攻撃チーム窓と同一。\n\nPA間投手交代は守備側の前回観測との差で検知、厳密な交代時刻・理由は公式記録のみ。バントは明記された企図のみ。累積得点経路はホーム・ビジター得点の実変化に基づく。終了WEや将来結果は使用しない。\n\n'+table(catalog[['column_name','definition','missing']]))
print(coverage.to_string(index=False));print('previous innings',h.prev_offensive_inning_pa_count.count(),h.prev_defensive_inning_pa_count.count());print(mapping.readiness_status.value_counts().to_dict(),len(history));print(opener.to_string(index=False))
