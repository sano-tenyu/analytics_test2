"""Build K-N5-Pre tables from a fixed list of existing aggregates."""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

CORRECTION = "output/phase_k_n4_correction_run01"
QA = "output/phase_k_n1_retrosheet_run01/qa"
GEMINI_FILES = (
    "output/G_Correction_Final_Report_v1.md", "output/G_Review_Integration_Report_v1.md",
    "output/G_Validation_Preregistration_v2.md", "output/G_Handoff_Submission_20261231_v4.md",
    "output/G_Checklist_v5.md", "output/g_correction_final_metrics_v1.json",
    "output/g_review_integration_metrics_v1.json", "output/g_correction_metrics_v1.json",
    "scripts/run_g_correction_final.py", "scripts/run_g_review_integration.py",
    "handoff/PROJECT_STATE.md", "handoff/DECISION_LOG.md", "handoff/NEXT_TASK_PROMPT.md",
    "output/figures/fig1_latent_pca_and_direction.png", "output/figures/fig2_game_trajectory.png",
    "output/figures/fig3_effect_sizes_forest.png",
)
AUDIT_FILES = (
    "K-N5_pre_independent_audit.md", "K-N5_pre_Codex_correction_instructions.md",
    "K-N5_audit_missing_materials.md", "K-N5_audit_source_inventory.md",
    *(f"K-N5_audit_CSV_addendum_{i:02d}.md" for i in range(1, 4)),
)
MISSING_REAUDITS = (
    "K-N4_Correction_reaudit_interim.md", "K-N4_Correction_reaudit_ZIP_addendum.md",
    "K-N4_final_independent_audit_summary.md",
)
SAFE_CORRECTION = (
    "audit_issue_resolution", "before_after_comparisons", "unified_confirmation_candidates",
    "unresolved", "annual_data_usage_registry", "hypothesis_master", "analysis_specification_master",
    "analysis_result_master", "hypothesis_result_links", "synthetic_calibration_corrected",
    "sample_size_corrected", "weighted_estimator_validation", "first_pitch_quality",
    "event_measurement_quality", "kn3_direction_replay", "corrected_comparisons",
    "legacy_f_recheck", "persistence_by_clock", "simulation_method_selection",
    "continuous_cell_support", "continuous_exposure_diagnostics",
)
ZIP_ALLOWLIST = (
    "phase_k_n2_exploration_run01/baseline_metrics.csv",
    "phase_k_n3_game_clocks_run01/all_comparisons.csv",
    "phase_k_n3_game_clocks_run01/event_pitch_quality.csv",
    "phase_k_n4_event_origin_run01/all_comparisons.csv",
    "phase_k_n4_event_origin_run01/multiplicity.csv",
    "phase_k_n4_event_origin_run01/support_ess.csv",
)
Q_CLASS = {
    "Q01": 1, "Q02": 1, "Q03": 2, "Q04": 1, "Q05": 1, "Q06": 2, "Q07": 2,
    "Q08": 1, "Q09": 1, "Q10": 3, "Q11": 3, "Q12": 2, "Q13": 1, "Q14": 1,
    "Q15": 3, "Q16": 2, "Q17": 2, "Q18": 3, "Q19": 2, "Q20": 2, "Q21": 2,
}
Q_ADD = (
    ("Q22", 1, "Gemini実測区間とqの来歴", "400試合再標本化。補正入力7件のうち5件が固定値。CR1採用後の全族の再推定を確認できない。", "scripts/run_g_correction_final.py; g_correction_final_metrics_v1.json"),
    ("Q23", 2, "Transformer差の符号", "TRF−M06は負。M06−TRFの改善量が正。統合文書の引き算表記を統一。", "g_correction_metrics_v1.json; G_Review_Integration_Report_v1.md"),
    ("Q24", 2, "標準化母集団・日付境界", "SDはH08実推定マスクと同一とは限らない。試合順qcutの同日分割を点検。", "scripts/run_g_review_integration.py; scripts/run_g_correction_final.py"),
    ("Q25", 2, "事前登録の陰性判定", "非有意や小さい点推定だけでは等価とならない。等価幅・区間・検定族を固定。", "G_Validation_Preregistration_v2.md"),
    ("Q26", 1, "第三者再監査原本", "最新3文書の版と指摘単位の対応を確認し、台帳を追補。", "K_N5_Pre1_Evidence_Inventory.csv"),
)
CONDITIONS = "既存公開済み集計・文書・管理メタデータ／個票0・新規検定0・新規学習0"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)


def bh_adjust(p_values: list[float]) -> list[float]:
    ranked = sorted(enumerate(p_values), key=lambda item: item[1])
    adjusted = [1.0] * len(ranked)
    ceiling = 1.0
    for rank, (index, p) in reversed(list(enumerate(ranked, start=1))):
        ceiling = min(ceiling, len(ranked) * p / rank)
        adjusted[index] = ceiling
    return adjusted


def wilson_upper(rejections: int, repetitions: int) -> float:
    z = 1.96
    p = rejections / repetitions
    return (p + z*z/(2*repetitions) + z*(p*(1-p)/repetitions + z*z/(4*repetitions**2))**.5) / (1 + z*z/repetitions)


def select(rows: list[dict], **criteria: str) -> dict:
    matches = [row for row in rows if all(row.get(k) == v for k, v in criteria.items())]
    if len(matches) != 1:
        raise ValueError(f"Expected one result for {criteria}, found {len(matches)}")
    return matches[0]


