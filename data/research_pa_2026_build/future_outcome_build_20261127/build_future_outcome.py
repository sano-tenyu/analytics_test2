"""Build future outcomes from the local Statcast season and verified A–D1 tables."""
from pathlib import Path
import hashlib,json,itertools
from collections import defaultdict
import numpy as np
import pandas as pd
O=Path(__file__).resolve().parent
D=Path(__file__).resolve().parents[2]
B=D/'research_pa_2026_build';A=B/'quality_checked_20261127';S=B/'state_build_20261127';T=B/'sequence_build_20261127';H=B/'history_build_20261127'
K=['game_pk','at_bat_number'];HK=['game_pk','half_inning_index']
valid=[]; hashes={}
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p,**kw):
    if p not in hashes:hashes[p]=digest(p)
    return pd.read_csv(p,**kw)
def save(f,n):
    p=O/(n+'.tmp');f.to_csv(p,index=False);p.replace(O/(n+'.csv'))
def check(label,comparison):
    b=np.asarray(comparison,dtype=bool);valid.append(dict(check=label,checked=b.size,errors=int((~b).sum())))
    assert b.all(),label
for folder,name in [(S,'state_build_audit_report'),(T,'pa_sequence_audit_report'),(H,'history_build_audit_report')]:assert (folder/(name+'.md')).read_text()
orig=read(H/'research_pa_2026_history.csv',dtype=str,keep_default_na=False)
a=read(S/'current_state_S_2026.csv',dtype={'runner_state':str},low_memory=False)
for c in ['events','des_terminal','pitcher_end','batter_end','home_score_after','away_score_after','quality_outs_after']:
    a[c]=orig[c] if c in ['events','des_terminal'] else pd.to_numeric(orig[c])
done=a.is_completed.eq(1);elig=a.analysis_eligible.eq(1);n=len(a);indices=pd.MultiIndex.from_frame(a[K]);idx=dict(zip(indices,a.index))
hm=read(H/'hypothesis_feature_mapping.csv');hc=read(H/'history_feature_list.csv')
spec=set(' '.join(hm.created_history_features).split())&set(hc.column_name)
hist=read(H/'past_history_H_2026.csv',usecols=K+sorted(spec|{'prior_pa_1','prior_pa_2','prior_pa_3','prior_pa_4','prior_pa_5','reached_last_3pa','reached_last_5pa','runs_last_3pa','runs_last_5pa','actual_pitches_last_5pa','team_consecutive_strikeouts','team_consecutive_outs','team_consecutive_walks','last_pa_event','prev_offensive_inning_3up3down','prev_defensive_inning_runs_allowed','last_runner_advance_method','runs_in_half_inning_before','pitcher_consecutive_hits','pitcher_consecutive_walks','first_response_runs','response_half','max_runs_in_single_half_inning_before','scoring_half_innings_before'}),low_memory=False)
cp=read(T/'completed_pa_sequence_2026.csv',usecols=K+['team_pa_index'])
half=read(H/'half_inning_summary_2026.csv');hs=read(H/'half_inning_start_history_2026.csv')
sc=read(H/'score_path_history_2026.csv');six=read(H/'game_end_6th_history_2026.csv');anchors=read(H/'history_event_anchors_2026.csv')
mv=read(H/'event_transition_history_2026.csv',low_memory=False);iv=read(H/'intervention_history_2026.csv')
sup=read(A/'supplemental_scoring_events_2026.csv');gap=read(A/'pa_gap_review_2026.csv')
check('baseline',[a.game_pk.nunique()==2429,n==184288,done.sum()==183849,elig.sum()==183781,(done&~elig).sum()==68,(~done).sum()==439,a.groupby(['game_pk','batting_team']).ngroups==4858,len(half)==43203,len(sup)==41,len(gap)==38,not a.duplicated(K).any(),len(hc)==563,len(hm)==36,(hm.readiness_status=='ready').sum()==18,(hm.readiness_status=='partial').sum()==18,hist[K].equals(a[K]),cp[K].equals(a.loc[done,K].reset_index(drop=True)),orig[K].astype(int).equals(a[K])])
rawcols=K+'pitch_number events description pitch_type zone release_speed release_spin_rate plate_x plate_z type balls strikes pitcher batter post_home_score post_away_score home_score away_score outs_when_up on_1b on_2b on_3b launch_speed launch_angle launch_speed_angle estimated_ba_using_speedangle estimated_woba_using_speedangle'.split()
r=read(D/'statcast_2026_regular_season_raw.csv',usecols=rawcols).sort_values(K+['pitch_number']).reset_index(drop=True)
r['row']=indices.get_indexer(pd.MultiIndex.from_frame(r[K]));rg=r.groupby('row');first=rg.head(1).set_index('row').loc[a.index];last=rg.tail(1).set_index('row').loc[a.index]
check('raw keys/end scores/event',last.post_home_score.eq(a.home_score_after)&last.post_away_score.eq(a.away_score_after)&last.events.fillna('').eq(a.events))
actual=~r.description.isin(['automatic_ball','automatic_strike']);whiff=r.description.isin(['swinging_strike','swinging_strike_blocked','missed_bunt','swinging_pitchout']);foul=r.description.str.contains('foul');swing=actual&(whiff|foul|r.type.eq('X'));inside=r.zone.between(1,9)&actual;outside=r.zone.isin([11,12,13,14])&actual
pitch=pd.DataFrame(dict(actual_pitches=actual,swings=swing,whiffs=whiff,fouls=foul,takes=actual&~swing,in_zone=inside,out_zone=outside,chases=outside&swing,zone_unknown=actual&~(inside|outside),balls=actual&r.type.eq('B')))
for field in ['release_speed','release_spin_rate','plate_x','plate_z']:
    val=r[field].where(actual);pitch[field+'_sum']=val.fillna(0);pitch[field+'_count']=val.notna()
    if field.startswith('plate'):pitch[field+'_sq']=val.fillna(0)**2
for typ in sorted(r.loc[actual,'pitch_type'].dropna().unique()):
    m=actual&r.pitch_type.eq(typ);pitch['type_'+typ]=m;pitch['speed_'+typ+'_sum']=r.release_speed.where(m,0);pitch['speed_'+typ+'_n']=m&r.release_speed.notna()
def rates(p):
    result={}
    for name,nu,de in [('swing_pct','swings','actual_pitches'),('whiff_pct','whiffs','swings'),('chase_pct','chases','out_zone'),('zone_pct','in_zone','actual_pitches'),('ball_pct','balls','actual_pitches'),('avg_velocity','release_speed_sum','release_speed_count'),('avg_spin_rate','release_spin_rate_sum','release_spin_rate_count'),('plate_x_mean','plate_x_sum','plate_x_count'),('plate_z_mean','plate_z_sum','plate_z_count'),('first_pitch_swing_rate','first_swings','first_trials')]:
        result[name]=p[nu]/p[de].replace(0,np.nan)
        if name in ['chase_pct','zone_pct']:result[name]=result[name].where(p.zone_unknown.eq(0))
    for c in ['plate_x','plate_z']:
        num=p[c+'_count'];result[c+'_variability']=np.sqrt(((p[c+'_sq']-p[c+'_sum']**2/num.replace(0,np.nan))/(num-1).where(num>=2)).clip(lower=0))
    for c in p:
        if c.startswith('type_'):
            typ=c[5:];result[c+'_ratio']=p[c]/p.actual_pitches.replace(0,np.nan);result['mean_speed_'+typ]=p['speed_'+typ+'_sum']/p['speed_'+typ+'_n'].replace(0,np.nan)
    return pd.DataFrame(result)
fr=r[actual].drop_duplicates('row');pitch['first_trials']=pitch.index.isin(fr.index);pitch['first_swings']=pitch.first_trials&swing
P=pitch.groupby(r.row).sum().reindex(a.index)
beh=pd.concat([P,rates(P)],axis=1)
for c,v in [('first_pitch_swing',swing.loc[fr.index]),('first_pitch_strike',fr.type.isin(['S','X'])),('balls_first_real',fr.balls),('strikes_first_real',fr.strikes),('first_real_pitch_number',fr.pitch_number)]:
    beh[c]=pd.Series(v.to_numpy(dtype=int),index=fr.row).reindex(a.index)
# Parse cached official events; map only when all physical/automatic observations align by count and call family.
evlookup={};outnum={};official_reach={};batter_out={};official_last={};checked=set();eventstate={};inherited={};score_states={};scored_by_runner=defaultdict(list)
rawgroups=rg.indices
def family(desc):
    if desc.startswith('automatic'):return desc
    if desc in ('ball','blocked_ball','pitchout'):return 'ball'
    if desc=='hit_by_pitch':return 'hbp'
    if 'foul' in desc:return 'foul'
    if desc=='hit_into_play':return 'inplay'
    return 'strike'
