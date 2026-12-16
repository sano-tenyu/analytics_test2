"""Actual pitch opportunities, actor-specific time axes and adjusted associations."""
import numpy as np
import pandas as pd
from baseline_models.design import KEY
from history_models.data import shift_completed,earlier_streak
from model_comparison.io import write_csv
from .design import *
from .temporal import add_axes,future_pointers
from .evaluation import states,standardized,correct


def pitch_indicators(raw):
    r=raw.copy()
    actual=r.type.isin(["B","S","X"])&~r.description.isin(["automatic_ball","automatic_strike"])
    r=r.loc[actual].copy()
    whiff=r.description.isin(["swinging_strike","swinging_strike_blocked","missed_bunt","swinging_pitchout"])
    swing=whiff|r.description.str.contains("foul",na=False)|r.type.eq("X")
    inside=r.zone.between(1,9);outside=r.zone.between(11,14)
    first=~r.duplicated(KEY)
    r["swings"]=swing.astype(int);r["swing_trials"]=1;r["whiffs"]=whiff.astype(int)
    r["first_swings"]=(first&swing).astype(int);r["first_trials"]=first.astype(int)
    r["chases"]=(outside&swing).astype(int);r["out_zone"]=outside.astype(int)
    r["zone_swings"]=(inside&swing).astype(int);r["in_zone"]=inside.astype(int);r["zone_known"]=(inside|outside).astype(int)
    for name,col in [("speed","release_speed"),("plate_x","plate_x"),("plate_z","plate_z")]:
        r[name+"_sum"]=r[col].fillna(0);r[name+"_n"]=r[col].notna().astype(int)
    ff=r.pitch_type.eq("FF")
    r["FF_speed_sum"]=r.release_speed.where(ff,0).fillna(0);r["FF_speed_n"]=(ff&r.release_speed.notna()).astype(int)
    r["FF_n"]=ff.astype(int);r["typed_n"]=r.pitch_type.notna().astype(int)
    r["pitch_load_bin"]=((r.groupby(["game_pk","pitcher"],sort=False).cumcount())//20).astype(int)
    return r


def aggregates(r):
    cols=list(dict.fromkeys(sum((list(x) for x in BEHAVIOR_METRICS.values()),[])))
    return r.groupby(KEY,sort=False)[cols].sum()


def exposures(p):
    p=add_axes(p);done=p.is_completed.eq(1);teamprior=p.ptr_team_1
    x=pd.DataFrame(index=p.index)
    same=teamprior.map(p.half_inning_index).eq(p.half_inning_index)
    x["HR_team"]=p.h_hr_1.where(same)
    x["two_outs_batter"]=p.h_batter_two_outs.where(p.h_batter_two_outs.eq(1)|p.h_batter_prev_out.eq(0))
    x["reach_streak_team"]=p.h_reach_streak.ge(2).astype(float).where(p.h_reach_streak.ge(2)|p.h_reach_streak.eq(0))
    old=p.ptr_team_3.map(p.score_diff)
    rally=p.h_runs_3.gt(0)&p.score_diff.gt(old)&p.score_diff.lt(0)
    x["rally_team"]=rally.astype(float).where(p.score_diff.lt(0)&old.notna()&(rally|p.h_runs_3.eq(0)))
    prevdiff=teamprior.map(p.score_diff)
    x["tie_reverse_team"]=(prevdiff.lt(0)&p.score_diff.ge(0)).astype(float).where(prevdiff.notna())
    risp=p.runner_state.str.slice(1).isin(["01","10","11"])
    x["first_RISP_team"]=risp.astype(float).where(p.h_first_risp_formation_pitches.notna()|~risp)
    x["CS_team"]=p.h_cs_prior_interval
    ptr=shift_completed(p,["J_stint"],done,1)
    pure=p.J_pitcher_pure
    for name,values in [("K",p.Y_current_pa_strikeout),("hits",p.Y_current_pa_hit),("walks",p.events.eq("walk").astype(float))]:
        values=values.where(pure&done)
        streak=earlier_streak(values,[p.J_stint])
        prev=ptr.map(streak).fillna(0).where(ptr.isna()|ptr.map(values).notna())
        x[{"K":"K_streak_pitcher","hits":"hits_streak_pitcher","walks":"walks_streak_pitcher"}[name]]=prev.ge(2).astype(float).where(prev.eq(0)|prev.ge(2))
    x["error_pitcher"]=ptr.map(p.events.eq("field_error").astype(float).where(p.events.notna()&pure)).where(ptr.notna())
    v=ptr.map(p.J_runs.where(pure));x["runs_pitcher"]=v.gt(0).astype(float).where(v.notna())
    x["tie_reverse_defense"]=(prevdiff.gt(0)&p.score_diff.le(0)).astype(float).where(prevdiff.notna())
    return p,x


def target_table(p,pointers,h,agg,axis):
    ptr=pointers[h];keys=pd.MultiIndex.from_arrays([p.game_pk,ptr.map(p.at_bat_number)])
    a=agg.reindex(keys).set_axis(p.index)
    pure=ptr.map(p.multi_batter_pa).eq(0) if axis!="pitcher" else ptr.map(p.J_pitcher_pure).eq(True)
    for c in a:a[c]=a[c].where(pure&ptr.notna())
    a["actor"]=ptr.map(p.batter_start if axis!="pitcher" else p.pitcher_start)
    return a


def run(source,parts,out):
    d=out/"J3";d.mkdir(exist_ok=True);allresults=[];availability=[];totals=[]
    for split,original,raw in parts:
        p,x=exposures(original);r=pitch_indicators(raw);agg=aggregates(r)
        write_csv(p[KEY+["J_stint","J_team_seq","J_batter_seq","J_stint_seq"]].join(x),d,f"origin_events_{split}")
        write_csv(agg.reset_index(),d,f"PA_behavior_counts_{split}")
        totals.append(dict(partition=split,raw_rows=len(raw),physical_rows=len(r),unknown_zone=int(r.zone_known.eq(0).sum()),missing_speed=int(r.speed_n.eq(0).sum()),unknown_pitch_type=int(r.typed_n.eq(0).sum()),missing_location=int((r.plate_x_n.eq(0)|r.plate_z_n.eq(0)).sum())))
        typ=r.groupby("pitch_type",dropna=False).agg(pitches=("pitch_number","size"),speed_mean=("release_speed","mean"));write_csv(typ.reset_index(),d,f"pitch_type_summary_{split}")
        axes={a:future_pointers(p,a) for a in ["team","batter","pitcher"]}
        eventdefs={**BATTER_EVENTS,**PITCHER_EVENTS}
        for event,axis in eventdefs.items():
            metrics=["swing","first_swing","chase","zone_swing","whiff"] if axis!="pitcher" else ["zone","velocity","FF_velocity","FF_share","plate_x","plate_z"]
            for h in HORIZONS:
                targets=target_table(p,axes[axis],h,agg,axis)
                selected=p.J_anchor & x[event].notna()
                availability.append(dict(partition=split,event=event,axis=axis,h=h,anchors=int(selected.sum()),target_observed=int((selected & axes[axis][h].notna()).sum()),target_pure=int((selected & targets.actor.notna() & targets.swing_trials.notna()).sum())))
                for metric in metrics:
                    n,z=BEHAVIOR_METRICS[metric]
                    main=(BATTER_PRIMARY.get(event)==metric or event in PITCHER_PRIMARY_EVENTS and metric in PITCHER_PRIMARY_METRICS)
                    for s in (["S0","S2","S3"] if main and h in [1,3,5] else ["S0"]):
                        state=states(p,s)
                        data=state.assign(exposure=x[event],num=targets[n],den=targets[z],game_pk=p.game_pk,actor=targets.actor).loc[selected]
                        result,kept=standardized(data,list(state))
                        fam=("batter_primary" if axis!="pitcher" else "pitcher_primary") if main and h<=5 and s=="S0" else ("long" if h>5 else "supplementary")+"_"+s
                        result.update(partition=split,event=event,axis=axis,metric=metric,h=h,state=s,adjustment="origin_state",family=split+"/"+fam,estimand="opportunity_weighted",primary=main and h<=5 and s=="S0")
                        allresults.append(result)
                    # Equal-PA sensitivity explicitly differs from opportunity-weighted rates.
                    if main and h<=5:
                        state=states(p);data=state.assign(exposure=x[event],num=(targets[n]/targets[z]).where(targets[z].gt(0)),den=1.,game_pk=p.game_pk,actor=targets.actor).loc[selected]
                        result,_=standardized(data,list(state));result.update(partition=split,event=event,axis=axis,metric=metric,h=h,state="S0",adjustment="origin_state",family=split+"/PA_equal",estimand="PA_equal",primary=False);allresults.append(result)
            # Action-context adjustment is a separate secondary estimand.
            if event in BATTER_PRIMARY or event in PITCHER_PRIMARY_EVENTS:
                context_metrics=[BATTER_PRIMARY[event]] if event in BATTER_PRIMARY else list(PITCHER_PRIMARY_METRICS)
                contextcols=["balls","strikes","stand","p_throws","pitch_load_bin"]
                nums=list(dict.fromkeys(c for m in context_metrics for c in BEHAVIOR_METRICS[m]))
                ctx=r.groupby(KEY+contextcols,dropna=False)[nums].sum().reset_index()
                pa_lookup=p.reset_index().rename(columns={"index":"target_pointer"})[KEY+["target_pointer","venue_id","multi_batter_pa","J_pitcher_pure","batter_start","pitcher_start"]]
                ctx=ctx.merge(pa_lookup,on=KEY,validate="many_to_one")
                pure=ctx.J_pitcher_pure if axis=="pitcher" else ctx.multi_batter_pa.eq(0)
                ctx=ctx[pure]
                for h in [1,3,5]:
                    state=states(p);orig=state.assign(origin=p.index,target_pointer=axes[axis][h],exposure=x[event],game_pk=p.game_pk,origin_actor=p.pitcher_start if axis=="pitcher" else p.batter_start)
                    orig=orig[p.J_anchor & x[event].notna()]
                    joined=orig.merge(ctx.drop(columns=KEY),on="target_pointer",how="inner",validate="many_to_many",suffixes=("","_action"))
                    for metric in context_metrics:
                        n,z=BEHAVIOR_METRICS[metric]
                        data=joined.assign(num=joined[n],den=joined[z],actor=joined.pitcher_start if axis=="pitcher" else joined.batter_start)
                        result,_=standardized(data,list(state)+contextcols+["venue_id"])
                        result.update(partition=split,event=event,axis=axis,metric=metric,h=h,state="S0",adjustment="action_count_hands_pitchload_venue",family=split+"/action_context",estimand="opportunity_weighted",primary=False);allresults.append(result)
            print("J3",split,event,flush=True)
    write_csv(correct(pd.DataFrame(allresults)),d,"behavior_comparisons")
    write_csv(pd.DataFrame(availability),d,"behavior_observation_rates")
    write_csv(pd.DataFrame(totals),d,"pitch_quality")
