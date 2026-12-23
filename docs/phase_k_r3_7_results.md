# K-R3-7 総合結果（B：条件付き完了）

K-R3-7、2026-12-24、development_17、HEAD/main 6f33a46。研究定義「流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。」を維持。

固定2,069試合、703,144公式イベント、608,450実投球、156,555完了PA、17,577登板。初期328試合を予測学習から除外。主要140比較と主固定起点h1〜5の60比較は改善0件。統計的関連30比較のBH後有意0件。補助得点数に改善候補、h10に単発改善、遠い一部h悪化。支持が得られないことと工程完了を区別。

| item | value |
| --- | --- |
| status | B |
| branch | development_17 |
| head | 6f33a4654b33598cfeabe086707a58347a01d4ba |
| main | 6f33a4654b33598cfeabe086707a58347a01d4ba |
| final360_content_reads | 0 |
| train_reference_games | 328 |
| train_post_reference_games | 1377 |
| validation_games | 364 |
| main_comparisons | 140 |
| comparisons | 541 |
| main_improved | 0 |
| main_worse | 0 |
| main_unconfirmed | 140 |
| independent_audit_passed | 91 |
| independent_audit_failed | 0 |
| tests_passed | 226 |
| tests_failed | 0 |
| initial_skipped | 16 |
| relocated_passed | 16 |
| training_bootstrap_reps | 100 |
| protected_prior_files | 71 |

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

# 時間構造仕様

$$F_t=\rho^{\Delta n_t}F_{t-1}+C_t$$
$$K(d)=\exp(-\lambda d),\quad t_{1/2}=\log(2)/\lambda$$

| id | formula | parameters |
| --- | --- | --- |
| T01 | F_t=F_(t-1)+C_t | known contiguous segment; full-prefix sensitivity |
| T02 | sum last k completed PA | k=1,3,5,10,20, runner-only events retained |
| T03 | F_t=rho^delta F_(t-1)+C_t | rho 0,.25,.5,.7,.8,.9,.95,.98,1; sum/EMA/normalized |
| T04 | sum 2^(-seconds/half_life) C_i | 0.5/1/3/5/10/20/30/60 minutes, max20 PA |
| T05 | Fplus=rho+ Fplus+Cplus, Fminus=rho- Fminus+Cminus | five fixed pairs, separate/net; a+=a-=1 |
| T06 | F_W=rho_W F_W+w; F_R=rho_R F_R+r | same .8 or .5/.9; four component |
| T07 | O=rho O+I_OC; D=rho D+I_DC | all/own clocks; transfer diagonal .8, cross .1 |
| T08 | rho_t=f(previous completed state) | margin, LI, WE, RE, joint; state C separately |
| T09 | sum past event amplitude*rho^age | event union, C once, fixed sign comparison |
| T10 | observed states then transitions | 3 state/hysteresis/online confirmation; HMM design only |

C=N02等重み (WPA/sw+RE24/sr)/2。ホーム視点に一度統一、起点の打撃チーム視点へ反転。完了PAならΔn=1、未完了走者区間は0。未知Cで観測区間終了。起点は次区間開始前、前区間post値。T08は前完了状態、条件欠測フォールバック.8。T07行列の固有値 .9/.7。F09〜F11前工程候補や潜在モデルは後続。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# 減衰と蓄積

| domain | rho | relative_loss | shared_rho | half_life |
| --- | --- | --- | --- | --- |
| batter_action | 0.800000 | -0.000644 | 0.700000 | 3.106284 |
| pitcher_action | 0.980000 | -0.000021 | 0.700000 | 34.309618 |
| reach | 0.250000 | 0.000043 | 0.700000 | 0.500000 |
| score | 0.700000 | -0.000533 | 0.700000 | 1.943358 |
| strikeout | 1.000000 | -0.000177 | 0.700000 | inf |

| rho | half_life_updates | EMA_at_one |
| --- | --- | --- |
| 0.000000 | 0.000000 | defined |
| 0.250000 | 0.500000 | defined |
| 0.500000 | 1.000000 | defined |
| 0.700000 | 1.943358 | defined |
| 0.800000 | 3.106284 | defined |
| 0.900000 | 6.578813 | defined |
| 0.950000 | 13.513407 | defined |
| 0.980000 | 34.309618 | defined |
| 1.000000 | inf | undefined as averaging limit |

| rho | theoretical_half_life | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.673762 | 1.755344 | 24743 | 7180 | 0.212120 | 0.212369 | 0.000248 | -0.001170 | -0.000261 | 0.000801 | 0.343791 | 334 | 0.343791 | unconfirmed |

| baseline | model | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| count exponential 20 | elapsed 5 min half-life 20 | 24743 | 7180 | 0.212372 | 0.212348 | -0.000024 | 0.000115 | -0.000166 | 0.000105 | 0.717834 | 334 | 0.717834 | unconfirmed |