rawfamily=np.array([family(x) for x in r.description])
for file in itertools.chain((A/'pbp_cache').glob('*.json'),(B/'pbp_cache').glob('*.json')):
    game=int(file.stem)
    if game in checked:continue
    checked.add(game);j=json.loads(file.read_bytes());plays=j.get('allPlays',j.get('liveData',{}).get('plays',{}).get('allPlays',[]))
    official_last[game]=[plays[-1]['result'][x] for x in ['homeScore','awayScore']]
    for play in plays:
        ab=play['atBatIndex']+1;key=(game,ab);row=idx.get(key);o=play['playEvents'];obs=[];families=[]
        for x in o:
            det=x['details'];code=det.get('call',{}).get('code')
            if x.get('type')=='pitch' or code in ['AB','AC']:
                obs.append(x['index']);families.append('automatic_ball' if code=='AB' else 'automatic_strike' if code=='AC' else 'hbp' if code=='H' else 'inplay' if det.get('isInPlay') else 'foul' if code in ['F','L','T','O','R'] else 'ball' if det.get('isBall') else 'strike')
        ids=rawgroups.get(row,[])
        aligned=len(ids)==len(obs) and np.array_equal(rawfamily[ids] if len(ids) else [],families)
        batter=play['matchup']['batter']['id'];runners=play['runners']
        bm=[z for z in runners if z['details']['runner']['id']==batter]
        if bm:
            official_reach[key]=int(any(not z['movement'].get('isOut') and z['movement'].get('end') in ['1B','2B','3B','score'] for z in bm))
            batter_out[key]=int(any(z['movement'].get('isOut') for z in bm))
        for x in o:
            i=x['index'];remaining=int(np.searchsorted(obs,i,side='right'))
            det=x['details'];evlookup[(game,ab,i)]=(remaining if aligned else None,det.get('homeScore'),det.get('awayScore'),x.get('count',{}).get('outs'),i==o[-1]['index'],aligned)
        if row is not None and aligned and obs:
            bases={int(first.at[row,c]):b for b,c in zip(['1B','2B','3B'],['on_1b','on_2b','on_3b']) if pd.notna(first.at[row,c])}
            outs=int(first.at[row,'outs_when_up']);home=int(first.at[row,'home_score']);away=int(first.at[row,'away_score'])
            reliable=True
            for x in o:
                ix=x['index']
                if ix<obs[0]:continue
                before_bases=bases.copy()
                for z in runners:
                    if z['details'].get('playIndex')!=ix:continue
                    m=z['movement'];rid=z['details']['runner']['id']
                    if m.get('start') and bases.get(rid)!=m['start']:reliable=False
                    bases.pop(rid,None)
                    if not m.get('isOut') and m.get('end') in ['1B','2B','3B']:bases[rid]=m['end']
                    if m.get('isOut') and m.get('outNumber'):outs=max(outs,m['outNumber'])
                    if z['details'].get('isScoringEvent'):
                        home+=int(not play['about']['isTopInning']);away+=int(play['about']['isTopInning'])
                det=x['details'];pos=str(x.get('position',{}).get('code',''))
                if pos=='12' and x.get('replacedPlayer',{}).get('id') in bases:
                    base=bases.pop(x['replacedPlayer']['id']);bases[x['player']['id']]=base
                if det.get('homeScore',home)!=home or det.get('awayScore',away)!=away:reliable=False
                if len(set(bases.values()))!=len(bases) or len(bases)>3:reliable=False
                if reliable:eventstate[game,ab,ix]=(home,away,outs,''.join(str(int(b in bases.values())) for b in ['1B','2B','3B']))
                if det.get('eventType')=='pitching_substitution' and reliable:inherited[game,ab,ix]=list(before_bases)
        if row is not None and aligned:
            for runner in runners:
                details=runner['details'];order_id=details.get('playIndex')
                if details.get('isScoringEvent') and order_id is not None:
                    scored_by_runner[(game,play['about']['inning']*2-int(play['about']['isTopInning']))].append((ab,order_id,details['runner']['id']))
                    if (game,ab,order_id) in eventstate:
                        st0=eventstate[(game,ab,order_id)]
                        score_states.setdefault((game,ab,st0[0],st0[1]),[]).append(st0)
        if row is not None:outnum[key]=play['count']['outs']-a.outs_before.iat[row]
E=a.events
F=pd.DataFrame(dict(event=E,hit=E.isin(['single','double','triple','home_run']),single=E.eq('single'),double=E.eq('double'),triple=E.eq('triple'),home_run=E.eq('home_run'),xbh=E.isin(['double','triple','home_run']),walk=E.eq('walk'),intentional_walk=E.eq('intent_walk'),hbp=E.eq('hit_by_pitch'),strikeout=E.str.startswith('strikeout'),double_play=E.str.contains('double_play'),sacrifice_bunt=E.eq('sac_bunt'),sacrifice_fly=E.str.startswith('sac_fly'),error_reach=E.eq('field_error')))
F['reached']=F.hit|F.walk|F.hbp;F['obp_walk']=F.walk|F.intentional_walk;F['at_bat']=~(F.obp_walk|F.hbp|F.sacrifice_bunt|F.sacrifice_fly|E.eq('catcher_interf'))

for c in F.columns[1:]:F[c]=F[c].astype(float)
uncertain=E.str.contains('strikeout|choice|force_out|double_play|triple_play')
F['actual_reach']=(F.reached.eq(1)|F.intentional_walk.eq(1)|F.error_reach.eq(1)|E.eq('catcher_interf')).astype(float).mask(uncertain)
F['out']=1-F.actual_reach
for k,v in official_reach.items():
    if k in idx:F.at[idx[k],'actual_reach']=v;F.at[idx[k],'out']=batter_out[k]
F['non_reached']=1-F.actual_reach
for c,src in [('exit_velocity','launch_speed'),('launch_angle','launch_angle'),('xba','estimated_ba_using_speedangle'),('xwoba','estimated_woba_using_speedangle')]:F[c]=last[src]
F['hard_hit_flag']=last.launch_speed.ge(95).astype(float).where(last.launch_speed.notna());F['barrel_flag']=last.launch_speed_angle.eq(6).astype(float).where(last.launch_speed_angle.notna())
F=F.where(done,axis=0)
F['outs_added']=pd.Series([outnum.get(k,np.nan) for k in indices])
attached=sc[sc.before_observation.eq(0)].groupby(K).runs_scored.sum().reindex(indices,fill_value=0).to_numpy()
F['runs_attached']=attached;F['actual_pitches']=P.actual_pitches
# Determine inclusive forward references on every observation, never advancing across games/teams.
targets=np.full((n,5),-1,int);teamgroups=a.groupby(['game_pk','batting_team']).indices
for ids in teamgroups.values():
    comp=ids[done.to_numpy()[ids]];pos=np.searchsorted(comp,ids)
    for j in range(5):
        good=pos+j<len(comp);targets[ids[good],j]=comp[(pos+j)[good]]
def take(s,index):
    return pd.Series(s.to_numpy()[index.clip(min=0)],index=range(len(index))).where(index>=0)
res={};Y=lambda name,val:res.update({name:val})
Y('Y_current_pa_completed',done.astype(int))
for c in F:Y('Y_current_pa_'+c,F[c])
for j in range(5):
    for c in ['reached','hit','xbh','home_run','walk','strikeout','out','actual_pitches','runs_attached']:Y(f'Y_h{j+1}_{c}',take(F[c],targets[:,j]))
    Y(f'target_h{j+1}_at_bat_number',take(a.at_bat_number,targets[:,j]))
at_home=a.is_home_batting.eq(1);bat_after=a.home_score_after.where(at_home,a.away_score_after)
halfkey=pd.MultiIndex.from_frame(a[HK]);halfidx=half.set_index(HK);final=a.groupby('game_pk').tail(1).set_index('game_pk')
game=final[['game_date','home_team','away_team','home_score_after','away_score_after']].rename(columns={'home_score_after':'final_home_score','away_score_after':'final_away_score'}).copy()
game['winner']=np.where(game.final_home_score>game.final_away_score,game.home_team,game.away_team);check('no final ties',game.final_home_score.ne(game.final_away_score))
game['walkoff']=((final.inning_topbot=='Bot')&(final.home_score_before<=final.away_score_before)&(final.home_score_after>final.away_score_after)).astype(int)
game['source']='last_observed_post_and_scoring_ledger';game['official_pbp_verified']=game.index.isin(checked).astype(int)
for col,j in [('final_home_score',0),('final_away_score',1)]:check('cached final '+col,[game.at[g,col]==v[j] for g,v in official_last.items()])
game['losing_team']=game.away_team.where(game.winner.eq(game.home_team),game.home_team);game['game_result_confirmed']=1
game['winning_team']=game.winner
save(game.reset_index(),'game_outcome_2026')
walkoff=a.game_pk.map(game.walkoff).eq(1);halfend=a.groupby(HK).bat_score_before.transform('last') # replace by actual last post
halfend=bat_after.groupby([a.game_pk,a.half_inning_index]).transform('last')
Y('Y_current_half_inning_remaining_runs',halfend-a.bat_score_before);Y('Y_current_half_inning_score_flag',(halfend>a.bat_score_before).astype(int))
for c,ser in [('pa',done),('hits',F.hit),('reached',F.reached),('strikeouts',F.strikeout)]:
    series=ser.fillna(0);g=series.groupby([a.game_pk,a.half_inning_index]);Y('Y_current_half_inning_remaining_'+c,g.transform('sum')-g.cumsum()+series)
halfout=half.copy();translation={'runs_scored':'runs','completed_pa_count':'pa_count','hits':'hits','reached_count':'actual_reached','strikeouts':'strikeouts','walks':'walks','actual_pitch_count':'actual_pitches','three_up_three_down_flag':'3up3down','runners_left_on_base':'lob','risp_left_on_base':'risp_lob'}
for col,end in translation.items():halfout['Y_half_inning_'+end]=half[col]
groups=[a.game_pk,a.half_inning_index];halfout['Y_half_inning_reached']=F.reached.groupby(groups).sum().reindex(halfidx.index).values
halfout['Y_half_inning_leadoff_reached']=F.reached[done].groupby([s[done] for s in groups]).first().reindex(halfidx.index).values
halfout['Y_half_inning_score_flag']=half.runs_scored.gt(0).astype(int)
save(halfout,'half_inning_outcome_2026');hi=halfout.set_index(HK)
for off,label in [(2,'offensive'),(1,'defensive')]:
    temp=hi.reindex(pd.MultiIndex.from_arrays([a.game_pk,a.half_inning_index+off])).set_axis(a.index)
    for c in ['runs','hits','reached','strikeouts','actual_pitches','3up3down','score_flag','leadoff_reached']:
        suffix={'runs':'runs_allowed','hits':'hits_allowed','reached':'reached_allowed','score_flag':'score_allowed_flag'}.get(c,c) if off==1 else c
        Y('Y_next_'+label+'_inning_'+suffix,temp['Y_half_inning_'+c])
