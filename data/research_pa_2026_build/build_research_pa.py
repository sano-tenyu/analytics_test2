"""Build conservative research PA + event evidence tables without changing raw.
Python 3.9+, pandas, numpy. --fetch-samples downloads selected public MLB PBP.
"""
import argparse, hashlib, json, time, os
from pathlib import Path
from urllib.request import Request, urlopen
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parent
INPUT=ROOT.parent
RAW=INPUT/'statcast_2026_regular_season_raw.csv'
CACHE=ROOT/'pbp_cache';CACHE.mkdir(exist_ok=True)
K=['game_pk','at_bat_number']; BASE=['on_1b','on_2b','on_3b']
STATE=['outs_when_up']+BASE+['home_score','away_score','pitcher','batter']
SPECIAL={'stolen_base':'stolen_base','caught_stealing':'caught_stealing','pickoff':'pickoff','wild_pitch':'wild_pitch','passed_ball':'passed_ball','balk':'balk','pitching_substitution':'pitcher_change','offensive_substitution':'batter_change','defensive_indiff':'runner_advance'}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def save(df,name):
 target=ROOT/name;tmp=target.with_suffix('.tmp');df.to_csv(tmp,index=False,encoding='utf-8-sig');tmp.replace(target)
def jwrite(obj,p):
 tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str));tmp.replace(p)
def rs(row,suffix=''):
 return ''.join('1' if pd.notna(row.get(b+suffix)) else '0' for b in BASE)
