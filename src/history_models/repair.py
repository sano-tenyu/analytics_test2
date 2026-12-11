"""H2 impact ledger, predeclared H4 sensitivity analysis and handoff."""
import json
import joblib
from pathlib import Path
import numpy as np
import pandas as pd
from baseline_models.data import write_csv, digest
from baseline_models.design import KEY, OUTCOMES, SETS
from .design import HSETS, features
from .modeling import train_and_predict, attach_pair, paired_summary
from .missingness import reasons

CHANGED = ("h_cs_prior_interval", "h_wp_prior_interval")


def feature_comparison(p, partition, out):
    rows = []
    for c in sorted(set(sum(HSETS.values(), []))):
        if c not in p:
            continue  # fold-specific RE24 checked independently by the saved S reloads/mapper.
        old = p["old_" + c] if c in CHANGED else p[c]
        new = p[c]
        same = old.eq(new) | (old.isna() & new.isna())
        changed = ~same
        rows.append(dict(partition=partition, feature=c, n=len(p), unchanged=int(same.sum()),
            changed=int(changed.sum()), changed_games=int(p.loc[changed,"game_pk"].nunique()),
            zero_to_value=int((old.eq(0)&new.notna()&new.ne(0)).sum()),
            value_to_zero=int((old.notna()&old.ne(0)&new.eq(0)).sum()),
            missing_to_zero=int((old.isna()&new.eq(0)).sum()),
            missing_to_nonzero=int((old.isna()&new.notna()&new.ne(0)).sum()),
            value_to_missing=int((old.notna()&new.isna()).sum()),
            old_missing=int(old.isna().sum()), new_missing=int(new.isna().sum())))
    write_csv(pd.DataFrame(rows),out,"h2_feature_comparison_"+partition)
    cols = KEY+["game_date","dataset_split","core_analysis_eligible"] + list(dict.fromkeys(SETS["S3"]+[d["column"] for d in OUTCOMES.values()]))
    # Train/validation-only fingerprint, no test outcomes are materialized.
    (out/f"h2_{partition}_state_target_fingerprint.json").write_text(json.dumps(dict(rows=len(p),games=p.game_pk.nunique(),
        columns=cols, hash=pd.util.hash_pandas_object(p[cols],index=False).sum().item().__str__(),
        input_identity="verbatim partition records; S/Y generation unchanged"),indent=2))
    selected = p[KEY + list(CHANGED) + ["old_"+c for c in CHANGED] + ["common_"+y for y in OUTCOMES]]
    write_csv(selected,out,"h2_repaired_features_"+partition)


def save_plan(out, previous):
    plan = dict(previous=str(Path(previous).resolve()), changed_features=list(CHANGED),
        unchanged="fixed splits, S/Y, cohorts, grid, candidate parameters, selection rule, 3 forward folds, seed 20261204, bootstrap 300",
        reuse="only models not consuming changed features; serialized predictions verified against repaired input",
        sensitivity={"A":"repaired H4, unchanged imputation; main grid",
                     "B":"H4 with both prior interval statuses confirmed_event/confirmed_no_event; no age exclusion",
                     "C":"common cohort, H4 plus predeclared missing-cause indicators; auxiliary only",
                     "D":"all eight H4 values present, selected population; auxiliary only"},
        sensitivity_models="Y2/Y4, S0, hist/base, paired refit S0, fixed before validation access",
        final_test="disabled; key-only byte router does not parse test Y; no L execution")
    (out/"h2_plan_frozen.json").write_text(json.dumps(plan,indent=2))


def h4_missing(p, split):
    rows = []
    for y in ("Y2","Y4"):
        q=p[p["common_"+y]]
        for feature in HSETS["H4"]:
            r=reasons(q,feature)
            for value,n in r[q[feature].isna()].value_counts().items():
                rows.append(dict(partition=split,y_name=y,feature=feature,n=len(q),missing_rows=int(n),reason=value))
        rows.append(dict(partition=split,y_name=y,feature="H4_complete",n=len(q),missing_rows=int(q[HSETS["H4"]].isna().any(axis=1).sum()),reason="any_H4_missing"))
    return rows


