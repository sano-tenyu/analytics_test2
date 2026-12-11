"""Fit common-cohort pairs, freeze selection, then open validation."""
import json
from pathlib import Path
import platform
import shutil

import joblib
import numpy as np
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits

from baseline_models.data import digest, forward_folds, write_csv
from baseline_models.design import KEY, OUTCOMES, SEED
from baseline_models.models import predict
from .data import HistorySource, prepare_fold, take_cohort
from .design import HSETS, VERSION, Y_SPECS, features, grid, paired_base
from .modeling import attach_pair, paired_summary, train_and_predict

RULE = "Prioritize mean forward-fold log loss (MAE for counts). Within .001 log loss or .005 MAE, prefer more improving folds against matched H0, then fewer H columns, then lower model CV loss. Select from H1–H7 with S0; same G family. Freeze before validation."


def verify_g(source):
    needed = ["g_cv_folds.csv","g_analysis_eligibility.csv","g_comparison_contract.csv","g_handoff_to_h.csv",
              "g_feature_sets.csv","g_model_registry.csv","g_selection_frozen.json","g_predictions_train_oof.csv","g_predictions_validation.csv"]
    source.g_hashes = {str(source.g / name):digest(source.g / name) for name in needed}
    g = pd.read_csv(source.g/"g_cv_folds.csv")
    expected = forward_folds(source.split)
    fields = ["game_pk","game_date","g_fold","fold_id"]
    source.check("G_folds_exact",g[fields].sort_values("game_pk").reset_index(drop=True).equals(expected[fields].sort_values("game_pk").reset_index(drop=True)))
    source.check("2429_unique_games",len(source.split)==2429 and source.split.game_pk.is_unique)
    source.check("G_partition_counts",source.split.dataset_split.value_counts().to_dict()==dict(train=1705,validation=364,test=360))
    source.check("no_same_day_split",source.split.groupby("game_date").dataset_split.nunique().max()==1)
    frozen = json.loads((source.g/"g_selection_frozen.json").read_text())
    registry = pd.read_csv(source.g/"g_model_registry.csv").set_index(["y_name","model_id"])
    contract = pd.read_csv(source.g/"g_comparison_contract.csv").set_index("y_name")
    from baseline_models.design import SETS
    for y,d in OUTCOMES.items():
        name = frozen["choices"][y]["selected"]
        row = registry.loc[(y,name)]
        source.check("G_contract_" + y, row.feature_set=="S0" and row.feature_columns.split(";")==SETS["S0"] and contract.loc[y,"y_column"]==d["column"])
        path = source.g/row.model_path
        source.g_hashes[str(path)] = digest(path)
    for name in ["f_candidate_history_features.csv","f_hypothesis_readiness_updated.csv","f_hypothesis_adjusted_results.csv","f_history_feature_correlations.csv"]:
        path = source.f/name
        source.g_hashes[str(path)] = digest(path)
    return g,frozen


def population(source, p, split):
    eligibility = source.read(source.g/"g_analysis_eligibility.csv",KEY+["y_name","dataset_split","eligible_S","provisional_H_common","g_fold","reason","missing_fixed_window"],split)
    for y in OUTCOMES:
        e = eligibility[eligibility.y_name.eq(y)].set_index(KEY)
        idx = pd.MultiIndex.from_frame(p[KEY])
        source.check(f"{split}_{y}_G_eligibility_keys",e.index.is_unique and set(idx)==set(e.index))
        used = e.provisional_H_common.reindex(idx).to_numpy()
        p[f"common_{y}"] = used
        source.check(f"{split}_{y}_G_Y_match",p.loc[used,OUTCOMES[y]["column"]].notna().all())
        source.check(f"{split}_{y}_G_window_match",p.loc[used,"ptr_team_5"].notna().all())
    for y in set(Y_SPECS)-set(OUTCOMES):
        p[f"common_{y}"] = p.common_Y4 & p[Y_SPECS[y]["column"]].notna()
    return eligibility


def select(cv, pairs, frozen):
    result = {}
    for y,d in OUTCOMES.items():
        metric = "mae" if d["kind"]=="count" else "log_loss"
        family = "hist" if frozen["choices"][y]["selected"].startswith("hist") else "linear"
        candidates = cv[cv.y_name.eq(y)&cv.cohort.eq("common")&cv.s.eq("S0")&cv.family.eq(family)&cv.h.isin([f"H{i}" for i in range(1,8)])]
        loss = candidates.groupby(["model_id","h"])[metric].agg(mean="mean",sd="std").reset_index()
        delta = pairs[pairs.y_name.eq(y)&pairs.metric.eq(metric)&pairs.fold.gt(0)]
        stable = delta.groupby("model_id").difference.agg(improving_folds=lambda v:v.lt(0).sum())
        loss = loss.merge(stable,on="model_id")
        tolerance = .005 if metric=="mae" else .001
        band = loss[loss["mean"] <= loss["mean"].min()+tolerance].copy()
        band["n_features"] = band.h.map(lambda h:len(HSETS[h]))
        best = band.sort_values(["improving_folds","n_features","mean","model_id"],ascending=[False,True,True,True]).iloc[0]
        chosen = next(r for r in grid(y) if r["model_id"]==best.model_id)
        result[y] = dict(selected=chosen,paired=paired_base(chosen,grid(y)),mean=float(best["mean"]),sd=float(best.sd),improving_folds=int(best.improving_folds))
    return result


