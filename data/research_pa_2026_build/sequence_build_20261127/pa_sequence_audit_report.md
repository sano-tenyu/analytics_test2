# 作業B　PA時系列

判定A。作業Cの現在状態S作成へ進めます。観測 184,288行、完了 183,849件、通常対象 183,781件、未完了 439件。2,429試合、試合・攻撃チーム 4,858組、半イニング 43,203組。

作業Aの再集計値は指定値と全項目一致。元の全列を文字列として読み戻して比較しました。通常対象外の完了68件も番号を進めます。未完了439件は観測番号のみ進め、前後の完了PAを参照できます。

| check | game_pk | at_bat_number | anomalies |
|---|---|---|---|
| game_pa_index |  |  | 0 |
| team_pa_index |  |  | 0 |
| half_inning_pa_index |  |  | 0 |
| fielding_team_pa_index |  |  | 0 |
| 攻守 |  |  | 0 |
| 試合進行 |  |  | 0 |
| 観測順 |  |  | 0 |
| 前後参照・相互接続 |  |  | 0 |
| 試合・攻撃チームの誤接続 |  |  | 0 |
| 窓の存在・除外PA混入 |  |  | 0 |
| 元列・完了部分表 |  |  | 0 |
| イベント対応 |  |  | 0 |
| 欠番の前後対応 |  |  | 0 |
| 補完41区間 |  |  | 0 |
| 元CSVハッシュ |  |  | 0 |

| 参照条件 | 全完了PA | 通常対象PA |
|---|---|---|
| has_prev_1pa | 178991 | 178923 |
| has_prev_3pa | 169275 | 169208 |
| has_prev_5pa | 159559 | 159494 |
| has_prev_1pa_same_half_inning | 140646 | 140591 |
| has_prev_3pa_same_half_inning | 54312 | 54288 |
| has_prev_5pa_same_half_inning | 12908 | 12904 |
| prev_3pa_contains_ineligible | 199 | 199 |
| prev_5pa_contains_ineligible | 327 | 327 |
| has_next_1pa | 178991 | 178924 |
| has_next_3pa | 169275 | 169209 |
| has_next_5pa | 159559 | 159494 |
| has_next_1pa_same_half_inning | 140646 | 140590 |
| has_next_3pa_same_half_inning | 54312 | 54289 |
| has_next_5pa_same_half_inning | 12908 | 12904 |
| next_3pa_contains_ineligible | 200 | 200 |
| next_5pa_contains_ineligible | 327 | 327 |

| 対応元 | 行数 |
|---|---|
| original_event | 5990 |
| truncated_pa | 329 |
| terminal_missing | 110 |
| multi_pitcher | 47 |
| score_interval | 41 |
| gap_non_pa | 38 |
| multi_batter | 23 |
| noncompleted_score | 5 |

未対応イベント0件。欠番38件は元番号の位置に前後の試合内完了番号を付けました。対応表の行数は資料のレコード数です。original_eventの観測区間は状態差、交代・未完了レビューは同じPAの説明です。資料別の行を加算せず、公式アクションはofficial_action_key、得点補完はofficial_run_keyの一意値を使用します。元イベントのevent_orderはPA内表示順で、複数資料をまたぐ物理イベント順ではありません。原因不明の観測区間は確定イベント数に含めません。得点はすでにPA前後差に含まれる場合があります。

試合・守備チーム・投手開始/終了IDと投球別の担当投手から将来の登板中対戦順を作成可能です。途中交代47件の個人成績帰属は別途確認が必要です。窓の存在と前後参照はデータ管理専用です。未来情報をモデルへ入力しないでください。

以下は元表との全列一致を確認した行です。

