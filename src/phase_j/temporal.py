"""Individual future PA pointers: fixed origin, no outcome-dependent re-ranking."""
import numpy as np
import pandas as pd
from baseline_models.design import KEY
from .design import HORIZONS, OUTCOMES


def add_axes(p):
    p=p.copy()
    defense=[p.game_pk,p.fielding_team]
    prior_end=pd.to_numeric(p.pitcher_end,errors="coerce").groupby(defense,sort=False).shift()
    start=pd.to_numeric(p.pitcher_start,errors="coerce")
    mixed=p.multi_pitcher_pa.eq(1)
    segment=(start.ne(prior_end)|mixed|mixed.groupby(defense,sort=False).shift(fill_value=False)).groupby(defense,sort=False).cumsum()
    p["J_stint"]=p.game_pk.astype(str)+"/"+p.fielding_team.astype(str)+"/"+segment.astype(str)
    p["J_pitcher_pure"]=~mixed & start.eq(pd.to_numeric(p.pitcher_end,errors="coerce"))
    p["J_team_seq"]=p.groupby(["game_pk","batting_team"],sort=False).cumcount()+1
    p["J_defense_seq"]=p.groupby(["game_pk","fielding_team"],sort=False).cumcount()+1
    p["J_half_seq"]=p.groupby(["game_pk","half_inning_index"],sort=False).cumcount()+1
    p["J_batter_seq"]=p.groupby(["game_pk","batter_start"],sort=False).cumcount()+1
    p["J_stint_seq"]=p.groupby("J_stint",sort=False).cumcount()+1
    return p


def future_pointers(p,axis="team",horizons=HORIZONS):
    groups={"team":["game_pk","batting_team"],"batter":["game_pk","batter_start"],"pitcher":["J_stint"]}[axis]
    done=p.is_completed.eq(1)
    observed=p.loc[done].copy()
    observed["_pointer"]=observed.index
    out=pd.DataFrame(index=p.index)
    for h in horizons:
        out[h]=observed.groupby(groups,sort=False)._pointer.shift(1-h).reindex(p.index)
    return out


def labels(p,pointers):
    output={}
    for h in pointers:
        ptr=pointers[h]
        d=p[KEY+["game_date","J_partition","J_anchor","half_inning_index","J_stint"]].copy()
        d["h"]=h;d["target_at_bat_number"]=ptr.map(p.at_bat_number)
        d["observed"]=ptr.notna()
        d["same_half"]=ptr.map(p.half_inning_index).eq(p.half_inning_index).where(ptr.notna())
        d["same_pitcher_stint"]=ptr.map(p.J_stint).eq(p.J_stint)&ptr.map(p.J_pitcher_pure).eq(True)&p.J_pitcher_pure
        for name,definition in OUTCOMES.items():
            v=ptr.map(p[definition["source"]])
            d[name]=v.gt(0).astype(float).where(v.notna()) if name=="score" else v
        output[h]=d
    return output


def assert_d2(p,pointers):
    for h in range(1,6):
        target=pointers[h].map(p.at_bat_number)
        old=p[f"target_h{h}_at_bat_number"]
        done=p.is_completed.eq(1)
        if not (target[done].eq(old[done])|(target[done].isna()&old[done].isna())).all():
            raise ValueError(f"D2 future h{h} pointer mismatch")
    for name,col in [("reach","Y_h1_reached"),("strikeout","Y_h1_strikeout")]:
        v=labels(p,pointers)[1][name];old=p[col];known=v.notna()&old.notna()
        if not np.array_equal(v[known],old[known]):raise ValueError("D2 h1 label mismatch")
