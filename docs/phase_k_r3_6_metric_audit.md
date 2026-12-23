# 指標・データ監査

| metric | unit | range | perspective | available | definition |
| --- | --- | --- | --- | --- | --- |
| WE | probability | [0,1] | home probability, batting complement | before / after | Statcast source; original internal reference period unknown |
| WPA | probability difference | [-1,1] | home difference, batting sign | after | official bundle endpoints; runner-only bundle retained |
| RE | runs | >=0 | batting remaining runs | before / after | 24 base-out early reference; regulation; hypothetical continuation for walk-off |
| RE24 | runs | state/run dependent | batting then fielding sign reversal | after | runs + RE_after - RE_before; 3 outs zero |
| LI | dimensionless | >=0 | importance only | before | research approximation: mean absolute WPA for prior state, 30-observation shrinkage; not published LI |

| events | relevant_events | nonPA_bundles | completed | unmatched | unconfirmed | bundles | WPA_known | RE24_known | LI_known |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 703144 | 614033 | 408 | 156555 | 293 | 5595 | 156963 | 155963 | 149517 | 156963 |

| left | LI | RE | RE24 | WE | WPA | abs_RE24 | abs_WPA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LI | 1.000000 | 0.195498 | -0.039050 | -0.275098 | -0.021327 | 0.123944 | 0.618295 |
| RE | 0.195498 | 1.000000 | -0.094986 | 0.131379 | -0.071935 | 0.467511 | 0.266524 |
| RE24 | -0.039050 | -0.094986 | 1.000000 | 0.000794 | 0.820910 | 0.518209 | 0.354099 |
| WE | -0.275098 | 0.131379 | 0.000794 | 1.000000 | 0.008821 | 0.093807 | -0.139489 |
| WPA | -0.021327 | -0.071935 | 0.820910 | 0.008821 | 1.000000 | 0.428570 | 0.494645 |
| abs_RE24 | 0.123944 | 0.467511 | 0.518209 | 0.093807 | 0.428570 | 1.000000 | 0.667325 |
| abs_WPA | 0.618295 | 0.266524 | 0.354099 | -0.139489 | 0.494645 | 0.667325 | 1.000000 |

WPAとLIの関係は符号付き相関と絶対値相関を区別。LIは過去実績の状態別絶対WPA期待値を全体平均で除した近似。現在の結果は計算に入れない。WEはStatcast提供値のため内部参照期間を独立確認できない。REは通常回のbase/out参照、延長は欠測、サヨナラのRE_afterは仮想継続の状況価値で実際の残存得点とは別。打席途中走者イベントを公式イベント表に保持、投手交代は元イベントID/登板IDを保持。未照合293件、状態再現未確認5595件を記録。

相関の全局面・Spearman・VIF・相互情報量・状態内相関は metric_correlations.csv、dependence_vif_mi.csv、conditional_correlations.csv。
参照：MLB [WE](https://www.mlb.com/glossary/advanced-stats/win-expectancy)、[WPA](https://www.mlb.com/glossary/advanced-stats/win-probability-added)、FanGraphs [RE24](https://library.fangraphs.com/misc/re24/)、[LI](https://library.fangraphs.com/misc/li/)。
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。