def run(root,out,resume=False,cv_only=False,repair_from=None):
    out = Path(out)
    if not (out.name.startswith("history_model_build_") or (repair_from and out.name.startswith("history_model_repair_"))):
        raise ValueError("Choose a dedicated history_model_build_ output directory")
    if out.exists() and not resume and any(out.iterdir()):
        raise ValueError("Use a new output or --resume")
    out.mkdir(parents=True,exist_ok=True)
    cache = out/"cache"; cache.mkdir(exist_ok=True)
    models = out/"models"; models.mkdir(exist_ok=True)
    source = HistorySource(root)
    source.repair_from = Path(repair_from) if repair_from else None
    source.repair_actions = []
    gfolds,g_frozen = verify_g(source)
    write_csv(gfolds,out,"h_cv_folds")
    train = source.inputs("train")
    train["g_fold"] = train.game_pk.map(gfolds.set_index("game_pk").g_fold)
    etrain = population(source,train,"train")
    if repair_from:
        from .repair import feature_comparison, save_plan
        feature_comparison(train, "train", out)
        save_plan(out, repair_from)
    code = {p.name:digest(p) for p in Path(__file__).parent.glob("*.py") if p.name!="reporting.py"}
    signature = dict(analysis_code=code,inputs={**source.hashes,**source.g_hashes},rule=RULE,software=[platform.python_version(),sklearn.__version__,pd.__version__,np.__version__,joblib.__version__],seed=SEED)
    marker = out/"h_run_spec.json"
    if resume and marker.exists() and json.loads(marker.read_text()) != signature:
        raise ValueError("Run signature changed; use a new output folder")
    marker.write_text(json.dumps(signature,indent=2))
    source.check("G_training_counts",len(train)==129289 and train.core_analysis_eligible.eq(True).sum()==103808)
    source.check("G_train_common_counts",int(train.common_Y2.sum())==84857 and int(train.common_Y4.sum())==86816)
    cv = []; cv_pairs = []; provenance = []
    with threadpool_limits(limits=4):
        for fold in (1,2,3):
            target = train[train.g_fold.eq(fold)]
            fit = train[train.game_date.lt(target.game_date.min())]
            source.check(f"fold_{fold}_strictly_forward",fit.game_date.max()<target.game_date.min() and not set(fit.game_pk) & set(target.game_pk))
            tx,vx,_,details = prepare_fold(fit,target)
            provenance.extend(dict(fold=fold,**row) for row in details)
            a,b = evaluate_fold(tx,vx,fold,out,cache,source,resume)
            cv.extend(a); cv_pairs.extend(b)
    cv = pd.DataFrame(cv); cv_pairs = pd.DataFrame(cv_pairs)
    write_csv(cv,out,"h_cv_results"); write_csv(cv_pairs,out,"h_g_vs_h_cv_comparison")
    selected = select(cv,cv_pairs,g_frozen)
    frozen = dict(selected=selected,rule=RULE,validation_Y_used_for_selection=False,provenance="G stored forward folds; matching train/target PA")
    freeze_file = out/"h_selection_frozen.json"
    if freeze_file.exists() and json.loads(freeze_file.read_text())!=frozen:
        raise ValueError("Frozen selection changed")
    freeze_file.write_text(json.dumps(frozen,indent=2))
    print("Frozen", {y:v["selected"]["model_id"] for y,v in selected.items()},flush=True)
    write_csv(pd.DataFrame(source.audits),out,"h_validation_checks")
    if not all(row["passed"] for row in source.audits):
        raise ValueError("Training and time audits must pass before validation")
    if cv_only:
        return
    source.validation_open = True
    validation = source.inputs("validation")
    validation.index = validation.index + len(train)
    for c in [c for c in validation if c.startswith("ptr_")]:
        validation[c] = validation[c] + len(train)
    validation["g_fold"] = -2
    evalg = population(source,validation,"validation")
    if repair_from:
        feature_comparison(validation, "validation", out)
        pd.concat(source.pbp_coverage, ignore_index=True).to_csv(out/"h2_pbp_availability.csv", index=False)
    source.check("G_validation_common_counts",int(validation.common_Y2.sum())==18868 and int(validation.common_Y4.sum())==19294)
    with threadpool_limits(limits=4):
        tx,vx,mapper,details = prepare_fold(train,validation)
        provenance.extend(dict(fold=-2,**row) for row in details)
        vr, vp = evaluate_fold(tx,vx,-2,out,cache,source,resume,mapper=mapper)
    source.check("metric_outer_overlap_zero",all(r["overlap_games"]==0 for r in provenance))
    write_csv(pd.DataFrame(provenance),out,"h_metric_fit_provenance")
    results,pairs = pd.DataFrame(vr),pd.DataFrame(vp)
    write_csv(results,out,"h_validation_results")
    write_csv(pairs,out,"h_g_vs_h_validation_comparison")
    from .reporting import finalize
    finalize(source,out,tx,vx,etrain,evalg,cv,cv_pairs,results,pairs,selected)
    if repair_from:
        from .repair import finish
        finish(source, out, tx, vx, selected)


