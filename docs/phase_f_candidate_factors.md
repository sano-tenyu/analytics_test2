# 履歴候補

## 状態調整後の関連

| hypothesis_id | effect | ci_low | ci_high | q_value | classification |
|---|---|---|---|---|---|
| 10 | -0.074607 | -0.1233 | -0.02591 | 0.020727 | negative_association |
| 20 | -0.036656 | -0.060552 | -0.012759 | 0.020727 | negative_association |
| 21 | 0.021222 | 0.0067851 | 0.035659 | 0.024565 | positive_association |
| 26 | 0.043991 | 0.01631 | 0.071672 | 0.020727 | positive_association |
| 27 | 0.018156 | 0.0092286 | 0.027084 | 0.0020824 | positive_association |

## Hの単変量スクリーニング

| feature | n | missing_rate | simple_correlation | within_S_correlation | max_abs_other_H_correlation | assessment |
|---|---|---|---|---|---|---|
| half_hit_by_pitch_last_5pa | 6565 | 0.93676 | -0.027431 | -0.037859 | 1 | overlapping_information |
| half_swings_last_5pa | 6565 | 0.93676 | -0.02836 | -0.031805 | 1 | overlapping_information |
| half_whiffs_last_5pa | 6565 | 0.93676 | -0.031096 | -0.030335 | 1 | overlapping_information |
| half_pitch_type_ST_last_5pa | 6565 | 0.93676 | -0.020286 | -0.029407 | 1 | overlapping_information |
| runner_3b_reach_method==force_out | 9437 | 0.90909 | -0.026089 | -0.028424 | 0.20858 | carry_to_G_H |
| half_fouls_last_5pa | 6565 | 0.93676 | -0.02455 | -0.024955 | 1 | overlapping_information |
| half_first_physical_trials_last_5pa | 6565 | 0.93676 | 0.024378 | 0.024717 | 1 | overlapping_information |
| half_pitch_type_FO_last_5pa | 6565 | 0.93676 | 0.0047846 | 0.024651 | 1 | overlapping_information |
| half_in_zone_last_5pa | 6565 | 0.93676 | -0.020248 | -0.023619 | 1 | overlapping_information |
| half_plate_z_sum_last_5pa | 6565 | 0.93676 | -0.01932 | -0.02138 | 1 | overlapping_information |
| half_pitch_type_PO_last_5pa | 6565 | 0.93676 | -0.012008 | -0.021144 | 1 | overlapping_information |
| mean_speed_last_5pa | 86785 | 0.16399 | -0.023275 | -0.02097 | 0.91935 | carry_to_G_H |
| pa_since_last_caught_stealing | 8907 | 0.9142 | -0.0212 | -0.020828 | 0.43292 | carry_to_G_H |
| runner_3b_reach_method==fielders_choice | 9437 | 0.90909 | 0.019179 | 0.020572 | 0.13819 | carry_to_G_H |
| half_double_plays_last_5pa | 6565 | 0.93676 | 0.015039 | 0.020313 | 1 | overlapping_information |
| half_runs_last_5pa | 6565 | 0.93676 | -0.0091063 | -0.019768 | 1 | overlapping_information |
| half_whiffs_last_3pa | 29938 | 0.7116 | -0.020794 | -0.019608 | 1 | overlapping_information |
| half_speed_sum_last_5pa | 6565 | 0.93676 | -0.021745 | -0.018986 | 1 | overlapping_information |
| half_plate_z_sq_last_5pa | 6565 | 0.93676 | -0.014272 | -0.018903 | 1 | overlapping_information |
| half_automatic_calls_last_5pa | 6565 | 0.93676 | -0.017503 | -0.018792 | 1 | overlapping_information |
| half_actual_pitches_last_5pa | 6565 | 0.93676 | -0.021549 | -0.018369 | 1 | overlapping_information |
| pa_since_pinch_runner | 2667 | 0.97431 | -0.017547 | -0.01809 | 0.33593 | carry_to_G_H |
| half_plate_x_n_last_5pa | 6565 | 0.93676 | -0.021268 | -0.017991 | 1 | overlapping_information |
| half_speed_n_last_5pa | 6565 | 0.93676 | -0.021268 | -0.017991 | 1 | overlapping_information |
| half_plate_z_n_last_5pa | 6565 | 0.93676 | -0.021268 | -0.017991 | 1 | overlapping_information |
| half_reached_last_5pa | 6565 | 0.93676 | 0.015779 | 0.017953 | 1 | overlapping_information |
| mean_speed_last_3pa | 93551 | 0.098807 | -0.020589 | -0.017931 | 0.91935 | carry_to_G_H |
| mean_speed_last_1pa | 100164 | 0.035103 | -0.019484 | -0.017741 | 0.73893 | carry_to_G_H |
| half_chases_last_5pa | 6565 | 0.93676 | -0.02127 | -0.015901 | 1 | overlapping_information |
| runner_3b_reach_method==hit_by_pitch | 9437 | 0.90909 | 0.019549 | 0.015896 | 0.53207 | carry_to_G_H |

この相関は同じS層の平均との差を用いた記述量。多変量モデルの追加予測価値はG/H/Iで検証する。強い重複・小さい単純相関だけで候補を捨てない。H1イニング間、H2到達経路、H3得点・WE推移、H4連続性、H5行動、H6介入、H7経過時間を持ち越す。仮説12は最終勝者で後から分けた記述分析で、予測特徴量の効果量とは別に解釈する。