# 予備検証

| split | bundles | games | complete_pa | unknown_C | prefix_known | common5 | common20 | time5 | first_origin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 104311 | 1377 | 104045 | 5349 | 34537 | 78363 | 32681 | 78359 | 103986 |
| validation | 27648 | 364 | 27567 | 1534 | 9231 | 20748 | 8975 | 20748 | 27534 |

| domain | target | train | validation | train_games | validation_games |
| --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | 62433 | 17236 | 1376 | 364 |
| reach | J_Y_reach_1 | 62444 | 17240 | 1376 | 364 |
| strikeout | J_Y_strikeout_1 | 62444 | 17240 | 1376 | 364 |
| batter_action | Y_first_pitch_swing | 62444 | 17240 | 1376 | 364 |
| pitcher_action | Y_avg_velocity | 62386 | 17240 | 1376 | 364 |
| runs | J_Y_runs_1 | 62433 | 17236 | 1376 | 364 |

| comparison_family | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| ablation | 0 | 142 | 0 |
| count_ablation | 6 | 20 | 0 |
| count_primary | 7 | 21 | 0 |
| cumulative | 0 | 6 | 0 |
| h10_common | 0 | 11 | 1 |
| h1_5 | 0 | 60 | 0 |
| h6_10 | 1 | 55 | 4 |
| primary | 0 | 140 | 0 |
| same20 | 0 | 10 | 2 |
| sensitivity | 0 | 43 | 0 |
| time_common | 0 | 12 | 0 |

| domain | unconfirmed |
| --- | --- |
| batter_action | 28 |
| pitcher_action | 28 |
| reach | 28 |
| score | 28 |
| strikeout | 28 |

| domain | target | family | baseline | model | comparison_family | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| runs | J_Y_runs_1 | linear | B0 | B1 | count_primary | -0.008954 | -0.012188 | -0.005706 | 0.000001 | improved |
| runs | J_Y_runs_1 | linear | B0 | B9 | count_primary | -0.002719 | -0.004150 | -0.001360 | 0.001095 | improved |
| runs | J_Y_runs_1 | linear | B0 | B10 | count_primary | -0.001516 | -0.002422 | -0.000628 | 0.005521 | improved |
| runs | J_Y_runs_1 | linear | B0 | B11 | count_primary | -0.002577 | -0.003782 | -0.001342 | 0.000576 | improved |
| runs | J_Y_runs_1 | linear | B0 | B12 | count_primary | -0.009162 | -0.012361 | -0.005985 | 0.000001 | improved |
| runs | J_Y_runs_1 | linear | B0 | B14 | count_primary | -0.001689 | -0.002700 | -0.000546 | 0.008071 | improved |
| runs | J_Y_runs_1 | linear | B0 | B15 | count_primary | -0.003014 | -0.004757 | -0.001170 | 0.003184 | improved |
| runs | J_Y_runs_1 | linear | B5 | B9 | count_ablation | -0.001928 | -0.002729 | -0.001122 | 0.000077 | improved |
| runs | J_Y_runs_1 | linear | B5 | B10 | count_ablation | -0.000726 | -0.001305 | -0.000246 | 0.048265 | improved |
| runs | J_Y_runs_1 | linear | B5 | B11 | count_ablation | -0.001787 | -0.002470 | -0.001056 | 0.000009 | improved |
| runs | J_Y_runs_1 | linear | B8 | B15 | count_ablation | -0.001869 | -0.003188 | -0.000604 | 0.043932 | improved |
| runs | J_Y_runs_1 | hist | B5 | B9 | count_ablation | -0.000744 | -0.001309 | -0.000212 | 0.048265 | improved |
| runs | J_Y_runs_1 | hist | B5 | B11 | count_ablation | -0.000735 | -0.001294 | -0.000126 | 0.048265 | improved |
| reach | J_Y_reach_6 | linear | B1 | B12 | h6_10 | 0.000091 | 0.000038 | 0.000141 | 0.011351 | worse |
| strikeout | J_Y_strikeout_6 | linear | B0 | B5 | h6_10 | 0.000066 | 0.000029 | 0.000106 | 0.014992 | worse |
| strikeout | J_Y_strikeout_6 | linear | B0 | B8 | h6_10 | 0.000112 | 0.000045 | 0.000184 | 0.016123 | worse |
| strikeout | J_Y_strikeout_6 | linear | B1 | B12 | h6_10 | 0.000132 | 0.000079 | 0.000186 | 0.000046 | worse |
| score | J_Y_score_10 | linear | B1 | B12 | h6_10 | -0.000090 | -0.000131 | -0.000055 | 0.000381 | improved |
| strikeout | J_Y_strikeout_3 | linear | B0 | B5 | h10_common | 0.000065 | 0.000033 | 0.000100 | 0.003038 | worse |
| reach | J_Y_reach_1 | linear | B0 | lags20 | same20 | 0.001400 | 0.000695 | 0.002114 | 0.000957 | worse |
| reach | J_Y_reach_1 | linear | exp20 | lags20 | same20 | 0.001303 | 0.000625 | 0.001969 | 0.000957 | worse |

| history | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prior 1 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922943 | 0.000211 | -0.000036 | -0.000759 | 0.001116 | 0.671781 | 364 | 0.895708 | unconfirmed |
| prior 3 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922400 | -0.000331 | 0.000056 | -0.001003 | 0.000345 | 0.353628 | 364 | 0.895708 | unconfirmed |
| prior 5 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922617 | -0.000115 | 0.000019 | -0.000468 | 0.000196 | 0.523978 | 364 | 0.895708 | unconfirmed |
| prior 10 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922738 | 0.000006 | -0.000001 | -0.000282 | 0.000299 | 0.968949 | 364 | 0.968949 | unconfirmed |

| spec | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| app_0.5 | 4613 | 1327 | 0.604996 | 0.605289 | 0.000293 | -0.000485 | 0.000059 | 0.000497 | 0.009427 | 397 | 0.047133 | worse |
| app_0.8 | 4613 | 1327 | 0.604996 | 0.604941 | -0.000055 | 0.000091 | -0.000311 | 0.000144 | 0.629066 | 397 | 0.629066 | unconfirmed |
| app_1 | 4613 | 1327 | 0.604996 | 0.604595 | -0.000401 | 0.000662 | -0.000909 | 0.000052 | 0.119401 | 397 | 0.199002 | unconfirmed |
| days_3 | 4613 | 1327 | 0.604996 | 0.604746 | -0.000250 | 0.000413 | -0.000884 | 0.000379 | 0.458970 | 397 | 0.573712 | unconfirmed |
| days_7 | 4613 | 1327 | 0.604996 | 0.604602 | -0.000394 | 0.000651 | -0.000893 | 0.000123 | 0.113189 | 397 | 0.199002 | unconfirmed |

意思決定は公式記録記述のみ。登板内は現投球球速、前1/3/5/10球投手WPA・カウント・球数・能力・役割調整、順序4の剰余で計算量削減。登板間P07観測実失点0、前登板C観測完備、投手cluster、同日次登板除外。打者個人履歴の代表得点比較は感度表。M_old/M_new/M_incrementalは paired_predictions / fixed_origin_predictions に保存。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
