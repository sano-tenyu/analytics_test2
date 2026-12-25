"""Build research notes and reproducible figures from completed K-R3-4 tables."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import supplement_phase_k_r3_4 as supplement

PREFIX = "phase_k_r3_4_"
DEFINITION = "流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。"
DELTA = ["domain", "family", "baseline", "model", "difference", "ci_low", "ci_high", "q_value", "decision"]


def table(frame):
    rows = [[str(c) for c in frame]]
    for row in frame.itertuples(index=False, name=None):
        rows.append(["—" if pd.isna(x) else f"{x:.6g}" if isinstance(x, float) else
                     str(x).replace("|", "\\|").replace("\n", " ") for x in row])
    rows.insert(1, ["---"] * len(frame.columns))
    return "\n".join("| " + " | ".join(row) + " |" for row in rows)


def figures(o, read, main, horizon):
    d = supplement.population(o)
    q = d[d.dataset_split.eq("validation")].sample(2200, random_state=271)
    out = o / "figures"
    out.mkdir(exist_ok=True)

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(out / f"{name}.png", dpi=145)
        plt.close(fig)

    def binned(ax, column, label):
        b = pd.qcut(d.loc[d.dataset_split.eq("train"), column], 8, duplicates="drop", retbins=True)[1]
        b[[0, -1]] = [-np.inf, np.inf]
        z = d.loc[d.dataset_split.eq("validation")].copy()
        z["bin"] = pd.cut(z[column], b)
        sums = z.groupby("bin", observed=True)[[column, "J_Y_score_1"]].mean()
        ax.plot(sums[column], sums.J_Y_score_1, "o-", color="#1b6587")
        ax.set(xlabel=label, ylabel="Observed score rate")

    fig, ax = plt.subplots(2, 3, figsize=(13, 8))
    ax[0, 0].hexbin(q["W_rho0.7"], q["R_rho0.7"], gridsize=25, mincnt=1, cmap="Blues")
    ax[0, 0].set(xlabel="W history", ylabel="R history")
    ax[0, 1].scatter(q.W_plusdec, q.W_minusdec, s=4, alpha=.22, color="#1b6587")
    ax[0, 1].set(xlabel="Positive W", ylabel="Negative W (absolute)")
    ax[0, 2].scatter(q.OW_all, q.DW_all, s=4, alpha=.22, color="#1b6587")
    ax[0, 2].set(xlabel="Offense W", ylabel="Defense W")
    for panel, col, label in zip(ax[1], ["norm05", "path_length", "turn_reverse"],
                                 ["Five-PA endpoint norm", "Path length", "Opposing turns"]):
        binned(panel, col, label)
    save(fig, "01_vector_distributions")

    fig, ax = plt.subplots(2, 3, figsize=(13, 8))
    pc = read("PCA_loadings")
    ax[0, 0].plot(pc.PC, pc.cumulative, "o-")
    ax[0, 0].set(xlabel="Components", ylabel="Cumulative variance", ylim=(0, 1.03))
    hmap = ax[0, 1].imshow(pc.iloc[:4, :10], cmap="RdBu_r", vmin=-.75, vmax=.75, aspect="auto")
    ax[0, 1].set_xticks(range(10), pc.columns[:10], rotation=45)
    ax[0, 1].set_title("Training loadings")
    fig.colorbar(hmap, ax=ax[0, 1])
    ax[0, 2].scatter(q.PC1, q.PC2, c=q.cluster, cmap="tab10", s=4, alpha=.4)
    ax[0, 2].set(xlabel="PC1", ylabel="PC2", title="Validation trajectories")
    lag = [f"{k}L{i}" for i in range(5, 0, -1) for k in "WR"]
    for c, group in q.groupby("cluster"):
        xy = np.vstack([np.zeros((1, 2)), group[lag].mean().to_numpy().reshape(5, 2).cumsum(0)])
        ax[1, 0].plot(*xy.T, "o-", label=str(c))
    ax[1, 0].set(xlabel="W position", ylabel="R position", title="Cluster-average paths")
    ax[1, 0].legend()
    pairs = read("DTW_neighbors").query("method == 'DTW'").iloc[0]
    for a, b, name in [(pairs.game_pk, pairs.at_bat_number, "Origin"),
                       (pairs.neighbor_game, pairs.neighbor_pa, "DTW match")]:
        z = d.loc[d.game_pk.eq(a) & d.at_bat_number.eq(b), lag]
        xy = np.vstack([np.zeros((1, 2)), z.to_numpy().reshape(5, 2).cumsum(0)])
        ax[1, 1].plot(*xy.T, "o-", label=name)
    ax[1, 1].set(xlabel="W position", ylabel="R position", title="First recorded DTW pair")
    ax[1, 1].legend()
    for k, z in read("DTW_neighbors").groupby("method"):
        ax[1, 2].scatter(z.distance, z.abs_residual_difference, s=7, alpha=.24, label=k)
    ax[1, 2].set(xlabel="Method-specific distance", ylabel="Absolute score residual difference")
    ax[1, 2].legend()
    save(fig, "02_trajectory_geometry")

    fig, ax = plt.subplots(2, 2, figsize=(11, 8))
    for panel, col, label in [(ax[0, 0], "cosine_early_late", "Early/late cosine"),
                              (ax[0, 1], "mahalanobis", "Training-reference Mahalanobis")]:
        binned(panel, col, label)
    info = read("information_loss")
    ax[1, 0].barh(info.representation, info.fraction * 100, color="#1b6587")
    ax[1, 0].set(xlabel="Collision rows (%)")
    match = read("matched_state_contrasts").dropna(subset=["effect"])
    ax[1, 1].errorbar(match.effect, match.id, xerr=[match.effect-match.ci_low, match.ci_high-match.effect],
                      fmt="o", color="#1b6587")
    ax[1, 1].axvline(0, color="#555", linewidth=.8)
    ax[1, 1].set(xlabel="State-stratified score rate difference", title="Exploratory, 95% CI")
    save(fig, "03_conditions_and_information")

    fig, ax = plt.subplots(1, 3, figsize=(14, 4))
    for panel, (domain, z) in zip(ax, horizon.groupby("domain", sort=False)):
        for key, grp in z.groupby("model"):
            panel.plot(grp.h, grp.difference, "o-", label=key)
            panel.fill_between(grp.h, grp.ci_low, grp.ci_high, alpha=.14)
        panel.axhline(0, color="#555", linewidth=.8)
        panel.axvline(5.5, color="#555", linewidth=.8, linestyle=":")
        panel.set(xlabel="Fixed-origin PA horizon", ylabel="Paired loss difference", title=domain, xticks=range(1, 11))
    ax[-1].legend()
    save(fig, "04_prediction_persistence")

    fig, ax = plt.subplots(2, 2, figsize=(13, 9))
    for panel, domain in [(ax[0, 0], "score"), (ax[0, 1], "reach")]:
        z = main.query("domain == @domain and family == 'linear' and baseline == 'BM00'").sort_values("model")
        panel.errorbar(z.difference, z.model, xerr=[z.difference-z.ci_low, z.ci_high-z.difference], fmt="o")
        panel.axvline(0, color="#555", linewidth=.8)
        panel.set(xlabel="Paired log loss difference", title=domain)
    b = read("training_bootstrap")
    ax[1, 0].hist(b.delta, bins=18)
    ax[1, 0].axvline(0, color="#555", linewidth=.8)
    ax[1, 0].set(xlabel="Score loss difference", ylabel="Resamples")
    s = read("synthetic_summary").query("strength == .35")
    for name, grp in s.groupby("model"):
        ax[1, 1].plot(grp.case, grp.detection, "o-", label=name)
    ax[1, 1].tick_params(axis="x", labelrotation=60)
    ax[1, 1].set(ylabel="Detection fraction", title="Synthetic only")
    ax[1, 1].legend()
    save(fig, "05_ablation_and_stability")

    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    z = read("transitions").query("dataset_split == 'validation'")
    ax[0].bar(z.transition, z.n)
    ax[1].bar(z.transition, z.amplified)
    for panel in ax:
        panel.tick_params(axis="x", labelrotation=35)
    ax[0].set(ylabel="Eligible PA", title="Observed transitions")
    ax[1].set(ylabel="Fraction", title="Larger endpoint after last completed PA")
    save(fig, "06_dynamics")


def extensions(repo, output, read, notes, p, h):
    """Record evidence by inherited criterion, and the exploratory follow-ups."""
    valid = [
        ("数学的一貫性", "支持", "経路と時系列を全適格PAで監査"),
        ("野球上の解釈", "部分的支持", "WとR、正負、攻守を別保持"),
        ("現在状態との区別", "部分的支持", "同層に別履歴が存在。独立した予測は限定的"),
        ("履歴の識別", "支持", "個別ラグと衝突率の感度"),
        ("順序", "部分的支持", "順序は保存可能。同じ5PAでの増分は未確認"),
        ("方向", "部分的支持", "符号は解釈可能。層別結果で明確な差を確認できず"),
        ("強度", "部分的支持", "ノルムは記述可能。実質的な閾値は未設定"),
        ("蓄積・減衰・反転", "部分的支持", "記述的な横断・反転のみ"),
        ("調整後の関連", "支持する証拠なし", "代表的粗い同状態の比較でBH後に確認できず"),
        ("Sを超える予測", "部分的支持", "初球スイングのBM06、探索的な攻守組合せ"),
        ("Hを超える増分", "支持する証拠なし", "代表BM13対BM01で確認できず"),
        ("複数時点での持続性", "支持する証拠なし", "主h1–5で改善なし。h6単発"),
        ("モデル安定性", "支持する証拠なし", "主改善はHistの特定組合せに限られた"),
        ("学習標本安定性", "部分的支持", "100再抽出は代表仕様・固定参照"),
        ("部分集団の頑健性", "判断不能", "検証再利用と部分集団の検出力制約"),
        ("情報漏洩防止", "部分的支持", "分割・時点・尺度を照合。提供WE内部の参照期間は不明"),
        ("複雑性の利点", "支持する証拠なし", "固定5PAの追加順序と幾何で一貫した改善なし"),
        ("不確実性", "支持", "対応CI・MDE・対象制約を保存"),
    ]
    valid = pd.DataFrame([{"id": f"V{i:02}", "検証": x, "判定": y, "根拠": z}
                          for i, (x,y,z) in enumerate(valid, 1)])
    valid.to_csv(output / "definition_validity_V01_V18.csv", index=False)
    candidates = [
        ("BV01", "B", "比較用の単独W・R。符号解釈が明瞭"),
        ("BV02", "A", "2次元の主要比較候補。Fの平均前の成分を保持"),
        ("BV03", "B", "正負非対称を表現。初球Swingの限定的な改善"),
        ("BV04", "B", "攻守展開を分離。次の守備側の探索比較を要再現"),
        ("BV05", "C", "特徴数と同一情報条件の再検証が必要"),
        ("BV06", "C", "固定窓・減衰の再選択を含む独立再現が必要"),
        ("BV07", "A", "順序保持の参照候補。追加予測価値は保留"),
        ("BV08", "B", "現在状態変換との重複を調べる対照"),
        ("BV09", "C", "LIの定義と重複・上限への感度が残る"),
        ("BV10", "C", "イベント別機会と発生時点の照合を拡張する"),
        ("BV11", "E", "得点の前向き残差で限定実施。全領域の評価不能"),
    ]
    bv = pd.DataFrame(candidates, columns=["id","採用評価","根拠"])
    bv.to_csv(output / "BV_candidate_evaluation.csv", index=False)

    parent = (repo / "docs/phase_k_r3_8_failure_diagnosis.md").read_text()
    names = dict(re.findall(r"^\| (D\d{2}) \| ([^|]+) \|", parent, flags=re.M))
    source = [
        ("部分的", "相対CI・MDE。実用閾値は未確立"),
        ("可能性", "非線形S対照。Sの完全性は不明"),
        ("部分的", "同じW/RのF=平均。各履歴の未来関連は別"),
        ("確認", "衝突の存在は実測。改善が限定的な原因かは未確定"),
        ("可能性", "W/R不一致層の区間に0を含む"),
        ("可能性", "固定窓と減衰の一部を比較"),
        ("部分的", "初球スイングの限定差、他領域との整合なし"),
        ("可能性", "チームと役割は比較。個人別は後続"),
        ("可能性", "代理変数調整と合成。真の能力・疲労は未観測"),
        ("部分的", "正負分離は初球Swingで改善。一般化は保留"),
        ("可能性", "状況別補助推定。独立再現なし"),
        ("部分的", "S層支持域縮小、MDEとCIを確認"),
        ("部分的", "時計・完了PAの欠測を除外"),
        ("部分的", "2モデル系列で実施。仕様間の改善は一致しない"),
        ("確認", "代表再標本化で符号・クラスタが変動。原因の寄与は未識別"),
        ("可能性", "ρ/k/参照値を毎回再選択する検証は未実施"),
        ("可能性", "提供WEの内部推定期間は不明"),
        ("確認", "未来PA観測率の低下。影響の程度は未識別"),
        ("検証不能", "心理状態を直接測定していない"),
        ("部分的", "持続性基準は充足せず。限定的な関連は残る"),
    ]
    causes = pd.DataFrame([{"id": k, "候補": names[k].strip(), "観測": x, "根拠と限界": y}
                           for k, (x,y) in zip(sorted(names), source)])
    causes.to_csv(output / "D01_D20_diagnostics.csv", index=False)

    f = (repo / "docs/phase_f_hypothesis_results.md").read_text()
    frows = re.findall(r"^\| (\d+) \| ([^\n]+)\|$", f, flags=re.M)
    mapping = {10:"RISP条件",13:"同点からの経過",20:"既存出塁履歴",21:"既存奪三振履歴",
               26:"本塁打経過と初球Swing領域",27:"既存凡退履歴。Chaseの再推定なし",
               28:"追い上げ履歴と初球Swing領域",30:"交代境界の記述",
               31:"交代境界の記述",32:"交代境界の記述"}
    reg = [dict(id=f"F{int(i):02}", prior=fields.split("|")[-1].strip(), comparison=mapping.get(int(i), "未再検証"),
                status="別仕様・参照" if int(i) in mapping else "前工程結果を参照") for i, fields in frows[:36]]
    pdict = ["無失点→攻撃", "三者凡退→攻撃", "得点圏→攻撃", "半イニング末K→Swing",
             "火消し登板", "直前味方攻撃→セーブ公式/研究判定", "登板間履歴", "LIによる修飾",
             "交代後初PA", "BS後の行動", "守備REと次回攻撃", "投手役割と守備半イニング"]
    reg += [dict(id=f"P{i:02}", prior="K-R3-3別仕様", comparison=x, status="K-R3-5へ対応のみ")
            for i, x in enumerate(pdict, 1)]
    pd.DataFrame(reg).to_csv(output / "F36_P12_crosswalk.csv", index=False)

    routes = read("offense_defense_routes")
    conditional = read("condition_prediction")
    favorable = routes[routes.ci_high.lt(0) & routes.q_value.lt(.05)]
    recovery_path = output / "reconstruction_tests.log"
    recovery = recovery_path.read_text() if recovery_path.exists() else ""
    recovered = len(re.findall(r"Ran 16 tests", recovery)) == 1 and recovery.strip().endswith("OK")
    recovery_note = ("出力先移動による再構築テストのスキップ16件は、実体の指定後に16/16件が成功。"
                     if recovered else "再構築テストの別実行結果は添付されていない。")
    target_audit = read("fixed_horizon_audit")
    stable = read("training_bootstrap")
    horizon_hits = h.loc[h.decision.ne("unconfirmed")]
    specific = p.query("domain == 'pitcher_action' and family == 'hist' and baseline == 'BM00' and model == 'BM11'").iloc[0]
    additions = {
        "results": f"""### 解釈上の要点

