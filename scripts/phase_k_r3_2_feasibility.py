import pandas as pd
from phase_k_r3_2_audit import OUT, read, save
def main():
    a=read("pitcher_appearances")
    seg=read("pitcher_appearance_segments")
    follow=read("pitcher_segment_followup")
    print(follow.groupby(["origin","direction","observed"]).size())
    nextattack=follow.loc[follow.direction.eq("attack") & follow.observed.eq(True)]
    if nextattack.empty:
        print(follow.direction.value_counts())
    out=read("pitcher_appearance_outcomes")
    hist=read("pitcher_appearance_history")
    nxt=read("pitcher_next_appearance")
    fire=read("pitcher_fireman_opportunities")
    ev=read("pitcher_appearance_events")
    p06=pd.read_csv(OUT/"p06_cohort_flow.csv")
    rows=[]
    def add(p,n,unit,criteria,remaining):
        rows.append((p,n,unit,criteria,remaining))
    for direction,n in follow.groupby("direction")["observed"].sum().items():
        print(direction,n)
    # Candidate availability only. No group outcome estimates or hypothesis tests.
    attack=follow.loc[follow.direction.str.contains("attack",case=False)&follow.observed.eq(True)].merge(seg,on=["segment_id","appearance_id","game_pk"],validate="many_to_one")
    add("P01",len(attack),"segment origin","next attack observed","observed runs state QC, exact comparison grouping")
    add("P02",int((attack.runs.eq(0)&attack.end_outs.eq(3)).sum()),"segment origin","zero runs, three outs, next attack observed","full-half versus partial, baserunner subset")
    fire_known=fire.loc[fire.eligibility_status.eq("eligible")&fire.outcome.isin(["success","failure"])]
    add("P03",len(fire_known),"appearance","fireman eligible and outcome field present","confirmed runner resolution, next attack")
    terminals=ev.loc[ev.pa_terminal&ev.outs_after.eq(3)]
    add("P04",terminals.segment_id.nunique(),"segment","PA-terminal third out","next attack pitch linkage and K subset")
    add("P05",int((a.official_starter.eq(0)&a.appearance_id.ne("823317/115/607536")).sum()),"appearance","relief roster entries","exclude zero-pitch, require subsequent distinct pitcher")
    add("P06",int(p06.loc[p06.P06_analysis_status.eq("OUTCOME_AND_ATTACK_OBSERVED"),"n"].sum()),"appearance","official outcome and previous attack","post-game selection, proxy B separate")
    h=hist.merge(nxt,on=["appearance_id","game_pk"])
    add("P07",int((h.prior_appearance_count.gt(0)&h.next_appearance_id.notna()).sum()),"appearance","prior history and next appearance id","use next start origin; prior games timestamp")
    add("P08",ev.loc[ev.attack_LI_before.notna(),"segment_id"].nunique(),"segment","at least one LI","fixed LI summary and next outcomes")
    add("P09",int((a.official_starter.eq(0)&a.appearance_id.ne("823317/115/607536")).sum()),"appearance","relief roster entries","entry event and fixed first observation")
    add("P10",int(out.official_blown_save.eq(1).sum()),"appearance","official blown save","event-time lead-loss and future action observation")
    add("P11",ev.loc[ev.attack_RE24_pa.notna(),"segment_id"].nunique(),"segment","at least one PA RE24","complete metric boundary coverage and perspective")
    add("P12",int(out.entry_margin.notna().sum()),"appearance","mapped entry margin","role strata, future observation")
    save("pitcher_hypothesis_feasibility",pd.DataFrame(rows,columns=["hypothesis","candidate_count","unit","availability_rule","remaining_eligibility"]))
if __name__=="__main__":main()
