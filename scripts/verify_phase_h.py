"""Independently verify selected serialized predictions and repeat representative fits."""
import argparse
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.data import digest, write_csv
from baseline_models.design import KEY, OUTCOMES
from baseline_models.models import predict
from history_models.data import HistorySource, apply_re_history, prepare_fold, take_cohort
from history_models.modeling import train_and_predict
from history_models.run import population


def verify(root,out):
    source=HistorySource(root)
    frozen=json.loads((out/"h_selection_frozen.json").read_text())["selected"]
    source.validation_open=True
    train=source.inputs("train")
    val=source.inputs("validation")
    folds=pd.read_csv(out/"h_cv_folds.csv").set_index("game_pk").g_fold
    train["g_fold"]=train.game_pk.map(folds)
    val["g_fold"]=-2
    population(source,train,"train")
    population(source,val,"validation")
    sample=pd.read_csv(out/"h_common_comparison_sample.csv",usecols=KEY+["y_name","dataset_split"])
    summary=pd.read_csv(out/"h_summary.csv")
    final_games=set(source.split.loc[source.split.dataset_split.eq("test"),"game_pk"])
    checks=[]
    def check(name,passed):
        checks.append(dict(check=name,passed=bool(passed)))
    check("test_games_not_in_common_sample",not set(sample.game_pk)&final_games)
    check("source_fixture_audit_pass",all(c["passed"] for c in source.audits))
    for split, filename in [("train_oof","h_predictions_train_oof.csv"),("validation","h_predictions_validation.csv")]:
        expected={y:frozen[y]["selected"]["model_id"] for y in OUTCOMES}
        chunks=[]
        for chunk in pd.read_csv(out/filename,chunksize=100000):
            check(f"{split}_no_test_games_chunk_{len(chunks)}",not set(chunk.game_pk)&final_games)
            chunks.append(chunk.loc[chunk.y_name.map(expected).eq(chunk.model_name)])
        predictions=pd.concat(chunks,ignore_index=True)
        check(split+"_selected_prediction_id_unique",predictions.prediction_id.is_unique)
        for y,d in OUTCOMES.items():
            p=predictions[predictions.y_name.eq(y)].copy()
            mask=sample.y_name.eq(y) & sample.dataset_split.eq("validation" if split=="validation" else "train")
            q=sample[mask]
            if split=="train_oof":
                q=q[q.game_pk.map(folds).gt(0)]
            check(f"{split}_{y}_exact_keys",set(map(tuple,p[KEY].to_numpy()))==set(map(tuple,q[KEY].to_numpy())) and len(p)==len(q))
            if split=="validation":
                model=frozen[y]["selected"]["model_id"]
                bundle=joblib.load(out/"models"/f"{y}_{model}.joblib")
                frame=apply_re_history(bundle["mapper"].transform(val),{None:bundle["mapper"]})
                keys=frame.set_index(KEY)
                aligned=keys.loc[p.set_index(KEY).index]
                check(f"{y}_saved_Y_matches_source",np.array_equal(aligned[d["column"]],p.y_true))
                npred=predict(bundle["pipeline"],aligned[bundle["features"]],d["kind"])
                check(f"{y}_reload_from_full_source_matches_export",np.allclose(npred,p.prediction_s_plus_h,rtol=0,atol=5e-13))
                for row in summary[summary.y_name.eq(y)].itertuples():
                    a,b=p.prediction_s_only.to_numpy(),p.prediction_s_plus_h.to_numpy()
                    observed=p.y_true.to_numpy()
                    def loss(pred):
                        if row.metric=="mae":
                            return np.abs(observed-pred)
                        if row.metric=="brier":
                            return (observed-pred)**2
                        return -np.where(observed==1,np.log(np.clip(pred,1e-12,1)),np.log(np.clip(1-pred,1e-12,1)))
                    check(f"{y}_{row.metric}_recalculated_from_CSV",np.allclose([loss(a).mean(),loss(b).mean(),(loss(b)-loss(a)).mean()],[row.G_refit,row.H,row.delta],rtol=0,atol=5e-12))
    target=train[train.g_fold.eq(3)]
    fit=train[train.game_date.lt(target.game_date.min())]
    tx,vx,_,_=prepare_fold(fit,target)
    for y in ["Y2","Y4"]:
        for role in ["selected","paired"]:
            spec=frozen[y][role]
            tr,va=take_cohort(tx,y,spec),take_cohort(vx,y,spec)
            _,p,_=train_and_predict(tr,va,y,spec,3,"train_oof")
            saved=joblib.load(out/"cache"/f"{y}_{spec['model_id']}_3.pkl")[0]
            check(f"{y}_{role}_fold3_clean_refit",p.prediction_id.tolist()==saved.prediction_id.tolist() and np.allclose(p.prediction_s_plus_h,saved.prediction_s_plus_h,rtol=0,atol=1e-12))
    source_files=json.loads((out/"h_run_spec.json").read_text())["inputs"]
    check("source_hashes_unchanged",all(digest(p)==v for p,v in source_files.items()))
    audit=pd.DataFrame(checks)
    write_csv(audit,out,"h_independent_validation")
    print(f"Independent checks: {len(audit)}; failed {sum(~audit.passed)}")
    if not audit.passed.all():
        raise ValueError(audit.loc[~audit.passed].to_string(index=False))


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--config",required=True,type=Path)
    arg.add_argument("--output",type=Path)
    args=arg.parse_args()
    root=Path(json.loads(args.config.read_text())["data_root"]).expanduser()
    with threadpool_limits(limits=4):
        verify(root,args.output or root/"research_pa_2026_build/history_model_build_20261204")
