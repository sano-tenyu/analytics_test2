"""Independent artifact checks and additional descriptive comparisons."""
from pathlib import Path
import argparse
import json

import joblib
import numpy as np
import pandas as pd

import pitcher_r35_prepare as p


def verify(output):
    c=json.loads((output/"analysis_contract.json").read_text())
    allow=pd.read_csv(output/"allowed_games.csv")
    index=allow.set_index("game_pk").dataset_split
    raw=[joblib.load(output/f"{x}_features.joblib") for x in ["pa","pitch","appearance"]]
    pa,pitch,app=raw
    scores=pd.read_csv(output/"prediction_comparisons.csv")
    horizons=pd.read_csv(output/"fixed_horizon_results.csv")
    residual_fit=pd.read_csv(output/"forward_residual_fit_dates.csv")
    next_half=pd.read_csv(output/"next_half_targets.csv.gz")
    pred=pd.read_csv(output/"paired_predictions.csv.gz",usecols=["game_pk","Y"])
    boot=pd.read_csv(output/"training_bootstrap.csv")
    official=pd.read_csv(output/"official_comparison.csv")
    eligible=pa.loc[pa.five_valid]
    h_checks=0
    h_mismatch=0
    lookup=pa.set_index(["game_pk","at_bat_number"])
    for shift in range(1,11):
        for outcome in ["reach","strikeout"]:
            selection=eligible.loc[eligible[f"{outcome}_h{shift}"].notna()]
            idx=pd.MultiIndex.from_arrays([selection.game_pk,selection[f"target_pa_h{shift}"]])
            matched=lookup.loc[idx]
            h_checks+=len(selection)
            h_mismatch+=np.count_nonzero(selection[f"{outcome}_h{shift}"].to_numpy()!=matched[outcome].to_numpy())
            h_mismatch+=np.count_nonzero(selection.terminal_appearance.to_numpy()!=matched.terminal_appearance.to_numpy())
    test={x: p.sha(Path(x))==h for x,h in c["hashes"].items()}
    c_pitch=pitch.loc[pitch.previous_pitch_order.notna()]
    facts={
        "branch":p.git("branch","--show-current")==c["branch"],
        "head":p.git("rev-parse","HEAD")==c["head"],
        "main":p.git("rev-parse","main")==c["main"],
        "split_counts":allow.dataset_split.value_counts().to_dict()=={"train":1705,"validation":364},
        "only_allowed":all(x.game_pk.isin(index.index).all() for x in raw),
        "same_split":all(x.loc[x.dataset_split.notna(),"game_pk"].map(index).eq(x.dataset_split.dropna()).all() for x in raw),
        "official_counts":official.status.eq("match").all() and official.rows.eq(17577).all() and len(official)==3,
        "pa_key":not pa.duplicated(p.KEY).any(),
        "pitch_key":not pitch.duplicated(["game_pk","event_order"]).any(),
        "appearance_key":app.appearance_id.is_unique,
        "ahead_previous_PA":eligible.event_order.gt(eligible.prior_terminal).all(),
        "ahead_previous_pitch":c_pitch.event_order.gt(c_pitch.previous_pitch_order).all(),
        "ahead_previous_pitcher":app.entry_event_order.gt(app.predecessor_exit).where(app.predecessor_exit.notna(),True).all(),
        "ahead_previous_offense":app.entry_event_order.gt(app.attack_last_event_order).where(app.attack_runs.notna(),True).all(),
        "ahead_previous_appearance":all(app.loc[app[f"app_zero_L{i}"].notna(),f"prior_exit_L{i}"].lt(
            app.loc[app[f"app_zero_L{i}"].notna(),"entry_ts"]).all() for i in range(1,6)),
        "triangle_inequality":eligible.norm.le(eligible.path_length+1e-10).all(),
        "same_pa_at_h1":eligible.target_pa_h1.eq(eligible.at_bat_number).all(),
        "future_PA_same_appearance":h_checks>0 and h_mismatch==0,
        "same_pitch_at_h1":pitch.target_pitch_h1.eq(pitch.event_order).all(),
        "missing_pitch_future_remains_missing":pitch.loc[pitch.target_pitch_h20.isna(),"velocity_h20"].isna().all(),
        "same_appearance_at_h1":app.loc[app.target_appearance_h1.notna(),"target_appearance_h1"].eq(
            app.loc[app.target_appearance_h1.notna(),"appearance_id"]).all(),
        "predictions_validation_scope":pred.game_pk.map(index).eq("validation").all() and pred.Y.notna().all(),
        "arithmetic":all(np.allclose(x.difference,x.h_loss-x.s_loss,equal_nan=True) for x in [scores,horizons]),
        "bootstrap_completed":len(boot)==100 and boot.delta.notna().all(),
        "protected_hashes":all(test.values()),
        "forward_residual_fit_before_target":residual_fit.fit_until.lt(residual_fit.eval_from).all(),
        "next_half_strictly_later":next_half.loc[next_half.next_half_index.notna(),"next_half_index"].gt(
              next_half.loc[next_half.next_half_index.notna(),"half_index"]).all(),
    }
    p.dump(output/"independent_audit.json",{"checks":{k:bool(v) for k,v in facts.items()},
           "hashes_verified":len(test),"pa_horizon_pairs_checked":h_checks,"pa_horizon_mismatches":int(h_mismatch),
           "final360_content_reads":0})
    if not all(facts.values()):
        raise ValueError([k for k,v in facts.items() if not v])
    print(len(facts),"audit checks passed")


