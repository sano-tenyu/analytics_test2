import json, csv
from pathlib import Path
import pandas as pd
from phase_k_r3_2_audit import OLD, OUT, BASE, save, read, git, sha
import sys
sys.path.insert(0,str(Path("src").resolve()))
from baseline_models.design import SETS, OUTCOMES
from history_models.design import HSETS, TIMING, FAMILIES

def registry(name, columns, rows):
    save(name,pd.DataFrame(rows,columns=columns))
def doc(name,body):
    with (Path("docs")/f"phase_k_r3_2_{name}.md").open("x") as f:f.write(body+"\n")
def main():
    audit=json.loads((OUT/"final_audit.json").read_text())
    registry("current_state_review",["set","feature","review"],[(s,c,"開始時点。球場は補完表を利用。IDは能力の代理。") for s,cs in SETS.items() for c in cs])
    registry("history_feature_review",["family","feature","availability"],[(k,c,TIMING[k]) for k,cs in FAMILIES.items() for c in cs])
    save("future_outcome_review",pd.DataFrame.from_dict(OUTCOMES,orient="index").rename_axis("Y").reset_index())
    registry("baseball_metric_registry",["metric","formula","time","dependency","limit"],[
      ("WE","P(win|state)","pre-event","Statcast home_win_exp","provider model details unknown; flip for away"),
      ("WPA","WE_after-WE_before","post event","WE","pitch and PA totals overlap"),
      ("RE","mean remaining runs by base/out","PA before","train completed regulation three-out halves","fallback mean; extra/walkoff limited"),
      ("RE24","runs+RE_after-RE_before","PA after","fold-specific RE and confirmed runs","no event-level allocation"),
      ("LI","(n*local abs WPA+30*parent)/(n+30)/global abs WPA","PA before","training WPA; fine/parent state strata","empirical proxy; no external normative LI comparison")])
    registry("additional_metric_candidates",["metric","required_data","availability"],[
      ("OBP/SLG/OPS","prior completed PA, official denominators","conditional; walk, HBP, SF, AB definitions"),("wOBA/xwOBA","season weights, contact and eligible events","conditional; lagged weights only"),("ERA/WHIP/K-BB%","prior outings, official outs/BF","available with prior histories"),("FIP","HR BB HBP K IP constant","conditional; prior constant"),("Swing/Chase/Contact/Whiff/Zone","physical pitch, location, swing trials","conditional observed opportunity"),("pitch mix, velocity, spin","pitch tracking, same pitch type","conditional"),("save/hold/BS","official boxscore","postgame descriptive"),("inherited runner prevention","runner ownership and resolution","conditional"),("WPA/LI leverage-adjusted","confirmed WPA and LI","conditional; dependence with WE")])
    registry("analysis_unit_registry",["unit","key","clock","opportunity"],[
      ("pitch","game/PA/pitch","pitch pre","physical pitch; swing/zone conditional"),
      ("PA","game/PA","PA pre","completed PA; future target exists"),
      ("half","game/half","end","next attack/defense exists"),
      ("appearance","game/team/pitcher","entry or exit","official record, event mapped"),
      ("segment","appearance/segment","entry/exit","contiguous stint"),
      ("player history","pitcher/date/game","prior appearance","same split and ordering")])
    registry("negative_control_candidates",["candidate","constraint","status"],[
      ("matched history exchange","same state, team/role/time, common support, preserve cluster","not established in MLB"),
      ("block permutation","exchange only within comparable eligible blocks; monitor coverage","candidate"),
      ("synthetic null/positive","known DGP, match pipeline","K-R2 executed; no MLB causal identification")])
    registry("persistence_analysis_design",["estimand","method","limit"],[
      ("fixed anchor h","same S/H at t; individual future PA 1-10; common cohort sensitivity","availability selection"),
      ("updated M serial","autocorrelation compared to S-only and shared-window null","overlapping horizon mechanically correlated"),
      ("event association","lagged exposure and fixed follow-up risk sets","confounding and multiplicity")])
    registry("previous_analysis_registry",["phase","evidence","conclusion"],[
      ("F","docs/phase_f_hypothesis_results.md","5 associated,26 inconclusive,5 insufficient"),("I","docs/phase_i_results.md","5 outcomes stable improvement unconfirmed"),("J","docs/phase_j_results.md","main 60 no BH improvement; supplemental 60"),("K/R1","docs/phase_k_r1_results.md","391: A0 B373 C18; decision held"),("R2","docs/phase_k_r2_results.md","24 x 6, 144; main 54 result comparisons no improvement"),("R3-1","docs/phase_k_r3_1_results.md","17579 appearances; P06 1674 observed")])
    registry("vector_analysis_method_candidates",["method","preprocessing","restriction"],[
      ("PCA","train-only standardization, imputation flags, variance weighting","loadings descriptive"),("trajectory distance / DTW","align game/half/appearance, preserve elapsed time and coverage","DTW can erase duration information"),("cosine / Euclidean","standardized same-unit feature groups","no arbitrary multipliers"),("state transition / latent state","ordered event vectors, train-only fit","future state not in input"),("UMAP","train-only fit and heldout transform","visual exploration only")])
    registry("vector_feature_candidates",["group","features","time"],[
      ("S","inning, half, margin, outs, runner state, WE, RE, LI","origin"),("H","prior event sequence, prior half, days rest, workload, attack before entry","strictly prior"),("change","delta score, WE/WPA, RE24","observed event end"),("expectation","paired conditional prediction by outcome and horizon","same origin"),("residual","observed Y minus prediction","after target observation"),("M","outcome-specific paired difference","prediction origin; scales separate")])
    registry("data_quality_issues",["issue","evidence","resolution"],[
      ("venue_id","state generator reads only game 823244; 1591 games in official cache","patch by game ID, 478 games unknown"),
      ("BF","422 mismatch, 389 candidate explained by runner-only terminal","separate terminal_nonrunner_play_count, remaining review"),
      ("outs","2 mismatches: 823854 and 823263 reanchor reverses out","manual event reconciliation required"),
      ("zero-pitch listing","823317/115/607536, official all zero","retain unknown entry, do not treat as observed"),
      ("R3-0","local research files absent","literature mapping pending"),
      ("decision","eligible options / nonaction denominator absent","no decision model")])
    registry("data_correction_log",["change","artifact","scope"],[("venue correction","venue_patch_*.csv.gz","known official IDs only"),("BF alternate count","pitcher_bf_definition_patch.csv","runner-only plays preserved, PA-specific count candidate")])
    registry("next_phase_priorities",["priority","task","affected"],[(1,"correct event replay and BF attribution; verify eligibility","R3-1, P01-P12"),(2,"complete venue source, apply new state spec","S2/S3/NOW"),(3,"time-safe ability/load and opportunity cohorts","all six domains"),(4,"predefine P06 models; no final evaluation","R3-3"),(5,"compare vectors with outcome-specific M","R3-4 onward")])
    registry("completion_status",["step","status","evidence"],[(i,"partial" if i in [1,2,3,10,11,12,13] else "reviewed",s) for i,s in enumerate(["previous_analysis_registry","dataset_inventory","data_quality_issues","baseball_metric_registry","current_state_review","history_feature_review","future_outcome_review","analysis_unit_registry","previous_analysis_registry","negative_control_candidates","pitcher_hypothesis_registry","vector_feature_candidates","data_correction_log","next_phase_priorities"])])
    doc("data_audit","# データ品質\n\n34実表・1,673列インスタンス（789種類）。R3-1の28表とK封印6表。既存全季rawは過去の監査を参照。venueはstate_buildのbuild_current_state.py 99〜100行で開幕戦のみ設定。公式キャッシュ1,591試合（学習1,316、検証275）のvenueを照合でき、残り478はboxscoreのみ。欠測は補完表でPA学習129,215→29,632、検証27,640→6,944。\n\nBF不一致422件のうち389件はrunner-only終端の除外で公式数と一致する候補。別定義の列を全登板に生成。公式欄と元プレイは保持。823854の71→72、823263の376→377でアウトが再アンカーにより巻き戻るため二重カウント候補を確認した。公式PBPの逐次完全再構築は未実施。823317のKyle Freelandは公式球数・BF・アウトが0の一覧選手で開始不明維持。")
    doc("metric_review","# 指標レビュー\n\nbaseball_metric_registry.csv参照。WEの値域とWPA算術は全イベントで点検し異常0。RE/LIはsrc/baseline_models/metrics.pyのStateMetricsで再学習、REは通常回の三アウト完了半回、LIは状態群の絶対WPA平均を30件親群で縮約。RE24は得点+終了RE−開始RE、三アウトで終了RE=0。156,542観測、非終端記録0。独立した全RE/LI再推定・外部提供仕様照合は未実施。PA WPAと投球WPAを加算しない。WE/LI/REはSと情報を共有する。")
    doc("shy_review","# S・H・Y\n\nS0はイニング、表裏、点差、アウト、走者。S1はWE/RE/LI、S2は左右、ホーム、投球数、球場、得点、S3は選手IDを加える。球場補完済み仕様は別に再検証対象。IDによる能力調整の限界、疲労・休養・直近能力の時点を整理する。Hは順序を失う窓集計と、得点経路・前半回・投手履歴・介入から構成。H4は介入群で全履歴を表さない。先行窓不足を0とせず、履歴の成立可否を保持する。Y1〜5はfuture_outcome_review.csv。個別hと累積hを区別、次の攻撃なし・継続登板なしは欠測。投球行動では分母の存在を条件とする。SとHの重複は点差と得点履歴、投球数と投球履歴、WEとWPA等。媒介変数を調整した増分と全体関連は異なる問い。")
    doc("method_review","# 方法レビュー\n\nFは学習のみの層別標準化、支持域、試合単位不確実性、BH。Fの36仮説表を保存。Iは5目的変数の安定改善未確認、J主60補助60、K/R1のA0/B373/C18、R2 24×6。R2主要54結果比較の改善0。S/Hモデルには同一起点・対象・系列・評価を要求し、前向きfoldを用いる。検証は再利用されている。M=E[Y|S,H]−E[Y|S]は維持。2推定器の誤差の差（共分散も含む）がMに伝播する。追加情報の検定は対応損失差、Mの時系列安定性は別評価、因果と心理は未同定。実MLB交換対照は未成立、共通支持を確認しゲーム単位で交換可能性を定義する。固定起点h、更新M、イベント起点の関連を別の推定対象とする。")
    hyp=pd.read_csv(OUT/"pitcher_hypothesis_registry.csv")
    doc("pitcher_hypothesis_specifications","# P01〜P12\n\n既存定義をそのまま登録。P01〜04は守備終了から次攻撃、P05は登板終了から後続投手、P06は登板直前の攻撃、P07は登板間、P08はLI付き区間、P09〜12は介入・失点・役割と未来結果。全比較で事前起点と対照適格、同一対象、ゲーム/投手クラスタを固定する。\n\n"+ "\n".join(f"- {r.hypothesis_id} {r.hypothesis}。起点 {r.origin}。Y {r.Y_candidates}。条件 {r.readiness}" for r in hyp.itertuples())+"\n\nP06-Aは事後公式選択1,674（1,072/602）。Bは救援、正のリード、3点以内または同点走者が塁上/打席/次打者の研究代理4,244（公式適格との共通1,634、代理のみに2,610、公式のみに40）。途中交代、ホールド、リード維持/喪失を区別。Cは登板内容を評価。0 S、1 S+攻撃、2 S+介在守備、3 両H。入口点差は媒介にもなり得る。無失点は公式失点・自責点・観測失点を分離。三者凡退は全半回担当かつ3完了PA/走者なし。火消しは継承走者全員の最終帰趨が判明している場合に判定。公式記録の追加規則確認は保留。")
    doc("vector_analysis_preparation","# ベクトル分析準備\n\nK-R3-0資料はローカルで確認できず、文献との直接対応は保留。状態ベクトルと過去系列、イベント変化、期待値、事後残差、目的別Mを候補に登録した。学習のみで符号化・標準化、カテゴリIDは連続量として距離に使わない。PCA、標準化距離、cosine、DTW、状態遷移は候補。距離は観測機会と時間間隔に依存するため同一単位の比較を先に固定する。新しい統合重みの採用・次元削減・分析は未実施。")
    doc("handoff","# K-R3-3への引継ぎ\n\nBではなくC（主要な再点検の一部未完）。P06仕様と補完表は利用候補として保存。BF/outs欠測・不一致、登板開始不明、球場478試合、能力・疲労、意思決定適格、文献資料、全旧テーブル辞書・全仮説の適格件数、独立指標再計算の完了が残る。S2/S3/NOWの補完後モデルと登板PA関連集計の再計算を別版で行う。K-R3-3の本格検証開始前に定義と対象数の再監査を要する。")
    doc("results","# K-R3-2 総合再点検\n\n**C：未完了（主要監査・一部修正を実施）**。development_13 HEAD/main 1086f19。学習1,705、検証364試合。最終360読み込み0。K-R3-1のハッシュ封印済み28表とK6表を実読し、34表・列インスタンス1,673、列名789を棚卸し。\n\n## 数値\n\n"+ "\n".join(f"- {k} = {v}" for k,v in audit.items())+"\n\n## 工程別の資料\n\n- データ棚卸し・品質・修正: phase_k_r3_2_data_audit.md\n- 指標: phase_k_r3_2_metric_review.md\n- S/H/Y・単位・観測: phase_k_r3_2_shy_review.md\n- F〜K-R2・対照・持続性: phase_k_r3_2_method_review.md\n- P01〜12・P06: phase_k_r3_2_pitcher_hypothesis_specifications.md\n- ベクトル候補: phase_k_r3_2_vector_analysis_preparation.md\n- 残る課題・再学習: phase_k_r3_2_handoff.md\n\n## 影響\n\n球場補完はS2/S3・NOWに利用可能。過去モデルを上書きせず、再学習・予測性能の確認が必要。runner-only play別計数は登板BF、打席単位集計、半回単位履歴・行動分母への影響を精査する。アウトの2件は元イベント再構築を要し修正未確定。Mの定義は維持。6領域すべての新規検証は後続。全季テーブルは旧監査・辞書の参照のみ。全変数の意味、全指標独立再計算、P01〜P12の確定対象数、R3-0文献対応、全既存成果の実体ハッシュ照合は未完。")
    with Path("docs/progress/K_R3_2_comprehensive_review.md").open("x") as f:f.write("# K-R3-2\n\nC：データ監査と一部補完まで実行。残作業はphase_k_r3_2_handoff.md。最終360・仮説検定・モデル学習は0。\n")
    with Path("README.md").open("a") as f:f.write("\n\n## 作業K-R3-2 総合再点検\n\n**C：未完了（主要監査・一部修正済み）**。development_13。実読34表・列名789。球場の公式game_pk補完表、BF別定義表、P06比較仕様を作成した。詳細は[結果](docs/phase_k_r3_2_results.md)・[引継ぎ](docs/phase_k_r3_2_handoff.md)。出力はoutput/phase_k_r3_2_comprehensive_review_20261218。最終360未使用。\n")
if __name__=="__main__":
    main()
