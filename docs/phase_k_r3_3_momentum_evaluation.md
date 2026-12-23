# 現行Mの評価

式を変更せず、対応予測差を保存。116個の保存モデルアーティファクト（追加の時間幅モデルは再学習可能な仕様と予測結果を保存）。線形・非線形の符号一致率80%以上かつSpearman .5以上を既存安定性基準とした。

| id | n | sign_agreement | spearman | mean_abs_M_linear | mean_abs_M_hist | existing_gate |
| --- | --- | --- | --- | --- | --- | --- |
| P01 | 6061 | 0.544300 | 0.117578 | 0.007336 | 0.010134 | not_passed |
| P02 | 4399 | 0.606047 | 0.223246 | 0.006242 | 0.009544 | not_passed |
| P03 | 4399 | 0.584451 | 0.241988 | 0.007356 | 0.010912 | not_passed |
| P04 | 4312 | 0.666512 | 0.365705 | 0.012499 | 0.012327 | not_passed |
| P05 | 220 | 0.590909 | 0.288755 | 0.030447 | 0.052863 | not_passed |
| P06-A | 208 | 0.634615 | 0.307519 | 0.030283 | 0.022339 | not_passed |
| P06-B | 567 | 0.559083 | 0.142027 | 0.018246 | 0.018965 | not_passed |
| P06-C | 567 | 0.592593 | 0.242884 | 0.020477 | 0.057634 | not_passed |
| P07 | 2399 | 0.644435 | 0.401039 | 0.030255 | 0.017839 | not_passed |
| P08 | 2625 | 0.579048 | 0.221504 | 0.002657 | 0.011898 | not_passed |
| P12 | 1856 | 0.547953 | 0.105820 | 0.007706 | 0.008031 | not_passed |
| P10-A | 376 | 0.000000 | — | 0.007109 | 0.000000 | not_passed |
| P10-B | 144 | 0.548611 | 0.013829 | 0.001186 | 0.008768 | not_passed |

P06-Bの学習試合再抽出100回の平均損失差 0.018660、全100回で正。平均符号一致率 0.715。

合成負対照β=0の損失差−0.000149、正対照β=1の差−0.092030。実データの履歴交換に基づく負対照は未確立。 Mの分布、符号、分位点は momentum_distribution_final.csv、対応予測は momentum_estimates_final.csv.gz。

| domain | analysis | status |
| --- | --- | --- |
| score | P01/P02/P03/P06/P07/P08/P11/P12 | evaluated with stated conditions |
| reach | P05 | evaluated |
| strikeout | P05/P06-B secondary | evaluated |
| batter behavior | P04/P10-A | evaluated; P10 retrospective |
| pitcher behavior | P10-B and secondary | limited retrospective support |
| decision | eligible choice set unavailable | descriptive only |

正式な統合指標の採用は保留。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。