def inventory(repo: Path, gemini: Path, downloads: Path, aggregates: dict) -> list[dict]:
    correction = repo / CORRECTION
    registered = {row["path"]: row["sha256"] for row in read_csv(correction / "artifact_manifest.csv")}
    rows = []

    def record(path: Path, group: str, label: str) -> None:
        observed = digest(path)
        expected = registered.get(f"{CORRECTION}/{label}", "") if group == "Codex集計" else ""
        if expected and observed != expected:
            raise ValueError(f"Aggregate source hash mismatch: {label}")
        rows.append(dict(group=group, source=str(path), sha256=observed,
                         registered_sha256=expected, bytes=path.stat().st_size,
                         status="一致" if expected else "実ファイル確認"))

    for name in aggregates:
        filename = f"{name}.csv"
        record(correction / filename, "Codex集計", filename)
    for name in ("annual_summary", "partition_inventory"):
        record(repo / QA / f"{name}.csv", "年度別QA集計／管理メタデータ", name)
    for name in AUDIT_FILES:
        source = downloads / name
        if source.is_file():
            record(source, "第三者監査原本", name)
        else:
            rows.append(dict(group="第三者監査原本", source=name, status="ローカル未取得"))
    for name in MISSING_REAUDITS:
        source = downloads / name
        if source.is_file():
            record(source, "追加再監査原本（内容は別途照合）", name)
        else:
            rows.append(dict(group="追加再監査原本", source=name, status="ローカル未取得・依頼文要約のみ"))
    for name in GEMINI_FILES:
        record(gemini / name, "Gemini既存公開成果", name)
    with ZipFile(correction / "review_aggregate_bundle.zip") as archive:
        members = set(archive.namelist())
        for name in ZIP_ALLOWLIST:
            if name not in members:
                continue
            archived = archive.read(name)
            local = correction.parent / name
            archived_hash = hashlib.sha256(archived).hexdigest()
            same = local.is_file() and archived_hash == digest(local)
            if not same:
                raise ValueError(f"ZIP aggregate differs: {name}")
            rows.append(dict(group="ZIP集計照合", source=name, sha256=archived_hash,
                             bytes=len(archived), status="ローカル集計と一致"))
        rows.append(dict(group="ZIP目録", source=str(correction / "review_aggregate_bundle.zip"),
                         status=f"{len(members)}メンバーのファイル名確認。内容照合は固定許可分のみ"))
    return rows


def evidence(aggregates: dict, gemini: Path) -> tuple[list[dict], dict, dict]:
    outputs = []
    def add(identifier, source, exposure, endpoint, clock, n, effect, low, high, q, unit, inference):
        outputs.append(dict(id=identifier, source=source, exposure=exposure, endpoint=endpoint,
                            clock=clock, n=n, effect=effect, ci_low=low, ci_high=high, q=q,
                            unit=unit, inference=inference, independence="2026学習区画で共有あり"))
    row = select(aggregates["kn3_direction_replay"], spec="defense_to_offense-first_swing")
    add("KN3", "kn3_direction_replay.csv", "守備の直前5完了PAのU", "初球Swing", "T08 h1",
        row["n"], row["effect_pp"], row["ci_low_pp"], row["ci_high_pp"], row["existing_q"],
        "pp / +0.10 U", "原版・22比較の探索")
    row = select(aggregates["analysis_result_master"], result_id="KN4:all_comparisons:94")
    add("KN4", row["result_id"], "直前守備半回の部分履歴を許容するU", "初球Swing", "T08 h1",
        row["n"], row["effect"], row["ci_low"], row["ci_high"], row["q"],
        "pp / +0.10 U", "旧原版・探索")
    examples = (
        ("KN4C-ALL", "known_all_actual-first_swing", "全PA有効の守備半回平均U", "初球Swing"),
        ("KN4C-NOCORE", "no_inherited_core_strict_U-first_swing", "旧core非依存・全PA有効の守備半回平均U", "初球Swing"),
        ("KN4C-REACH", "known_all_actual-reach", "全PA有効の守備半回平均U", "出塁"),
        ("KN4C-REACH-NOCORE", "no_inherited_core_strict_U-reach", "旧core非依存・全PA有効の守備半回平均U", "出塁"),
        ("KN4C-COMMON5", "same_rows_five_U-first_swing", "共通支持上の直前5完了PAのU", "初球Swing"),
        ("KN4C-COMMONHALF", "same_rows_old_U-first_swing", "共通支持上の半回U", "初球Swing"),
        ("KN4C-ESCAPE", "escape-A-h1-first_swing", "観測RISP無失点 vs 旧三者凡退代理", "初球Swing"),
    )
    for identifier, spec, exposure, endpoint in examples:
        source = aggregates["corrected_comparisons"]
        choices = [item for item in source if item["spec"] == spec and item["q"]]
        row = next(item for item in choices if item["variant"] == "legacy_replay") if identifier == "KN4C-ESCAPE" else choices[0]
        add(identifier, f"corrected_comparisons.csv:{spec}", exposure, endpoint, "T08 h1",
            row["n"], row["effect"], row["ci_low"], row["ci_high"], row["q"],
            "pp" if identifier == "KN4C-ESCAPE" else "pp / +0.10 U",
            "旧直接標準化代理" if identifier == "KN4C-ESCAPE" else "補正後は明確な関連未確認")
    row = select(aggregates["legacy_f_recheck"], F_id="F21")
    add("F21", "legacy_f_recheck.csv:F21", "元Fの連続奪三振／対照", "次PA三振", "同一投手の原F機会",
        f'{row["n_A"]}/{row["n_B"]}', *(float(row[k])*100 for k in ("effect","ci_low","ci_high")),
        row["q_value"], "pp", "元F探索・Jの球速比較と別")
    g = json.loads((gemini / GEMINI_FILES[5]).read_text())
    scale = json.loads((gemini / GEMINI_FILES[6]).read_text())
    old = json.loads((gemini / GEMINI_FILES[7]).read_text())
    six = g["gh06_gh08_corrected"]["G-H06_fwd_strict_fps"]
    eight = g["gh06_gh08_corrected"]["G-H08_fwd_strict_fps"]
    assert bh_adjust([six["p_boot"], eight["p_boot"], 1, 1, .27, .31, .92])[:2] == [
        six["q_bh_7tests"], eight["q_bh_7tests"]]
    add("G-H06", GEMINI_FILES[5], "PAスナップショット上のRISP有無・無失点", "厳格FPS Swing",
        "次攻撃先頭をコード上で連結", six["n_obs"], six["adj_diff"]*100,
        *(v*100 for v in six["boot_ci95"]), six["q_bh_7tests"], "pp", "開発・旧400反復試合bootstrap")
    for unit, factor in (("pp / +1 RE24 run", 1), ("pp / +1 SD", scale["h_prev3_re24_sd"]),
                         ("pp / +1 IQR", scale["h_prev3_re24_iqr"])):
        add("G-H08", GEMINI_FILES[5], "同一攻撃半回内・直前1〜3完了PAのRE24平均",
            "厳格FPS Swing", "T01", eight["n_obs"], eight["fwd_dml_theta"]*100*factor,
            *(v*100*factor for v in eight["boot_ci95"]), eight["q_bh_7tests"], unit,
            "開発・旧400反復試合bootstrap／換算は固定スケール")
    reach = old["forward_dml_block_perm"]["targets"]["y_reach"]
    add("G-H01", GEMINI_FILES[7], "直前RE24平均", "出塁", "T01",
        reach["n"], reach["fwd_dml_theta"]*100*scale["h_prev3_re24_sd"], "", "", 1,
        "pp / +1 SD（後の尺度を算術適用）", "旧前方DML・block permutation、等価性未確認")
    dl = old["forward_dl_and_cka"]
    effect = dl["summary"]["ll_m05_trf"]["mean"] - dl["summary"]["ll_m06_nonpad_shuf"]["mean"]
    add("G-TRF-M06", GEMINI_FILES[7], "GRUとは別のTransformer順序と非paddingシャッフル", "出塁のLog Loss",
        "前方開発ブロック", dl["n_test_obs"], effect, "", "", "", "Log Loss差 TRF−M06", "5シード記述・独立評価なし")
    add("G-CKA", GEMINI_FILES[7], "潜在表現のシード間類似性", "CKA平均", "前方開発ブロック",
        dl["n_test_obs"], dl["cka_pairwise_mean"], "", "", "", "CKA無単位", "5シード、最小0.858131")
    return outputs, g, scale

