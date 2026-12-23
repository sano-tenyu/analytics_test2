# K-R3-3 総合結果（B：条件付き完了）

| 分割 | 試合 | 投手（区分内） | 登板 | 半イニング | 完了PA | 実投球 |
|---|---:|---:|---:|---:|---:|---:|
| 学習 | 1705 | 780 | 14450 | 30308 | 128988 | 500792 |
| 検証 | 364 | 541 | 3127 | 6490 | 27567 | 107658 |
| 合計 | 2069 | 834 | 17577 | 36798 | 156555 | 608450 |

# 統計的関連

| id | n | Y | unadjusted | effect | ci_low | ci_high | p_value | q_value | classification | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P01 | 6061.000000 | score | -0.003758 | -0.005692 | -0.037800 | 0.026415 | 0.728228 | 0.946697 | 支持未確認 | — |
| P02 | 4399.000000 | score | -0.004126 | -0.007030 | -0.033556 | 0.019496 | 0.603455 | 0.946697 | 支持未確認 | — |
| P03 | 4399.000000 | score | 0.005121 | 0.008865 | -0.021798 | 0.039529 | 0.570934 | 0.946697 | 支持未確認 | — |
| P04 | 4312.000000 | first_swing | 0.001904 | -0.001301 | -0.030230 | 0.027627 | 0.929742 | 1.000000 | 支持未確認 | — |
| P05 | 220.000000 | reach | 0.005066 | 0.037676 | -0.090681 | 0.166034 | 0.565082 | 0.946697 | 支持未確認 | — |
| P06-B | 567.000000 | lead_maintained | 0.006932 | 0.011144 | -0.042271 | 0.064559 | 0.682603 | 0.946697 | 支持未確認 | — |
| P07 | 2399.000000 | zero | 0.185141 | 0.046671 | -0.004067 | 0.097409 | 0.071408 | 0.928298 | 支持未確認 | — |
| P08 | 2625.000000 | score | -0.039720 | -0.026916 | -0.083968 | 0.030135 | 0.355113 | 0.946697 | 支持未確認 | — |
| P09 | — | — | — | — | — | — | — | 1.000000 | 検証不能 | prior support / equivalent risk set not established |
| P10-A | 376.000000 | first_swing | -0.000687 | 0.054973 | -0.186745 | 0.296692 | 0.655774 | 0.946697 | 支持未確認 | — |
| P10-B | 144.000000 | strike_rate | -0.023359 | -0.018929 | -0.074720 | 0.036862 | 0.506051 | 0.946697 | 支持未確認 | — |
| P11 | — | — | — | — | — | — | — | 1.000000 | 検証不能 | no common support |
| P12 | 1856.000000 | score | 0.058933 | 0.087623 | -0.061258 | 0.236504 | 0.248688 | 0.946697 | 支持未確認 | — |
| P06-A | 208.000000 | save | 0.016920 | 0.004846 | -0.121780 | 0.131472 | 0.940203 | 0.940203 | 支持未確認 | — |
| P06-C | 567.000000 | runs | 0.058908 | -0.051606 | -0.182773 | 0.079560 | 0.440621 | 0.881243 | 支持未確認 | — |

差は群1−群0、P08は傾き、P12は交互作用の差の差。単純群平均差を代用できない行は空欄。全13主関連でBH q<0.05は0、検証不能2。P11連続値の補助効果−0.081166、95%区間−0.176195〜0.013863、p=.094117。因果効果や心理効果は未検証。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。

# P06の詳細

公式SV/BSの候補1674件（SV1072、BS602）。登板開始時適格の研究用候補4244件。比較可能な検証コホートはA208、B/C567。