homefin=a.game_pk.map(game.final_home_score);awayfin=a.game_pk.map(game.final_away_score);batfin=homefin.where(at_home,awayfin);fldfin=awayfin.where(at_home,homefin);won=batfin.gt(fldfin)
for name,val in dict(final_home_score=homefin,final_away_score=awayfin,final_score_diff=batfin-fldfin,win=won.astype(int),remaining_game_runs=batfin-a.bat_score_before,remaining_game_runs_allowed=fldfin-a.fld_score_before,comeback_win=won.astype(float).where(a.score_diff<0),leading_at_reference_and_won=won.astype(float).where(a.score_diff>0)).items():Y('Y_'+name,val)
Y('Y_game_win',won.astype(int));Y('Y_game_loss',(~won).astype(int))
# Strictly after the reference: ledger event_order=2*raw ordinal is pre-observation and already known at t.
cut=rg.indices
first_ord=np.array([cut[i][0]*2 for i in a.index]);scoregames={g:f for g,f in sc.groupby('game_pk')}
def transitions(game_id,team0,ref,margin):
    f=scoregames[game_id];post=(f.home_score_after-f.away_score_after).to_numpy();pre=(f.home_score_before-f.away_score_before).to_numpy()
    if team0!=game.at[game_id,'home_team']:post=-post;pre=-pre
    events=f.event_order.to_numpy()
    def future_any(mask):return np.searchsorted(events[mask],ref,side='right')<mask.sum()
    return future_any((pre<=0)&(post>0)),future_any((pre<0)&(post==0)),np.where(margin>0,~future_any(post<=0),np.nan)
for c in ['took_lead_after_reference','tied_game_after_reference','lead_never_lost']:res['Y_'+c]=np.full(n,np.nan)
for (g,t),ids in teamgroups.items():
    vals=transitions(g,t,first_ord[ids],a.score_diff.values[ids])
    for c,v in zip(['took_lead_after_reference','tied_game_after_reference','lead_never_lost'],vals):res['Y_'+c][ids]=v
sixout=six.copy();sixout['Y_win_from_end_of_6th']=six.team.eq(six.game_pk.map(game.winner)).astype(int)
sbat=six.game_pk.map(game.final_home_score).where(six.is_home_team.eq(1),six.game_pk.map(game.final_away_score));sfld=six.game_pk.map(game.final_away_score).where(six.is_home_team.eq(1),six.game_pk.map(game.final_home_score))
sixout['Y_runs_after_6th']=sbat-six.score_at_end_of_6th;sixout['Y_runs_allowed_after_6th']=sfld-six.opponent_score_at_end_of_6th;sixout['Y_final_score_diff']=sbat-sfld
sixout['Y_comeback_win_from_end_of_6th']=sixout.Y_win_from_end_of_6th.where(six.score_diff_at_end_of_6th.lt(0))
lead=sc[(sc.half_inning_index>12)&sc.transition.isin(['go_ahead','reverse'])].groupby(['game_pk','scoring_team']).size()
sixout['Y_took_lead_after_6th']=pd.MultiIndex.from_frame(six[['game_pk','team']]).isin(lead.index).astype(int)
save(sixout,'game_end_6th_outcome_2026')
# Per-window totals require all w results; missing outcomes are not counted as failures.
beh[['exit_velocity','launch_angle','hard_hit_flag']]=F[['exit_velocity','launch_angle','hard_hit_flag']]
behout=[a[K+['batting_team','fielding_team','pitcher_start','pitcher_end','multi_pitcher_pa','multi_batter_pa']],beh.add_prefix('Y_')]
for w in [1,3,5]:
    ix=targets[:,w-1];full=ix>=0;Y(f'Y_next_{w}pa_completed_count',pd.Series(w,index=a.index).where(full));same=full&(take(a.half_inning_index,ix)==a.half_inning_index)
    prefix=f'Y_next_{w}pa_'
    for col,plural in [('hit','hits'),('xbh','xbh'),('home_run','home_runs'),('walk','walks'),('intentional_walk','intentional_walks'),('hbp','hbp'),('reached','reached'),('strikeout','strikeouts'),('out','outs'),('actual_pitches','actual_pitches'),('runs_attached','runs_attached')]:
        val=sum(take(F[col],targets[:,j]) for j in range(w));Y(prefix+plural,val);Y(f'Y_half_next_{w}pa_'+plural,val.where(same))
    interval=take(bat_after,ix)-a.bat_score_before
    Y(prefix+'runs_interval',interval);Y(prefix+'score_flag',interval.gt(0).astype(float).where(full))
    Y(prefix+'any_reach_flag',res[prefix+'reached'].gt(0).astype(float).where(full));Y(f'Y_half_next_{w}pa_runs_interval',interval.where(same))
    for c,suf in [('hits','hits_allowed'),('reached','reached_allowed'),('strikeouts','strikeouts_recorded'),('walks','walks_allowed'),('runs_interval','runs_allowed')]:Y(prefix+suf,res[prefix+c])
    inel=sum(take((~elig).astype(int),targets[:,j]) for j in range(w));Y(prefix+'contains_ineligible',inel.gt(0).astype(float).where(full))
    Y(f'Y_half_next_{w}pa_score_flag',interval.gt(0).astype(float).where(same));Y(f'Y_half_next_{w}pa_any_reach_flag',res[prefix+'reached'].gt(0).astype(float).where(same))
    Y(f'future_window_complete_{w}pa',full.astype(int));Y(f'future_half_window_complete_{w}pa',same.astype(int))
    obs=(targets[:,:w]>=0).sum(axis=1)
    Y(f'future_window_observed_{w}pa_count',obs);Y(f'future_window_end_reason_{w}pa',np.where(full,'full_window',np.where(walkoff,'walkoff','game_ended')))
    Y(f'future_half_window_end_reason_{w}pa',np.where(same,'full_window',np.where(a.half_inning_index.eq(a.groupby('game_pk').half_inning_index.transform('max')),np.where(walkoff,'walkoff','game_ended'),'half_inning_ended')))
    Y(f'future_half_window_observed_{w}pa_count',sum((take(a.half_inning_index,targets[:,j])==a.half_inning_index).astype(int) for j in range(w)))
    summed=sum(P.iloc[targets[:,j].clip(min=0)].set_axis(a.index) for j in range(w)).where(pd.Series(full),axis=0)
    behout+=[summed.add_prefix(prefix),rates(summed).add_prefix(prefix)]
behavior=pd.concat(behout,axis=1);save(behavior,'pitch_behavior_outcome_2026')
outcome=pd.concat([a[K],pd.DataFrame(res)],axis=1);save(outcome,'future_outcome_Y_2026')
major=['Y_h1_reached','Y_next_3pa_score_flag','Y_next_5pa_runs_interval','Y_current_half_inning_score_flag','Y_next_offensive_inning_score_flag','Y_win']
save(pd.concat([orig,outcome[major]],axis=1),'research_pa_2026_shy')
long=[]
for j in range(5):
    ix=targets[:,j];frame=a[K+['batting_team','fielding_team']].copy();frame['horizon']=j+1
    for c in ['game_pk','at_bat_number','team_pa_index','half_inning_index','pitcher_start','batter_start','multi_pitcher_pa']:frame['target_'+c]=take(a[c],ix)
    frame['same_half_inning_as_anchor']=frame.target_half_inning_index.eq(a.half_inning_index).astype(float).where(ix>=0)
    frame['pitcher_changed_since_anchor']=frame.target_pitcher_start.ne(a.pitcher_start).astype(float).where(ix>=0)
    for c in ['event','reached','hit','xbh','home_run','walk','strikeout','out','runs_attached','actual_pitches','error_reach']:frame['Y_'+c]=take(F[c],ix)
    for c in ['swing_pct','chase_pct','zone_pct','avg_velocity']:frame['Y_'+c]=take(beh[c],ix)
    long.append(frame)
horizon=pd.concat(long).sort_values(K+['horizon']);save(horizon,'future_pa_horizon_2026')
# Event table also serves as a normalized join to the five-target long table.
scoreby=sc.set_index('event_id');scoremeta={x.event_id:x for x in sc.itertuples()};ivmeta={x.event_id:x for x in iv.itertuples()}
# A missing PA number denotes a baserunning third out. Anchor it to the correct team without fabricating a PA.
gameclubs=game[['home_team','away_team']].to_dict('index')
batend_map=bat_after.groupby(groups).last().to_dict()
fina=game.final_home_score.to_dict();finb=game.final_away_score.to_dict()
rows=anchors.copy()
mp=mv[mv.advance_event_confirmed.eq(1)].drop_duplicates('event_id').set_index('event_id')
rows['advance_method']=rows.event_id.map(mp.last_runner_advance_method)
arrays={};newids=np.full(len(rows),-1,int);incids=newids.copy()
for key,gp in rows.groupby(['game_pk',rows.half_inning_index.mod(2)]):
    game0,top=key;club=gameclubs[game0]['away_team' if top else 'home_team']
    ids=teamgroups[(game0,club)];comp=ids[done.to_numpy()[ids]];nums=a.at_bat_number.to_numpy()[comp]
    for side,dest in [('right',newids),('left',incids)]:
        p=np.searchsorted(nums,gp.at_bat_number,side=side);ix=p<len(nums);dest[gp.index[ix]]=comp[p[ix]]