- 平均球速の改善はBM09を基準とした結果。BM11とBM00の損失差は{specific.difference:.6g}で、Sへの増分は得られなかった。
- 得点h6のスカラーに対する増分は孤立した結果。FはW/R平均なので、BM14は基礎情報に線形従属があり、線形正則化の違いも候補となる。
- 攻守の探索的比較で補正後改善 {len(favorable)}/{len(routes)} 件。次の守備PAの選択とその時点の状況変化を含み、効果の識別には新しい比較が必要。
- {recovery_note}
- 固定起点の3目的変数×10予測先を元の完了PA順と照合し、{target_audit.checked.sum():,}件で不一致{target_audit.mismatch.sum()}。
- 作業ブランチ `development_19`。HEAD と main は `07bed92`、引継ぎ元 `development_18` は `0a53023`。変更は未コミット。

### 資料索引

""" + "\n".join(f"- [{title}]({PREFIX}{k}.md)" for k, (title, _) in notes.items() if k != "results"),
        "condition_analysis": f"""### 攻守四方向の探索的予測

今のSと履歴で、現在PAの得点と、相手チームの次の完了PAの得点を予測した。相手PA時点のSは使用しない。異なる経過打席数を含むため、固定hの持続性とは別に扱う。区分別予測は {len(conditional)} 件中、補正後改善 {int((conditional.q_value.lt(.05)&conditional.ci_high.lt(0)).sum())} 件。

