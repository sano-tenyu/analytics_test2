# 6領域

| domain | improved | unconfirmed | worse |
| --- | --- | --- | --- |
| batter_action | 2 | 36 | 0 |
| pitcher_action | 0 | 37 | 1 |
| reach | 0 | 38 | 0 |
| score | 0 | 38 | 0 |
| strikeout | 0 | 37 | 1 |

| domain | target | kind | train | validation | train_games | validation_games |
| --- | --- | --- | --- | --- | --- | --- |
| score | J_Y_score_1 | binary | 62433 | 17236 | 1376 | 364 |
| reach | J_Y_reach_1 | binary | 62444 | 17240 | 1376 | 364 |
| strikeout | J_Y_strikeout_1 | binary | 62444 | 17240 | 1376 | 364 |
| batter_action | Y_first_pitch_swing | binary | 62444 | 17240 | 1376 | 364 |
| pitcher_action | Y_avg_velocity | continuous | 62386 | 17240 | 1376 | 364 |
| runs | J_Y_runs_1 | count | 62433 | 17236 | 1376 | 364 |
| score_half | Y_current_half_inning_score_flag | binary | 62444 | 17240 | 1376 | 364 |
| score_next_attack | Y_next_offensive_inning_score_flag | binary | 59415 | 16411 | 1376 | 364 |
| reach_count3 | reach_count3 | count | 61230 | 16910 | 1376 | 364 |
| K_count3 | K_count3 | count | 61230 | 16910 | 1376 | 364 |
| score_any5 | score_any5 | binary | 59379 | 16385 | 1376 | 364 |
| swing_rate | swing_rate | continuous | 62444 | 17240 | 1376 | 364 |
| chase_rate | chase_rate | continuous | 50924 | 14104 | 1376 | 364 |
| zone_swing_rate | zone_swing_rate | continuous | 58001 | 16031 | 1376 | 364 |
| whiff_rate | whiff_rate | continuous | 59492 | 16415 | 1376 | 364 |
| strike_rate | strike_rate | continuous | 62444 | 17240 | 1376 | 364 |
| FF_share | FF_share | continuous | 62386 | 17240 | 1376 | 364 |

| domain | baseline | model | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | bootstrap | boot_improvement | boot_worsening | MDE80 | relative_CI_low | relative_CI_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | S | team | 44251 | 12395 | 0.213412 | 0.213586 | 0.000174 | -0.000814 | -0.000103 | 0.000458 | 0.231690 | 363 | 1000 | 0.121000 | 0.879000 | 0.000407 | -0.000482 | 0.002145 | 0.519825 | unconfirmed |
| score | S | personal | 44251 | 12395 | 0.213412 | 0.213461 | 0.000049 | -0.000229 | -0.000065 | 0.000169 | 0.420655 | 363 | 1000 | 0.204000 | 0.796000 | 0.000170 | -0.000305 | 0.000792 | 0.560873 | unconfirmed |
| score | personal | team_personal | 44251 | 12395 | 0.213461 | 0.213596 | 0.000136 | -0.000636 | -0.000130 | 0.000424 | 0.346550 | 363 | 1000 | 0.163000 | 0.837000 | 0.000404 | -0.000609 | 0.001987 | 0.519825 | unconfirmed |
| batter_action | S | team | 44260 | 12398 | 0.624654 | 0.624462 | -0.000192 | 0.000307 | -0.000572 | 0.000130 | 0.266549 | 363 | 1000 | 0.881000 | 0.119000 | 0.000484 | -0.000916 | 0.000208 | 0.519825 | unconfirmed |
| batter_action | S | personal | 44260 | 12398 | 0.624654 | 0.624493 | -0.000162 | 0.000259 | -0.000397 | 0.000075 | 0.190276 | 363 | 1000 | 0.904000 | 0.096000 | 0.000346 | -0.000635 | 0.000120 | 0.519825 | unconfirmed |
| batter_action | personal | team_personal | 44260 | 12398 | 0.624493 | 0.624300 | -0.000192 | 0.000308 | -0.000567 | 0.000137 | 0.268085 | 363 | 1000 | 0.874000 | 0.126000 | 0.000486 | -0.000908 | 0.000219 | 0.519825 | unconfirmed |
| pitcher_action | S | team | 45239 | 12471 | 3.744003 | 3.743928 | -0.000075 | 0.000020 | -0.000298 | 0.000139 | 0.515445 | 364 | 1000 | 0.740000 | 0.260000 | 0.000324 | -0.000080 | 0.000037 | 0.618534 | unconfirmed |
| pitcher_action | S | personal | 45239 | 12471 | 3.744003 | 3.743621 | -0.000381 | 0.000102 | -0.001111 | 0.000401 | 0.330702 | 364 | 1000 | 0.851000 | 0.149000 | 0.001098 | -0.000297 | 0.000107 | 0.519825 | unconfirmed |
| pitcher_action | personal | team_personal | 45239 | 12471 | 3.743621 | 3.743631 | 0.000009 | -0.000002 | -0.000007 | 0.000026 | 0.266895 | 364 | 1000 | 0.139000 | 0.861000 | 0.000023 | -0.000002 | 0.000007 | 0.519825 | unconfirmed |
| strikeout | S | team | 45283 | 12471 | 0.499728 | 0.499696 | -0.000033 | 0.000065 | -0.000161 | 0.000095 | 0.625052 | 364 | 1000 | 0.702000 | 0.298000 | 0.000188 | -0.000322 | 0.000190 | 0.681875 | unconfirmed |
| strikeout | S | personal | 45283 | 12471 | 0.499728 | 0.499586 | -0.000143 | 0.000285 | -0.000301 | 0.000008 | 0.073238 | 364 | 1000 | 0.968000 | 0.032000 | 0.000223 | -0.000603 | 0.000015 | 0.519825 | unconfirmed |
| strikeout | personal | team_personal | 45283 | 12471 | 0.499586 | 0.499579 | -0.000007 | 0.000013 | -0.000088 | 0.000074 | 0.870003 | 364 | 1000 | 0.581000 | 0.419000 | 0.000113 | -0.000177 | 0.000149 | 0.870003 | unconfirmed |

| baseline | model | train | validation | s_loss | h_loss | difference | relative_improvement | ci_low | ci_high | p_value | clusters | bootstrap | boot_improvement | boot_worsening | MDE80 | relative_CI_low | relative_CI_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S | SH | 4613 | 1327 | 0.604996 | 0.599127 | -0.005869 | 0.009701 | -0.011034 | -0.000733 | 0.029019 | 397 | 1000 | 0.991000 | 0.009000 | 0.007532 | -0.018238 | -0.001211 | 0.087057 | unconfirmed |
| S | SF | 4613 | 1327 | 0.604996 | 0.604995 | -0.000001 | 0.000001 | -0.000152 | 0.000144 | 0.991430 | 397 | 1000 | 0.506000 | 0.494000 | 0.000214 | -0.000251 | 0.000238 | 0.991430 | unconfirmed |
| SH | SHF | 4613 | 1327 | 0.599127 | 0.599461 | 0.000333 | -0.000556 | -0.000442 | 0.001013 | 0.368618 | 397 | 1000 | 0.177000 | 0.823000 | 0.001039 | -0.000738 | 0.001691 | 0.552926 | unconfirmed |

意思決定は過去の公式記録件数のみ、選択可能な行動の分母がなく予測検証不能。チーム対個人は共通観測に限定、登板間P07は同日順序不確実な起点を除外。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

意思決定の後期学習・検証における公式イベント種別の記述件数を decision_event_counts.csv に保存。適格な選択集合は未整備。
