"""Re-export Phase I diagnostics from original predictions/saved models, without fitting."""
import argparse,json,os,sys,shutil
from pathlib import Path
import joblib,numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from model_comparison.io import write_csv,read_csv
from model_comparison.analysis import read_selected,formal_comparison,provisional_m,m_descriptions,benchmark_frame,enrich_m,relation_tables,event_pairs
from model_comparison.reporting import figures
from baseline_models.design import KEY,OUTCOMES
from baseline_models.models import predict
from history_models.data import HistorySource,apply_re_history,take_cohort
from history_models.run import population


def refresh(root,out):
    plan=json.loads((out/"i_plan_frozen.json").read_text());h2=Path(plan["H2"]);selected=plan["selected_H2"]
    if plan["version"]!="I_existing_H2_v1" or not out.name.startswith("phase_i_existing_model_comparison_"):raise ValueError("Wrong output")
    diag=out/"precision_diagnostics";diag.mkdir(exist_ok=True)
    if (out/"i_independent_checks.csv").exists() and not (diag/"initial_failed_checks.csv").exists():shutil.copyfile(out/"i_independent_checks.csv",diag/"initial_failed_checks.csv")
    os.environ["MLB_SAFE_INPUTS_ROOT"]=plan["safe_inputs"];os.environ["MPLCONFIGDIR"]=str(out/"matplotlib_cache")
    s=HistorySource(root);s.validation_open=True
    val=s.inputs("validation");population(s,val,"validation")
    basebundle=joblib.load(h2/"models/Y2_common_S0_H0_hist_base.joblib");mapper=basebundle["mapper"]
    val=apply_re_history(mapper.transform(val),{None:mapper})
    allowed={p:set(s.split.loc[s.split.dataset_split.eq(p),"game_pk"]) for p in ["train","validation"]}
    vp,_=read_selected(h2/"h_predictions_validation.csv",selected,"validation",allowed["validation"])
    op,_=read_selected(h2/"h_predictions_train_oof.csv",selected,"train_oof",allowed["train"])
    hreg=read_csv(h2/"h_model_registry.csv").set_index(["y_name","model_id"])
    rows=[];metrics=[];cal=[]
    for y in OUTCOMES:
        spec=selected[y]["selected"];p=vp[vp.y_name.eq(y)]
        r,m,c=formal_comparison(p,y,spec,int(hreg.loc[(y,spec["model_id"]),"n_train"]));rows.extend(r);metrics.extend(m);cal.extend(c)
    summary=pd.DataFrame(rows)
    write_csv(summary,out,"i_main_comparison");write_csv(pd.DataFrame(metrics),out,"i_main_point_metrics");write_csv(pd.concat(cal,ignore_index=True),out,"i_calibration")
    auxreg=read_csv(out/"i_auxiliary_model_registry.csv");arows=[];ametrics=[]
    for row in auxreg.itertuples():
        bundle=joblib.load(row.model_path);spec=bundle["spec"]
        p=read_csv(out/f"i_aux_predictions_{row.y_name}_{row.s}_H4.csv")
        va=val.set_index(KEY).loc[p.set_index(KEY).index]
        p["prediction_s_plus_h"]=predict(bundle["pipeline"],va[bundle["features"]],"binary")
        base=joblib.load(h2/"cache"/f"{row.y_name}_common_{row.s}_H0_hist_base_-2.pkl")[0]
        if not p[KEY].equals(base[KEY]):raise ValueError("Auxiliary order changed")
        p["prediction_s_only"]=base.prediction_s_plus_h.to_numpy()
        p["prediction_baseline"]=base.prediction_baseline.to_numpy()
        r,m,_=formal_comparison(p,row.y_name,spec,row.n_train)
        for a in r:a["role"]="prespecified_auxiliary_no_reselection"
        arows.extend(r);ametrics.extend(m);write_csv(p,out,f"i_aux_predictions_{row.y_name}_{row.s}_H4")
    aux=pd.DataFrame(arows);write_csv(aux,out,"i_state_auxiliary_comparison");write_csv(pd.DataFrame(ametrics),out,"i_auxiliary_point_metrics")
    cat=read_csv(out/"i_existing_comparison_catalog.csv")
    state=cat[cat.y_name.isin(["Y2","Y4"])&cat.h.isin(["H4","H5"])&cat.s.isin(["S0","S2","S3"])&cat.family.eq("hist")&cat.cohort.eq("common")&cat.tune.eq("base")].rename(columns={"n":"n_validation"})
    state=state.assign(role="existing_H2_auxiliary_or_main");state=pd.concat([state,aux],ignore_index=True);write_csv(state,out,"i_state_sensitivity")
    mt,mv=provisional_m(op.reset_index(drop=True)),provisional_m(vp.reset_index(drop=True))
    dist,diagnostic=m_descriptions(pd.concat([mt,mv],ignore_index=True))
    write_csv(mt,out,"i_provisional_M_train_oof");write_csv(dist,out,"i_M_distribution");write_csv(diagnostic,out,"i_M_loss_diagnostics")
    enriched=enrich_m(mv,benchmark_frame(val,mapper));write_csv(enriched,out,"i_provisional_M_validation")
    c,d,m=relation_tables(enriched);write_csv(c,out,"i_M_indicator_correlations");write_csv(d,out,"i_M_indicator_directions");write_csv(m,out,"i_indicator_pairwise_correlations")
    top=enriched.sort_values(["y_name","M_abs","game_pk","at_bat_number"],ascending=[True,False,True,True]).groupby("y_name",sort=False).head(20)
    write_csv(top,out,"i_large_M_examples")
    patterns=[]
    for y,q in top.groupby("y_name"):
        for feature in ["inning","outs_before","runner_state"]:
            for level,n in q.groupby(feature).size().items():patterns.append(dict(y_name=y,feature=feature,level=level,n=n,top_rank_PA=len(q),note="descriptive top-20 by abs(M), no inferred subgroup effect"))
    write_csv(pd.DataFrame(patterns),out,"i_large_M_state_patterns")
    ep=event_pairs(enriched);hr=ep[ep.event_group.eq("home_run")]
    write_csv(hr,out,"i_home_run_before_after_M")
    hs=hr.groupby("y_name").agg(n=("M_after_minus_before","size"),mean_M_before=("M_before","mean"),mean_M_after=("M_after","mean"),mean_change=("M_after_minus_before","mean"),median_change=("M_after_minus_before","median")).reset_index()
    write_csv(hs,out,"i_home_run_before_after_summary")
    write_csv(ep.sort_values("event_WPA_post",key=lambda x:x.abs(),ascending=False).groupby("y_name",sort=False).head(20),out,"i_large_WPA_play_examples")
    figures(out,summary,state,enriched,c,plan["example_games"])
    (out/"i_precision_repair.json").write_text(json.dumps(dict(reason="12-significant-digit exports changed tiny prediction differences and exact rank ties",resolution="17 significant digits and round_trip parser; validation tolerances unchanged",models_refitted=0,source="original H2 CSV predictions and saved auxiliary pipelines",original_failed_checks=30),indent=2))
    print("Phase I precision refresh complete; no fits")


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);a=ap.parse_args()
    refresh(Path(json.loads(a.config.read_text())["data_root"]),a.output)
