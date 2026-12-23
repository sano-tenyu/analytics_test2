# 状態遷移・潜在状態

| spec | split | from_state | to_state | n | probability |
| --- | --- | --- | --- | --- | --- |
| q90_hysteresis | validation | -1 | -1 | 1434 | 0.780621 |
| q90_hysteresis | validation | -1 | 0 | 400 | 0.217746 |
| q90_hysteresis | validation | -1 | 1 | 3 | 0.001633 |
| q90_hysteresis | validation | 0 | -1 | 467 | 0.022235 |
| q90_hysteresis | validation | 0 | 0 | 20029 | 0.953626 |
| q90_hysteresis | validation | 0 | 1 | 507 | 0.024139 |
| q90_hysteresis | validation | 1 | -1 | 2 | 0.001059 |
| q90_hysteresis | validation | 1 | 0 | 415 | 0.219693 |
| q90_hysteresis | validation | 1 | 1 | 1472 | 0.779248 |

観測Fを3状態に分類し経験的遷移を記述。HMM/状態空間モデルは設計のみ、潜在状態の識別と前向きフィルタリングは後続。未来平滑化を予測へ使用しない。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
