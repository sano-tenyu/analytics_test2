"""Frozen H2 comparisons, four prespecified auxiliary fits, no final-test access."""
from pathlib import Path
import csv,json,os,subprocess,platform
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from baseline_models.data import digest
from .io import write_csv
from baseline_models.design import OUTCOMES,KEY,SETS,SEED
from baseline_models.models import predict
from history_models.data import HistorySource,prepare_fold,take_cohort
from history_models.run import population
from history_models.design import HSETS,features
from history_models.modeling import train_and_predict,attach_pair
from .design import VERSION,ZERO_ATOL,AUXILIARY,METRICS,decision
from .analysis import read_selected,check_paired_cache,formal_comparison,provisional_m,m_descriptions,benchmark_frame,enrich_m,relation_tables,event_pairs
from .hypotheses import correspondence


def git(repo,*args):return subprocess.check_output(["git",*args],cwd=repo,text=True).strip()


def protected_files(root,h2):
    files=json.loads((h2/"h2_preserved_artifacts.json").read_text())
    for p in h2.rglob("*"):
        if p.is_file():files[str(p)]=digest(p)
    index=json.loads((Path(os.environ["MLB_SAFE_INPUTS_ROOT"])/"index.json").read_text())
    for source,table in index["tables"].items():
        if digest(source)!=table["source_sha256"]:raise ValueError("H2 original input fingerprint mismatch")
        files[source]=table["source_sha256"]
        for info in table["files"].values():files[info["path"]]=info["sha256"]
    raw=root/"statcast_2026_regular_season_raw.csv"
    expected=json.loads((h2/"h2_raw_integrity.json").read_text())["sha256"]
    if digest(raw)!=expected:raise ValueError("Original raw changed")
    files[str(raw)]=expected
    return files


def validate_h2(repo,h2):
    for n in ["h2_validation_checks.csv","h2_independent_feature_checks.csv","h_independent_validation.csv"]:
        q=pd.read_csv(h2/n)
        if not q.passed.all():raise ValueError("H2 audits not successful: "+n)
    hashes=json.loads((h2/"h2_final_code_fingerprints.json").read_text())
    if any(digest(repo/p)!=v for p,v in hashes.items()):raise ValueError("H2 code does not match audited final snapshot")
    return hashes


def existing_comparisons(h2,out):
    values=pd.read_csv(h2/"h_validation_results.csv")
    pairs=pd.read_csv(h2/"h_g_vs_h_validation_comparison.csv")
    catalog=pairs.merge(values[["y_name","model_id","n_train","model_path"]],on=["y_name","model_id"],validate="many_to_one")
    catalog["decision"]=[decision(a,b) for a,b in zip(catalog.ci_low,catalog.ci_high)]
    catalog["H_feature_count"]=catalog.h.map(lambda h:len(HSETS[h]))
    catalog["source"]=str(h2/"h_g_vs_h_validation_comparison.csv")
    catalog["multiplicity"]="auxiliary comparisons exploratory, unadjusted intervals"
    write_csv(catalog,out,"i_existing_comparison_catalog")
    group=catalog[catalog.y_name.isin(OUTCOMES)&catalog.s.eq("S0")&catalog.cohort.eq("common")&catalog.tune.eq("base")&catalog.h.isin([f"H{i}" for i in range(8)])]
    write_csv(group,out,"i_history_set_comparison")
    points=values[values.y_name.isin(OUTCOMES)&values.cohort.eq("common")&values.tune.eq("base")&(values.s.eq("S0")|values.family.eq("dummy"))]
    write_csv(points,out,"i_model_family_point_metrics")
    write_csv(group,out,"i_model_family_paired_comparison")
    overlap=[];inventory=[];coverage=[]
    for a in [f"H{i}" for i in range(8)]:
        for c in HSETS[a]:inventory.append(dict(H_set=a,feature=c))
        for b in [f"H{i}" for i in range(8)]:
            x,z=set(HSETS[a]),set(HSETS[b]);union=x|z
            overlap.append(dict(H_a=a,H_b=b,n_a=len(x),n_b=len(z),shared=len(x&z),jaccard=len(x&z)/len(union) if union else 1.,shared_features=";".join(sorted(x&z))))
    for y in OUTCOMES:
        for h in [f"H{i}" for i in range(8)]:
            for family in ("linear","hist"):
                q=group[group.y_name.eq(y)&group.h.eq(h)&group.family.eq(family)]
                coverage.append(dict(y_name=y,h=h,family=family,status="existing_repaired_H2" if len(q) else "not_run_in_H2_no_new_expansion"))
    write_csv(pd.DataFrame(overlap),out,"i_history_set_overlap")
    write_csv(pd.DataFrame(inventory),out,"i_history_feature_sets")
    write_csv(pd.DataFrame(coverage),out,"i_history_comparison_coverage")
    return values,catalog