origin=indices.get_indexer(pd.MultiIndex.from_frame(rows[K]));real=origin>=0
rr_first=first_ord//2;rr_len=rg.size().reindex(a.index).to_numpy()
rawhome=r.home_score.to_numpy();rawaway=r.away_score.to_numpy();posthome=r.post_home_score.to_numpy();postaway=r.post_away_score.to_numpy()
homepost=a.home_score_after.to_numpy();awaypost=a.away_score_after.to_numpy()
remain=[];sstart=[];st=[];chosen=[];known=[];included=[];after_pitches=[];ind_speed=[];ind_zone=[]
phys=actual.to_numpy();sw=swing.to_numpy();vel=r.release_speed.to_numpy();zin=inside.to_numpy();zout=outside.to_numpy();RIDs=r.pitcher.to_numpy()
set_gap=set(zip(gap.game_pk,gap.missing_at_bat_number))
for i,x in enumerate(rows.itertuples()):
    oi=origin[i];has=oi>=0;key=(x.game_pk,x.at_bat_number,x.event_order)
    pcount=rr_len[oi] if has else 0;offset=None;home=away=outs=baseval=None;terminal=None
    if x.anchor_kind=='pa' or x.anchor_kind=='bunt': # bunt follow-up starts after its containing PA
        terminal=True;offset=pcount
        if has:
            home,away=homepost[oi],awaypost[oi];outs=a.quality_outs_after.iat[oi];baseval=orig.quality_runner_state_after.iat[oi] or None
    elif x.anchor_kind=='score':
        rec=scoremeta[x.event_id];home,away=rec.home_score_after,rec.away_score_after
        offset=int(rec.pitch_number)-int(rec.before_observation);terminal=offset==pcount
        states=score_states.get((x.game_pk,x.at_bat_number,home,away),[])
        if len(set(states))==1:outs,baseval=states[0][2:]
    elif key in evlookup:
        offset,h0,a0,outs,end,aligned=evlookup[key];home,away=h0,a0;terminal=end
        if key in eventstate:home,away,outs,baseval=eventstate[key]

    elif x.anchor_kind=='change':
        rec=ivmeta[x.event_id];offset=int(rec.observed_pitch_number)-1;terminal=False
        if has:home,away=rawhome[rr_first[oi]+offset],rawaway[rr_first[oi]+offset];outs=rec.first_observed_outs;baseval=rec.observed_runner_state
    if not has and (x.game_pk,x.at_bat_number) in set_gap:terminal=True
    if has and offset is not None and x.anchor_kind in ['move','action'] and terminal is False and offset==pcount:
        # Last actual observation can precede official terminal runner actions; only a strictly later terminal pitch is safe.
        terminal=None
    can=terminal is not None
    pick=(newids[i] if terminal else incids[i]) if can else -1
    chosen.append(pick);known.append(int(can));included.append(int(pick>=0 and pick==oi))
    sstart.append((home,away,outs,baseval))
    section=slice(rr_first[oi]+offset,rr_first[oi]+pcount) if has and offset is not None else None
    if section is None:after_pitches.append((None,None,None,None));ind_speed.append(None);ind_zone.append(None)
    else:
        actual0=phys[section];v=vel[section][actual0];nz=int(zin[section].sum()+zout[section].sum())
        after_pitches.append((int(actual0.sum()),int(sw[section].sum()),offset+1 if offset<pcount else None,int(zin[section].sum())))
        ind_speed.append(float(np.nanmean(v)) if np.isfinite(v).any() else None);ind_zone.append(zin[section].sum()/nz if nz and nz==actual0.sum() else None)
rows[['event_home_score','event_away_score','event_outs','event_runner_state']]=pd.DataFrame(sstart,index=rows.index)
rows[['Y_rest_pa_actual_pitches','Y_rest_pa_swings','first_raw_pitch_after_event','Y_rest_pa_in_zone']]=pd.DataFrame(after_pitches,index=rows.index)
rows['Y_rest_pa_avg_velocity']=ind_speed;rows['Y_rest_pa_zone_pct']=ind_zone
chosen=np.array(chosen);rows['anchor_order_known']=known;rows['current_pa_in_future']=included
rows['first_new_pa_number']=take(a.at_bat_number,newids);rows['horizon_start_at_bat_number']=take(a.at_bat_number,chosen)
rows['Y_current_pa_terminal_event_after_anchor']=take(F.event,origin).where(np.array(included)==1)
rows['batting_team']=np.where(rows.half_inning_index.mod(2).eq(1),rows.game_pk.map(game.away_team),rows.game_pk.map(game.home_team))
rows['event_team_score']=rows.event_home_score.where(rows.half_inning_index.mod(2).eq(0),rows.event_away_score)
rows['event_opponent_score']=rows.event_away_score.where(rows.half_inning_index.mod(2).eq(0),rows.event_home_score)
rows['Y_win']=rows.batting_team.eq(rows.game_pk.map(game.winner)).astype(int)
endteam=rows.game_pk.map(game.final_home_score).where(rows.half_inning_index.mod(2).eq(0),rows.game_pk.map(game.final_away_score))
rows['Y_additional_game_runs']=endteam-rows.event_team_score
rows['Y_remaining_half_runs']=pd.Series(batend_map).reindex(pd.MultiIndex.from_frame(rows[HK])).set_axis(rows.index)-rows.event_team_score
for plus,label in [(1,'defensive'),(2,'offensive')]:
    rows['Y_next_'+label+'_inning_runs']=hi.runs_scored.reindex(pd.MultiIndex.from_arrays([rows.game_pk,rows.half_inning_index+plus])).to_numpy()
for j in range(5):
    ix=np.where(chosen>=0,targets[chosen.clip(min=0),j],-1)
    rows[f'target_h{j+1}_at_bat_number']=take(a.at_bat_number,ix)
    rows[f'Y_h{j+1}_reached']=take(F.reached,ix)
    if j in [2,4]:
        rows[f'Y_next_{j+1}pa_runs_interval']=take(bat_after,ix)-rows.event_team_score
        for col in ['hits','walks','strikeouts','reached']:rows[f'Y_next_{j+1}pa_'+col]=take(outcome[f'Y_next_{j+1}pa_'+col],chosen)
rows['Y_first_new_pa_reached']=take(F.reached,newids)
rows['Y_lead_never_lost']=np.nan
rows['Y_took_lead_after_event']=np.nan;rows['Y_tied_game_after_event']=np.nan
for (g,t),ids in rows[rows.anchor_kind.eq('score')].groupby(['game_pk','batting_team']).groups.items():
    f=rows.loc[ids];margin=f.event_team_score-f.event_opponent_score
    for c,v in zip(['Y_took_lead_after_event','Y_tied_game_after_event','Y_lead_never_lost'],transitions(g,t,f.event_order.to_numpy(),margin.to_numpy())):rows.loc[ids,c]=np.asarray(v,dtype=float)
rows['Y_additional_game_score_flag']=rows.Y_additional_game_runs.gt(0).astype(float).where(rows.Y_additional_game_runs.notna())
save(rows,'event_future_outcome_2026')
# Individual change endpoints: restrict velocity and zone to the incoming pitcher's observed stint.
dec=iv.merge(rows,on=['event_id']+K,how='left',suffixes=('','_anchor'),validate='one_to_one')
dec['intervention_kind']='recorded_intervention';dec['Y_own_pa_event']=take(F.event,indices.get_indexer(pd.MultiIndex.from_frame(dec[K])))
dec['inherited_runner_ids']= [json.dumps(inherited[k]) if k in inherited else None for k in zip(dec.game_pk,dec.at_bat_number,dec.event_order)]
dec['Y_after_change_h1_reached_allowed']=dec.Y_h1_reached.where(dec.event_type.eq('pitcher_change'))
for w in [3,5]:dec[f'Y_after_change_next_{w}pa_runs_allowed']=dec[f'Y_next_{w}pa_runs_interval'].where(dec.event_type.eq('pitcher_change'))
# Decision-time comparisons at observed PA boundaries include the continue group (even when later replaced).
decision_mask=hist.team_consecutive_hits.ge(2)|hist.team_consecutive_walks.ge(2)
cont=pd.concat([a[K+['pitcher_start','fielding_team','batting_team','half_inning_index','outs_before','runner_state','bat_score_before']],hist[['pitcher_change_flag','team_consecutive_hits','team_consecutive_walks','runs_in_half_inning_before']],outcome[['Y_h1_reached','Y_next_3pa_runs_interval','Y_next_5pa_runs_interval','Y_next_3pa_hits','Y_next_3pa_walks','Y_next_3pa_strikeouts','Y_current_half_inning_remaining_runs']]],axis=1)[decision_mask].copy()
cont['intervention_kind']='PA_decision';cont['event_type']=np.where(cont.pitcher_change_flag.eq(1),'change','continue');cont['event_id']='decision/'+cont.game_pk.astype(str)+'/'+cont.at_bat_number.astype(str)
cont['Y_replacement_within_next_3pa']=np.where(targets[cont.index,2]>=0,np.any((a.pitcher_start.values[targets[cont.index,:3].clip(min=0)]!=cont.pitcher_start.values[:,None])|(a.multi_pitcher_pa.values[targets[cont.index,:3].clip(min=0)]==1),axis=1),np.nan)
# Pitcher-specific outcomes over uninterrupted future stint, anchored only where the raw boundary is identified.
rawdef=r.assign(side=a.inning_topbot.values[r.row]);stints={}
for _,ids in rawdef.groupby(['game_pk','side']).indices.items():
    split=np.flatnonzero(np.diff(RIDs[ids])!=0)+1
    for block in np.split(ids,split):stints[int(block[0])]=block