def sensitivity(source,out,train,val):
    import joblib
    from baseline_models.models import predict
    from .design import HSETS
    rows, distributions = [], []
    # Added only for this auxiliary experiment; not part of original H grid/selection.
    status_cols = ["h2_no_prior_interval", "h2_record_unknown", "h2_no_prior_pitcher", "h2_no_prior_change"]
    HSETS["H4C"] = HSETS["H4"] + status_cols
    def decorate(p):
        p=p.copy()
        cs,wp=p.h_cs_reason,p.h_wp_reason
        p[status_cols[0]]=(cs.eq("no_prior_interval")|wp.eq("no_prior_interval")).astype(float)
        p[status_cols[1]]=(~cs.isin(["confirmed_event","confirmed_no_event","no_prior_interval"])|~wp.isin(["confirmed_event","confirmed_no_event","no_prior_interval"])).astype(float)
        p[status_cols[2]]=p.ptr_pitcher_1.isna().astype(float)
        p[status_cols[3]]=p.h_age_pitch_change.isna().astype(float)
        return p
    train,val=decorate(train),decorate(val)
    try:
        for y in ("Y2","Y4"):
            for condition in ("B","C","D"):
                def subset(p):
                    mask=p["common_"+y].copy()
                    if condition=="B":
                        mask &= p.h_cs_reason.isin(["confirmed_event","confirmed_no_event"]) & p.h_wp_reason.isin(["confirmed_event","confirmed_no_event"])
                    elif condition=="D":
                        mask &= p[HSETS["H4"]].notna().all(axis=1)
                    return p[mask]
                tr,va=subset(train),subset(val)
                for split,p in [("train",tr),("validation",va)]:
                    for group in ["inning","score_diff","outs_before","runner_state"]:
                        for level,n in p.groupby(group).size().items():
                            distributions.append(dict(y_name=y,condition=condition,partition=split,group=group,level=level,n=n,games=p.loc[p[group].eq(level),"game_pk"].nunique()))
                if min(len(tr),len(va))<100 or min(tr.game_pk.nunique(),va.game_pk.nunique())<20:
                    rows.append(dict(y_name=y,condition=condition,status="insufficient_data",n_train=len(tr),n_validation=len(va)))
                    continue
                h="H4C" if condition=="C" else "H4"
                base=dict(s="S0",h="H0",family="hist",cohort="common",tune="base",param=7,model_id=f"sensitivity_{condition}_S0_H0_hist")
                spec={**base,"h":h,"model_id":f"sensitivity_{condition}_S0_{h}_hist"}
                predictions=[]
                for candidate in (base,spec):
                    model,p,r=train_and_predict(tr,va,y,candidate,-2,"validation")
                    path=out/"models"/(y+"_"+candidate["model_id"]+".joblib")
                    joblib.dump(dict(pipeline=model,features=features(candidate),spec=candidate),path,compress=3)
                    reload=predict(joblib.load(path)["pipeline"],va[features(candidate)],"binary")
                    source.check(y+"_"+candidate["model_id"]+"_reload",np.allclose(reload,p.prediction_s_plus_h,atol=1e-12,rtol=0))
                    predictions.append(p)
                paired=attach_pair(predictions[1],predictions[0])
                write_csv(paired,out,f"h2_sensitivity_{y}_{condition}_predictions")
                for score in paired_summary(paired,"binary"):
                    rows.append(dict(y_name=y,condition=condition,status="evaluated",n_train=len(tr),n_validation=len(va),train_games=tr.game_pk.nunique(),validation_games=va.game_pk.nunique(),**score))
    finally:
        del HSETS["H4C"]
    write_csv(pd.DataFrame(rows),out,"h2_h4_sensitivity")
    write_csv(pd.DataFrame(distributions),out,"h2_h4_sensitivity_population")