### 開幕戦2回表

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823244 | 9 | 2 | Top | field_out | completed | 1 | 9 | 4 | 1 | 3 | 10 |
| 823244 | 10 | 2 | Top | single | completed | 1 | 10 | 5 | 2 | 9 | 11 |
| 823244 | 11 | 2 | Top | hit_by_pitch | completed | 1 | 11 | 6 | 3 | 10 | 12 |
| 823244 | 12 | 2 | Top | single | completed | 1 | 12 | 7 | 4 | 11 | 13 |
| 823244 | 13 | 2 | Top | single | completed | 1 | 13 | 8 | 5 | 12 | 14 |
| 823244 | 14 | 2 | Top | single | completed | 1 | 14 | 9 | 6 | 13 | 15 |
| 823244 | 15 | 2 | Top | triple | completed | 1 | 15 | 10 | 7 | 14 | 16 |
| 823244 | 16 | 2 | Top | strikeout | completed | 1 | 16 | 11 | 8 | 15 | 17 |
| 823244 | 17 | 2 | Top | strikeout | completed | 1 | 17 | 12 | 9 | 16 | 22 |

### 開幕戦の盗塁と暴投

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823244 | 42 | 5 | Top | strikeout | completed | 1 | 42 | 26 | 6 | 41 | 46 |
| 823244 | 73 | 9 | Bot | field_out | completed | 1 | 73 | 33 | 3 | 72 | 74 |

### 三者凡退

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823244 | 1 | 1 | Top | strikeout | completed | 1 | 1 | 1 | 1 |  | 2 |
| 823244 | 2 | 1 | Top | strikeout | completed | 1 | 2 | 2 | 2 | 1 | 3 |
| 823244 | 3 | 1 | Top | field_out | completed | 1 | 3 | 3 | 3 | 2 | 9 |

### 連続出塁

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823244 | 10 | 2 | Top | single | completed | 1 | 10 | 5 | 2 | 9 | 11 |
| 823244 | 11 | 2 | Top | hit_by_pitch | completed | 1 | 11 | 6 | 3 | 10 | 12 |

### 攻守交代をまたぐNYY

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823244 | 3 | 1 | Top | field_out | completed | 1 | 3 | 3 | 3 | 2 | 9 |
| 823244 | 9 | 2 | Top | field_out | completed | 1 | 9 | 4 | 1 | 3 | 10 |

### 延長

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 822838 | 82 | 10 | Top | walk | completed | 1 | 82 | 38 | 1 | 76 | 83 |
| 822838 | 83 | 10 | Top | grounded_into_double_play | completed | 1 | 83 | 39 | 2 | 82 | 84 |
| 822838 | 84 | 10 | Top | single | completed | 1 | 84 | 40 | 3 | 83 | 85 |

### 途中投手交代

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 824702 | 35 | 4 | Bot | strikeout | completed | 0 | 35 | 22 | 4 | 34 | 36 |

### 途中打者交代

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 822918 | 49 | 7 | Top | field_out | completed | 0 | 48 | 25 | 4 | 48 | 53 |

### 未完了

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823324 | 44 | 6 | Top | truncated_pa | truncated | 0 |  |  |  | 43 | 50 |

### 走塁死終了

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823974 | 4 | 1 | Top |  | terminal_event_missing | 0 |  |  |  | 3 | 9 |

### 欠番の前後

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 823079 | 21 | 3 | Top | single | completed | 1 | 21 | 15 | 3 | 20 | 28 |
| 823079 | 23 | 3 | Bot | double | completed | 1 | 22 | 7 | 1 | 18 | 24 |

### 得点不連続の前後

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 824370 | 31 | 4 | Top | field_out | completed | 1 | 31 | 18 | 4 | 30 | 32 |
| 824370 | 32 | 4 | Top | field_out | completed | 1 | 32 | 19 | 5 | 31 | 33 |

### サヨナラ終了

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 824127 | 77 | 9 | Bot | truncated_pa | truncated | 0 |  |  |  | 76 |  |

### 通常対象外を含む直前3打席と当該打席

| game_pk | at_bat_number | inning | inning_topbot | events | pa_status | analysis_eligible | game_pa_index | team_pa_index | half_inning_pa_index | prev_team_pa_at_bat_number | next_team_pa_at_bat_number |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 824702 | 33 | 4 | Bot | single | completed | 1 | 33 | 20 | 2 | 32 | 34 |
| 824702 | 34 | 4 | Bot | field_out | completed | 1 | 34 | 21 | 3 | 33 | 35 |
| 824702 | 35 | 4 | Bot | strikeout | completed | 0 | 35 | 22 | 4 | 34 | 36 |
| 824702 | 36 | 4 | Bot | field_out | completed | 1 | 36 | 23 | 5 | 35 | 40 |