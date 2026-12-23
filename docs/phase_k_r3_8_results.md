# K-R3-8 総合結果（B：条件付き完了）

K-R3-8、2026-12-24、development_18、HEAD/main 0fbbff0。定義「流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。」を維持。

| item | value |
| --- | --- |
| status | B |
| branch | development_18 |
| head | 0fbbff050ce9f21687e561c922d48c4a1e9f3375 |
| main | 0fbbff050ce9f21687e561c922d48c4a1e9f3375 |
| final360_content_reads | 0 |
| train_reference_games | 328 |
| train_post_reference | 1377 |
| validation_games | 364 |
| prediction_comparisons | 1151 |
| primary_comparisons | 190 |
| primary_improved | 2 |
| primary_worse | 2 |
| primary_unconfirmed | 186 |
| persistence_comparisons | 212 |
| full_pipeline_bootstrap | 100 |
| bootstrap_improve | 15 |
| independent_checks | 123 |
| audit_failed | 0 |
| tests_passed | 235 |
| tests_failed | 0 |
| protected_prior_files | 91 |

# 前工程監査

K-R3-6/7の封印済み成果とソースのハッシュを開始前後で照合。K-R3-7主要140比較改善0、持続性主60改善0、固定ρ再抽出100中43改善。初期328試合を固定RE/LI参照とし、その期間を予測学習へ入力しない。提供WE内部参照期間不明、LIは状態別過去絶対WPAの研究近似。K-R3-7の負時間5件・境界不確実性・意思決定適格集団なしを継承。

| domain | rho | relative_loss | shared_rho | half_life |
| --- | --- | --- | --- | --- |
| batter_action | 0.800000 | -0.000644 | 0.700000 | 3.106284 |
| pitcher_action | 0.980000 | -0.000021 | 0.700000 | 34.309618 |
| reach | 0.250000 | 0.000043 | 0.700000 | 0.500000 |
| score | 0.700000 | -0.000533 | 0.700000 | 1.943358 |
| strikeout | 1.000000 | -0.000177 | 0.700000 | inf |
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# データ監査

固定2,069試合、公式イベント703,144、実投球608,450、完了PA156,555、登板17,577。初期328試合は参照のみ。

| split | all_rows | games | completed | core | valid_origin | known_C | known_five | eligible | known_twenty | time_known |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 104311 | 1377 | 104045 | 83653 | 103986 | 98962 | 78363 | 62444 | 32681 | 78359 |
| validation | 27648 | 364 | 27567 | 22931 | 27534 | 26114 | 20748 | 17240 | 8975 | 20748 |

| domain | target | kind | train | validation | train_games | validation_games |
| --- | --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | binary | 62433 | 17236 | 1376 | 364 |
| reach | J_Y_reach_1 | binary | 62444 | 17240 | 1376 | 364 |
| strikeout | J_Y_strikeout_1 | binary | 62444 | 17240 | 1376 | 364 |
| batter_action | Y_first_pitch_swing | binary | 62444 | 17240 | 1376 | 364 |
| pitcher_action | Y_avg_velocity | continuous | 62386 | 17240 | 1376 | 364 |
| runs | J_Y_runs_1 | count | 62433 | 17236 | 1376 | 364 |
| score_half | Y_current_half_inning_score_flag | binary | 62444 | 17240 | 1376 | 364 |
| score_next_attack | Y_next_offensive_inning_score_flag | binary | 59415 | 16411 | 1376 | 364 |
| reach_count3 | reach_count3 | count | 61230 | 16910 | 1376 | 364 |
| K_count3 | K_count3 | count | 61230 | 16910 | 1376 | 364 |
| score_any5 | score_any5 | binary | 59379 | 16385 | 1376 | 364 |
| swing_rate | swing_rate | continuous | 62444 | 17240 | 1376 | 364 |
| chase_rate | chase_rate | continuous | 50924 | 14104 | 1376 | 364 |
| zone_swing_rate | zone_swing_rate | continuous | 58001 | 16031 | 1376 | 364 |
| whiff_rate | whiff_rate | continuous | 59492 | 16415 | 1376 | 364 |
| strike_rate | strike_rate | continuous | 62444 | 17240 | 1376 | 364 |
| FF_share | FF_share | continuous | 62386 | 17240 | 1376 | 364 |

Sはイニング・攻守・点差・得点・アウト・塁・WE/RE/LI・ID・球場・左右・役割・事前日能力・負荷・球数・BF。H5の非指標履歴を代表として保持、未来fold由来の可能性ある旧WPA/RE24履歴を除外。行動率は対応する実測分母>0、分母なしは欠測。選択可能な采配集団は未成立。missingness.csvに全列欠損。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# パラメータ推定

| domain | alpha | rho | relative_loss | shared_alpha | shared_rho | shared_relative_loss |
| --- | --- | --- | --- | --- | --- | --- |
| batter_action | 0.500000 | 0.800000 | -0.000711 | 0.250000 | 0.700000 | -0.000161 |
| pitcher_action | 1.000000 | 1.000000 | -0.000058 | 0.250000 | 0.700000 | -0.000161 |
| reach | 0.750000 | 0.500000 | 0.000005 | 0.250000 | 0.700000 | -0.000161 |
| score | 0.000000 | 0.500000 | -0.000588 | 0.250000 | 0.700000 | -0.000161 |
| strikeout | 0.750000 | 1.000000 | -0.000076 | 0.250000 | 0.700000 | -0.000161 |

| domain | selected_alpha_at_rho07 | selected_rho_at_alpha05 |
| --- | --- | --- |
| batter_action | 1.000000 | 0.800000 |
| pitcher_action | 1.000000 | 0.980000 |
| reach | 1.000000 | 0.000000 |
| score | 0.250000 | 0.500000 |
| strikeout | 0.000000 | 1.000000 |

| baseline | model | alpha | rho | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | bootstrap | boot_improvement | boot_worsening | MDE80 | relative_CI_low | relative_CI_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B00 | N08_cont20 | 0.000000 | 0.566990 | 24743 | 7180 | 0.212363 | 0.212641 | 0.000278 | -0.001309 | -0.000361 | 0.000873 | 0.373742 | 334 | 1000 | 0.175000 | 0.825000 | 0.000875 | -0.001702 | 0.004110 | 0.467178 | unconfirmed |
| N06_20 | N08_cont20 | 0.000000 | 0.566990 | 24743 | 7180 | 0.212520 | 0.212641 | 0.000121 | -0.000571 | -0.000133 | 0.000374 | 0.348765 | 334 | 1000 | 0.174000 | 0.826000 | 0.000363 | -0.000625 | 0.001762 | 0.467178 | unconfirmed |
| B00 | lags20 | 0.000000 | 0.566990 | 24743 | 7180 | 0.212363 | 0.213020 | 0.000657 | -0.003091 | -0.000521 | 0.001826 | 0.275564 | 334 | 1000 | 0.126000 | 0.874000 | 0.001687 | -0.002455 | 0.008600 | 0.467178 | unconfirmed |
| N06_20 | lags20 | 0.000000 | 0.566990 | 24743 | 7180 | 0.212520 | 0.213020 | 0.000500 | -0.002352 | -0.000578 | 0.001485 | 0.338305 | 334 | 1000 | 0.148000 | 0.852000 | 0.001463 | -0.002719 | 0.006987 | 0.467178 | unconfirmed |
| fixed20 | N06_20 | 0.000000 | 0.566990 | 24743 | 7180 | 0.212598 | 0.212520 | -0.000079 | 0.000370 | -0.000648 | 0.000428 | 0.777301 | 334 | 1000 | 0.579000 | 0.421000 | 0.000779 | -0.003048 | 0.002013 | 0.777301 | unconfirmed |

