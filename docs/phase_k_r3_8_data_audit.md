# データ監査

固定2,069試合、公式イベント703,144、実投球608,450、完了PA156,555、登板17,577。初期328試合は参照のみ。

| split | all_rows | games | completed | core | valid_origin | known_C | known_five | eligible | known_twenty | time_known |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 104311 | 1377 | 104045 | 83653 | 103986 | 98962 | 78363 | 62444 | 32681 | 78359 |
| validation | 27648 | 364 | 27567 | 22931 | 27534 | 26114 | 20748 | 17240 | 8975 | 20748 |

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

Sはイニング・攻守・点差・得点・アウト・塁・WE/RE/LI・ID・球場・左右・役割・事前日能力・負荷・球数・BF。H5の非指標履歴を代表として保持、未来fold由来の可能性ある旧WPA/RE24履歴を除外。行動率は対応する実測分母>0、分母なしは欠測。選択可能な采配集団は未成立。missingness.csvに全列欠損。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。
