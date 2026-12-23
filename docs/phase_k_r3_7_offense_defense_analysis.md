# 攻守分離・相互作用

| family | baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| linear | B0 | B9 | -0.000037 | -0.000194 | 0.000092 | 0.999962 | unconfirmed |
| linear | B0 | T07_own | -0.000104 | -0.000251 | 0.000034 | 0.980966 | unconfirmed |
| linear | B0 | T07_transfer | -0.000036 | -0.000189 | 0.000103 | 0.980966 | unconfirmed |
| linear | B0 | half_reset | 0.000011 | -0.000143 | 0.000152 | 0.980966 | unconfirmed |
| linear | B0 | half_partial | 0.000054 | -0.000101 | 0.000223 | 0.980966 | unconfirmed |
| linear | B0 | pitcher_reset | -0.000011 | -0.000141 | 0.000132 | 0.980966 | unconfirmed |
| linear | B0 | boundary_partial | 0.000043 | -0.000139 | 0.000232 | 0.980966 | unconfirmed |
| linear | B5 | B9 | -0.000053 | -0.000126 | 0.000009 | 0.770130 | unconfirmed |
| linear | B9 | T07_own | -0.000067 | -0.000128 | -0.000006 | 0.597020 | unconfirmed |
| linear | B9 | T07_transfer | 0.000001 | -0.000055 | 0.000049 | 0.986112 | unconfirmed |
| linear | rho_fixed08 | half_reset | 0.000004 | -0.000099 | 0.000098 | 0.981023 | unconfirmed |
| linear | rho_fixed08 | pitcher_reset | -0.000018 | -0.000118 | 0.000084 | 0.951815 | unconfirmed |
| linear | rho_fixed08 | boundary_partial | 0.000036 | -0.000046 | 0.000112 | 0.914032 | unconfirmed |
| hist | B0 | B9 | 0.000127 | -0.000100 | 0.000346 | 0.923841 | unconfirmed |
| hist | B5 | B9 | 0.000078 | -0.000170 | 0.000349 | 0.951815 | unconfirmed |

同じチーム視点で攻守別、全完了PAで減衰・自側機会だけ減衰を比較。部分リセットρ=.4、完全リセットは切断。伝達係数 .1 は固定試作で因果的伝達は未確立。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