def evaluate_fold(train,target,fold,out,cache,source,resume,mapper=None):
    split = "validation" if fold==-2 else "train_oof"
    records,pairs = [],[]
    for y,d in Y_SPECS.items():
        specs = grid(y)
        initial = sorted(specs,key=lambda x:x["h"]!="H0")
        outcomes = {}
        for spec in initial:
            tr,va = take_cohort(train,y,spec),take_cohort(target,y,spec)
            if d["kind"]=="ratio":
                tr,va = tr[tr.Y_out_zone.gt(0)&tr.Y_chases.notna()],va[va.Y_out_zone.gt(0)&va.Y_chases.notna()]
            mid = spec["model_id"]
            key = f"{y}_{mid}_{fold}"
            file = cache/(key+".pkl"); mf = out/"models"/(f"{y}_{mid}.joblib")
            previous = getattr(source, "repair_from", None)
            affected = bool(set(features(spec)) & {"h_cs_prior_interval", "h_wp_prior_interval"})
            # Reuse only when feature values, keys, targets and fitting conditions
            # are invariant under this repair. Pointer/target audits run above.
            if previous and not affected and not file.exists():
                old_cache = previous/"cache"/file.name
                if not old_cache.is_file():
                    raise ValueError("Missing unaffected cache; do not silently refit")
                shutil.copyfile(old_cache, file)
                if fold == -2:
                    shutil.copyfile(previous/"models"/mf.name, mf)
            if previous:
                source.repair_actions.append(dict(y_name=y, **spec, fold=fold,
                    action="refit" if affected else "reuse", reason="repaired runner interval inputs" if affected else "identical features/cohort/Y/settings",
                    feature_columns=";".join(features(spec))))
            if (resume or (previous and not affected)) and file.exists() and (fold!=-2 or mf.exists()):
                p,r = joblib.load(file)
            else:
                fitted,p,r = train_and_predict(tr,va,y,spec,fold,split)
                if fold == -2:
                    model = dict(pipeline=fitted,mapper=mapper,spec=spec,y_name=y,definition=d,model_version=VERSION,features=features(spec),need_fold_RE24=bool(set(features(spec)) & {"h_re24_1","h_re24_3","h_re24_5"}),training_keys=dict(rows=len(tr),games=tr.game_pk.nunique(),date_min=tr.game_date.min(),date_max=tr.game_date.max()),seed=SEED)
                    joblib.dump(model,mf,compress=3)
                baseline = spec if spec["family"]=="dummy" else paired_base(spec,specs)
                p = attach_pair(p,p if mid==baseline["model_id"] else outcomes[baseline["model_id"]])
                tmp = file.with_suffix(".tmp")
                joblib.dump((p,r),tmp); tmp.replace(file)
            outcomes[mid] = p
            source.check(f"{split}_{key}_prediction_valid",p.prediction_id.is_unique and p.prediction_s_plus_h.ge(0).all() and (d["kind"]=="count" or p.prediction_s_plus_h.le(1).all()) and len(p)==len(va))
            if fold==-2:
                bundle = joblib.load(mf)
                reload = predict(bundle["pipeline"], va[bundle["features"]], "binary" if d["kind"]=="ratio" else d["kind"])
                source.check(f"{key}_reload_predictions",np.allclose(reload,p.prediction_s_plus_h,rtol=0,atol=1e-12))
            row_score = dict(**r)
            if fold==-2:
                row_score["model_path"] = str(mf.relative_to(out))
                row_score["hyperparameters"] = json.dumps(bundle["pipeline"]["estimator"].get_params(),sort_keys=True,default=str)
                row_score["feature_columns"] = ";".join(bundle["features"])
                row_score["train_first_date"],row_score["train_last_date"] = tr.game_date.min(),tr.game_date.max()
            records.append(row_score)
            for row in paired_summary(p,d["kind"],reps=300 if fold==-2 else 0):
                pairs.append(dict(y_name=y,**spec,fold=fold,dataset_split=split,n=len(p),games=p.game_pk.nunique(),s_only_model=p.s_only_model.iloc[0],**row))
            print(split,key,len(p),round(r.get("log_loss",r.get("mae")),6),flush=True)
    return records,pairs
