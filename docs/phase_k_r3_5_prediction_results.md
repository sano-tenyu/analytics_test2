# K-R3-5 追加予測価値・投球行動・結果

| analysis | family | target | baseline | model | train | validation | difference | ci_low | ci_high | q_value | judgment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PA_main | linear | reach | PM00 | PM05 | 43069 | 11288 | 6.97805e-06 | -8.19531e-05 | 8.21543e-05 | 1 | unconfirmed |
| PA_main | linear | strikeout | PM00 | PM05 | 43069 | 11288 | -0.000219 | -0.000370647 | -7.81023e-05 | 0.0803139 | unconfirmed |
| PA_main | linear | runs | PM00 | PM05 | 43069 | 11288 | -0.000928092 | -0.0023225 | 0.000490378 | 0.523937 | unconfirmed |
| pitch_main | linear | velocity | PM00 | PM08 | 89463 | 23905 | -0.736192 | -0.951761 | -0.558727 | 5.22175e-13 | improved |
| pitch_main | hist | velocity | PM00 | PM08 | 89463 | 23905 | -0.497467 | -0.662785 | -0.391083 | 1.72791e-11 | improved |
| pitch_main | linear | fastball | PM00 | PM08 | 89463 | 23905 | -0.0096277 | -0.0114078 | -0.00761961 | 2.01319e-22 | improved |
| pitch_main | linear | zone | PM00 | PM08 | 89425 | 23901 | -0.00048227 | -0.000844906 | -0.000121402 | 0.0130638 | improved |
| pitch_main | linear | plate_abs | PM00 | PM08 | 89463 | 23905 | -0.000982828 | -0.00133763 | -0.000633758 | 1.11083e-07 | improved |
| pitch_type_conditional | linear | velocity | PM00 | PM08 | 89463 | 23905 | -0.821156 | -0.927293 | -0.734196 | 1.15671e-60 | improved |
| appearance_main | linear | zero | PM00 | PM13 | 11059 | 3024 | -0.00406803 | -0.0070207 | -0.00111266 | 0.0366069 | improved |
| appearance_main | linear | zero | P07_streak | PM13 | 11059 | 3024 | -0.00410122 | -0.00683033 | -0.00131246 | 0.0366069 | improved |

PAの主要比較は72件。攻守統合、個別ラグと軌跡、スカラーとベクトルは表現上の区別を保った対応比較。打者のスイング・空振り・チェイスについて、投球履歴の追加による補正後改善は確認できなかった。投球のゾーン率は計測済みを分母にした。速球系はFF/SI/FC、横位置はプレート中心からの絶対値。

前向き残差PV12は学習日付の先行を確認した補助比較。

| target | baseline | model | train | validation | difference | ci_low | ci_high | q_value | judgment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reach | PM00 | PM16 | 30236 | 9974 | 0.000215706 | 3.84108e-05 | 0.000416925 | 0.0263712 | worse |

予測差Mは同じ観測で候補モデルの予測から状態モデルを引いた値。保存先は `paired_predictions.csv.gz`。評価指標、投手クラスタ感度、損失差CIとMDE80は `prediction_comparisons.csv`。