def describe(output):
    pa,ps,ap=[joblib.load(output/f"{x}_features.joblib") for x in ["pa","pitch","appearance"]]
    warm=json.loads((output/"analysis_contract.json").read_text())["warmup"]
    early=pd.read_csv(output/"allowed_games.csv").set_index("game_pk").dataset_split
    p.save(output,"PA_origin_coverage.csv",pa.assign(split=pa.game_pk.map(early)).groupby("split").agg(
        rows=("game_pk","size"),confirmed=("confirmed","sum"),pure=("pure","sum"),known_five=("five_valid","sum")).reset_index())
    z=pa[pa.five_valid & pa.game_date.gt(warm)].copy()
    z["day_bin"]=z.pitcher_rest.fillna(-1).clip(-1,5)
    z["start_or_relief"]=z.official_starter.map({1:"starter",0:"relief"})
    z["opposing_sign"]=(z.W5*z.R5).lt(0)
    z["half_clock_change"]=z.half_id.ne(z.groupby("terminal_appearance").half_id.shift())
    z["reinforced"]=(z.W_L1*(z.W5-z.W_L1)+z.R_L1*(z.R5-z.R_L1)).gt(0)
    z["last_increment_norm"]=np.hypot(z.W_L1,z.R_L1)
    z["before_increment_norm"]=np.hypot(z.W5-z.W_L1,z.R5-z.R_L1)
    z["amplified"]=np.hypot(z.W5,z.R5)>z.before_increment_norm
    z["next_same_pitcher_PA"]=z.target_pa_h2.notna()
    for name in ["day_bin","start_or_relief","opposing_sign","half_clock_change","reinforced","amplified","next_same_pitcher_PA"]:
        p.save(output,f"condition_{name}.csv",z.groupby(["dataset_split",name]).agg(
            n=("game_pk","size"),reach=("reach","mean"),strikeout=("strikeout","mean"),W=("W5","mean"),R=("R5","mean")).reset_index())
    pp=ap.loc[ap.game_date.gt(warm)].copy()
    pp["predecessor_known"]=pp.predecessor_exit.notna()
    p.save(output,"entry_transition_summary.csv",pp.groupby(["dataset_split","official_starter","predecessor_known"]).agg(
            rows=("game_pk","size"),observed_first_PA=("reach_first","count"),reach_first=("reach_first","mean"),
            velocity=("first_velocity","mean"),zero=("zero","mean")).reset_index())
    p.save(output,"entry_save_descriptive.csv",pp.groupby(["dataset_split","research_entry_save_related_status","official_save_status"],
            dropna=False).agg(entries=("appearance_id","size"),lead_maintained=("research_lead_maintained","mean")).reset_index())
    s=ps.loc[ps.game_date.gt(warm)].copy()
    s["switch_half"]=s.same_pitch_gap.gt(120)
    p.save(output,"pitch_clock_summary.csv",s.groupby(["dataset_split","switch_half"]).agg(n=("game_pk","size"),
           median_gap=("same_pitch_gap","median"),velocity=("velocity","mean")).reset_index())
    p.save(output,"appearance_horizon_days.csv",pd.concat(
           [pp.groupby("dataset_split")[f"days_h{i}"].agg(["count","median","min","max"]).assign(h=i).reset_index()
            for i in range(1,6)]))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--output",required=True,type=Path)
    cli.add_argument("--stage",required=True,choices=["verify","describe"])
    args=cli.parse_args()
    assert p.git("branch","--show-current")=="development_20"
    globals()[args.stage](args.output)