α/ρ選択は目的変数別・共通の相対損失。連続探索は3初期値＋境界、20PA限定。推定値は真の流れの持続率ではない。fold尺度はその学習部、既存固定早期RE/LIは全fold前に利用可能。parameter_cv.csv / continuous_joint_cv.csvで損失曲面を保存。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 統計的関連

| domain | h | adjustment | n | unadjusted | mean_Y | effect | ci_low | ci_high | p_value | clusters | MDE80 | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | 1 | SH | 17236 | 0.094600 | 0.078498 | 0.015544 | 0.007147 | 0.023941 | 0.000285 | 364 | 0.012004 | 0.002853 |
| score | 4 | SH | 16685 | 0.047700 | 0.087684 | 0.013157 | 0.002735 | 0.023578 | 0.013348 | 364 | 0.014899 | 0.044493 |
| score | 5 | SH | 16401 | 0.014745 | 0.089812 | 0.014873 | 0.003370 | 0.026376 | 0.011271 | 364 | 0.016444 | 0.044493 |

| family | adjustment | h | n | effect | ci_low | ci_high | p_value | F_residual_sd | F_original_sd | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear | S | 1 | 17236 | 0.000770 | -0.003481 | 0.005022 | 0.722464 | 0.804154 | 1.128492 | 0.722464 |
| linear | S | 2 | 17091 | 0.001137 | -0.003605 | 0.005879 | 0.638423 | 0.803027 | 1.128492 | 0.722464 |
| linear | S | 3 | 16905 | 0.004461 | -0.000498 | 0.009419 | 0.077860 | 0.801874 | 1.128492 | 0.194651 |
| linear | S | 4 | 16685 | 0.003856 | -0.001237 | 0.008950 | 0.137840 | 0.798021 | 1.128492 | 0.229734 |
| linear | S | 5 | 16401 | 0.005859 | 0.000568 | 0.011150 | 0.029970 | 0.797691 | 1.128492 | 0.149850 |
| linear | SH | 1 | 17236 | 0.015534 | 0.007139 | 0.023929 | 0.000287 | 0.392274 | 1.128492 | 0.001435 |
| linear | SH | 2 | 17091 | 0.006954 | -0.003342 | 0.017249 | 0.185590 | 0.391152 | 1.128492 | 0.231988 |
| linear | SH | 3 | 16905 | 0.006210 | -0.004722 | 0.017142 | 0.265567 | 0.388810 | 1.128492 | 0.265567 |
| linear | SH | 4 | 16685 | 0.013105 | 0.002688 | 0.023523 | 0.013675 | 0.385963 | 1.128492 | 0.022791 |
| linear | SH | 5 | 16401 | 0.014863 | 0.003350 | 0.026376 | 0.011396 | 0.383160 | 1.128492 | 0.022791 |
| hist | S | 1 | 17236 | -0.000533 | -0.004957 | 0.003891 | 0.813269 | 0.764343 | 1.128492 | 0.813269 |
| hist | S | 2 | 17091 | 0.000640 | -0.004433 | 0.005713 | 0.804817 | 0.762961 | 1.128492 | 0.813269 |
| hist | S | 3 | 16905 | 0.004093 | -0.001144 | 0.009331 | 0.125549 | 0.762205 | 1.128492 | 0.459733 |
| hist | S | 4 | 16685 | 0.002574 | -0.002760 | 0.007908 | 0.344251 | 0.758792 | 1.128492 | 0.573752 |
| hist | S | 5 | 16401 | 0.003753 | -0.001782 | 0.009287 | 0.183893 | 0.758252 | 1.128492 | 0.459733 |
| hist | SH | 1 | 17236 | 0.003282 | -0.006009 | 0.012574 | 0.488696 | 0.352857 | 1.128492 | 0.833020 |
| hist | SH | 2 | 17091 | 0.000055 | -0.011918 | 0.012027 | 0.992869 | 0.352153 | 1.128492 | 0.992869 |
| hist | SH | 3 | 16905 | 0.009923 | -0.002094 | 0.021940 | 0.105546 | 0.350346 | 1.128492 | 0.527730 |
| hist | SH | 4 | 16685 | 0.004207 | -0.008013 | 0.016427 | 0.499812 | 0.347393 | 1.128492 | 0.833020 |
| hist | SH | 5 | 16401 | 0.001628 | -0.011258 | 0.014514 | 0.804384 | 0.345214 | 1.128492 | 0.992869 |

| analysis | strata | effect | ci_low | ci_high | p_value | n | clusters |
| --- | --- | --- | --- | --- | --- | --- | --- |
| positive vs nonpositive F; exact coarse current state | 200 | 0.003208 | -0.007002 | 0.013418 | 0.538044 | 10262 | 363 |

S/SHに対する学習側条件付き期待値で残差化した検証集団の確率/連続値差。学習F1SDを尺度に使用。SHの得点関連は残差F分散・モデル仕様への感度に注意、因果効果や持続性とは別。粗い状態支持域は両split各群5件以上。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 予測性能結果

| comparison_family | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| ablation | 1 | 118 | 0 |
| additional_ablation | 3 | 81 | 4 |
| additional_primary | 5 | 427 | 2 |
| additional_supplementary | 2 | 62 | 0 |
| availability_sensitivity | 0 | 30 | 0 |
| primary | 2 | 186 | 2 |
| supplementary | 0 | 226 | 0 |

