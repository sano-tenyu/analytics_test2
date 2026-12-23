# K-R3-6 総合結果（B：条件付き完了）

工程の判定と実証的な指標採用を区別。

## 使用データ・前工程

固定2,069試合、703,144公式イベント、608,450実投球、156,555完了PA、408未完了at-bat区間、17,577登板。初期328試合は参照用、残る学習1377試合のうち共通適格起点がある1376・検証364試合。K-R3-3のP07は実際の無失点Y、既存登板履歴のモデル追加でLog Loss−0.005278、q=.038239。連続無失点単独効果は未確定。P12悪化、P09/P11支持域不足、P10回顧的比較。F〜K-R3-3の各結果メモを確認、K-R3-0の独立原資料は未確認。旧分析の結果は保持。

# 指標・データ監査

| metric | unit | range | perspective | available | definition |
| --- | --- | --- | --- | --- | --- |
| WE | probability | [0,1] | home probability, batting complement | before / after | Statcast source; original internal reference period unknown |
| WPA | probability difference | [-1,1] | home difference, batting sign | after | official bundle endpoints; runner-only bundle retained |
| RE | runs | >=0 | batting remaining runs | before / after | 24 base-out early reference; regulation; hypothetical continuation for walk-off |
| RE24 | runs | state/run dependent | batting then fielding sign reversal | after | runs + RE_after - RE_before; 3 outs zero |
| LI | dimensionless | >=0 | importance only | before | research approximation: mean absolute WPA for prior state, 30-observation shrinkage; not published LI |

| events | relevant_events | nonPA_bundles | completed | unmatched | unconfirmed | bundles | WPA_known | RE24_known | LI_known |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 703144 | 614033 | 408 | 156555 | 293 | 5595 | 156963 | 155963 | 149517 | 156963 |

| left | LI | RE | RE24 | WE | WPA | abs_RE24 | abs_WPA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LI | 1.000000 | 0.195498 | -0.039050 | -0.275098 | -0.021327 | 0.123944 | 0.618295 |
| RE | 0.195498 | 1.000000 | -0.094986 | 0.131379 | -0.071935 | 0.467511 | 0.266524 |
| RE24 | -0.039050 | -0.094986 | 1.000000 | 0.000794 | 0.820910 | 0.518209 | 0.354099 |
| WE | -0.275098 | 0.131379 | 0.000794 | 1.000000 | 0.008821 | 0.093807 | -0.139489 |
| WPA | -0.021327 | -0.071935 | 0.820910 | 0.008821 | 1.000000 | 0.428570 | 0.494645 |
| abs_RE24 | 0.123944 | 0.467511 | 0.518209 | 0.093807 | 0.428570 | 1.000000 | 0.667325 |
| abs_WPA | 0.618295 | 0.266524 | 0.354099 | -0.139489 | 0.494645 | 0.667325 | 1.000000 |

WPAとLIの関係は符号付き相関と絶対値相関を区別。LIは過去実績の状態別絶対WPA期待値を全体平均で除した近似。現在の結果は計算に入れない。WEはStatcast提供値のため内部参照期間を独立確認できない。REは通常回のbase/out参照、延長は欠測、サヨナラのRE_afterは仮想継続の状況価値で実際の残存得点とは別。打席途中走者イベントを公式イベント表に保持、投手交代は元イベントID/登板IDを保持。未照合293件、状態再現未確認5595件を記録。