# One row per distinct estimand; only the researcher can approve a family.
CANDIDATES = """
IC02a|主要候補1枠|B|KN3-DEF-OFF|守備の直前5完了PAのUと最初の攻撃行動|前守備チーム→次の攻撃先頭打者|同チーム同試合の直前5完了守備PAすべての符号付きU平均|共通支持内の+0.10 U|初球Swing|T08 h1|pp / +0.10 U|+|過去5PA不足・U不明・次攻撃未観測|開発収率・分散から再較正
IC02b|主要代替（排他的）|B|KN4-Correction|完全な直前守備半回のUと最初の攻撃行動|前守備チーム→次の攻撃先頭打者|直前守備半回にある全完了PAのU平均|共通支持内の+0.10 U|初球Swing|T08 h1|pp / +0.10 U|+|不完全半回・全PAのどれかのU不明|IC02aと別の収率・曝露分散
IC01|主要検討・留保|C|KN4-ESCAPE|ピンチ脱出と次の攻撃|前守備チーム→次の攻撃先頭打者|公式イベントでRISP到達を確認し無失点・完了した半回|同じ観測品質でRISPなし・無失点の完了半回|初球Swing|T08 h1|pp|−|全イベント・3アウト・次攻撃が不明|厳格対照0、必要量推定不可
G-H06|主要検討・別仕様|C|Gemini G-Correction|PAスナップショット上の脱出と次攻撃|前守備チーム→次の攻撃先頭打者|PA開始時走者ビットでRISPありかつ無失点|観測RISPなし・無失点代理、公式完全対照と別|Gemini厳格初球Swing|T08 h1相当・隣接要検証|pp|−|欠けたPA・次攻撃隣接不明・全PAバント等|2,135試合は2ppの参考
G-H08|主要代替検討・別仕様|B|Gemini G-Correction|攻撃RE24履歴と後続打者行動|同一攻撃チーム→後続打者|同一半回の直前1〜3完了PAのRE24平均|共通支持で凍結開発SDまたは1 runの勾配|Gemini厳格初球Swing|T01 h1|pp / run、参考pp / SD|+|同一半回の過去ゼロ・欠測・公式初球判定不明|485試合は1.5ppの参考
IC03|補助候補|B|ACT-01-first_swing|攻撃履歴と次の打者の初球行動|同一攻撃チーム→後続打者|直前同一攻撃チームの3完了PAのU平均案|共通支持内の+0.10 U|初球Swing|T03 h1|pp / +0.10 U|未指定|過去窓・初球不明|対象別再較正
IC04|補助候補|B|KN3-DEF-OFF・KN4C reach|守備履歴と次攻撃の結果|前守備チーム→次の攻撃側|IC02aと同じ履歴案|共通支持内の+0.10 U|出塁と次の攻撃半回得点フラグは別行・別推定|T08 h1／次攻撃完了|pp / +0.10 U|未指定|打席結果・完了半回不明|結果別再較正
IC05|補助候補・精度保留|C|KN3-T03-TIME|同一時間軸での関連の持続|起点攻撃チーム→同一攻撃の後続打者|起点固定の履歴U|同一支持のh1・3・5、後続欠測は欠測|初球Swing、出塁は副次別族|T03 h1／3／5|pp / +0.10 U、h間差|未指定|終戦・時計終了・打席番号欠落|h5共通起点の収率・power
IC06|補助候補|B|KN4-ESCAPE・legacy actual|実際の失点と次の攻撃行動|前守備チーム→次の攻撃先頭打者|確定直前守備半回の実失点|事前登録した1失点差。Uは別推定|初球Swing|T08 h1|pp / run|未指定|得点連鎖・次攻撃不明|失点分布と残差分散
IC07|補助候補|B|F21|連続奪三振後に奪三振率が変わるか|同一投手|同一投手の連続Kが2以上|連続Kが0、K1は比較外|起点PAの三振|PA開始直前 h1、元Fの同一投手|pp|+|投手本人・完了PA・対照不明|原F群3,977／38,982を収率と誤認せず再較正
G-H01|補助候補・陰性検討|B|Gemini G-H01|履歴と結果に実用上の差があるか|同一攻撃チーム→後続打者|同一半回の過去RE24平均、窓固定|共通支持内の固定SD差|出塁。RE24はrunの別推定|T01 h1|pp / SD、RE24はrun / SD|等価性は事前幅内|分散・先行PA・規定結果不明|456試合は旧1.5ppの参考
A05-03|正式A05・保留|C|A05|正式終端条件の連鎖と同じ投手の次結果|同じ守備半回の継続投手|同一半回・登板の隣接2完了PAのOO。Oは公式終端アウト+1の所定イベント|ONとNOの自然混合。Nは終端アウト増分0|同じ投手が純粋に担当する隣接PAの被出塁|T06かつ同一半回|結果別pp|原仮説方向を固定|終端・単独アウト・投手帰属不明|正式測定後
A06-04|正式A06・保留|C|A06|脱出後に次の守備も同じ投手が続投したときの関連|同一投手・次守備先頭|3アウト無失点・全公式イベント・RISPありの半回終端投手|完了半回のRISPなし、同じ投手と登板が次守備に続く|half_index+2で本人が最初の実投球から完了した先頭PAの被出塁|T06／次守備半回|結果別pp|原仮説方向を固定|無失点・続投・役割不明|選択・支持・機会数が確定後
G-H12|今回除外|D|Gemini G-H12|3–2後の結果の差|同一機会を要定義|旧3–2プロキシ|観測機会・割付条件の互換が未証明|出塁|定義保留|pp|未指定|希少・比較可能性不足|8,479試合は5ppの参考
R-SUPPORT|保留|C|K-N4 support|援護点後の投手行動と結果|続投した投手を対象とする別設計|味方直前攻撃の得点|同一状態で援護のない機会、選択を記録|Zone率・PA結果を別々に|次守備・T06|pp|未指定|選択・投手帰属不明|正式試算なし
R-CONCEDE|保留|C|K-N4 concede|接戦の失点後の行動と結果|失点時点の投手と後続投手を分離|接戦と失点の時点を公式照合|同じ判断機会の無失点|行動・結果を別々に|T01／T06別|pp|未指定|責任投手と現投手の不一致・希少|時計別に必要
R-SWAP|保留|C|J2・K-N4|交代・続投場面の関連|監督の判断機会と投手|公式PBPの替え時点|起点までの履歴で比較できる続投|交代後の行動・結果、責任投手別|T07起点／次PA|pp|未指定|交代選択、介入後情報、機会欠落|支持・選択解消後
R-CONDITIONS|探索保存|D|K-N2〜N4 条件探索|どの条件で関連が出るか|主体・場面ごとの事前候補|成功失敗またはUを別々に固定|同じ条件内の共通支持対照|行動と結果を別々に|仮説ごと|固有単位|未指定|逆算探索の発見と確認データ分離が未監査|正式試算なし
R-SPILLOVER|補助候補|B|K-N3/4 波及|異なる主体に関連が及ぶか|本人・後続味方・相手を別々に|出来事の経験者別U・原結果|同じ機会・異なる主体は別層|初球行動・結果別|T02／T03／T08別|固有単位|未指定|予定打順・DH・実現起用不明|ルートごとの収率・支持
"""
CANDIDATE_FIELDS = (
    "candidate_id", "role", "readiness", "source", "question", "actor", "exposure", "comparison",
    "endpoint", "clock", "unit", "direction", "exclude", "power",
)