| domain | family | baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reach | linear | B06 | same5_W_R | -0.000063 | -0.000094 | -0.000036 | 0.001523 | improved |
| strikeout | linear | B00 | B06 | 0.000080 | 0.000034 | 0.000126 | 0.036768 | worse |
| batter_action | hist | B00 | B01 | -0.001233 | -0.001822 | -0.000654 | 0.006188 | improved |
| batter_action | hist | B00 | B16 | -0.001494 | -0.002074 | -0.000930 | 0.000085 | improved |
| pitcher_action | hist | B00 | B17 | 0.004461 | 0.002120 | 0.007251 | 0.033907 | worse |
| runs | linear | B00 | B01 | -0.010655 | -0.014101 | -0.007372 | 0.000000 | improved |
| runs | linear | B00 | B12 | -0.002507 | -0.003881 | -0.001235 | 0.007478 | improved |
| runs | linear | B00 | B14 | -0.002493 | -0.003659 | -0.001298 | 0.003630 | improved |
| runs | linear | B00 | B16 | -0.010829 | -0.014271 | -0.007557 | 0.000000 | improved |
| runs | linear | B01 | B07 | 0.009928 | 0.006730 | 0.013057 | 0.000000 | worse |
| runs | linear | B07 | B12 | -0.001780 | -0.002609 | -0.001062 | 0.000276 | improved |
| runs | linear | B07 | B14 | -0.001766 | -0.002421 | -0.001080 | 0.000013 | improved |
| runs | linear | B08 | B18 | -0.002095 | -0.003494 | -0.000687 | 0.045603 | improved |
| score_half | linear | B07 | B11 | 0.000246 | 0.000093 | 0.000404 | 0.028898 | worse |
| score_next_attack | linear | B04 | B07 | -0.000077 | -0.000120 | -0.000036 | 0.037100 | improved |
| score_next_attack | linear | B06 | B07 | -0.000118 | -0.000172 | -0.000065 | 0.002239 | improved |
| score_any5 | linear | B00 | B03 | -0.000188 | -0.000289 | -0.000089 | 0.018218 | improved |
| score_any5 | linear | B07 | B11 | 0.000227 | 0.000097 | 0.000355 | 0.018346 | worse |
| score_any5 | linear | B07 | B12 | 0.000117 | 0.000050 | 0.000183 | 0.018346 | worse |
| FF_share | hist | B01 | B16 | 0.000268 | 0.000137 | 0.000408 | 0.011975 | worse |
| FF_share | hist | B08 | B18 | 0.000197 | 0.000075 | 0.000326 | 0.037336 | worse |

| baseline | model | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | bootstrap | boot_improvement | boot_worsening | MDE80 | relative_CI_low | relative_CI_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_False_S | linear_False_SF | 62433 | 17236 | 0.209066 | 0.209092 | 0.000026 | -0.000122 | -0.000143 | 0.000180 | 0.757921 | 364 | 1000 | 0.377000 | 0.623000 | 0.000232 | -0.000686 | 0.000859 | 0.884241 | unconfirmed |
| linear_True_S | linear_True_SF | 62433 | 17236 | 0.208716 | 0.208759 | 0.000043 | -0.000205 | -0.000144 | 0.000204 | 0.627656 | 364 | 1000 | 0.309000 | 0.691000 | 0.000248 | -0.000689 | 0.000975 | 0.884241 | unconfirmed |
| hist_False_S | hist_False_SF | 62433 | 17236 | 0.201189 | 0.201265 | 0.000076 | -0.000378 | -0.000110 | 0.000271 | 0.428010 | 364 | 1000 | 0.210000 | 0.790000 | 0.000268 | -0.000549 | 0.001349 | 0.884241 | unconfirmed |
| hist_True_S | hist_True_SF | 62433 | 17236 | 0.201332 | 0.201326 | -0.000005 | 0.000026 | -0.000159 | 0.000154 | 0.948487 | 364 | 1000 | 0.525000 | 0.475000 | 0.000230 | -0.000791 | 0.000764 | 0.948487 | unconfirmed |
| average_S | average_SF | 62433 | 17236 | 0.203773 | 0.203838 | 0.000066 | -0.000323 | -0.000085 | 0.000200 | 0.361909 | 364 | 1000 | 0.165000 | 0.835000 | 0.000202 | -0.000415 | 0.000980 | 0.884241 | unconfirmed |
| linear_False_S | offset_SF | 62433 | 17236 | 0.209066 | 0.209286 | 0.000220 | -0.001050 | 0.000063 | 0.000358 | 0.004672 | 364 | 1000 | 0.003000 | 0.997000 | 0.000217 | 0.000302 | 0.001713 | 0.032707 | worse |
| S_no_WE_LI | RE_only | 62433 | 17236 | 0.209125 | 0.209170 | 0.000046 | -0.000218 | -0.000182 | 0.000255 | 0.684268 | 364 | 1000 | 0.339000 | 0.661000 | 0.000314 | -0.000873 | 0.001218 | 0.884241 | unconfirmed |

四モデルの対応Mは four_model_M.csv.gz。校正切片・傾き、Brier、AUC、Poisson deviance、MAE、RMSE、R²は prediction_performance.csv。改善はBHとCI両方。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 6領域

| domain | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| batter_action | 2 | 36 | 0 |
| pitcher_action | 0 | 37 | 1 |
| reach | 0 | 38 | 0 |
| score | 0 | 38 | 0 |
| strikeout | 0 | 37 | 1 |

| domain | target | kind | train | validation | train_games | validation_games |
| --- | --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | binary | 62433 | 17236 | 1376 | 364 |
| reach | J_Y_reach_1 | binary | 62444 | 17240 | 1376 | 364 |
| strikeout | J_Y_strikeout_1 | binary | 62444 | 17240 | 1376 | 364 |
| batter_action | Y_first_pitch_swing | binary | 62444 | 17240 | 1376 | 364 |
| pitcher_action | Y_avg_velocity | continuous | 62386 | 17240 | 1376 | 364 |
| runs | J_Y_runs_1 | count | 62433 | 17236 | 1376 | 364 |
| score_half | Y_current_half_inning_score_flag | binary | 62444 | 17240 | 1376 | 364 |
| score_next_attack | Y_next_offensive_inning_score_flag | binary | 59415 | 16411 | 1376 | 364 |
| reach_count3 | reach_count3 | count | 61230 | 16910 | 1376 | 364 |
| K_count3 | K_count3 | count | 61230 | 16910 | 1376 | 364 |
| score_any5 | score_any5 | binary | 59379 | 16385 | 1376 | 364 |
| swing_rate | swing_rate | continuous | 62444 | 17240 | 1376 | 364 |
| chase_rate | chase_rate | continuous | 50924 | 14104 | 1376 | 364 |
| zone_swing_rate | zone_swing_rate | continuous | 58001 | 16031 | 1376 | 364 |
| whiff_rate | whiff_rate | continuous | 59492 | 16415 | 1376 | 364 |
| strike_rate | strike_rate | continuous | 62444 | 17240 | 1376 | 364 |
| FF_share | FF_share | continuous | 62386 | 17240 | 1376 | 364 |

