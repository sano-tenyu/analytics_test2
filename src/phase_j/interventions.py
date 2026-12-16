"""Official event replay and decision-time comparisons; no causal claims."""
from pathlib import Path
import numpy as np
import pandas as pd
from history_models.official import inspect_pbp
from history_models.data import shift_completed
from baseline_models.design import KEY
from model_comparison.io import write_csv
from .temporal import add_axes,future_pointers
from .behavior import pitch_indicators,aggregates
from .evaluation import standardized,states,correct


def number(x):
    try:return int(float(x))
    except (TypeError,ValueError,OverflowError):return None


def classify_change(first_half_play,observations_before):
    return "mid_PA" if observations_before else "half_start" if first_half_play else "between_PA"


def reconstruct(source,p,raw,partition):
    feed=source.read(source.e2/"official_game_data_manifest.csv",["game_pk","kind","pbp_path","sha256","pbp_sha256"],partition)
    change=source.additional(source.e2/"pitcher_change_supplemented_2026.csv",["event_id","at_bat_number","event_order","pitcher_before","pitcher_after","confirmed_flag","outs_before","runner_state_before","home_score_before","away_score_before","actual_pitches_before_change","hits_allowed_before","walks_allowed_before","team_runs_while_pitching_before","at_half_start","pitcher_change_mid_pa"],partition,dtype={"runner_state_before":str})
    ci=change.set_index("event_id")
    rawgroups={k:g for k,g in raw.groupby(KEY,sort=False)}
    records=[];coverage=[]
    for entry in feed.to_dict("records"):
        path=Path(str(entry["pbp_path"]));entry["pbp_path"]=str(path if path.is_absolute() else source.e2/path)
        audit,plays=inspect_pbp(entry);coverage.append(audit)
        if not audit["available"]:continue
        previous={};official_current={};seen_halves=set()
        for n,play in sorted(plays.items()):
            half=(int(play["about"]["inning"]),bool(play["about"]["isTopInning"]))
            defense=half[1];first=half not in seen_halves;seen_halves.add(half)
            rs=rawgroups.get((entry["game_pk"],n),pd.DataFrame())
            events=play["playEvents"]
            observations=[pe for pe in events if pe.get("isPitch") or pe.get("type")=="pitch"]
            aligned=len(rs)==len(observations) and len(rs)>0
            if aligned:
                aligned=all(number(pe.get("pitchNumber"))==number(rn) for pe,rn in zip(observations,rs.pitch_number))
            positions={int(pe["index"]):j for j,pe in enumerate(observations)}
            for pe in events:
                if pe.get("details",{}).get("eventType")!="pitching_substitution":continue
                order=int(pe["index"]);before=sum(ix<order for ix in positions);after_positions=[ix for ix in positions if ix>order]
                before_raw=rs.iloc[before-1] if aligned and before else previous.get(defense)
                after_raw=rs.iloc[positions[min(after_positions)]] if aligned and after_positions else None
                old=number(before_raw.pitcher) if before_raw is not None else None
                new=number(pe.get("player",{}).get("id"))
                official_before=official_current.get(defense)
                official_current[defense]=new
                eid=f"mlb/{int(entry['game_pk'])}/{n}/{order}"
                supplemented=ci.loc[eid] if eid in ci.index else None
                starter=old is None
                ids=(old is not None and old==official_before and new is not None and old!=new and after_raw is not None and number(after_raw.pitcher)==new)
                confirmed=(supplemented is not None and supplemented.confirmed_flag==True and number(supplemented.pitcher_before)==old and number(supplemented.pitcher_after)==new)
                status="confirmed" if aligned and ids and confirmed else "initial_appearance" if starter else "unmatched"
                rec=dict(event_id=eid,game_pk=int(entry["game_pk"]),at_bat_number=n,event_order=order,inning=half[0],inning_topbot="Top" if half[1] else "Bot",kind=classify_change(first,before),observations_before=before,pitcher_before=old,pitcher_after=new,status=status,raw_alignment=aligned,raw_before_id=old,raw_after_id=number(after_raw.pitcher) if after_raw is not None else None,official_after_id=new,official_before_id=official_before,official_final_pitcher=play.get("matchup",{}).get("pitcher",{}).get("id"),unmatched_reason=("none" if status=="confirmed" else "first_defensive_appearance" if starter else "raw_observation_order_unaligned" if not aligned else "pitcher_ID_mismatch_or_no_pitch_after" if not ids else "supplement_not_confirmed_or_ID_mismatch"),partition=partition,description=pe.get("details",{}).get("description"))
                if supplemented is not None:
                    for c in ["outs_before","runner_state_before","home_score_before","away_score_before","actual_pitches_before_change","hits_allowed_before","walks_allowed_before","team_runs_while_pitching_before"]:rec[c]=supplemented[c]
                    rec["supplemented_confirmed"]=bool(supplemented.confirmed_flag)
                    rec["supplemented_half_start_agrees"]=(rec["kind"]=="half_start")==bool(supplemented.at_half_start)
                    rec["supplemented_mid_PA_agrees"]=(rec["kind"]=="mid_PA")==bool(supplemented.pitcher_change_mid_pa)
                records.append(rec)
            official_current[defense]=number(play.get("matchup",{}).get("pitcher",{}).get("id"))
            if not rs.empty:previous[defense]=rs.iloc[-1]
    return pd.DataFrame(records),pd.DataFrame(coverage),change


