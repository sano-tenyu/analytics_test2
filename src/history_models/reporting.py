"""Output the paired prediction ledger, diagnostics and frozen I handoff."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from baseline_models.data import digest, write_csv
from baseline_models.design import KEY, OUTCOMES, SETS, SEED
from baseline_models.evaluation import calibration
from baseline_models.reporting import md_table
from .design import FAMILIES, FAMILY_ID, F_FIVE, F_TARGET, HSETS, TIMING, VERSION, Y_SPECS
from .modeling import evaluate, paired_summary, row_losses


def load_shard(out,y,mid,fold):
    return joblib.load(out/"cache"/f"{y}_{mid}_{fold}.pkl")[0]


def save_predictions(out, records, cv):
    name = "train_oof" if cv else "validation"
    path = out/f"h_predictions_{name}.csv"
    tmp = path.with_suffix(".tmp")
    with tmp.open("w") as file:
        for i,r in enumerate(records.itertuples()):
            p = load_shard(out,r.y_name,r.model_id,r.fold)
            p.to_csv(file,header=i==0,index=False,float_format="%.13g")
    tmp.replace(path)
    count = {}
    for p in pd.read_csv(path,usecols=KEY+["dataset_split","cv_fold","y_name","model_name"],chunksize=100000):
        if not p.dataset_split.eq(name).all() or p.duplicated(KEY+["cv_fold","y_name","model_name"]).any():
            raise ValueError("Saved prediction chunk contains duplicate keys or wrong split")
        for k,n in p.groupby(["y_name","model_name","cv_fold"]).size().items():
            count[k] = count.get(k,0) + n
    expected = records.set_index(["y_name","model_id","fold"]).n.to_dict()
    return count == expected


def feature_tables(source,out,train,validation):
    prior_f = pd.read_csv(source.f/"f_candidate_history_features.csv",usecols=["feature","n","max_abs_other_H_correlation","closest_feature"]).set_index("feature")
    families = {c:f for f,cols in FAMILIES.items() for c in cols}
    legacy = {**{c:c for c in FAMILIES["halves"]}, "h_reach_streak":"team_consecutive_reached","h_pitcher_k_streak":"pitcher_consecutive_strikeouts","h_hr_1":"home_runs_last_1pa","h_error_1":"last_pa_error_reach","h_first_risp_formation_pitches":"actual_pitches_in_half_inning_before",
              **{f"h_reached_{n}":f"reached_last_{n}pa" for n in (1,3,5)},
              **{f"h_wpa_{n}":f"wpa_last_{n}pa" for n in (1,3,5)},
              **{f"h_re24_{n}":f"re24_last_{n}pa" for n in (1,3,5)}}
    all_h = sorted(set(sum(HSETS.values(),[])))
    rows = []
    for c in all_h:
        f = families.get(c,"recent")
        if c=="h_batter_two_outs":
            detail = "Two strictly earlier same-game PA of the same batter; multi-batter outcomes masked"
        elif c=="h_first_risp_formation_pitches":
            detail = "Pitches in earlier PA of half, at first observed RISP PA start"
        else:
            detail = TIMING[f]
        upstream = ("E2 RE24 endpoints + G fold-fit RE tables" if c.startswith("h_re24_") else
                    "E2 confirmed WPA" if c.startswith("h_wpa_") else
                    "E2 confirmed runner events" if c.startswith(("h_cs","h_wp")) else
                    "E2 rebuilt half-inning summary (completed)" if f=="halves" else
                    "E2 state and D2 PA sequence/outcomes, shifted before anchor")
        q = prior_f.loc[legacy[c]] if legacy.get(c) in prior_f.index else {}
        rows.append(dict(feature_name=c,history_category=FAMILY_ID[f],family=f,source_table=upstream,
                         event_reference=detail,history_start="same game first observation or specified prior window",
                         history_end="prior PA or observed current pre-PA state for WE/score difference",
                         prediction_reference_time="before_first_observation_current_PA",includes_current_pa=False,
                         includes_future_event=False,quality_flag="unknown retained as NaN; numeric fold median+indicator",
                         F_candidate=legacy.get(c,""),F_reported_max_correlation=q.get("max_abs_other_H_correlation",np.nan),
                         train_available=int(train[c].count()),validation_available=int(validation[c].count())))
    inventory = pd.DataFrame(rows)
    write_csv(inventory,out,"h_feature_inventory")
    write_csv(inventory[["feature_name","source_table","event_reference","history_start","history_end","prediction_reference_time","includes_current_pa","includes_future_event","quality_flag"]],out,"h_feature_time_audit")
    write_csv(pd.DataFrame([dict(feature_set_id=h,feature_name=c,history_category=FAMILY_ID[families.get(c,"recent")]) for h,cols in HSETS.items() for c in (cols or ["(none)"])]),out,"h_feature_sets")
    missing = []
    for split,p in [("train",train),("validation",validation)]:
        for y in OUTCOMES:
            q = p[p[f"common_{y}"]]
            for h,columns in HSETS.items():
                complete = q[columns].notna().all(axis=1)
                missing.append(dict(partition=split,y_name=y,feature_set_id=h,n=len(q),complete_rows=complete.sum(),n_imputed=(~complete).sum(),unit="feature_set"))
            for c in all_h:
                m = q[c].isna()
                if c.startswith("prev_offensive") or c=="h_age_off_3up":
                    reason = np.where(q.half_inning_index.le(2),"no_previous_offense","prior_state_or_event_unavailable")
                elif c.startswith("prev_defensive") or c=="h_escaped_risp":
                    reason = np.where(q.half_inning_index.le(1),"no_previous_defense","prior_state_unverified")
                elif c.startswith(("h_cs","h_wp")):
                    reason = np.where(~q.feed_known,"official_feed_unavailable","no_prior_interval_or_event_unconfirmed")
                elif c.startswith("h_pitcher"):
                    reason = np.where(q.ptr_pitcher_1.isna(),"no_prior_same_pitcher","window_or_pitch_metric_missing")
                elif c.startswith(("h_wpa","h_re24")):
                    reason = np.where(q.ptr_team_5.isna(),"insufficient_window","unconfirmed_metric_in_window")
                elif c.startswith("h_age"):
                    reason = np.repeat("no_observed_event",len(q))
                elif c=="h_first_risp_formation_pitches":
                    reason = np.repeat("not_first_RISP_or_pitch_count_unknown",len(q))
                else:
                    reason = np.where(q.ptr_team_1.isna(),"no_prior_completed_PA","unobserved_value_or_not_applicable")
                for value,n in pd.Series(reason[m.to_numpy()]).value_counts().items():
                    missing.append(dict(partition=split,y_name=y,feature_name=c,missing_reason=value,n=len(q),missing_rows=n,unit="feature"))
    write_csv(pd.DataFrame(missing),out,"h_history_missingness")
    corr = train.loc[train.common_Y4,all_h].corr(min_periods=100)
    co = train.loc[train.common_Y4,all_h].notna().astype("int64")
    co = co.T.dot(co)
    corr = corr.where(np.triu(np.ones(corr.shape),1).astype(bool)).stack().rename("correlation").reset_index()
    corr.columns = ["feature_a","feature_b","correlation"]
    corr["coobserved_n"] = [co.at[a,b] for a,b in zip(corr.feature_a,corr.feature_b)]
    write_csv(corr,out,"h_feature_correlations")
    return inventory,corr


def subset_g_predictions(source,out,frozen,partition):
    allowed = {y:frozen[y]["selected"]["family"] for y in OUTCOMES}
    names = {y: ("hist_S0" if f=="hist" else "linear_S0") for y,f in allowed.items()}
    file = source.g/f"g_predictions_{'validation' if partition=='validation' else 'train_oof'}.csv"
    cols = KEY+["y_name","fold_id","y_true","prediction_model","model_name","dataset_split","y_definition_version","prediction_reference_time","analysis_anchor_id"]
    blocks = []
    for p in pd.read_csv(file,usecols=cols,chunksize=100000):
        blocks.append(p.loc[p.y_name.map(names).eq(p.model_name)])
    saved = pd.concat(blocks,ignore_index=True)
    joined = []
    for y in OUTCOMES:
        mid = frozen[y]["selected"]["model_id"]
        folds = [-2] if partition=="validation" else [1,2,3]
        for fold in folds:
            h = load_shard(out,y,mid,fold)
            g = saved[saved.y_name.eq(y)&saved.fold_id.eq(fold)].rename(columns={"y_true":"g_y","prediction_model":"prediction_saved_g","fold_id":"cv_fold"})
            keys = KEY+["y_name","cv_fold","dataset_split","y_definition_version","prediction_reference_time","analysis_anchor_id"]
            q = h.merge(g[keys+["g_y","prediction_saved_g"]],on=keys,how="left",validate="one_to_one")
            source.check(f"saved_G_{y}_{fold}_aligned",len(q)==len(h) and q.prediction_saved_g.notna().all() and q.g_y.eq(q.y_true).all())
            q["prediction_refit_g"] = q.prediction_s_only
            q["prediction_s_only"] = q.prediction_saved_g
            for r in paired_summary(q,Y_SPECS[y]["kind"],reps=300 if fold==-2 else 0):
                joined.append(dict(y_name=y,fold=fold,partition=partition,model_id=mid,baseline_type="saved_G_full_training_filtered_to_H_keys",n=len(q),games=q.game_pk.nunique(),**r))
    return joined


def diagnostics(out,validation,selected):
    subgroup,calibrations,states = [],[],[]
    for y,choice in selected.items():
        p = load_shard(out,y,choice["selected"]["model_id"],-2)
        f = p.merge(validation[KEY+["inning","inning_topbot","score_diff","runner_state","outs_before","batting_we_before","li_before","li_nested_low_sample"]],on=KEY,validate="one_to_one")
        kind = Y_SPECS[y]["kind"]
        if y in ("Y2","Y4"):
            dimensions = ["inning","inning_topbot","score_diff","outs_before","runner_state"]
            f["probability_change_pp"] = 100*(f.prediction_s_plus_h-f.prediction_s_only)
            for state, sample in sorted(f.groupby(dimensions),key=lambda entry:len(entry[1]),reverse=True)[:10]:
                delta = sample.probability_change_pp
                states.append(dict(y_name=y,**dict(zip(dimensions,state)),n=len(sample),games=sample.game_pk.nunique(),
                                   g_prob_pct=100*sample.prediction_s_only.mean(),change_mean_pp=delta.mean(),
                                   change_q05_pp=delta.quantile(.05),change_q95_pp=delta.quantile(.95)))
        groups = dict(inning=f.inning,phase=pd.cut(f.inning,[0,3,6,9],labels=["early","middle","late"]), side=f.inning_topbot,
                      margin=f.score_diff, score_state=np.sign(f.score_diff),outs=f.outs_before,base=f.runner_state,
                      WE=pd.cut(f.batting_we_before,[0,.2,.4,.6,.8,1],include_lowest=True),
                      LI=pd.cut(f.li_before,[0,.85,2,np.inf],include_lowest=True,right=False), low_sample_LI=f.li_nested_low_sample)
        for name,series in groups.items():
            for level,ix in series.astype(str).groupby(series.astype(str)).groups.items():
                q = f.loc[ix]
                for r in paired_summary(q,kind,reps=0):
                    subgroup.append(dict(y_name=y,group=name,level=level,n=len(q),games=q.game_pk.nunique(),small_group=len(q)<200 or q.game_pk.nunique()<20,**r))
        if kind=="binary":
            for model,column in [("S","prediction_s_only"),("S+H","prediction_s_plus_h")]:
                c = calibration(p.y_true.to_numpy(),p[column].to_numpy())
                c["y_name"],c["model"],c["partition"] = y,model,"validation"
                calibrations.append(c)
    a,b = pd.DataFrame(subgroup),pd.concat(calibrations,ignore_index=True)
    write_csv(a,out,"h_subgroup_results")
    write_csv(pd.DataFrame(states),out,"h_same_state_prediction_differences")
    write_csv(b,out,"h_calibration_results")
    return a,b


def importance(out,results,cv,pairs):
    """Coefficients and held-forward group-wise ablations, on training folds only."""
    rows = []
    for r in results[results.family.eq("linear") & results.h.ne("H0")].itertuples():
        bundle = joblib.load(out/r.model_path)
        m = bundle["pipeline"]
        for name,c in zip(m["preprocessing"].get_feature_names_out(),m["estimator"].coef_.ravel()):
            if name.startswith("history__"):
                rows.append(dict(y_name=r.y_name,model_id=r.model_id,feature=name,method="train_fit_coefficient",importance=c))
    ablation = []
    for y in ("Y2","Y4"):
        for fold in (1,2,3,-2):
            full = (cv if fold!=-2 else results)
            full = full[full.y_name.eq(y)&full.fold.eq(fold)&full.family.eq("hist")&full.s.eq("S0")&full.cohort.eq("common")&full.tune.eq("base")]
            reference = full.loc[full.h.eq("H6"),"log_loss"].iloc[0]
            for r in full[full.h.str.startswith("omit_")].itertuples():
                ablation.append(dict(y_name=y,fold=fold,removed_family=r.h.removeprefix("omit_"),n=r.n,full_log_loss=reference,ablated_log_loss=r.log_loss,delta_removed=r.log_loss-reference))
                if fold!=-2:
                    rows.append(dict(y_name=y,model_id="common_S0_H6_hist_base",feature=r.h.removeprefix("omit_"),method="forward_CV_held_fold_group_ablation",importance=r.log_loss-reference,fold=fold))
    imp = pd.DataFrame(rows)
    write_csv(imp,out,"h_feature_importance")
    abl = pd.DataFrame(ablation)
    write_csv(abl,out,"h_feature_ablation")
    return imp,abl


def finalize(source,out,train,validation,etrain,evalg,cv,cv_pairs,results,pairs,selected):
    source.check("saved_train_OOF_prediction_keys_and_counts",save_predictions(out,cv,True))
    source.check("saved_validation_prediction_keys_and_counts",save_predictions(out,results,False))
    source.check("train_and_validation_disjoint",not set(train.game_pk)&set(validation.game_pk) and train.game_date.max()<validation.game_date.min())
    test_games = set(source.split.loc[source.split.dataset_split.eq("test"),"game_pk"])
    source.check("final_test_Y_never_retained",not source.outcome_games & test_games)
    global_count = pd.read_csv(source.base/"sequence_build_20261127/research_pa_2026_sequence.csv",usecols=KEY+["is_completed"])
    source.check("all_source_PA_preserved",len(global_count)==184288 and global_count.game_pk.nunique()==2429 and not global_count.duplicated(KEY).any())
    source.check("completed_source_PA_preserved",int(global_count.is_completed.sum())==183849)
    raw = sum(len(c) for c in pd.read_csv(source.root/"statcast_2026_regular_season_raw.csv",usecols=["game_pk"],chunksize=100000))
    source.check("source_raw_rows",raw==716792)
    inventory,corr = feature_tables(source,out,train,validation)
    eligibility = pd.concat([etrain,evalg],ignore_index=True)
    write_csv(eligibility,out,"h_analysis_eligibility")
    write_csv(eligibility[eligibility.provisional_H_common.eq(True)],out,"h_common_comparison_sample")
    sub,cal = diagnostics(out,validation,selected)
    imp,abl = importance(out,results,cv,pairs)
    registry = results[["y_name","model_id","s","h","family","cohort","param","n_train","train_first_date","train_last_date","model_path","hyperparameters","feature_columns"]].assign(model_version=VERSION,cv_file="h_cv_folds.csv",seed=SEED,sklearn=__import__("sklearn").__version__,preprocessing="G numeric median + missing indicator + scale; H numeric uses same rules; G rare OHE for S categoricals")
    write_csv(registry,out,"h_model_registry")
    saved_g = pd.DataFrame(subset_g_predictions(source,out,selected,"train_oof")+subset_g_predictions(source,out,selected,"validation"))
    write_csv(saved_g,out,"h_saved_g_filtered_comparison")
    uncertainty = pairs[pairs.h.ne("H0")].copy()
    write_csv(uncertainty,out,"h_uncertainty_results")
    combined = pd.concat([cv_pairs,pairs],ignore_index=True)
    write_csv(combined[combined.h.isin(["L1","L3","L5"]) & combined.cohort.eq("common")],out,"h_history_length_comparison")
    write_csv(combined[combined.h.isin(["H5","H0","no_WPA_RE24","complete_probe"])],out,"h_robustness_results")
    write_csv(pd.DataFrame(source.manifest),out,"h_dataset_manifest")
    fmeta = pd.read_csv(source.f/"f_hypothesis_readiness_updated.csv").set_index("hypothesis_id")
    mapping = make_hypothesis_mapping(source,fmeta)
    write_csv(mapping,out,"h_hypothesis_feature_mapping")
    summary = []
    for y,choice in selected.items():
        mid = choice["selected"]["model_id"]
        p = pairs[pairs.y_name.eq(y)&pairs.model_id.eq(mid)]
        v = results[results.y_name.eq(y)&results.model_id.eq(mid)].iloc[0]
        b = results[results.y_name.eq(y)&results.model_id.eq(choice["paired"]["model_id"])].iloc[0]
        for r in p.itertuples():
            summary.append(dict(y_name=y,priority=OUTCOMES[y]["priority"],h=choice["selected"]["h"],family=choice["selected"]["family"],
                                n_train=v.n_train,n_validation=r.n,games=r.games,metric=r.metric,G_refit=r.s_loss,H=r.h_loss,
                                delta=r.difference,ci_low=r.ci_low,ci_high=r.ci_high,improving_train_folds=choice["improving_folds"],
                                G_ece=b.get("ece_10_equal_width"),H_ece=v.get("ece_10_equal_width"),G_auc=b.get("roc_auc"),H_auc=v.get("roc_auc"),
                                G_pr_auc=b.get("pr_auc"),H_pr_auc=v.get("pr_auc"),G_rmse=b.get("rmse"),H_rmse=v.get("rmse")))
    summary = pd.DataFrame(summary)
    write_csv(summary,out,"h_summary")
    handoff = registry.merge(pd.DataFrame([dict(y_name=y,model_id=c["selected"]["model_id"],paired=c["paired"]["model_id"]) for y,c in selected.items()]),on=["y_name","model_id"])
    handoff["y_definition_version"] = "D2_E2_interval_v1"
    handoff["reference"] = "before_first_observation_current_PA"
    handoff["fixed_keys"] = "h_common_comparison_sample.csv"
    handoff["fixed_prediction_files"] = "h_predictions_train_oof.csv;h_predictions_validation.csv"
    handoff["uncertainty"] = "same PA keys, paired 300 game bootstrap, seed 20261204"
    handoff["validation_convention"] = "G evaluated same 364 games; H configuration frozen from forward training CV"
    write_csv(handoff,out,"h_handoff_to_i")
    source.check("input_G_and_F_SHA256_unchanged",all(digest(p)==h for p,h in source.g_hashes.items()))
    source.check("upstream_input_SHA256_unchanged",all(digest(p)==h for p,h in source.hashes.items()))
    source.check("selection_frozen_and_IDs_saved",len(handoff)==5 and (out/"h_selection_frozen.json").is_file())
    write_csv(pd.DataFrame(source.audits),out,"h_validation_checks")
    if not all(row["passed"] for row in source.audits):
        print([row for row in source.audits if not row["passed"]],flush=True)
        raise ValueError("H audit failed")
    write_reports(out,summary,cv,cv_pairs,pairs,inventory,corr,sub,cal,abl,mapping,source.audits,len(registry))
    figures(out,summary,cv_pairs,pairs,sub,cal,abl,selected)
    print(f"PHASE H COMPLETE {len(source.audits)} checks",flush=True)


def make_hypothesis_mapping(source,fmeta):
    rows = []
    approximations = {
        1:"prev_offensive_inning_3up3down",2:"prev_defensive_inning_3up3down",3:"prev_defensive_inning_strikeouts",4:"prev_defensive_inning_pitches",5:"prev_offensive_inning_runs",6:"h_prior_scored_first",7:"prev_offensive_inning_risp_lob",8:"h_escaped_risp",
        9:"h_wp_prior_interval",11:"h_error_1;h_hit_1",13:"h_prior_ties",14:"h_prior_reverse;h_prior_scored_first",15:"h_prior_max_deficit",17:"h_prior_ties;h_hr_1",19:"h_we_change_3",22:"h_pitcher_walks_3;h_pitcher_hits_3",23:"h_hr_1",24:"h_pitcher_last_error",25:"h_cs_prior_interval",28:"h_prior_max_deficit;h_prior_score_step",29:"h_pitcher_last_error;h_pitcher_zone_delta",30:"h_pitch_change_prior;h_pitcher_hits_3",31:"h_pitch_change_prior;h_prior_conceded_step",32:"h_pitch_change_mid_half_prior",35:"h_pitch_change_prior",36:"h_bunt_1",
    }
    for n in range(1,37):
        history = F_FIVE.get(n,approximations.get(n,""))
        rows.append(dict(hypothesis_id=n,F_description=fmeta.loc[n,"description"],F_readiness=fmeta.loc[n,"status"],H_columns=history,
                         auxiliary_Y=F_TARGET.get(n,""),interpretation="separate original-Y predictive check (observed PA cohort)" if n in F_FIVE else "related predictor only; original causal/event comparison differs" if history else "original design requires a different anchor or unsupported history"))
    return pd.DataFrame(rows)


def write_reports(out,summary,cv,cv_pairs,pairs,inv,corr,sub,cal,abl,mapping,audits,n_models):
    show = summary[["y_name","h","family","n_train","n_validation","games","metric","G_refit","H","delta","ci_low","ci_high","improving_train_folds"]]
    focal = summary[summary.y_name.isin(["Y2","Y4"])&summary.metric.eq("log_loss")]
    cls = summary[summary.metric.eq("log_loss")][["y_name","G_ece","H_ece","G_auc","H_auc","G_pr_auc","H_pr_auc"]]
    cv_main = cv_pairs[cv_pairs.y_name.isin(["Y2","Y4"])&cv_pairs.s.eq("S0")&cv_pairs.family.eq("hist")&cv_pairs.metric.eq("log_loss")&cv_pairs.cohort.eq("common")&cv_pairs.tune.eq("base")]
    cv_table = cv_main.groupby(["y_name","h"]).difference.agg(mean_delta="mean",sd="std",improving_folds=lambda p:p.lt(0).sum()).reset_index()
    original = pairs[pairs.cohort.eq("original_F")&pairs.h.ne("H0")&~pairs.metric.eq("brier")]
    cv_original = cv_pairs[cv_pairs.cohort.eq("original_F")&cv_pairs.h.ne("H0")&~cv_pairs.metric.eq("brier")].groupby(["y_name","h"]).difference.agg(mean_delta="mean",improving_folds=lambda v:v.lt(0).sum()).reset_index()
    sensitivity = pairs[pairs.y_name.isin(["Y2","Y4"])&pairs.family.eq("hist")&pairs.metric.eq("log_loss")&pairs.tune.eq("base") & pairs.h.isin(["H5","L1","L3","L5","no_WPA_RE24","complete_probe"])]
    score = "主比較は同じ学習打席で作り直したSモデルとS＋Hモデル。評価打席・正解・試合・前方fold・モデル設定を対応させ、差はH−S。負の値は損失の低下を表す。Gの全対象での予測を絞った参考比較はh_saved_g_filtered_comparison.csv。\n"
    defs = """
