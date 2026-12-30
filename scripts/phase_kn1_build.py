"""Retrosheet-only construction. Design outputs contain no future outcomes."""
import argparse
import json
import os
from pathlib import Path
import re
import zipfile
import numpy as np
import pandas as pd
from phase_kn1_acquire import YEARS, digest

PLAY_FIELDS = ('gid pn inning top_bot vis_home batteam pitteam score_v score_h batter pitcher '
    'bathand pithand count pitches nump pa single double triple hr sh sf hbp walk iw k k_safe '
    'xi roe fc othout noout gdp othdp tp outs_pre outs_post br1_pre br2_pre br3_pre br1_post '
    'br2_post br3_post runs brout_b brout1 brout2 brout3 date gametype pbp event').split()
GAME_FIELDS='gid visteam hometeam site date number starttime timeofgame innings tiebreaker forfeit suspend gametype vruns hruns pbp season'.split()
PITCH_FIELDS='gid id team p_seq stattype p_bfp p_gs'.split()
TEAM_FIELDS='gid team vishome stattype b_pa b_r'.split()
PHYSICAL=set('BCFHIKLMOPQRSTUXY')
MARKERS=set('123+*>AVN')

def pitch_tokens(value, count):
    if not isinstance(value,str) or not value or pd.isna(count):
        return None
    tail=value.rsplit('.',1)[-1]
    codes=[token for token in tail if token in PHYSICAL]
    if not set(tail)<=PHYSICAL|MARKERS or len(codes)!=count:
        return None
    return codes

def ess(weights):
    return float(weights.sum()**2/(weights**2).sum()) if len(weights) and weights.sum()>0 else None

def support_table(origins):
    keys=['inning','top_bot','gap','outs_post','base','starter','pitch_band','bf_band']
    out=[]
    for hypothesis,data in origins.groupby('hypothesis',sort=True):
        for endpoint in ['h1','h3','h5','common']:
            valid=data[data[endpoint]].dropna(subset=keys)
            z=valid.groupby(keys+['arm']).size().unstack(fill_value=0).reindex(columns=['E','C'],fill_value=0)
            z=z[z.min(axis=1)>=2].reset_index()
            kept=valid.merge(z,on=keys,how='inner')
            denominator=(z.E+z.C).sum()
            for arm in ['E','C']:
                x=kept[kept.arm.eq(arm)]
                w=(x.E+x.C)/denominator/x[arm] if denominator else pd.Series(dtype=float)
                raw=data[data.arm.eq(arm)]
                out.append(dict(hypothesis=hypothesis,endpoint=endpoint,arm=arm,origin=len(raw),
                    observable=int(raw[endpoint].sum()),supported=len(x),cells=len(z),games=x.gid.nunique(),
                    people=x.pitcher.nunique(),both_arms_people=len(set(kept.loc[kept.arm.eq('E'),'pitcher'])&set(kept.loc[kept.arm.eq('C'),'pitcher'])),
                    ess=ess(w),max_weight=w.max() if len(w) else None,
                    player_max_share=w.groupby(x.pitcher).sum().max() if len(w) else None,
                    game_max_share=w.groupby(x.gid).sum().max() if len(w) else None))
    return pd.DataFrame(out)