stintmetric={}
for start,block in stints.items():
    m=phys[block];v=vel[block][m];z=zin[block].sum();validz=z+zout[block].sum()
    stintmetric[start]=(m.sum(),np.nanmean(v) if np.isfinite(v).any() else None,z/validz if validz and validz==m.sum() else None)
for i,x in dec[dec.event_type.eq('pitcher_change')&dec.observed_pitch_number.notna()].iterrows():
    start=rr_first[idx[(x.game_pk,x.at_bat_number)]]+int(x.observed_pitch_number)-1
    if start in stintmetric:
        for c,val in zip(['Y_new_pitcher_stint_actual_pitches','Y_new_pitcher_stint_avg_velocity','Y_new_pitcher_stint_zone_pct'],stintmetric[start]):dec.at[i,c]=val
dec['Y_inherited_runners_scored']=[sum(rid in inherited[k] and (ab,ix)>(x.at_bat_number,x.event_order) for ab,ix,rid in scored_by_runner.get((x.game_pk,x.half_inning_index),[])) if k in inherited else None for x in dec.itertuples() for k in [(x.game_pk,x.at_bat_number,x.event_order)]]
dec['runs_before_change']=dec.event_team_score-pd.Series([batend_map[(x.game_pk,x.half_inning_index)]-halfidx.at[(x.game_pk,x.half_inning_index),'runs_scored'] for x in dec.itertuples()])
inter=pd.concat([dec,cont],ignore_index=True);inter['Y_after_change_remaining_inning_runs_allowed']=inter.Y_remaining_half_runs.where(inter.event_type.eq('pitcher_change'))
inter['Y_after_change_next_3pa_hits_allowed']=inter.Y_next_3pa_hits.where(inter.event_type.eq('pitcher_change'))
inter['Y_after_change_next_3pa_walks_allowed']=inter.Y_next_3pa_walks.where(inter.event_type.eq('pitcher_change'))
save(inter,'intervention_future_outcome_2026')
# Build readiness on matched rows rather than copying counts from independent files.
pa=pd.concat([a,hist.drop(columns=K),outcome.drop(columns=K),beh.add_prefix('behavior_')],axis=1)
firsthalf=a.drop_duplicates(HK)
hunit=hs.merge(halfout,on=HK,validate='one_to_one',suffixes=('','_summary')).merge(a[K+['state_analysis_eligible','missing_required_state_flag','pitcher_start','score_diff']],on=K,validate='one_to_one')
eunit=rows.merge(a[K+['state_analysis_eligible','missing_required_state_flag','base_out_state']],on=K,how='left',validate='many_to_one')
eunit['event_S_known']=eunit[['event_home_score','event_away_score','event_outs','event_runner_state']].notna().all(axis=1)
# At terminal PA anchors, MLB supplies end outs/bases and end scores. No next-PA proxy.
terminal=eunit.anchor_kind.eq('pa');postbases=orig.quality_runner_state_after.replace('',np.nan)
oi=indices.get_indexer(pd.MultiIndex.from_frame(eunit[K]))
eunit.loc[terminal,'event_S_known']=(take(postbases,oi).notna()&take(a.quality_outs_after,oi).notna()&eunit.event_team_score.notna())[terminal]
configs=[
('half','prev_offensive_inning_3up3down','Y_half_inning_runs'),('half','prev_defensive_inning_3up3down','Y_half_inning_runs'),('half','prev_defensive_inning_strikeouts','Y_half_inning_runs Y_half_inning_reached'),('half','prev_defensive_inning_pitches','Y_half_inning_runs Y_half_inning_reached'),('half','prev_defensive_inning_runs_allowed','Y_half_inning_runs'),('score','event_type','Y_next_defensive_inning_runs Y_lead_never_lost'),('half','prev_defensive_inning_risp_lob','Y_half_inning_runs Y_half_inning_reached'),('half','escaped_risp_jam','Y_half_inning_runs'),('advance','advance_method','Y_remaining_half_runs Y_first_new_pa_reached'),('pa','actual_pitches_in_half_inning_before','Y_current_half_inning_remaining_runs Y_h1_reached'),('pa','last_reach_event','Y_h1_reached Y_current_half_inning_remaining_runs'),('six','we_at_end_of_6th','Y_win_from_end_of_6th'),('tie','event_type','Y_win Y_additional_game_runs'),('score','first_or_later_reverse','Y_win Y_additional_game_runs'),('pa','max_deficit_before comeback_amount','Y_took_lead_after_reference Y_win'),('endhalf','scoring_pattern','Y_win Y_additional_game_runs'),('tie','tie_method','Y_win Y_additional_game_runs'),('pa','first_response_runs','Y_win Y_remaining_game_runs'),('pa','we_change_last_3pa','Y_win Y_remaining_game_runs'),('pa','team_consecutive_reached','Y_h1_reached'),('pa','pitcher_consecutive_strikeouts','Y_h1_reached Y_h1_strikeout'),('pa','team_consecutive_hits team_consecutive_walks','Y_next_3pa_runs_allowed'),('pa','home_run_in_last_1pa','Y_h1_hit Y_h1_reached Y_h1_xbh'),('pa','pa_since_last_error','Y_h1_hit Y_h1_reached'),('pa','pa_since_last_caught_stealing','Y_h1_hit Y_h1_reached Y_current_half_inning_remaining_runs'),('pa','home_run_in_last_1pa','behavior_first_pitch_swing behavior_swing_pct'),('pa','team_consecutive_outs','behavior_chase_pct'),('pa','comeback_amount','behavior_first_pitch_swing behavior_swing_pct'),('pa','pa_since_last_error','behavior_zone_pct Y_current_pa_walk behavior_plate_x_mean'),('decision','team_consecutive_hits','Y_h1_reached Y_next_3pa_runs_interval'),('change','runs_before_change','Y_next_3pa_runs_interval'),('change','pitcher_change_mid_pa','Y_h1_reached Y_next_3pa_runs_interval'),('pa','team_consecutive_outs pinch_hitter_official_pre_first','Y_current_pa_reached Y_current_half_inning_remaining_runs'),('bunt','bunt_result','Y_first_new_pa_reached Y_next_3pa_runs_interval'),('decision','pitcher_change_flag','Y_h1_reached Y_next_3pa_runs_interval'),('advance','advance_method','Y_first_new_pa_reached Y_remaining_half_runs')]
scoreunit=eunit[eunit.anchor_kind.eq('score')].merge(sc[['event_id','scoring_method','first_game_run']],on='event_id',validate='one_to_one')
# For the tie hypothesis the two perspectives are paired within the same scoring play.
scoreunit['first_or_later_reverse']=np.select([scoreunit.first_game_run.eq(True),scoreunit.event_type.eq('reverse')],['first','later_reverse'],default='')
scoreunit=scoreunit.merge(hist[K+['team_consecutive_hits']],on=K,how='left',validate='many_to_one')
scoreunit['tie_method']=np.select([scoreunit.scoring_method.eq('home_run'),scoreunit.scoring_method.isin(['single','double','triple'])&scoreunit.team_consecutive_hits.ge(1)],['home_run','consecutive_hits'],default='')
tie=scoreunit[scoreunit.event_type.eq('tie')].copy()
opside=tie.copy();opside['Y_win']=1-tie.Y_win
opside['Y_additional_game_runs']=np.where(tie.half_inning_index.mod(2).eq(0),tie.game_pk.map(game.final_away_score),tie.game_pk.map(game.final_home_score))-tie.event_opponent_score
tie['perspective']='tying';opside['perspective']='tied_by_opponent';both=pd.concat([tie,opside],ignore_index=True)
endhalf=hunit.copy()
endhalf['Y_win']=endhalf.batting_team.eq(endhalf.game_pk.map(game.winner)).astype(int)
endhalf['Y_additional_game_runs']=[int((fina if x.inning_topbot=='Bot' else finb)[x.game_pk]-batend_map[(x.game_pk,x.half_inning_index)]) for x in endhalf.itertuples()]
endhalf=endhalf.merge(hist[K+['max_runs_in_single_half_inning_before','scoring_half_innings_before']],on=K,validate='one_to_one')
endhalf['scoring_pattern']=np.select([endhalf[['runs_scored','max_runs_in_single_half_inning_before']].max(axis=1).gt(1),(endhalf.scoring_half_innings_before+endhalf.runs_scored.gt(0)).gt(1)],['multi_run_half','multiple_single_run_halves'],default='')
endhalf['event_S_known']=endhalf.half_inning_completed.eq(1)
# Current half start score = terminal total minus total runs, including pre-first scores.
half_initial={k:batend_map[k]-v for k,v in halfidx.runs_scored.items()}
dec['runs_before_change']=dec.event_team_score-pd.Series([half_initial.get((x.game_pk,x.half_inning_index)) for x in dec.itertuples()])
for unit in [dec,cont]:
    ixs=indices.get_indexer(pd.MultiIndex.from_frame(unit[K]));unit['state_analysis_eligible']=take(a.state_analysis_eligible,ixs).to_numpy()