| domain | baseline | model | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | bootstrap | boot_improvement | boot_worsening | MDE80 | relative_CI_low | relative_CI_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | S | team | 44251 | 12395 | 0.213412 | 0.213586 | 0.000174 | -0.000814 | -0.000103 | 0.000458 | 0.231690 | 363 | 1000 | 0.121000 | 0.879000 | 0.000407 | -0.000482 | 0.002145 | 0.519825 | unconfirmed |
| score | S | personal | 44251 | 12395 | 0.213412 | 0.213461 | 0.000049 | -0.000229 | -0.000065 | 0.000169 | 0.420655 | 363 | 1000 | 0.204000 | 0.796000 | 0.000170 | -0.000305 | 0.000792 | 0.560873 | unconfirmed |
| score | personal | team_personal | 44251 | 12395 | 0.213461 | 0.213596 | 0.000136 | -0.000636 | -0.000130 | 0.000424 | 0.346550 | 363 | 1000 | 0.163000 | 0.837000 | 0.000404 | -0.000609 | 0.001987 | 0.519825 | unconfirmed |
| batter_action | S | team | 44260 | 12398 | 0.624654 | 0.624462 | -0.000192 | 0.000307 | -0.000572 | 0.000130 | 0.266549 | 363 | 1000 | 0.881000 | 0.119000 | 0.000484 | -0.000916 | 0.000208 | 0.519825 | unconfirmed |
| batter_action | S | personal | 44260 | 12398 | 0.624654 | 0.624493 | -0.000162 | 0.000259 | -0.000397 | 0.000075 | 0.190276 | 363 | 1000 | 0.904000 | 0.096000 | 0.000346 | -0.000635 | 0.000120 | 0.519825 | unconfirmed |
| batter_action | personal | team_personal | 44260 | 12398 | 0.624493 | 0.624300 | -0.000192 | 0.000308 | -0.000567 | 0.000137 | 0.268085 | 363 | 1000 | 0.874000 | 0.126000 | 0.000486 | -0.000908 | 0.000219 | 0.519825 | unconfirmed |
| pitcher_action | S | team | 45239 | 12471 | 3.744003 | 3.743928 | -0.000075 | 0.000020 | -0.000298 | 0.000139 | 0.515445 | 364 | 1000 | 0.740000 | 0.260000 | 0.000324 | -0.000080 | 0.000037 | 0.618534 | unconfirmed |
| pitcher_action | S | personal | 45239 | 12471 | 3.744003 | 3.743621 | -0.000381 | 0.000102 | -0.001111 | 0.000401 | 0.330702 | 364 | 1000 | 0.851000 | 0.149000 | 0.001098 | -0.000297 | 0.000107 | 0.519825 | unconfirmed |
| pitcher_action | personal | team_personal | 45239 | 12471 | 3.743621 | 3.743631 | 0.000009 | -0.000002 | -0.000007 | 0.000026 | 0.266895 | 364 | 1000 | 0.139000 | 0.861000 | 0.000023 | -0.000002 | 0.000007 | 0.519825 | unconfirmed |
| strikeout | S | team | 45283 | 12471 | 0.499728 | 0.499696 | -0.000033 | 0.000065 | -0.000161 | 0.000095 | 0.625052 | 364 | 1000 | 0.702000 | 0.298000 | 0.000188 | -0.000322 | 0.000190 | 0.681875 | unconfirmed |
| strikeout | S | personal | 45283 | 12471 | 0.499728 | 0.499586 | -0.000143 | 0.000285 | -0.000301 | 0.000008 | 0.073238 | 364 | 1000 | 0.968000 | 0.032000 | 0.000223 | -0.000603 | 0.000015 | 0.519825 | unconfirmed |
| strikeout | personal | team_personal | 45283 | 12471 | 0.499586 | 0.499579 | -0.000007 | 0.000013 | -0.000088 | 0.000074 | 0.870003 | 364 | 1000 | 0.581000 | 0.419000 | 0.000113 | -0.000177 | 0.000149 | 0.870003 | unconfirmed |

| baseline | model | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | bootstrap | boot_improvement | boot_worsening | MDE80 | relative_CI_low | relative_CI_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S | SH | 4613 | 1327 | 0.604996 | 0.599127 | -0.005869 | 0.009701 | -0.011034 | -0.000733 | 0.029019 | 397 | 1000 | 0.991000 | 0.009000 | 0.007532 | -0.018238 | -0.001211 | 0.087057 | unconfirmed |
| S | SF | 4613 | 1327 | 0.604996 | 0.604995 | -0.000001 | 0.000001 | -0.000152 | 0.000144 | 0.991430 | 397 | 1000 | 0.506000 | 0.494000 | 0.000214 | -0.000251 | 0.000238 | 0.991430 | unconfirmed |
| SH | SHF | 4613 | 1327 | 0.599127 | 0.599461 | 0.000333 | -0.000556 | -0.000442 | 0.001013 | 0.368618 | 397 | 1000 | 0.177000 | 0.823000 | 0.001039 | -0.000738 | 0.001691 | 0.552926 | unconfirmed |

意思決定は過去の公式記録件数のみ、選択可能な行動の分母がなく予測検証不能。チーム対個人は共通観測に限定、登板間P07は同日順序不確実な起点を除外。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 固定起点と持続性

| family | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| h10_common | 0 | 11 | 1 |
| h1_5 | 1 | 96 | 3 |
| h6_10 | 1 | 96 | 3 |

| domain | h | baseline | model | validation | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | 5 | B00 | B07 | 16401 | -0.000141 | -0.000223 | -0.000053 | 0.037046 | improved |
| reach | 3 | B00 | B08 | 16910 | 0.000158 | 0.000074 | 0.000244 | 0.026472 | worse |
| strikeout | 1 | B00 | B06 | 17240 | 0.000080 | 0.000034 | 0.000126 | 0.037046 | worse |
| batter_action | 5 | B00 | B06 | 16348 | 0.000044 | 0.000016 | 0.000071 | 0.037046 | worse |
| batter_action | 7 | B00 | B07 | 15688 | 0.000099 | 0.000053 | 0.000144 | 0.000542 | worse |
| batter_action | 9 | B01 | B16 | 14917 | -0.000152 | -0.000213 | -0.000098 | 0.000041 | improved |
| batter_action | 10 | B00 | B06 | 14494 | 0.000213 | 0.000124 | 0.000304 | 0.000255 | worse |
| batter_action | 10 | B00 | B07 | 14494 | 0.000127 | 0.000053 | 0.000212 | 0.042456 | worse |
| reach | 3 | B00 | B07 | 14561 | 0.000195 | 0.000080 | 0.000298 | 0.005133 | worse |

| domain | adjustment | h1_effect | h1_q | linear_slope | sign_consistent | empirical_half_life | reason |
| --- | --- | --- | --- | --- | --- | --- | --- |
| batter_action | S | 0.009532 | 0.109236 | -0.000148 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| batter_action | SH | -0.015117 | 0.261507 | 0.002442 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| pitcher_action | S | 0.022307 | 0.871632 | 0.002931 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| pitcher_action | SH | -0.001984 | 0.982789 | -0.001508 | True | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| reach | S | 0.000535 | 0.992444 | -0.000334 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| reach | SH | 0.001417 | 0.881969 | -0.001126 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| score | S | 0.000774 | 0.801424 | -0.000210 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| score | SH | 0.015544 | 0.002853 | -0.001214 | True | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| strikeout | S | -0.002491 | 0.707224 | -0.000175 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| strikeout | SH | 0.007784 | 0.775214 | -0.001151 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |

固定起点は同一攻撃チームの完了PA、速度/初球は未来PAとポインタにより照合、観測機会なしは欠測。主体別PA観測率 horizon_observation_counts.csv。h10共通は代表3領域。累積結果は追加Y、逐次更新では最新起点情報を使うため固定起点の寿命と区別。数学的半減期ρ=.7で1.94更新、実証期間は未確立。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 開始・消失・反転