def construct(root,year):
    if year not in YEARS:
        raise ValueError('Year outside approved data scope')
    raw=root/'raw'/f'{year}csvs.zip'
    if raw.is_symlink() or raw.resolve()!=root.resolve()/'raw'/raw.name or (root/'raw').is_symlink():
        raise ValueError('Linked input rejected')
    seals=[json.loads(line) for line in (root/'raw/acquisition.jsonl').read_text().splitlines()]
    if not any(r.get('year')==year and r.get('status')=='ok' and digest(raw)==r.get('sha256') for r in seals):
        raise ValueError('Archive seal not verified')
    def load(z,stem,fields):
        return pd.read_csv(z.open(f'{year}{stem}.csv'),usecols=fields,low_memory=False)
    with zipfile.ZipFile(raw) as z:
        all_games=load(z,'gameinfo',GAME_FIELDS)
        p=load(z,'plays',PLAY_FIELDS)
        box=load(z,'pitching',PITCH_FIELDS)
        team=load(z,'teamstats',TEAM_FIELDS)
    assert all_games.season.eq(year).all() and all_games.gid.is_unique
    games=all_games[all_games.gametype.eq('regular')].copy()
    gids=set(games.gid)
    assert set(p.loc[p.gametype.eq('regular'),'gid']) <= gids
    p=p[p.gametype.eq('regular')].copy()
    assert not p.duplicated(['gid','pn']).any()
    original_reversals=int(p.groupby('gid').pn.diff().le(0).sum())
    p=p.sort_values(['gid','pn']).reset_index(drop=True)
    assert p.top_bot.isin([0,1]).all() and p.vis_home.isin([0,1]).all()
    p['half']=(p.inning-1)*2+p.top_bot
    p['score_v_after']=p.score_v+p.runs*p.vis_home.eq(0)
    p['score_h_after']=p.score_h+p.runs*p.vis_home.eq(1)
    prev_game=p.groupby('gid',sort=False)
    prev_half=p.groupby(['gid','half'],sort=False)
    p['score_ok']=(prev_game.score_v_after.shift().eq(p.score_v)&prev_game.score_h_after.shift().eq(p.score_h))|prev_game.cumcount().eq(0)
    p['outs_ok']=p.outs_pre.between(0,2)&p.outs_post.between(0,3)&p.outs_post.ge(p.outs_pre)&(prev_half.outs_post.shift().eq(p.outs_pre)|prev_half.cumcount().eq(0)&p.outs_pre.eq(0))
    p['runners_ok']=True
    for i in [1,2,3]:
        before=p[f'br{i}_pre'].fillna('')
        after=prev_half[f'br{i}_post'].shift().fillna('')
        p['runners_ok'] &= before.eq(after)|prev_half.cumcount().eq(0)
    p['base']=sum(p[f'br{i}_post'].notna().astype(int)*2**(i-1) for i in [1,2,3])
    p['risp']=p[['br2_pre','br3_pre','br2_post','br3_post']].notna().any(axis=1)
    p['gap']=np.where(p.vis_home.eq(0),p.score_v_after-p.score_h_after,p.score_h_after-p.score_v_after)
    p['pa_index']=prev_half.pa.cumsum()-p.pa+1
    p['decoded']=p.pitches.fillna('').str.rsplit('.',n=1).str[-1].str.count('[BCFHIKLMOPQRSTUXY]')
    p['code_ok']=p.pitches.fillna('').str.rsplit('.',n=1).str[-1].str.fullmatch('[BCFHIKLMOPQRSTUXY123+*>AVN]*')
    p['pitch_verified_in_source']=p.nump.notna() & p.code_ok & p.nump.eq(p.decoded)
    defense=p.groupby(['gid','pitteam'],sort=False)
    changed=defense.pitcher.shift().ne(p.pitcher)
    p['appearance_order']=changed.groupby([p.gid,p.pitteam]).cumsum().astype(int)
    p['starter']=p.appearance_order.eq(1)
    appearance=['gid','pitteam','appearance_order']
    p['pitch_known']=p.nump.where(p.pitch_verified_in_source)
    p['pitch_load']=p.groupby(appearance).pitch_known.cumsum()
    ever_unknown=(~p.pitch_verified_in_source).groupby([p[k] for k in appearance]).cummax()
    p.loc[ever_unknown,'pitch_load']=np.nan
    p['bf']=p.groupby(appearance).pa.cumsum()
    p['pitch_band']=pd.cut(p.pitch_load,[-1,15,30,60,90,np.inf],labels=False)
    p['bf_band']=pd.cut(p.bf,[-1,3,9,18,27,np.inf],labels=False)
    pa_groups=p.groupby(['gid','half','pa_index'])
    p['mixed']=pa_groups.appearance_order.transform('nunique').gt(1)
    p['pa_out_start']=pa_groups.outs_pre.transform('first')
    p['pure_eligible']=~p.mixed & pa_groups.pitch_known.transform('sum').gt(0) & pa_groups.pitch_verified_in_source.transform('all')
    p['row_valid']=p.score_ok&p.outs_ok&p.runners_ok & p.pbp.eq('full')
    p['pa_state_valid']=pa_groups.row_valid.transform('all')
    pa=p[p.pa.eq(1)].copy()
    assert not pa.duplicated(['gid','half','pa_index']).any()
    pa['batter_out_proxy']=pa.outs_post.sub(pa.outs_pre).eq(1)&(pa.othout.eq(1)|pa.sh.eq(1)|pa.sf.eq(1)|(pa.k.eq(1)&~pa.k_safe.eq(1)))&~pa.gdp.eq(1)&~pa.othdp.eq(1)&~pa.tp.eq(1)
    pa['clean_proxy']=pa.batter_out_proxy|pa.outs_post.eq(pa.outs_pre)
    endings=p.groupby('gid',as_index=False).tail(1)
    f=games.merge(endings[['gid','score_v_after','score_h_after']],on='gid',how='left',validate='one_to_one')
    f['score_match']=f.vruns.eq(f.score_v_after)&f.hruns.eq(f.score_h_after)
    status=team[(team.gid.isin(gids))&team.stattype.eq('value')]
    team_pa=pa.groupby(['gid','vis_home']).size()
    team_pa.index=pd.MultiIndex.from_tuples([(g,'h' if h==1 else 'v') for g,h in team_pa.index])
    actual=team_pa.reindex(pd.MultiIndex.from_frame(status[['gid','vishome']])).to_numpy()
    mismatch_team_pa=int((actual!=status.b_pa.to_numpy()).sum())
    starters=box[(box.stattype.eq('value'))&box.gid.isin(gids)].copy()
    appearances=p.groupby(appearance,as_index=False).agg(pitcher=('pitcher','first'),start_pn=('pn','min'),end_pn=('pn','max'),bf=('pa','sum'),known_pitch_count=('pitch_known',lambda x:x.sum(min_count=len(x))))
    starts=appearances.merge(starters,left_on=['gid','pitteam','appearance_order'],right_on=['gid','team','p_seq'],how='outer',indicator=True)
    pitcher_id_bad=int((~starts._merge.eq('both')|starts.pitcher.ne(starts.id)).sum())
    bf_bad=int((starts._merge.eq('both')&starts.bf.ne(starts.p_bfp)).sum())
    good=set(f.loc[f.score_match,'gid'])-set(starts.loc[~starts._merge.eq('both')|starts.pitcher.ne(starts.id)|starts.bf.ne(starts.p_bfp),'gid'])
    good-=set(status.loc[actual!=status.b_pa.to_numpy(),'gid'])
    half=p.groupby(['gid','half'],as_index=False).agg(first_pn=('pn','min'),last_pn=('pn','max'),runs=('runs','sum'),risk=('risp','any'),state_ok=('row_valid','all'),last_out=('outs_post','last'),first_pitcher=('pitcher','first'))
    ends=half.merge(p,left_on=['gid','last_pn'],right_on=['gid','pn'],validate='one_to_one',suffixes=('','_row'))
    pg=pa.groupby(['gid','half'])
    prev=pg[['pitcher','appearance_order','batter_out_proxy','clean_proxy','pure_eligible','pa_state_valid','outs_post','pa_index']].shift()
    a05=pa[pa.gid.isin(good)&pa.outs_post.lt(3)&pa.pure_eligible&pa.pa_state_valid&pa.clean_proxy&prev.pure_eligible.eq(True)&prev.pa_state_valid.eq(True)&prev.clean_proxy.eq(True)&prev.pitcher.eq(pa.pitcher)&prev.appearance_order.eq(pa.appearance_order)&prev.outs_post.eq(pa.pa_out_start)&prev.pa_index.eq(pa.pa_index-1)&(pa.batter_out_proxy|prev.batter_out_proxy.eq(True))].copy()
    a05['order']=np.where(a05.batter_out_proxy,np.where(prev.loc[a05.index,'batter_out_proxy'].eq(True),'OO','NO'),'ON')
    a05['arm']=np.where(a05.order.eq('OO'),'E','C')
    a05['hypothesis']='A05_proxy'
    a06=ends[ends.gid.isin(good)&ends.last_out.eq(3)&ends.runs.eq(0)&ends.state_ok].copy()
    a06['arm']=np.where(a06.risk,'E','C')
    a06['hypothesis']='A06_proxy'
    a06['order']='half'
    a06['base']=0
    targets=pa.set_index(['gid','half','pa_index'])[['pitcher','appearance_order','pure_eligible','pa_state_valid']]
    origin_tables=[]
    for subset,is_a06 in [(a05,False),(a06,True)]:
        valid=pd.Series(True,index=subset.index)
        for horizon in range(1,6):
            half_key=subset.half+2 if is_a06 else subset.half
            index=horizon if is_a06 else subset.pa_index+horizon
            lookup=pd.MultiIndex.from_arrays([subset.gid,half_key,np.broadcast_to(index,len(subset))])
            next_state=targets.reindex(lookup).set_axis(subset.index)
            valid &= next_state.pitcher.eq(subset.pitcher)&next_state.appearance_order.eq(subset.appearance_order)&next_state.pure_eligible.eq(True)&next_state.pa_state_valid.eq(True)
            if horizon in (1,3,5):
                subset[f'h{horizon}']=valid
        subset['common']=subset.h1&subset.h3&subset.h5
        origin_tables.append(subset)
    origins=pd.concat([q[['hypothesis','gid','pitcher','arm','order','inning','top_bot','gap','outs_post','base','starter','pitch_band','bf_band','h1','h3','h5','common']] for q in origin_tables],ignore_index=True)
    counts=support_table(origins)
    counts.insert(0,'year',year)
    frozen=root/'build_restricted'/str(year)
    audit=root/'qa'
    design=root/'design'
    for d in [frozen,audit,design]:
        d.mkdir(parents=True,exist_ok=True,mode=0o700)
    def save(df,path):
        if path.exists(): raise FileExistsError(path)
        df.to_csv(path,index=False,mode='x',compression='gzip' if path.suffix=='.gz' else None)
    save(counts,design/f'support_{year}.csv')
    summary=dict(year=year,retrosheet_regular=len(games),official_regular=None,played_rows=len(p),completed_pa=len(pa),
      decoded_pitch_rows=int(p.loc[p.pitch_verified_in_source,'decoded'].sum()),decoded_unverified_records=int((~p.pitch_verified_in_source).sum()), appearances=len(appearances),
      inferred_pitcher_changes=int((appearances.appearance_order>1).sum()),half_innings=len(half),nonregular_excluded=len(all_games)-len(games),
      score_match=int(f.score_match.sum()),score_mismatch=int((~f.score_match).sum()),score_step_mismatch=int((~p.score_ok).sum()),
      runner_step_mismatch=int((~p.runners_ok).sum()),outs_step_mismatch=int((~p.outs_ok).sum()),ordering_reversals=original_reversals,
      box_pa_team_mismatch=mismatch_team_pa,box_pitcher_identity_mismatch=pitcher_id_bad,box_bf_mismatch=bf_bad,
      suspended=int(games.suspend.notna().sum()),doubleheader_ids=int(games.number.gt(0).sum()),full_game_quality_usable=len(good),
      bytes=raw.stat().st_size,pa_missing_actor=int(pa[['batter','pitcher']].isna().any(axis=1).sum()),official_crosscheck='未実施・同一配布元の照合')
    save(pd.DataFrame([summary]),audit/f'quality_{year}.csv')
    ledger=games[['gid','date','number','gametype','suspend','forfeit','pbp']].copy()
    ledger['version']='Retrosheet annual CRC + SHA seal'
    save(ledger,audit/f'game_ledger_{year}.csv')
    save(origins.groupby(['hypothesis','order','arm'])[['h1','h3','h5','common']].agg(['size','sum']).reset_index(),design/f'risk_{year}.csv')
    os.chmod(frozen,0o700)
    save(games,frozen/'games.csv.gz')
    save(p,frozen/'plays.csv.gz')
    save(pa,frozen/'completed_pa.csv.gz')
    save(appearances,frozen/'appearances_proxy.csv.gz')
    save(appearances[appearances.appearance_order.gt(1)],frozen/'pitcher_change_proxy.csv.gz')
    save(half,frozen/'half_innings.csv.gz')
    # Emit only tokens that agree with the source's event pitch count.
    temp=frozen/'pitch_tokens.csv.gz'
    import gzip,csv
    with gzip.open(temp,'xt',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['gid','event_pn','index_in_event','pitch_code'])
        for gid,pn,seq,n in p.loc[p.pitch_verified_in_source,['gid','pn','pitches','nump']].itertuples(index=False,name=None):
            for j,code in enumerate(pitch_tokens(seq,n) or [],1):
                writer.writerow([gid,pn,j,code])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('years',type=int,nargs='+',choices=YEARS)
    args=parser.parse_args()
    for year in args.years: construct(args.root,year)
