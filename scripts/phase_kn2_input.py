"""Load exact sealed physical training inputs. No access to other partitions."""
from pathlib import Path
import hashlib,json,re
import numpy as np
import pandas as pd

H='history_model_repair_20261211'
J='phase_j_temporal_intervention_behavior_20261216'
SPLIT='cc2bf6efd3c741d9bbc77e3980d48e7b5c07e5457c37affbf8652cf37a2f1e3e'
KEY=['game_pk','at_bat_number']
FILES={
 'seq':(H,'01','0d4b563059936a49921e7fe3ba1b7ae22de15ea8f47264b4415b9d72f76d0c6f',129289,'game_pk at_bat_number game_date inning inning_topbot batting_team fielding_team half_inning_index half_inning_pa_index pitcher_start pitcher_end batter_start batter_end multi_batter_pa multi_pitcher_pa events quality_official_event is_completed official_pbp_checked eligible_pa_outcome_analysis needs_manual_review official_result_or_identity_conflict outs_before runner_state_before score_diff_before home_score_before away_score_before'),
 'state':(H,'00','6068b1f2816e72fad696cf13e64808a74074d0150b14be5f842ab1b1cc1c7bf0',129289,'game_pk at_bat_number venue_id stand p_throws balls_before strikes_before'),
 'end':(H,'12','451170efda11afd17593de9f677d901caa6bb2125ed12368b4e9aa45b87f4305',129289,'game_pk at_bat_number outs_after runner_state_after home_score_after away_score_after pa_end_event_order pa_end_state_confirmed runs_scored_in_pa'),
 'behavior_ref':(H,'05','7989eb66ab764a838ec8ae97cfaf27a53ad4246baa466b705da5c05ae42b7894',129289,'game_pk at_bat_number Y_first_pitch_swing Y_first_real_pitch_number'),
 'core':(H,'09','3792ba7f8b7b54245e7755c2db6f971988d4bd239ad95e1c50ff0607d2498a5e',129289,'game_pk at_bat_number core_analysis_eligible'),
 'match':(H,'15','ac01cffa2a4d059064a5222dddb2141b3534cdbe862e502f2f6457029713b852',129289,'game_pk at_bat_number identity result score confirmed'),
 'event':(H,'16','d91e758bb189ed07f078a0e0b0a315256df822645957607b77296704af2f2d98',202465,'game_pk at_bat_number event_id event_order event_type pitcher_id batter_id pitch_number is_pitch confirmed_flag'),
 'pitch':(J,'00','422a733cbcd7724cb68e337773817549681291a083988b424ec69f10a020ea29',502345,'game_pk at_bat_number pitch_number game_date pitcher batter description type zone pitch_type plate_x plate_z sz_top sz_bot'),
 'sub':(J,'01','75fb0ed5d175f539f2be98e8cef53d96b07994f684f0d366a24154340ddc4cd8',11064,'game_pk at_bat_number event_id event_order pitcher_before pitcher_after pitcher_change_mid_pa confirmed_flag')
}
REACH={'single','double','triple','home_run','walk','hit_by_pitch'}
KNOWN=REACH|{'strikeout','strikeout_double_play','field_out','force_out','grounded_into_double_play','double_play',
'triple_play','fielders_choice','fielders_choice_out','sac_fly','sac_bunt','sac_fly_double_play',
'sac_bunt_double_play','field_error','catcher_interf','intent_walk','other_out'}
SWING={'swinging_strike','swinging_strike_blocked','missed_bunt','swinging_pitchout','bunt_foul_tip','foul','foul_tip','foul_bunt','hit_into_play'}
TAKE={'ball','called_strike','blocked_ball','hit_by_pitch','pitchout','intent_ball'}
AUTO={'automatic_ball','automatic_strike','pitch_timer_violation','disengagement_violation'}
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def flag(s):return s.astype(str).str.lower().isin(['true','1','1.0'])
def location(base,alias):
    if alias not in FILES:raise PermissionError(alias)
    version,t,_,_,_=FILES[alias]
    p=base/version/'input_partitions'/('table_'+t)/'train.csv'
    if p.resolve()!=base.resolve()/p.relative_to(base):raise PermissionError(p)
    return p