def etype(x):
 for prefix,label in SPECIAL.items():
  if x.startswith(prefix):return label
 return None
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--fetch-samples',action='store_true');ap.add_argument('--fetch-games-file',type=Path);args=ap.parse_args()
 digest=sha(RAW);d=pd.read_csv(RAW,low_memory=False).sort_values(['game_date']+K+['pitch_number']).reset_index(drop=True)
 assert not d.duplicated(K+['pitch_number']).any()
 gr=d.groupby(K,sort=False);first=gr.head(1).set_index(K);last=gr.tail(1).set_index(K)
 a=pd.DataFrame(index=first.index)
 for c in ['game_date','inning','inning_topbot','home_team','away_team','game_type','batter','stand','p_throws','balls','strikes','n_thruorder_pitcher']:
  a[c if c not in ['balls','strikes','n_thruorder_pitcher'] else c+'_before']=first[c]
 for c in ['batter','pitcher']:
  a[c+'_start']=first[c];a[c+'_end']=last[c];a['multi_'+c+'_pa']=(gr[c].nunique()>1).astype(int)
 for c in ['stand','p_throws']:a[c+'_end']=last[c]
 mapping={'outs_when_up':'outs_before','home_win_exp':'home_we_before','bat_win_exp':'we_before','bat_score_diff':'score_diff_before'}
 for c in ['outs_when_up']+BASE+['home_score','away_score','bat_score','fld_score','home_win_exp','bat_win_exp','bat_score_diff']:
  a[mapping.get(c,c+'_before')]=first[c]
 a['runner_state_before']=[''.join('1' if pd.notna(v) else '0' for v in row) for row in first[BASE].itertuples(index=False,name=None)]
 for c in ['home_score','away_score','bat_score','fld_score']:a[c+'_after']=last['post_'+c]
 a['score_diff_after']=a.bat_score_after-a.fld_score_after
 a['events']=last.events;a['description_terminal']=last.description;a['des_terminal']=last.des
 a['terminal_event_missing']=last.events.isna().astype(int);a['truncated_flag']=last.events.eq('truncated_pa').astype(int)
 a['pa_status']=np.select([a.terminal_event_missing.eq(1),a.truncated_flag.eq(1)],['terminal_event_missing','truncated'],default='completed')
 a['pa_completed']=a.pa_status.eq('completed').astype(int)
 a['pitches_in_pa']=gr.size();a['first_pitch_number']=first.pitch_number;a['last_pitch_number']=last.pitch_number
 a['automatic_rows_in_pa']=d.description.str.startswith('automatic').groupby([d.game_pk,d.at_bat_number]).sum()
 a['nonautomatic_rows_in_pa']=a.pitches_in_pa-a.automatic_rows_in_pa
 a['runs_scored_in_pa']=a.bat_score_after-a.bat_score_before
 a['score_end_source']='statcast_last_post';a['score_end_semantics']='last_observed_row_post_not_guaranteed_complete_PA'
 a['start_state_source']='statcast_first_observation';a['start_is_first_observation']=1
 a['home_we_after_estimate']=last.home_win_exp+last.delta_home_win_exp
 a['home_we_after_estimate']=a.home_we_after_estimate.where(a.home_we_after_estimate.between(0,1)&a.pa_completed.eq(1))
 a['we_after']=a.home_we_after_estimate.where(a.inning_topbot.eq('Bot'),1-a.home_we_after_estimate)
 a['we_after_source']='last_home_we_plus_last_delta_estimate';a.loc[a.we_after.isna(),'we_after_source']='unknown'
 a['we_after_validated']=0
 a['delta_home_win_exp_sum']=gr.delta_home_win_exp.sum(min_count=1)
 a['delta_run_exp_sum']=gr.delta_run_exp.sum(min_count=1)
 for c in ['launch_speed','launch_angle','bb_type','estimated_ba_using_speedangle','estimated_woba_using_speedangle','woba_value']:
  a[c]=last[c].where(a.pa_completed.eq(1))
 for c in ['outs_after']+[b+'_after' for b in BASE]+['outs_added_in_pa']:a[c]=np.nan
 a['runner_state_after']=pd.Series(pd.NA,index=a.index,dtype='object')
 a['end_state_source']='unknown';a['end_state_known']=0
 # 最終投球前状態は終了状態と別列で保持
 for c in ['outs_when_up']+BASE:a[c+'_terminal_pre']=last[c]
 # 次PAの最初の状態はproxy。真の終了状態として上書きしない
 nxt=first.reset_index().groupby('game_pk',sort=False).shift(-1);nxt.index=first.index
 same=nxt.inning.eq(first.inning)&nxt.inning_topbot.eq(first.inning_topbot)
 for c in ['outs_when_up']+BASE:a[c+'_next_observed_proxy']=nxt[c].where(same)
 a['end_proxy_available']=same.astype(int)
 a['pbp_available']=0;a['pbp_terminal_matches']=0;a['official_event']=pd.Series(pd.NA,index=a.index,dtype='object');a['official_outs_after']=np.nan
 a['official_play_complete']=np.nan;a['official_score_matches']=np.nan
 a['within_pa_state_changes']=0
 prev=d.groupby(K,sort=False)[STATE+['pitch_number']].shift(1)
 diff=d[STATE].fillna(-999).ne(prev[STATE].fillna(-999));mask=prev.pitch_number.notna()&diff.any(axis=1)
 observed=[]
 for ix,row in d.loc[mask].iterrows():
  before=prev.loc[ix];changed=[c for c in STATE if diff.loc[ix,c]]
  tp='pitcher_change' if changed==['pitcher'] else 'batter_change' if changed==['batter'] else 'unknown_state_change'
  changed_bases=[b for b in BASE if b in changed]
  runners=set(int(v) for b in changed_bases for v in [before[b],row[b]] if pd.notna(v))
  record={**{c:row[c] for c in K+['game_date','inning','inning_topbot']},'pitch_number':int(row.pitch_number),'from_pitch_number':int(before.pitch_number),'event_type':tp,'batter':row.batter,'pitcher':row.pitcher,'runner_id':next(iter(runners)) if len(runners)==1 else np.nan,'outs_before':before.outs_when_up,'outs_after':row.outs_when_up,'runner_state_before':rs(before),'runner_state_after':rs(row),'home_score_before':before.home_score,'home_score_after':row.home_score,'away_score_before':before.away_score,'away_score_after':row.away_score,'source':'statcast_state_difference','confidence':'observed_transition_cause_unknown' if tp=='unknown_state_change' else 'observed_id_change','changed_fields':'|'.join(changed),'event_scope':'between_observations','is_observation_only':1,'event_time_utc':None,'order_basis':'statcast_pitch_interval','pbp_event_index':np.nan,'cause_candidate_pbp_indexes':'','_order':float(row.pitch_number)-.5}
  for b in BASE:record[b+'_before']=before[b];record[b+'_after']=row[b]
  observed.append(record)
  a.loc[(row.game_pk,row.at_bat_number),'within_pa_state_changes']+=1
 obs=pd.DataFrame(observed)
 # サンプルは各カテゴリ3PA。公式記録の補完は全シーズン一括ではなく選択試合のみ
 samples=[]
 def add(cat,frame):
  for x in frame.drop_duplicates(K).head(3).itertuples():samples.append({'category':cat,'game_pk':int(x.game_pk),'at_bat_number':int(x.at_bat_number)})
 for cat,term in [('stolen_base','steals'),('caught_stealing','caught stealing'),('pickoff','picked off'),('wild_pitch','wild pitch'),('passed_ball','passed ball')]:add(cat,d[d.des.str.contains(term,case=False,na=False)])
 for cat,event in [('error','field_error'),('double_play','grounded_into_double_play'),('sac_fly','sac_fly'),('sac_bunt','sac_bunt'),('hbp','hit_by_pitch'),('ibb','intent_walk'),('truncated','truncated_pa')]:add(cat,d[d.events.eq(event)])
 add('terminal_event_missing',last[last.events.isna()].reset_index())
 add('pitcher_change',a[a.multi_pitcher_pa.eq(1)].reset_index());add('batter_change',a[a.multi_batter_pa.eq(1)].reset_index())
 samples += [{'category':'required_steal','game_pk':823244,'at_bat_number':42},{'category':'required_wild_pitch','game_pk':823244,'at_bat_number':73}]
 save(pd.DataFrame(samples),'sample_selection.csv')
 # Review lists includes PA gaps, score discontinuities, special groups; no synthetic raw PA rows
 q=a.reset_index();gaps=q.groupby('game_pk').at_bat_number.diff();save(q.loc[gaps.gt(1),K+['game_date']].assign(missing_count=gaps[gaps.gt(1)]-1),'pa_number_gaps.csv')
 prevpost=d.groupby('game_pk')[['post_home_score','post_away_score','at_bat_number','pitch_number']].shift(1)
 boundary=prevpost.at_bat_number.notna()&d.at_bat_number.ne(prevpost.at_bat_number)&(d.home_score.ne(prevpost.post_home_score)|d.away_score.ne(prevpost.post_away_score))
 boundary_df=d.loc[boundary,K+['game_date','pitch_number','home_score','away_score']].copy()
 for c in prevpost:boundary_df['previous_'+c]=prevpost.loc[boundary,c]
 save(boundary_df,'between_pa_score_discontinuities.csv')
 a['boundary_score_discontinuity_before']=a.index.isin(pd.MultiIndex.from_frame(boundary_df[K])).astype(int)
 q=a.reset_index()
 review=q[q.boundary_score_discontinuity_before.eq(1)|q.pa_completed.ne(1)|q.multi_pitcher_pa.eq(1)|q.multi_batter_pa.eq(1)|q.within_pa_state_changes.gt(0)].copy()
 save(review[K+['game_date','pa_status','multi_pitcher_pa','multi_batter_pa','within_pa_state_changes','boundary_score_discontinuity_before']],'pbp_review_pas.csv')
 review_games=set(review.game_pk.astype(int))|set(q.loc[gaps.gt(1),'game_pk'].astype(int))
 save(pd.DataFrame({'game_pk':sorted(review_games)}),'pbp_review_games.csv')
 games=set(x['game_pk'] for x in samples)
 if args.fetch_games_file:games.update(pd.read_csv(args.fetch_games_file).game_pk.astype(int))
 opener=CACHE/'823244.json'
 if not opener.exists():jwrite(json.loads((INPUT/'mlb_feed_823244.json').read_text())['liveData']['plays'],opener)
 failed={};last_request=0
 if args.fetch_samples or args.fetch_games_file:
  for i,pk in enumerate(sorted(games)):
   path=CACHE/f'{pk}.json'
   if path.exists():continue
   for attempt in range(4):
    time.sleep(max(0,3-(time.monotonic()-last_request)))
    try:
     url=f'https://statsapi.mlb.com/api/v1/game/{pk}/playByPlay'
     with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as f:payload=json.load(f)
     if not payload.get('allPlays'):raise ValueError('empty allPlays')
     jwrite(payload,path);print(f'PBP {i+1}/{len(games)}: {pk}',flush=True);break
    except Exception as ex:
     if attempt==3:failed[str(pk)]=str(ex)
     else:time.sleep(3*2**attempt)
    finally:last_request=time.monotonic()
 jwrite(failed,ROOT/'pbp_failed_games.json')
 # PBPで確認できる終点だけを補完。rawの開始状態・結果・スコアは変更しない
 official=[];conflicts=[];pbp_no_raw=[]
 for path in sorted(CACHE.glob('*.json')):
  pk=int(path.stem);payload=json.loads(path.read_text())
  for play in payload['allPlays']:
   pa=int(play['atBatIndex'])+1;key=(pk,pa)
   if key not in a.index:pbp_no_raw.append({'game_pk':pk,'at_bat_number':pa,'events':play.get('result',{}).get('eventType')});continue
   z=a.loc[key];pr=play.get('result',{});about=play['about'];mu=play['matchup'];cts=play['count'];pbpe=play.get('playEvents',[])
   identity=(about['inning']==z.inning and ('Top' if about['isTopInning'] else 'Bot')==z.inning_topbot and mu['batter']['id'] in (z.batter_start,z.batter_end) and mu['pitcher']['id'] in (z.pitcher_start,z.pitcher_end))
   a.loc[key,'pbp_available']=1;a.loc[key,'official_event']=pr.get('eventType');a.loc[key,'official_play_complete']=int(about.get('isComplete',False));a.loc[key,'official_outs_after']=cts.get('outs')
   scoreok=pr.get('homeScore')==z.home_score_after and pr.get('awayScore')==z.away_score_after
   a.loc[key,'official_score_matches']=int(scoreok)
   eventok=pr.get('eventType')==z.events
   compatible=eventok or (z.pa_status!='completed' and etype(pr.get('eventType','')) in ['caught_stealing','pickoff'])
   if identity and scoreok and compatible:
    a.loc[key,'pbp_terminal_matches']=int(eventok);a.loc[key,'outs_after']=cts.get('outs');a.loc[key,'outs_added_in_pa']=cts.get('outs')-z.outs_before
    for b,label in zip(BASE,['postOnFirst','postOnSecond','postOnThird']):a.loc[key,b+'_after']=mu.get(label,{}).get('id',np.nan)
    a.loc[key,'runner_state_after']=rs(a.loc[key],'_after');a.loc[key,'end_state_known']=1;a.loc[key,'end_state_source']='mlb_pbp_matchup_post_and_count'
   if not (identity and scoreok and eventok):conflicts.append({'game_pk':pk,'at_bat_number':pa,'identity_matches':identity,'score_matches':scoreok,'statcast_event':z.events,'pbp_event':pr.get('eventType')})
   if not identity:continue
   # PBPイベントの順序はplayEvents.index。StatcastとはpitchNumberで対応確認
   pitch_e=[v for v in pbpe if v.get('isPitch') and v.get('type')=='pitch']
   exact_numbers=[v.get('pitchNumber') for v in pitch_e]==list(range(int(z.first_pitch_number),int(z.last_pitch_number)+1))
   idx_to_num={v['index']:v['pitchNumber'] for v in pitch_e}
   # 原因が明示されたaction/runner記録のみ追加。複数runnerはJSON配列で保持
   runners=play.get('runners',[])
   for v in pbpe:
    idx=v['index'];details=v.get('details',{});code=details.get('eventType','');mov=[m for m in runners if m.get('details',{}).get('playIndex')==idx]
    codes=[code]+[m.get('details',{}).get('eventType','') for m in mov]
    kinds=list(dict.fromkeys(etype(c) for c in codes if etype(c)))
    # 投球中の通常結果はPA表にあり、特殊イベントだけイベント表へ
    for kind in kinds:
     if kind=='batter_change' and v.get('position',{}).get('code')!='11':
      continue  # pinch-runner/other offensive substitution is not automatically a batter change
     prior=[(k,n) for k,n in idx_to_num.items() if k<=idx];pn=max(prior)[1] if prior else 0
     later=[(k,n) for k,n in idx_to_num.items() if k>idx];nextpn=min(later)[1] if later else None
     matching=[m for m in mov if etype(m.get('details',{}).get('eventType',''))==kind]
     ids=list(dict.fromkeys(m.get('details',{}).get('runner',{}).get('id') for m in matching if m.get('details',{}).get('runner',{}).get('id')))
     record={**{c:z[c] for c in ['game_date','inning','inning_topbot']},'game_pk':pk,'at_bat_number':pa,'pitch_number':pn if exact_numbers else np.nan,'from_pitch_number':pn if exact_numbers else np.nan,'interval_to_pitch_number':nextpn if exact_numbers else np.nan,'event_type':kind,'batter':z.batter_start if not z.multi_batter_pa else np.nan,'pitcher':z.pitcher_start if not z.multi_pitcher_pa else np.nan,'runner_id':ids[0] if len(ids)==1 else np.nan,'source':'mlb_play_by_play','confidence':'official_event_identity_verified','event_scope':'official_event','is_observation_only':0,'event_time_utc':v.get('startTime'),'order_basis':'mlb_play_event_index','pbp_event_index':idx,'description':details.get('description'),'official_event_type':code or '|'.join(codes),'runner_movements_json':json.dumps(matching,ensure_ascii=False),'state_source':'unknown','_order':pn+0.1+idx*.0001 if exact_numbers else np.nan}
     # actionのouts/scoreは直接値。前状態や走者全体は推測しない
     record['outs_after']=v.get('count',{}).get('outs');record['home_score_after']=details.get('homeScore');record['away_score_after']=details.get('awayScore')
     record['outs_before']=np.nan;record['home_score_before']=np.nan;record['away_score_before']=np.nan
     record['runner_state_before']=None;record['runner_state_after']=None
     # 前後snapshot区間とリンク（同じPA内・pitch番号対応が一致するときのみ）
     oi=obs.index[obs.game_pk.eq(pk)&obs.at_bat_number.eq(pa)&obs.from_pitch_number.eq(pn)&obs.pitch_number.eq(nextpn)] if exact_numbers and nextpn else []
     for oi0 in oi:
      old=obs.at[oi0,'cause_candidate_pbp_indexes'];obs.at[oi0,'cause_candidate_pbp_indexes']=str(old)+';'+str(idx)
     # 特定runnerの進塁元・先だけは公式移動情報を保存
     if len(matching)==1:
      record['runner_from_base']=matching[0]['movement'].get('start');record['runner_to_base']=matching[0]['movement'].get('end')
     official.append(record)
 # 1つの公式イベントで前後の全状態変化を説明できる区間だけ統合。
 # それ以外は観測区間と公式イベントを別の証拠行として保持。
 merged_official=set()
 for oi,row in obs.iterrows():
  candidates=[(i,v) for i,v in enumerate(official) if v['game_pk']==row.game_pk and v['at_bat_number']==row.at_bat_number and v.get('from_pitch_number')==row.from_pitch_number and v.get('interval_to_pitch_number')==row.pitch_number]
  if len(candidates)!=1:continue
  i,v=candidates[0];moves=json.loads(v.get('runner_movements_json','[]'));kind=v['event_type']
  if kind not in ['stolen_base','caught_stealing','pickoff','wild_pitch','passed_ball','balk','runner_advance'] or not moves:continue
  if any(f in row.changed_fields.split('|') for f in ['pitcher','batter']):continue
  state={b:row[b+'_before'] for b in BASE};outnum=row.outs_before
  for m in moves:
   rid=m['details']['runner']['id']
   for b in BASE:
    if pd.notna(state[b]) and state[b]==rid:state[b]=np.nan
  destmap={'1B':'on_1b','2B':'on_2b','3B':'on_3b'}
  for m in moves:
   movement=m['movement'];dest=movement.get('end')
   if not movement.get('isOut') and dest in destmap:state[destmap[dest]]=m['details']['runner']['id']
   if movement.get('outNumber') is not None:outnum=max(outnum,movement['outNumber'])
  equal=lambda x,y: (pd.isna(x) and pd.isna(y)) or x==y
  if not all(equal(state[b],row[b+'_after']) for b in BASE) or not equal(outnum,row.outs_after):continue
  if any(pd.isna(v.get(c+'_after')) or v[c+'_after']!=row[c+'_after'] for c in ['home_score','away_score']):continue
  obs.at[oi,'event_type']=kind;obs.at[oi,'source']='statcast_state_difference+mlb_play_by_play';obs.at[oi,'confidence']='official_cause_and_observed_interval_verified';obs.at[oi,'is_observation_only']=0
  obs.at[oi,'event_time_utc']=v.get('event_time_utc');obs.at[oi,'pbp_event_index']=v['pbp_event_index']
  obs.at[oi,'description']=v.get('description');obs.at[oi,'runner_movements_json']=v.get('runner_movements_json');obs.at[oi,'runner_id']=v.get('runner_id');obs.at[oi,'event_scope']='verified_cause_observed_interval'
  merged_official.add(i)
 official=[v for i,v in enumerate(official) if i not in merged_official]
 # 観測区間行と公式イベント行は異なる証拠。両者の単純加算は禁止
 ev=pd.concat([obs,pd.DataFrame(official)],ignore_index=True)
 ev=ev.sort_values(['game_date']+K+['_order','pbp_event_index'],na_position='last',kind='stable')
 ev['event_order']=ev.groupby(K,sort=False).cumcount()+1
 ev['event_id']=[f'{int(g)}:{int(pa)}:{int(n)}' for g,pa,n in ev[['game_pk','at_bat_number','event_order']].itertuples(index=False,name=None)]
 ev['global_within_pa_order_verified']=0
 ev=ev.drop(columns=['_order'])
 # raw外のPBP打席は別表で残す（元のPAグループに勝手に混ぜない）
 save(pd.DataFrame(pbp_no_raw,columns=K+['events']),'pbp_plays_without_raw.csv');save(pd.DataFrame(conflicts),'pbp_statcast_conflicts.csv')
 a['needs_event_completion']=(a.boundary_score_discontinuity_before.eq(1)|a.within_pa_state_changes.gt(0)|a.pa_completed.eq(0)|a.multi_pitcher_pa.eq(1)|a.multi_batter_pa.eq(1)).astype(int)
 a['full_SHY_ready']=0
 save(a.reset_index(),'research_pa_2026.csv');save(ev,'pa_events_2026.csv')
 # サンプルには3表を横断して保存
 for category in ['stolen_base','caught_stealing','pickoff','wild_pitch','passed_ball']:
  existing={(x['game_pk'],x['at_bat_number']) for x in samples if x['category']==category}
  for row in ev[ev.event_type.eq(category)&ev.source.str.contains('mlb')].drop_duplicates(K).itertuples():
   if len(existing)>=3:break
   key=(int(row.game_pk),int(row.at_bat_number))
   if key not in existing:samples.append({'category':category,'game_pk':key[0],'at_bat_number':key[1]});existing.add(key)
 sel=pd.DataFrame(samples);save(sel,'sample_selection.csv');keys=set(map(tuple,sel[K].values.tolist()))
 save(d[d[K].apply(tuple,axis=1).isin(keys)],'sample_raw_pitches.csv')
 save(a.reset_index().merge(sel,on=K),'sample_research_pa.csv');save(ev.merge(sel,on=K),'sample_pa_events.csv')
 # 生成物を再読込し、全PAをrawと照合（欠損は欠損として比較）
 built=pd.read_csv(ROOT/'research_pa_2026.csv',low_memory=False,dtype={'runner_state_before':'string','runner_state_after':'string'}).set_index(K)
 eq=lambda x,y:bool((x.eq(y)|(x.isna()&y.isna())).all())
 checks={}
 for c in ['outs_when_up']+BASE+['home_score','away_score','bat_score','fld_score','home_win_exp','bat_win_exp','bat_score_diff']:
  checks['start_'+c]=eq(built[mapping.get(c,c+'_before')],first[c])
 for c in ['home_score','away_score','bat_score','fld_score']:checks['end_'+c]=eq(built[c+'_after'],last['post_'+c])
 checks['pitches_in_pa']=eq(built.pitches_in_pa,gr.size());checks['runs_scored']=eq(built.runs_scored_in_pa,built.bat_score_after-built.bat_score_before)
 checks['events']=eq(built.events,last.events);checks['no_raw_change']=sha(RAW)==digest
 checks['pa_unique']=not built.index.duplicated().any();checks['completed_event_present']=not built.loc[built.pa_completed.eq(1),'events'].isna().any()
 er=pd.read_csv(ROOT/'pa_events_2026.csv');checks['no_orphan_event']=bool(pd.MultiIndex.from_frame(er[K]).isin(built.index).all())
 recorded=er[er.source.str.contains('statcast_state_difference')]
 expected_intervals=set(zip(d.loc[mask,'game_pk'],d.loc[mask,'at_bat_number'],d.loc[mask,'pitch_number']))
 checks['all_observed_transitions_preserved']=set(zip(recorded.game_pk,recorded.at_bat_number,recorded.pitch_number))==expected_intervals and len(recorded)==len(expected_intervals)
 checks['end_outs_official_match']=eq(built.loc[built.end_state_known.eq(1),'outs_after'],built.loc[built.end_state_known.eq(1),'official_outs_after'])
 checks['outs_delta_known']=eq(built.loc[built.end_state_known.eq(1),'outs_added_in_pa'],built.loc[built.end_state_known.eq(1),'outs_after']-built.loc[built.end_state_known.eq(1),'outs_before'])
 assert all(checks.values()),checks
 stats={'input_path':str(RAW),'input_sha256':digest,'raw_rows':len(d),'raw_games':d.game_pk.nunique(),'pa_rows':len(built),'pa_key_duplicates':int(built.index.duplicated().sum()),'status':built.pa_status.value_counts().to_dict(),'multi_pitcher':int(built.multi_pitcher_pa.sum()),'multi_batter':int(built.multi_batter_pa.sum()),'events':built.events.fillna('(missing)').value_counts().to_dict(),'inning':built.inning.value_counts().sort_index().to_dict(),'checks':checks,'start_missing_pct':(built[[c for c in built if c.endswith('_before')]].isna().mean()*100).to_dict(),'end_missing_pct':(built[[c for c in built if c.endswith('_after')]].isna().mean()*100).to_dict(),'end_state_known':int(built.end_state_known.sum()),'pbp_games_cached':len(list(CACHE.glob('*.json'))),'pbp_conflicts':len(conflicts),'pbp_without_raw':len(pbp_no_raw),'event_rows':len(er),'event_type':er.event_type.value_counts().to_dict(),'event_source':er.source.value_counts().to_dict(),'event_confidence':er.confidence.value_counts().to_dict(),'unknown_observation_rows':int(er.event_type.eq('unknown_state_change').sum()),'boundary_score_discontinuities':len(boundary_df),'review_games':len(review_games),'orphan_events':int((~pd.MultiIndex.from_frame(er[K]).isin(built.index)).sum()),'pbp_failures':failed}
 jwrite(stats,ROOT/'audit_metrics.json');print(json.dumps({k:v for k,v in stats.items() if k not in ['start_missing_pct','end_missing_pct','events','inning']},ensure_ascii=False,default=str),flush=True)
if __name__=='__main__':main()