def table_row(columns, line):
    values = line.split("|")
    if len(values) != len(columns):
        raise ValueError(f"Unexpected column count in {line}")
    return dict(zip(columns, values))


def candidate_rows() -> list[dict]:
    candidates = []
    for line in CANDIDATES.strip().splitlines():
        row = table_row(CANDIDATE_FIELDS, line)
        held = row["readiness"] in {"C", "D", "U"}
        binary = row["candidate_id"] in {"IC01", "G-H06", "IC07", "A05-03", "A06-04", "R-SWAP"}
        row.update(
            population="独立性審査Aの承認済み年度・物理分離区画から起点/対象条件を満たす機会のみ",
            support="事前固定セル。二値は両群、連続は曝露の局所支持・残差変動。ESSと試合・選手への集中を点検",
            adjustment="起点で判明した回・表裏・点差・アウト・走者、許可済み事前能力・負荷。実現打者や曝露後状態は別の条件付き関連",
            estimand="事前固定共通支持上の直接標準化率差" if binary else "事前固定共通支持上の調整後勾配・時計内差。二値仕様へ転用しない",
            method="留保" if held else ("直接標準化候補" if binary else "加重セル固定効果候補。DMLは別の感度仕様"),
            sensitivity="状態調整の有無、提供元・年度、欠測/選択、共通起点を別登録。重み定義の事後変更禁止",
            interval="対応する依存を較正後の95%区間。効果幅の事前承認後に等価検討",
            family="主要候補1件" if row["candidate_id"] == "IC02a" else "事前承認まで未割当・主要と副次を分離",
            multiplicity="単独両側5%候補／複数ならHolmの族事前固定、BHはFDR較正を確認後",
            effect_size="確率は1/2/3/5ppの計画感度のみ。連続曝露は単位固定。実用幅未承認",
            support_decision="期待方向の事前指定、補正済み証拠と区間・実用幅を併記",
            rebuttal="逆方向を支持する場合は方向を変更せず記録。等価は補正した区間全体が事前等価幅内",
            inconclusive="支持不足、欠測、低検出力、跨ぎ区間、較正未通過で判定保留",
            independent="年度×仮説の利用履歴の立証と異なる物理区画・管理者の承認",
            release="不可。測定・支持・推論・精度・再監査・研究者承認の全ゲート",
            limitation="選手内・試合内依存、同日調子、起用選択。条件付き関連と因果・追加予測価値を分離",
        )
        candidates.append(row)
    return candidates

