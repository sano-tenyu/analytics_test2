"""Fetch only game-day player primary positions for games with cached play-by-play."""
from pathlib import Path
import argparse,gzip,json,time,threading,concurrent.futures
from urllib.request import urlopen,Request
ap=argparse.ArgumentParser();ap.add_argument('--data-root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
B=a.data_root/'research_pa_2026_build';C=a.output/'official_cache';C.mkdir(exist_ok=True)
games=sorted({p.stem for pat in ['pbp_cache/*.json','quality_checked_20261127/pbp_cache/*.json'] for p in B.glob(pat)})
lock=threading.Lock();next_time=0
def fetch(g):
 global next_time
 path=C/f'{g}_players.json.gz'
 if path.exists():return g,'cached'
 url=f'https://statsapi.mlb.com/api/v1.1/game/{g}/feed/live?fields=gameData,players,id,primaryPosition,code,name,type,abbreviation'
 for attempt in range(4):
  with lock:
   delay=max(0,next_time-time.monotonic());next_time=max(next_time,time.monotonic())+1.5
  time.sleep(delay)
  try:
   with urlopen(Request(url,headers={'User-Agent':'MLB-research-quality-audit/1.0'}),timeout=90) as f:j=json.load(f)
   assert j.get('gameData',{}).get('players')
   tmp=path.with_suffix('.tmp')
   with gzip.open(tmp,'wt') as f:json.dump(j,f)
   tmp.replace(path);return g,'downloaded'
  except Exception as e:
   if attempt==3:return g,str(e)
   time.sleep(3*2**attempt)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for i,x in enumerate(pool.map(fetch,games),1):
  if i%50==0:print(i,'/',len(games),x,flush=True)
