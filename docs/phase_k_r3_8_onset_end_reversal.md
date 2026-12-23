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