DESIGN_TABLES = """
@Pre2_Method_Differences
topic|codex|gemini|consequence
初球|最初の実投球、企図バントを含むSwing、座標要件なし|PAバント企図なし＋初球ゾーン判定あり|同じ分母に翻訳しない
脱出|厳格は全イベント確認。旧推定は三者凡退代理|PA開始時の走者ビットによる無失点対照|個々の走塁イベント、RISP見落とし、次攻撃の隣接を区別
履歴|守備U、直前5PA又は半回全PA|攻撃側同一半回内の過去1〜3PA RE24平均|主体・時計・単位が異なる
推論|加重FE、直接標準化、Additive等の較正|旧400試合bootstrap、将来CR1とt|実測値に新較正を遡及させない
補正|探索BH、修正族Holmを分離|旧7件のBHに5固定値、実測CR1再計算不確認|確認族は独立に決めて再較正
時系列|日付・試合を切る前方期待値|試合順qcutと先頭・後続の規則|同日境界と隣接の検証
識別|守備関与・当日調子・対戦の残余交絡|DML残差化でも当日調子は潜在|心理・因果・独立再現には使わない
@Pre2_Correction_Requirements
id|owner|requirement|release_gate
Q22|Gemini→第三者|同一測定で全族のpを生成、CR1本適用、BHの混合帰無FDRを確認|必須
Q23|Gemini|符号をTRF−M06に統一し、正の改善量には別ラベル|公表前
Q24|双方|分母・曝露SDの参照マスク、同日分割、役割・隣接確認を凍結|対象仕様のみ必須
Q25|双方|等価マージン・区間・補正を提示し、非有意を等価と記載しない|陰性確認前
@Pre3_Data_Access_Policy
partition|games|allowed_now|future_controls
2026学習|1705|既存集計のみ使用|生データを扱う回にも物理分離学習ファイルのみ
2026検証|364|既存集計・許可済みメタデータのみ|新規分析の独立確認に割り当てない
2022〜2025候補|9719|既存品質報告・利用履歴・管理メタデータのみ|A判定の年度・区画を第三者管理。変更は研究者承認後
2026最終評価|360|開封・X/Y・派生値・内容ハッシュ・照合禁止|全仕様事前固定と別承認。K-N5の権限と分離
@Pre4_Variable_Definitions
variable|value|timing|not_observed
physical_first|公式時系列と投球コードで最初の物理投球|打席最初の実投球|実投球なし又は対応不確定
first_swing|実投球1球、空振り・ファウル・打球・バント企図をSwing、見逃し・球として記録された投球等は非Swing|第一実投球後。投球直前の状態のみ調整候補|不明コード・本人不明を欠測
gemini_strict_fps|提供済みバント企図フラグと最初の投球ゾーン条件による旧指標|旧実装はPA全体のバントフラグを参照|公式分母と別。後続投球に依存する除外を要検討
escape|全公式イベント経路上でRISPに到達、守備チーム無失点、完了|半回の終了確定後|中断・イベント不足、3アウト不明
clean_no_risp|全公式経路上RISP非到達、無失点、完了|半回の終了確定後|観測RISPなしだけでは不明
three_up_three_down|別の代理。3打者・アウト結果を原定義に従い確認|半回の終了確定後|clean_no_rispとは独立のラベル
U|同尺度の実現結果−日付前方で予測した事前期待値。守備視点は符号反転|各過去PA完了後に付与。起点以後は更新しない|当該PAラベルを利用した期待値は無効
U5／Uhalf|直前5完了守備PAの平均／直前完了守備半回の全完了PA平均|起点前のみ|部分平均は別仕様
RE24|プレー得点＋期待得点後−期待得点前|完了した過去プレーで利用|得点・状態欠落なら不明
WPA／LI|勝率差／事前局面重要度、Uと別|WPAは過去イベント完了後、LIは起点前|点差・回などの根拠欠落
reach・inning_score|公式PAの出塁フラグと完了攻撃半回の得点有無を別々に判定|打席後／半回後|欠けた終端は結果0にしない
@Pre4_Eligibility_Rules
scope|include|exclude_or_split
初球|公式順、打者投手IDが投球時点と整合、既知コード|自動球・自動ストライク、無投球IBB、位置不問。ピッチアウトは実投球として記録し固定方針で感度分析
途中交代|物理初球は初球時点の打者・投手で帰属|純粋同一投手PAの分析は混在PAを分離
先頭打者|直後攻撃の実際の最初の公式PAを確定|先頭PAが無投球なら後続PAに繰り下げず欠測
公式脱出|全イベント照合、半回開始から終了、同一試合次攻撃|牽制死・走塁死・暴投・無投球でも状態系列に残す
U|期待値の訓練は日付が対象より前、モデル情報を凍結|未来ラベル・同日境界漏洩・球速由来・将来打者の実現ID
支持|二値で両群、連続で事前範囲内に局所曝露変動、クラスタESSを確認|幅・重み上限・下位/上位切りを結果で選ばない
打切り|継続機会・完全性・対象者条件を保持|不在を0にしない。到達率・共通起点・条件付き母集団を報告
@Pre4_Time_Clock_Definitions
clock|index|target|stop
T01|試合×半回×完了PA|同一半回でh番目|半回末・終戦
T02|試合内全完了PA|両攻撃側が混在、起点側の符号を保存|試合末
T03|試合×攻撃チーム×完了PA|同じ攻撃側、守備中は飛ばす|試合末、予定機会消失
T04|試合×守備チーム×完了PA|同じ守備側、被出塁・失点|試合末
T05|試合×打者ID×完了PA|同じ打者の次機会|交代・終戦
T06|試合×連続登板ID×完了PA|同じ継続登板の投手|降板、帰属不明・混在分離
T07|試合×公式交代イベント順|交代前後と続投の判断機会|イベント照合失敗・時点不明
T08|完全半回終了→直後の次半回先頭|攻守交代後、実先頭PA／初球|次攻撃なし、先頭未確定
次登板|投手ID×公式登板順、日程と休養日記録|同一選手の次の登板|登板機会未観測・区画境界
@Pre4_Measurement_Gates
id|gate|available|status
M01|公式初球照合・提供元コード互換|物理初球129,019、既知Swingと主体一致128,967、補助14,347キー、完全通し独立検証0|保留
M02|厳格な無危機対照|RISPなし不明15,414うち旧代理9,647。公式完全対照0|保留
M03|時点整合・前方期待値|修正後完全Uは存在。独立候補データの前方計画まだ|保留
M04|曝露局所支持と重み集中|共通支持の初球6,277。実失点・被出塁同時調整でU残差希薄|保留
M05|公式時計と起点固定|T01/03/06別、h打切り報告あり。将来の独立区画で再QA|保留
M06|球速由来排除|許可列・コード・対象定義の来歴監査。供給元公式球種のみ別感度|承認前に対象仕様で再確認
@Pre5_Method_Eligibility
method|target|decision|reason
加重固定効果|同じ支持内での調整後関連|点推定候補|加重中心化＝明示ダミーWLS検算済。依存・支持・ランクは別監査
直接標準化|同じ支持上の率差|点推定候補|共通対照と目標分布を指定。選択と交絡は残る
試合クラスタ|試合内の繰返し|限定候補|同じ選手の試合横断依存には別対応
選手クラスタ|同一選手の試合横断依存|限定候補|一人のクラスタだけで試合・複数役割を吸収できない
多方向包含除外|試合×選手×役割依存|保留|既存較正の帰無棄却過大。非正分散・推定失敗も分母
Additive|試合＋選手の加算型保守分散|単独採用保留|誤検出抑制と低検出力。曝露・族を特定して監査
試合ブロックbootstrap|試合内相関と対応差|保留・旧実測来歴|同一選手の試合横断、少数クラスタと選択は検証前
CR1＋t(G−1)|一方向試合クラスタ|S01条件で暫定通過。実データ未承認|混合集団・希少・連続曝露・同一選手依存を未較正
前方日付分割|期待値・nuisance／予測|漏洩防止の設計候補|同日同試合を分割せず、凍結検証も使用時刻を監査
DML|条件付き関連の交差適合|感度候補|識別、重み、時系列、交換可能性は別。未観測調子を解消しない
Holm|主要複数比較のFWER|優先案・未承認|有効な個別検定が前提、族の検出力を確認
BH-FDR|探索族と限定された確認候補|確認では保留|混合帰無のFDRと依存・固定値なしの全族計算が必要
@Pre5_Inference_Gates
gate|metric|required|decision_now
I01|主要帰無較正反復|2000以上、選考と最終較正シード分離|現行候補に適用できる範囲のみ確認
I02|全反復の推定成功率|90%以上、失敗も分母|希少時計で不合格
I03|単独および族の誤棄却|該当するK-N0ゲートのWilson95%上限7%以下。BH採用時はFDRを独立評価|方法・依存ごとに異なる
I04|95%区間被覆|報告時は全反復と推定成功時を併記、K-N0基準を適用|CR1のS01のみ95.65%
I05|検出力|承認MES・族・分母を用いて80%以上|有力仕様も保証なし
I06|誤持続と実持続|直後真あり・後続真ゼロの後続棄却を報告、正の持続・h差と区別|同時計・選択を要較正
I07|推定対象の識別|支持・重み、未観測交絡、継続選択を明記|因果推論は保留
@Pre6_Effect_Size_Definitions
scope|unit|sensitivity|researcher_lock
二値曝露・二値結果|調整確率差pp|1、2、3、5pp|臨床的でなく野球での実用幅を決定
Uと二値結果|+0.10 U当たりpp|1、2、3、5ppを固定ステップで比較|Uの参照モデル・符号・支持を固定
RE24と二値結果|RE24 1 run及び開発固定1 SD当たりpp|1、2、3、5ppは指定した同じ尺度だけ|SD、年度母集団、マスクを凍結
RE24結果・得点数|runs又はruns/PA|単位を保った差と区間|ppの基準を転用しない
予測損失|Log Loss差・Brier差等|同一対象における対応差|改善の実用幅と校正を別に設定
時点差|同じ時計のh間の率差又は勾配差|固定起点・共通対象と到達別に報告|等価幅と持続の定義を承認
@Pre8_Final_Research_Objectives
id|objective|current_status|next_phase
1|存在を実証的に検証|有力な探索的行動関連、一般化未確立|K-N5独立、K-N6統合
2|発生要因|脱出・守備履歴等の候補|K-N5〜K-N6
3|発生しやすい条件|逆算探索は証拠不足|既存K-N5逆算／K-N6順方向の設計を参照
4|方向・強度・持続|方向の探索結果あり、強度と期間未確立|K-N7系の同一時計設計
5|増幅・減衰・消失・反転|未確認|K-N7／K-R4
6|選手間・チーム間・攻守間の波及|探索ルートのみ|K-N6／K-R4
7|行動と結果の分離|分母・効果量を分離済み、結果関連は不確実|K-N5／K-N6
8|数学的表現|条件付き期待値差や代替の試作を保全|K-R4
9|数値・ベクトル・DLの比較|開発表現と小さい損失差、再現なし|K-R5提案
10|試合可視化|研究図あり、確定指標なし|K-R6提案
11|他領域への応用|外的妥当性未検証|Lで仮説・限界として整理
"""