def decision_table(p,ledger,raw):
    p=add_axes(p);q=p.copy();group=["game_pk","fielding_team"]
    prior_index=q.groupby(group,sort=False).apply(lambda a:pd.Series(a.index,index=a.index).shift(),include_groups=False).reset_index(level=[0,1],drop=True).reindex(q.index)
    # Only information in completed/observed earlier PA is used for treatment/control eligibility.
    old=prior_index.map(pd.to_numeric(q.pitcher_end,errors="coerce"));current=pd.to_numeric(q.pitcher_start,errors="coerce")
    pre=ledger[ledger.kind.ne("mid_PA") & ledger.status.ne("initial_appearance")]
    keys=pd.MultiIndex.from_frame(q[KEY]);prekeys=pd.MultiIndex.from_frame(pre[KEY])
    counts=pre.groupby(KEY).size().reindex(keys).set_axis(q.index).fillna(0)
    verified=pre[pre.status.eq("confirmed") & ~pre.duplicated(KEY,keep=False)].set_index(KEY)
    v=verified.reindex(keys).set_axis(q.index)
    is_treat=counts.eq(1)&v.event_id.notna()
    control=counts.eq(0)&old.eq(current)&old.notna()
    q["exposure"]=np.select([is_treat,control],[1.,0.],default=np.nan)
    q["event_id"]=v.event_id;q["old_pitcher"]=old
    q["old_pitcher_match"]=old.eq(v.pitcher_before)
    # Compare actual pre-PA event state, not the after-change result.
    top=q.inning_topbot.eq("Top")
    bat=v.away_score_before.where(top,v.home_score_before)
    fld=v.home_score_before.where(top,v.away_score_before)
    boundary=(v.outs_before.eq(q.outs_before)&v.runner_state_before.astype("string").str.zfill(3).eq(q.runner_state)&bat.eq(q.bat_score_before)&fld.eq(q.fld_score_before))
    q.loc[is_treat & (~boundary|~q.old_pitcher_match),"exposure"]=np.nan
    # Prior two completed PA by the old pitcher, current defensive half only.
    prior_def=shift_completed(q,group,q.is_completed.eq(1),1)
    prior_def2=shift_completed(q,group,q.is_completed.eq(1),2)
    eligible_hits=[]
    for ptr in [prior_def,prior_def2]:
        eligible_hits.append(ptr.map(q.Y_current_pa_hit).eq(1)&ptr.map(q.J_pitcher_pure).eq(True)&ptr.map(pd.to_numeric(q.pitcher_end,errors="coerce")).eq(old)&ptr.map(q.half_inning_index).eq(q.half_inning_index))
    q["two_hits_old_pitcher"]=eligible_hits[0]&eligible_hits[1]
    # Full half immediately preceding the decision; unknown outcomes stay unknown.
    values=[]
    for n in [1,2,3]:
        ptr=shift_completed(q,group,q.is_completed.eq(1),n)
        same=ptr.map(q.half_inning_index).eq(q.half_inning_index)&ptr.map(pd.to_numeric(q.pitcher_end,errors="coerce")).eq(old)
        values.append(ptr.map(q.J_runs).where(same,0.).where(~same|ptr.map(q.J_runs).notna()))
    recent=pd.concat(values,axis=1).sum(axis=1,min_count=3)
    q["recent_runs_old"]=recent
    q["change_kind"]=v.kind
    # PA start futures, current included; interval outcome is scoreboard based, not sum of attached runs.
    q["future3_runs"]=q.Y_next_3pa_score_flag*0+np.nan
    from baseline_models.design import OUTCOMES
    # D2 already supplies the exact interval for five, but load three from fixed future endpoints below.
    ptr=future_pointers(q)[3]
    runs=ptr.map(q.J_end_bat_score)-q.bat_score_before
    known=ptr.notna()&ptr.map(q.pa_end_state_confirmed).eq(True)&q.bat_score_before.notna()&runs.ge(0)
    q["future3_runs"]=runs.where(known)
    # Old pitcher information, not identity or velocity of the incoming pitcher.
    physical=pitch_indicators(raw)
    byraw=physical.groupby(["game_pk","pitcher"],sort=False).cumcount()
    physical["cumulative_pitches"]=byraw+1
    lasts=physical.groupby(KEY).last()
    prior_keys=pd.MultiIndex.from_arrays([q.game_pk,prior_index.map(q.at_bat_number)])
    q["old_pitch_count"]=lasts.cumulative_pitches.reindex(prior_keys).to_numpy()
    q["old_p_throws"]=lasts.p_throws.reindex(prior_keys).to_numpy()
    first=q.groupby(group,sort=False).pitcher_start.transform("first")
    q["old_role"]=(old.eq(pd.to_numeric(first,errors="coerce"))).astype(int)
    q["old_pitch_count_bin"]=np.floor(q.old_pitch_count/20)
    q["continuation_later_changed"]=q.exposure.eq(0)&q.multi_pitcher_pa.eq(1)
    return q


