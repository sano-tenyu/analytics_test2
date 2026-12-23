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
