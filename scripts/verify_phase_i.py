"""Independent saved-result verification for Phase I; no fitting and no final Y."""
import argparse,json,os,sys
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.design import KEY,OUTCOMES,SETS
from baseline_models.models import predict
from history_models.data import HistorySource
from history_models.run import population
from history_models.design import HSETS
from model_comparison.analysis import preflight_predictions
from model_comparison.design import AUXILIARY,METRICS,ZERO_ATOL
from baseline_models.data import digest
from model_comparison.io import write_csv,read_csv


def verify(root,out):
    plan=json.loads((out/"i_plan_frozen.json").read_text());h2=Path(plan["H2"])
    os.environ["MLB_SAFE_INPUTS_ROOT"]=plan["safe_inputs"]
    source=HistorySource(root);source.validation_open=True
    val=source.inputs("validation");population(source,val,"validation")
    allowed=set(source.split.loc[source.split.dataset_split.eq("validation"),"game_pk"])
    preflight_predictions(out/"i_provisional_M_validation.csv",allowed)
    m=read_csv(out/"i_provisional_M_validation.csv",dtype={"runner_state":str})
    checks=[]
    def check(name,passed):checks.append(dict(check=name,passed=bool(passed)))
    common=read_csv(h2/"h_common_comparison_sample.csv")
    main=read_csv(out/"i_main_comparison.csv");old=read_csv(h2/"h_summary.csv")
    for y,d in OUTCOMES.items():
        p=m[m.y_name.eq(y)];target=val.set_index(KEY).loc[p.set_index(KEY).index]
        check(y+"_Y_matches_sealed_source",np.array_equal(p.y_true,target[d["column"]]))
        check(y+"_unique_PA",not p.duplicated(KEY).any())
        expected=common[common.y_name.eq(y)&common.dataset_split.eq("validation")]
        check(y+"_exact_H2_common_PA",set(map(tuple,p[KEY].to_numpy()))==set(map(tuple,expected[KEY].to_numpy())))
        check(y+"_M_prediction_difference",np.allclose(p.M_hat,p.prediction_s_plus_h-p.prediction_s_only,atol=2e-13,rtol=0))
        factor=1 if d["kind"]=="count" else 100
        check(y+"_M_display_unit",np.allclose(p.M_display,factor*p.M_hat,atol=2e-11,rtol=0))
        check(y+"_M_unit_label",p.M_unit.eq("expected_runs" if d["kind"]=="count" else "probability").all())
        for row in main[main.y_name.eq(y)].itertuples():
            ref=old[old.y_name.eq(y)&old.metric.eq(row.metric)].iloc[0]
            check(y+"_"+row.metric+"_H2_loss_CI",np.allclose([row.s_loss,row.h_loss,row.difference,row.ci_low,row.ci_high],[ref.G_refit,ref.H,ref.delta,ref.ci_low,ref.ci_high],atol=5e-12,rtol=0))
        for name,series in [("WPA_prior",target.h_wpa_1),("WPA_post",target.wpa_batting.where(target.we_after_confirmed_flag.eq(True))),("WE_start",target.batting_we_before)]:
            check(y+"_"+name+"_timing_alignment",np.allclose(p[name],series,atol=5e-12,rtol=0,equal_nan=True))
    registry=read_csv(out/"i_auxiliary_model_registry.csv")
    check("only_four_auxiliary_models",len(registry)==4 and len(list((out/"models").glob("*.joblib")))==4)
    check("auxiliary_specs_predeclared",set(zip(registry.y_name,registry.s))=={(r["y_name"],r["s"]) for r in AUXILIARY})
    for row in registry.itertuples():
        base=joblib.load(row.paired_model_path);mapper=base["mapper"]
        check(row.y_name+row.s+"_mapper_train_only",set(mapper.fit_games_)<=set(source.train) and not set(mapper.fit_games_)&allowed)
        frame=mapper.transform(val)
        p=read_csv(out/f"i_aux_predictions_{row.y_name}_{row.s}_H4.csv")
        target=frame.set_index(KEY).loc[p.set_index(KEY).index]
        model=joblib.load(row.model_path)
        check(row.y_name+row.s+"_features_exact",model["features"]==SETS[row.s]+HSETS["H4"])
        pred=predict(model["pipeline"],target[model["features"]],"binary")
        bp=predict(base["pipeline"],target[base["features"]],"binary")
        check(row.y_name+row.s+"_serialized_H_predictions",np.allclose(pred,p.prediction_s_plus_h,atol=5e-13,rtol=0))
        check(row.y_name+row.s+"_serialized_S_predictions",np.allclose(bp,p.prediction_s_only,atol=5e-13,rtol=0))
        keys=read_csv(out/f"i_aux_training_keys_{row.y_name}_{row.s}.csv")
        tr=common[common.y_name.eq(row.y_name)&common.dataset_split.eq("train")]
        check(row.y_name+row.s+"_train_PA_exact_H2",len(keys)==row.n_train and set(map(tuple,keys[KEY].to_numpy()))==set(map(tuple,tr[KEY].to_numpy())))
        obs=p.y_true.to_numpy();a=np.clip(bp,1e-12,1-1e-12);b=np.clip(pred,1e-12,1-1e-12)
        delta=np.mean(-obs*np.log(b)-(1-obs)*np.log1p(-b)+obs*np.log(a)+(1-obs)*np.log1p(-a))
        saved=read_csv(out/"i_state_auxiliary_comparison.csv")
        ref=saved[saved.y_name.eq(row.y_name)&saved.s.eq(row.s)&saved.metric.eq("log_loss")].iloc[0]
        check(row.y_name+row.s+"_independent_loss",np.isclose(delta,ref.difference,atol=5e-12,rtol=0))
    correlations=read_csv(out/"i_M_indicator_correlations.csv")
    for row in correlations.itertuples():
        q=m[m.y_name.eq(row.y_name)][["M_hat",row.indicator]].dropna()
        check(row.y_name+row.indicator+"_paired_count",len(q)==row.n_pairs)
        if len(q)>1 and q.M_hat.nunique()>1 and q[row.indicator].nunique()>1:
            r=np.corrcoef(q.M_hat,q[row.indicator])[0,1]
            rs=np.corrcoef(q.M_hat.rank(),q[row.indicator].rank())[0,1]
            check(row.y_name+row.indicator+"_correlation",np.allclose([r,rs],[row.pearson,row.spearman],atol=2e-10,rtol=0))
    d=read_csv(out/"i_M_distribution.csv")
    check("M_sign_counts_exhaustive",(d.negative_n+d.positive_n+d.numerically_zero_n).eq(d.n).all())
    check("all_36_hypotheses_retained",read_csv(out/"i_36_hypotheses_correspondence.csv").hypothesis_id.tolist()==list(range(1,37)))
    check("post_metrics_marked_retrospective",all("after current PA" in METRICS[k]["time"] for k in ["WPA_post","RE24_post"]))
    check("H2_selection_unchanged",json.loads((h2/"h_selection_frozen.json").read_text())["selected"]==plan["selected_H2"])
    check("no_test_value_access_in_Source",all(r["payload_test_rows"]==0 and r["partition"] in ["train","validation"] for r in source.safe_inputs.access))
    check("example_games_fixed_without_M_selection",plan["example_games"]==source.split[source.split.dataset_split.eq("validation")].sort_values(["game_date","game_pk"]).game_pk.head(2).tolist())
    audit=pd.DataFrame(checks);write_csv(audit,out,"i_independent_checks")
    print("Independent Phase I",len(audit),"failed",int((~audit.passed).sum()))
    if not audit.passed.all():raise ValueError(audit[~audit.passed].to_string(index=False))


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);a=ap.parse_args()
    if not (a.output/"i_execution_record.json").exists():raise ValueError("Complete Phase I before verification")
    verify(Path(json.loads(a.config.read_text())["data_root"]),a.output)