def endpoint_scores(source,p,partition):
    e=source.read(source.e2/"pa_end_state_supplemented_2026.csv",KEY+["home_score_after","away_score_after"],partition,True)
    ix=pd.MultiIndex.from_frame(p[KEY]);e=e.set_index(KEY).reindex(ix).set_axis(p.index)
    return e.away_score_after.where(p.inning_topbot.eq("Top"),e.home_score_after)


def contrast(q,mask,exposure,name,partition,s="S0",extra=False):
    state=states(q,s)
    if extra:
        state=state[["inning","inning_topbot","score_diff","outs_before","runner_state"]].copy()
        state["old_count_bin"]=q.old_pitch_count_bin;state["old_role"]=q.old_role;state["old_p_throws"]=q.old_p_throws;state["stand"]=q.stand
    if s in ["S2","S3"]:
        # Force old-player fields; incoming player information must not be used.
        state["pitcher_pitch_count_before"]=np.floor(q.old_pitch_count/20);state["p_throws"]=q.old_p_throws
        if s=="S3":state["pitcher_start"]=q.old_pitcher
    d=state.assign(exposure=exposure,num=q.future3_runs,den=1.,game_pk=q.game_pk,actor=q.old_pitcher)
    r,k=standardized(d[mask],list(state));r.update(comparison=name,partition=partition,state=s,adjustment="predecision_extra" if extra else "state",family=partition+"/"+("main" if s=="S0" and not extra else "sensitivity"))
    return r,k