| spec | group | n_train | n_validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T01 complete prefix | complete_prefix | 26411 | 7147 | 0.208719 | 0.208203 | -0.000516 | 0.002471 | -0.000922 | -0.000105 | 0.013014 | 305 | 0.013014 | improved |
| T04 0.5 min | time | 62430 | 17236 | 0.208915 | 0.208889 | -0.000026 | 0.000123 | -0.000080 | 0.000031 | 0.382730 | 364 | 0.956003 | unconfirmed |
| T04 1 min | time | 62430 | 17236 | 0.208915 | 0.208904 | -0.000010 | 0.000049 | -0.000109 | 0.000085 | 0.834125 | 364 | 0.956003 | unconfirmed |
| T04 3 min | time | 62430 | 17236 | 0.208915 | 0.208914 | -0.000001 | 0.000005 | -0.000144 | 0.000139 | 0.988793 | 364 | 0.988793 | unconfirmed |
| T04 5 min | time | 62430 | 17236 | 0.208915 | 0.208969 | 0.000055 | -0.000262 | -0.000072 | 0.000190 | 0.419824 | 364 | 0.956003 | unconfirmed |
| T04 10 min | time | 62430 | 17236 | 0.208915 | 0.208904 | -0.000010 | 0.000049 | -0.000110 | 0.000096 | 0.849781 | 364 | 0.956003 | unconfirmed |
| T04 20 min | time | 62430 | 17236 | 0.208915 | 0.208858 | -0.000057 | 0.000271 | -0.000140 | 0.000022 | 0.198087 | 364 | 0.956003 | unconfirmed |
| T04 30 min | time | 62430 | 17236 | 0.208915 | 0.208908 | -0.000006 | 0.000031 | -0.000061 | 0.000058 | 0.840664 | 364 | 0.956003 | unconfirmed |
| T04 60 min | time | 62430 | 17236 | 0.208915 | 0.208929 | 0.000014 | -0.000068 | -0.000033 | 0.000069 | 0.605464 | 364 | 0.956003 | unconfirmed |
| T03 count on time cohort | time | 62430 | 17236 | 0.208915 | 0.208943 | 0.000028 | -0.000135 | -0.000143 | 0.000208 | 0.750690 | 364 | 0.956003 | unconfirmed |
| F12 mixture | residual | 47916 | 16631 | 0.207755 | 0.207734 | -0.000021 | 0.000099 | -0.000199 | 0.000189 | 0.830758 | 364 | 0.972261 | unconfirmed |
| T03 only | residual | 47916 | 16631 | 0.207755 | 0.207752 | -0.000003 | 0.000015 | -0.000167 | 0.000190 | 0.972261 | 364 | 0.972261 | unconfirmed |

共通ρは数学的候補、目的変数別選択は異なる。ρ=0は次完了PA更新で消失、1は無減衰。EMAは固定ρで定数倍のため標準化後同じ予測になりうる。固定・線形・指数・べき・ガウス核を比較。実時間は負の間隔の該当窓を除外。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# 非対称性・W/R分離

| baseline | model | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 | T05_equal | 62433 | 17236 | 0.208925 | 0.208954 | 0.000029 | -0.000140 | -0.000128 | 0.000185 | 0.716064 | 364 | 0.992278 | unconfirmed |
| B0 | T05_successfast | 62433 | 17236 | 0.208925 | 0.208876 | -0.000049 | 0.000236 | -0.000183 | 0.000079 | 0.489175 | 364 | 0.992278 | unconfirmed |
| B0 | T05_failurefast | 62433 | 17236 | 0.208925 | 0.208993 | 0.000067 | -0.000322 | -0.000119 | 0.000220 | 0.444587 | 364 | 0.992278 | unconfirmed |
| B0 | T05_bothfast | 62433 | 17236 | 0.208925 | 0.208926 | 0.000001 | -0.000005 | -0.000207 | 0.000172 | 0.992278 | 364 | 0.992278 | unconfirmed |
| B0 | T05_bothslow | 62433 | 17236 | 0.208925 | 0.208874 | -0.000051 | 0.000245 | -0.000167 | 0.000067 | 0.409004 | 364 | 0.992278 | unconfirmed |
| B0 | T06_same | 62433 | 17236 | 0.208925 | 0.208931 | 0.000006 | -0.000029 | -0.000272 | 0.000309 | 0.966726 | 364 | 0.992278 | unconfirmed |
| B0 | T06_Wfast | 62433 | 17236 | 0.208925 | 0.208937 | 0.000011 | -0.000055 | -0.000153 | 0.000176 | 0.893086 | 364 | 0.992278 | unconfirmed |
| B0 | T06_Rfast | 62433 | 17236 | 0.208925 | 0.208900 | -0.000025 | 0.000119 | -0.000302 | 0.000217 | 0.853441 | 364 | 0.992278 | unconfirmed |
| B0 | T06_four | 62433 | 17236 | 0.208925 | 0.208940 | 0.000014 | -0.000069 | -0.000287 | 0.000324 | 0.924707 | 364 | 0.992278 | unconfirmed |
| B0 | alpha25 | 62433 | 17236 | 0.208925 | 0.208946 | 0.000021 | -0.000102 | -0.000159 | 0.000209 | 0.815805 | 364 | 0.992278 | unconfirmed |
| B0 | alpha75 | 62433 | 17236 | 0.208925 | 0.208933 | 0.000008 | -0.000037 | -0.000110 | 0.000129 | 0.900961 | 364 | 0.992278 | unconfirmed |
| B0 | alpha50 | 62433 | 17236 | 0.208925 | 0.208935 | 0.000009 | -0.000045 | -0.000155 | 0.000156 | 0.907571 | 364 | 0.992278 | unconfirmed |
| B0 | remove_WPA | 62433 | 17236 | 0.208925 | 0.208948 | 0.000023 | -0.000108 | -0.000195 | 0.000237 | 0.832033 | 364 | 0.992278 | unconfirmed |
| B0 | remove_RE24 | 62433 | 17236 | 0.208925 | 0.208959 | 0.000033 | -0.000160 | -0.000046 | 0.000114 | 0.413037 | 364 | 0.992278 | unconfirmed |
| T05_equal | T05_successfast | 62433 | 17236 | 0.208954 | 0.208876 | -0.000079 | 0.000376 | -0.000166 | -0.000000 | 0.067182 | 364 | 0.992278 | unconfirmed |
| T05_equal | T05_failurefast | 62433 | 17236 | 0.208954 | 0.208993 | 0.000038 | -0.000182 | -0.000100 | 0.000181 | 0.564937 | 364 | 0.992278 | unconfirmed |
| T06_same | T06_Wfast | 62433 | 17236 | 0.208931 | 0.208937 | 0.000005 | -0.000026 | -0.000223 | 0.000203 | 0.958460 | 364 | 0.992278 | unconfirmed |
| T06_same | T06_Rfast | 62433 | 17236 | 0.208931 | 0.208900 | -0.000031 | 0.000147 | -0.000275 | 0.000206 | 0.801847 | 364 | 0.992278 | unconfirmed |
| T06_same | T06_four | 62433 | 17236 | 0.208931 | 0.208940 | 0.000008 | -0.000041 | -0.000170 | 0.000168 | 0.920749 | 364 | 0.992278 | unconfirmed |
| alpha50 | remove_WPA | 62433 | 17236 | 0.208935 | 0.208948 | 0.000013 | -0.000064 | -0.000063 | 0.000098 | 0.757515 | 364 | 0.992278 | unconfirmed |
| alpha50 | remove_RE24 | 62433 | 17236 | 0.208935 | 0.208959 | 0.000024 | -0.000115 | -0.000065 | 0.000113 | 0.603183 | 364 | 0.992278 | unconfirmed |

