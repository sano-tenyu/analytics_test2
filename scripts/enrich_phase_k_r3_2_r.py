"""Enrich new K-R3-1 tables, preserving old studies and the frozen split."""
from pathlib import Path
import argparse,json,sys
import pandas as pd,numpy as np
REPO=Path(__file__).resolve().parents[1]
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);o=ap.parse_args().output.resolve();assert (o/'build_complete.json').exists()
 def rd(n,**kw):return pd.read_csv(o/(n+'.csv.gz'),low_memory=False,**kw)
 def wr(d,n):d.to_csv(o/(n+'.csv.gz'),index=False,compression='gzip')
 a=rd('pitcher_appearances');c=rd('pitcher_appearance_context');out=rd('pitcher_appearance_outcomes');ev=rd('pitcher_appearance_events');halves=rd('offensive_half_innings');ir=rd('pitcher_inherited_runners');br=rd('pitcher_bequeathed_runners');seg=rd('pitcher_appearance_segments');hist=rd('pitcher_appearance_history')
 # Official postgame outcome for all appearances, even one not mapped to PBP. Unknown entry/outcomes for that one.
 missing=a[~a.appearance_id.isin(out.appearance_id)];extra=[]
 for x in missing.itertuples():
  eligible='unknown' if pd.isna(x.official_saveOpportunities) else 'eligible' if x.official_saveOpportunities>0 else 'ineligible'
  save_result=('save' if x.official_saves==1 else 'blown_save' if x.official_blownSaves==1 else 'other_official_opportunity_outcome') if eligible=='eligible' else None
  extra.append(dict(appearance_id=x.appearance_id,game_pk=x.game_pk,official_save_status=eligible,official_save_result=save_result,official_save=x.official_saves,official_hold=x.official_holds,official_blown_save=x.official_blownSaves,research_entry_save_related_status='unknown',official_zero_runs=x.official_runs==0,official_zero_earned_runs=x.official_earnedRuns==0))
 if extra:out=pd.concat([out,pd.DataFrame(extra)],ignore_index=True);wr(out,'pitcher_appearance_outcomes')
 # Existing runner tokens can prove LOB only when still present on last event and fully completed half.
 last=ev.sort_values('event_order').groupby('half_id').tail(1).set_index('half_id');runner_frames=[]
 for r,name in [(ir,'pitcher_inherited_runners'),(br,'pitcher_bequeathed_runners')]:
  for i,x in r[r.runner_result.eq('unknown')&r.runner_token.notna()].iterrows():
   if x.half_id in last.index:
    z=last.loc[x.half_id];tokens=json.loads(z.runner_tokens_after)
    if z.outs_after==3 and x.runner_token in tokens.values() and z.state_replay_confirmed:
     r.loc[i,'runner_result']='stranded';r.loc[i,'resolved_event_order']=z.event_order;r.loc[i,'scored_during_appearance']=False
  wr(r,name);runner_frames.append(r)
 ir,br=runner_frames;fire=[]
 for x in a.itertuples():
  r=ir[ir.appearance_id.eq(x.appearance_id)];z=c[c.appearance_id.eq(x.appearance_id)];status='unknown' if z.empty else 'eligible' if len(r) else 'ineligible';result=None
  if status=='eligible':result='failure' if r.runner_result.eq('scored').any() else 'success' if r.runner_result.isin(['out','stranded']).all() else 'unknown'
  fire.append(dict(appearance_id=x.appearance_id,game_pk=x.game_pk,opportunity='research_fireman_inherited_runner',eligibility_status=status,runner_count=len(r) if status!='unknown' else None,outcome=result,observed_count=r.runner_result.ne('unknown').sum(),required_count=len(r),available_at='after inherited runner resolved'))
 wr(pd.DataFrame(fire),'pitcher_fireman_opportunities')
 # New normalized PA/event links for follow-up after each true completed defensive segment.
 # Strict half start after origin, preserve censoring. Event windows do not treat future absence as zero.
 hmap={g:d.sort_values('first_event_order') for g,d in halves.groupby('game_pk')};gmap={g:d.sort_values('event_order') for g,d in ev.groupby('game_pk')};team=a.set_index('appearance_id').pitching_team_id.to_dict();follow=[];windows=[]
 for x in seg.itertuples():
  hs=hmap[x.game_pk];teamid=team[x.appearance_id];rows=gmap[x.game_pk];terminal=rows[rows.pa_terminal.eq(True)&rows.event_order.gt(x.end_order)&rows.batting_team_id.eq(teamid)]
  if x.end_outs==3:
   for direction in ['attack','defense']:
    q=hs[hs.first_event_order.gt(x.end_order)&(hs.batting_team_id.eq(teamid) if direction=='attack' else hs.batting_team_id.ne(teamid))]
    z=q.iloc[0].to_dict() if len(q) else {};follow.append(dict(segment_id=x.segment_id,appearance_id=x.appearance_id,game_pk=x.game_pk,origin_event_order=x.end_order,origin='completed_defensive_segment',direction=direction,observed=bool(z),target_half_id=z.get('half_id'),target_runs=z.get('runs'),target_pa_count=z.get('pa_count'),target_attack_WPA=z.get('attack_WPA_pa_sum'),target_attack_RE24=z.get('attack_RE24_pa_sum')))
   for h in [1,3,5,10]:
    q=terminal.head(h);windows.append(dict(appearance_id=x.appearance_id,segment_id=x.segment_id,game_pk=x.game_pk,origin_event_order=x.end_order,required_count=h,observed_count=len(q),status='observed' if len(q)==h else 'censored_game_end',target_pa_event_ids=json.dumps(q.event_id.tolist()),future_reached_sum=int(q.pa_result.isin(['single','double','triple','home_run','walk','intent_walk','hit_by_pitch']).sum()) if len(q)==h else None,future_strikeouts=int(q.pa_result.isin(['strikeout','strikeout_double_play']).sum()) if len(q)==h else None))
 wr(pd.DataFrame(follow),'pitcher_segment_followup');wr(pd.DataFrame(windows),'pitcher_segment_future_PA_windows')
 # Pitcher-side event trajectories include native physical/PA event grain, elapsed pitch/PA counts, no future fields as features.
 t=ev[ev.appearance_id.isin(a.appearance_id)].sort_values(['appearance_id','event_order']).copy();t['pitch_count_before']=t.groupby('appearance_id').is_physical_pitch.cumsum()-t.is_physical_pitch.astype(int);t['terminal_PA_count_before']=t.groupby('appearance_id').pa_terminal.cumsum()-t.pa_terminal.astype(int);t['entry_time']=t.groupby('appearance_id').start_time.transform('first');st=pd.to_datetime(t.start_time,utc=True,errors='coerce',format='mixed');et=pd.to_datetime(t.entry_time,utc=True,errors='coerce',format='mixed');t['seconds_from_first_event']=(st-et).dt.total_seconds().where(st>=et);side=t.appearance_id.map(a.set_index('appearance_id').side);t['pitching_team_WE_before']=t.home_WE_before.where(side.eq('home'),1-t.home_WE_before);t['pitching_team_WPA_physical_pitch']=t.home_WPA_pitch.where(side.eq('home'),-t.home_WPA_pitch);t['defense_RE24_pa_scope']=-t.attack_RE24_pa
 wr(t[['appearance_id','segment_id','event_id','event_order','pitch_count_before','terminal_PA_count_before','seconds_from_first_event','pitching_team_WE_before','pitching_team_WPA_physical_pitch','defense_RE24_pa_scope']],'pitcher_appearance_trajectory')
 # P06 retains per-event chronology and precise state, with metric scope clearly marked.
 # A normalized link is enough; build a separate compact materialized view for straightforward inspection.
 l=rd('pitcher_previous_attack_event_map');d=rd('pitcher_pre_entry_defense_event_map');keys=['event_id','event_order','start_time','end_time','pa_terminal','pa_result','play_terminal','play_result','event_type','home_before','away_before','home_after','away_after','outs_before','outs_after','runner_1_before','runner_2_before','runner_3_before','runner_1_after','runner_2_after','runner_3_after','home_WE_before','home_WE_after','home_WPA_pitch','attack_RE_before','attack_RE_after','attack_RE24_pa','attack_WPA_pa','attack_LI_before','pa_metric_scope','state_replay_confirmed']
 for link,name in [(l,'P06_previous_attack_events'),(d,'P06_intervening_defense_events')]:
  q=link.merge(ev[keys],on=['event_id','event_order'],validate='many_to_one');q['available_at']='before_appearance_entry';wr(q,name)
 print('ENRICHED',len(extra),len(fire),len(follow),len(windows),flush=True)
if __name__=='__main__':main()