{table(routes[["target","baseline","model","validation","difference","ci_low","ci_high","q_value"]])}""",
        "persistence_analysis": f"""### 方向が確認された比較

{table(horizon_hits[["domain","h","test_family","baseline","model","difference","ci_low","ci_high","q_value","decision"]])}""",
        "stability_analysis": f"""再標本化の損失差95%分位範囲は {stable.delta.quantile(.025):.6f}〜{stable.delta.quantile(.975):.6f}。改善方向の頻度は追加予測価値の確率として解釈しない。""",
        "definition_validation": f"""### V01〜V18

{table(valid)}

### BVの採用候補

Aは後続の比較仕様の候補。現時点の証拠はR2（初球スイングの条件付き）、R4（順序・軌跡の表現）、R5（得点h1–5・持続性の明確な裏付けなし）、R6（意思決定）を併記する。

{table(bv)}""",
        "failure_diagnosis": f"""### D01〜D20

「確認」は表に示した現象を確認したことを指す。予測改善が限定的だった原因の同定には至っていない。

{table(causes)}""",
        "handoff": """`F36_P12_crosswalk.csv` にFとPの対応を保存。P06は直前の味方攻撃と登板前の守備イベントを分離し、公式セーブ/BS・研究上の適格性・リード維持を維持する。P07用の登板間履歴も保持。攻撃→次の守備の補助結果について、現在の投手の役割、交代、走者・アウト状態を別に評価する。""",
    }
    return additions


def report(repo, output):
    def read(name):
        return pd.read_csv(output / f"{name}.csv")

    docs = repo / "docs"
    def note(name, title, body):
        (docs / f"{PREFIX}{name}.md").write_text(f"# K-R3-4 {title}\n\n{body.strip()}\n")

    c = json.loads((output / "analysis_contract.json").read_text())
    audit = json.loads((output / "independent_audit.json").read_text())
    p = read("prediction_comparisons")
    h = read("persistence")
    main = p.query("test_family == 'primary'")
    improved = main.query("decision == 'improved'")
    worse = main.query("decision == 'worse'")
    ph = h.query("test_family == 'h1_5' and decision == 'improved'")
    extended = h.query("test_family == 'h6_10' and decision == 'improved'")
    hm = h.query("baseline == 'BM00' and model in ['BM05','BM09','BM10'] and test_family in ['h1_5','h6_10']")
    b = read("training_bootstrap")
    bal = read("matched_state_contrasts")
    geom = read("matched_information_comparisons")
    prior = docs / "phase_k_r3_8_results.md"
    test = (output / "tests.log").read_text()
    isolated = (output / "vector_tests.log").read_text()
    was = re.search(r"Ran (\d+) tests? in", test)
    skipped = re.search(r"skipped=(\d+)", test)
    test_count = int(was.group(1)) if was else 0
    skips = int(skipped.group(1)) if skipped else 0
    failures = sum(int(x) for x in re.findall(r"(?:failures|errors)=(\d+)", test)[-2:])
    counts = read("data_audit")
    comparisons = main.query("baseline == 'BM00' and model == 'BM05'")
    pc = read("PCA_loadings")
    hit = f"主要{len(main)}比較で補正後の改善{len(improved)}件、悪化{len(worse)}件、判定保留{len(main)-len(improved)-len(worse)}件。"
    hit += f" 固定起点の1〜5PAは改善{len(ph)}件、6〜10PAは改善{len(extended)}件。"
    verdict = "R4（表現上の成果）" if not len(improved) else "R2候補（限定された追加予測価値）"
    src = read("source_counts").iloc[0]
    notes = {
        "analysis_plan": ("事前分析仕様", f"""**定義**　{DEFINITION}