| dataset_split | attack_category | n | maintained | support |
| --- | --- | --- | --- | --- |
| train | RISP_no_score | 639 | 530.000000 | 436 |
| train | comeback_lead | 252 | 212.000000 | 178 |
| train | insurance | 466 | 414.000000 | 270 |
| train | other | 20 | 15.000000 | 14 |
| train | reach_no_score | 630 | 536.000000 | 428 |
| train | take_lead | 466 | 359.000000 | 244 |
| train | three_up | 966 | 810.000000 | 662 |
| validation | RISP_no_score | 148 | 121.000000 | 107 |
| validation | comeback_lead | 53 | 45.000000 | 39 |
| validation | insurance | 132 | 125.000000 | 90 |
| validation | other | 3 | 2.000000 | 1 |
| validation | reach_no_score | 140 | 118.000000 | 105 |
| validation | take_lead | 101 | 75.000000 | 58 |
| validation | three_up | 228 | 200.000000 | 167 |

| dataset_split | intervening_status | n |
| --- | --- | --- |
| train | no_intervening_events | 1648 |
| train | observed | 1791 |
| validation | no_intervening_events | 394 |
| validation | observed | 411 |

| id | method | family | train | validation | s_loss | h_loss | difference | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P06-A | A | linear | 890 | 208 | 0.336792 | 0.349603 | 0.012810 | 0.571224 |
| P06-A | A | hist | 890 | 208 | 0.310715 | 0.318929 | 0.008214 | 0.606562 |
| P06-A | D_equal | ensemble | 890 | 208 | 0.309991 | 0.319036 | 0.009044 | 0.571224 |
| P06-A | C_strong | linear | 890 | 208 | 0.324123 | 0.325929 | 0.001806 | 0.860232 |
| P06-A | M1-M0 | linear | 890 | 208 | 0.336792 | 0.349030 | 0.012238 | 0.571224 |
| P06-A | M2-M0 | linear | 890 | 208 | 0.336792 | 0.337275 | 0.000483 | 0.822602 |
| P06-A | M3-M2 | linear | 890 | 208 | 0.337275 | 0.349603 | 0.012327 | 0.571224 |
| P06-A | M3-M1 | linear | 890 | 208 | 0.349030 | 0.349603 | 0.000572 | 0.822602 |
| P06-B | A | linear | 2232 | 567 | 0.326785 | 0.333331 | 0.006546 | 0.299153 |
| P06-B | A | hist | 2232 | 567 | 0.307418 | 0.310707 | 0.003289 | 0.619508 |
| P06-B | D_equal | ensemble | 2232 | 567 | 0.311319 | 0.314525 | 0.003206 | 0.606562 |
| P06-B | C_strong | linear | 2232 | 567 | 0.312050 | 0.314455 | 0.002404 | 0.813742 |
| P06-B | M1-M0 | linear | 2232 | 567 | 0.326785 | 0.330961 | 0.004176 | 0.619508 |
| P06-B | M2-M0 | linear | 2232 | 567 | 0.326785 | 0.328511 | 0.001725 | 0.813742 |
| P06-B | M3-M2 | linear | 2232 | 567 | 0.328511 | 0.333331 | 0.004820 | 0.571224 |
| P06-B | M3-M1 | linear | 2232 | 567 | 0.330961 | 0.333331 | 0.002370 | 0.619508 |
| P06-C | A | linear | 2232 | 567 | 1.091955 | 1.094965 | 0.003010 | 0.836611 |
| P06-C | A | hist | 2232 | 567 | 1.120816 | 1.113291 | -0.007525 | 0.822602 |
| P06-C | D_equal | ensemble | 2232 | 567 | 1.098183 | 1.097995 | -0.000188 | 0.997943 |
| P06-C | C_strong | linear | 2232 | 567 | 1.087426 | 1.087871 | 0.000445 | 0.925060 |
| P06-C | M1-M0 | linear | 2232 | 567 | 1.091955 | 1.095181 | 0.003226 | 0.822602 |
| P06-C | M2-M0 | linear | 2232 | 567 | 1.091955 | 1.091853 | -0.000102 | 0.997943 |
| P06-C | M3-M2 | linear | 2232 | 567 | 1.091853 | 1.094965 | 0.003112 | 0.822602 |
| P06-C | M3-M1 | linear | 2232 | 567 | 1.095181 | 1.094965 | -0.000216 | 0.976910 |
| P06-B | B_offset | offset | 2232 | 567 | 0.381369 | 0.391913 | 0.010544 | 0.571224 |