def run(source,parts,out):
    d=out/"J2";d.mkdir(exist_ok=True);results=[];ledgers=[];audits=[];descriptive=[];strict=[];counts=[]
    for partition,p,raw in parts:
        p=p.copy();p["J_end_bat_score"]=endpoint_scores(source,p,partition)
        ledger,coverage,supp=reconstruct(source,p,raw,partition)
        write_csv(coverage,d,f"PBP_coverage_{partition}");write_csv(ledger,d,f"pitcher_change_ledger_{partition}")
        q=decision_table(p,ledger,raw)
        write_csv(q[KEY+["exposure","event_id","old_pitcher","two_hits_old_pitcher","recent_runs_old","change_kind","old_pitch_count","old_p_throws","old_role","future3_runs","continuation_later_changed"]],d,f"decision_opportunities_{partition}")
        core=q.J_anchor&q.exposure.notna()
        definitions=[("overall",core,q.exposure),("F30_same_pitcher_two_hits",core&q.two_hits_old_pitcher,q.exposure),("F31_recent3_runs_exploratory",core&q.exposure.eq(1)&q.recent_runs_old.notna(),q.recent_runs_old.gt(0).astype(float)),("F32_official_half_position",core&q.exposure.eq(1)&q.change_kind.isin(["half_start","between_PA"]),q.change_kind.eq("between_PA").astype(float))]
        for name,mask,exposure in definitions:
            for s in ["S0","S2","S3"]:
                r,k=contrast(q,mask,exposure,name,partition,s);results.append(r)
                if len(k):write_csv(k,d,f"support_{partition}_{name}_{s}")
            r,k=contrast(q,mask,exposure,name,partition,extra=True);results.append(r)
        # Original F30 is a different exposure definition: preserve it verbatim.
        same=p.last_pa_half_inning_index.eq(p.half_inning_index)
        q["old_F30_Y"]=source.read(source.ydir/"future_outcome_Y_2026.csv",KEY+["Y_next_3pa_runs_interval"],partition,True).set_index(KEY).reindex(pd.MultiIndex.from_frame(q[KEY])).Y_next_3pa_runs_interval.to_numpy()
        qq=q.copy();qq.future3_runs=qq.old_F30_Y
        mask=p.J_anchor&p.multi_batter_pa.eq(0)&p.team_consecutive_hits.ge(2)&same
        r,k=contrast(qq,mask,p.pitcher_change_flag,"F30_original_F_definition",partition);r["family"]=partition+"/strict_F";strict.append(r)
        # The original event eligibility is kept, including its missing WE limitation.
        original=source.additional(source.rebuilt/"future_outcome_build_20261127/intervention_future_outcome_2026.csv",["event_id","at_bat_number","event_type","runs_before_change","event_outs","pitcher_change_mid_pa","pre_first","Y_next_3pa_runs_interval","event_runner_state","event_team_score","event_opponent_score"],partition,dtype={"event_runner_state":str})
        original=original[original.event_type.eq("pitcher_change")].copy();original["canonical_id"]=original.event_id.map(lambda x:"mlb/"+"/".join(x.split("/")[1:4]))
        ee=source.additional(source.e2/"event_analysis_eligibility_2026.csv",["event_id","event_core_eligible","event_batting_WE"],partition)
        es=source.read(source.e2/"event_state_supplemented_2026.csv",["event_id","confirmed_flag"],partition,True)
        original=original.merge(ee.rename(columns={"event_id":"canonical_id"}),on="canonical_id",how="left",validate="many_to_one").merge(es.rename(columns={"event_id":"canonical_id"}),on="canonical_id",how="left",validate="many_to_one")
        original=original.merge(p[KEY+["inning","inning_topbot","score_diff","outs_before","runner_state"]],on=KEY,how="left",validate="many_to_one")
        original["runner_state"]=original.event_runner_state.astype("string").str.zfill(3);original["outs_before"]=original.event_outs;original["score_diff"]=original.event_team_score-original.event_opponent_score
        mask=original.event_core_eligible.eq(True)&original.confirmed_flag.eq(True)
        for num,A,B in [(31,original.runs_before_change.gt(0),original.runs_before_change.eq(0)),(32,original.event_outs.gt(0)|original.pitcher_change_mid_pa.eq(1),original.event_outs.eq(0)&original.pre_first.eq(1))]:
            st=states(original);v=st.assign(exposure=np.select([A,B],[1.,0.],default=np.nan),num=original.Y_next_3pa_runs_interval,den=1.,game_pk=original.game_pk)
            r,k=standardized(v[mask],list(st));r.update(partition=partition,comparison=f"F{num}_original_F_definition",family=partition+"/strict_F",state="S0");strict.append(r)
        # Event-position audit and pre/post descriptive outcomes remain separate from controls.
        for kind,g in ledger.groupby("kind"):
            counts.append(dict(partition=partition,kind=kind,detected=len(g),matched=int(g.status.eq("confirmed").sum()),initial=int(g.status.eq("initial_appearance").sum()),unknown=int(g.status.eq("unmatched").sum()),usable_PA_start=int(q.event_id.isin(g.loc[g.status.eq("confirmed"),"event_id"]).sum()) if kind!="mid_PA" else 0))
        index=p.set_index(KEY);axes=future_pointers(add_axes(p));bg=aggregates(pitch_indicators(raw));defense_groups={(g,t):v for (g,t),v in p.groupby(["game_pk","fielding_team"],sort=False)};look={k:i for i,k in enumerate(pd.MultiIndex.from_frame(p[KEY]))}
        for e in ledger[ledger.status.eq("confirmed")].itertuples():
            i=look.get((e.game_pk,e.at_bat_number))
            if i is None:continue
            a=p.iloc[i];defrows=defense_groups[(e.game_pk,a.fielding_team)];prior=defrows[(defrows.at_bat_number<e.at_bat_number)&pd.to_numeric(defrows.pitcher_end,errors="coerce").eq(e.pitcher_before)&defrows.is_completed.eq(1)].tail(3)
            targets=axes.loc[i,[1,2,3]].dropna().astype(int)
            after=p.loc[targets] if len(targets)==3 else p.iloc[0:0]
            for phase,g in [("before",prior),("after",after)]:
                keys=pd.MultiIndex.from_frame(g[KEY]);behavior=bg.reindex(keys)
                type_share=behavior.FF_n.sum()/behavior.typed_n.sum() if behavior.typed_n.sum()>0 else np.nan
                descriptive.append(dict(FF_share=type_share,event_id=e.event_id,partition=partition,kind=e.kind,phase=phase,PA=len(g),runs_attached=g.J_runs.sum(min_count=len(g)) if len(g) else np.nan,hits=g.Y_current_pa_hit.mean(),walks=g.events.eq("walk").mean() if len(g) else np.nan,K=g.Y_current_pa_strikeout.mean(),reach=g.Y_current_pa_reached.mean(),velocity=g.Y_avg_velocity.mean(),zone=g.Y_zone_pct.mean(),WE=g.batting_we_before.mean(),RE=g.re_before.mean(),pitch_count=g.Y_actual_pitches.sum(min_count=len(g)) if len(g) else np.nan,window="whole_PA_includes_prechange_portion" if e.kind=="mid_PA" and phase=="after" else "three_PA_if_observed"))
        # Exact event-time remainder for mid-PA changes is separately preserved from whole-PA windows.
        mid=ledger[ledger.kind.eq("mid_PA")].merge(original[["canonical_id","Y_next_3pa_runs_interval"]],left_on="event_id",right_on="canonical_id",how="left",validate="one_to_many")
        qlookup=q.set_index(KEY)
        extra=[]
        for e in mid.itertuples():
            key=(e.game_pk,e.at_bat_number)
            if key not in qlookup.index:extra.append(np.nan);continue
            start=qlookup.loc[key]
            score=e.away_score_before if e.inning_topbot=="Top" else e.home_score_before
            v=start.future3_runs+start.bat_score_before-score
            extra.append(v if e.status=="confirmed" and pd.notna(v) and v>=0 else np.nan)
        mid["J_event_time_next3_PA_runs"]=extra
        write_csv(mid,d,f"mid_PA_event_time_windows_{partition}")
        ledgers.append(ledger)
        audits.append(dict(partition=partition,games=p.game_pk.nunique(),PBP_usable=int(coverage.available.sum()),official_events=len(ledger),supplemented_events=len(supp),supplemented_not_in_replay=int((~supp.event_id.isin(ledger.event_id)).sum()),decision_treated=int((core&q.exposure.eq(1)).sum()),decision_control=int((core&q.exposure.eq(0)).sum()),control_later_mid_PA_change=int((core&q.continuation_later_changed).sum()),missing_future3=int((core&q.future3_runs.isna()).sum())))
        print("J2",partition,audits[-1],flush=True)
    write_csv(correct(pd.DataFrame(results)),d,"intervention_comparisons")
    write_csv(correct(pd.DataFrame(strict)),d,"F30_F31_F32_original_definitions")
    write_csv(pd.DataFrame(counts),d,"change_type_counts")
    write_csv(pd.DataFrame(audits),d,"reconstruction_audit")
    desc=pd.DataFrame(descriptive);write_csv(desc,d,"event_pre_post_descriptive")
    numeric=desc.select_dtypes(include="number").columns.tolist()
    write_csv(desc.groupby(["partition","kind","phase"])[numeric].mean().reset_index(),d,"pre_post_summary")