正負は指標方向、心理の測定とは異なる。a+=a-=1固定。W/R同ρ・固定αなら蓄積前後の線形統合一致。異ρ比較・四成分を実施。学習foldはcomponent_train_cv.csv。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# 攻守分離・相互作用

| family | baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| linear | B0 | B9 | -0.000037 | -0.000194 | 0.000092 | 0.999962 | unconfirmed |
| linear | B0 | T07_own | -0.000104 | -0.000251 | 0.000034 | 0.980966 | unconfirmed |
| linear | B0 | T07_transfer | -0.000036 | -0.000189 | 0.000103 | 0.980966 | unconfirmed |
| linear | B0 | half_reset | 0.000011 | -0.000143 | 0.000152 | 0.980966 | unconfirmed |
| linear | B0 | half_partial | 0.000054 | -0.000101 | 0.000223 | 0.980966 | unconfirmed |
| linear | B0 | pitcher_reset | -0.000011 | -0.000141 | 0.000132 | 0.980966 | unconfirmed |
| linear | B0 | boundary_partial | 0.000043 | -0.000139 | 0.000232 | 0.980966 | unconfirmed |
| linear | B5 | B9 | -0.000053 | -0.000126 | 0.000009 | 0.770130 | unconfirmed |
| linear | B9 | T07_own | -0.000067 | -0.000128 | -0.000006 | 0.597020 | unconfirmed |
| linear | B9 | T07_transfer | 0.000001 | -0.000055 | 0.000049 | 0.986112 | unconfirmed |
| linear | rho_fixed08 | half_reset | 0.000004 | -0.000099 | 0.000098 | 0.981023 | unconfirmed |
| linear | rho_fixed08 | pitcher_reset | -0.000018 | -0.000118 | 0.000084 | 0.951815 | unconfirmed |
| linear | rho_fixed08 | boundary_partial | 0.000036 | -0.000046 | 0.000112 | 0.914032 | unconfirmed |
| hist | B0 | B9 | 0.000127 | -0.000100 | 0.000346 | 0.923841 | unconfirmed |
| hist | B5 | B9 | 0.000078 | -0.000170 | 0.000349 | 0.951815 | unconfirmed |

同じチーム視点で攻守別、全完了PAで減衰・自側機会だけ減衰を比較。部分リセットρ=.4、完全リセットは切断。伝達係数 .1 は固定試作で因果的伝達は未確立。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# イベント起点

| event | known_when | handling |
| --- | --- | --- |
| single/double/triple/HR | terminal PA | one add per union |
| walk/HBP/K/DP/error | terminal PA | one add per union |
| runs/tie/goahead | official bundle ends | overlapping labels descriptive |
| RISP escape | terminal bundle 3 outs, zero runs in bundle | proxy, full-half zero not established |
| pitching change/half change | actual boundary | state comparison, no causal inference |
| pinch hitter/runner, timeout, mound visits | official event | counts only, choices unavailable |

| event | support_strata | n | exposed | effect | ci_low | ci_high | p_value | clusters | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prior bundle state reversal | 14 | 877 | 29 | -0.039548 | -0.052156 | -0.026940 | 0.000000 | 296 | 0.000000 |

反転後の比較は曝露29件・粗い層別支持域であり名目区間を確証にしない。T09はunionのC一度のみ、固定符号比較。event_origin_summary.csvとdecision_event_registry.csvに分母・公式イベント件数。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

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

# 開始・消失・反転

| spec | on | off | confirm |
| --- | --- | --- | --- |
| fixed1 | 1.000000 | 1.000000 | 1 |
| sd0.5 | 0.680729 | 0.680729 | 1 |
| sd1 | 1.361459 | 1.361459 | 1 |
| sd1.5 | 2.042188 | 2.042188 | 1 |
| sd2 | 2.722918 | 2.722918 | 1 |
| q75 | 1.250584 | 1.250584 | 1 |
| q90 | 2.186270 | 2.186270 | 1 |
| q95 | 2.915499 | 2.915499 | 1 |
| IQR | 0.936195 | 0.936195 | 1 |
| q90_hysteresis | 2.186270 | 1.093135 | 1 |
| q90_confirm3 | 2.186270 | 1.093135 | 3 |

| spec | split | reason | intervals | median_PA | mean_PA | short | median_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| q90 | validation | game_end_censored | 28 | 1.000000 | 1.928571 | 0.714286 | 0.000000 |
| q90 | validation | missing_censored | 119 | 2.000000 | 1.806723 | 0.487395 | 187.182000 |
| q90 | validation | neutral | 1040 | 1.000000 | 2.086538 | 0.540385 | 186.191500 |
| q90 | validation | reversal | 2 | 1.000000 | 1.000000 | 1.000000 | 135.425500 |
| q90_confirm3 | validation | game_end_censored | 12 | 3.500000 | 4.750000 | 0.166667 | 249.779000 |
| q90_confirm3 | validation | missing_censored | 44 | 2.500000 | 3.818182 | 0.318182 | 342.993000 |
| q90_confirm3 | validation | neutral | 237 | 4.000000 | 4.645570 | 0.084388 | 539.733000 |
| q90_hysteresis | validation | game_end_censored | 36 | 1.000000 | 3.805556 | 0.527778 | 0.000000 |
| q90_hysteresis | validation | missing_censored | 181 | 2.000000 | 3.099448 | 0.276243 | 301.100000 |
| q90_hysteresis | validation | neutral | 815 | 3.000000 | 3.957055 | 0.179141 | 385.225000 |
| q90_hysteresis | validation | reversal | 5 | 2.000000 | 2.600000 | 0.400000 | 184.025000 |

閾値は後期学習のみ、q90主、終了off=on/2、3回確認は3回目から開始。直接/中立経由/符号のみ反転を区別。試合終了と欠測は打ち切り。候補状態寿命と実証関連寿命を分離。相対消失・CUSUMは設計候補。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# 固定起点と持続性