実行前登録は `analysis_contract.json` と `BQ_registry.csv`。初回実投球直前を起点とし、完了済み5PAが既知のcore集団に限定。主対象は得点・出塁・三振・初球スイング・平均球速。固定Logistic/Ridge/Poissonと固定HistGradientBoostingを比較し、モデルや閾値は検証結果で選択しない。主比較、補助、固定起点h1–5とh6–10、共通h10を別ファミリーとする。補助の同一情報量・境界比較は探索的。検証セットは再利用済み。

乱数シード {c['seed']}。予測差は試合ブートストラップ1,000回とBH。探索的比較は補助の表に明示。"""),
        "previous_results_review": ("前工程との接続", f"""[K-R3-8]({prior.name}) は1,151比較、主要190比較で改善2、悪化2。K-R3-7の主要140・持続性60は改善0。K-R3-8の対象と早期参照を引き継ぎ、W/Rをより詳細な時系列・幾何表現に拡張した。今回の丸め衝突率は層と丸め桁を固定した別集計なので、前回の率との差を情報量の変化と読まない。前工程と上流の保護ハッシュは計{len({**c['protected'], **c['upstream']})}件を照合。"""),
        "hypothesis_specifications": ("BQ01〜BQ10", """各仮説の帰無仮説・対象・起点・判定基準は `BQ_registry.csv`。以下の表は監査可能な結果への対応を示す。因果推論に必要な交換可能性は確認していない。