def auxiliary(tx,vx,h2,out,checks):
    rows=[];metric_rows=[];registry=[]
    (out/"models").mkdir()
    for spec0 in AUXILIARY:
        spec={k:v for k,v in spec0.items() if k!="y_name"};y=spec0["y_name"]
        tr,va=take_cohort(tx,y,spec),take_cohort(vx,y,spec)
        bmid=f"common_{spec['s']}_H0_hist_base"
        baseline=joblib.load(h2/"cache"/f"{y}_{bmid}_-2.pkl")[0]
        bundle=joblib.load(h2/"models"/f"{y}_{bmid}.joblib")
        base_spec={**spec,"h":"H0","model_id":bmid}
        if not take_cohort(tx,y,base_spec)[KEY].equals(tr[KEY]):raise ValueError("Auxiliary training PA mismatch")
        if bundle["training_keys"]["rows"]!=len(tr):raise ValueError("Reused S baseline training rows differ")
        reloaded=predict(bundle["pipeline"],va[bundle["features"]],"binary")
        if not np.allclose(reloaded,baseline.prediction_s_plus_h,atol=1e-12,rtol=0):raise ValueError("Auxiliary S baseline predictions changed")
        model,p,score=train_and_predict(tr,va,y,spec,-2,"validation")
        if model["estimator"].get_params()!=bundle["pipeline"]["estimator"].get_params():raise ValueError("Auxiliary estimator mismatch")
        p=attach_pair(p,baseline)
        model_path=out/"models"/f"{y}_{spec['model_id']}.joblib"
        joblib.dump(dict(pipeline=model,features=features(spec),spec=spec,y_name=y,reference="H2 train-fold RE/LI unchanged",seed=SEED),model_path,compress=3)
        reload=predict(joblib.load(model_path)["pipeline"],va[features(spec)],"binary")
        checks.append(dict(check=y+"_"+spec["s"]+"_aux_reload",passed=np.allclose(reload,p.prediction_s_plus_h,atol=1e-12,rtol=0)))
        write_csv(p,out,f"i_aux_predictions_{y}_{spec['s']}_H4")
        r,m,_=formal_comparison(p,y,spec,len(tr))
        for a in r:a["role"]="prespecified_auxiliary_no_reselection"
        rows.extend(r);metric_rows.extend(m)
        registry.append(dict(y_name=y,**spec,n_train=len(tr),n_validation=len(va),model_path=str(model_path),paired_model_path=str(h2/"models"/f"{y}_{bmid}.joblib"),hyperparameters=json.dumps(model["estimator"].get_params(),default=str,sort_keys=True),convergence_warnings=score["convergence_warnings"],source="new_auxiliary_only"))
        write_csv(tr[KEY].assign(y_name=y,s=spec["s"]),out,f"i_aux_training_keys_{y}_{spec['s']}")
        print("Auxiliary",y,spec["s"],r[0]["difference"],flush=True)
    write_csv(pd.DataFrame(rows),out,"i_state_auxiliary_comparison")
    write_csv(pd.DataFrame(metric_rows),out,"i_auxiliary_point_metrics")
    write_csv(pd.DataFrame(registry),out,"i_auxiliary_model_registry")
    return pd.DataFrame(rows),pd.DataFrame(registry)


