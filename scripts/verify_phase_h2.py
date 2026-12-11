"""Independent H2 verification against the historical H code using sealed inputs."""
import argparse,json,os,subprocess,sys,types
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.data import digest,write_csv
from baseline_models.design import KEY,SETS,OUTCOMES
from history_models.data import HistorySource,prepare_fold
from history_models.design import HSETS
from history_models.run import population


def verify(root,out):
    if not (out/"h2_validation_checks.csv").is_file():
        raise ValueError("Complete the H2 run before independent verification")
    # Historical feature construction only; it inherits the NEW fail-closed Source.
    body=subprocess.check_output(["git","show","5fce9f8:src/history_models/data.py"],text=True)
    module=types.ModuleType("history_models._h2_historical_features")
    module.__package__="history_models"
    exec(compile(body,"git:5fce9f8/history_models/data.py","exec"),module.__dict__)
    old=module.HistorySource(root);new=HistorySource(root)
    old.validation_open=new.validation_open=True
    oldtrain,newtrain=old.inputs("train"),new.inputs("train")
    oldval,newval=old.inputs("validation"),new.inputs("validation")
    checks=[];details=[]
    def check(name,passed):checks.append(dict(check=name,passed=bool(passed)))
    for split,a,b in [("train",oldtrain,newtrain),("validation",oldval,newval)]:
        population(old,a,split);population(new,b,split)
        check(split+"_exact_PA_keys_and_order",a[KEY].equals(b[KEY]))
        fitted=pd.read_csv(out/("h2_repaired_features_"+split+".csv"))
        for c in ("h_cs_prior_interval","h_wp_prior_interval"):
            check(split+"_fitted_H2_values_unchanged_"+c,np.allclose(fitted[c],b[c],rtol=0,atol=0,equal_nan=True))
        cols=list(dict.fromkeys(SETS["S3"]+[d["column"] for d in OUTCOMES.values()]+["dataset_split","core_analysis_eligible"]+["common_"+y for y in OUTCOMES]))
        for c in cols:
            check(split+"_unchanged_"+c,a[c].equals(b[c]))
        for c in [c for c in HSETS["H6"] if c in a and c not in ["h_cs_prior_interval","h_wp_prior_interval"]]:
            check(split+"_unchanged_"+c,a[c].equals(b[c]))
    # Fold-dependent RE24 must also remain identical, independently recomputed.
    at,av,_,_=module.prepare_fold(oldtrain,oldval)
    bt,bv,_,_=prepare_fold(newtrain,newval)
    for split,a,b in [("train",at,bt),("validation",av,bv)]:
        for c in ["re_before","li_before","h_re24_1","h_re24_3","h_re24_5"]:
            check(split+"_nested_unchanged_"+c,np.allclose(a[c],b[c],rtol=0,atol=0,equal_nan=True))
    for partition,p in [("train",newtrain),("validation",newval)]:
        for c in ["h_cs_prior_interval","h_wp_prior_interval"]:
            r=p["h_cs_reason" if "_cs_" in c else "h_wp_reason"]
            check(partition+"_"+c+"_absence_is_zero",p.loc[r.eq("confirmed_no_event"),c].eq(0).all())
            check(partition+"_"+c+"_unknown_is_NaN",p.loc[~r.isin(["confirmed_no_event","confirmed_event"]),c].isna().all())
    manifest=json.loads((out/"h_run_spec.json").read_text())["inputs"]
    check("original_and_safe_input_fingerprints_unchanged",all(digest(p)==v for p,v in manifest.items()))
    # Check all reused artifacts, not merely the selected models.
    impact=pd.read_csv(out/"h2_experiment_impact.csv")
    previous=Path(json.loads((out/"h2_plan_frozen.json").read_text())["previous"])
    for row in impact[(impact.fold.eq(-2))&impact.action.eq("reuse")].itertuples():
        f=Path("models")/f"{row.y_name}_{row.model_id}.joblib"
        check("reused_model_byte_identical_"+row.y_name+"_"+row.model_id,digest(previous/f)==digest(out/f))
    check("all_508_grid_jobs_accounted",len(impact)==127*4)
    check("all_safe_access_train_or_validation",all(r["partition"] in ("train","validation") and r["payload_test_rows"]==0 for r in new.safe_inputs.access))
    check("no_test_file_created",not any(p.name=="test.csv" for p in new.safe_inputs.folder.rglob("*")))
    result=pd.DataFrame(checks);write_csv(result,out,"h2_independent_feature_checks")
    print("H2 independent feature/artifact checks",len(result),"failed",int((~result.passed).sum()),flush=True)
    if not result.passed.all():raise ValueError(result[~result.passed].to_string(index=False))


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);ap.add_argument("--safe-inputs",required=True,type=Path)
    a=ap.parse_args();os.environ["MLB_SAFE_INPUTS_ROOT"]=str(a.safe_inputs)
    verify(Path(json.loads(a.config.read_text())["data_root"]),a.output)