適格なしは失敗に含めない。攻撃イベントと介在守備を区別し、M0〜M3の比較で攻撃履歴と介在守備を検討。公式SV/BSの選択は事後的。

# 追加予測価値

| id | train | validation | s_loss | h_loss | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P01 | 28365 | 6061 | 0.584297 | 0.584056 | -0.000240 | -0.000828 | 0.000375 | 0.917737 | unconfirmed |
| P02 | 20652 | 4399 | 0.584315 | 0.584369 | 0.000054 | -0.000536 | 0.000608 | 0.943002 | unconfirmed |
| P03 | 20652 | 4399 | 0.584315 | 0.584387 | 0.000073 | -0.000620 | 0.000802 | 0.943002 | unconfirmed |
| P04 | 20298 | 4312 | 0.611374 | 0.611259 | -0.000116 | -0.001028 | 0.000906 | 0.943002 | unconfirmed |
| P05 | 1047 | 220 | 0.645457 | 0.649784 | 0.004327 | -0.007947 | 0.016976 | 0.917737 | unconfirmed |
| P06-B | 2232 | 567 | 0.326785 | 0.333331 | 0.006546 | -0.000476 | 0.014164 | 0.299153 | unconfirmed |
| P07 | 9822 | 2399 | 0.572257 | 0.566980 | -0.005278 | -0.009414 | -0.001801 | 0.038239 | improved |
| P08 | 12220 | 2625 | 0.598304 | 0.598321 | 0.000017 | -0.000593 | 0.000588 | 0.957173 | unconfirmed |
| P12 | 8535 | 1856 | 0.598846 | 0.601122 | 0.002277 | 0.000843 | 0.003514 | 0.006952 | worse |
| P10-A | 1786 | 376 | 0.649793 | 0.650442 | 0.000649 | -0.001392 | 0.002996 | 0.917737 | unconfirmed |
| P10-B | 634 | 144 | 0.655928 | 0.655818 | -0.000110 | -0.000257 | 0.000030 | 0.381613 | unconfirmed |

全185対応比較、改善1、悪化1、未確認183。主線形11比較のうちP07は改善、P12は悪化、9未確認。P09/P11の主二値比較は成立しなかった。P06の四モデル比較は p06_four_model_comparison.csv、性能指標・校正は prediction_performance_final.csv / prediction_calibration.csv。P10-BはB/S/Xに限定したSまたはXの研究用ストライク割合。事後的分類であり前向き予測の根拠にできない。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。

# 現行Mの評価

式を変更せず、対応予測差を保存。116個の保存モデルアーティファクト（追加の時間幅モデルは再学習可能な仕様と予測結果を保存）。線形・非線形の符号一致率80%以上かつSpearman .5以上を既存安定性基準とした。

| id | n | sign_agreement | spearman | mean_abs_M_linear | mean_abs_M_hist | existing_gate |
| --- | --- | --- | --- | --- | --- | --- |
| P01 | 6061 | 0.544300 | 0.117578 | 0.007336 | 0.010134 | not_passed |
| P02 | 4399 | 0.606047 | 0.223246 | 0.006242 | 0.009544 | not_passed |
| P03 | 4399 | 0.584451 | 0.241988 | 0.007356 | 0.010912 | not_passed |
| P04 | 4312 | 0.666512 | 0.365705 | 0.012499 | 0.012327 | not_passed |
| P05 | 220 | 0.590909 | 0.288755 | 0.030447 | 0.052863 | not_passed |
| P06-A | 208 | 0.634615 | 0.307519 | 0.030283 | 0.022339 | not_passed |
| P06-B | 567 | 0.559083 | 0.142027 | 0.018246 | 0.018965 | not_passed |
| P06-C | 567 | 0.592593 | 0.242884 | 0.020477 | 0.057634 | not_passed |
| P07 | 2399 | 0.644435 | 0.401039 | 0.030255 | 0.017839 | not_passed |
| P08 | 2625 | 0.579048 | 0.221504 | 0.002657 | 0.011898 | not_passed |
| P12 | 1856 | 0.547953 | 0.105820 | 0.007706 | 0.008031 | not_passed |
| P10-A | 376 | 0.000000 | — | 0.007109 | 0.000000 | not_passed |
| P10-B | 144 | 0.548611 | 0.013829 | 0.001186 | 0.008768 | not_passed |