def design_tables() -> dict:
    result = {}
    for part in DESIGN_TABLES.strip().split("\n@"):
        name, header, *lines = part.lstrip("@").splitlines()
        columns = header.split("|")
        result[name] = [table_row(columns, line) for line in lines]
    return result


def ledger(aggregates: dict, candidates: list[dict]) -> tuple[list[dict], list[dict]]:
    hypotheses = aggregates["hypothesis_master"]
    links = aggregates["hypothesis_result_links"]
    results = {row["result_id"]: row["spec_id"] for row in aggregates["analysis_result_master"]}
    specifications = {row["spec_id"] for row in aggregates["analysis_specification_master"]}
    if [len(hypotheses), len(specifications), len(results), len(links)] != [142, 555, 637, 639]:
        raise ValueError("Unexpected source ledger version")
    ids = {row["hypothesis_id"] for row in hypotheses}
    for link in links:
        if (link["hypothesis_id"] not in ids or link["spec_id"] not in specifications
                or results[link["result_id"]] != link["spec_id"]):
            raise ValueError(f"Broken prior link: {link}")
    counts = collections.Counter(row["hypothesis_id"] for row in links)
    local = {
        "F21": ("補助確認候補", "B", "IC07"), "KN3-DEF-OFF": ("独立確認候補", "B", "IC02a／IC04"),
        "ACT-01-first_swing": ("補助確認候補", "B", "IC03"),
        "ACT-01-reach": ("補助確認候補", "B", "IC04"),
        "A05": ("測定不足", "C", "A05-03"), "A06": ("測定不足・識別未確立", "C", "A06-04"),
        "KN4-ESCAPE": ("測定不足", "C", "IC01／別曝露 IC02b・IC06"),
        "KN3-T03-TIME": ("統計精度不足", "C", "IC05"), "KN3-RELIEF": ("識別困難", "C", "R-SWAP"),
        "KN4-SUPPORT": ("識別困難", "C", "R-SUPPORT"), "KN4-CONCEDE": ("統計精度不足", "C", "R-CONCEDE"),
        "KN3-OFF-DEF": ("補助確認候補", "B", "R-SPILLOVER"),
        **{item: ("識別困難", "C", "R-SWAP") for item in ("F30", "F31", "F32")},
        **{item: ("統計精度不足", "D", "") for item in ("F09", "F17")},
        **{item: ("探索結果として保全", "D", "R-CONDITIONS") for item in ("DISC-01", "DISC-02", "DISC-03")},
    }
    master, readiness = [], []
    for row in hypotheses:
        key = row["hypothesis_id"]
        disposition, state, candidate = local.get(key, ("探索結果として保全／今回確認対象外", "D", ""))
        master.append(dict(row, prior_link_count=counts[key], pre5_disposition=disposition,
                           pre5_readiness=state, pre5_candidate=candidate))
        readiness.append(dict(id=key, record_type="既存台帳", source=row["master_id"], disposition=disposition,
                              readiness=state, link_to_candidate=candidate, opening="保留",
                              measurement="候補台帳参照" if candidate else "今回の正式測定対象外",
                              support="独立区画未監査" if candidate else "今回審査対象外",
                              inference="承認なし", precision="独立区画で未確認", evidence=row["evidence"],
                              endpoint=row["endpoint"], clock=row["clock"]))
    for row in candidates:
        readiness.append(dict(id=row["candidate_id"], record_type="K-N5-Pre候補（既存仮説と同一視しない）",
                              source=row["source"], disposition=row["role"], readiness=row["readiness"],
                              opening="不可", measurement=row["exclude"], support=row["support"],
                              inference=row["method"], precision=row["power"], evidence="候補・推定対象台帳を参照",
                              endpoint=row["endpoint"], clock=row["clock"]))
    return master, readiness


