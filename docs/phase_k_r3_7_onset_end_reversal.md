# 開始・消失・反転

| spec | on | off | confirm |
| --- | --- | --- | --- |
| fixed1 | 1.000000 | 1.000000 | 1 |
| sd0.5 | 0.680729 | 0.680729 | 1 |
| sd1 | 1.361459 | 1.361459 | 1 |
| sd1.5 | 2.042188 | 2.042188 | 1 |
| sd2 | 2.722918 | 2.722918 | 1 |
| q75 | 1.250584 | 1.250584 | 1 |
| q90 | 2.186270 | 2.186270 | 1 |
| q95 | 2.915499 | 2.915499 | 1 |
| IQR | 0.936195 | 0.936195 | 1 |
| q90_hysteresis | 2.186270 | 1.093135 | 1 |
| q90_confirm3 | 2.186270 | 1.093135 | 3 |

| spec | split | reason | intervals | median_PA | mean_PA | short | median_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| q90 | validation | game_end_censored | 28 | 1.000000 | 1.928571 | 0.714286 | 0.000000 |
| q90 | validation | missing_censored | 119 | 2.000000 | 1.806723 | 0.487395 | 187.182000 |
| q90 | validation | neutral | 1040 | 1.000000 | 2.086538 | 0.540385 | 186.191500 |
| q90 | validation | reversal | 2 | 1.000000 | 1.000000 | 1.000000 | 135.425500 |
| q90_confirm3 | validation | game_end_censored | 12 | 3.500000 | 4.750000 | 0.166667 | 249.779000 |
| q90_confirm3 | validation | missing_censored | 44 | 2.500000 | 3.818182 | 0.318182 | 342.993000 |
| q90_confirm3 | validation | neutral | 237 | 4.000000 | 4.645570 | 0.084388 | 539.733000 |
| q90_hysteresis | validation | game_end_censored | 36 | 1.000000 | 3.805556 | 0.527778 | 0.000000 |
| q90_hysteresis | validation | missing_censored | 181 | 2.000000 | 3.099448 | 0.276243 | 301.100000 |
| q90_hysteresis | validation | neutral | 815 | 3.000000 | 3.957055 | 0.179141 | 385.225000 |
| q90_hysteresis | validation | reversal | 5 | 2.000000 | 2.600000 | 0.400000 | 184.025000 |

閾値は後期学習のみ、q90主、終了off=on/2、3回確認は3回目から開始。直接/中立経由/符号のみ反転を区別。試合終了と欠測は打ち切り。候補状態寿命と実証関連寿命を分離。相対消失・CUSUMは設計候補。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