| BQ | 比較 | 根拠 |
| --- | --- | --- |
| 01 | 同じ粗い現在状態、異なる履歴 | matched_state_contrasts / balance |
| 02 | 直近5PAで順序を保持する増分 | matched_information_comparisons |
| 03 | W/Rの方向 | matched_state_contrasts |
| 04 | ベクトルの大きさ | condition_dynamics |
| 05 | 正負の分離 | BM06、BQ05 |
| 06 | WとRの分離・不一致 | BM03/04/05、BQ06 |
| 07 | 軌跡群 | cluster_summary、BQ07 |
| 08 | 攻撃・守備 | BM07、matched_information_comparisons |
| 09 | 固定起点の持続性 | persistence |
| 10 | 発生条件・変化 | transitions、boundary_dynamics |"""),
        "data_audit": ("データ監査", f"""固定分割は学習1,705・検証364・保護360試合。初期328試合は参照値の算出用。PA適格後の内訳を下に示す。元の許可済み再構築表は {int(src.events):,}イベント、{int(src.physical):,}実投球、{int(src.completed):,}完了PA終端、{int(src.appearances):,}登板。完了PA終端は元イベント表の定義。ターゲットごとに観測行で対応比較する。

{table(counts)}

最終360試合の分割IDを照合し、Yの内容アクセスは0。監査は `independent_audit.json`。"""),
        "vector_specifications": ("BV01〜BV11の仕様", """BV01はWのみ・Rのみ。BV02はW/Rの別保持（共通ρ=.7、別ρ、5PA窓）。BV03は正負4成分。BV04は攻撃・守備の4成分（全PA時計、攻守別時計）。BV05は分散・極値・状況履歴。BV06は1/3/5/10PA・半イニング・無減衰。BV07は時系列ラグ。BV08は直近のWE/RE/LI/点差遷移。BV09はLIの平方根・log・上限付き重み。BV10は本塁打・長打・四死球等からのPA経過数。BV11は過去に出した前向き予測の残差。