P06-Bの学習試合再抽出100回の平均損失差 0.018660、全100回で正。平均符号一致率 0.715。

合成負対照β=0の損失差−0.000149、正対照β=1の差−0.092030。実データの履歴交換に基づく負対照は未確立。 Mの分布、符号、分位点は momentum_distribution_final.csv、対応予測は momentum_estimates_final.csv.gz。

| domain | analysis | status |
| --- | --- | --- |
| score | P01/P02/P03/P06/P07/P08/P11/P12 | evaluated with stated conditions |
| reach | P05 | evaluated |
| strikeout | P05/P06-B secondary | evaluated |
| batter behavior | P04/P10-A | evaluated; P10 retrospective |
| pitcher behavior | P10-B and secondary | limited retrospective support |
| decision | eligible choice set unavailable | descriptive only |

正式な統合指標の採用は保留。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。

# 持続性

| estimand | comparisons | improved | min_h | max_h |
| --- | --- | --- | --- | --- |
| cumulative_lead_maintenance | 8 | 0 | 1 | 8 |
| individual_existing | 96 | 0 | 1 | 10 |
| individual_scoring_confirmed_D2 | 50 | 0 | 1 | 10 |

固定起点154仕様の補正後改善0。1〜5PA主範囲、6〜10PA補助範囲。Yは個別結果と累積結果に分離。共通h5/h10 cohortの感度88仕様は common_cohort_persistence_final.csv。

| id | scope | split | n |
| --- | --- | --- | --- |
| P01 | common_h5 | train | 26243 |
| P01 | common_h5 | validation | 5615 |
| P01 | common_h10 | train | 22555 |
| P01 | common_h10 | validation | 4832 |
| P04 | common_h5 | train | 18609 |
| P04 | common_h5 | validation | 3938 |
| P04 | common_h10 | train | 15722 |
| P04 | common_h10 | validation | 3328 |
| P05 | common_h5 | train | 478 |
| P05 | common_h5 | validation | 101 |
| P05 | common_h10 | train | 56 |
| P05 | common_h10 | validation | 17 |
| P06-B | common_h5 | train | 492 |
| P06-B | common_h5 | validation | 124 |
| P06-B | common_h10 | train | 34 |
| P06-B | common_h10 | validation | 2 |
| P07 | common_h5 | train | 7925 |
| P07 | common_h5 | validation | 984 |

| id | n | axis | lag1_pearson | lag1_spearman | overlapping_history_possible |
| --- | --- | --- | --- | --- | --- |
| P01 | 5333 | same_game_team_origin | 0.035831 | 0.053372 | False |
| P02 | 3671 | same_game_team_origin | 0.028242 | 0.035879 | False |
| P03 | 3671 | same_game_team_origin | 0.067200 | 0.078269 | False |
| P04 | 3584 | same_game_team_origin | 0.026621 | 0.053177 | False |
| P05 | 8 | same_game_team_origin | -0.184170 | -0.285714 | False |
| P06-A | 3 | same_game_team_origin | 0.715179 | 0.500000 | False |
| P06-B | 285 | same_game_team_origin | -0.009125 | 0.068447 | False |
| P06-C | 285 | same_game_team_origin | 0.084740 | 0.036720 | False |
| P07 | 1907 | pitcher_appearance | 0.674257 | 0.704793 | True |
| P08 | 1928 | same_game_team_origin | 0.044089 | 0.299374 | False |
| P12 | 1184 | same_game_team_origin | 0.044111 | 0.129693 | False |

更新型は半イニング・登板・登板間の時間順を維持する。相関には重複履歴の機械的依存があるため、継続時間・減衰・反転・半減期の確定は保留。全投球の更新型Mおよび全仮説の登板間評価は未実施。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。

# 既存結果との比較

| domain | conclusion | n |
| --- | --- | --- |
| batter_behavior | lower_loss | 2 |
| batter_behavior | not_confirmed | 16 |
| pitcher_behavior | not_confirmed | 18 |
| reach | not_confirmed | 18 |
| score | not_confirmed | 18 |
| strikeout | not_confirmed | 18 |