| id | on | off | confirm |
| --- | --- | --- | --- |
| q0.75_same | 1.054320 | 1.054320 | 1 |
| q0.75_hysteresis | 1.054320 | 0.527160 | 1 |
| q0.75_confirm3 | 1.054320 | 0.527160 | 3 |
| q0.9_same | 1.871856 | 1.871856 | 1 |
| q0.9_hysteresis | 1.871856 | 0.935928 | 1 |
| q0.9_confirm3 | 1.871856 | 0.935928 | 3 |
| q0.95_same | 2.499398 | 2.499398 | 1 |
| q0.95_hysteresis | 2.499398 | 1.249699 | 1 |
| q0.95_confirm3 | 2.499398 | 1.249699 | 3 |

| id | baseline | difference | ci_low | ci_high | q_value |
| --- | --- | --- | --- | --- | --- |
| q0.75_confirm3 | S | 0.000037 | -0.000116 | 0.000191 | 0.977380 |
| q0.75_confirm3 | continuous | 0.000011 | -0.000169 | 0.000186 | 0.977380 |
| q0.75_hysteresis | S | 0.000055 | -0.000151 | 0.000253 | 0.977380 |
| q0.75_hysteresis | continuous | 0.000029 | -0.000104 | 0.000168 | 0.977380 |
| q0.75_same | S | 0.000019 | -0.000144 | 0.000184 | 0.977380 |
| q0.75_same | continuous | -0.000007 | -0.000147 | 0.000124 | 0.977380 |
| q0.95_confirm3 | S | 0.000083 | 0.000021 | 0.000150 | 0.237481 |
| q0.95_confirm3 | continuous | 0.000057 | -0.000088 | 0.000218 | 0.977380 |
| q0.95_hysteresis | S | 0.000080 | -0.000029 | 0.000193 | 0.977380 |
| q0.95_hysteresis | continuous | 0.000055 | -0.000067 | 0.000183 | 0.977380 |
| q0.95_same | S | -0.000022 | -0.000138 | 0.000093 | 0.977380 |
| q0.95_same | continuous | -0.000047 | -0.000176 | 0.000080 | 0.977380 |
| q0.9_confirm3 | S | 0.000048 | -0.000019 | 0.000115 | 0.977380 |
| q0.9_confirm3 | continuous | 0.000022 | -0.000116 | 0.000184 | 0.977380 |
| q0.9_hysteresis | S | -0.000002 | -0.000154 | 0.000150 | 0.980726 |
| q0.9_hysteresis | continuous | -0.000027 | -0.000189 | 0.000128 | 0.977380 |
| q0.9_same | S | -0.000024 | -0.000125 | 0.000077 | 0.977380 |
| q0.9_same | continuous | -0.000050 | -0.000172 | 0.000076 | 0.977380 |

| id | split | reason | n | median_PA | mean_PA |
| --- | --- | --- | --- | --- | --- |
| q0.9_confirm3 | validation | game_end_censored | 6 | 3.500000 | 4.000000 |
| q0.9_confirm3 | validation | missing_censored | 24 | 2.000000 | 2.125000 |
| q0.9_confirm3 | validation | neutral | 215 | 3.000000 | 3.269767 |
| q0.9_hysteresis | validation | game_end_censored | 40 | 1.000000 | 2.100000 |
| q0.9_hysteresis | validation | missing_censored | 176 | 2.000000 | 2.238636 |
| q0.9_hysteresis | validation | neutral | 1118 | 2.000000 | 2.897138 |
| q0.9_hysteresis | validation | reversal | 10 | 1.500000 | 2.200000 |
| q0.9_same | validation | game_end_censored | 35 | 1.000000 | 1.428571 |
| q0.9_same | validation | missing_censored | 128 | 1.000000 | 1.562500 |
| q0.9_same | validation | neutral | 1279 | 1.000000 | 1.722439 |
| q0.9_same | validation | reversal | 6 | 1.000000 | 1.166667 |

オンライン連続3確認・ヒステリシス・同一閾値、正負中立。開始は確認時点、未来の事象へ遡及しない。自然中立、反転、試合終了・欠測打ち切り。transition_future_results.csvは未来結果の調整残差記述。指標上の継続や反転と実際の変化を区別。変化点・潜在状態の本格fitは未実施。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 学習工程全体の再標本化・安定性

| index | alpha | rho | k | scaleW | scaleR | threshold_q90 | difference |
| --- | --- | --- | --- | --- | --- | --- | --- |
| count | 100.000000 | 100.000000 | 100.000000 | 100.000000 | 100.000000 | 100.000000 | 100.000000 |
| mean | 0.415000 | 0.763000 | 13.400000 | 0.055654 | 0.455484 | 3.226980 | 0.000309 |
| std | 0.466315 | 0.220034 | 7.483315 | 0.001411 | 0.012015 | 1.814188 | 0.000415 |
| min | 0.000000 | 0.500000 | 5.000000 | 0.051951 | 0.417362 | 1.520519 | -0.000333 |
| 25% | 0.000000 | 0.500000 | 5.000000 | 0.054725 | 0.446347 | 1.692952 | 0.000042 |
| 50% | 0.000000 | 0.800000 | 20.000000 | 0.055438 | 0.455791 | 2.373954 | 0.000173 |
| 75% | 1.000000 | 1.000000 | 20.000000 | 0.056749 | 0.463419 | 5.689695 | 0.000456 |
| max | 1.000000 | 1.000000 | 20.000000 | 0.059223 | 0.482967 | 6.332527 | 0.002047 |

代表score有限20PAの100回：初期328試合の参照RE/LI・尺度、時系列ブロック内試合抽出、OOF基準と補正、α/ρ/k/正則化選択、閾値再計算を全て再実施。改善方向15回、平均損失差 0.000309。参照REは早期の確認済みbundleの再推定、先行固定参照値と区別。プロバイダWE・能力の実際の観測履歴は再学習対象外。

| domain | M | scope | n | sign_agreement | pearson | spearman | linear_mean_abs | hist_mean_abs | top_overlap | existing_gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| batter_action | M_old | all | 17240 | 0.721984 | 0.687503 | 0.606275 | 0.020539 | 0.013383 | 0.385731 | not_passed |
| batter_action | M_new | all | 17240 | 0.662935 | 0.533963 | 0.516732 | 0.006071 | 0.008256 | 0.367169 | not_passed |
| batter_action | M_incremental | all | 17240 | 0.533179 | 0.130839 | 0.117178 | 0.000899 | 0.007001 | 0.161833 | not_passed |
| pitcher_action | M_old | all | 17240 | 0.560325 | 0.143081 | 0.166536 | 0.169559 | 0.068765 | 0.129350 | not_passed |
| pitcher_action | M_new | all | 17240 | 0.576102 | 0.191219 | 0.240133 | 0.010243 | 0.074124 | 0.125870 | not_passed |
| pitcher_action | M_incremental | all | 17240 | 0.521578 | 0.061063 | 0.066559 | 0.015659 | 0.079099 | 0.110209 | not_passed |
| reach | M_old | all | 17240 | 0.563051 | 0.156791 | 0.171646 | 0.009842 | 0.005923 | 0.123550 | not_passed |
| reach | M_new | all | 17240 | 0.531148 | 0.115779 | 0.078786 | 0.002276 | 0.003657 | 0.139211 | not_passed |
| reach | M_incremental | all | 17240 | 0.515023 | 0.038136 | 0.041607 | 0.002205 | 0.003834 | 0.150232 | not_passed |
| score | M_old | all | 17236 | 0.551288 | 0.157453 | 0.153851 | 0.007344 | 0.002629 | 0.454176 | not_passed |
| score | M_new | all | 17236 | 0.573045 | 0.241370 | 0.229309 | 0.001820 | 0.002066 | 0.423434 | not_passed |
| score | M_incremental | all | 17236 | 0.511546 | 0.079069 | 0.067904 | 0.001846 | 0.002227 | 0.426914 | not_passed |
| strikeout | M_old | all | 17240 | 0.605452 | 0.271038 | 0.298096 | 0.010250 | 0.006679 | 0.158353 | not_passed |
| strikeout | M_new | all | 17240 | 0.558179 | 0.179514 | 0.179286 | 0.001223 | 0.004566 | 0.188515 | not_passed |
| strikeout | M_incremental | all | 17240 | 0.478596 | -0.110869 | -0.083318 | 0.001265 | 0.004658 | 0.194316 | not_passed |