def estimand_rows(candidates: list[dict]) -> list[dict]:
    outcomes = {
        "IC04": (
            ("REACH", "次攻撃先頭PAの出塁", "T08 h1", "pp / +0.10 U"),
            ("SCORE", "完了した次攻撃半回の得点有無", "T08 直後の攻撃完了", "pp / +0.10 U"),
        ),
        "G-H01": (
            ("REACH", "出塁", "T01 h1", "pp / 1 SD"),
            ("RE24", "実現RE24", "T01 h1", "runs / 1 SD"),
        ),
        "IC05": tuple(
            (f"{outcome}-{h}", endpoint, f"T03 h{h}", "pp / +0.10 U")
            for outcome, endpoint in (("SWING", "初球Swing"), ("REACH", "出塁"))
            for h in (1, 3, 5)
        ),
    }
    rows = []
    for candidate in candidates:
        key = candidate["candidate_id"]
        if key not in outcomes:
            rows.append(dict(candidate, estimand_id=key))
            continue
        for suffix, endpoint, clock, unit in outcomes[key]:
            row = dict(candidate, estimand_id=f"{key}-{suffix}", endpoint=endpoint, clock=clock, unit=unit)
            if suffix == "RE24":
                row["effect_size"] = "RE24のrun差。実用等価幅は研究者が事前承認"
            if key == "IC05":
                row["family"] = "行動候補族／結果は別の副次候補族。h間差は別コントラスト"
            rows.append(row)
    return rows