主Y-Aは作業GのY2（現在を第1打席とする同じ攻撃チームの3完了PAの得点有無）。主Y-BはGのY4（現在半回の残り得点有無）。Y3は5完了PAの得点数、Y1は現在PA研究出塁、Y5は次の攻撃半回の得点有無。3/5PAは同じ試合で半回をまたぐ。窓が不足する結果は欠損。PA起点は最初の観測直前。

Gの暫定共通集合を全5Yに適用した。主要Yの学習／検証PAはY2が84,857／18,868、Y4が86,816／19,294。初期学習期間だけのPAにはOOF予測が存在しない。完全ケース、F元Yの予備分析には別の対象を使用する。各比較内ではS・S＋Hの学習と評価キーを揃えた。
"""
    design = """
S0は回・表裏・点差・アウト・走者。S2と選手IDを含むS3は補助系列。Gの中央値補完・欠損指示・標準化・カテゴリ符号化を学習fold内で適合。Hは数値のみ。履歴の不存在と不明は監査表で理由を記録し、欠損した観測を0に置き換えない。経過0は直前イベントを示す。

履歴は同一試合・同一チームの先行完了PAを番号で独立再構築。先行半回はE2の終了済み半回と照合。同一投手の集計は混合投手PAへの帰属を避け、連続Kは交代で区切る。現在PA内にある公式イベントは主Hに入れず、先行PAに帰属する確認済み走者イベントを利用。投手交代は開始投手が前観測の終了投手と違う場合を先行PAについて検出する。未取得の代打・代走、当該PA先頭の介入と未検証の塁進行経路は対象外。得点経路は観測開始スコアの間の動きに限り、観測の間で複数回変化した場合は復元できない。