既存ゲート符号一致≥.8、順位相関≥.5を維持。上位絶対値感度は分位点による記述で実用閾値ではない。部分集団 subgroup_robustness.csv は全群・BH保存、交互作用の確証とは別。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 効果量と検出可能性

| domain | family | difference | relative_improvement | ci_low | ci_high | MDE80 | relative_CI_low | relative_CI_high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | linear | 0.000026 | -0.000122 | -0.000143 | 0.000180 | 0.000232 | -0.000686 | 0.000859 |
| score | hist | 0.000076 | -0.000378 | -0.000110 | 0.000271 | 0.000268 | -0.000549 | 0.001349 |
| reach | linear | 0.000054 | -0.000090 | -0.000060 | 0.000172 | 0.000160 | -0.000101 | 0.000291 |
| reach | hist | -0.000047 | 0.000080 | -0.000238 | 0.000140 | 0.000261 | -0.000403 | 0.000236 |
| strikeout | linear | 0.000059 | -0.000116 | -0.000012 | 0.000132 | 0.000101 | -0.000024 | 0.000259 |
| strikeout | hist | -0.000150 | 0.000294 | -0.000384 | 0.000065 | 0.000328 | -0.000755 | 0.000128 |
| batter_action | linear | -0.000130 | 0.000211 | -0.000410 | 0.000129 | 0.000399 | -0.000663 | 0.000209 |
| batter_action | hist | -0.000420 | 0.000681 | -0.000796 | -0.000040 | 0.000541 | -0.001289 | -0.000065 |
| pitcher_action | linear | 0.000109 | -0.000029 | -0.000194 | 0.000412 | 0.000417 | -0.000051 | 0.000108 |
| pitcher_action | hist | 0.002896 | -0.000755 | -0.000191 | 0.006544 | 0.004875 | -0.000050 | 0.001706 |

1000回対応クラスタから標準誤差、80%検出力近似MDE=2.802×SE。0.1/0.5/1%相対損失幅に95%CIが収まるかの感度は effect_size_sensitivity.csv。確立された実用同等性マージンがないため正式TOSTや「効果がない」の断定は行わない。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 合成対照と実データ対照

| case | reps | detection_rate | weak_detection | mean_loss_difference | rho_mae | half_life_mae | oracle_coverage |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S01 | 40 | 0.000000 | 0.000000 | 0.000671 | — | — | — |
| S02 | 40 | 0.900000 | 0.975000 | -0.040035 | 0.135526 | 0.207181 | 0.950000 |
| S03 | 40 | 0.950000 | 1.000000 | -0.040131 | 0.038889 | 6.042669 | 0.925000 |
| S04 | 40 | 0.725000 | 0.950000 | -0.020589 | — | — | — |
| S05 | 40 | 0.950000 | 0.925000 | -0.034487 | — | — | — |
| S06 | 40 | 0.925000 | 1.000000 | -0.039973 | — | — | — |
| S07 | 40 | 1.000000 | 1.000000 | -0.048567 | — | — | — |
| S08 | 40 | 0.000000 | 0.650000 | 0.001119 | — | — | — |
| S09 | 40 | 0.000000 | 0.475000 | 0.000303 | — | — | — |
| S10 | 40 | 0.025000 | 0.100000 | 0.000723 | — | — | — |
| S11 | 40 | 0.775000 | 0.950000 | -0.025567 | — | — | — |
| S12 | 40 | 0.975000 | 0.975000 | -0.035146 | — | — | — |

S01〜S12各40反復。短期・長期・非対称・状態・異減衰・攻守・能力・疲労・S不足・非指数・部分集団。選択は合成trainのみ。oracle係数被覆率は真の生成式でのみ評価、選択後推定の被覆率とは区別。真ρの復元誤差は対応候補を選択した回のみ、境界の無限半減期を欠測扱い。弱いSと強いSの誤検出率差。実MLBの履歴交換は整合した野球履歴と状態保存を保証できず未成立、matched_state_analysis.csvのみ。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 要素追加と除去

| baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- |
| B02 | B05 | -0.000011 | -0.000120 | 0.000107 | 0.956943 | unconfirmed |
| B05 | B06 | 0.000059 | -0.000089 | 0.000202 | 0.862276 | unconfirmed |
| B07 | B09 | 0.000017 | -0.000036 | 0.000075 | 0.896614 | unconfirmed |
| B07 | B10 | 0.000014 | -0.000070 | 0.000104 | 0.944096 | unconfirmed |
| B07 | B11 | -0.000046 | -0.000122 | 0.000026 | 0.666979 | unconfirmed |
| B07 | B12 | 0.000008 | -0.000055 | 0.000073 | 0.953736 | unconfirmed |
| B07 | B14 | -0.000012 | -0.000098 | 0.000077 | 0.953736 | unconfirmed |
| B08 | B18 | 0.000078 | -0.000083 | 0.000238 | 0.769211 | unconfirmed |
| B07 | N08_shared | 0.000028 | -0.000035 | 0.000078 | 0.769211 | unconfirmed |
| B07 | N08_domain | 0.000012 | -0.000086 | 0.000107 | 0.953736 | unconfirmed |
| N14_equal | B11 | -0.000072 | -0.000154 | 0.000004 | 0.460918 | unconfirmed |
| B12 | N15_transfer | 0.000002 | -0.000059 | 0.000058 | 0.974021 | unconfirmed |
| B08 | N10_Wfast | -0.000074 | -0.000315 | 0.000176 | 0.896614 | unconfirmed |
| B08 | N10_Rfast | -0.000022 | -0.000231 | 0.000183 | 0.956943 | unconfirmed |
| B06 | same5_W_R | 0.000065 | -0.000132 | 0.000266 | 0.896614 | unconfirmed |