dec['event_S_known']=dec.event_team_score.notna()&dec.event_runner_state.notna()&dec.event_outs.notna()
sixout['event_S_known']=sixout.we_at_end_of_6th.notna();sixout['state_analysis_eligible']=np.nan
units=dict(pa=pa,half=hunit,endhalf=endhalf,score=scoreunit,tie=both,advance=eunit[eunit.anchor_kind.eq('move')],six=sixout,decision=cont,change=dec[dec.event_type.eq('pitcher_change')],bunt=dec[dec.event_type.eq('observed_bunt')])
maps=[]
for no,(unit,hfields,yfields) in enumerate(configs,1):
    old=hm.iloc[no-1];f=units[unit]
    if no==14:f=f[f.first_or_later_reverse.ne('')]
    if no==16:f=f[f.scoring_pattern.ne('')]
    if no==17:f=tie[tie.tie_method.ne('')]
    if no==18:f=f[f.response_half.notna()&f.half_inning_index.eq(f.response_half+2)].drop_duplicates(['game_pk','batting_team'])
    if no in [9,36]:f=f[f.advance_method.isin(['wild_pitch','hit'] if no==9 else ['productive_out','sacrifice_bunt'])].drop_duplicates(K+['event_order','advance_method'])
    if no==35:f=pa[pa.risp_flag.eq(1)].copy();f['Y_next_3pa_runs_interval']=outcome.Y_next_3pa_runs_interval.loc[f.index]
    if no==30:f=f[f.team_consecutive_hits>=2]
    if no==6:f=f[f.first_game_run.eq(True)|f.event_type.isin(['go_ahead','reverse'])]
    if no==10:f=f[f.risp_flag.eq(1)]
    if no==15:f=f[f.score_diff.eq(-1)]
    if no==11:f=f[f.last_reach_event.isin(['single','double','triple','home_run','field_error'])]
    hgood=f[hfields.split()].notna().all(axis=1);ygood=f[yfields.split()].notna().all(axis=1)
    if no==17:hgood &=f.scoring_method.ne('unknown')
    if no==31:hgood &= f.runs_before_change.ge(0)
    sgood=f.event_S_known if 'event_S_known' in f else f.missing_required_state_flag.eq(0) if 'missing_required_state_flag' in f else pd.Series(True,index=f.index)
    if unit=='half':sgood &= ~f[ K ].apply(tuple,axis=1).isin(set(map(tuple,sup.loc[sup.next_observed_pitch.eq(1),['game_pk','next_observed_pa']].to_numpy())))
    good=sgood&hgood&ygood
    eligflag=f.state_analysis_eligible
    # PA-level eligibility is not a confirmed event-time eligibility decision.
    if unit in ['score','tie','advance','change','bunt','six','endhalf']:eligflag=pd.Series(np.nan,index=f.index)
    status=old.readiness_status
    if no==12:status='needs_supplement'
    elif not good.any():status='needs_supplement'
    elif unit in ['score','tie','advance','change','bunt','endhalf'] or no in [15,18,30,35]:status='partial'
    reason=old.missing_history_features if pd.notna(old.missing_history_features) else ''
    if unit in ['score','tie','advance','change','bunt','endhalf']:reason+=' 起点そのもののS・適格性を確認できた範囲に限定'
    if no==15:reason+=' 1点差を維持した区間の長さは研究者定義待ち'
    if no==18:reason+=' 反撃終了後に同じチームの次回攻撃がある試合を対象'
    gcol='perspective' if no==13 else 'tie_method' if no==17 else 'first_or_later_reverse' if no==14 else 'event_type' if unit in ['score','tie'] else 'pitcher_change_flag' if no in [30,35] else hfields.split()[0]
    gv=f.loc[good,gcol];counts=gv.value_counts(dropna=False)
    if len(counts)>20:counts=pd.Series({'negative':(gv<0).sum(),'zero':(gv==0).sum(),'positive':(gv>0).sum()}) if pd.api.types.is_numeric_dtype(gv) else counts.head(20)
    maps.append(dict(hypothesis_id=no,hypothesis_description=old.hypothesis_description,analysis_unit=unit,reference_time=old.reference_time,required_S_features='PA開始S' if unit in ['pa','decision'] else '起点時点の試合状態',required_H_features=hfields,required_Y_features=yfields,created_Y_features=yfields,missing_Y_features='正確な介入・走塁直後の残り区間' if unit in ['advance','change','bunt'] else '',population=len(f),H_available_count=int(hgood.sum()),Y_available_count=int(ygood.sum()),H_and_Y_available_count=int((hgood&ygood).sum()),S_H_Y_available_count=int(good.sum()),main_analysis_eligible_count=int((good&eligflag.eq(1)).sum()),eligibility_pending_count=int((good&eligflag.isna()).sum()),additional_data_required=reason.strip(),readiness_status=status,comparison_field=gcol,comparison_counts=json.dumps({str(k):int(v) for k,v in counts.items()},ensure_ascii=False),notes='件数は起点別。PA行の野手登板不明を保持。イベント適格性は個別確認待ち。仮説13は同一イベントの対。'))
mapping=pd.DataFrame(maps);save(mapping,'hypothesis_SHY_mapping_2026')
req=read(H/'history_supplement_required.csv')
reqs=[]
for (need,ids,priority),f in req.groupby(['needed_information','hypothesis_ids','priority']):
    reqs.append(dict(needed_information=need,hypotheses=ids,priority=priority,games=f.game_pk.nunique(),affected_records=len(f),potential_upper_bound=len(f),available_now='仮説別の交差件数を対応表に記載',official_source='MLB play-by-play / scoring records' if 'WE' not in need else '時点確認済みWE',restriction='該当起点・状態が確認できた観測に限定'))
for need,f,ids in [('野手登板の当日登録',a[a.state_analysis_eligible.isna()],'全主分析'),('イベント直後アウト・走者・得点',eunit[~eunit.event_S_known],'6,9,13,14,17,24,25,29,31,32,34,35,36')]:
    reqs.append(dict(needed_information=need,hypotheses=ids,priority='high',games=f.game_pk.nunique(),affected_records=len(f),potential_upper_bound=len(f),available_now=len(a)-len(f) if need.startswith('野手') else int(eunit.event_S_known.sum()),official_source='game-specific roster / full play events',restriction='対象可否または直後Sは保留'))
