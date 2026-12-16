"""Only sealed J train/validation caches; add targets without changing X history."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from baseline_models.design import SETS,KEY
from phase_j.data import load_cache,save_cache
from phase_j.temporal import add_axes,future_pointers
from phase_j.behavior import pitch_indicators,aggregates
from .design import *


def decorate(p,raw):
    p=add_axes(p);r=pitch_indicators(raw);agg=aggregates(r)
    axes={a:future_pointers(p,a) for a in ["team","pitcher"]}
    columns={}
    for metric in PRIMARY+AUXILIARY:
        axis="pitcher" if metric in PITCHER else "team";ptrs=axes[axis]
        for h in (range(1,11) if metric in PRIMARY else [1]):
            ptr=ptrs[h];keys=pd.MultiIndex.from_arrays([p.game_pk,ptr.map(p.at_bat_number)])
            a=agg.reindex(keys).set_axis(p.index)
            num,den=BEHAVIOR_METRICS[metric]
            pure=ptr.map(p.J_pitcher_pure).eq(True) if axis=="pitcher" else ptr.map(p.multi_batter_pa).eq(0)
            good=ptr.notna()&pure&a[den].gt(0)
            scale=SPEED if "velocity" in metric else 1.
            columns[f"K_{metric}_{h}_num"]=(a[num]*scale).where(good)
            columns[f"K_{metric}_{h}_den"]=a[den].where(good)
            columns[f"K_{metric}_{h}_target"]=ptr.map(p.at_bat_number)
    p=pd.concat([p,pd.DataFrame(columns,index=p.index)],axis=1)
    return p,r


def attach_targets(prepared,decorated):
    cols=[c for c in decorated if c.startswith("K_") or c in ["J_stint","J_pitcher_pure"]]
    return pd.concat([prepared.drop(columns=[c for c in cols if c in prepared]),decorated.loc[prepared.index,cols]],axis=1)


def target(p,metric,h):
    n=p[f"K_{metric}_{h}_num"];d=p[f"K_{metric}_{h}_den"]
    good=p.J_anchor.eq(True)&n.notna()&d.gt(0)
    return p.loc[good],n.loc[good]/d.loc[good],d.loc[good]


def now_frame(p,r):
    cols=list(dict.fromkeys(KEY+SETS["S3"]+HISTORY["H7"]+HISTORY["H4"]+["J_anchor","J_stint","multi_pitcher_pa","multi_batter_pa","fielding_team","batting_team","game_date","J_partition","half_inning_index"]))
    features=p[cols].set_index(KEY)
    q=r[KEY+["pitch_number"]].join(features,on=KEY,validate="many_to_one")
    q.index=r.index
    for c in ["stand","p_throws"]:q[c]=r[c].to_numpy()
    q["pitcher_start"]=r.pitcher.map(lambda v:str(int(v)) if pd.notna(v) else np.nan)
    q["batter_start"]=r.batter.map(lambda v:str(int(v)) if pd.notna(v) else np.nan)
    q["outs_before"]=r.outs_when_up
    q["runner_state"]=r[["on_1b","on_2b","on_3b"]].notna().astype(int).astype(str).agg("".join,axis=1)
    top=q.inning_topbot.eq("Top")
    q["score_diff"]=(r.away_score-r.home_score).where(top,r.home_score-r.away_score)
    q["pitcher_pitch_count_before"]=r.groupby(["game_pk","pitcher"],sort=False).cumcount()
    q["previous_pitch_type"]=r.groupby(["game_pk","pitcher"],sort=False).pitch_type.shift()
    for c in ["balls","strikes"]:q[c]=r[c]
    first=r.groupby([r.game_pk,q.fielding_team],sort=False).pitcher.transform("first")
    q["pitcher_role"]=np.where(r.pitcher.eq(first),"observed_first_pitcher","observed_reliever")
    q["J_anchor"]=q.J_anchor&q.multi_pitcher_pa.eq(0)&q.multi_batter_pa.eq(0)
    for metric in NOW:
        num,den=BEHAVIOR_METRICS[metric];n=r[num]*(SPEED if metric=="FF_velocity" else 1.);d=r[den]
        good=d.gt(0)
        q[f"K_{metric}_1_num"]=n.where(good);q[f"K_{metric}_1_den"]=d.where(good)
        q[f"K_{metric}_1_target"]=q.at_bat_number
    return q


def training_inputs(j,out):
    cache=out/"train_decorated.joblib"
    if cache.exists():return restore_now_metadata(load_cache(cache))
    p,raw,_=load_cache(j/"train_input.joblib");p,r=decorate(p,raw)
    value=(p,r,now_frame(p,r));save_cache(value,cache);return value


def validation_inputs(j,out):
    if not (out/"training_selection.json").exists():raise ValueError("Training choice must be frozen before new validation payload")
    cache=out/"validation_decorated.joblib"
    if cache.exists():return restore_now_metadata(load_cache(cache))
    p,raw,_=load_cache(j/"validation_input.joblib");p,r=decorate(p,raw)
    value=(p,r,now_frame(p,r));save_cache(value,cache);return value


def restore_now_metadata(value):
    p,r,now=value
    if "batting_team" not in now:
        now=now.copy();lookup=p.set_index(KEY).batting_team
        now["batting_team"]=lookup.reindex(pd.MultiIndex.from_frame(now[KEY])).to_numpy()
    return p,r,now
