# 数式仕様

$$w_t=WPA_t/\sigma_W,\quad r_t=RE24_t/\sigma_R$$
$$C_t=\alpha w_t+(1-\alpha)r_t,\quad F_t=\rho^{\Delta n_t}F_{t-1}+C_t$$

| id | formula | model |
| --- | --- | --- |
| N01 | WPA only | B03 |
| N02 | RE24 only | B04 |
| N03 | equal mix | B06 |
| N04 | weight selection | N08_domain |
| N05 | fixed window | B06 |
| N06 | fixed exponential | B07 |
| N07 | domain decay | N07_rho_only |
| N08 | joint weights/decay | N08_shared |
| N09 | W/R shared | B08 |
| N10 | W/R different | N10_Wfast |
| N11 | LI weighted | B09 |
| N12 | state C | N12 |
| N13 | state decay | N13_joint |
| N14 | positive/negative | B11 |
| N15 | offense/defense | B12 |
| N16 | elapsed-time | B13 |
| N17 | event origin | B14 |
| N18 | residual mixing | B15 |
| N19 | alternative kernel | N19_linear |

完了PAでΔn=1、runner-only区間で0。同一チーム視点・未知Cで観測区間終了。固定1/3/5/10/20、指数ρ0〜1、分離、正負、攻守、LI、状態、実時間、イベント、残差、非指数。N06は.5/.7。N04/N07は単独選択、N08は同時探索。EMAは定数倍、ρ=1で通常EMAは0増分となり区別、B=0欠測。20PAラグと有限指数は同一集合。N07_newは同時探索ρを固定αに適用した感度、独立ρ選択はseparate_parameter_comparisons_final.csv。N12/13全係数の連続推定は未実施。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。