| domain | h | beta | ci_low | ci_high | p_value | n | games | observed_fraction | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | 1 | 0.001154 | -0.003094 | 0.005401 | 0.594529 | 17236 | 364 | 0.999768 | 0.743162 |
| reach | 1 | 0.000652 | -0.007108 | 0.008412 | 0.869151 | 17240 | 364 | 1.000000 | 0.995400 |
| strikeout | 1 | -0.002565 | -0.009744 | 0.004614 | 0.483807 | 17240 | 364 | 1.000000 | 0.691152 |
| score | 2 | 0.001498 | -0.003195 | 0.006190 | 0.531640 | 17091 | 364 | 0.991357 | 0.743162 |
| reach | 2 | -0.001383 | -0.010169 | 0.007402 | 0.757600 | 17096 | 364 | 0.991647 | 0.995400 |
| strikeout | 2 | -0.003046 | -0.010852 | 0.004760 | 0.444359 | 17096 | 364 | 0.991647 | 0.691152 |
| score | 3 | 0.004894 | -0.000025 | 0.009813 | 0.051162 | 16905 | 364 | 0.980568 | 0.255809 |
| reach | 3 | 0.007751 | -0.000336 | 0.015837 | 0.060303 | 16910 | 364 | 0.980858 | 0.482967 |
| strikeout | 3 | 0.002996 | -0.004903 | 0.010895 | 0.457197 | 16910 | 364 | 0.980858 | 0.691152 |
| score | 4 | 0.004427 | -0.000589 | 0.009443 | 0.083647 | 16685 | 364 | 0.967807 | 0.278822 |
| reach | 4 | 0.006290 | -0.002166 | 0.014746 | 0.144885 | 16690 | 364 | 0.968097 | 0.482967 |
| strikeout | 4 | 0.003862 | -0.004641 | 0.012366 | 0.373322 | 16690 | 364 | 0.968097 | 0.691152 |
| score | 5 | 0.006198 | 0.000951 | 0.011445 | 0.020598 | 16401 | 364 | 0.951334 | 0.205984 |
| reach | 5 | 0.005511 | -0.003236 | 0.014258 | 0.216875 | 16406 | 364 | 0.951624 | 0.542188 |
| strikeout | 5 | 0.000943 | -0.006893 | 0.008780 | 0.813460 | 16406 | 364 | 0.951624 | 0.903845 |
| score | 6 | 0.003371 | -0.002820 | 0.009563 | 0.285865 | 16091 | 364 | 0.933353 | 0.714663 |
| reach | 6 | 0.000027 | -0.009124 | 0.009178 | 0.995400 | 16095 | 364 | 0.933585 | 0.995400 |
| strikeout | 6 | 0.008891 | 0.001144 | 0.016639 | 0.024483 | 16095 | 364 | 0.933585 | 0.244826 |
| score | 7 | -0.001945 | -0.007875 | 0.003985 | 0.520286 | 15750 | 364 | 0.913573 | 0.743162 |
| reach | 7 | -0.006641 | -0.015570 | 0.002288 | 0.144890 | 15753 | 364 | 0.913747 | 0.482967 |
| strikeout | 7 | 0.003938 | -0.004597 | 0.012474 | 0.365783 | 15753 | 364 | 0.913747 | 0.691152 |
| score | 8 | 0.000570 | -0.005292 | 0.006432 | 0.848799 | 15378 | 364 | 0.891995 | 0.848799 |
| reach | 8 | 0.003894 | -0.005900 | 0.013688 | 0.435808 | 15382 | 364 | 0.892227 | 0.871616 |
| strikeout | 8 | -0.000990 | -0.009010 | 0.007029 | 0.808751 | 15382 | 364 | 0.892227 | 0.903845 |
| score | 9 | 0.002135 | -0.003922 | 0.008191 | 0.489639 | 14978 | 364 | 0.868794 | 0.743162 |
| reach | 9 | 0.001951 | -0.007543 | 0.011444 | 0.687153 | 14980 | 364 | 0.868910 | 0.995400 |
| strikeout | 9 | 0.000157 | -0.007919 | 0.008233 | 0.969603 | 14980 | 364 | 0.868910 | 0.969603 |
| score | 10 | 0.001359 | -0.004993 | 0.007711 | 0.675010 | 14558 | 364 | 0.844432 | 0.750011 |
| reach | 10 | -0.000586 | -0.009926 | 0.008754 | 0.902149 | 14561 | 364 | 0.844606 | 0.995400 |
| strikeout | 10 | -0.007246 | -0.014636 | 0.000143 | 0.054593 | 14561 | 364 | 0.844606 | 0.272967 |

| domain | h1_beta | h1_q | sign_consistent | linear_slope | linear_rmse | empirical_half_life | reason |
| --- | --- | --- | --- | --- | --- | --- | --- |
| reach | 0.000652 | 0.995400 | False | -0.000311 | 0.003966 | — | initial/sustained effect unestablished; no forced exponential fit |
| score | 0.001154 | 0.743162 | False | -0.000226 | 0.002173 | — | initial/sustained effect unestablished; no forced exponential fit |
| strikeout | -0.002565 | 0.691152 | False | -0.000191 | 0.004253 | — | initial/sustained effect unestablished; no forced exponential fit |

