# アブレーション

主要B2〜B8の段階追加、B1/B9比較は ablation_final.csv。固定式要素除去では混合係数やLI関数の規則を保って対応する項を取り除き、予測モデルは同じ共通集団で再学習。

| baseline | model | mode | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B6 | fixed_remove_WPA | fixed formula parameters; prediction model refitted | 0.209184 | 0.209203 | 0.000018 | -0.000087 | -0.000102 | 0.000115 | 0.737463 | 364 | 0.860374 |
| B6 | fixed_remove_RE24 | fixed formula parameters; prediction model refitted | 0.209184 | 0.209126 | -0.000058 | 0.000277 | -0.000163 | 0.000033 | 0.251108 | 364 | 0.351552 |
| B6 | fixed_remove_LI | fixed formula parameters; prediction model refitted | 0.209184 | 0.209184 | -0.000000 | 0.000000 | -0.000058 | 0.000067 | 0.999881 | 364 | 0.999881 |
| B6 | fixed_remove_WE | fixed formula parameters; prediction model refitted | 0.209184 | 0.209157 | -0.000028 | 0.000133 | -0.000059 | -0.000002 | 0.068427 | 364 | 0.119748 |
| B6 | fixed_remove_RE | fixed formula parameters; prediction model refitted | 0.209184 | 0.209135 | -0.000050 | 0.000238 | -0.000086 | -0.000011 | 0.009467 | 364 | 0.022089 |
| B11 | B4 | current-state-only comparator | 0.208719 | 0.209139 | 0.000420 | -0.002010 | 0.000119 | 0.000759 | 0.006391 | 364 | 0.022089 |
| B11 | B6 | current-state-only comparator | 0.208719 | 0.209184 | 0.000465 | -0.002229 | 0.000176 | 0.000788 | 0.001780 | 364 | 0.012462 |

B11との比較では現在状態変換の表現力が重要。WE/RE/LIの状態そのものを未来結果の予測に利用することと、過去の変化量を利用することを区別。連続最適化による全要素再推定は未実施。
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。
