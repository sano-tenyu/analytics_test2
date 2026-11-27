"""Read-only public MLB enrichment; sequential requests >=2s start spacing, cached per game."""
from pathlib import Path
import json,time,os
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import pandas as pd
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'pbp_cache'
CACHE=ROOT/'pbp_cache';CACHE.mkdir(exist_ok=True)
def write(obj,path):
 tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False));tmp.replace(path)
def valid(path):
 if not path.exists():return False
 try:return bool(json.loads(path.read_text()).get('allPlays'))
 except (ValueError,OSError):return False
if __name__=='__main__':
 targets=pd.read_csv(ROOT/'target_games.csv').game_pk.astype(int).tolist();fail={};last=0;done=0;reused=0
 for i,pk in enumerate(targets):
  if valid(OLD/f'{pk}.json') or valid(CACHE/f'{pk}.json'):
   reused+=1;done+=1;continue
  path=CACHE/f'{pk}.json';url=f'https://statsapi.mlb.com/api/v1/game/{pk}/playByPlay'
  for attempt in range(4):
   time.sleep(max(0,2-(time.monotonic()-last)));last=time.monotonic()
   try:
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as f:x=json.load(f)
    if not x.get('allPlays'):raise ValueError('No allPlays returned')
    write(x,path);done+=1;break
   except Exception as ex:
    if attempt==3 or isinstance(ex,HTTPError) and ex.code in [400,401,403,404]:fail[str(pk)]=str(ex);break
    delay=3*2**attempt
    if isinstance(ex,HTTPError):
     retry=ex.headers.get('Retry-After','');delay=max(delay,int(retry)) if retry.isdigit() else delay
    time.sleep(delay)
  status={'attempted':i+1,'total':len(targets),'available':done,'reused':reused,'failed':fail,'updated_utc':datetime.now(timezone.utc).isoformat()}
  write(status,ROOT/'fetch_progress.json')
  if (i+1)%10==0 or i+1==len(targets):print(json.dumps(status,ensure_ascii=False),flush=True)
 write(fail,ROOT/'fetch_failures.json')
 print('finished',done,'available',len(fail),'failed',flush=True)