| domain | target | validation | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | 17236 | 0.000015 | -0.000154 | 0.000190 | 0.943186 | unconfirmed |
| reach | J_Y_reach_1 | 17240 | 0.000113 | 0.000006 | 0.000212 | 0.280623 | unconfirmed |
| strikeout | J_Y_strikeout_1 | 17240 | -0.000002 | -0.000052 | 0.000055 | 0.963086 | unconfirmed |
| score | J_Y_score_2 | 17091 | -0.000062 | -0.000125 | 0.000002 | 0.295895 | unconfirmed |
| reach | J_Y_reach_2 | 17096 | -0.000011 | -0.000038 | 0.000012 | 0.669366 | unconfirmed |
| strikeout | J_Y_strikeout_2 | 17096 | 0.000008 | -0.000023 | 0.000036 | 0.823670 | unconfirmed |
| score | J_Y_score_3 | 16905 | -0.000029 | -0.000080 | 0.000023 | 0.669366 | unconfirmed |
| reach | J_Y_reach_3 | 16910 | 0.000044 | -0.000041 | 0.000131 | 0.669366 | unconfirmed |
| strikeout | J_Y_strikeout_3 | 16910 | -0.000014 | -0.000046 | 0.000018 | 0.669366 | unconfirmed |
| score | J_Y_score_4 | 16685 | -0.000064 | -0.000169 | 0.000051 | 0.669366 | unconfirmed |
| reach | J_Y_reach_4 | 16690 | -0.000015 | -0.000046 | 0.000019 | 0.669366 | unconfirmed |
| strikeout | J_Y_strikeout_4 | 16690 | 0.000043 | -0.000014 | 0.000094 | 0.549489 | unconfirmed |
| score | J_Y_score_5 | 16401 | -0.000012 | -0.000048 | 0.000020 | 0.769619 | unconfirmed |
| reach | J_Y_reach_5 | 16406 | 0.000055 | -0.000067 | 0.000165 | 0.669366 | unconfirmed |
| strikeout | J_Y_strikeout_5 | 16406 | 0.000039 | -0.000078 | 0.000143 | 0.769619 | unconfirmed |
| score | J_Y_score_6 | 16091 | 0.000011 | -0.000056 | 0.000089 | 0.921962 | unconfirmed |
| reach | J_Y_reach_6 | 16095 | -0.000004 | -0.000134 | 0.000139 | 0.984041 | unconfirmed |
| strikeout | J_Y_strikeout_6 | 16095 | 0.000066 | 0.000029 | 0.000106 | 0.014992 | worse |
| score | J_Y_score_7 | 15750 | 0.000021 | -0.000011 | 0.000054 | 0.690182 | unconfirmed |
| reach | J_Y_reach_7 | 15753 | 0.000002 | -0.000051 | 0.000052 | 0.984041 | unconfirmed |
| strikeout | J_Y_strikeout_7 | 15753 | 0.000121 | -0.000017 | 0.000265 | 0.469108 | unconfirmed |
| score | J_Y_score_8 | 15378 | 0.000016 | -0.000055 | 0.000098 | 0.890263 | unconfirmed |
| reach | J_Y_reach_8 | 15382 | -0.000014 | -0.000151 | 0.000125 | 0.956123 | unconfirmed |
| strikeout | J_Y_strikeout_8 | 15382 | 0.000021 | -0.000113 | 0.000181 | 0.921962 | unconfirmed |
| score | J_Y_score_9 | 14978 | 0.000006 | -0.000026 | 0.000039 | 0.921485 | unconfirmed |
| reach | J_Y_reach_9 | 14980 | 0.000036 | 0.000013 | 0.000062 | 0.081645 | unconfirmed |
| strikeout | J_Y_strikeout_9 | 14980 | 0.000010 | -0.000035 | 0.000052 | 0.890263 | unconfirmed |
| score | J_Y_score_10 | 14558 | 0.000043 | -0.000034 | 0.000132 | 0.763150 | unconfirmed |
| reach | J_Y_reach_10 | 14561 | 0.000036 | -0.000018 | 0.000084 | 0.644971 | unconfirmed |
| strikeout | J_Y_strikeout_10 | 14561 | 0.000015 | -0.000019 | 0.000045 | 0.763150 | unconfirmed |

| h | train_fixed | train_updated | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | 61203 | 62433 | 13925 | 0.275731 | 0.213741 | -0.061990 | 0.224821 | -0.069859 | -0.055039 | 0.000000 | 364 | 0.000000 | improved |
| 5 | 59427 | 62433 | 12089 | 0.281708 | 0.210301 | -0.071407 | 0.253477 | -0.078568 | -0.063387 | 0.000000 | 363 | 0.000000 | improved |

統計的関連は学習S予測と学習F期待値の残差で調整した確率差/学習Fの1SD、検証試合クラスタ。h1は起点直後の現在PA、h2以降同一攻撃チームの後続完了PA。逐次更新は未来PA直前S/Fを利用、情報集合が異なる。累積Yは全期間結果観測時のみ、h10共通集団は別比較。経験的半減期未確立。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# 数学的妥当性・合成対照

| path | C1 | C2 | sum | rho08 | positive | negative |
| --- | --- | --- | --- | --- | --- | --- |
| A | -0.500000 | 1.500000 | 1.000000 | 1.100000 | 1.500000 | 0.500000 |
| B | 1.500000 | -0.500000 | 1.000000 | 0.700000 | 1.500000 | 0.500000 |

| case | model | difference | ci_low | ci_high | p_value |
| --- | --- | --- | --- | --- | --- |
| — | short | 0.000065 | -0.000066 | 0.000201 | 0.370637 |
| — | long | -0.000013 | -0.000057 | 0.000039 | 0.604323 |
| — | positive+negative | 0.000733 | -0.000205 | 0.001707 | 0.148731 |
| — | state_interaction | 0.000014 | -0.000076 | 0.000120 | 0.782584 |
| short | short | -0.076618 | -0.088043 | -0.065847 | 0.000000 |
| short | long | -0.023139 | -0.029667 | -0.017387 | 0.000000 |
| short | positive+negative | -0.062637 | -0.073211 | -0.051837 | 0.000000 |
| short | state_interaction | -0.041936 | -0.049914 | -0.034413 | 0.000000 |
| long | short | -0.024192 | -0.030519 | -0.018126 | 0.000000 |
| long | long | -0.068675 | -0.080490 | -0.056952 | 0.000000 |
| long | positive+negative | -0.052172 | -0.062466 | -0.042414 | 0.000000 |
| long | state_interaction | -0.040427 | -0.049622 | -0.031992 | 0.000000 |
| asymmetric | short | -0.020183 | -0.027130 | -0.013884 | 0.000000 |
| asymmetric | long | -0.033583 | -0.041141 | -0.026040 | 0.000000 |
| asymmetric | positive+negative | -0.042742 | -0.051124 | -0.033493 | 0.000000 |
| asymmetric | state_interaction | -0.026831 | -0.033726 | -0.019221 | 0.000000 |
| state | short | -0.046554 | -0.055732 | -0.037578 | 0.000000 |
| state | long | -0.035531 | -0.044845 | -0.027000 | 0.000000 |
| state | positive+negative | -0.052352 | -0.061653 | -0.042352 | 0.000000 |
| state | state_interaction | -0.070009 | -0.080954 | -0.057415 | 0.000000 |
| confounding | short | 0.000084 | -0.000723 | 0.000778 | 0.831144 |
| confounding | long | 0.000325 | -0.000496 | 0.001163 | 0.443403 |
| confounding | positive+negative | 0.000211 | -0.000650 | 0.000973 | 0.618141 |
| confounding | state_interaction | 0.000391 | -0.000154 | 0.000958 | 0.197310 |