Sは既存の現在状態と直前まで既知の能力・疲労等、Hは既存H。全構成は `vector_specifications.csv` と `feature_dictionary.csv`。WE・REは現在状態、WPA・RE24は変化、LIは場面の重みとして扱う。W/Rの共通スケールは前工程と同じ固定参照。"""),
        "mathematical_validation": ("数学的検証", """各PA直前の焦点チーム視点でW/Rを揃え、最古から最新へ累積する。全座標の標準化・共分散・PCAは学習のみで推定。ゼロノルムのコサインは欠測。経路長が0の効率は0と記録。始点から終点の距離が経路長を超えないことを全対象で確認。MahalanobisはLedoit–Wolf正則化共分散、角度は隣接ステップの内積から計算する。方向角が90度超なら反対方向への転換とする。窓外の変化は5PAの幾何特徴に含まれない。"""),
        "trajectory_analysis": ("軌跡と同状態の比較", f"""直近5完了PAを終点の一点に潰さず、累積点列として保持。初期・終盤の方向、長さ、効率、増加速度、極値、交差を算出した。粗い状態で対照がある検証PAは下表。厳密な得点差は±3で丸め、イニングは10を上限にした。能力や疲労の完全一致は保証されない。

{table(bal[["id", "support_n", "strata", "effect", "ci_low", "ci_high", "q_value"]])}"""),
        "distance_similarity_analysis": ("距離と類似性", f"""同じ粗いS層で、早期学習のSモデルから得た残差を比較。検証の固定300標本から、後期学習に同層候補5件以上を持つ起点を抽出し、候補を最大25件に固定した。DTWは累積W/R、半径1、経路の平均局所距離。遠近による残差差は記述値で、候補再利用の依存性を含む。