WPAはE2確認済みの攻撃側WPAを同一攻撃チーム内で集計。RE24はE2の確認／採用済み終了状態・得点を用い、各学習期間内で推定したRE表で再計算。評価foldの結果は推定表に混ぜない。元の固定E2 RE24値を歴史入力として再利用しない。補助系列のLIもG方式で各fold内から構成した。
"""
    selection = """
固定したGの前方3fold（初期669試合、後続348／338／350試合）で、Dummy、ロジスティック／ポアソン、HistGradientBoostingを比較。主系列は各Hセットを同一条件で比較。学習CVの主要損失の平均が最良から分類0.001／計数0.005以内なら、改善fold数、履歴列数、平均損失の順を採用。Gで採用されたモデル系列を主系列として維持。主Yの基準設定に加え、正則化・葉数の代替設定もG/H両方で比較した。

Hは選択を保存してから検証364試合の結果を読み込んだ。Gがすでに同じ364試合を評価済みで、Gの比較設計はHに継承されている。この期間は研究全体として再利用された検証であり、外部データへの一般化評価は最終工程に残る。
"""
    interval = """
95%区間は同じ試合のS・S＋H予測を対応させ、試合単位で300回復元抽出（seed 20261204）。保存モデルを固定した評価標本の区間。学習・モデル選択や多数の補助比較を含む全不確実性は反映しない。Fの元Y分析は探索的で、条件・起点の対応が近い予測試験として扱う。Hの予測差や係数を因果効果として解釈しない。
"""
    transfer = """
