"""Read-only audit of sealed train/validation artifacts; write a new review version."""
import hashlib
import json
import subprocess
from pathlib import Path
import pandas as pd
import joblib

REPO = Path.cwd()
BASE = REPO / "output"
OLD = BASE / "phase_k_r3_1_pitcher_appearance_dataset_20261218_r2"
K = BASE / "phase_k_m_indicator_validation_20261216"
OUT = BASE / "phase_k_r3_2_comprehensive_review_20261218"
def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
def save(name, df):
    df.to_csv(OUT / (name + ".csv"), index=False)
def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()
def read(name):
    return pd.read_csv(OLD / (name + ".csv.gz"), low_memory=False)

def audit():
    assert git("branch","--show-current") == "development_13"
    assert subprocess.run(["git","merge-base","--is-ancestor","4485c1a","HEAD"]).returncode == 0
    manifest = json.loads((OLD/"dataset_manifest.json").read_text())
    for name,digest in manifest.items():
        if name.endswith(".csv.gz"):
            assert sha(OLD/name)==digest, name
    OUT.mkdir(exist_ok=False)
    # The input manifest was created by R3-1 after the fixed split restriction.
    app = read("pitcher_appearances")
    assert app.dataset_split.isin(["train","validation"]).all()
    assert app.groupby("dataset_split").game_pk.nunique().to_dict()=={"train":1705,"validation":364}
    allowed=set(app.game_pk)
    inventory=[];variables=[]
    for name in sorted(n for n in manifest if n.endswith(".csv.gz")):
        d=pd.read_csv(OLD/name,low_memory=False)
        if "game_pk" in d: assert set(d.game_pk.dropna())<=allowed
        table=name.removesuffix(".csv.gz")
        inventory.append(dict(table=table,path=str(OLD/name),rows=len(d),columns=len(d.columns),scope="train/validation verified" if "game_pk" in d else "R3-1 sealed derived",full_row_duplicates=int(d.duplicated().sum()),source="K-R3-1"))
        for c in d:
            variables.append(dict(table=table,column=c,dtype=str(d[c].dtype),rows=len(d),missing=int(d[c].isna().sum()),missing_rate=float(d[c].isna().mean()),distinct=int(d[c].nunique()),min_value=d[c].min() if pd.api.types.is_numeric_dtype(d[c]) else None,max_value=d[c].max() if pd.api.types.is_numeric_dtype(d[c]) else None))
    for split in ["train","validation"]:
        path=K/f"{split}_decorated.joblib"
        assert sha(path)==(K/f"{split}_decorated.joblib.sha256").read_text().strip()
        obj=joblib.load(path)
        if isinstance(obj,pd.DataFrame): frames={"PA":obj}
        elif isinstance(obj,dict): frames={k:v for k,v in obj.items() if isinstance(v,pd.DataFrame)}
        elif isinstance(obj,(tuple,list)): frames={str(i):v for i,v in enumerate(obj) if isinstance(v,pd.DataFrame)}
        else: frames={}
        for label,d in frames.items():
            table=f"{split}_{label}"
            if "game_pk" not in d: continue
            assert set(d.game_pk.dropna())<=set(app.loc[app.dataset_split.eq(split),"game_pk"])
            inventory.append(dict(table=table,path=str(path),rows=len(d),columns=len(d.columns),scope=split,source="K sealed",full_row_duplicates=None))
            for c in d:
                variables.append(dict(table=table,column=c,dtype=str(d[c].dtype),rows=len(d),missing=int(d[c].isna().sum()),missing_rate=float(d[c].isna().mean())))
    inv=pd.DataFrame(inventory); var=pd.DataFrame(variables)
    save("dataset_inventory",inv)
    dictionary=pd.read_csv(OLD/"data_dictionary.csv").rename(columns={"table_name":"table","column_name":"column"})
    save("variable_dictionary",var.merge(dictionary,on=["table","column"],how="left"))
    save("missingness_summary",var)
    save("dataset_relationships",dictionary.loc[dictionary.foreign_key.notna(),["table","column","foreign_key"]])
    save("data_availability_timeline",dictionary[["table","column","available_at","analysis_origin"]])
    save("missingness_reason_registry",dictionary[["table","column","missing_value_meaning","known_limitation"]])
    ev=read("pitcher_appearance_events")
    context=read("pitcher_appearance_context")
    comp=read("official_record_mismatches")
    pa=read("pitcher_appearance_pa_map")
    # Terminal runner-only events can be official complete plays without BF.
    terminal=ev.loc[ev.pa_terminal].copy()
    terminal["runner_only_candidate"]=terminal.pa_result.str.contains("caught_stealing|pickoff|stolen_base|wild_pitch|passed_ball|balk|other_advance|runner",case=False,na=False)
    candidate=terminal.groupby("appearance_id").runner_only_candidate.sum()
    bf=comp.loc[comp.metric.eq("battersFaced")].copy()
    bf["runner_only_terminal_candidates"]=bf.appearance_id.map(candidate).fillna(0).astype(int)
    bf["mixed_pa_count"]=bf.appearance_id.map(pa.groupby("appearance_id").mixed_pitcher.sum()).fillna(0).astype(int)
    bf["candidate_difference_after_runner_exclusion"]=bf.difference-bf.runner_only_terminal_candidates
    save("pitcher_batters_faced_discrepancies",bf)
    save("bf_candidate_events",terminal.loc[terminal.appearance_id.isin(bf.appearance_id)&terminal.runner_only_candidate])
    outs=comp.loc[comp.metric.eq("outs")];save("pitcher_outs_discrepancies",outs)
    save("outs_event_evidence",ev.loc[ev.appearance_id.isin(outs.appearance_id)])
    unmapped=app.loc[~app.appearance_id.isin(context.appearance_id)]
    save("pitcher_entry_event_audit",unmapped)
    save("entry_related_game_events",ev.loc[ev.game_pk.isin(unmapped.game_pk)])
    acq=read("acquisition_log")
    v=app.groupby(["game_pk","dataset_split"],as_index=False).agg(venue_id=("venue_id","first"),appearances=("appearance_id","size")).merge(acq[["game_pk","kind","path"]],on="game_pk",validate="one_to_one")
    v["cause"]=v.venue_id.isna().map({True:"metadata unavailable in R3-1",False:"feed venue available"})
    v.loc[v.venue_id.isna()&v.kind.ne("feed"),"cause"]="boxscore-only cache omits gameData.venue"
    save("venue_id_audit",v)
    # Verified game-ID mapping usable by later state inputs; no guessing missing venue.
    save("venue_game_id_mapping",v[["game_pk","dataset_split","venue_id","cause"]])
    p06=pd.read_csv(OLD/"P06_readiness.csv")
    assert set(p06.game_pk)<=allowed
    save("p06_cohort_flow",p06.groupby(["dataset_split","P06_analysis_status","entry_save_related_proxy_status"],dropna=False).size().reset_index(name="n"))
    save("p06_proxy_official_crosswalk",pd.crosstab(p06.entry_save_related_proxy_status.fillna("unknown"),p06.official_save_status.fillna("unknown")).reset_index())
    save("pitcher_hypothesis_registry",pd.read_csv(OLD/"pitcher_hypotheses.csv"))
    save("future_horizon_coverage",pd.read_csv(BASE/"phase_j_temporal_intervention_behavior_20261216/J1/horizon_observation_rates.csv"))
    check={
      "fixed_split":True,"unique_appearance":bool(app.appearance_id.is_unique),"unique_event":bool(ev.event_id.is_unique),
      "event_appearance_fk_unmatched":int((~ev.appearance_id.isin(app.appearance_id)).sum()),
      "unique_context":bool(context.appearance_id.is_unique),
      "event_order_duplicates":int(ev.duplicated(["game_pk","event_order"]).sum()),
      "WE_out_of_range":int((~ev.home_WE_before.between(0,1)&ev.home_WE_before.notna()).sum()+(~ev.home_WE_after.between(-1e-7,1+1e-7)&ev.home_WE_after.notna()).sum()),
      "WPA_arithmetic_mismatch":int(((ev.home_WE_after-ev.home_WE_before-ev.home_WPA_pitch).abs()>1e-8).sum()),
      "RE24_available":int(ev.attack_RE24_pa.notna().sum()),"RE24_nonterminal":int((ev.attack_RE24_pa.notna()&~ev.pa_terminal).sum()),
      "BF_mismatches":int(bf.status.eq("mismatch").sum()),"BF_runner_only_exclusion_matches":int((bf.status.eq("mismatch")&bf.candidate_difference_after_runner_exclusion.eq(0)).sum()),
      "outs_mismatches":int(outs.status.eq("mismatch").sum()),"unmapped_appearances":len(unmapped),
      "venue_known_games":int(v.venue_id.notna().sum()),"venue_missing_games":int(v.venue_id.isna().sum()),
      "venue_missing_appearances":int(app.venue_id.isna().sum()),
      "p06_official_observed":int(p06.P06_observed_official_save_or_blown.sum()),
      "p06_proxy_eligible":int(p06.entry_save_related_proxy_status.eq("eligible").sum()),
      "tables":len(inv),"column_instances":len(var),"unique_column_names":int(var.column.nunique()),
      "final360_reads":0,"model_fits":0,"hypothesis_tests":0}
    (OUT/"final_audit.json").write_text(json.dumps(check,indent=2,ensure_ascii=False))
    (OUT/"run_manifest.json").write_text(json.dumps({"branch":git("branch","--show-current"),"HEAD":git("rev-parse","HEAD"),"inputs":str(OLD),"verified_R3_1_hashes":sum(n.endswith(".csv.gz") for n in manifest)},indent=2))
    print(json.dumps(check,indent=2))
if __name__=="__main__":
    audit()