| baseline | model | difference | ci_low | ci_high | q_value |
| --- | --- | --- | --- | --- | --- |
| A | B | 0.000010 | -0.000036 | 0.000054 | 0.975657 |
| A | C | 0.000028 | -0.000012 | 0.000068 | 0.791433 |
| A | D | 0.000014 | -0.000051 | 0.000082 | 0.975657 |
| A | E | -0.000003 | -0.000112 | 0.000115 | 0.984399 |
| A | F | -0.000014 | -0.000091 | 0.000066 | 0.984399 |
| A | G | 0.000012 | -0.000057 | 0.000081 | 0.984399 |
| A | square | 0.000011 | -0.000150 | 0.000182 | 0.984399 |
| A | state_C | -0.000055 | -0.000132 | 0.000021 | 0.791433 |
| A | state_rho | -0.000004 | -0.000092 | 0.000090 | 0.984399 |
| A | joint | -0.000012 | -0.000129 | 0.000111 | 0.984399 |
| A | joint_no_WPA | -0.000024 | -0.000127 | 0.000080 | 0.975657 |
| A | joint_no_RE24 | -0.000024 | -0.000168 | 0.000140 | 0.984399 |
| A | joint_no_LI | -0.000014 | -0.000110 | 0.000089 | 0.984399 |
| A | joint_no_WE | -0.000055 | -0.000158 | 0.000051 | 0.957505 |
| A | joint_no_RE | 0.000008 | -0.000102 | 0.000124 | 0.984399 |
| joint | joint_no_WPA | -0.000012 | -0.000140 | 0.000118 | 0.984399 |
| joint | joint_no_RE24 | -0.000012 | -0.000068 | 0.000048 | 0.975657 |
| joint | joint_no_LI | -0.000002 | -0.000045 | 0.000038 | 0.984399 |
| joint | joint_no_WE | -0.000042 | -0.000094 | 0.000008 | 0.701188 |
| joint | joint_no_RE | 0.000020 | -0.000005 | 0.000046 | 0.704665 |

同じρでLIの7加重・状態C/ρを比較、固定除去では一部の条件変数がC/ρの片側に残る場合も記録。連続係数の全再推定とは区別。
| domain | history | n | effect | ci_low | ci_high | p_value | clusters | MDE80 | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| offense_score | target_off | 17236 | 0.001640 | -0.002909 | 0.006190 | 0.479807 | 364 | 0.006504 | 0.879013 |
| offense_score | target_def | 17236 | -0.001200 | -0.005043 | 0.002644 | 0.540623 | 364 | 0.005494 | 0.879013 |
| defense_strikeout | target_off | 17240 | -0.001515 | -0.009032 | 0.006001 | 0.692737 | 364 | 0.010746 | 0.879013 |
| defense_strikeout | target_def | 17240 | 0.003344 | -0.004146 | 0.010833 | 0.381570 | 364 | 0.010707 | 0.879013 |
| pitcher_velocity | target_off | 17240 | 0.007555 | -0.089719 | 0.104828 | 0.879013 | 364 | 0.139062 | 0.879013 |
| pitcher_velocity | target_def | 17240 | -0.009656 | -0.102719 | 0.083408 | 0.838855 | 364 | 0.133043 | 0.879013 |
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 情報損失・圧縮

| split | formula | observations | collision_groups | collision_rows | fraction | maxima_differ | variance_differs | reversal_differs | precision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | rho_1 | 62444 | 4130 | 31973 | 0.512027 | 3802 | 4130 | 3242 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| train | N05 | 62444 | 7201 | 45117 | 0.722519 | 6308 | 7201 | 5630 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| train | N06 | 62444 | 3118 | 7769 | 0.124415 | 2789 | 3117 | 1994 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| train | positive5+negative5 | 62444 | 2008 | 8032 | 0.128627 | 1331 | 2001 | 36 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| train | W_rho0.7+R_rho0.7 | 62444 | 25 | 50 | 0.000801 | 22 | 25 | 18 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| validation | rho_1 | 17240 | 1215 | 7497 | 0.434861 | 1104 | 1215 | 990 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| validation | N05 | 17240 | 2203 | 9224 | 0.535035 | 1938 | 2201 | 1653 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| validation | N06 | 17240 | 319 | 734 | 0.042575 | 282 | 319 | 186 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| validation | positive5+negative5 | 17240 | 378 | 1113 | 0.064559 | 247 | 369 | 13 | aggregate rounded .001; sequence rounded .000001; coarse state exact |
| validation | W_rho0.7+R_rho0.7 | 17240 | 1 | 2 | 0.000116 | 0 | 1 | 0 | aggregate rounded .001; sequence rounded .000001; coarse state exact |

集約0.001丸め、元W/Rラグ0.000001丸め、粗いS一致の近似衝突であり厳密同一の連続値とは区別。順序、極値、変動、反転差を保持する必要性。20同一PAの個別W/R40ラグ、有限指数、固定分離との比較は continuous_and_same20_final.csv。正式非劣性基準未定。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 追加予測価値が限定的な原因診断

| id | candidate | diagnosis_evidence | unresolved | status | opposing_evidence | next_action |
| --- | --- | --- | --- | --- | --- | --- |
| D01 | 小さい追加情報 | 相対CI/MDE感度 | 実用閾値未確立 | 原因として確定せず | CIに微小効果を含む; 実用幅未確立 | 実用閾値未確立 |
| D02 | Sに履歴情報保持 | B19対B07・S/SH調整 | Sの完全性不明 | 原因として確定せず | S強化でもすべての候補が同じになるわけではない | Sの完全性不明 |
| D03 | WPA/RE24数学的重複 | 前工程望遠和と完全prefix | 区間欠測 | 原因として確定せず | 有限・非線形履歴は望遠和に還元されない | 区間欠測 |
| D04 | 順序圧縮 | 5/20ラグ対集約・衝突 | 別表現の可能性 | 原因として確定せず | 個別ラグも安定改善していない | 別表現の可能性 |
| D05 | W/R相殺 | 分離・同rho一致・前工程異符号 | 選手ごとの差 | 原因として確定せず | 分離型の主改善なし | 選手ごとの差 |
| D06 | 時間構造不適合 | rho候補・連続探索・非指数対照 | 真の構造不明 | 原因として確定せず | 別核にも安定改善なし | 真の構造不明 |
| D07 | 目的別履歴 | fold領域別選択 | 独立検証未実施 | 原因として確定せず | 領域別選択の相対損失差自体は小さい | 独立検証未実施 |
| D08 | 個人とチーム混在 | personal_team、P07 | 個人時系列追加 | 原因として確定せず | 個人履歴にも安定改善未確認 | 個人時系列追加 |
| D09 | 能力疲労役割 | S追加、S08/09合成 | 未観測コンディション | 原因として確定せず | 調整しても未観測要因が残る | 未観測コンディション |
| D10 | 正負相殺 | N14差分/分離、S04 | 心理意味未観測 | 原因として確定せず | 正負分離のみで安定改善なし | 心理意味未観測 |
| D11 | 条件別のみに効果 | 部分集団全結果・S12 | 交互作用の独立評価 | 原因として確定せず | 部分群は多重性・小標本の制約 | 交互作用の独立評価 |
| D12 | 有効標本不足 | 1000クラスタ/MDE | 小群の検出力不足 | 原因として確定せず | 十分大きい効果には検出力がある合成結果 | 小群の検出力不足 |
| D13 | 誤差欠測 | 共通5PA、時刻、RE延長欠損 | 取得制約 | 原因として確定せず | 観測完備群でも安定改善未確認 | 取得制約 |
| D14 | モデル表現能力 | linear/hist/平均/OOF/強正則化 | 他モデル候補 | 原因として確定せず | 非線形・平均・正則化でも限定的 | 他モデル候補 |
| D15 | 推定不安定 | 100全工程再標本化、符号順位 | 他領域再抽出 | 原因として確定せず | 一部反復で負の損失差 | 他領域再抽出 |
| D16 | パラメータ識別 | fold/連続曲面/選択分布 | 境界・平坦性 | 原因として確定せず | 最適化曲面から真の値は特定できない | 境界・平坦性 |
| D17 | WE/LI定義 | RE-only/S無WE LI感度、LI除去 | Statcast内部期間不明 | 原因として確定せず | RE単独でも改善未確立 | Statcast内部期間不明 |
| D18 | 適格選択 | h別観測率、共通h10、decision分母なし | 選択バイアス | 原因として確定せず | 共通観測感度も安定改善なし | 選択バイアス |
| D19 | 未観測心理 | 観測データに心理指標なし | 直接測定未成立 | 原因として確定せず | 心理状態を測定していない | 直接測定未成立 |
| D20 | 対象条件で定義支持なし | 主要予測・持続・安定性を総合 | 否定断定不可 | 原因として確定せず | 孤立したh5/h9等の限定的関連は残る | 否定断定不可 |