Iでは h_selection_frozen.json、h_handoff_to_i.csv、h_common_comparison_sample.csv と2種類の対応予測CSVを使用。主要YはY2・Y4、SはS0、H・モデル・パラメータは凍結JSONを参照。同じPAキーと結果を確認し、同じ試合をG/Hで再標本化する。検証結果を受けて仕様を更新する場合は探索的変更として別に記録する。最終評価360試合のYは本工程の対象外。予測差の時系列解釈と正式比較はIに残す。
"""
    good = focal.loc[focal.ci_high.lt(0),"y_name"].tolist()
    line = f"主要Yのうち、対応95%区間が0より下の対象は {', '.join(good) if good else 'なし'}。"
    reports = {
      "h_history_model_report": "# 作業Hの結果\n\n判定B。主要2Yと副次3Yの対応予測を保存し、作業Iで正式比較できる。\n\n"+line+"\n\n"+md_table(show)+defs+score+interval,
      "h_feature_design_report": "# 履歴特徴量と時点\n"+design+"\n"+md_table(inv.groupby(["history_category","family"],as_index=False).feature_name.count())+"\n\n全変数と含有セットはh_feature_inventory.csv、h_feature_sets.csv。元F仮説との対応はh_hypothesis_feature_mapping.csv。\n",
      "h_methodology_report": "# Hの方法\n"+defs+design+selection+score+interval,
      "h_model_comparison_report": "# 対応モデル比較\n\n"+score+md_table(cv_table)+"\n\n"+md_table(show)+selection,
      "h_validation_report": "# 検証364試合\n\n"+md_table(show)+selection+interval+"\n各条件の数と差はh_subgroup_results.csv。200PAまたは20試合に満たない群は小標本として表示。\n",
      "h_calibration_report": "# キャリブレーション\n\n"+md_table(cls)+"\n\n等幅10区分の平均予測、実測率、件数を保存。ECEは確率分布と対象構成に依存する。補正の再学習は行っていない。\n",
      "h_feature_importance_report": "# 履歴分類の除外と重要度\n\n"+md_table(abl.groupby(["y_name","removed_family"],as_index=False).delta_removed.mean())+"\n\n除外差は対応するH6との差。正値は除外による悪化。各foldと検証期間はh_feature_ablation.csv参照。相関の高い変数は代替可能なので、係数や除外差を単独の因果寄与とみなさない。\n\n"+md_table(corr.assign(abs_corr=corr.correlation.abs()).nlargest(12,"abs_corr").drop(columns="abs_corr"))+"\n",
      "h_robustness_report": "# 感度分析とFの元Y\n\n"+md_table(sensitivity[["y_name","s","h","cohort","n","difference"]])+"\n\n## 元Yでの学習内CV\n\n"+md_table(cv_original)+"\n\n## 元Yでの検証\n\n"+md_table(original[["y_name","h","n","difference","ci_low","ci_high"]])+"\n\nH7セットはFの仮説10・20・21・26・27の履歴を含む。元Yの補助比較は得点、出塁、三振、初球スイング、Chaseを個別に扱う。Chaseはボール球数で重み付けした二項損失。Sに選手IDを入れる感度比較では希少IDの統合が残り、能力差を完全に調整できない。\n",
      "h_handoff_to_i": "# 作業Iへの引継ぎ\n"+transfer,
      "h_audit_report": f"# 作業Hの監査\n\n{len(audits)}件の実データ検査を通過。保存{n_models}モデルの再ロード、主要キー・結果・最終評価の隔離・入力ハッシュを検査。詳細はh_validation_checks.csv。作業Gの保存予測も結合時にYを照合した。\n"+selection,
      "data_dictionary": "# Hデータ辞書\n\nprediction_s_onlyは同じ学習対象・モデル設定のS予測。prediction_s_plus_hは対応する候補予測。comparison_sample_flagはcommon、complete、original_F。cv_fold=1・2・3は学習内OOF、-2は独立検証。history_quality_flagは候補Hの欠損有無を示す。trialsはChaseの分母（その他は1）。h_feature_setsはHセットID、history_categoryは研究上の分類。差differenceはS＋H−S。\n",
    }
    for name,body in reports.items():
        (out/f"{name}.md").write_text(body)


def figures(out,summary,cv_pairs,pairs,sub,cal,abl,selected):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    folder = out/"figures"; folder.mkdir(exist_ok=True)
    teal,gray = "#087f79","#6b7280"
    def save(fig,name):
        fig.tight_layout()
        for ext in ["png","svg"]:
            fig.savefig(folder/f"{name}.{ext}",dpi=140,bbox_inches="tight")
        plt.close(fig)
    for y in ["Y2","Y4"]:
        mid = selected[y]["selected"]["model_id"]
        main = pairs[pairs.y_name.eq(y)&pairs.metric.eq("log_loss")&pairs.s.eq("S0")&pairs.family.eq("hist")&pairs.cohort.eq("common")&pairs.tune.eq("base")]
        cv = cv_pairs[cv_pairs.y_name.eq(y)&cv_pairs.metric.eq("log_loss")&cv_pairs.model_id.eq(mid)].sort_values("fold")
        fig,ax=plt.subplots(figsize=(6.6,3.3))
        ax.plot(cv.fold,cv.s_loss,"o-",label="S",color=gray); ax.plot(cv.fold,cv.h_loss,"o-",label="S + H",color=teal)
        ax.set(xticks=[1,2,3],xlabel="Forward CV fold",ylabel="Log loss",title=f"{y} | selected models on the same folds");ax.legend();save(fig,y+"_cv")
        for key,codes in [("history_sets",[f"H{i}" for i in range(1,8)]),("window_length",["L1","L3","L5"])]:
            q=main.set_index("h").reindex(codes).dropna(subset=["difference"])
            fig,ax=plt.subplots(figsize=(7,3.6));ax.axvline(0,color=gray)
            ax.errorbar(q.difference,q.index,xerr=[q.difference-q.ci_low,q.ci_high-q.difference],fmt="o",color=teal,capsize=3)
            ax.set(xlabel="Validation log loss difference (S + H minus S)",title=f"{y} | {key.replace('_',' ')}");save(fig,y+"_"+key)
        for metric in ["log_loss","brier"]:
            r=summary[summary.y_name.eq(y)&summary.metric.eq(metric)].iloc[0]
            fig,axes=plt.subplots(1,2,figsize=(8,3.3))
            axes[0].bar(["S","S + H"],[r.G_refit,r.H],color=[gray,teal]);axes[0].set(ylabel=metric.replace("_"," ").title())
            axes[1].axvline(0,color=gray);axes[1].errorbar(r.delta,0,xerr=[[r.delta-r.ci_low],[r.ci_high-r.delta]],fmt="o",color=teal,capsize=4);axes[1].set(yticks=[],xlabel="Difference with paired 95% interval")
            fig.suptitle(f"{y} | independent evaluation of frozen models");save(fig,y+"_"+metric)
        fig,axes=plt.subplots(1,2,figsize=(8,3.6))
        axes[0].plot([0,1],[0,1],"--",color=gray)
        for model,color in [("S",gray),("S+H",teal)]:
            c=cal[cal.y_name.eq(y)&cal.model.eq(model)]
            axes[0].plot(c.predicted,c.observed,"o-",label=model,color=color)
            axes[1].plot(c.bin,c.n,"o-",label=model,color=color)
        axes[0].set(xlabel="Mean prediction",ylabel="Observed rate",xlim=(0,1),ylim=(0,1))
        axes[1].set(xlabel="Probability bin",ylabel="Validation PA");axes[0].legend();fig.suptitle(f"{y} | calibration");save(fig,y+"_calibration")
        for group in ["inning","WE","LI"]:
            q=sub[sub.y_name.eq(y)&sub.group.eq(group)&sub.metric.eq("log_loss")].copy()
            if group=="inning":q=q.sort_values("level",key=lambda s:s.astype(int))
            fig,ax=plt.subplots(figsize=(7,3.6));ax.axhline(0,color=gray,lw=.8)
            ax.bar(q.level,q.difference,color=[gray if v else teal for v in q.small_group]);ax.tick_params(axis="x",rotation=20)
            for i,r in enumerate(q.itertuples()):
                ax.annotate(f"n={r.n}",(i,r.difference),textcoords="offset points",xytext=(0,3 if r.difference>=0 else -11),ha="center",fontsize=8)
            ax.set(ylabel="Log loss difference",title=f"{y} | validation by {group}");ax.margins(y=.22);save(fig,y+"_by_"+group)
        a=abl[abl.y_name.eq(y)&abl.fold.ne(-2)].groupby("removed_family").delta_removed.mean().sort_values()
        fig,ax=plt.subplots(figsize=(6.5,3.8));ax.barh(a.index,a,color=teal);ax.axvline(0,color=gray);ax.set(xlabel="Mean CV log loss change after removal",title=f"{y} | H6 group ablation");save(fig,y+"_ablation")
        states = pd.read_csv(out/"h_same_state_prediction_differences.csv",dtype={"runner_state":str})
        q = states[states.y_name.eq(y)].head(6).iloc[::-1]
        labels = [f"{r.inning}{r.inning_topbot[0]} / {r.score_diff:+d} / {r.outs_before} out / {r.runner_state} (n={r.n})" for r in q.itertuples()]
        fig,ax=plt.subplots(figsize=(8.7,3.8))
        ax.axvline(0,color=gray,lw=.8)
        ax.hlines(labels,q.change_q05_pp,q.change_q95_pp,color=teal,linewidth=2)
        ax.scatter(q.change_mean_pp,labels,color=teal,zorder=3)
        ax.set(xlabel="S + H minus S (percentage points; dots: mean, lines: 5th–95th percentile)",
               title=f"{y} | predicted changes within the most common exact S0 states")
        save(fig,y+"_paired_prediction_difference")