def finish(source,out,train,val,selected):
    actions=pd.DataFrame(source.repair_actions)
    write_csv(actions,out,"h2_experiment_impact")
    write_csv(pd.DataFrame(source.safe_inputs.access),out,"h2_safe_input_access")
    missing=pd.DataFrame(h4_missing(train,"train")+h4_missing(val,"validation"))
    write_csv(missing,out,"h2_h4_missing_reasons")
    groups=[]
    for split,p in [("train",train),("validation",val)]:
        cov=next(c for c in source.pbp_coverage if c.partition.eq(split).all()).set_index("game_pk")
        for y in ("Y2","Y4"):
            q=p[p["common_"+y]].copy()
            q["acquisition"]=q.game_pk.map(cov.kind)
            for group,t in q.groupby("acquisition"):
                for c in HSETS["H4"]:
                    groups.append(dict(partition=split,y_name=y,acquisition=group,feature=c,n=len(t),games=t.game_pk.nunique(),old_missing=int(t["old_"+c].isna().sum()) if c in CHANGED else int(t[c].isna().sum()),new_missing=int(t[c].isna().sum())))
        g=p.groupby("game_pk")[HSETS["H4"]].agg(lambda x:x.isna().sum()).reset_index()
        write_csv(g,out,"h2_h4_missing_by_game_"+split)
    write_csv(pd.DataFrame(groups),out,"h2_h4_missing_by_acquisition")
    old=pd.read_csv(source.repair_from/"h_summary.csv")
    new=pd.read_csv(out/"h_summary.csv")
    write_csv(old.merge(new,on=["y_name","metric"],suffixes=("_before","_after")),out,"h2_before_after_summary")
    if not (out/"h2_h4_sensitivity.csv").exists():
        sensitivity(source,out,train,val)
    else:
        verify_sensitivity(source,out,val)
    compare_saved_H(source.repair_from,out,selected)
    write_csv(pd.DataFrame(source.audits),out,"h2_validation_checks")
    if not all(r["passed"] for r in source.audits):
        raise ValueError("H2 audit failure")


def verify_sensitivity(source,out,val):
    from baseline_models.models import predict
    val=val.copy()
    cs,wp=val.h_cs_reason,val.h_wp_reason
    val["h2_no_prior_interval"]=(cs.eq("no_prior_interval")|wp.eq("no_prior_interval")).astype(float)
    val["h2_record_unknown"]=(~cs.isin(["confirmed_event","confirmed_no_event","no_prior_interval"])|~wp.isin(["confirmed_event","confirmed_no_event","no_prior_interval"])).astype(float)
    val["h2_no_prior_pitcher"]=val.ptr_pitcher_1.isna().astype(float)
    val["h2_no_prior_change"]=val.h_age_pitch_change.isna().astype(float)
    indexed=val.set_index(KEY,drop=False)
    for y in ("Y2","Y4"):
        for c in ("B","C","D"):
            p=pd.read_csv(out/f"h2_sensitivity_{y}_{c}_predictions.csv")
            q=indexed.loc[p.set_index(KEY).index]
            for h,target in [("H0","prediction_s_only"),("H4C" if c=="C" else "H4","prediction_s_plus_h")]:
                bundle=joblib.load(out/"models"/f"{y}_sensitivity_{c}_S0_{h}_hist.joblib")
                predicted=predict(bundle["pipeline"],q[bundle["features"]],"binary")
                source.check(f"{y}_sensitivity_{c}_{h}_reload_from_export",np.allclose(predicted,p[target],rtol=0,atol=5e-13))
            source.check(f"{y}_sensitivity_{c}_Y_matches",np.array_equal(q[OUTCOMES[y]["column"]],p.y_true))


def compare_saved_H(previous,out,selected):
    """Reproduce old/new fixed-spec comparisons from saved predictions only."""
    oldselect=json.loads((previous/"h_selection_frozen.json").read_text())["selected"]
    before_after=[]
    for y in selected:
        d=OUTCOMES[y]
        mids={oldselect[y]["selected"]["model_id"],selected[y]["selected"]["model_id"]}
        for mid in mids:
            oldp=joblib.load(previous/"cache"/f"{y}_{mid}_-2.pkl")[0]
            newp=joblib.load(out/"cache"/f"{y}_{mid}_-2.pkl")[0]
            paired=attach_pair(newp,oldp)
            for r in paired_summary(paired,d["kind"]):
                before_after.append(dict(y_name=y,model_id=mid,comparison="new_H_minus_old_H_fixed_spec",**r))
    result=pd.DataFrame(before_after)
    write_csv(result,out,"h2_H_before_after_fixed_spec")
    return result
