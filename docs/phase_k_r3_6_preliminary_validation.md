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
