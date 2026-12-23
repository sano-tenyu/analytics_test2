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
