"""Generate review tables from K-N5-Pre and fixed, previously saved aggregates."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist

PRE = "output/phase_k_n5_pre_run01"
CORRECTION = "output/phase_k_n4_correction_run01"
QA = "output/phase_k_n1_retrosheet_run01/qa"
DESIGN = "output/phase_k_n1_11_16_run01"
RUN = "output/phase_k_n5_gate_run01"
CONDITIONS = "既存集計・コード／保護区画の内容0、実データ検定0、学習0、追加合成0"

MISSING = (
    "K-N4_Correction_reaudit_interim.md", "K-N4_Correction_reaudit_ZIP_addendum.md",
    "K-N4_final_independent_audit_summary.md",
)
THIRD_PARTY = (
    "K-N5_pre_independent_audit.md", "K-N5_pre_Codex_correction_instructions.md",
    "K-N5_audit_source_inventory.md", "K-N5_audit_missing_materials.md",
    *(f"K-N5_audit_CSV_addendum_{n:02d}.md" for n in range(1, 4)),
)
GEMINI_SOURCES = (
    "output/G_Q22_Q26_Correction_Report_v1.md", "output/G_Handoff_Submission_20261231_v5.md",
    "output/G_Validation_Preregistration_v2.md", "output/g_q22_q26_audit_v1.json",
    "output/g_review_integration_metrics_v1.json", "output/g_correction_final_metrics_v1.json",
    "scripts/run_q22_q26_audit.py", "scripts/run_g_review_integration.py",
    "handoff/PROJECT_STATE.md", "handoff/DECISION_LOG.md", "handoff/NEXT_TASK_PROMPT.md",
)
CODEX_SOURCES = (
    *(f"{CORRECTION}/{name}.csv" for name in (
        "corrected_comparisons", "kn3_direction_replay", "weighted_estimator_validation",
        "synthetic_calibration_corrected", "event_measurement_quality", "first_pitch_quality",
        "strict_forward_diagnostics", "strict_forward_timing", "legacy_f_recheck", "hypothesis_master",
        "analysis_specification_master", "analysis_result_master", "hypothesis_result_links")),
    *(f"{QA}/{name}.csv" for name in ("annual_summary", "compatibility", "partition_inventory",
                                     "use_history_by_year_hypothesis")),
    *(f"{DESIGN}/{name}.csv" for name in ("official_crosscheck", "retention_and_weights", "power_reference")),
    f"{DESIGN}/design_contract.json",
    *(f"scripts/{name}.py" for name in ("phase_kn1_build", "phase_kn1_power", "phase_kn1_redesign_audit",
                                      "phase_kn2_input", "phase_kn2_models", "phase_kn3_data",
                                      "phase_kn3_relationships", "phase_kn4c_measure", "phase_kn4c_stats")),
    *(f"docs/{name}.md" for name in ("phase_k_n1_history", "phase_k_n1_compatibility", "phase_k_n1_sources",
                                    "phase_k_n1_11_16_quality", "phase_k_n1_11_16_ess", "phase_k_n0_primary")),
)

GAPS = {
    "Q22": ("部分対応", "Gemini Q22・Q23", "CR1で主要5件は再計算。BH7件のうち2件は旧区間から正規近似。正式族・交差依存・混合帰無の較正は未成立。"),
    "Q23": ("表記訂正を確認", "Gemini Q25", "Forward TRF−M06＝−0.0004592。反向きの改善量は＋0.0004592。v5・JSON一致。旧版の表記は来歴として保存。"),
    "Q24": ("部分対応", "Gemini Q24およびQ26", "RE24とU・比較群を区別済み。実推定マスクのSD/IQR、同日境界、同一半回・連続PAと先頭行のガード未解消。"),
    "Q25": ("未解決", "Gemini v2 §5・対応IDなし", "非有意又は小点推定を陰性確認とする記述。事前等価幅と整合する区間・推論に差替えが必要。"),
    "Q26": ("未解決", "Codex第三者再監査3原本・Gemini Q26とは別件", "再監査3原本を取得して版・対象コミット・項目を突合。"),
}

# Existing candidates receive project-level opening status independently of their method rating.
PURPOSE = {
    "IC02a": ("波及・打者行動", "G1/G2/G3/G4", "G2 U、T04/T08、first Swingの互換と独立性。加重FEの最終較正を保留"),
    "IC02b": ("波及・打者行動", "G1/G2/G3/G4", "完了守備半回・全完了PA候補。IC02aと排他的な主要代替"),
    "IC01": ("発生・波及・打者行動", "G1/G2/G3", "全イベント対照0件。三者凡退代理と別。支持・ESS算定不可"),
    "G-H06": ("発生・波及・打者行動", "G1/G2/G3/G4", "PA開始RISP代理。隣接・公式実先頭、群比とG-Validation較正が未確認"),
    "G-H08": ("打者行動", "G1/G2/G3/G4", "履歴1〜3 RE24、固定SDと同日・PAマスク。別推定・別族"),
    "IC03": ("打者行動", "G2/G3/G4", "同攻撃窓と初球分母。T03と同一半回を区別"),
    "IC04": ("波及・結果変化", "G2/G3/G4", "次攻撃先頭の出塁と次攻撃半回の得点は別。IC02a同一支持上の正式精度未算定"),
    "IC05": ("持続性", "G2/G3/G4", "同じ時計・共通起点・h到達、希少hで推定失敗"),
    "IC06": ("発生・波及・打者行動", "G2/G3/G4", "実失点とUは別。完了した半回の得点・隣接を照合"),
    "IC07": ("発生・投手結果", "G2/G3/G4", "F21元定義のK≥2対0。K1を除外し登板の本人・起点を照合"),
    "G-H01": ("結果変化", "G1/G2/G4", "出塁とRE24を分離。陰性の等価幅・族・検出力未承認"),
    "A05-03": ("発生・投手結果", "G2/G3/G4", "OO対ON/NO、公式終端単独アウトと隣接PA。旧代理と履歴影響B、正式独立U"),
    "A06-04": ("発生・投手結果・波及", "G2/G3/G4", "公式全イベント、次守備同投手。厳格対照と続投選択。旧代理B、正式独立U"),
    "G-H12": ("発生条件・結果変化", "G3/G4", "希少・3–2代理、今回の正式確認対象外"),
    "R-SUPPORT": ("発生・投手行動と結果", "G2/G3/G4", "続投条件と援護点の時点。起用選択・交絡"),
    "R-CONCEDE": ("発生・投手行動と結果", "G2/G3/G4", "失点時点と責任投手、同一投手帰属。時計で支持不足"),
    "R-SWAP": ("発生条件・投手行動と結果", "G2/G3/G4", "交代可能集合、結果後情報、続投と独立効果の識別"),
    "R-CONDITIONS": ("発生条件", "G2/G3", "逆算探索を保存。別期の順方向確認の対象選定待ち"),
    "R-SPILLOVER": ("波及", "G2/G3/G4", "本人・味方・相手およびT02/T03/T08は別ルート"),
}


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def emit(out, name, data):
    fields = list(dict.fromkeys(key for item in data for key in item))
    with (out / f"K_N5_Gate{name}.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(data)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select(data, **criteria):
    (match,) = [item for item in data if all(item[key] == value for key, value in criteria.items())]
    return match


def wilson(k, n):
    """Two-sided 95% interval, using the saved Gemini convention z=1.96."""
    z = 1.96
    p = k / n
    mid = p + z*z/(2*n)
    area = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    denom = 1 + z*z/n
    return max(0.0, (mid-area)/denom), min(1.0, (mid+area)/denom)


def adjusted_bh(values):
    qs = [1.0]*len(values)
    limit = 1.0
    for rank, (index, value) in reversed(list(enumerate(sorted(enumerate(values), key=lambda x:x[1]), 1))):
        limit = min(limit, value * len(values) / rank)
        qs[index] = limit
    return qs


def validate_pre(repo):
    source = repo / PRE
    manifest = rows(source / "K_N5_Pre_Artifact_Manifest.csv")
    for item in manifest:
        path = Path(item["path"])
        allowed = (
            path.parent == Path(PRE) and path.name.startswith("K_N5_Pre") and path.suffix == ".csv"
            or path.parent == Path("docs") and path.name.startswith("K_N5_Pre") and path.suffix == ".md"
            or path in (Path("tests/test_phase_kn5_pre.py"), Path("scripts/phase_kn5_pre.py"))
        )
        if not allowed or digest(repo / path) != item["sha256"] or (repo/path).stat().st_size != int(item["bytes"]):
            raise ValueError(f"Unexpected or altered Pre artifact: {path}")
    if len(manifest) != 42:
        raise ValueError("Unexpected Pre manifest version")
    return source


def work_issues(pre, new, downloads):
    output = []
    bh = new["q23_bh_fdr_recomputed"]
    for result, q in zip(bh, adjusted_bh([v["p_exact_computed"] for v in bh])):
        if not math.isclose(result["q_bh_recomputed"], q, abs_tol=1e-12):
            raise ValueError("Gemini BH arithmetic differs")
    for item in rows(pre / "K_N5_Pre1_Issue_Status.csv"):
        key = item["id"]
        phase, ref, action = GAPS.get(
            key, (f'既存対応を維持／{item["status"]}', "", item["modification_and_impact"])
        )
        output.append(dict(item, gate_status=phase, gemini_issue_id=ref, gate_evidence=action,
                           latest_third_party_original="未照合",
                           decision_scope="共通または適用仕様だけ。副次の問題は適格な主仕様から分離"))
    if any((downloads / name).is_file() for name in MISSING):
        raise ValueError("New independent reaudit found. Review its content before regenerating the table.")
    return output


def usage_tables(repo, pre, candidates):
    annual = rows(repo / QA / "annual_summary.csv")
    cross = rows(repo / DESIGN / "official_crosscheck.csv")
    history = rows(pre / "K_N5_Pre3_Data_Usage_History.csv")
    design = rows(repo / DESIGN / "retention_and_weights.csv")
    if len(history) != 156 or {item["independent_status"] for item in history} != {"U"}:
        raise ValueError("Prior history requires manual review")
    recent = []
    for old in history:
        year = old["year"]
        official = select(cross, year=year)
        summary = select(annual, year=year)
        proxy = [item for item in design if item["year"] == year and item["endpoint"] == "h1"]
        recent.append(dict(old, official_aggregate_difference=official["official_aggregate_delta"],
            official_scope="MLB勝敗総数／同梱試合得点とPA数。公式全ID・イベントは未照合",
            role_or_pitcher_discrepancy=summary["box_pitcher_identity_mismatch"],
            recorded_use_1="取得記録あり", recorded_use_2="年度別品質・総数照合あり",
            recorded_use_3="A05/A06代理の群・支持・ESS・観測機会。39件の設計可否に反映",
            recorded_use_4="K-N1の構築・状態診断は確認。他の人・環境の展開閲覧はU",
            recorded_use_5="K-N1設計出力に未来Yや効果列なし。全履歴はU",
            recorded_use_6="代理の層・支持・必要量による設計変更あり。結果・モデル選択はU",
            recorded_use_7="K-N1の正式実測検定なし。全ワークスペースの検定履歴はU",
            support_proxy_h1=";".join(f'{x["hypothesis"]}/{x["arm"]} {x["supported"]} ESS {float(x["ess"]):.1f}' for x in proxy),
            human_declaration="未回答", sharing="Gemini既存引継ぎに当該区画の利用承認なし。全共有記録は未確認"))
    by_candidate = []
    for year in sorted({item["year"] for item in history}):
        for candidate in candidates:
            key = candidate["candidate_id"]
            by_candidate.append(dict(year=year, candidate_id=key, final_data_eligibility="U",
                past_design_usage="B 限定設計の既使用を確認" if key in {"A05-03", "A06-04"} else "U 候補単位の全履歴なし",
                outcome_or_selection="全環境の履歴不明。K-N1の代理設計出力に将来Yなし",
                official_match="総試合数のみ独立照合。初球、公式全イベント、PA・交代は盲検審査",
                compatibility=PURPOSE[key][2], approval="開封不可"))
    return recent, by_candidate


def calibration(repo, gemini):
    source = rows(repo / CORRECTION / "synthetic_calibration_corrected.csv")
    selected = []
    scopes = {
        "true_null": ("1600","0.0","0"), "crossed_dependencies": ("1600","0.0","0"),
        "continuous_supported": ("6400","0.03","0"), "rare_event": ("1600","0.0","2"),
        "continued_selection": ("1600","0.0","0"),
    }
    for mode, (n, effect, step) in scopes.items():
        for method in ("additive", "game", "multiway"):
            row = select(source, scenario=mode, sample_n=n, input_effect=effect, step=step, method=method, endpoint="0")
            count = int(row["reps"])
            single_lo, single_hi = wilson(round(float(row["single_all"])*count), count)
            family_lo, family_hi = wilson(round(float(row["family_fwer"])*count), count)
            family_meaning = ("交絡下の真の因果差0。棄却率を通常FWERと解釈しない" if mode == "continued_selection"
                              else "有効な推定0。失敗込みの記録、合格とはしない" if mode == "rare_event"
                              else "既存Holm族。連続対立のfamily_fwerは真に帰無の位置に対する集計")
            selected.append(dict(row, source="Codex既存較正",
                single_wilson_low=single_lo, single_wilson_high=single_hi,
                family_wilson_low=family_lo, family_wilson_high=family_hi, interpretation=family_meaning))
    g = json.loads((gemini/"output/g_review_integration_metrics_v1.json").read_text())
    s01 = g["cr1_calibration_2000rep"]
    k, n = round(s01["fpr_cr1_alpha05"]*s01["n_rep"]), s01["n_rep"]
    if not math.isclose(wilson(k,n)[1], s01["fpr_wilson95_ci"][1], abs_tol=1e-8):
        raise ValueError("Unexpected original S01 Wilson interval")
    selected.append(dict(source="Gemini既存較正", scenario="S01", method="CR1＋t(G−1)",
        sample_n=s01["n_eval_games"], reps=n, single_all=s01["fpr_cr1_alpha05"],
        single_wilson_low=wilson(k,n)[0], single_wilson_high=wilson(k,n)[1],
        coverage_all=s01["ci95_coverage_cr1"], interpretation="単独・評価300試合。FDR/FWER・選手横断依存の評価欄は対象外"))
    return selected, g


def games_sensitivity(ref_games, se_pp, delta_pp, yield_ratio=1., dependence_ratio=1.,
                      exposure_information=1., family=1):
    if min(ref_games, se_pp, delta_pp, yield_ratio, dependence_ratio, exposure_information, family) <= 0:
        raise ValueError("All design factors must be positive")
    normal = NormalDist()
    critical = normal.inv_cdf(1 - .05/(2*family)) + normal.inv_cdf(.8)
    return math.ceil(ref_games * (critical*se_pp/delta_pp)**2
                     * dependence_ratio/(yield_ratio*exposure_information))


def power_tables(repo, g_new, scaling):
    data = rows(repo / CORRECTION / "corrected_comparisons.csv")
    specs = {
        "IC02a": ("no_inherited_core_five-first_swing","pp / +0.10 U","旧厳格5PAの支持・SEで参考計算"),
        "IC02b": ("known_all_actual-first_swing","pp / +0.10 U","旧全守備半回の支持・SEで参考計算"),
        "IC04-reach": ("known_all_actual-reach","pp / +0.10 U","半回Uの出塁代理。IC04の5PAとの正式対応は未算定"),
    }
    reference = []
    old_games = {"IC02a":"556 at 3pp", "IC02b":"286 at 3pp", "G-H08":"485 at 1.5pp", "G-H06":"2135 at 2pp"}
    for key, (spec, unit, caveat) in specs.items():
        r = select(data, spec=spec, inference="additive")
        reference.append(dict(candidate=key, unit=unit, spec=spec, previous=old_games.get(key,""),
            games=int(float(r["games"])), n=int(r["n"]), se_pp=float(r["se"]), n_before_support=r["observed"],
            exposure_sd=r["raw_sd"], residual_exposure_sd=r["residual_sd"],
            information_eq_n=r["information_equivalent_n"], peak_game_information=r["max_game_info"],
            peak_player_information=r["max_player_info"], caveat=caveat, exposure_type="continuous"))
    for key in ("G-H06", "G-H08"):
        item = g_new["q22_cr1_on_2026train"][f"{key}_a_fps_strict"]
        factor = scaling["h_prev3_re24_sd"] if key == "G-H08" else 1
        reference.append(dict(candidate=key, unit="pp / 1開発SD" if key == "G-H08" else "群間pp",
            spec="Gemini既存2026_train CR1", previous=old_games[key],
            games=item["n_games"], n=item["n_obs"], se_pp=item["se_cr1"]*100*factor,
            exposure_sd=factor if key == "G-H08" else "",
            caveat="同一推定マスクのSD未確定・試合のみCR1" if key == "G-H08" else "現行CR1群率未保存。群比感度に旧代理率を使用",
            exposure_type="continuous" if key == "G-H08" else "binary"))
    result = []
    for ref in reference:
        for delta in (1, 2, 3, 5):
            binary = ref["exposure_type"] == "binary"
            # Ratios are hypothetical changes relative to a fitted development reference.
            # Yield absorbs missingness, measurement, support and opportunity losses once.
            exposure_ratio = (.15*.85)/((4544/16712)*(1-4544/16712)) if binary else .8**2
            for name, yield_, dependence, information, family in (
                ("開発相当の参考", 1., 1., 1., 1),
                ("観測75%・残余分散1.25倍", .75, 1.25, 1., 1),
                ("観測50%・残余分散1.5倍・曝露情報悪化", .50, 1.50, exposure_ratio, 1),
                ("同じ悪化と3件族の保守的計画", .50, 1.50, exposure_ratio, 3),
            ):
                item = dict(ref, delta_pp=delta, scenario=name, yield_ratio=yield_, variance_ratio=dependence,
                            exposure_information_ratio=information, family=family, power_target=.8,
                            estimated_games=games_sensitivity(ref["games"],ref["se_pp"],delta,yield_,dependence,information,family),
                            state="正規近似・未承認。年度別正式収率とクラスタ情報未観測")
                result.append(item)
    for key, basis in {
        "IC01":"厳格対照0・支持/ESSを計算できない", "IC04-score":"次攻撃半回の正式収率と区間方式なし",
        "IC07":"元F群数と区間は保存済み。独立年の選手依存と支持・分母が未確認",
        "IC05":"共通起点と同一時計のh5精度が未確定", "A05-03":"正式終端の符号・対照未確定",
        "A06-04":"公式完全対照と続投選択の比率未確定",
    }.items():
        result.extend(dict(candidate=key, delta_pp=delta, state="正式算定不能", caveat=basis)
                      for delta in (1, 2, 3, 5))
    return result


METHODS = [
    dict(method="加重セルFE", target="連続Uの支持内勾配", decision="点推定候補",
         reason="加重中心化と明示ダミーWLSを検算。今回の主要案は観測行等重み、重み付きは感度"),
    dict(method="直接標準化", target="二値曝露の共通支持上の率差", decision="点推定候補",
         reason="比較群未成立時は外挿不可。IC02aの連続勾配には使用しない"),
    dict(method="Additive", target="試合と選手の分散を加算", decision="主要の区間は保留",
         reason="連続UのHolm後64.55%。選択下で真の因果差0でも＋2.79pp"),
    dict(method="試合CR1＋t", target="試合内依存", decision="較正候補。採用未承認",
         reason="S01単独通過。実データの選手横断依存・集中・複数族は未合格"),
    dict(method="交差クラスタ包含除外", target="試合・選手の依存", decision="保留",
         reason="既存の交差帰無FWER Wilson上限10.71%。非正分散を失敗として保存"),
    dict(method="試合再標本化", target="試合内依存", decision="来歴参照・感度候補",
         reason="Gemini旧Bootの比較用。選手横断や支配クラスタの検証なし"),
    dict(method="一件両側／Holm", target="主要の多重性", decision="一件の両側5%案、複数はHolm候補",
         reason="族と事前の有効個別検定を確定。複数族のFWERを直接較正"),
    dict(method="BH-FDR", target="複数探索等", decision="確認は保留",
         reason="最新版でも混合推論の内部値。依存する帰無混合下でのFDR較正が必要"),
]


def build(repo, gemini, downloads, instruction, docs, out, tests):
    pre = validate_pre(repo)
    new = json.loads((gemini/"output/g_q22_q26_audit_v1.json").read_text())
    candidates = rows(pre/"K_N5_Pre7_Confirmation_Candidates.csv")
    if set(PURPOSE) != {row["candidate_id"] for row in candidates} or len(candidates) != 19:
        raise ValueError("Previous candidate ledger version differs")
    original = rows(pre/"K_N5_Pre_Hypothesis_Readiness.csv")
    if len(original) != 161 or Counter(x["readiness"] for x in candidates) != {"B":9,"C":8,"D":2}:
        raise ValueError("Original readiness changed")
    for name,n in (("hypothesis_master",142),("analysis_specification_master",555),("analysis_result_master",637),("hypothesis_result_links",639)):
        if len(rows(repo/CORRECTION/f"{name}.csv")) != n:
            raise ValueError(f"Unexpected source ledger {name}")
    issue = work_issues(pre,new,downloads)
    data, eligibility = usage_tables(repo,pre,candidates)
    cal, scale = calibration(repo,gemini)
    power = power_tables(repo,new,scale)
    measure, compare, assess = [], [], []
    for row in candidates:
        key = row["candidate_id"]
        kind, gates, notes = PURPOSE[key]
        current = dict(row, research_goal=kind, pending_gates=gates, decision_basis=notes, data_eligibility="2022–25すべてU",
                       final_readiness=row["readiness"], permission="不可",
                       comparison_support="独立区画では未監査。既存開発の支持を転用しない", ess="正式対象は未算定",
                       inference="形式的な較正合格なし", error_rate="候補固有の独立確認では未評価",
                       power80="開発参考値のみ／未算定", multiplicity="主要一件案。複数の際は族を先に固定",
                       sample_size="Gate4を参照。正式値は未確定",
                       confounding="当日調子・起用・競技条件の未観測交絡", persistence="同じ時計・固定起点の別検証",
                       third_party="新版原本未入手。候補別の条件を要審査")
        assess.append(current)
        measure.append(dict(candidate_id=key, endpoint=row["endpoint"], source=row["source"],
                            status="保留／対象外" if row["readiness"] in {"C","D"} else "測定定義案・適格性未確認",
                            exclusions=row["exclude"], resolution_needed=notes))
        compare.append(dict(candidate_id=key, actor=row["actor"], exposure=row["exposure"], comparator=row["comparison"],
                            endpoint=row["endpoint"], clock=row["clock"], estimation_unit=row["unit"],
                            interpretation="条件付き関連。起点後の調整と機会選択は感度"))
    master = [dict(row, gate_opening="不可", gate_update="Gate5候補と元仮説を別IDで追跡") for row in original]
    provenance = []
    for folder, names, group in (
        (repo, CODEX_SOURCES, "Codexのコード・既存集計"),
        (gemini, GEMINI_SOURCES, "Geminiの開発集計・コード・引継ぎ（読み取り専用）"),
        (downloads, THIRD_PARTY, "第三者原本"),
        (pre, ["K_N5_Pre_Artifact_Manifest.csv"], "Preの42ファイルを照合済み"),
        (instruction.parent, [instruction.name], "作業依頼"),
    ):
        for name in names:
            path=folder/name
            provenance.append(dict(path=str(path), role="input", generated_by=group, sha256=digest(path), bytes=path.stat().st_size))
    tables = {
        "1_Issue_Status":issue, "2_Data_Usage_History":data, "2_Hypothesis_Data_Eligibility":eligibility,
        "3_Measurement_Eligibility":measure, "3_Comparison_Definitions":compare,
        "3_Confirmation_Priority":[{k:r[k] for k in ("candidate_id","role","final_readiness","research_goal",
                                                   "pending_gates","decision_basis","permission")} for r in assess],
        "4_Calibration_Results":cal, "4_Power_and_Sample_Size":power, "4_Method_Selection":METHODS,
        "5_Hypothesis_Final_Readiness":assess, "_Hypothesis_Master_Status":master,
        "_Remaining_Issues":[r for r in issue if r["status"]!="resolved" and r["gate_status"]!="表記訂正を確認"],
    }
    for name, table in tables.items():
        emit(out,name,table)
    timestamp = datetime.now(timezone.utc).isoformat()
    artifacts = []
    for path in [*sorted(docs.glob("K_N5_Gate*.md")),*sorted(out.glob("K_N5_Gate*.csv")),Path(__file__),tests]:
        parent = RUN if path.parent == out else path.parent.name
        artifacts.append(dict(path=f"{parent}/{path.name}", role="output", sha256=digest(path), bytes=path.stat().st_size,
                              generated_by="phase_kn5_gate.py" if path.suffix==".csv" else "K-N5-Gateの研究審査"))
    emit(out, "_Artifact_Manifest", [dict(row, recorded_utc=timestamp, conditions=CONDITIONS) for row in artifacts+provenance])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo","gemini","downloads","instruction","docs","out","tests"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    a = parser.parse_args()
    if any(a.out.iterdir()):
        parser.error("Provide an existing empty output directory")
    build(a.repo,a.gemini,a.downloads,a.instruction,a.docs,a.out,a.tests)


if __name__ == "__main__":
    main()
