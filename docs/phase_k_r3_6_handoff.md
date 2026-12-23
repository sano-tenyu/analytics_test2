# K-R3-7への引継ぎ

**B：条件付き完了。** 中心候補：F01、F02を基準にF03-C（N02、等重み）、F07分離型を保持。F04-C及びF06/F08は対照候補。

$$F_t=\rho F_{t-1}+C_t$$
$$C_t=w(LI_t)[\alpha(WE_{t-1},RE_{t-1})w_t+\beta(WE_{t-1},RE_{t-1})r_t]$$

候補式の各要素を同じ起点・単位で評価した。正式なρ、閾値、開始・終了、Mの採用は未決定。K-R3-7で時間構造を比較し、単独・分離型も残す。

| id | classification | reason |
| --- | --- | --- |
| F01 | A | 勝利確率の差・基準候補。連続全体の和は望遠和。 |
| F02 | A | 得点価値・基準候補。半回全体の和は得点と開始REに還元。 |
| F03 | A | N02等重みを比較の中心候補。固定起点h3の改善候補、他hで一貫性なし。 |
| F04 | B | RE側のみLI、平方根/床/上限を比較候補、LI二重評価の可能性。 |
| F05 | C | WE/RE条件加重の独自の価値が確立していない。状態のみB11と比較必要。 |
| F06 | B | 固定ρのみ比較、正式減衰率未推定。 |
| F07 | A | 勝利・得点面の情報を保持するため、分離型を主要比較候補に維持。 |
| F08 | B | 正負が相殺されない表現、正式非対称推定は後続。 |
| F09 | E | イベント起点は設計のみ。 |
| F10 | E | 状態遷移は設計のみ。 |
| F11 | E | 潜在状態は発展設計のみ。 |
| F12 | B | 前向き生成した出塁残差を限定比較、他Yの残差は未実施。 |

| item | constraint | handoff |
| --- | --- | --- |
| WE provenance | Statcast internal training horizon opaque | retain provider limitation, sensitivity excluding WE/WPA in later work |
| LI | empirical pre-play approximation | not general LI; do not claim unique leverage signal |
| reference | fixed 20% early period (328 games); 1376 fit games / 1377 later games, 1705 available | later fold-specific reference and expansion sensitivity |
| coverage | strict event and residual history common cohort | report missing observations; do not impute unavailable Y |
| horizon | one h3 improvement and distant worsening | no persistent effect established |
| stability | 12 train bootstrap for representative score only | other domains and more samples needed |
| decision | choice set unavailable | description only |
| weights | finite grid, no unconstrained fit or multi-domain common loss | exploratory alternatives later |
| ablation | fixed formula removal + predictor refit, no continuous reoptimization | separate parameter re-estimation in later phase |
| time | future half and personal appearance limited; fixed rho only | K-R3-7 |
| controls | synthetic valid; empirical history permutation not established | do not use invalid exchanges |
| prior research | K-R3-0 standalone source not located | retain citations and prior notes |
| final evaluation | 360 preserved | L only |
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。