{table(read('DTW_summary'))}"""),
        "dimension_reduction": ("PCAとUMAP", f"""学習で標準化した10座標に対するPCA。PC1は{pc.explained.iloc[0]:.1%}、PC1〜4で{pc.cumulative.iloc[3]:.1%}を保持。荷重の符号は任意で、因子に心理的な意味を割り当てない。UMAPは既存環境にライブラリがなく未実施。PCAの荷重・散布図は図02。"""),
        "clustering_analysis": ("クラスタと将来結果", f"""学習のシルエットでk∈{{3,4,5}}から固定。検証のクラスタは学習済みモデルで割り当てる。cluster 0対その他の現在状態層別比較はBQ07を参照。教師なしの塊と予測有用性は別に確認した。

{table(read('cluster_selection'))}

{table(read('cluster_summary'))}"""),
        "information_loss_analysis": ("情報衝突", f"""同じ粗いS層で丸め3桁の表現が同一でも、丸め6桁の10ラグが異なる行を衝突と数える。ビン幅と層に依存する近似で、表現の順序保存性そのものは固定5PAの対応比較でも検証。

{table(read('information_loss'))}"""),
        "history_dependence_analysis": ("現在状態調整後の関連", f"""試合をクラスタとした層別効果と、学習のみで推定したSからの残差同士の関連を算出。下表は得点のh1。全hは `adjusted_association.csv`。`matched_state_balance.csv` は能力・WE・RE・LI・投球数の残差交絡を点検するための表。

{table(read('adjusted_association').query("domain == 'score' and h == 1"))}"""),
        "statistical_analysis": ("評価・多重性・検出限界", f"""差は候補の損失−基準の損失。分類はLog Loss、連続はRMSE、得点数は既存のカウント損失を用いる。補助指標は `performance.csv`。対応試合ブートストラップで95%区間、標準誤差から両側p、ファミリー別BH。改善・悪化判定には区間と補正後値の両方を用いる。

{hit} 主要比較のMDE80中央値は{main.MDE80.median():.6f}（目的変数の単位が異なるため領域別の値もCSVを参照）。予め実用上の同等性マージンを定めていない。"""),
        "prediction_results": ("対応予測", f"""{hit}

{table(comparisons[DELTA])}

### 改善と悪化が確認された主要比較

{table(pd.concat([improved, worse])[DELTA])}

S＋H/スカラーに対する増分と全感度は `prediction_comparisons.csv`。意思決定は公式イベント件数のみ。選択可能な機会集合が未確定のため正式な予測比較は未実施。"""),
        "condition_analysis": ("条件・強度・攻守", f"""方向・強度・交代の境界は `condition_dynamics.csv` と `boundary_dynamics.csv`。得点/三振のO・Dの増分と、現在状態の追加変換への増分は補助比較。境界の群間差に交代前の状態選択が含まれる。

{table(geom[["domain", "baseline", "model", "difference", "ci_low", "ci_high", "q_value"]])}"""),
        "persistence_analysis": ("固定起点の持続性", f"""h1は現在PA、h2以降は同じ攻撃チームの後続完了PA。起点のS/H/Vを固定する。存在しない未来PAは除外し、観測率を付す。共通h10観測対象は別比較。全{len(h)}比較。主の1〜5PA改善 {len(ph)}件、補助の6〜10PA改善 {len(extended)}件。区間が0を含むことは効果の消失時点を定めない。

{table(h.query("domain == 'score' and baseline == 'BM00' and model == 'BM05'")[["h","test_family","validation","observed_fraction","difference","ci_low","ci_high","decision"]])}"""),
        "momentum_dynamics": ("蓄積・増幅・減衰・反転", f"""学習90分位の5PA終点ノルムを閾値として、観測連続PAのみを分類。表裏交代では前回座標を同一チーム視点に変換。履歴窓の構成変化も含む。最終PA以降または非連続PAは追跡不能。閾値横断はベクトルの記述上の変化であり、研究上の発生・消失時点は未確定。

{table(read('transitions').query("dataset_split == 'validation'"))}"""),
        "ablation_analysis": ("情報量を揃えたアブレーション", f"""下表は同じ過去5PAから生成し、異なる窓のBM10と区別した補助比較。順序を破壊した実データは作っていない。10ラグとの比較では表現・次元・正則化の違いも残る。