指数応答ρ^h、半減期log(.5)/log(ρ)。順序、欠測、ρ=0/1、線形性、初期値、ヒステリシスを独立検算。MLB履歴交換はSと野球的可能性の同時保証が未成立、粗い状態調整を別実施。
| analysis | strata | effect | ci_low | ci_high | p_value | n | clusters | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| matched coarse state, F positive vs nonpositive | 190 | 0.001982 | -0.007783 | 0.011746 | 0.690780 | 10056 | 363 | 0.690780 |
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# 予備検証

| split | bundles | games | complete_pa | unknown_C | prefix_known | common5 | common20 | time5 | first_origin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 104311 | 1377 | 104045 | 5349 | 34537 | 78363 | 32681 | 78359 | 103986 |
| validation | 27648 | 364 | 27567 | 1534 | 9231 | 20748 | 8975 | 20748 | 27534 |

| domain | target | train | validation | train_games | validation_games |
| --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | 62433 | 17236 | 1376 | 364 |
| reach | J_Y_reach_1 | 62444 | 17240 | 1376 | 364 |
| strikeout | J_Y_strikeout_1 | 62444 | 17240 | 1376 | 364 |
| batter_action | Y_first_pitch_swing | 62444 | 17240 | 1376 | 364 |
| pitcher_action | Y_avg_velocity | 62386 | 17240 | 1376 | 364 |
| runs | J_Y_runs_1 | 62433 | 17236 | 1376 | 364 |

| comparison_family | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| ablation | 0 | 142 | 0 |
| count_ablation | 6 | 20 | 0 |
| count_primary | 7 | 21 | 0 |
| cumulative | 0 | 6 | 0 |
| h10_common | 0 | 11 | 1 |
| h1_5 | 0 | 60 | 0 |
| h6_10 | 1 | 55 | 4 |
| primary | 0 | 140 | 0 |
| same20 | 0 | 10 | 2 |
| sensitivity | 0 | 43 | 0 |
| time_common | 0 | 12 | 0 |

| domain | unconfirmed |
| --- | --- |
| batter_action | 28 |
| pitcher_action | 28 |
| reach | 28 |
| score | 28 |
| strikeout | 28 |

| domain | target | family | baseline | model | comparison_family | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| runs | J_Y_runs_1 | linear | B0 | B1 | count_primary | -0.008954 | -0.012188 | -0.005706 | 0.000001 | improved |
| runs | J_Y_runs_1 | linear | B0 | B9 | count_primary | -0.002719 | -0.004150 | -0.001360 | 0.001095 | improved |
| runs | J_Y_runs_1 | linear | B0 | B10 | count_primary | -0.001516 | -0.002422 | -0.000628 | 0.005521 | improved |
| runs | J_Y_runs_1 | linear | B0 | B11 | count_primary | -0.002577 | -0.003782 | -0.001342 | 0.000576 | improved |
| runs | J_Y_runs_1 | linear | B0 | B12 | count_primary | -0.009162 | -0.012361 | -0.005985 | 0.000001 | improved |
| runs | J_Y_runs_1 | linear | B0 | B14 | count_primary | -0.001689 | -0.002700 | -0.000546 | 0.008071 | improved |
| runs | J_Y_runs_1 | linear | B0 | B15 | count_primary | -0.003014 | -0.004757 | -0.001170 | 0.003184 | improved |
| runs | J_Y_runs_1 | linear | B5 | B9 | count_ablation | -0.001928 | -0.002729 | -0.001122 | 0.000077 | improved |
| runs | J_Y_runs_1 | linear | B5 | B10 | count_ablation | -0.000726 | -0.001305 | -0.000246 | 0.048265 | improved |
| runs | J_Y_runs_1 | linear | B5 | B11 | count_ablation | -0.001787 | -0.002470 | -0.001056 | 0.000009 | improved |
| runs | J_Y_runs_1 | linear | B8 | B15 | count_ablation | -0.001869 | -0.003188 | -0.000604 | 0.043932 | improved |
| runs | J_Y_runs_1 | hist | B5 | B9 | count_ablation | -0.000744 | -0.001309 | -0.000212 | 0.048265 | improved |
| runs | J_Y_runs_1 | hist | B5 | B11 | count_ablation | -0.000735 | -0.001294 | -0.000126 | 0.048265 | improved |
| reach | J_Y_reach_6 | linear | B1 | B12 | h6_10 | 0.000091 | 0.000038 | 0.000141 | 0.011351 | worse |
| strikeout | J_Y_strikeout_6 | linear | B0 | B5 | h6_10 | 0.000066 | 0.000029 | 0.000106 | 0.014992 | worse |
| strikeout | J_Y_strikeout_6 | linear | B0 | B8 | h6_10 | 0.000112 | 0.000045 | 0.000184 | 0.016123 | worse |
| strikeout | J_Y_strikeout_6 | linear | B1 | B12 | h6_10 | 0.000132 | 0.000079 | 0.000186 | 0.000046 | worse |
| score | J_Y_score_10 | linear | B1 | B12 | h6_10 | -0.000090 | -0.000131 | -0.000055 | 0.000381 | improved |
| strikeout | J_Y_strikeout_3 | linear | B0 | B5 | h10_common | 0.000065 | 0.000033 | 0.000100 | 0.003038 | worse |
| reach | J_Y_reach_1 | linear | B0 | lags20 | same20 | 0.001400 | 0.000695 | 0.002114 | 0.000957 | worse |
| reach | J_Y_reach_1 | linear | exp20 | lags20 | same20 | 0.001303 | 0.000625 | 0.001969 | 0.000957 | worse |

