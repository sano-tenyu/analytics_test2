"""Same-information comparisons, state transitions and independent integrity checks."""
import argparse
import json
import subprocess
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

import run_phase_k_r3_4 as v
import supplement_phase_k_r3_4 as supplement
import run_phase_k_r3_8 as m
import run_phase_k_r3_3 as old


def diagnose(d, output):
    d = d.loc[d.J_Y_score_1.notna()].copy()
    train = d.loc[d.dataset_split.eq("train")]
    val = d.loc[d.dataset_split.eq("validation")].copy()
    spec = v.specs(d)
    ordered_geometry = ["W_fixed5", "R_fixed5"] + spec["BM10"][2:]
    configurations = {
        "S": [], "WR_same5": spec["BV02_fixed"], "orderless_same5": spec["orderless"],
        "lags_same5": spec["BM09"], "geometry_same5": ordered_geometry,
        "O": ["OW_all", "OR_all"], "D": ["DW_all", "DR_all"], "O_and_D": spec["BM07"],
        "H": v.H, "H_plus_WR": spec["BM13"], "nonlinear_S": spec["BM16"],
        "nonlinear_S_plus_WR": spec["BM16"] + spec["BM05"],
    }
    d["W_previous_norm"] = np.hypot(d.W_end - d.WL1, d.R_end - d.RL1)
    d["is_amplified"] = d.norm05.gt(d.W_previous_norm)
    d["is_reinforcing"] = (d.WL1 * (d.W_end - d.WL1) + d.RL1 * (d.R_end - d.RL1)).gt(0)
    q = train.norm05.quantile(.9)
    d["large"] = d.norm05.ge(q)
    grp = d.groupby("game_pk", sort=False)
    contiguous = grp.last_order.shift().lt(d.first_order) & grp.at_bat_number.shift().add(1).eq(d.at_bat_number)
    prev = grp.large.shift().eq(True)
    direction = (d.W_end * grp.W_end.shift() + d.R_end * grp.R_end.shift()) * d.home_sign * grp.home_sign.shift()
    d["transition"] = np.select(
        [~contiguous, ~prev & d.large, prev & ~d.large, prev & d.large & direction.lt(0), prev & d.large],
        ["unobserved_previous", "onset", "exit", "reversal", "remain_large"], default="remain_small")
    v.save(d.groupby(["dataset_split", "transition"]).agg(
        n=("game_pk", "size"), games=("game_pk", "nunique"), score=("J_Y_score_1", "mean"),
        amplified=("is_amplified", "mean"), reinforcing=("is_reinforcing", "mean"),
        margin=("margin", "mean")).reset_index(), output, "transitions.csv")
    comparisons = [
        ("WR_same5", "orderless_same5"), ("orderless_same5", "lags_same5"),
        ("orderless_same5", "geometry_same5"), ("S", "O"), ("S", "D"),
        ("O", "O_and_D"), ("D", "O_and_D"), ("H", "H_plus_WR"),
        ("nonlinear_S", "nonlinear_S_plus_WR"),
    ]
    rows = []
    with threadpool_limits(limits=2):
        ab = m.design(train, val)
        for domain, target in [("score", "J_Y_score_1"), ("strikeout", "J_Y_strikeout_1")]:
            assert train[target].notna().all() and val[target].notna().all()
            preds = {k: m.predict(train, val, columns, target, "binary", ab=ab)
                     for k, columns in configurations.items()}
            for base, candidate in comparisons:
                rows.append(dict(domain=domain, baseline=base, model=candidate, train=len(train),
                                 validation=len(val), **m.boot(val[target], preds[base], preds[candidate],
                                                              val.game_pk, "binary")))
    result = pd.DataFrame(rows)
    result["q_value"] = old.bh(result.p_value)
    v.save(result, output, "matched_information_comparisons.csv")


def context(d, output):
    """Exploratory checks using frozen validation predictions and fixed state groups."""
    pred = pd.read_csv(output / "paired_predictions.csv.gz")
    pred = pred[pred.family.eq("linear")]
    train = d[d.dataset_split.eq("train")]
    high_li = train.LI.quantile(.75)
    filters = {
        "innings_1_3": pred.inning.le(3), "innings_4_6": pred.inning.between(4, 6),
        "innings_7_plus": pred.inning.ge(7), "close_1": pred.margin.abs().le(1),
        "gap_2_plus": pred.margin.abs().ge(2), "RISP": pred.s_RISP.eq(1),
        "no_RISP": pred.s_RISP.eq(0), "high_LI": pred.LI.ge(high_li),
    }
    rows = []
    for name, mask in filters.items():
        for domain, z in pred[mask & pred.domain.isin(m.MAIN)].groupby("domain"):
            if z.game_pk.nunique() < 20:
                continue
            mode = "continuous" if domain == "pitcher_action" else "binary"
            a = m.boot(z.Y, z.BM00, z.BM05, z.game_pk, mode)
            rows.append(dict(domain=domain, condition=name, n=len(z), high_li_q75=high_li, **a))
    r = pd.DataFrame(rows)
    r["q_value"] = old.bh(r.p_value)
    v.save(r, output, "condition_prediction.csv")

    cols = v.specs(d)
    z = d[d.dataset_split.eq("validation")].copy()
    z["sequence"] = pd.util.hash_pandas_object(z[cols["BM09"]].round(6), index=False)
    loss = []
    for precision in [1, 2, 3, 4]:
        for name, candidates in [("scalar", ["N06"]), ("WR", cols["BM05"]),
                                 ("ordered", cols["BM09"]), ("PCA4", cols["BM12"])]:
            h = pd.util.hash_pandas_object(z[candidates].round(precision), index=False)
            a = z.groupby([z.stratum, h]).sequence.agg(["size", "nunique"])
            loss.append(dict(precision=precision, representation=name,
                             fraction=a.loc[a["nunique"].gt(1), "size"].sum()/len(z)))
    v.save(loss, output, "collision_precision_sensitivity.csv")