{table(geom[geom.model.str.contains('same5')][["domain","baseline","model","difference","ci_low","ci_high","q_value"]])}"""),
        "stability_analysis": ("学習標本への感度", f"""別の検証試合ブートストラップに加え、代表サブセット上で学習試合を{len(b)}回再抽出。各回で前処理、PCA、クラスタ、S/S＋PCAを再学習。{int(b.delta.lt(0).sum())}/{len(b)}回が得点の改善方向。Δ中央値{b.delta.median():.6f}、ARI中央値{b.ARI.median():.3f}。k=4、初期参照・窓・重み・正則化を固定したため、全工程の再選択は未実施。"""),
        "synthetic_validation": ("合成データと対照", f"""16条件×2効果水準×20反復、比較単位3モデルの{len(read('synthetic_repetitions')):,}行。検出は損失差95%区間の上端が負。`probe` は既知生成式を与えた設計上限。模擬試合ブロックは再標本化用で、野球の遷移や真の効果期間・被覆率は検証していない。BS13/14は能力/疲労を両モデルで調整した対照。BS08は履歴前半の別成分を代理とした試験。

{table(read('synthetic_summary').query("strength == .35 and case in ['BS01','BS04','BS06','BS10','BS15','BS16']"))}"""),
        "failure_diagnosis": ("限界と原因の切り分け", """候補を増やすと表現上の衝突を減らせる一方、有限標本で推定ばらつきが増える。順序・非線形性・状態交互作用・攻守を別々に診断した。観測できる未来PAへの条件付け、能力・疲労の残余交絡、参照値・モデル仕様、選手別の異質性が切り分けきれない。意思決定の機会集合、同一選手を跨ぐ依存性、時期外再現、真の同等性マージンが残る。"""),
        "definition_validation": ("研究定義への適合性", f"""{DEFINITION}

過去履歴と現在状態の時点を分け、未来の結果3領域・行動2領域と固定起点を評価した。より詳細な表現は可能で、独立検証、心理状態、正式な意思決定の予測、因果効果、チームを跨ぐ試合外の持続性は未確定。

| 対立仮説 | 現時点の証拠 |
| --- | --- |
| A 多次元 | W/R・順序・正負は表現上区別可能。予測の判断は主要比較表 |
| B 条件依存 | 粗いS支持域で探索。条件外と再現の判断は保留 |
| C 既知要因 | Sと非線形S、既存Hを対照にした。交絡の完全除去は未確定 |
| D 限定的影響 | 固定h、MDE、CIで範囲を評価 |
| E 検証能力不足 | 検証再利用、希少機会、モデル・測定限界が残る |

総合所見 **{verdict}**。R1の一貫した持続的支持には独立再現が必要。R3の一過性、R5/R7の一般化は保留。意思決定はR6。"""),
        "results": ("総合結果", f"""**B（条件付き完了）**。{hit} 実証上の評価は **{verdict}**。

{table(counts)}

{table(comparisons[DELTA])}

独立監査 {sum(audit.values())}/{len(audit)}。既存を含むテスト {test_count}件、失敗・エラー {failures}件、スキップ {skips}件。K-R3-4の数学テストの個別結果は `vector_tests.log`。

最終360試合のY内容アクセス0。成果物は `output/{output.name}/`。正式な強度や発生閾値の採用は保留。残存事項は[引継ぎ]({PREFIX}handoff.md)。"""),
        "handoff": ("K-R3-5への引継ぎ", """個人差の探索に限って条件付き移行可。個人別の分析計画に選手ID（打者・投手）、固定起点、曝露機会、先発救援の役割、対戦相手、試合IDを明示する。対応キーは game_pk＋at_bat_number。候補はBV02（2次元）・BV07（順序保持）を比較の参照とし、確立済みの指標としては採用しない。現行HとSのみを対照に残し、差を選手・試合の依存を考慮して、別標本で検証する。

正式採用の前に必要な項目は、独立期間の再現、意思決定の機会母集団、攻守間の四方向を境界別に固定した比較、期間推定のシミュレーション、参照値とモデル選択を含む再標本化。K-R3-5以降は未着手。"""),
    }
    additions = extensions(repo, output, read, notes, p, h)
    for name, (title, body) in notes.items():
        note(name, title, body + "\n\n" + additions.get(name, ""))
    figures(output, read, main, hm)
    summary = dict(status="B", evidence=verdict, primary=len(main), improved=len(improved), worse=len(worse),
                   all_comparisons=len(p), persistent_1_5_improved=len(ph), persistent_6_10_improved=len(extended),
                   audit_passed=sum(audit.values()), audit_failed=len(audit)-sum(audit.values()),
                   tests=test_count, failures=failures, initial_skips=skips, recovered=16 if (output / "reconstruction_tests.log").exists() and (output / "reconstruction_tests.log").read_text().strip().endswith("OK") else 0, final360_y_reads=0)
    (output / "final_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    print(report(Path.cwd(), args.output))