R2の得点・出塁・三振の主要54比較は改善0。打者行動18比較中2改善、投手行動18比較では改善0。今回P07の登板間履歴による予測改善は独立最終試合で未確認。P12の悪化は履歴の一律追加の難しさを示す。Fの36仮説の再実行やK-R3-0の原資料との直接比較は未実施。J/K/R2でのPA・投球の結果との対象・時点の違いを考慮。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。

# データ監査

| 分割 | 試合 | 投手（区分内） | 登板 | 半イニング | 完了PA | 実投球 |
|---|---:|---:|---:|---:|---:|---:|
| 学習 | 1705 | 780 | 14450 | 30308 | 128988 | 500792 |
| 検証 | 364 | 541 | 3127 | 6490 | 27567 | 107658 |
| 合計 | 2069 | 834 | 17577 | 36798 | 156555 | 608450 |

元再構築は703144イベント、Statcast照合608157投球、未照合293投球（0.0482%）、状態確定不能5595イベント、引継ぎ走者情報不明269件。未照合はイベントID・試合・投手・イニング別明細に保持。P04の除外感度は −0.002347（95% CI −0.031394〜0.026701）、P10-Aは +0.053766（−0.187436〜0.294967）。主結論は変わらなかった。完全に観測されていない引継ぎ走者の決着を断定しない。P05は厳密な解決結果が確認できる候補のみ。P09の厳密な次5PA比較は学習・検証双方で共通支持0。P11も符号二値の共通支持0。連続値の追加分析は学習1767・検証422。P10はB1を満たす同点化リスク集合だけを用いた事後的比較。

欠測は missingness_audit.csv、観測機会・支持域は cohort_counts.csv、pending_support_audit.csv、covariate_balance.csv、個別除外は各cohortのフラグ参照。投手の心理状態や監督の意図は観測されない。公式記録と研究上の時点別実測値は区別。

独立監査144成功、0失敗。旧成果540ハッシュ一致。通常205テストのうち189成功・16スキップ（旧出力リンク移動）。移動後の実体を指定して16件も再実行し全成功。合計205成功・0失敗。最終360内容使用0。旧リンクには変更を加えず新しい出力リンクのみ追加。


# 次工程への引継ぎ

B：条件付き完了。K-R3-4は条件付きで進行可能。P07の改善を独立確認候補として保持し、仮説P09/P11の検証不能を未観測値やゼロで置換しない。P10は公式BSを用いた事後比較。K-R3-4のベクトル候補には起点ID・S/H/Y・推定対象・欠測・支持域を保持。K-R3-5/6/7でモデル間・標本間安定性を再評価し、尺度の異なるMを直接足し合わせない。正式なM統合式・閾値・半減期・最終360の評価は未確定。

| item | status | impact | next_action |
| --- | --- | --- | --- |
| P09 | strict common support zero | post-first-PA exact state differs structurally | revisit estimand or collect more data |
| P11 | binary sign support zero | runs/RE24 redundancy | continuous exploratory result only |
| P10 | retrospective only | official BS depends on outcomes | prospective intervention risk set needed |
| decision | unavailable choice set | manager condition unavailable | descriptive only |
| stability | 100 draws only P06-B | other samples and windows not fully evaluated | repeat in later estimator research |
| persistence | partial updated time series | no all-pitch or all-appearance series | retain timing and missingness |
| prior comparison | F and R3-0 not newly verified | scope and unavailable materials | revisit with explicit definition |
| control | empirical history exchange unavailable | valid exchangeability not established | design matched negative controls |
| holdout | 360 games protected | validation reused | reserve final evaluation |
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。

## 成果物

新規10スクリプト・7テスト、研究資料10件および進捗メモ。出力内のCSV・圧縮CSV・JSON・116モデル・4図を保存。詳細はartifact_correspondence.csvおよびanalysis_run_manifest.json。Git development_15、HEAD/main 5cadfdd。既存コミット・過去成果・リモート保持。変更は未コミット。
