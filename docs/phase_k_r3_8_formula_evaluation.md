# 数式候補評価

| id | formula | model | classification | n | main_improved | main_worse | all_improved | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| N01 | WPA only | B03 | D | 34 | 0 | 0 | 1 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N02 | RE24 only | B04 | D | 34 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N03 | equal mix | B06 | C | 34 | 0 | 1 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N04 | weight selection | N08_domain | E | 12 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N05 | fixed window | B06 | D | 34 | 0 | 1 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N06 | fixed exponential | B07 | B | 34 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N07 | domain decay | N07_rho_only | E | 0 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N08 | joint weights/decay | N08_shared | E | 12 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N09 | W/R shared | B08 | C | 34 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N10 | W/R different | N10_Wfast | E | 6 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N11 | LI weighted | B09 | C | 23 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N12 | state C | N12 | E | 3 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N13 | state decay | N13_joint | E | 3 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N14 | positive/negative | B11 | C | 23 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N15 | offense/defense | B12 | B | 23 | 0 | 0 | 1 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N16 | elapsed-time | B13 | C | 5 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N17 | event origin | B14 | C | 12 | 0 | 0 | 1 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N18 | residual mixing | B15 | C | 5 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |
| N19 | alternative kernel | N19_linear | C | 3 | 0 | 0 | 0 | B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain |

A（実証的主要）は保留。Bは限定的実証候補、Cは記述候補、Dは基準、Eは追加検討。実証的支持については独立最終評価と継続的な関連の確認を要する。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。
