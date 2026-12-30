"""Extract explicitly recorded 'sub' rows from sealed Retrosheet event archives."""
import argparse
import csv
import io
import json
from pathlib import Path
import zipfile
import pandas as pd
from phase_kn1_acquire import YEARS,digest

SCHEMA=['gid','record_order','after_non_np_plays','inning_last_play','batting_flag_last_play',
        'player_id','team_flag','lineup_slot','position','kind']
def parse(stream, allowed):
    game=None
    order=played=0
    inning=side=''
    for row in csv.reader(stream):
        if not row:continue
        if row[0]=='id':
            game=row[1]; order=played=0; inning=side=''
            continue
        if game is None:continue
        order+=1
        if row[0]=='play':
            inning,side=row[1:3]
            if row[-1]!='NP':played+=1
        if row[0]=='sub' and game in allowed:
            if len(row)!=6: raise ValueError('Invalid substitution record')
            pos=int(row[5])
            kind={1:'pitching',11:'pinch_hitter',12:'pinch_runner'}.get(pos,'fielding_or_dh')
            yield [game,order,played,inning,side,row[1],row[3],row[4],pos,kind]

def build(root,year):
    if year not in YEARS: raise ValueError('Outside scope')
    path=root/'raw'/f'{year}eve.zip'
    if path.is_symlink() or path.resolve()!=root.resolve()/'raw'/path.name:
        raise ValueError('Unapproved path')
    records=[json.loads(x) for x in (root/'raw/acquisition.jsonl').read_text().splitlines()]
    fingerprint=digest(path)
    assert any(r.get('year')==year and r.get('kind')=='eve' and r.get('sha256')==fingerprint for r in records)
    allowed=set(pd.read_csv(root/'qa'/f'game_ledger_{year}.csv',usecols=['gid']).gid)
    rows=[];seen=set()
    with zipfile.ZipFile(path) as z:
        for n in sorted(z.namelist()):
            if not n.upper().endswith(('.EVA','.EVN','.EVR')):continue
            with z.open(n) as blob:
                stream=io.TextIOWrapper(blob,encoding='utf-8-sig',errors='strict',newline='')
                lines=stream.read().splitlines()
            ids={line.split(',',1)[1] for line in lines if line.startswith('id,')}
            assert not seen&ids
            seen|=ids
            rows.extend(parse(lines,allowed))
    declared=pd.DataFrame(rows,columns=SCHEMA)
    assert not declared.duplicated(['gid','record_order']).any()
    declared.to_csv(root/'build_restricted'/str(year)/'substitutions_recorded.csv.gz',index=False,compression='gzip',mode='x')
    counts=declared.kind.value_counts().to_dict()
    inferred=pd.read_csv(root/'build_restricted'/str(year)/'pitcher_change_proxy.csv.gz',usecols=['gid'])
    explicit=declared[declared.kind.eq('pitching')].groupby('gid').size()
    diff=inferred.groupby('gid').size().sub(explicit,fill_value=0)
    pd.DataFrame([dict(year=year,games=len(seen&allowed),missing_regular_games=len(allowed-seen),
        total=len(declared),pitching=counts.get('pitching',0),pinch_hitter=counts.get('pinch_hitter',0),
        pinch_runner=counts.get('pinch_runner',0),fielding_or_dh=counts.get('fielding_or_dh',0),
        games_pitching_count_discrepancy=int(diff.ne(0).sum()),source='Retrosheet sub original; same provider')]).to_csv(root/'qa'/f'substitutions_{year}.csv',index=False,mode='x')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('years',type=int,nargs='+',choices=YEARS)
    args=parser.parse_args()
    for year in args.years:build(args.root,year)
