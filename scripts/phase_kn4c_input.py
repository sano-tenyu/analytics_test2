"""Open only literal, versioned training inputs and record actual reads."""
import csv
from datetime import datetime, timezone
import hashlib
from pathlib import Path

import pandas as pd

from phase_kn2_input import FILES, KEY, build

K2='output/phase_k_n2_exploration_run01'
K3='output/phase_k_n3_game_clocks_run01'
K4='output/phase_k_n4_event_origin_run01'
PRED=['game_pk','at_bat_number','game_date','block','U','p_start','U_mean5','p_runs_M2']
PITCH=KEY+['pitch_number','pitcher','batter','type','description','zone','plate_x','plate_z','sz_top','sz_bot']
EVENT=KEY+['event_id','event_order','event_type','pitcher_id','batter_id','confirmed_flag','pitch_number','is_pitch',
           'outs_before','outs_after','runner_state_before','runner_state_after',
           'home_score_before','home_score_after','away_score_before','away_score_after']
TRAIN_COUNT=1705
BLOCKS=((338,25801),(331,25002),(348,26519),(338,25595),(350,26372))


def hash_file(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def timestamps():
    return datetime.now(timezone.utc).isoformat()


class Access:
    def __init__(self,allowed,log,known_games=None):
        self.allowed=allowed
        self.log=Path(log)
        self.known_games=known_games
        with self.log.open('x',newline='') as f:
            csv.writer(f).writerow(['utc','decision','input_id','path','version','partition','rows','games','sha256','columns'])

    def entry(self,r):
        with self.log.open('a',newline='') as f:
            csv.writer(f).writerow([timestamps(),*r])

    def read(self,key):
        # An unregistered key is rejected before a Path is constructed or opened.
        if key not in self.allowed:
            self.entry(['denied',key,'','','',0,0,'',''])
            raise PermissionError(f'Unregistered input: {key}')
        path,identity,version,columns,digest,count=self.allowed[key]
        expected=identity.resolve()
        if path.absolute()!=expected or path.is_symlink() or any(token in path.name.lower() for token in ('final','validation','test')):
            self.entry(['denied',key,str(path),version,'train',0,0,'',''])
            raise PermissionError(path)
        if any('speed' in c.lower() or 'velocity' in c.lower() for c in columns):
            raise PermissionError('Pitch velocity or speed is not permitted.')
        if hash_file(path)!=digest:
            raise ValueError(f'Digest mismatch {key}')
        table=pd.read_csv(path,usecols=columns,low_memory=False)
        ids=set(table.game_pk)
        if len(table)!=count or (self.known_games is not None and ids!=self.known_games):
            raise ValueError(f'Training scope mismatch {key}')
        self.entry(['read',key,str(path),version,'train',len(table),len(ids),digest,' '.join(columns)])
        return table


def lookup_manifest(path):
    items=pd.read_csv(path,usecols=['path','sha256'])
    return items.set_index('path').sha256.to_dict()


def read_training(repo,out):
    base=(repo/K4).resolve(strict=True).parent
    p2=(repo/K2).resolve(strict=True)
    p3=(repo/K3).resolve(strict=True)
    m2=lookup_manifest(p2/'artifact_manifest.csv')
    m3=lookup_manifest(p3/'artifact_manifest.csv')
    allowed={}
    for name,(version,table,digest,n,columns) in FILES.items():
        p=base/version/'input_partitions'/('table_'+table)/'train.csv'
        allowed[name]=(p,p,version,columns.split(),digest,n)
    for name,root,manifest,rel,filename,cols,count in [
        ('saved_p',p2,m2,K2,'forward_predictions.csv.gz',PRED,129289),
        ('pitch_qc',p3,m3,K3,'physical_pitch_timeline.csv.gz',PITCH,500792),
        ('event_qc',p3,m3,K3,'official_event_timeline.csv.gz',EVENT,202465),
    ]:
        p=root/filename
        allowed[name]=(p,p,rel,cols,manifest[rel+'/'+filename],count)
    access=Access(allowed,out/'input_access_log.csv')
    seq=access.read('seq')
    train=seq[['game_pk','game_date']].drop_duplicates()
    if len(train)!=TRAIN_COUNT or not train.game_pk.is_unique or not train.game_date.str.startswith('2026-').all() or seq.duplicated(KEY).any():
        raise ValueError('Expected unique sealed 2026 game/date and PA sets')
    access.known_games=set(train.game_pk)
    tables={'seq':seq}
    tables.update({name:access.read(name) for name in FILES if name!='seq'})
    f=build(train,tables,out)
    sizes=f.groupby('block').agg(games=('game_pk','nunique'),pa=('at_bat_number','size'),
                                first=('game_date','min'),last=('game_date','max')).reset_index()
    if list(zip(sizes.games,sizes.pa))!=list(BLOCKS) or f.groupby('game_pk').block.nunique().max()!=1 or f.groupby('game_date').block.nunique().max()!=1:
        raise ValueError('Fixed blocks are not disjoint and equal to the approved contract')
    sizes.to_csv(out/'trial_split_audit.csv',index=False,mode='x')
    past=access.read('saved_p')
    f=f.merge(past,on=KEY+['game_date','block'],how='left',validate='one_to_one',indicator=True)
    if not f.pop('_merge').eq('both').all():
        raise ValueError('Forecast row/date/block mismatch')
    pitch=access.read('pitch_qc')
    event=access.read('event_qc')
    return f,pitch,event
