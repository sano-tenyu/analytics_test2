"""Export explicit, replayable K-N3 opportunity links and transition denominators."""
from pathlib import Path
import sys

import pandas as pd

from phase_kn3_data import CLOCKS, HORIZONS, lookup, save, target_index
from phase_kn3_relationships import next_on_opposite_side


def export(out):
    columns=['game_pk','at_bat_number','block','game_ordinal','half_inning_index','half_inning_pa_index',
             'batting_team','fielding_team','pitcher_stint','batter_start','pitcher_start','outs_after',
             'home_score_after','away_score_after','eligible','origin_ok','unknown_edge','T03_U5','T04_U5']
    f=pd.read_csv(out/'PA_clocks.csv.gz',usecols=columns)
    f['half_id']=f.groupby(['game_pk','half_inning_index'],sort=False).ngroup()
    f['half_first']=f.groupby('half_id',sort=False).cumcount().eq(0)
    f['gap_epoch']=f.unknown_edge.astype(int).groupby(f.game_pk,sort=False).cumsum()
    links=f[['game_pk','at_bat_number','block']].copy()
    for clock in CLOCKS:
        for h in HORIZONS:
            index=target_index(f,clock,h)
            links[f'{clock}_h{h}_pa']=lookup(f,index,'at_bat_number').astype('Int64')
    if not links.filter(regex='T03').rename(columns=lambda x:x.replace('T03','T04')).equals(links.filter(regex='T04')):
        raise ValueError('T03 and oriented T04 should refer to the same defensive plays.')
    i=next_on_opposite_side(f).where(f.outs_after.eq(3))
    links['T08_next_half_pa']=lookup(f,i,'at_bat_number').astype('Int64')
    links['next_same_offense_opposing_PA']=((target_index(f,'T03',1)-f.index.to_numpy())-1).astype('Int64')
    links['opposition_or_own_PA_until_next_half']=((i-f.index.to_numpy())-1).astype('Int64')
    # Populate official change flags exactly at the source PA and keep all detailed IDs in the event ledger.
    sub=pd.read_csv(out/'pitcher_change_ledger.csv.gz',usecols=['game_pk','at_bat_number','usable','mid','block','event_id'])
    start=sub[sub.usable&~sub.mid].groupby(['game_pk','at_bat_number']).event_id.count()
    links['T07_aligned_before_PA_changes']=pd.MultiIndex.from_frame(links[['game_pk','at_bat_number']]).map(start).fillna(0).astype(int)
    mid=sub[sub.usable&sub.mid].groupby(['game_pk','at_bat_number']).event_id.count()
    links['T07_aligned_mid_PA_changes']=pd.MultiIndex.from_frame(links[['game_pk','at_bat_number']]).map(mid).fillna(0).astype(int)
    links.to_csv(out/'opportunity_links.csv.gz',index=False,compression={'method':'gzip','mtime':0},mode='x')
    usable=f.origin_ok&f.block.ge(3)&f.outs_after.eq(3)
    rows=[]
    for hname in ['T03','T04']:
        seen=usable&i.notna()
        has=seen&f[hname+'_U5'].notna()
        eligible=has&lookup(f,i,'eligible').eq(True)
        rows.append(dict(clock='T08',exposure_clock=hname,part='B3–B5',origins=int(usable.sum()),
                         next_half_pa=int(seen.sum()),complete_history=int(has.sum()),eligible_result=int(eligible.sum()),
                         games=f.loc[eligible,'game_pk'].nunique(),batters=lookup(f,i,'batter_start')[eligible].nunique(),
                         pitchers=lookup(f,i,'pitcher_start')[eligible].nunique()))
    rows.append(dict(clock='T07',exposure_clock='official pre-PA change',part='B3–B5',
                     origins=int((sub.usable&~sub.mid&sub.block.ge(3)).sum())))
    rows.append(dict(clock='T07',exposure_clock='official mid-PA change',part='B3–B5',
                     origins=int((sub.usable&sub.mid&sub.block.ge(3)).sum())))
    save(out,'transition_opportunities',rows)


if __name__=='__main__':
    export(Path(sys.argv[1]))