| history | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prior 1 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922943 | 0.000211 | -0.000036 | -0.000759 | 0.001116 | 0.671781 | 364 | 0.895708 | unconfirmed |
| prior 3 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922400 | -0.000331 | 0.000056 | -0.001003 | 0.000345 | 0.353628 | 364 | 0.895708 | unconfirmed |
| prior 5 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922617 | -0.000115 | 0.000019 | -0.000468 | 0.000196 | 0.523978 | 364 | 0.895708 | unconfirmed |
| prior 10 physical pitches, pitcher WPA | 72458 | 19440 | 5.922732 | 5.922738 | 0.000006 | -0.000001 | -0.000282 | 0.000299 | 0.968949 | 364 | 0.968949 | unconfirmed |

| spec | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| app_0.5 | 4613 | 1327 | 0.604996 | 0.605289 | 0.000293 | -0.000485 | 0.000059 | 0.000497 | 0.009427 | 397 | 0.047133 | worse |
| app_0.8 | 4613 | 1327 | 0.604996 | 0.604941 | -0.000055 | 0.000091 | -0.000311 | 0.000144 | 0.629066 | 397 | 0.629066 | unconfirmed |
| app_1 | 4613 | 1327 | 0.604996 | 0.604595 | -0.000401 | 0.000662 | -0.000909 | 0.000052 | 0.119401 | 397 | 0.199002 | unconfirmed |
| days_3 | 4613 | 1327 | 0.604996 | 0.604746 | -0.000250 | 0.000413 | -0.000884 | 0.000379 | 0.458970 | 397 | 0.573712 | unconfirmed |
| days_7 | 4613 | 1327 | 0.604996 | 0.604602 | -0.000394 | 0.000651 | -0.000893 | 0.000123 | 0.113189 | 397 | 0.199002 | unconfirmed |

意思決定は公式記録記述のみ。登板内は現投球球速、前1/3/5/10球投手WPA・カウント・球数・能力・役割調整、順序4の剰余で計算量削減。登板間P07観測実失点0、前登板C観測完備、投手cluster、同日次登板除外。打者個人履歴の代表得点比較は感度表。M_old/M_new/M_incrementalは paired_predictions / fixed_origin_predictions に保存。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# アブレーション・安定性

| baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- |
| B2 | B3 | 0.000037 | -0.000088 | 0.000156 | 0.951815 | unconfirmed |
| B3 | B4 | 0.000033 | -0.000105 | 0.000181 | 0.951815 | unconfirmed |
| B4 | B5 | -0.000028 | -0.000139 | 0.000078 | 0.951815 | unconfirmed |
| B4 | B14 | 0.000062 | -0.000131 | 0.000257 | 0.951815 | unconfirmed |
| B5 | B7 | -0.000065 | -0.000156 | 0.000008 | 0.770130 | unconfirmed |
| B5 | B8 | -0.000010 | -0.000223 | 0.000218 | 0.981023 | unconfirmed |
| B5 | B9 | -0.000053 | -0.000126 | 0.000009 | 0.770130 | unconfirmed |
| B5 | B10 | -0.000027 | -0.000137 | 0.000083 | 0.951815 | unconfirmed |
| B5 | B11 | -0.000084 | -0.000179 | 0.000005 | 0.770130 | unconfirmed |
| B1 | B12 | -0.000121 | -0.000270 | 0.000046 | 0.787337 | unconfirmed |
| B13 | B5 | 0.000382 | 0.000071 | 0.000733 | 0.596709 | unconfirmed |
| B8 | B15 | 0.000025 | -0.000136 | 0.000209 | 0.951815 | unconfirmed |
| B5 | B14 | 0.000090 | -0.000095 | 0.000281 | 0.914032 | unconfirmed |
| rho_fixed08 | T05_equal | 0.000022 | -0.000022 | 0.000071 | 0.914032 | unconfirmed |
| T05_equal | B7 | -0.000079 | -0.000166 | -0.000000 | 0.770130 | unconfirmed |
| T05_equal | T05_reverse | 0.000038 | -0.000100 | 0.000181 | 0.951815 | unconfirmed |
| B9 | T07_own | -0.000067 | -0.000128 | -0.000006 | 0.597020 | unconfirmed |
| B9 | T07_transfer | 0.000001 | -0.000055 | 0.000049 | 0.986112 | unconfirmed |
| rho_fixed08 | F04_REweighted | -0.000028 | -0.000061 | 0.000008 | 0.770130 | unconfirmed |
| rho_fixed08 | T08_stateC | 0.000006 | -0.000063 | 0.000087 | 0.972469 | unconfirmed |
| rho_fixed08 | T08_joint | -0.000012 | -0.000080 | 0.000062 | 0.951815 | unconfirmed |
| B11 | event_fixed | 0.000064 | -0.000053 | 0.000190 | 0.909540 | unconfirmed |
| rho_fixed08 | half_reset | 0.000004 | -0.000099 | 0.000098 | 0.981023 | unconfirmed |
| rho_fixed08 | pitcher_reset | -0.000018 | -0.000118 | 0.000084 | 0.951815 | unconfirmed |
| rho_fixed08 | boundary_partial | 0.000036 | -0.000046 | 0.000112 | 0.914032 | unconfirmed |

| window | train | sign_agreement | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first_two_thirds | 42068 | 0.867603 | 0.209526 | 0.209583 | 0.000057 | -0.000271 | -0.000121 | 0.000234 | 0.537144 | 364 | 0.623648 | unconfirmed |
| last_two_thirds | 41867 | 0.892434 | 0.209107 | 0.209160 | 0.000052 | -0.000250 | -0.000155 | 0.000253 | 0.623648 | 364 | 0.623648 | unconfirmed |