def routes(d, output):
    """Forecast own offense and next defense from the same frozen origin, without future state."""
    full = joblib.load(v.P / "prepared_full.joblib")
    assert set(full.game_pk) <= set(pd.read_csv(output / "allowed_games.csv").game_pk)
    targets = []
    known = full[full.completed]
    groups = dict(tuple(known.groupby(["game_pk", "home_sign"], sort=False)))
    for (game, home), a in d.groupby(["game_pk", "home_sign"], sort=False):
        b = groups.get((game, -home))
        if b is None:
            continue
        b = b.sort_values("first_order")
        at = np.searchsorted(b.first_order.to_numpy(), a.first_order.to_numpy(), side="right")
        valid = at < len(b)
        end = b.iloc[at[valid]]
        targets.append(pd.DataFrame({"origin_index": a.index[valid], "target_game": end.game_pk.to_numpy(),
                                     "target_pa": end.at_bat_number.to_numpy(),
                                     "target_first_order": end.first_order.to_numpy(),
                                     "next_defense_score": end.J_Y_score_1.to_numpy()}))
    q = pd.concat(targets).set_index("origin_index", verify_integrity=True)
    d = d.join(q)
    assert d.loc[q.index, "first_order"].lt(q.target_first_order).all()
    v.save(d[["game_pk", "at_bat_number", "dataset_split", "target_game", "target_pa",
              "target_first_order", "next_defense_score"]], output, "offense_defense_targets.csv")
    rows = []
    for target in ["J_Y_score_1", "next_defense_score"]:
        z = d[d[target].notna()]
        tr = z[z.dataset_split.eq("train")]
        va = z[z.dataset_split.eq("validation")]
        ab = m.design(tr, va)
        groups = {"S": [], "O": ["OW_all", "OR_all"], "D": ["DW_all", "DR_all"], "O+D": v.specs(d)["BM07"]}
        preds = {k: m.predict(tr, va, x, target, "binary", ab=ab) for k, x in groups.items()}
        for a, b in [("S", "O"), ("S", "D"), ("S", "O+D"), ("O", "O+D"), ("D", "O+D")]:
            rows.append(dict(target=target, baseline=a, model=b, train=len(tr), validation=len(va),
                             validation_observed=len(va)/d.dataset_split.eq("validation").sum(),
                             **m.boot(va[target], preds[a], preds[b], va.game_pk, "binary")))
    r = pd.DataFrame(rows)
    r["q_value"] = old.bh(r.p_value)
    v.save(r, output, "offense_defense_routes.csv")


def verify_targets(d, output):
    """Trace every observed fixed horizon to a source PA, including censored origins."""
    full = joblib.load(v.P / "prepared_full.joblib")
    allowed = set(pd.read_csv(output / "allowed_games.csv").game_pk)
    assert set(full.game_pk) <= allowed
    done = full[full.completed].sort_values(["game_pk", "first_order"]).copy()
    groups = done.groupby(["game_pk", "home_sign"], sort=False)
    cols = ["at_bat_number", "first_order", "half_id",
            "J_Y_score_1", "J_Y_reach_1", "J_Y_strikeout_1"]
    origins = d.set_index(v.KEY)
    tall, counts = [], []
    for h in range(1, 11):
        future = groups[cols].shift(1-h).set_axis(pd.MultiIndex.from_frame(done[v.KEY])).reindex(origins.index)
        out = origins[["dataset_split", "first_order", "half_id"]].copy()
        out["h"] = h
        out["future_pa"] = future.at_bat_number.astype("Int64")
        out["future_first_order"] = future.first_order
        out["same_half"] = out.half_id.eq(future.half_id).where(future.first_order.notna())
        assert out.future_first_order.dropna().ge(out.first_order[out.future_first_order.notna()]).all()
        for label in ["score", "reach", "strikeout"]:
            y = origins[f"J_Y_{label}_{h}"]
            ref = future[f"J_Y_{label}_1"]
            both = y.notna() & ref.notna()
            counts.append(dict(h=h, outcome=label, checked=int(both.sum()),
                               mismatch=int(y[both].ne(ref[both]).sum()),
                               not_found=int((y.notna() & future.at_bat_number.isna()).sum()),
                               missing_origin_target=int(y.isna().sum()),
                               target_reference_only=int((y.isna() & ref.notna()).sum()),
                               origin_target_only=int((y.notna() & ref.isna()).sum())))
            out[label] = y
        tall.append(out.reset_index())
    v.save(counts, output, "fixed_horizon_audit.csv")
    pd.concat(tall).to_csv(output / "fixed_horizon_targets.csv.gz", index=False)


