# 固定起点と持続性

| family | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| h10_common | 0 | 11 | 1 |
| h1_5 | 1 | 96 | 3 |
| h6_10 | 1 | 96 | 3 |

| domain | h | baseline | model | validation | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | 5 | B00 | B07 | 16401 | -0.000141 | -0.000223 | -0.000053 | 0.037046 | improved |
| reach | 3 | B00 | B08 | 16910 | 0.000158 | 0.000074 | 0.000244 | 0.026472 | worse |
| strikeout | 1 | B00 | B06 | 17240 | 0.000080 | 0.000034 | 0.000126 | 0.037046 | worse |
| batter_action | 5 | B00 | B06 | 16348 | 0.000044 | 0.000016 | 0.000071 | 0.037046 | worse |
| batter_action | 7 | B00 | B07 | 15688 | 0.000099 | 0.000053 | 0.000144 | 0.000542 | worse |
| batter_action | 9 | B01 | B16 | 14917 | -0.000152 | -0.000213 | -0.000098 | 0.000041 | improved |
| batter_action | 10 | B00 | B06 | 14494 | 0.000213 | 0.000124 | 0.000304 | 0.000255 | worse |
| batter_action | 10 | B00 | B07 | 14494 | 0.000127 | 0.000053 | 0.000212 | 0.042456 | worse |
| reach | 3 | B00 | B07 | 14561 | 0.000195 | 0.000080 | 0.000298 | 0.005133 | worse |

| domain | adjustment | h1_effect | h1_q | linear_slope | sign_consistent | empirical_half_life | reason |
| --- | --- | --- | --- | --- | --- | --- | --- |
| batter_action | S | 0.009532 | 0.109236 | -0.000148 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| batter_action | SH | -0.015117 | 0.261507 | 0.002442 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| pitcher_action | S | 0.022307 | 0.871632 | 0.002931 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| pitcher_action | SH | -0.001984 | 0.982789 | -0.001508 | True | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| reach | S | 0.000535 | 0.992444 | -0.000334 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| reach | SH | 0.001417 | 0.881969 | -0.001126 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| score | S | 0.000774 | 0.801424 | -0.000210 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| score | SH | 0.015544 | 0.002853 | -0.001214 | True | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| strikeout | S | -0.002491 | 0.707224 | -0.000175 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |
| strikeout | SH | 0.007784 | 0.775214 | -0.001151 | False | — | no stable replicated contiguous predictive and statistical duration; no forced half-life |

固定起点は同一攻撃チームの完了PA、速度/初球は未来PAとポインタにより照合、観測機会なしは欠測。主体別PA観測率 horizon_observation_counts.csv。h10共通は代表3領域。累積結果は追加Y、逐次更新では最新起点情報を使うため固定起点の寿命と区別。数学的半減期ρ=.7で1.94更新、実証期間は未確立。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。


## 追加の起点・同一情報範囲監査

同一の未来PAのYを順序キーで対応させた固定起点と逐次更新の比較（新版S）。逐次更新は未来PA直前の状態と新履歴を利用するため、履歴効果の持続を実証した比較とは解釈できない。

| domain | h | n | difference | ci_low | ci_high | q_value |
| --- | --- | --- | --- | --- | --- | --- |
| score | 3 | 13928 | -0.061928 | -0.069230 | -0.055249 | 0.000000 |
| score | 5 | 12092 | -0.071357 | -0.078948 | -0.064050 | 0.000000 |
| reach | 3 | 13931 | -0.033071 | -0.037242 | -0.028960 | 0.000000 |
| reach | 5 | 12095 | -0.032272 | -0.036552 | -0.028102 | 0.000000 |
| strikeout | 3 | 13931 | -0.016003 | -0.018776 | -0.013372 | 0.000000 |
| strikeout | 5 | 12095 | -0.016513 | -0.019376 | -0.013700 | 0.000000 |

同一20完了PAの実時間とカウント減衰、完全prefixのみの単純全累積感度。prefix条件による選択を明示し、主共通5PAとは別の探索比較。

| comparison | validation | difference | ci_low | ci_high | q_value |
| --- | --- | --- | --- | --- | --- |
| elapsed five-minute vs count exponential, same 20 PA | 7180 | -0.000036 | -0.000160 | 0.000093 | 0.574797 |
| full game cumulative known prefix vs S | 7147 | -0.000544 | -0.000951 | -0.000090 | 0.029952 |