| domain | model | n | sign_agreement | spearman | mean_abs_linear | mean_abs_hist | existing_gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| batter_action | B12 | 17240 | 0.755684 | 0.630690 | 0.016242 | 0.012058 | not_passed |
| batter_action | B14 | 17240 | 0.588805 | 0.289542 | 0.006096 | 0.008613 | not_passed |
| batter_action | B5 | 17240 | 0.677146 | 0.528287 | 0.006093 | 0.008820 | not_passed |
| batter_action | B8 | 17240 | 0.692749 | 0.558811 | 0.007212 | 0.010714 | not_passed |
| batter_action | B9 | 17240 | 0.665313 | 0.501995 | 0.007204 | 0.009948 | not_passed |
| pitcher_action | B12 | 17240 | 0.609455 | 0.286679 | 0.150101 | 0.077755 | not_passed |
| pitcher_action | B14 | 17240 | 0.497100 | 0.015579 | 0.013032 | 0.042220 | not_passed |
| pitcher_action | B5 | 17240 | 0.595824 | 0.273207 | 0.008842 | 0.056837 | not_passed |
| pitcher_action | B8 | 17240 | 0.553132 | 0.115376 | 0.017163 | 0.073420 | not_passed |
| pitcher_action | B9 | 17240 | 0.556090 | 0.119090 | 0.011163 | 0.056449 | not_passed |
| reach | B12 | 17240 | 0.558353 | 0.160462 | 0.007319 | 0.005322 | not_passed |
| reach | B14 | 17240 | 0.524652 | 0.057598 | 0.003087 | 0.005239 | not_passed |
| reach | B5 | 17240 | 0.534049 | 0.108817 | 0.002447 | 0.002719 | not_passed |
| reach | B8 | 17240 | 0.549536 | 0.148046 | 0.002397 | 0.004002 | not_passed |
| reach | B9 | 17240 | 0.471404 | -0.044247 | 0.002472 | 0.004129 | not_passed |
| runs | B12 | 17236 | 0.521583 | 0.055414 | 0.024187 | 0.003620 | not_passed |
| runs | B14 | 17236 | 0.567997 | 0.295308 | 0.007894 | 0.005626 | not_passed |
| runs | B5 | 17236 | 0.527849 | 0.151647 | 0.006504 | 0.002889 | not_passed |
| runs | B8 | 17236 | 0.558250 | 0.224611 | 0.009259 | 0.004479 | not_passed |
| runs | B9 | 17236 | 0.572465 | 0.296525 | 0.010789 | 0.003649 | not_passed |
| score | B12 | 17236 | 0.567533 | 0.184545 | 0.006513 | 0.002658 | not_passed |
| score | B14 | 17236 | 0.612729 | 0.348008 | 0.002957 | 0.003835 | not_passed |
| score | B5 | 17236 | 0.568287 | 0.220233 | 0.001920 | 0.002397 | not_passed |
| score | B8 | 17236 | 0.567185 | 0.200869 | 0.003084 | 0.002498 | not_passed |
| score | B9 | 17236 | 0.596484 | 0.239130 | 0.001704 | 0.003022 | not_passed |
| strikeout | B12 | 17240 | 0.626508 | 0.361307 | 0.008240 | 0.006884 | not_passed |
| strikeout | B14 | 17240 | 0.531845 | 0.122416 | 0.002585 | 0.005455 | not_passed |
| strikeout | B5 | 17240 | 0.585905 | 0.243760 | 0.000961 | 0.004840 | not_passed |
| strikeout | B8 | 17240 | 0.557599 | 0.189011 | 0.001303 | 0.004640 | not_passed |
| strikeout | B9 | 17240 | 0.576160 | 0.162577 | 0.001483 | 0.005394 | not_passed |

代表固定ρの学習試合再抽出 100回、平均損失差 0.000008、負の点推定 43回、符号一致平均 0.802。尺度・ρ選択自体の再抽出は未実施。符号一致0.8以上かつ順位相関0.5以上の既存安定性ゲート維持。全要素の連続再最適化は未実施。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

# K-R3-8への引継ぎ

B：条件付き完了。T02/T03/T06を中心候補、T01など単純基準を維持。時間構造・0.7の共通候補は数学的値、正式寿命や採用決定は保留。

| id | classification | reason |
| --- | --- | --- |
| T01 | B | 基準・望遠和と重複、観測断点は別扱い。 |
| T02 | A | 固定区間・明瞭な解釈、直接ラグ対照。 |
| T03 | A | 共通候補ρと単純指数を保持。 |
| T04 | B | 実時刻利用可、逆転窓・時刻精度の制約。 |
| T05 | B | 正負の相殺を回避、固有減衰は未確立。 |
| T06 | A | W/R分離、同ρ線形一致、異ρ候補。 |
| T07 | B | 攻守時計・相互作用の対照、因果伝達未確立。 |
| T08 | C | 状態依存の独自価値・連続係数推定保留。 |
| T09 | B | イベント集合の記述・予測候補、重複加算回避。 |
| T10 | C | 観測遷移実施、潜在状態識別は後続。 |

| item | constraint | next |
| --- | --- | --- |
| missing | observed-segment versus full-prefix, extra-inning RE missing | coverage sensitivity |
| clock | runner-only updates and timestamp resolution | separate pitch, PA, half clocks |
| real time | 5 reverse gaps; reasons of long gaps not all confirmed | interruptions/replay/visits audit |
| rho | objectives vary, no universal rho | nested future training selection |
| identification | amplitude, normalization and coefficients confounded | fix scale, constrain amplitude |
| stability | 100 fixed parameter refits, no end-to-end selection resampling | nested R3-8 |
| persistence | no stable empirical duration | retain uncertainty and independent L |
| events | 29 exposed reversals in matched subset, sparse uncertainty; escape proxy | full event definitions and valid support |
| decision | choice-set unavailable | description only |
| latent | HMM and state-space not fitted | forward filtering in future |
| reference | WE provenance opaque, fixed early reference | expanding reference sensitivity |
| controls | real history exchange unvalidated | valid matched control or synthetic |
| scope | representative 5 domains plus count/pitch/appearance | remaining targets in R3-8 |
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

既存成果保持、最終360使用0。新規実装、テスト、CSV、図、研究資料を保存。後続工程未開始。
