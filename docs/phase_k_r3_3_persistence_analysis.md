# 持続性

| estimand | comparisons | improved | min_h | max_h |
| --- | --- | --- | --- | --- |
| cumulative_lead_maintenance | 8 | 0 | 1 | 8 |
| individual_existing | 96 | 0 | 1 | 10 |
| individual_scoring_confirmed_D2 | 50 | 0 | 1 | 10 |

固定起点154仕様の補正後改善0。1〜5PA主範囲、6〜10PA補助範囲。Yは個別結果と累積結果に分離。共通h5/h10 cohortの感度88仕様は common_cohort_persistence_final.csv。

| id | scope | split | n |
| --- | --- | --- | --- |
| P01 | common_h5 | train | 26243 |
| P01 | common_h5 | validation | 5615 |
| P01 | common_h10 | train | 22555 |
| P01 | common_h10 | validation | 4832 |
| P04 | common_h5 | train | 18609 |
| P04 | common_h5 | validation | 3938 |
| P04 | common_h10 | train | 15722 |
| P04 | common_h10 | validation | 3328 |
| P05 | common_h5 | train | 478 |
| P05 | common_h5 | validation | 101 |
| P05 | common_h10 | train | 56 |
| P05 | common_h10 | validation | 17 |
| P06-B | common_h5 | train | 492 |
| P06-B | common_h5 | validation | 124 |
| P06-B | common_h10 | train | 34 |
| P06-B | common_h10 | validation | 2 |
| P07 | common_h5 | train | 7925 |
| P07 | common_h5 | validation | 984 |

| id | n | axis | lag1_pearson | lag1_spearman | overlapping_history_possible |
| --- | --- | --- | --- | --- | --- |
| P01 | 5333 | same_game_team_origin | 0.035831 | 0.053372 | False |
| P02 | 3671 | same_game_team_origin | 0.028242 | 0.035879 | False |
| P03 | 3671 | same_game_team_origin | 0.067200 | 0.078269 | False |
| P04 | 3584 | same_game_team_origin | 0.026621 | 0.053177 | False |
| P05 | 8 | same_game_team_origin | -0.184170 | -0.285714 | False |
| P06-A | 3 | same_game_team_origin | 0.715179 | 0.500000 | False |
| P06-B | 285 | same_game_team_origin | -0.009125 | 0.068447 | False |
| P06-C | 285 | same_game_team_origin | 0.084740 | 0.036720 | False |
| P07 | 1907 | pitcher_appearance | 0.674257 | 0.704793 | True |
| P08 | 1928 | same_game_team_origin | 0.044089 | 0.299374 | False |
| P12 | 1184 | same_game_team_origin | 0.044111 | 0.129693 | False |

更新型は半イニング・登板・登板間の時間順を維持する。相関には重複履歴の機械的依存があるため、継続時間・減衰・反転・半減期の確定は保留。全投球の更新型Mおよび全仮説の登板間評価は未実施。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。