def feasibility(source,out):
    rows=[]
    for split in ("train","validation"):
        e=source.read(source.e2/"event_state_supplemented_2026.csv",KEY+["event_id","event_type","event_order","outs_before","runner_state_before","home_score_before","away_score_before","confirmed_flag"],split,True)
        changes=e[e.event_type.str.contains("pitching_substitution|pitcher_change",na=False,regex=True)]
        statecols=["event_order","outs_before","runner_state_before","home_score_before","away_score_before"]
        rows.append(dict(partition=split,official_pitch_change_rows=len(changes),games=changes.game_pk.nunique(),confirmed_rows=int(changes.confirmed_flag.eq(True).sum()),complete_before_state=int(changes[statecols].notna().all(axis=1).sum()),status="availability inventory only, no extraction of F31/32 outcome contrasts"))
    write_csv(pd.DataFrame(rows),out,"i_F31_F32_feasibility")
    headers=[]
    for path in [source.e2/"pitcher_change_supplemented_2026.csv",source.rebuilt/"future_outcome_build_20261127/intervention_future_outcome_2026.csv"]:
        with path.open(newline="") as f:header=next(csv.reader(f))
        headers.append(dict(path=str(path),columns=header,scope="header only; mixed outcome values not parsed"))
    (out/"i_F31_F32_data_fields.json").write_text(json.dumps(headers,indent=2))


