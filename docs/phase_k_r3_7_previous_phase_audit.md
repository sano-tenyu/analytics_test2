# 前工程監査

| item | finding |
| --- | --- |
| fixed split | 1705 train / 364 validation; 360 manifest only |
| reference | 328 early games through 2026-04-19; 1377 later training games |
| preprocessing | fixed early reference known before every new fold; exclude reference-period predictive rows; forward residual rebuilt post-reference |
| WPA RE24 | N02 .0555275 / .4652729; team sign; prior telescope and endpoint checks |
| LI | empirical expected absolute WPA state proxy, 30-sample shrinkage, not general LI |
| WE | provider internal reference period opaque |
| prior primary | 110 comparisons: 0 improved, 1 worse, 109 unconfirmed |
| F05 | no established independent state weighting value, compare B13 state-only |
| clock | official UTC timestamps audited, five negative gaps excluded from affected windows |
| stability | prior 12 refits, new 100 fixed-reference/rho refits; full selection resampling not performed |

| comparison_family | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| ablation | 0 | 108 | 0 |
| count_ablation | 2 | 14 | 3 |
| count_primary | 4 | 18 | 0 |
| count_sensitivity | 2 | 0 | 0 |
| horizon | 1 | 39 | 2 |
| primary | 0 | 109 | 1 |
| sensitivity | 0 | 52 | 0 |

| bundles | start_missing | end_missing | negative_gap | zero_gap | negative_duration | gap_gt_10m | median_gap | median_duration | valid_origin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 156963 | 0 | 0 | 5 | 0 | 0 | 35 | 30.105000 | 64.070000 | 156434 |

前工程の残差初期fitには初期参照内部のRE/LIが使われたため、今回F12残差は参照終了後の前向きfoldのみで再構築。旧結果・旧ファイルは保持。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