原因を個別に検討、観測研究のため単一原因を確定できない。既存36仮説とP01〜P12はregistryで全件対応状況を記録。代表F proxyとPの正確なイベント順照合は別結果、元仮説を全面再実行した扱いにしない。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# V01〜V18の研究定義適合性

| criterion | 検証不能 | 確認できず | 確認済み | 部分的に確認 |
| --- | --- | --- | --- | --- |
| V01 | 0 | 0 | 19 | 0 |
| V02 | 0 | 0 | 19 | 0 |
| V03 | 0 | 0 | 0 | 19 |
| V04 | 0 | 0 | 0 | 19 |
| V05 | 0 | 0 | 0 | 19 |
| V06 | 0 | 0 | 19 | 0 |
| V07 | 0 | 0 | 19 | 0 |
| V08 | 0 | 0 | 0 | 19 |
| V09 | 18 | 0 | 0 | 1 |
| V10 | 0 | 16 | 0 | 3 |
| V11 | 18 | 0 | 0 | 1 |
| V12 | 0 | 19 | 0 | 0 |
| V13 | 18 | 0 | 0 | 1 |
| V14 | 17 | 0 | 0 | 2 |
| V15 | 18 | 0 | 0 | 1 |
| V16 | 0 | 0 | 0 | 19 |
| V17 | 0 | 19 | 0 | 0 |
| V18 | 0 | 0 | 19 | 0 |

全19×18の評価は definition_validity_V01_V18.csv。数学的整合性と記述能力があってもV09〜V12が共同で確立していない。限定的追加予測価値の候補と安定した流れ支持を区別。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# 数式候補評価

| id | formula | model | classification | n | main_improved | main_worse | all_improved | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| N01 | WPA only | B03 | D | 34 | 0 | 0 | 1 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N02 | RE24 only | B04 | D | 34 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N03 | equal mix | B06 | C | 34 | 0 | 1 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N04 | weight selection | N08_domain | E | 12 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N05 | fixed window | B06 | D | 34 | 0 | 1 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N06 | fixed exponential | B07 | B | 34 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N07 | domain decay | N07_rho_only | E | 0 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N08 | joint weights/decay | N08_shared | E | 12 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N09 | W/R shared | B08 | C | 34 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N10 | W/R different | N10_Wfast | E | 6 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N11 | LI weighted | B09 | C | 23 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N12 | state C | N12 | E | 3 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N13 | state decay | N13_joint | E | 3 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N14 | positive/negative | B11 | C | 23 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N15 | offense/defense | B12 | B | 23 | 0 | 0 | 1 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N16 | elapsed-time | B13 | C | 5 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N17 | event origin | B14 | C | 12 | 0 | 0 | 1 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N18 | residual mixing | B15 | C | 5 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N19 | alternative kernel | N19_linear | C | 3 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |

A（実証的主要）は保留。Bは限定的実証候補、Cは記述候補、Dは基準、Eは追加検討。実証的支持については独立最終評価と継続的な関連の確認を要する。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

# K-R3-4・5・K-R4への引継ぎ

B条件付き完了。後続ではW/R分離、個別ラグ、固定区間・指数の単純候補、攻守分離、順序・極値・変動・反転を保持する。S/H/F/Yと予測起点、欠損・支持域、Mの各差を固定して比較。K-R3-4/5のベクトル空間、K-R4新旧総合比較、Lの360試合は未開始。

発展仕様の連続最適化・完全な全仮説再検証、心理情報、意思決定選択集団、提供WE内部時期、独立最終評価は未解決。正式採用は保留。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。


## 追加の起点・同一情報範囲監査

同一の未来PAのYを順序キーで対応させた固定起点と逐次更新の比較（新版S）。逐次更新は未来PA直前の状態と新履歴を利用するため、履歴効果の持続を実証した比較とは解釈できない。

| domain | h | n | difference | ci_low | ci_high | q_value |
| --- | --- | --- | --- | --- | --- | --- |
| score | 3 | 13928 | -0.061928 | -0.069230 | -0.055249 | 0.000000 |
| score | 5 | 12092 | -0.071357 | -0.078948 | -0.064050 | 0.000000 |
| reach | 3 | 13931 | -0.033071 | -0.037242 | -0.028960 | 0.000000 |
| reach | 5 | 12095 | -0.032272 | -0.036552 | -0.028102 | 0.000000 |
| strikeout | 3 | 13931 | -0.016003 | -0.018776 | -0.013372 | 0.000000 |
| strikeout | 5 | 12095 | -0.016513 | -0.019376 | -0.013700 | 0.000000 |

同一20完了PAの実時間とカウント減衰、完全prefixのみの単純全累積感度。prefix条件による選択を明示し、主共通5PAとは別の探索比較。

| comparison | validation | difference | ci_low | ci_high | q_value |
| --- | --- | --- | --- | --- | --- |
| elapsed five-minute vs count exponential, same 20 PA | 7180 | -0.000036 | -0.000160 | 0.000093 | 0.574797 |
| full game cumulative known prefix vs S | 7147 | -0.000544 | -0.000951 | -0.000090 | 0.029952 |

## 研究上の結論

結論2（限定的な追加予測価値）と結論3（主要な新数式単独の追加予測価値を確認できず）が対象に応じて併存する。主190比較中改善2件はいずれも初球スイングの既存H / H+F 対基準S。H+F対Hの主比較では補正後の改善未確認。新F単独の得点h5とH+Fの初球Swing h9は孤立した改善。SH調整後得点h1/4/5の線形残差関連は非線形では再現しない。代表N06の得点予測改善幅は固定モデルの95%CIから線形約0.069%、非線形約0.055%までの範囲に制約されるが、事前採用した実用閾値はなく、現象全体の不存在は断定しない。