def run(root,h2,safe,out):
    repo=Path(__file__).resolve().parents[2];h2=Path(h2).resolve();safe=Path(safe).resolve();out=Path(out).resolve()
    if git(repo,"branch","--show-current")!="development_6":raise ValueError("Phase I requires development_6")
    if not out.name.startswith("phase_i_existing_model_comparison_") or out.exists() or out==h2 or out.is_relative_to(h2):raise ValueError("New independent phase_i_existing_model_comparison_ output required")
    hashes=validate_h2(repo,h2)
    heads={b:git(repo,"rev-parse",b) for b in ["main",*[f"development_{i}" for i in range(1,7)]]}
    out.mkdir(parents=True)
    preserved=protected_files(root,h2)
    (out/"i_preserved_artifacts.json").write_text(json.dumps(preserved,indent=2))
    source=HistorySource(root)
    selected=json.loads((h2/"h_selection_frozen.json").read_text())["selected"]
    valmeta=source.split[source.split.dataset_split.eq("validation")].sort_values(["game_date","game_pk"])
    selected_games=valmeta.game_pk.head(2).tolist()
    config=dict(version=VERSION,seed=SEED,bootstrap_reps=300,H2=str(h2),safe_inputs=str(safe),selected_H2=selected,
        primary=["Y2","Y4"],secondary=["Y1","Y3","Y5"],S_sets=SETS,H_sets=HSETS,auxiliary_fixed=AUXILIARY,
        selection="H2 frozen selection retained; no I model selection",zero_atol=ZERO_ATOL,zero_meaning="numeric equivalence only; no flow onset or practical-effect threshold",
        metrics=METRICS,indicator_analysis_partition="validation only; no full-train metric references applied to OOF predictions",
        example_games=selected_games,example_rule="first two validation games by date/game_pk, chosen before reading prediction differences",
        large_examples="20 largest absolute M per Y; descriptive ranking, no model tuning",event_diagnostics="same-half adjacent observed same-team HR before/after, and ranked abs-WPA examples; no causal/persistence analysis",
        initial_branch="development_6",initial_HEAD=heads["development_6"],initial_heads=heads,H2_code_fingerprints=hashes,
        source_definition="流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。")
    (out/"i_plan_frozen.json").write_text(json.dumps(config,indent=2,ensure_ascii=False))
    print("Plan frozen before auxiliary fitting and M diagnostics",flush=True)
    values,catalog=existing_comparisons(h2,out)
    train=source.inputs("train");population(source,train,"train")
    source.validation_open=True
    val=source.inputs("validation");population(source,val,"validation")
    allowed={split:set(source.split.loc[source.split.dataset_split.eq(split),"game_pk"]) for split in ("train","validation")}
    validation,nvalsrc=read_selected(h2/"h_predictions_validation.csv",selected,"validation",allowed["validation"])
    oof,noofsrc=read_selected(h2/"h_predictions_train_oof.csv",selected,"train_oof",allowed["train"])
    summary=[];point=[];cal=[];checks=[];reused=[]
    expected=pd.read_csv(h2/"h_summary.csv")
    common=pd.read_csv(h2/"h_common_comparison_sample.csv")
    for y,d in OUTCOMES.items():
        p=validation[validation.y_name.eq(y)].copy();spec=selected[y]["selected"];base=selected[y]["paired"]
        tr,va=take_cohort(train,y,spec),take_cohort(val,y,spec)
        if not tr[KEY].equals(take_cohort(train,y,base)[KEY]) or not va[KEY].equals(take_cohort(val,y,base)[KEY]):raise ValueError("Main paired training/evaluation PA mismatch")
        if not p[KEY].reset_index(drop=True).equals(va[KEY].reset_index(drop=True)):raise ValueError("H2 fixed evaluation keys/order mismatch")
        if not np.array_equal(p.y_true,va[d["column"]]):raise ValueError("Stored Y changed")
        basep=joblib.load(h2/"cache"/f"{y}_{base['model_id']}_-2.pkl")[0]
        check_paired_cache(p,basep)
        for candidate in (spec,base):
            bundle=joblib.load(h2/"models"/f"{y}_{candidate['model_id']}.joblib")
            if bundle["training_keys"]["rows"]!=len(tr):raise ValueError("Main baseline training rows mismatch")
            reused.append(dict(y_name=y,model_id=candidate["model_id"],purpose="main selected/paired model metadata",path=str(h2/"models"/f"{y}_{candidate['model_id']}.joblib")))
        r,m,c=formal_comparison(p,y,spec,len(tr));summary.extend(r);point.extend(m);cal.extend(c)
        for a in r:
            old=expected[expected.y_name.eq(y)&expected.metric.eq(a["metric"])].iloc[0]
            checks.append(dict(check=y+"_"+a["metric"]+"_H2_recomputed_values_and_CI",passed=np.allclose([a["s_loss"],a["h_loss"],a["difference"],a["ci_low"],a["ci_high"]],[old.G_refit,old.H,old.delta,old.ci_low,old.ci_high],atol=5e-12,rtol=0)))
        op=oof[oof.y_name.eq(y)]
        expectedkeys=common[common.y_name.eq(y)&common.dataset_split.eq("train")&common.g_fold.gt(0)]
        checks.append(dict(check=y+"_OOF_exact_common_keys",passed=set(map(tuple,op[KEY].to_numpy()))==set(map(tuple,expectedkeys[KEY].to_numpy()))))
    write_csv(pd.DataFrame(summary),out,"i_main_comparison")
    write_csv(pd.DataFrame(point),out,"i_main_point_metrics")
    write_csv(pd.concat(cal,ignore_index=True),out,"i_calibration")
    write_csv(pd.DataFrame(reused),out,"i_reused_main_models")
    tx,vx,mapper,provenance=prepare_fold(train,val)
    write_csv(pd.DataFrame(provenance),out,"i_metric_fit_provenance")
    with threadpool_limits(limits=4):
        aux,registry=auxiliary(tx,vx,h2,out,checks)
    state_existing=catalog[catalog.y_name.isin(["Y2","Y4"])&catalog.h.isin(["H4","H5"])&catalog.s.isin(["S0","S2","S3"])&catalog.family.eq("hist")&catalog.cohort.eq("common")&catalog.tune.eq("base")].copy()
    state_existing=state_existing.rename(columns={"n":"n_validation"})
    state_existing["role"]="existing_H2_auxiliary_or_main"
    state=pd.concat([state_existing,aux],ignore_index=True)
    write_csv(state,out,"i_state_sensitivity")
    statecoverage=[]
    for y in ("Y2","Y4"):
        for s in ("S0","S1","S2","S3"):
            for h in ("H4","H5"):
                found=state[state.y_name.eq(y)&state.s.eq(s)&state.h.eq(h)]
                statecoverage.append(dict(y_name=y,s=s,h=h,status="compared" if len(found) else "not_available_no_new_S1_expansion"))
    write_csv(pd.DataFrame(statecoverage),out,"i_state_comparison_coverage")
    mv,mt=provisional_m(validation.reset_index(drop=True)),provisional_m(oof.reset_index(drop=True))
    description,diagnostics=m_descriptions(pd.concat([mt,mv],ignore_index=True))
    write_csv(description,out,"i_M_distribution")
    write_csv(diagnostics,out,"i_M_loss_diagnostics")
    write_csv(mt,out,"i_provisional_M_train_oof")
    bench=benchmark_frame(vx,mapper);enriched=enrich_m(mv,bench)
    write_csv(enriched,out,"i_provisional_M_validation")
    write_csv(pd.DataFrame([dict(indicator=k,**v) for k,v in METRICS.items()]),out,"i_indicator_definitions")
    correlations,directions,matrix=relation_tables(enriched)
    write_csv(correlations,out,"i_M_indicator_correlations");write_csv(directions,out,"i_M_indicator_directions");write_csv(matrix,out,"i_indicator_pairwise_correlations")
    top=enriched.sort_values(["y_name","M_abs","game_pk","at_bat_number"],ascending=[True,False,True,True]).groupby("y_name",sort=False).head(20)
    write_csv(top,out,"i_large_M_examples")
    patterns=[]
    for y,t in top.groupby("y_name"):
        for feature in ["inning","outs_before","runner_state"]:
            for level,n in t.groupby(feature).size().items():
                patterns.append(dict(y_name=y,feature=feature,level=level,n=n,top_rank_PA=len(t),note="descriptive top-20 by abs(M), no inferred subgroup effect"))
    write_csv(pd.DataFrame(patterns),out,"i_large_M_state_patterns")
    ep=event_pairs(enriched)
    hr=ep[ep.event_group.eq("home_run")].copy();write_csv(hr,out,"i_home_run_before_after_M")
    hrsummary=hr.groupby("y_name").agg(n=("M_after_minus_before","size"),mean_M_before=("M_before","mean"),mean_M_after=("M_after","mean"),mean_change=("M_after_minus_before","mean"),median_change=("M_after_minus_before","median")).reset_index()
    write_csv(hrsummary,out,"i_home_run_before_after_summary")
    large=ep.sort_values("event_WPA_post",key=lambda x:x.abs(),ascending=False).groupby("y_name",sort=False).head(20)
    write_csv(large,out,"i_large_WPA_play_examples")
    write_csv(correspondence(source.f,h2),out,"i_36_hypotheses_correspondence")
    feasibility(source,out)
    for y,d in OUTCOMES.items():
        q=enriched[enriched.y_name.eq(y)]
        checks.append(dict(check=y+"_M_is_prediction_difference",passed=np.allclose(q.M_hat,q.prediction_s_plus_h-q.prediction_s_only,atol=0,rtol=0)))
        checks.append(dict(check=y+"_M_state_keys_unique",passed=not q.duplicated(KEY).any()))
    checks.append(dict(check="safe_input_access_train_validation_only",passed=all(q["partition"] in ("train","validation") and q["payload_test_rows"]==0 for q in source.safe_inputs.access)))
    checks.append(dict(check="metric_fits_no_target_overlap",passed=all(r["overlap_games"]==0 for r in provenance)))
    checks.append(dict(check="selected_H2_file_unchanged",passed=json.loads((h2/"h_selection_frozen.json").read_text())["selected"]==selected))
    write_csv(pd.DataFrame(source.safe_inputs.access),out,"i_safe_input_access")
    from .reporting import figures,write_reports
    figures(out,pd.DataFrame(summary),state,enriched,correlations,selected_games)
    print("Checking preserved artifacts",len(preserved),flush=True)
    bad=[p for p,v in preserved.items() if not Path(p).is_file() or digest(p)!=v]
    checks.append(dict(check="all_previous_artifacts_unchanged",passed=not bad))
    (out/"i_preservation_verification.json").write_text(json.dumps(dict(files=len(preserved),changed=bad,passed=not bad),indent=2))
    checks.append(dict(check="all_branch_refs_unchanged",passed=all(git(repo,"rev-parse",b)==v for b,v in heads.items())))
    checks.append(dict(check="development_6_only",passed=git(repo,"branch","--show-current")=="development_6"))
    checks.append(dict(check="nothing_staged",passed=not git(repo,"diff","--cached","--name-only")))
    audit=pd.DataFrame(checks);write_csv(audit,out,"i_validation_checks")
    if not audit.passed.all():raise ValueError(audit[~audit.passed].to_string(index=False))
    info=dict(version=VERSION,python=platform.python_version(),HEAD=heads["development_6"],main_HEAD=heads["main"],development_5_HEAD=heads["development_5"],reused_H2_grid_results=127,reused_selected_model_pairs=5,reused_additional_S_baselines=4,new_auxiliary_models=4,main_models_refitted=0,final_test_Y_parsed=0,protected_files=len(preserved),checks=len(audit),H2_prediction_rows_preflight=dict(validation=nvalsrc,train_oof=noofsrc),selected_games=selected_games,source_fingerprint=digest(h2/"h_selection_frozen.json"),new_model_selection=False)
    (out/"i_execution_record.json").write_text(json.dumps(info,indent=2))
    write_reports(repo,out,h2,config,info,pd.DataFrame(summary),state,description,correlations)
    print("PHASE I COMPLETE",len(audit),"checks",flush=True)