def load(base,out):
    split=base/'metric_build_20261127/game_split_2026.csv'
    assert sha(split)==SPLIT
    keys=pd.read_csv(split,usecols=['game_pk','game_date','dataset_split'])
    train=keys[keys.dataset_split.eq('train')].copy()
    assert train.game_pk.is_unique and len(train)==1705 and train.game_date.str.startswith('2026').all()
    ledger=[]; frames={}
    for alias,(_,_,known,n,raw) in FILES.items():
        cols=raw.split()
        assert not any(re.search('speed|velocity|future',x,re.I) for x in cols)
        assert {x for x in cols if x.startswith('Y_')} <= ({'Y_first_pitch_swing','Y_first_real_pitch_number'} if alias=='behavior_ref' else set())
        p=location(base,alias)
        assert sha(p)==known
        d=pd.read_csv(p,usecols=cols,low_memory=False)
        assert len(d)==n and set(d.game_pk)<=set(train.game_pk) and d.game_pk.notna().all()
        frames[alias]=d
        ledger.append(dict(alias=alias,path=p,sha256=known,rows=n,games=d.game_pk.nunique(),partition='train',columns=raw))
    pd.DataFrame(ledger).to_csv(out/'inputs.csv',index=False,mode='x')
    return train,frames

def blocks(train):
    dates=train.groupby('game_date').size()
    approximate=dates.cumsum()/dates.sum()
    return (np.ceil(approximate*5).clip(1,5)).astype(int).rename('block')

def daily_prior(frame,player,outcome,base=.32):
    d=frame[[player,'game_date',outcome]].copy()
    q=d.groupby([player,'game_date'])[outcome].agg(['sum','count']).sort_index()
    past=q.groupby(level=0).cumsum()-q
    value=(past['sum']+base*30)/(past['count']+30)
    keys=pd.MultiIndex.from_frame(d[[player,'game_date']])
    return value.reindex(keys).fillna(base).to_numpy()