def audit(output):
    contract = json.loads((output / "analysis_contract.json").read_text())
    d = supplement.population(output)
    trained = joblib.load(output / "geometry_models.joblib")
    stored_models = joblib.load(output / "representative_models.joblib")
    lag = trained["lag"]
    train = d.loc[d.dataset_split.eq("train")]
    targets = pd.read_csv(output / "fixed_horizon_audit.csv")
    comparisons = pd.read_csv(output / "prediction_comparisons.csv")
    route = pd.read_csv(output / "offense_defense_targets.csv")
    score = pd.read_csv(output / "paired_predictions.csv.gz")
    h = pd.read_csv(output / "fixed_origin_M.csv.gz")
    scope = pd.read_csv(output / "allowed_games.csv")
    split = pd.read_csv(m.BASE / "metric_build_20261127/game_split_2026.csv",
                        usecols=["game_pk", "dataset_split"])
    build_source = json.loads((v.P / "final_audit.json").read_text())
    checks = {
        "fixed_id_split": len(scope.merge(split, on=["game_pk", "dataset_split"])) == 2069
                          and not set(scope.game_pk) & set(split.loc[split.dataset_split.eq("test"), "game_pk"]),
        "predictions_use_allowed_ids": set(score.game_pk) | set(h.game_pk) <= set(scope.game_pk),
        "unique_eligible_pa": not d.duplicated(v.KEY).any(),
        "advanced_after_previous_terminal": bool(d.groupby("game_pk").first_order.shift(-1)
                                                 .sub(d.last_order).dropna().gt(0).all()),
        "train_scaler_only": np.allclose(trained["scale"].mean_, train[lag].mean()),
        "path_triangle_inequality": bool(d.norm05.le(d.path_length + 1e-10).all()),
        "cosine_bounds": bool(d.cosine_early_late.dropna().abs().le(1 + 1e-10).all()),
        "unobserved_horizon_excluded": not h.Y.isna().any(),
        "fixed_h1_10_matches_completed_pa": len(targets) == 30 and
            targets[["mismatch", "not_found", "origin_target_only", "target_reference_only"]].eq(0).all().all(),
        "serialized_model_replay": set(stored_models) == {"BM00", "BM05", "BM13"} and
            all(z["max_prediction_error"] < 1e-10 for z in stored_models.values()),
        "reported_delta_arithmetic": np.allclose(comparisons.difference, comparisons.h_loss - comparisons.s_loss),
        "paired_validation_keys": not score.duplicated(v.KEY + ["domain", "family"]).any()
            and not h.duplicated(v.KEY + ["domain", "h"]).any(),
        "same_game_defense_targets": route.target_game.dropna().eq(route.loc[route.target_game.notna(), "game_pk"]).all(),
        "h1_current_pa": len(h.loc[h.h.eq(1)].merge(
            d[v.KEY + ["J_Y_score_1"]], on=v.KEY, validate="many_to_one"
        ).query("domain == 'score' and Y != J_Y_score_1")) == 0,
        "paired_difference_sign": all(np.allclose(score[k], score[a] - score[b]) for k, a, b in [
            ("M_V", "BM05", "BM00"), ("M_V_given_H", "BM13", "BM01"), ("M_V_given_F", "BM14", "BM02")]),
        "same_branch": subprocess.check_output(["git", "branch", "--show-current"], text=True).strip()
                       == contract["branch"],
        "head_unchanged": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
                          == contract["head"],
        "hashes_unchanged": all(old.sha(Path(p)) == digest for p, digest in
                                {**contract["protected"], **contract["upstream"]}.items()),
        "verified_inherited_content_scope": build_source["final360_content_reads"] == 0,
    }
    audit = {k: bool(x) for k, x in checks.items()}
    (output / "independent_audit.json").write_text(json.dumps(audit, indent=2))
    if not all(audit.values()):
        raise ValueError(f"Failed audits: {[k for k in audit if not audit[k]]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", choices=["diagnose", "audit", "context", "routes", "verify_targets"], required=True)
    args = parser.parse_args()
    if args.stage == "audit":
        audit(args.output)
    else:
        globals()[args.stage](supplement.population(args.output), args.output)