相関の全局面・Spearman・VIF・相互情報量・状態内相関は metric_correlations.csv、dependence_vif_mi.csv、conditional_correlations.csv。
参照：MLB [WE](https://www.mlb.com/glossary/advanced-stats/win-expectancy)、[WPA](https://www.mlb.com/glossary/advanced-stats/win-probability-added)、FanGraphs [RE24](https://library.fangraphs.com/misc/re24/)、[LI](https://library.fangraphs.com/misc/li/)。
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

# 数学的検証

$$WPA_i=WE_i-WE_{i-1},\quad\sum WPA_i=WE_t-WE_0$$
$$RE24_i=R_i+RE_{i,after}-RE_{i,before},\quad\sum RE24_i=\sum R_i+RE_{end}-RE_{start}$$

同一チーム・同一定義・連続区間で成立。完全半回のRE24は得点−開始REに還元され、P11の重複と整合。跨ぐ半回ごとの参照値は独立に扱う。RE24は得点単位、WPAは勝利確率差、LIは無次元。非負重みなら同符号入力の方向維持、対称性、ゼロ保持。LI=0で正指数は0、γ=0は1。Zスコアだけは中心化によりゼロ/符号を変換。

| unit | intervals | WPA_contiguous | RE_contiguous |
| --- | --- | --- | --- |
| game | 2069 | 171 | 0 |
| half | 36797 | 31696 | 31637 |

最大誤差 WPA 3.4416913763379853e-15、RE 1.7763568394002505e-15。欠測や不連続区間は判定対象外。仮想A/Bの累積WPAは同じ、直近値とρ=.5の和は異なる。正負合計もA/Bでは同じで順序を識別できない場合がある。

| case | first | second | sum | positive | negative | rho05 |
| --- | --- | --- | --- | --- | --- | --- |
| A | -0.050000 | 0.150000 | 0.100000 | 0.150000 | 0.050000 | 0.125000 |
| B | 0.150000 | -0.050000 | 0.100000 | 0.150000 | 0.050000 | 0.025000 |

| beta | difference | ci_low | ci_high | p_value |
| --- | --- | --- | --- | --- |
| 0 | 0.000118 | -0.000145 | 0.000377 | 0.397624 |
| 1 | -0.068085 | -0.079074 | -0.056682 | 0.000000 |

実データの共通状態例は similar_state_different_history.csv。合成対照は負/正の真値を既知とする。実MLB履歴交換の妥当性未確立。
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

# 尺度調整

| method | metric | scale | mean | sign_changed | zero_changed | std | q99 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| N01 | WPA | 1.000000 | -0.000720 | 0 | 0 | 0.054897 | 0.206000 |
| N01 | RE24 | 1.000000 | -0.031214 | 0 | 0 | 0.468935 | 1.760618 |
| N02 | WPA | 0.055528 | -0.000720 | 0 | 0 | 0.988647 | 3.709871 |
| N02 | RE24 | 0.465273 | -0.031214 | 0 | 0 | 1.007871 | 3.784055 |
| N03 | WPA | 0.055528 | -0.000720 | 5524 | 5522 | 0.988647 | 3.722844 |
| N03 | RE24 | 0.465273 | -0.031214 | 177 | 18 | 1.007871 | 3.851142 |
| N04 | WPA | 0.055532 | -0.000720 | 0 | 0 | 0.988563 | 3.709559 |
| N04 | RE24 | 0.466319 | -0.031214 | 0 | 0 | 1.005611 | 3.775568 |
| N05 | WPA | 0.852000 | -0.000720 | 0 | 0 | 0.064433 | 0.241784 |
| N05 | RE24 | 3.438511 | -0.031214 | 0 | 0 | 0.136377 | 0.512029 |
| N06 | WPA | 0.028910 | -0.000720 | 0 | 0 | 1.898877 | 7.125487 |
| N06 | RE24 | 0.357574 | -0.031214 | 0 | 0 | 1.311434 | 4.923783 |

N02を主要仕様とした。N01は単位が異なり重みの意味が不均衡、N03は符号・ゼロ変更、N04はN02と近い、N05は外れ値依存、N06はIQR/1.349で頑健だが分布幅の差が残る。学習初期の前半/後半の尺度は normalization_window_stability.csv。予備予測はN01,N03,N04,N05,N06対B0と基準B4を比較。

| model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- |
| B4 | 0.000011 | -0.000113 | 0.000167 | 1.000000 | unconfirmed |
| N01 | -0.000006 | -0.000164 | 0.000193 | 0.982337 | unconfirmed |
| N03 | 0.000042 | -0.000074 | 0.000191 | 0.982337 | unconfirmed |
| N04 | 0.000006 | -0.000131 | 0.000180 | 0.982337 | unconfirmed |
| N05 | 0.000010 | -0.000134 | 0.000189 | 0.982337 | unconfirmed |
| N06 | 0.000016 | -0.000094 | 0.000154 | 0.982337 | unconfirmed |
| B4 | -0.000184 | -0.000293 | -0.000063 | 0.031819 | improved |
| B4 | -0.000110 | -0.000197 | -0.000032 | 0.080769 | unconfirmed |
| B4 | -0.000013 | -0.000074 | 0.000051 | 0.818576 | unconfirmed |
| B4 | 0.000015 | -0.000065 | 0.000100 | 0.818576 | unconfirmed |
| B4 | 0.000021 | -0.000009 | 0.000053 | 0.630987 | unconfirmed |
| B4 | 0.000087 | 0.000051 | 0.000124 | 0.000308 | worse |
| B4 | 0.000042 | -0.000003 | 0.000082 | 0.295997 | unconfirmed |
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

# 重み・LI・状態依存

| domain | alpha | beta | fixed_cv_loss | theta0 | theta_U | theta_RE | sigmoid_cv_loss |
| --- | --- | --- | --- | --- | --- | --- | --- |
| batter_action | 0.000000 | 1.000000 | 0.629421 | 0.000000 | 0.000000 | 0.000000 | 0.629474 |
| pitcher_action | 1.000000 | 0.000000 | 3.876276 | 0.000000 | 1.000000 | 0.000000 | 3.876215 |
| reach | 0.500000 | 0.500000 | 0.593733 | 0.000000 | 0.000000 | -1.000000 | 0.593731 |
| score | 0.000000 | 1.000000 | 0.212683 | 0.000000 | 0.000000 | 0.000000 | 0.212702 |
| strikeout | 0.500000 | 0.500000 | 0.520993 | 0.000000 | 1.000000 | 0.000000 | 0.520974 |

| split | formula | n | mean_abs | q99_abs | rank_WPA | rank_RE24 | sign_change_vs_equal |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | F03-B | 26114 | 0.618668 | 3.234768 | 0.985774 | 0.888909 | 0.000804 |
| validation | F03-C | 26114 | 0.660580 | 3.276507 | 0.947939 | 0.943679 | 0.000000 |
| validation | F03-D | 26114 | 0.702785 | 3.479247 | 0.901275 | 0.978740 | 0.000881 |
| validation | F04-B | 26114 | 0.691706 | 3.620018 | 0.955305 | 0.931167 | 0.000191 |
| validation | F04-C | 26114 | 0.631881 | 3.463513 | 0.985520 | 0.884165 | 0.000115 |
| validation | F04-D | 26114 | 0.662970 | 3.884570 | 0.987344 | 0.872894 | 0.000000 |
| validation | F04-E | 26114 | 0.678461 | 4.421930 | 0.989866 | 0.848129 | 0.000115 |
| validation | F05-A | 26114 | 0.690657 | 3.958903 | 0.975134 | 0.893929 | 0.000881 |
| validation | F05-B | 26114 | 0.684560 | 4.156903 | 0.976711 | 0.885819 | 0.001225 |
| validation | F05-C | 26114 | 0.675331 | 3.902359 | 0.980891 | 0.880683 | 0.000536 |
| validation | F04-clip | 26114 | 0.662355 | 3.884021 | 0.987344 | 0.872899 | 0.000000 |
| validation | F04-floor | 26114 | 0.661775 | 3.553013 | 0.973532 | 0.910834 | 0.000000 |
| validation | W06-2 | 26114 | 1.136762 | 13.445540 | 0.982781 | 0.809420 | 0.000000 |
| validation | W05 | 26114 | 0.669378 | 4.235166 | 0.989748 | 0.852049 | 0.000000 |

高LIにWPAを乗じると局面重要度を再強調する。検証における|WPA|/LI相関0.618、|RE24|/LI相関0.124。LI平方の裾拡大が大きい。F04-CはRE面のみの加重で解釈しやすい。低LIを完全消去する問題は床加重または分離型で検討。

| model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- |
| B2 | 0.000015 | -0.000067 | 0.000104 | 0.935181 | unconfirmed |
| B3 | 0.000046 | -0.000130 | 0.000260 | 0.862566 | unconfirmed |
| B4 | 0.000011 | -0.000113 | 0.000167 | 1.000000 | unconfirmed |
| B5 | 0.000041 | -0.000069 | 0.000176 | 0.759403 | unconfirmed |
| B6 | 0.000057 | -0.000047 | 0.000181 | 0.610088 | unconfirmed |
| B7 | 0.000096 | -0.000115 | 0.000378 | 0.705647 | unconfirmed |
| B8 | 0.000133 | -0.000160 | 0.000483 | 0.615904 | unconfirmed |
| F03-B | 0.000031 | -0.000078 | 0.000159 | 0.982337 | unconfirmed |
| F03-D | 0.000017 | -0.000139 | 0.000214 | 0.982337 | unconfirmed |
| F04-B | 0.000026 | -0.000077 | 0.000147 | 0.982337 | unconfirmed |
| F04-D | 0.000056 | -0.000032 | 0.000153 | 0.982337 | unconfirmed |
| F04-E | 0.000005 | -0.000073 | 0.000088 | 0.982337 | unconfirmed |
| F04-floor | 0.000017 | -0.000088 | 0.000143 | 0.982337 | unconfirmed |
| F04-clip | 0.000046 | -0.000050 | 0.000160 | 0.982337 | unconfirmed |
| F05-B | -0.000018 | -0.000111 | 0.000071 | 0.982337 | unconfirmed |
| F05-B2 | 0.000014 | -0.000065 | 0.000102 | 0.982337 | unconfirmed |
| W05 | -0.000003 | -0.000078 | 0.000084 | 0.982337 | unconfirmed |
| W06-0.25 | 0.000025 | -0.000074 | 0.000151 | 0.982337 | unconfirmed |
| W06-1 | 0.000003 | -0.000062 | 0.000072 | 0.982337 | unconfirmed |
| W06-1.5 | 0.000029 | -0.000003 | 0.000065 | 0.982337 | unconfirmed |
| W06-2 | -0.000009 | -0.000034 | 0.000012 | 0.982337 | unconfirmed |
| LI-independent | 0.000123 | -0.000130 | 0.000440 | 0.982337 | unconfirmed |
| LI-interactions | 0.000099 | -0.000164 | 0.000439 | 0.982337 | unconfirmed |
| F03-F | 0.000046 | -0.000130 | 0.000260 | 0.982337 | unconfirmed |
| F05-est | 0.000056 | -0.000032 | 0.000153 | 0.982337 | unconfirmed |
| B4 | -0.000184 | -0.000293 | -0.000063 | 0.031819 | improved |
| B7 | -0.000084 | -0.000249 | 0.000121 | 0.818576 | unconfirmed |
| B4 | -0.000110 | -0.000197 | -0.000032 | 0.080769 | unconfirmed |
| B7 | -0.000038 | -0.000081 | 0.000000 | 0.295997 | unconfirmed |
| B4 | -0.000013 | -0.000074 | 0.000051 | 0.818576 | unconfirmed |
| B7 | -0.000020 | -0.000084 | 0.000046 | 0.818576 | unconfirmed |
| B4 | 0.000015 | -0.000065 | 0.000100 | 0.818576 | unconfirmed |
| B7 | 0.000007 | -0.000031 | 0.000040 | 0.818576 | unconfirmed |
| B4 | 0.000021 | -0.000009 | 0.000053 | 0.630987 | unconfirmed |
| B7 | 0.000057 | -0.000102 | 0.000209 | 0.818576 | unconfirmed |
| B4 | 0.000087 | 0.000051 | 0.000124 | 0.000308 | worse |
| B7 | 0.000235 | 0.000065 | 0.000420 | 0.105031 | unconfirmed |
| B4 | 0.000042 | -0.000003 | 0.000082 | 0.295997 | unconfirmed |
| B7 | 0.000012 | -0.000135 | 0.000159 | 0.930896 | unconfirmed |
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

# 予備予測

| domain | target | train | validation | train_games | validation_games |
| --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | 61843 | 17037 | 1376 | 364 |
| reach | J_Y_reach_1 | 61854 | 17041 | 1376 | 364 |
| strikeout | J_Y_strikeout_1 | 61854 | 17041 | 1376 | 364 |
| batter_action | Y_first_pitch_swing | 61854 | 17041 | 1376 | 364 |
| pitcher_action | Y_avg_velocity | 61796 | 17041 | 1376 | 364 |
| runs | J_Y_runs_1 | 61843 | 17037 | 1376 | 364 |

| comparison_family | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| ablation | 0 | 108 | 0 |
| count_ablation | 2 | 14 | 3 |
| count_primary | 4 | 18 | 0 |
| count_sensitivity | 2 | 0 | 0 |
| horizon | 1 | 39 | 2 |
| primary | 0 | 109 | 1 |
| sensitivity | 0 | 52 | 0 |

| domain | unconfirmed | worse |
| --- | --- | --- |
| batter_action | 22 | 0 |
| pitcher_action | 22 | 0 |
| reach | 22 | 0 |
| score | 21 | 1 |
| strikeout | 22 | 0 |

主要5領域において、単純な複合履歴の安定した改善は確認されなかった。補助得点数では既存履歴B1・B9・前向き残差B10に改善候補あり。B9の既存履歴に対する増分はB9 vs B1。h3の得点確率のB4改善とh9悪化があり、持続性とは解釈しない。

| domain | target | family | baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | hist | B0 | B9 | 0.000378 | 0.000191 | 0.000593 | 0.041749 | worse |
| runs | J_Y_runs_1 | linear | B0 | B1 | -0.009129 | -0.012345 | -0.005971 | 0.000000 | improved |
| runs | J_Y_runs_1 | linear | B0 | B8 | -0.002808 | -0.004734 | -0.000642 | 0.026220 | improved |
| runs | J_Y_runs_1 | linear | B0 | B9 | -0.009996 | -0.013164 | -0.006911 | 0.000000 | improved |
| runs | J_Y_runs_1 | linear | B0 | B10 | -0.004615 | -0.006439 | -0.002843 | 0.000002 | improved |
| runs | J_Y_runs_1 | linear | B0 | F08 | -0.001781 | -0.003082 | -0.000343 | 0.010116 | improved |
| runs | J_Y_runs_1 | linear | B0 | F12 | -0.004293 | -0.006249 | -0.002191 | 0.000031 | improved |
| runs | J_Y_runs_1 | linear | B4 | B5 | 0.000312 | 0.000088 | 0.000536 | 0.039199 | worse |
| runs | J_Y_runs_1 | linear | B5 | B6 | 0.000262 | 0.000057 | 0.000474 | 0.048172 | worse |
| runs | J_Y_runs_1 | linear | B1 | B4 | 0.007746 | 0.004531 | 0.010963 | 0.000048 | worse |
| runs | J_Y_runs_1 | linear | B1 | B9 | -0.000867 | -0.001603 | -0.000265 | 0.044081 | improved |
| runs | J_Y_runs_1 | linear | B4 | F12 | -0.002911 | -0.004308 | -0.001574 | 0.000216 | improved |
| score | J_Y_score_3 | linear | B0 | B4 | -0.000184 | -0.000293 | -0.000063 | 0.031819 | improved |
| strikeout | J_Y_strikeout_6 | linear | B0 | B4 | 0.000093 | 0.000040 | 0.000150 | 0.031819 | worse |
| score | J_Y_score_9 | linear | B0 | B4 | 0.000087 | 0.000051 | 0.000124 | 0.000308 | worse |

意思決定は公式イベント種別件数の記述のみ。次個人登板はP07実失点0との比較、同日順序不明は除外。

| history | target | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| previous_half | J_Y_score_1 | 58923 | 16226 | 0.204471 | 0.204516 | 0.000045 | -0.000222 | 0.000014 | 0.000076 | 0.004404 | 364 |
| previous_appearance | J_Y_score_1 | 14794 | 4048 | 0.204352 | 0.204528 | 0.000176 | -0.000862 | 0.000006 | 0.000330 | 0.047440 | 318 |

| history | target | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prior personal appearance | P07 actual observed zero runs | 4761 | 1328 | 0.602414 | 0.602355 | -0.000059 | 0.000098 | -0.000375 | 0.000253 | 0.704566 | 398 |

| window | train | validation | sign_agreement | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| full | 61843 | 17037 | 1.000000 | 0.209128 | 0.209139 | 0.000011 | -0.000052 | -0.000113 | 0.000167 | 0.880389 | 364 |
| first_two_thirds | 41637 | 17037 | 0.790397 | 0.209695 | 0.209796 | 0.000101 | -0.000482 | -0.000058 | 0.000274 | 0.237522 | 364 |
| last_two_thirds | 41516 | 17037 | 0.725656 | 0.209398 | 0.209508 | 0.000109 | -0.000523 | -0.000069 | 0.000303 | 0.266617 | 364 |

12回試合単位学習再抽出は代表得点B4に限定。予測点のM_old, M_new, M_incrementalは paired_predictions.csv.gz、校正・性能は prediction_performance.csv。
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

# アブレーション

主要B2〜B8の段階追加、B1/B9比較は ablation_final.csv。固定式要素除去では混合係数やLI関数の規則を保って対応する項を取り除き、予測モデルは同じ共通集団で再学習。

| baseline | model | mode | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B6 | fixed_remove_WPA | fixed formula parameters; prediction model refitted | 0.209184 | 0.209203 | 0.000018 | -0.000087 | -0.000102 | 0.000115 | 0.737463 | 364 | 0.860374 |
| B6 | fixed_remove_RE24 | fixed formula parameters; prediction model refitted | 0.209184 | 0.209126 | -0.000058 | 0.000277 | -0.000163 | 0.000033 | 0.251108 | 364 | 0.351552 |
| B6 | fixed_remove_LI | fixed formula parameters; prediction model refitted | 0.209184 | 0.209184 | -0.000000 | 0.000000 | -0.000058 | 0.000067 | 0.999881 | 364 | 0.999881 |
| B6 | fixed_remove_WE | fixed formula parameters; prediction model refitted | 0.209184 | 0.209157 | -0.000028 | 0.000133 | -0.000059 | -0.000002 | 0.068427 | 364 | 0.119748 |
| B6 | fixed_remove_RE | fixed formula parameters; prediction model refitted | 0.209184 | 0.209135 | -0.000050 | 0.000238 | -0.000086 | -0.000011 | 0.009467 | 364 | 0.022089 |
| B11 | B4 | current-state-only comparator | 0.208719 | 0.209139 | 0.000420 | -0.002010 | 0.000119 | 0.000759 | 0.006391 | 364 | 0.022089 |
| B11 | B6 | current-state-only comparator | 0.208719 | 0.209184 | 0.000465 | -0.002229 | 0.000176 | 0.000788 | 0.001780 | 364 | 0.012462 |

B11との比較では現在状態変換の表現力が重要。WE/RE/LIの状態そのものを未来結果の予測に利用することと、過去の変化量を利用することを区別。連続最適化による全要素再推定は未実施。
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

# K-R3-7への引継ぎ

**B：条件付き完了。** 中心候補：F01、F02を基準にF03-C（N02、等重み）、F07分離型を保持。F04-C及びF06/F08は対照候補。

$$F_t=\rho F_{t-1}+C_t$$
$$C_t=w(LI_t)[\alpha(WE_{t-1},RE_{t-1})w_t+\beta(WE_{t-1},RE_{t-1})r_t]$$

候補式の各要素を同じ起点・単位で評価した。正式なρ、閾値、開始・終了、Mの採用は未決定。K-R3-7で時間構造を比較し、単独・分離型も残す。

| id | classification | reason |
| --- | --- | --- |
| F01 | A | 勝利確率の差・基準候補。連続全体の和は望遠和。 |
| F02 | A | 得点価値・基準候補。半回全体の和は得点と開始REに還元。 |
| F03 | A | N02等重みを比較の中心候補。固定起点h3の改善候補、他hで一貫性なし。 |
| F04 | B | RE側のみLI、平方根/床/上限を比較候補、LI二重評価の可能性。 |
| F05 | C | WE/RE条件加重の独自の価値が確立していない。状態のみB11と比較必要。 |
| F06 | B | 固定ρのみ比較、正式減衰率未推定。 |
| F07 | A | 勝利・得点面の情報を保持するため、分離型を主要比較候補に維持。 |
| F08 | B | 正負が相殺されない表現、正式非対称推定は後続。 |
| F09 | E | イベント起点は設計のみ。 |
| F10 | E | 状態遷移は設計のみ。 |
| F11 | E | 潜在状態は発展設計のみ。 |
| F12 | B | 前向き生成した出塁残差を限定比較、他Yの残差は未実施。 |

| item | constraint | handoff |
| --- | --- | --- |
| WE provenance | Statcast internal training horizon opaque | retain provider limitation, sensitivity excluding WE/WPA in later work |
| LI | empirical pre-play approximation | not general LI; do not claim unique leverage signal |
| reference | fixed 20% early period (328 games); 1376 fit games / 1377 later games, 1705 available | later fold-specific reference and expansion sensitivity |
| coverage | strict event and residual history common cohort | report missing observations; do not impute unavailable Y |
| horizon | one h3 improvement and distant worsening | no persistent effect established |
| stability | 12 train bootstrap for representative score only | other domains and more samples needed |
| decision | choice set unavailable | description only |
| weights | finite grid, no unconstrained fit or multi-domain common loss | exploratory alternatives later |
| ablation | fixed formula removal + predictor refit, no continuous reoptimization | separate parameter re-estimation in later phase |
| time | future half and personal appearance limited; fixed rho only | K-R3-7 |
| controls | synthetic valid; empirical history permutation not established | do not use invalid exchanges |
| prior research | K-R3-0 standalone source not located | retain citations and prior notes |
| final evaluation | 360 preserved | L only |
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

## 監査・成果物

214テスト成功（通常198、旧リンク移転による16スキップを移転先で再実行し成功）。独立監査144成功、0失敗。旧116モデルのSHA一致・入力5ファイル一致。最終360内容使用0。main・他ブランチ変更なし。作業は未コミット。研究定義と従来式を維持。
