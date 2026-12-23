import csv,hashlib,json,time,urllib.request,urllib.parse,subprocess
from pathlib import Path
import pandas as pd
root=Path.cwd()
assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='development_14'
old=root/'output/phase_k_r3_2_comprehensive_review_20261218'
base=(root/'output/phase_k_r3_1_pitcher_appearance_dataset_20261218_r2').resolve().parent
out=base/'phase_k_r3_2_r_reconstruction_20261219'
out.mkdir(exist_ok=True)
link=root/'output'/out.name
if not link.exists():link.symlink_to(out,target_is_directory=True)
for n in ['01_preflight','02_venue_repair','03_batters_faced_repair','04_appearance_repair','06_metric_recalculation','07_shy_reconstruction','08_observation_audit','09_pitcher_hypotheses','10_literature_vector_preparation','11_impact_analysis','12_model_reassessment','13_final_audit']:
 (out/n).mkdir(exist_ok=True)
split=pd.read_csv(base/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split','game_date'])
allowed=split[split.dataset_split.isin(['train','validation'])].copy()
assert allowed.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364}
prior=pd.read_csv(old/'venue_game_id_mapping.csv')
assert set(prior.game_pk)==set(allowed.game_pk)
cache=out/'02_venue_repair'
rows=[];errors=[]
ids=sorted(allowed.game_pk)
for i in range(0,len(ids),50):
 batch=ids[i:i+50]; path=cache/f'schedule_{i//50:02}.json'
 url='https://statsapi.mlb.com/api/v1/schedule?'+urllib.parse.urlencode({'gamePks':','.join(map(str,batch)),'fields':'dates,games,gamePk,venue,id,name,gameDate,gameType'})
 try:
  if path.exists(): payload=json.loads(path.read_text())
  else:
   for attempt in range(3):
    try:
     with urllib.request.urlopen(url,timeout=20) as response: payload=json.load(response)
     games=[g for d in payload['dates'] for g in d['games']]
     assert set(g['gamePk'] for g in games)<=set(batch)
     path.write_text(json.dumps(payload))
     break
    except Exception:
     if attempt==2:raise
     time.sleep(2**attempt)
   time.sleep(.3)
  for d in payload['dates']:
   for g in d['games']:
    assert g['gamePk'] in batch
    v=g.get('venue',{});rows.append({'game_pk':g['gamePk'],'venue_id':v.get('id'),'venue_name':v.get('name'),'source':url,'retrieved_at_utc':pd.Timestamp(path.stat().st_mtime,unit='s',tz='UTC').isoformat()})
 except Exception as exc: errors.append({'batch':i,'ids':','.join(map(str,batch)),'error':repr(exc)})
 if i%250==0: print('venue',i+len(batch),len(ids),flush=True)
v=pd.DataFrame(rows,columns=['game_pk','venue_id','venue_name','source','retrieved_at_utc'])
v.loc[v.game_pk.duplicated(keep=False)].to_csv(cache/'rescheduled_multiple_records.csv',index=False)
assert v.groupby('game_pk').venue_id.nunique().le(1).all()
assert v.groupby('game_pk').venue_name.nunique().le(1).all()
v=v.drop_duplicates('game_pk')
v=allowed.merge(v,on='game_pk',how='left',validate='one_to_one').merge(prior[['game_pk','venue_id']].rename(columns={'venue_id':'venue_id_old'}),on='game_pk',validate='one_to_one')
v['conflict']=v.venue_id.notna()&v.venue_id_old.notna()&v.venue_id.ne(v.venue_id_old)
assert not v.conflict.any()
v['venue_id']=v.venue_id.combine_first(v.venue_id_old)
v.to_csv(cache/'venue_reconstructed.csv',index=False)
pd.DataFrame(errors,columns=['batch','ids','error']).to_csv(cache/'errors.csv',index=False)
(out/'01_preflight/plan.json').write_text(json.dumps({'branch':'development_14','head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'allowed_games':ids,'source_split_sha256':hashlib.sha256((base/'metric_build_20261127/game_split_2026.csv').read_bytes()).hexdigest(),'stages':['official venue','event rebuild','appearance enrich','metrics and SHY','model reassessment','audit'],'final_games_read':0},indent=2))
print('VENUE',len(v),v.venue_id.notna().sum(),len(errors),flush=True)
