"""Resumable official MLB supplementation with cached PBP reuse and bounded requests."""
from pathlib import Path
import argparse, concurrent.futures, gzip, json, threading, time
from urllib.request import Request,urlopen
import pandas as pd
ap=argparse.ArgumentParser();ap.add_argument('--data-root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--wait',type=float,default=.7);ap.add_argument('--limit',type=int)
args=ap.parse_args()
B=args.data_root/'research_pa_2026_build';O=args.output;C=O/'official_cache';C.mkdir(parents=True,exist_ok=True)
old={p.stem:p for pat in ['pbp_cache/*.json','quality_checked_20261127/pbp_cache/*.json'] for p in B.glob(pat)}
games=pd.read_csv(B/'metric_build_20261127/game_split_2026.csv').game_pk.tolist()
lock=threading.Lock();next_time=0
def fetch(pk):
 global next_time
 cached=old.get(str(pk));kind='boxscore' if cached else 'feed'
 path=C/f'{pk}_{kind}.json.gz'
 url=f'https://statsapi.mlb.com/api/v1/game/{pk}/boxscore' if cached else f'https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live'
 if path.exists():
  try:
   with gzip.open(path,'rt') as f:json.load(f)
   return dict(game_pk=pk,kind=kind,status='cached',path=str(path),pbp_path=str(cached or path),url=url)
  except (ValueError,OSError):pass
 for attempt in range(4):
  with lock:
   delay=max(0,next_time-time.monotonic());next_time=max(next_time,time.monotonic())+max(.5,args.wait)
  time.sleep(delay)
  try:
   with urlopen(Request(url,headers={'User-Agent':'MLB-research-quality-audit/1.0','Accept-Encoding':'identity'}),timeout=90) as response:payload=json.load(response)
   if (kind=='feed' and not payload.get('liveData',{}).get('plays',{}).get('allPlays')) or (kind=='boxscore' and 'teams' not in payload):raise ValueError('missing official records')
   temp=path.with_suffix('.tmp')
   with gzip.open(temp,'wt') as f:json.dump(payload,f,separators=(',',':'))
   temp.replace(path)
   return dict(game_pk=pk,kind=kind,status='downloaded',path=str(path),pbp_path=str(cached or path),url=url)
  except Exception as e:
   if attempt==3:return dict(game_pk=pk,kind=kind,status='failed',error=str(e),url=url)
   time.sleep(3*2**attempt)
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 for i,row in enumerate(pool.map(fetch,games[:args.limit]),1):
  rows.append(row)
  if i%25==0 or i==len(games[:args.limit]):
   pd.DataFrame(rows).to_csv(O/'official_game_data_manifest.csv',index=False)
   print(i,'/',len(games[:args.limit]),pd.Series([r['status'] for r in rows]).value_counts().to_dict(),flush=True)
pd.DataFrame(rows).to_csv(O/'official_game_data_manifest.csv',index=False)
