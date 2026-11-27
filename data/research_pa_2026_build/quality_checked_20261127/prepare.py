from pathlib import Path
import pandas as pd,json,hashlib
ROOT=Path(__file__).resolve().parent
DATA=ROOT.parent.parent
OLD=DATA/'research_pa_2026_build'
rawpath=DATA/'statcast_2026_regular_season_raw.csv'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def read():
 a=pd.read_csv(OLD/'research_pa_2026.csv',low_memory=False,dtype={'runner_state_before':'string','runner_state_after':'string'})
 e=pd.read_csv(OLD/'pa_events_2026.csv',low_memory=False)
 text=(OLD/'pa_build_audit_report.md').read_text()
 sample=pd.read_csv(OLD/'sample_validation.csv')
 use=['game_pk','game_date','at_bat_number','pitch_number','inning','inning_topbot','home_team','away_team','batter','pitcher','events','description','balls','strikes','outs_when_up','on_1b','on_2b','on_3b','home_score','away_score','post_home_score','post_away_score','release_speed','pitch_type','plate_x','plate_z']
 d=pd.read_csv(rawpath,usecols=use).sort_values(['game_date','game_pk','at_bat_number','pitch_number']).reset_index(drop=True)
 return a,e,d,sample
if __name__=='__main__':
 a,e,d,sample=read();K=['game_pk','at_bat_number'];g=d.groupby(K,sort=False);last=g.tail(1)
 prev=d.groupby('game_pk').shift(1);m=prev.pitch_number.notna()&(d.home_score.ne(prev.post_home_score)|d.away_score.ne(prev.post_away_score))
 score=d.loc[m].copy()
 for c in ['at_bat_number','pitch_number','post_home_score','post_away_score','inning','inning_topbot']:score['prev_'+c]=prev.loc[m,c]
 score['home_delta']=score.home_score-score.prev_post_home_score;score['away_delta']=score.away_score-score.prev_post_away_score
 score['same_pa']=score.at_bat_number.eq(score.prev_at_bat_number)
 score.to_csv(ROOT/'score_candidates.csv',index=False)
 dif=a.groupby('game_pk').at_bat_number.diff();gaps=[]
 for i in a.index[dif.gt(1)]:
  z=a.loc[i];p=a.loc[i-1]
  for n in range(int(p.at_bat_number)+1,int(z.at_bat_number)):
   gaps.append({'game_pk':int(z.game_pk),'game_date':z.game_date,'missing_at_bat_number':n,'previous_pa':int(p.at_bat_number),'next_pa':int(z.at_bat_number),'previous_inning':int(p.inning),'previous_half':p.inning_topbot,'next_inning':int(z.inning),'next_half':z.inning_topbot,'previous_home_score_after':p.home_score_after,'previous_away_score_after':p.away_score_after,'next_home_score_before':z.home_score_before,'next_away_score_before':z.away_score_before,'previous_batter':p.batter_end,'next_batter':z.batter_start,'previous_pitcher':p.pitcher_end,'next_pitcher':z.pitcher_start})
 gaps=pd.DataFrame(gaps);gaps.to_csv(ROOT/'gap_candidates.csv',index=False)
 target=a[a.pa_status.ne('completed')|a.multi_pitcher_pa.eq(1)|a.multi_batter_pa.eq(1)]
 games=set(target.game_pk)|set(gaps.game_pk)|set(score.game_pk)|{823244}
 # use all existing caches for comparison; no request for them
 cacheids={int(p.stem) for p in (OLD/'pbp_cache').glob('*.json')};games|=cacheids
 pd.DataFrame({'game_pk':sorted(games)}).to_csv(ROOT/'target_games.csv',index=False)
 start=['game_date','inning','inning_topbot','batter_start','pitcher_start','stand','p_throws','outs_before','home_score_before','away_score_before','bat_score_before','fld_score_before','score_diff_before','we_before','home_we_before','runner_state_before']
 baseline={'rows':len(a),'games':a.game_pk.nunique(),'date_range':[a.game_date.min(),a.game_date.max()],'duplicate_keys':int(a.duplicated(K).sum()),'statuses':a.pa_status.value_counts().to_dict(),'unknown':int(a.pa_status.eq('unknown').sum()),'events_missing':int(a.events.isna().sum()),'multi_pitcher':int(a.multi_pitcher_pa.sum()),'multi_batter':int(a.multi_batter_pa.sum()),'start_missing':a[start].isna().sum().to_dict(),'inning':a.inning.value_counts().sort_index().to_dict(),'event_rows':len(e),'sample_rows':len(sample),'gaps':len(gaps),'score_intervals':len(score),'score_home':int(score.home_delta.ne(0).sum()),'score_away':int(score.away_delta.ne(0).sum()),'score_within_pa':int(score.same_pa.sum()),'score_between_pa':int((~score.same_pa).sum()),'target_games':len(games),'cached_games':len(cacheids)}
 (ROOT/'baseline.json').write_text(json.dumps(baseline,indent=2,ensure_ascii=False,default=int))
 (ROOT/'protected_hashes.json').write_text(json.dumps({str(p):sha(p) for p in [rawpath,OLD/'research_pa_2026.csv',OLD/'pa_events_2026.csv']},indent=2))
 print(json.dumps(baseline,ensure_ascii=False,default=int),flush=True)
