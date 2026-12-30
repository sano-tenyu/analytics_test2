"""Download only the four licensed Retrosheet annual bundles; validate before promoting."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import time
import urllib.error
import urllib.request
import zipfile

YEARS = (2022,2023,2024,2025)

def digest(path):
    sha=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024**2),b''):
            sha.update(chunk)
    return sha.hexdigest()

def validate(path, kind="csvs"):
    with zipfile.ZipFile(path) as archive:
        names={Path(name).name for name in archive.namelist()}
        year=path.name[:4]
        required={f'{year}{name}.csv' for name in ('gameinfo','plays','pitching','teamstats')}
        payload_ok=(required <= names if kind=="csvs" else any(name.startswith(year) and name.upper().endswith(('.EVA','.EVN','.EVR')) for name in names))
        if not payload_ok or archive.testzip() is not None:
            raise ValueError('Incomplete archive or missing required tables')

def acquire(root,year,kind="csvs"):
    if year not in YEARS:
        raise ValueError('Year outside scope')
    raw=root/'raw'
    raw.mkdir(parents=True,exist_ok=True,mode=0o700)
    target=raw/f'{year}{kind}.zip'
    journal=raw/'acquisition.jsonl'
    partial=raw/f'{year}{kind}.part'
    def record(**row):
        with journal.open('a') as handle:
            handle.write(json.dumps(dict(year=year,kind=kind,at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),**row))+'\n')
    if target.exists():
        validate(target,kind)
        if not journal.exists():
            raise ValueError('Existing archive lacks acquisition journal')
        seals=[json.loads(line) for line in journal.read_text().splitlines()]
        if not any(s.get('year')==year and s.get('status')=='ok' and s.get('sha256')==digest(target) for s in seals):
            raise ValueError('Existing archive does not match a recorded seal')
        return
    url=(f'https://www.retrosheet.org/downloads/{year}/{year}csvs.zip' if kind=='csvs' else f'https://www.retrosheet.org/events/{year}eve.zip')
    for attempt in range(1,4):
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'Baseball Research Archive (annual bundles)'})
            with urllib.request.urlopen(request,timeout=45) as response, partial.open('wb') as stream:
                if response.geturl()!=url: raise ValueError('Unexpected redirect')
                expected=response.headers.get('Content-Length')
                response_tag=response.headers.get('Last-Modified') or ''
                shutil.copyfileobj(response,stream,1024**2)
            if expected is not None and partial.stat().st_size!=int(expected):
                raise ValueError('Incomplete transfer')
            validate(partial,kind)
            checksum=digest(partial)
            # Atomic promotion without replacing an existing file.
            import os
            os.link(partial,target)
            partial.unlink()
            record(status='ok',url=url,attempt=attempt,bytes=target.stat().st_size,sha256=checksum,last_modified=response_tag)
            time.sleep(2)
            return
        except (OSError,ValueError,zipfile.BadZipFile) as error:
            record(status='error',url=url,attempt=attempt,error=type(error).__name__+': '+str(error))
            if isinstance(error,urllib.error.HTTPError) and error.code in {401,403,429}:
                raise
            if attempt==3:raise
            time.sleep(3*attempt)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('years',type=int,nargs='+',choices=YEARS)
    parser.add_argument("--kind",choices=["csvs","eve"],default="csvs")
    args=parser.parse_args()
    for year in args.years:
        acquire(args.root,year,args.kind)