save(pd.DataFrame(reqs),'outcome_supplement_required')
check("入力ハッシュ不変",[digest(p)==v for p,v in hashes.items()])
# Release construction frames before independently reading back all delivered files.
import os,sys
audit_command="from pathlib import Path; p=Path(sys.argv[1]); exec(compile(p.read_text().split('# ---- Saved-output '+ 'audit')[1].split('\\n',1)[1],str(p),'exec'),{'__file__':str(p)})"
os.execv(sys.executable,[sys.executable,'-c','import sys; '+audit_command,str(Path(__file__).resolve())])
# ---- Saved-output audit (independently runnable) ----
def audit_saved():
    import json
    from pathlib import Path
    import pandas as pd
    import numpy as np
    O=Path(__file__).resolve().parent
    D=Path(__file__).resolve().parents[2]
    B=D/'research_pa_2026_build';H=B/'history_build_20261127';S=B/'state_build_20261127';K=['game_pk','at_bat_number'];HK=['game_pk','half_inning_index']
    def load(name,**kw):return pd.read_csv(O/(name+'.csv'),low_memory=False,**kw)
    def save(f,n):f.to_csv(O/(n+'.csv'),index=False)
    tests=[]
    def test(label,comparisons):
        v=np.asarray(comparisons,dtype=bool);tests.append((label,v.size,int((~v).sum())));assert v.all(),label
    def close(x,y):return np.isclose(x,y,equal_nan=True,atol=1e-8)
    origpath=H/'research_pa_2026_history.csv'
    for original,new in zip(pd.read_csv(origpath,dtype=str,keep_default_na=False,chunksize=5000),pd.read_csv(O/'research_pa_2026_shy.csv',dtype=str,keep_default_na=False,chunksize=5000),strict=True):
        test('全既存列・値保持',[original.equals(new[original.columns])])
    y=load('future_outcome_Y_2026');b=load('pitch_behavior_outcome_2026')
    a=pd.read_csv(S/'current_state_S_2026.csv',dtype={'runner_state':str},low_memory=False)
    keys=pd.MultiIndex.from_frame(a[K]);n=len(a)
    done=a.is_completed.eq(1);normal=a.analysis_eligible.eq(1)
    test('キーと完了',[y[K].equals(a[K]),b[K].equals(a[K]),not y.duplicated(K).any(),len(y)==184288,done.sum()==183849,(done&~normal).sum()==68])
    h=pd.read_csv(H/'past_history_H_2026.csv',usecols=K+'prior_pa_1 prior_pa_2 prior_pa_3 prior_pa_4 prior_pa_5 reached_last_3pa reached_last_5pa runs_last_3pa runs_last_5pa actual_pitches_last_5pa last_pa_event team_consecutive_hits team_consecutive_reached team_consecutive_strikeouts prev_offensive_inning_3up3down prev_defensive_inning_runs_allowed last_scoring_event_type'.split())
    r=pd.read_csv(D/'statcast_2026_regular_season_raw.csv',usecols=K+'pitch_number events description type zone release_speed home_score away_score post_home_score post_away_score'.split()).sort_values(K+['pitch_number'])
    r['row']=keys.get_indexer(pd.MultiIndex.from_frame(r[K]));g=r.groupby('row')
    first=g.head(1).set_index('row').reindex(a.index);last=g.tail(1).set_index('row').reindex(a.index)
    ev=last.events;hit=ev.isin(['single','double','triple','home_run']);reached=hit|ev.isin(['walk','hit_by_pitch'])
    test('raw対現在PAの結果',ev[done].eq(y.Y_current_pa_event[done]));test('未完了は打撃結果不明',y.Y_current_pa_reached[~done].isna())
    physical=~r.description.isin(['automatic_ball','automatic_strike']);swing=physical&(r.type.eq('X')|r.description.str.contains('foul')|r.description.isin(['missed_bunt','swinging_pitchout','swinging_strike','swinging_strike_blocked']))
    test('実投球数',physical.groupby(r.row).sum().reindex(a.index)==b.Y_actual_pitches)
    real=r[physical].drop_duplicates('row');test('最初の実投球Swing',close(swing.loc[real.index].astype(int).set_axis(real.row).reindex(a.index),b.Y_first_pitch_swing))
    for name,nu,de in [('swing_pct','swings','actual_pitches'),('chase_pct','chases','out_zone'),('whiff_pct','whiffs','swings'),('zone_pct','in_zone','actual_pitches')]:
        expected=b['Y_'+nu]/b['Y_'+de].replace(0,np.nan)
        if name in ['chase_pct','zone_pct']:expected=expected.where(b.Y_zone_unknown.eq(0))
        test(name,close(expected,b['Y_'+name]))
    lg=load('future_pa_horizon_2026',usecols=K+['horizon','target_game_pk','target_at_bat_number','batting_team','Y_reached','Y_hit','Y_runs_attached'])
    test('全起点×5行',[len(lg)==5*n,not lg.duplicated(K+['horizon']).any()])
    comp=a.loc[done];lookup=comp.set_index(['game_pk','batting_team','team_pa_index'])
    first_seq=done.groupby([a.game_pk,a.batting_team]).cumsum()-done.astype(int)+1
    ledger=pd.read_csv(H/'score_path_history_2026.csv');testscores=pd.read_csv(B/'quality_checked_20261127'/'supplemental_scoring_events_2026.csv')
    attached=ledger[ledger.before_observation.eq(0)].groupby(K).runs_scored.sum().reindex(keys,fill_value=0)
    test('補完区間重複なし',[len(ledger[ledger.before_observation==1])==len(testscores)==41,ledger.event_id.is_unique])
    for g0,part in ledger.groupby('game_pk'):
        score=part[['home_score_after','away_score_after']].to_numpy();pre=part[['home_score_before','away_score_before']].to_numpy()
        assert (pre[0]==[0,0]).all() and (pre[1:]==score[:-1]).all()
    final=load('game_outcome_2026').set_index('game_pk')
    ls=ledger.groupby('game_pk').last().reindex(final.index)
    test('最終スコア台帳',final.final_home_score.eq(ls.home_score_after)&final.final_away_score.eq(ls.away_score_after))
    half=load('half_inning_outcome_2026')
    hkey=pd.MultiIndex.from_frame(half[HK]);test('半回得点台帳',half.runs_scored==ledger.groupby(HK).runs_scored.sum().reindex(hkey,fill_value=0).to_numpy())
    batpost=last.post_home_score.where(a.is_home_batting.eq(1),last.post_away_score)
    test('残り半回得点',close(y.Y_current_half_inning_remaining_runs,batpost.groupby([a.game_pk,a.half_inning_index]).transform('last')-a.bat_score_before))
    for j in range(1,6):
        mi=pd.MultiIndex.from_arrays([a.game_pk,a.batting_team,first_seq+j-1],names=lookup.index.names);target=lookup.reindex(mi).reset_index();tidx=keys.get_indexer(pd.MultiIndex.from_frame(target[K]))
        mask=tidx>=0;num=target.at_bat_number
        test(f'h{j}同試合同チーム連番',close(num,y[f'target_h{j}_at_bat_number']))
        longj=lg[lg.horizon==j].set_index(K).reindex(keys).reset_index()
        test(f'h{j}長形式結果',close(longj.Y_reached,np.where(mask,reached.values[tidx],np.nan))&close(longj.target_at_bat_number,num)&close(longj.target_game_pk,np.where(mask,a.game_pk,np.nan)))
        if j in [1,3,5]:
            test(f'窓{j}終端得点',close(y[f'Y_next_{j}pa_runs_interval'],np.where(mask,batpost.values[tidx]-a.bat_score_before,np.nan)))
            strict=mask&(target.half_inning_index==a.half_inning_index)
            test(f'半回{j}打切り',strict==y[f'future_half_window_complete_{j}pa'])
            sumruns=sum(lg[lg.horizon==i].set_index(K).reindex(keys).Y_runs_attached.to_numpy() for i in range(1,j+1));test(f'窓{j}紐付得点',close(sumruns,y[f'Y_next_{j}pa_runs_attached']))
    test('完了起点は自身',close(y.loc[done,'target_h1_at_bat_number'],a.loc[done,'at_bat_number']))
    test('未完了を未来打撃結果へ変換しない',y.loc[~done,'Y_current_pa_event'].isna())
    e=load('event_future_outcome_2026',dtype={'event_runner_state':str})
    inter=load('intervention_future_outcome_2026',dtype={'event_runner_state':str})
    score_event=e[e.anchor_kind=='score'].merge(ledger,on='event_id',validate='one_to_one',suffixes=('','_ledger'))
    ref=score_event.home_score_after.where(score_event.half_inning_index.mod(2).eq(0),score_event.away_score_after)
    test('得点起点の自己得点除外',close(score_event.event_team_score,ref))
    for c in ['Y_additional_game_runs','Y_remaining_half_runs','Y_next_3pa_runs_interval','Y_next_5pa_runs_interval']:
        test('起点後得点非負 '+c,e[c].dropna().ge(0))
    ex=e[(e.game_pk==823244)&e.event_type.isin(['stolen_base_2b','wild_pitch'])&e.at_bat_number.isin([42,73])]
    test('開幕戦途中イベント',[len(ex)==2,ex.Y_rest_pa_actual_pitches.eq(2).all(),ex.event_runner_state.eq('010').all(),ex.current_pa_in_future.eq(1).all()])
    op=(a.game_pk==823244)&(a.half_inning_index==3)
    i=a.index[op&a.at_bat_number.eq(15)][0]
    test('PA15 過去と未来',[list(h.loc[i,[f'prior_pa_{j}' for j in range(1,6)]])==[14,13,12,11,10],h.at[i,'reached_last_5pa']==5,h.at[i,'runs_last_5pa']==3,h.at[i,'actual_pitches_last_5pa']==10,ev.iat[i]=='triple',y.at[i,'Y_next_3pa_reached']==1,y.at[i,'Y_next_3pa_runs_interval']==2,y.at[i,'Y_half_next_3pa_runs_interval']==2])
    samples=[]
    def add(name,index):
        if len(index):samples.append((name,index[0]))
    for typ in ['field_out','single','walk','strikeout','home_run','field_error','sac_bunt']:add(typ,a.index[ev==typ])
    for name,mask in [('連続出塁',h.team_consecutive_reached>=2),('連続三振',h.team_consecutive_strikeouts>=2),('前回三者凡退',h.prev_offensive_inning_3up3down==1),('得点直後守備',h.prev_defensive_inning_runs_allowed>0),('同点',h.last_scoring_event_type=='tie'),('逆転',h.last_scoring_event_type=='reverse'),('通常対象外完了入り',y.Y_next_3pa_contains_ineligible==1),('未完了',~done),('三打席不足',y.future_window_complete_3pa==0),('五打席不足',y.future_window_complete_5pa==0),('攻守交代越し',(y.future_window_complete_3pa==1)&(y.future_half_window_complete_3pa==0)),('サヨナラ',a.game_pk.map(final.walkoff).eq(1)&y.Y_remaining_game_runs.eq(1)),('延長',a.inning>9)]:add(name,a.index[mask])
    six=load('game_end_6th_outcome_2026')
    six_game=six.loc[six.we_near_50_proxy.eq(1),'game_pk'].iat[0]
    add('6回終了WE代理',a.index[a.game_pk.eq(six_game)&a.half_inning_index.eq(13)])
    for label,f in [('進塁打',e[e.advance_method=='productive_out']),('盗塁死',e[e.event_type.str.contains('caught_stealing',na=False)]),('交代',inter[inter.event_type=='pitcher_change']),('続投',inter[inter.event_type=='continue']),('代打',inter[inter.event_type=='pinch_hitter'])]:
        ix=keys.get_indexer(pd.MultiIndex.from_frame(f[K]));add(label,ix[ix>=0])
    add('補完得点',a.index[a.game_pk.eq(822687)&a.at_bat_number.eq(62)])
    samples += [('開幕戦',j) for j in a.index[op|((a.game_pk==823244)&a.at_bat_number.isin([42,73]))]]
    sample=[]
    for name,j in samples:
        rec=dict(case=name,**a.loc[j,K+['base_out_state','bat_score_before','fld_score_before','batting_we_before']].to_dict(),raw_event=ev.iat[j],**h.loc[j,[f'prior_pa_{k}' for k in range(1,6)]+['runs_last_3pa','runs_last_5pa','reached_last_3pa','reached_last_5pa','actual_pitches_last_5pa']].to_dict(),**y.loc[j,[f'target_h{k}_at_bat_number' for k in range(1,6)]+['Y_h1_reached','Y_next_3pa_reached','Y_next_5pa_reached','Y_next_3pa_runs_interval','Y_next_5pa_runs_interval','Y_current_half_inning_remaining_runs']].to_dict())
        if j in a.index[(a.game_pk==823244)&a.at_bat_number.isin([42,73])]:
            z=ex[ex.at_bat_number==a.at_bat_number.iat[j]].iloc[0]
            for c in ['event_type','event_order','event_runner_state','Y_rest_pa_actual_pitches','Y_rest_pa_swings','first_raw_pitch_after_event','first_new_pa_number','Y_current_pa_terminal_event_after_anchor']:rec[c]=z[c]
        sample.append(rec)
    sample=pd.DataFrame(sample);save(sample,'outcome_sample_validation_2026')
    mapping=load('hypothesis_SHY_mapping_2026')
    test('36仮説分母整合',(mapping.S_H_Y_available_count<=mapping.H_and_Y_available_count)&(mapping.H_and_Y_available_count<=mapping.Y_available_count)&(mapping.Y_available_count<=mapping.population))
    validation=pd.DataFrame(tests,columns=['check','checked','errors']).groupby('check',as_index=False).sum();save(validation,'outcome_validation_2026')
    feature=[];summary=[]
    primary=['Y_h1_reached','Y_next_3pa_score_flag','Y_next_5pa_runs_interval','Y_current_half_inning_score_flag','Y_next_offensive_inning_score_flag']
    roles={'swing_pct':('swings','actual_pitches'),'whiff_pct':('whiffs','swings'),'chase_pct':('chases','out_zone'),'zone_pct':('in_zone','actual_pitches'),'ball_pct':('balls','actual_pitches'),'avg_velocity':('release_speed_sum','release_speed_count'),'avg_spin_rate':('release_spin_rate_sum','release_spin_rate_count'),'first_pitch_swing_rate':('first_swings','first_trials')}
    for unit,f,categ,source in [('PA',y,'Y1–Y4/Y6','作業B/C・raw・得点台帳'),('行動PA',b,'Y5','Statcast投球'),('未来打席',load('future_pa_horizon_2026'),'Y6','同一試合・攻撃連番'),('半回',half,'Y3','D-1半回表'),('試合',final.reset_index(),'Y4','終端post・得点台帳'),('6回終了チーム',six,'Y4','D-1の6回終了表＋最終得点'),('イベント',e,'Y6','公式PBP・得点台帳・打席終端'),('介入/判断',inter,'Y6','公式PBP・raw・D-1介入表')]:
        for c in f.columns:
            if c in K:continue
            isout=c.startswith('Y_') and 'contains_ineligible' not in c
            nu=de='';method='元列または同キーで対応付け';definition=c
            for suffix,(numer,denom) in roles.items():
                if c.endswith(suffix):nu=numer;de=denom;method='該当範囲の分子合計／分母合計'
            if 'runs_interval' in c or c.endswith('runs_allowed') and 'next_' in c:method='対象チームの第N完了PA終了得点−基準時点得点'
            if 'runs_attached' in c:method='完了PA内のraw post−pre得点合計（観測間得点を除く）'
            if 'variability' in c:method='有効測定2球以上の標本標準偏差（ft）'
            if 'hard_hit' in c:method='打球速度95 mph以上'
            if 'barrel' in c:method='launch_speed_angle=6'
            if 'current_pa_reached' in c:method='安打・非敬遠四球・死球'
            if 'next_' in c and method.startswith('元列'):method='起点以降の指定範囲を打席順に集計。固定長未成立は空欄'
            num=int(f[c].notna().sum());missing=len(f)-num
            role='主要Y候補' if c in primary else '補助Y' if isout else '識別・管理・参照元'
            rec=dict(column_name=c,outcome_category=categ,analysis_unit=unit,reference_time={'PA':'最初の観測直前','行動PA':'最初の観測直前','イベント':'イベント直後','介入/判断':'介入または判断時','未来打席':'固定PA起点','半回':'半回開始','試合':'試合開始','6回終了チーム':'6回終了'}[unit],horizon=c.split('pa_')[0] if 'pa_' in c else unit,team_perspective='守備' if any(t in c for t in ['allowed','recorded','defensive']) else '列名の対象チーム・選手',definition=definition,source=source,calculation_method=method,numerator=nu,denominator=de,available_count=num,missing_count=missing,missing_reason='窓不足・分母0・未測定・未確認・非該当を各定義で区別',variable_role=role)
            feature.append(rec);summary.append([unit,c,len(f),num,missing])
    for c in ['actual_pitches','first_pitch_swing','chase_pct','zone_pct','whiff_pct','avg_velocity']:
        for label,mask in [('全完了PA',done),('通常分析対象',normal)]:
            v=b.loc[mask,'Y_'+c];summary.append([label,'Y_'+c,len(v),v.notna().sum(),v.isna().sum()])
    for w in (1,3,5):
        for pre in ['future_window_end_reason_','future_half_window_end_reason_']:
            for reason,count in y[pre+str(w)+'pa'].value_counts().items():summary.append(['全観測PA',pre+str(w)+'pa/'+reason,n,count,n-count])
        for c in [f'Y_next_{w}pa_contains_ineligible',f'future_half_window_complete_{w}pa']:
            s=y[c];summary.append(['全観測PA',c+'=1',len(s),s.eq(1).sum(),s.isna().sum()])
    cat=pd.DataFrame(feature);save(cat,'outcome_feature_list');save(pd.DataFrame(summary,columns=['population','indicator','denominator','available_or_matching','missing_or_other']),'outcome_summary_2026')
    cols=primary+['Y_win'];avail={c:int(y[c].count()) for c in cols}
    avail.update({c:int(b[c].count()) for c in ['Y_first_pitch_swing','Y_chase_pct','Y_zone_pct','Y_whiff_pct']})
    def table(df):
        return '\n'.join(['| '+' | '.join(df.columns)+' |','|'+'---|'*len(df.columns)]+['| '+' | '.join(str(v).replace('|',' / ') for v in row)+' |' for row in df.itertuples(index=False,name=None)])
    report='# 作業D-2　未来結果Y\n\n判定B。作業Eへ進めます。184,288観測、183,849完了、通常対象183,781件。対象外完了68件を保持。全ファイルは対象研究期間のローカル資料から生成。\n\n'+table(pd.DataFrame(avail.items(),columns=['結果','利用可能PA数']))+'\n\n'+table(mapping[['hypothesis_id','analysis_unit','population','S_H_Y_available_count','main_analysis_eligible_count','eligibility_pending_count','readiness_status']])+'\n\n開幕戦2回表\n\n'+table(sample[(sample.game_pk==823244)&sample.at_bat_number.between(9,17)].drop_duplicates(K)[['at_bat_number','bat_score_before','base_out_state','runs_last_3pa','runs_last_5pa','reached_last_3pa','reached_last_5pa']+[f'target_h{k}_at_bat_number' for k in range(1,6)]+['Y_h1_reached','Y_next_3pa_reached','Y_next_5pa_reached','Y_next_3pa_runs_interval','Y_next_5pa_runs_interval','Y_current_half_inning_remaining_runs']].fillna(''))
    report+='\n\nPA15開始前は直前5打席で5出塁3得点10球。三塁打は未来第1打席。未来3打席は15・16・17で1出塁2得点。PA42の盗塁・PA73の暴投はいずれも一塁→二塁、発生後の実投球は各2。現在打席の残り結果と、新しく始まる完了PAの参照先は別列。\n\nS/Hはそれぞれ作業CとD-1の辞書に従い、PAキーで一対一結合。Y、品質フラグ、観測可否、未来IDは説明変数から除外。既存Hのprior_pa_*やイベントIDは管理列。選手途中交代はチーム結果と区別。野手登板保留は保持。固定長窓だけに限定すると長く続いた攻撃の選択が生じます。\n\n半回は試合＋半回番号、6回は試合＋チーム、イベントはevent_id（同一プレーで走者が複数のときは別の走者行）で参照。6回WEは7表初観測の代理のみ。投手個人成績帰属・公式責任失点は未確定。試合最終得点はraw終端と得点台帳で検算し、キャッシュのある551試合で公式記録とも照合。\n\n仮説別交差件数は調査可能な列の可用性です。イベント直後のSは公式時点を確認できた範囲。主分析適格性は、イベントではPAの判定を転用せず保留。代理WEの比較、特定の作戦実施後の比較と作戦選択効果は別問題です。追加資料の優先度・対象範囲はoutcome_supplement_required.csv、Y1〜Y6の列別分母・欠損はoutcome_feature_list.csvに収録。'
    (O/'outcome_build_audit_report.md').write_text(report)
    (O/'data_dictionary.md').write_text('# 未来結果の定義と結合\n\nPAはgame_pk＋at_bat_number。future_pa_horizonはさらにhorizon=1〜5。イベントのhorizon_start_at_bat_numberを元に長形式の起点キーを参照できる。first_new_pa_numberはイベントPA終了後に始まる最初の完了PA。bunt起点は当該PA終了時として定義。複合イベントの走者行を独立プレーとして数えない。\n\nPA開始は最初の観測直前。研究出塁＝安打・非敬遠四球・死球。actual_reachは公式走者移動または結果から判定できる場合、outは打者自身のアウト、outs_addedは公式終了アウト−開始アウト。振り逃げ等で未確認は空欄。打数は完了打席から四球（敬遠含む）・死球・犠打・犠飛・打撃妨害を除く。\n\nattachedは完了打席の投球行のpost−pre、intervalは起点のチーム得点から最終対象打席のpostまでの増分。相手得点を含めない。半回・試合残りは実際の終端。固定長窓が不足すれば空欄。半回終了と試合終了を区別。守備全体は対戦打席と同一プレー。個人帰属へ転用しない。\n\n初球は最初の実投球。自動判定を除き球速欠損も投球数に含む。ファウル・空振り・インプレーをSwing、ゾーン1〜9は内、11〜14は外とする。速度mph・位置ft・回転rpm。位置分散指標は有効2球以上で標本標準偏差。球種別の分子・球数・球速合計を保持。未来窓は球数でプール。\n\nイベント時刻は公式順をraw観測へ対応付けた範囲で使用。投手交代の正確な前後が不明なら残り投球数等は空欄。continueは観測PA開始時の連続被安打または連続四球の共通判断時点。後に再交代しても初期判定を変更しない。継承走者は公式走者IDで確認できた範囲。得点イベント自身を追加得点に含めない。\n\n列別出典・分母・役割はoutcome_feature_list.csv。カウント比較は比較群の件数で、効果の推定・検定は後工程。')
    print('RESULT',len([c for c in y if c.startswith('Y_')]),len(cat[cat.variable_role.isin(['主要Y候補','補助Y'])]),avail,mapping.groupby('readiness_status').hypothesis_id.apply(list).to_dict(),len(e),len(inter),len(six),validation.errors.sum(),flush=True)
audit_saved()