def build(train,m,out):
    f=m['seq'].sort_values(['game_date','game_pk','at_bat_number']).reset_index(drop=True)
    f=f.merge(m['end'],on=KEY,how='left',validate='one_to_one').merge(m['state'],on=KEY,how='left',validate='one_to_one')
    for alias in ['core','match']:
        f=f.merge(m[alias],on=KEY,how='left',validate='one_to_one')
    assert f.game_pk.nunique()==1705
    assert f.game_pk.map(train.set_index('game_pk').game_date).eq(f.game_date).all()
    f['block']=f.game_date.map(blocks(train))
    f['half_id']=f.groupby(['game_pk','half_inning_index'],sort=False).ngroup()
    assert f[['half_id','half_inning_pa_index']].dropna().duplicated().sum()==0
    f['clean_actor']=~flag(f.multi_batter_pa)&~flag(f.multi_pitcher_pa)&f.batter_start.eq(f.batter_end)&f.pitcher_start.eq(f.pitcher_end)
    quality=flag(f.is_completed)&~flag(f.official_result_or_identity_conflict)&~flag(f.needs_manual_review)
    f['eligible']=quality&flag(f.core_analysis_eligible)&f.clean_actor&flag(f.eligible_pa_outcome_analysis)&f.events.isin(KNOWN)&(f.quality_official_event.isna()|f.quality_official_event.eq(f.events))&flag(f.confirmed)&flag(f.identity)&flag(f.result)
    f['reach']=f.events.isin(REACH).astype(float).where(f.eligible)
    f['strikeout']=f.events.str.startswith('strikeout',na=False).astype(float).where(f.eligible)
    f['walk']=f.events.eq('walk').astype(float).where(f.eligible)
    f['runs']=f.runs_scored_in_pa.where(f.eligible&flag(f.pa_end_state_confirmed)&f.runs_scored_in_pa.ge(0))
    f['home_bat']=f.inning_topbot.astype(str).str.lower().str.startswith('bot').astype(int)
    f['base_pre']=f.runner_state_before.astype(str)
    f['base_post']=f.runner_state_after.astype(str)
    f['gap_post']=(f.home_score_after-f.away_score_after)*np.where(f.home_bat,1,-1)
    f['post_ok']=flag(f.pa_end_state_confirmed)&f.outs_after.between(0,2)&f.runner_state_after.notna()&f.gap_post.notna()
    f['same_hand']=f.stand.eq(f.p_throws).astype(int)
    f['bat_prior']=daily_prior(f,'batter_start','reach')
    f['pit_prior']=daily_prior(f,'pitcher_start','reach')
    r=m['pitch'].sort_values(KEY+['pitch_number']).copy()
    assert not r.duplicated(KEY+['pitch_number']).any()
    physical=r.type.isin(['B','S','X'])&~r.description.isin(AUTO)
    r=r.loc[physical].copy()
    r['pitch_load']=r.groupby(['game_pk','pitcher'],sort=False).cumcount()
    r['swing']=r.description.isin(SWING).astype(float).where(r.description.isin(SWING|TAKE))
    r['zone_in']=r.zone.between(1,9).astype(float).where(r.zone.isin(list(range(1,10))+[11,12,13,14]))
    r['chase']=r.swing.where(r.zone_in.eq(0))
    r['ff']=r.pitch_type.eq('FF').astype(float).where(r.pitch_type.notna()&~r.pitch_type.isin(['UN','PO']))
    first=r.drop_duplicates(KEY).copy()
    first['first_swing']=first.swing;first['first_ff']=first.ff;first['plate_x_first']=first.plate_x
    subset=['pitcher','batter','pitch_number','first_swing','first_ff','pitch_load','plate_x_first']
    agg=r.groupby(KEY).agg(physical_n=('pitch_number','size'),swing_n=('swing','count'),swings=('swing','sum'),chase_n=('chase','count'),chases=('chase','sum'),ff_n=('ff','count'),ffs=('ff','sum'),zone_n=('zone_in','count'),zones=('zone_in','sum')).reset_index()
    f=f.merge(first[KEY+subset],on=KEY,how='left',validate='one_to_one').merge(agg,on=KEY,how='left',validate='one_to_one')
    f['first_agrees']=f.batter.eq(f.batter_start)&f.pitcher.eq(f.pitcher_start)&f.clean_actor
    for c in ['first_swing','first_ff','plate_x_first']:
        f[c]=f[c].where(f.first_agrees)
    for outcome,num,den in [('swing_rate','swings','swing_n'),('chase_rate','chases','chase_n'),('ff_rate','ffs','ff_n'),('zone_rate','zones','zone_n')]:
        f[outcome]=(f[num]/f[den].replace(0,np.nan)).where(f.first_agrees)
    f['bf_load']=f.groupby(['game_pk','pitcher_start'],sort=False).cumcount()
    # Opening defender (including openers). Not a season-role classifier.
    first_defender=f.groupby(['game_pk','fielding_team']).pitcher_start.transform('first')
    f['starter']=first_defender.eq(f.pitcher_start).astype(int)
    f['post_pitch_load']=(f.pitch_load+f.physical_n).where(f.first_agrees)
    f['post_bf_load']=f.bf_load+1
    f['zone_n']=f.zone_n.where(f.first_agrees); f['chase_n']=f.chase_n.where(f.first_agrees)
    f['swing_n']=f.swing_n.where(f.first_agrees);f['ff_n']=f.ff_n.where(f.first_agrees)
    first_origin=m['event'][flag(m['event'].is_pitch)&flag(m['event'].confirmed_flag)].sort_values('event_order').drop_duplicates(KEY)
    check=first.merge(first_origin[KEY+['pitch_number','batter_id','pitcher_id']],on=KEY,how='inner',suffixes=('','_official'))
    legacy=first.merge(m['behavior_ref'],on=KEY,validate='one_to_one')
    legacy=legacy[legacy.Y_first_real_pitch_number.notna()&legacy.first_swing.notna()]
    observed=m['event']; sub=m['sub']
    flow={'sequence_rows':len(f),'completed':int(flag(f.is_completed).sum()),'core_eligible':int(flag(f.core_analysis_eligible).sum()),
        'official_match_confirmed':int(flag(f.confirmed).sum()),'eligible_outcome':int(f.eligible.sum()),'eligible_with_explicit_patch_flag':int((f.eligible&flag(f.official_pbp_checked)).sum()),'eligible_post_origin':int((f.eligible&f.post_ok).sum()),
        'physical_pitch_rows':len(r),'automatic_or_other_excluded':int((~physical).sum()),'no_physical_record':int(f.physical_n.isna().sum()),
        'first_agrees_ids':int(f.first_agrees.sum()),'classifiable_first_swing':int(f.first_swing.notna().sum()),
        'half_innings':f.half_id.nunique(),'game_pitcher_pairs':f[['game_pk','pitcher_start']].drop_duplicates().shape[0],
        'official_event_rows':len(observed),'confirmed_substitutions':int(flag(sub.confirmed_flag).sum()),
        'legacy_first_overlap':len(legacy),'legacy_first_number_agrees':int(legacy.pitch_number.eq(legacy.Y_first_real_pitch_number).sum()),'legacy_first_swing_agrees':int(legacy.first_swing.eq(legacy.Y_first_pitch_swing).sum()),'official_first_overlap':len(check),'official_first_all_keys_match':int((check.pitch_number.eq(check.pitch_number_official)&check.batter.eq(check.batter_id)&check.pitcher.eq(check.pitcher_id)).sum())}
    pd.DataFrame([flow]).to_csv(out/'input_quality.csv',index=False,mode='x')
    f.groupby('block').agg(first=('game_date','min'),last=('game_date','max'),games=('game_pk','nunique'),pa=('game_pk','size')).reset_index().to_csv(out/'folds.csv',index=False,mode='x')
    f['position']=np.arange(len(f))
    return f