def build(repo: Path, gemini: Path, downloads: Path, out: Path, docs: Path,
          script: Path, tests: Path, instruction: Path) -> None:
    correction = repo / CORRECTION
    aggregates = {name: read_csv(correction / f"{name}.csv") for name in SAFE_CORRECTION}
    inputs = inventory(repo, gemini, downloads, aggregates)
    inputs.append(dict(group="依頼書", source=str(instruction), sha256=digest(instruction),
                       bytes=instruction.stat().st_size, status="今回の依頼"))
    issues = []
    for row in aggregates["audit_issue_resolution"]:
        original = row["id"]
        additional = "第三者最終要約が依頼書に記載。原本は未照合"
        if original != "Q07":
            additional = "個別の追加再監査原本は未照合"
        issues.append(dict(row, category=Q_CLASS[original], third_party_final=additional,
                           basis="第三者原本・追加01〜03の指摘とCodex対応記録を照合"))
    for key, category, title, impact, source in Q_ADD:
        issues.append(dict(id=key, category=category, status="unresolved", source_text=title,
                           modification_and_impact=impact, evidence_file=source, basis="今回の直接照合"))
    usage = []
    qa = read_csv(repo / QA / "annual_summary.csv")
    partitions = read_csv(repo / QA / "partition_inventory.csv")
    for row in aggregates["annual_data_usage_registry"]:
        summary = select(qa, year=row["year"])
        partition = select(partitions, year=row["year"])
        usage.append(dict(row, games=partition["n"], acquisition="B 取得確認", quality_check="B 過去にQA実施",
                          distribution_view="U", feature_construction="B 標準化等の構築記録あり。仮説用はU",
                          hypothesis_or_model_selection="U", effect_or_test_view="U", independent_status="U",
                          licensed_quality_usage=f'公式照合: {summary["official_crosscheck"]}',
                          historical_decoded_unverified=summary["decoded_unverified_records"],
                          storage_or_acl=partition["access"], current_read="管理集計のみ"))
    unified, g, scale = evidence(aggregates, gemini)
    sim = []
    for row in aggregates["synthetic_calibration_corrected"]:
        sim.append(dict(row, source="Codex・修正後既存合成", metric_scope="単独・族FWER・被覆を分離。BH FDRは未検証"))
    for row in aggregates["simulation_method_selection"]:
        sim.append(dict(row, source="Codex・手法選別用。最終較正と別", metric_scope="100反復の選別。最終合否には使わない"))
    cr1 = scale["cr1_calibration_2000rep"]
    assert abs(wilson_upper(87, 2000) - cr1["fpr_wilson95_ci"][1]) < 1e-8
    sim.append(dict(scenario="S01 independent held-out seeds", method="Gemini CR1 + t(G-1)", sample_n=300,
                    reps=2000, estimable=2000, success_rate=1, single_all=cr1["fpr_cr1_alpha05"],
                    coverage_all=cr1["ci95_coverage_cr1"], single_wilson_upper=wilson_upper(87, 2000),
                    source=GEMINI_FILES[6], metric_scope="単独検定／FWER・FDR・実測区間ではない"))
    power = [dict(row, source="Codex修正後の解析的感度。対象を当該仕様に限定")
             for row in aggregates["sample_size_corrected"]]
    for name, n in g["ess_and_required_games"]["required_games_80pct_power"].items():
        power.append(dict(spec=name, equivalent_games=n, status="古い収率・単独・楽観的近似。正式計画に未承認",
                          source=GEMINI_FILES[5], unit="pp", target=float(name.split("_")[-1])*100, family=1))
    candidates = candidate_rows()
    master, readiness = ledger(aggregates, candidates)
    for row in candidates:
        inherited = next((entry for entry in aggregates["unified_confirmation_candidates"]
                          if entry["candidate_id"] == row["candidate_id"]), {})
        row.update(inherited_parent_codex=inherited.get("parent_codex", ""), inherited_parent_gemini=inherited.get("parent_gemini", ""),
                   inherited_candidate_status=inherited.get("current_status", "正式台帳には追加しない並行候補"))
    tables = design_tables()
    tables.update({
        "Pre1_Issue_Status": issues, "Pre1_Evidence_Inventory": inputs, "Pre2_Unified_Evidence": unified,
        "Pre3_Data_Usage_History": usage, "Pre5_Calibration_Results": sim, "Pre6_Sample_Size_Scenarios": power,
        "Pre7_Hypothesis_Master": master,
        "Pre7_Confirmation_Candidates": [
            {key: value for key, value in row.items()
             if key in (*CANDIDATE_FIELDS, "method", "release", "inherited_candidate_status")}
            for row in candidates
        ],
        "Pre7_Estimand_Registry": estimand_rows(candidates), "Pre_Hypothesis_Readiness": readiness,
        "Pre_Unresolved_Issues": [row for row in issues if row["status"] != "resolved"],
    })
    for name, rows in tables.items():
        write_csv(out / f"K_N5_{name}.csv", rows)
    date = datetime.now(timezone.utc).isoformat()
    files = [*sorted(out.glob("K_N5_*.csv")), *sorted(docs.glob("K_N5_*.md")), script, tests]
    manifest = [
        dict(path=f'{("output/phase_k_n5_pre_run01" if path.parent == out else path.parent.name)}/{path.name}',
             sha256=digest(path), bytes=path.stat().st_size, created_utc=date,
             generated_by="scripts/phase_kn5_pre.py" if path.suffix == ".csv" else "K-N5-Preの資料照合と設計",
             conditions=CONDITIONS)
        for path in files if path.name != "K_N5_Pre_Artifact_Manifest.csv"
    ]
    write_csv(out / "K_N5_Pre_Artifact_Manifest.csv", manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "gemini", "downloads", "out", "docs", "tests", "instruction"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if any(args.out.iterdir()):
        parser.error("Output must be an existing empty staging directory")
    build(args.repo, args.gemini, args.downloads, args.out, args.docs,
          Path(__file__), args.tests, args.instruction)


if __name__ == "__main__":
    main()
