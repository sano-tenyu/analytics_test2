# 2026年研究用PA・途中イベント表 作成監査

## 総合判定：C（追加補完後に、全体のS・H・Y作成へ進める）

全シーズンrawからPA表と途中イベント表を新規生成しました。元rawや既存簡易PA CSVは変更していません。開始状態Sの作成は進められます。完了PAのみを対象にした限定的な結果集計も可能です。ただし、全PAの終了アウト・終了走者、投球のないPA、原因不明の途中イベントが未補完であるため、全体のH・Yと介入効果の本分析へそのまま進めるとは判定しません。

これは推測で完成状態を埋める代わりに、既知と未確定を明示した基盤です。`full_SHY_ready` は全行0です。`pa_completed=1` だけを使っても、前後の履歴窓に不明PAが混ざる可能性があるため、それだけで分析可とはしません。

## 生成ファイル

- research_pa_2026.csv：元のgame_pk + at_bat_numberごとに1行。元PAの分割・削除・合成はしません。
- pa_events_2026.csv：観測された途中状態変化と、限定取得した公式イベントを保持します。観測区間と公式イベントの区別を残します。
- pa_build_audit_report.md：この監査レポート。
- sample_validation.csv、sample_raw_pitches.csv、sample_research_pa.csv、sample_pa_events.csv：特殊ケースを3表で追える検証資料。
- pa_number_gaps.csv、between_pa_score_discontinuities.csv、pbp_statcast_conflicts.csv：補完・照合が必要な箇所。
- pbp_review_pas.csv / pbp_review_games.csv：追加取得候補。全件を自動取得したわけではありません。
- audit_metrics.json、S_start_columns.json、pbp_cache_manifest.json：検証数値、開始前特徴の許可リスト、公式記録の出典。
- build_research_pa.py：再作成コード。追加ライブラリはpandas、numpy。既存rawを読み、スクリプトと同じフォルダへ出力します。

## 入力と保存の保護

入力はiCloud Drive / dataのコピー / statcast_2026_regular_season_raw.csv。game_date → game_pk → at_bat_number → pitch_numberで整列後に処理しました。開幕戦の簡易PA CSVを流用していません。

入力：716,792投球記録・2,429試合。入力SHA-256：`511c23ad63b88dba5ca85358037200609af7c229c864521efd4c043f006fd3b3`。処理前後のハッシュ一致を確認しました。

## PA集計と検証

|項目|実測値|
|---|---|
|PAグループ数|184288|
|PAキー重複|0|
|completed|183849|
|truncated|329|
|terminal_event_missing|110|
|同一PA内の投手複数|47|
|同一PA内の打者複数|23|
|終了アウト・走者状態確定|2332|
|公式記録取得・再利用試合数|30|
|StatcastとPBPの結果表現差|10|

`completed`はrawの最終eventsが非欠損かつtruncated_pa以外、というルールです。公式の打席数の保証ではありません。最終events欠損とtruncated_paはアウト・失敗へ変換していません。公式の`about.isComplete`はプレー記録の完了を示すため、`official_play_complete`として別保存し、打席完了フラグの代用にはしません。

rawにない38個の打席番号を推測でPA表へ追加していません。公式記録にraw外のPAが見つかった場合はpbp_plays_without_raw.csvへ隔離する仕様です。今回の限定30試合では0件でした。全シーズンの38番号が解決したという意味ではありません。

### 開始・終了の定義

開始は必ず最初の**観測行**から取得します。`.groupby().first()`のように欠損を飛ばす取得方法は使いません。batterは開始時打者、pitcher_start/end・batter_start/endは最初/最後の観測IDです。stand・p_throwsも開始時点です。投手交代等がPA開始より前に起きていれば、その事実は開始行の観測だけからは分かりません。

終了得点は最後の行のpost_*です。未完了・結果不明PAでは「最終観測後の得点」であって完了PAの終点とは限りません。`runs_scored_in_pa`は攻撃側のこの前後差で、RBIではありません。

終了アウト・終了走者は公式記録のcount.outsとmatchup.postOnFirst/Second/Thirdからだけ補完しました。イニング・表裏・選手対応・得点と結果の整合を確認しています。rawが未完了/結果不明で公式結果が盗塁死・牽制死の場合は、元のpa_statusを保持したまま終了状態を補いました。補完できない行は空欄です。

`runner_state_before/after`は一塁・二塁・三塁の順の文字列（100=一塁、010=二塁、000=走者なし）。after空欄は不明であり、000と区別します。読み込み時は文字列型を指定してください。on_*の空欄は、end_state_known=1ならその塁に走者なし、0なら終了状態未確定です。

最終投球**前**のアウト・走者は`*_terminal_pre`へ保存しました。次PAの開始状態は`*_next_observed_proxy`へ保存しました。どちらも正式な終了状態へコピーしていません。

`we_before`は攻撃側のbat_win_exp、`home_we_before`はホーム側です。`we_after`は最終行home_win_exp+delta_home_win_expを攻撃側へ変換した**推定値**で、`we_after_validated=0`です。範囲外と未完了PAは空欄にし、次PAのWEを終了WEとして埋めていません。検証なしに真の終点WEとして使わないでください。`delta_run_exp_sum`は元指標の和に過ぎず、絶対REやREの前後差と解釈しません。RE・LIは作成していません。

`pitches_in_pa`はrawの行数。自動判定行数と非自動判定行数を別に保存しています。非自動行数も全て実投球と保証した指標ではありません。

### 全件照合

|チェック|結果|
|---|---|
|start_outs_when_up|一致／合格|
|start_on_1b|一致／合格|
|start_on_2b|一致／合格|
|start_on_3b|一致／合格|
|start_home_score|一致／合格|
|start_away_score|一致／合格|
|start_bat_score|一致／合格|
|start_fld_score|一致／合格|
|start_home_win_exp|一致／合格|
|start_bat_win_exp|一致／合格|
|start_bat_score_diff|一致／合格|
|end_home_score|一致／合格|
|end_away_score|一致／合格|
|end_bat_score|一致／合格|
|end_fld_score|一致／合格|
|pitches_in_pa|一致／合格|
|runs_scored|一致／合格|
|events|一致／合格|
|no_raw_change|一致／合格|
|pa_unique|一致／合格|
|completed_event_present|一致／合格|
|no_orphan_event|一致／合格|
|all_observed_transitions_preserved|一致／合格|
|end_outs_official_match|一致／合格|
|outs_delta_known|一致／合格|

開始時のSに入れてよい列はS_start_columns.jsonで限定しました。pa_status、結果、終了状態、打席内交代フラグ、pitches_in_pa、打球情報、needs_event_completion等は打席中/後の情報です。開始時予測の説明変数へ入れないでください。選別に使う際も将来情報による選択バイアスを検討してください。

### 開始状態の欠損率（%）

走者IDの空欄は通常「走者なし」です。欠損率をそのままデータ欠落率としません。

|列|欠損率%|
|---|---|
|balls_before|0.000000|
|strikes_before|0.000000|
|n_thruorder_pitcher_before|0.000000|
|outs_before|0.000000|
|on_1b_before|66.454137|
|on_2b_before|81.546818|
|on_3b_before|90.351515|
|home_score_before|0.000000|
|away_score_before|0.000000|
|bat_score_before|0.000000|
|fld_score_before|0.000000|
|home_we_before|0.000000|
|we_before|0.000000|
|score_diff_before|0.000000|
|runner_state_before|0.000000|
|boundary_score_discontinuity_before|0.000000|

### 終了状態の欠損率（%）

終了アウト・終了走者の大部分は未補完です。終了走者IDの欠損率には走者なしと未確定の両方を含むため、end_state_knownで分けて扱ってください。

|列|欠損率%|
|---|---|
|home_score_after|0.000000|
|away_score_after|0.000000|
|bat_score_after|0.000000|
|fld_score_after|0.000000|
|score_diff_after|0.000000|
|we_after|0.238214|
|outs_after|98.734589|
|on_1b_after|99.563184|
|on_2b_after|99.765584|
|on_3b_after|99.884963|
|runner_state_after|98.734589|
|official_outs_after|98.734589|

### events別件数

|events|件数|
|---|---|
|field_out|74085|
|strikeout|40600|
|single|26110|
|walk|15792|
|double|7493|
|home_run|5575|
|force_out|3407|
|grounded_into_double_play|3138|
|hit_by_pitch|2118|
|sac_fly|1288|
|field_error|1041|
|sac_bunt|682|
|triple|671|
|intent_walk|545|
|fielders_choice|408|
|double_play|383|
|truncated_pa|329|
|fielders_choice_out|319|
|(missing)|110|
|strikeout_double_play|100|
|catcher_interf|83|
|sac_fly_double_play|10|
|triple_play|1|

### イニング別件数

|inning|PAグループ数|
|---|---|
|1|20810|
|2|20397|
|3|20700|
|4|20613|
|5|20866|
|6|20837|
|7|20823|
|8|21103|
|9|15792|
|10|1693|
|11|458|
|12|166|
|13|30|

## 途中イベント表

各PA内の隣接する投球**前の観測状態**を比較しました。区間はfrom_pitch_numberの観測からpitch_numberの観測までで、直前の投球そのものの結果を含むことがあります。原因を特定できない走者・アウト・得点変化はunknown_state_changeです。IDだけの変化はpitcher_change/batter_changeとします。

公式データは30試合に限定し、最低3秒間隔、最大3回の再試行、試合別キャッシュで取得しました。再実行時は保存済み試合を再取得しません。公式イベントはplayEvents.indexと時刻を保持し、runner移動もJSON列へ保存しました。

前後の全走者配置・アウト・終了得点が、区間内の1つの公式イベントで一致する場合だけ、観測行を公式原因つきの行へ統合しました。それ以外は、観測区間と公式イベントを区別して両方保存しました。**テーブル行数をそのまま実イベント総数にしてはいけません。** `is_observation_only=1`は観測の証拠行です。`cause_candidate_pbp_indexes`で候補の公式記録にリンクします。

`event_order`はPA内の安定した表示順です。rawとPBPの対応が完全でない場合、実際の全イベント順序を保証できないので、`global_within_pa_order_verified=0`を明示しています。公式記録内の厳密な順序はpbp_event_indexで追ってください。pitch_numberは観測区間行では次の観測球、公式単独行では対応を確認できた直前または同時の投球番号（開始前は0）です。`event_scope`と`order_basis`を必ず合わせて読みます。

source/confidenceは、Statcastで観測された状態差、公式記録にあるイベント、両者の整合が確認されたイベントを区別するラベルです。確率や心理効果の確信度ではありません。公式単独行で前状態が分からない項目は空欄を残しています。

|項目|件数|
|---|---|
|イベント・観測区間行数|5990|
|全raw途中変化の観測区間数|5674|
|原因不明観測区間|5548|
|PAに紐づかない行|0|
|PA境界の得点不連続区間|16|
|追加確認候補の試合数|2193|

### event_type別

|分類|件数|
|---|---|
|unknown_state_change|5548|
|pitcher_change|263|
|batter_change|80|
|stolen_base|44|
|wild_pitch|22|
|caught_stealing|13|
|pickoff|11|
|runner_advance|4|
|passed_ball|4|
|balk|1|

### source別

|分類|件数|
|---|---|
|statcast_state_difference|5608|
|mlb_play_by_play|316|
|statcast_state_difference+mlb_play_by_play|66|

### confidence別

|分類|件数|
|---|---|
|observed_transition_cause_unknown|5548|
|official_event_identity_verified|316|
|official_cause_and_observed_interval_verified|66|
|observed_id_change|60|

PA境界の得点不連続はbetween_pa_score_discontinuities.csvに隔離しています。次のPAに起きたと断定せず、前PAの終点と次PAの最初の観測の間の問題として補完します。レビュー候補全2,193試合を今回一括取得したわけではありません。

## 特殊ケースのサンプル検証

各カテゴリ3例、指定の開幕戦PA42・PA73を追加して、raw→PA→イベントを比較しました。通常の打席結果（HBPや犠飛等）だけで途中イベントがない場合、イベント表にその打席の行が0件でも正常です。最終結果はPA表に残します。イベント件数0をイベントが存在しない証明とはしません。

|カテゴリ|game_pk/PA|raw行数|PA状態|raw結果|公式結果|終了状態確定|イベント行数|イベント種類|raw→PA照合|
|---|---|---|---|---|---|---|---|---|---|
|stolen_base|823162/29|6|completed|strikeout|strikeout|1|1|stolen_base|合格|
|stolen_base|824216/7|7|completed|strikeout|strikeout|1|1|stolen_base|合格|
|stolen_base|824946/21|4|completed|strikeout|strikeout|1|1|stolen_base|合格|
|caught_stealing|823082/73|8|completed|strikeout_double_play|strikeout_double_play|1|1|caught_stealing|合格|
|caught_stealing|824943/67|6|completed|strikeout_double_play|strikeout_double_play|1|1|caught_stealing|合格|
|caught_stealing|824621/64|6|completed|strikeout_double_play|strikeout_double_play|1|1|caught_stealing|合格|
|pickoff|822981/48|4|completed|strikeout_double_play|strikeout_double_play|1|1|pickoff|合格|
|wild_pitch|822839/61|5|completed|strikeout|strikeout|1|1|wild_pitch|合格|
|wild_pitch|823161/30|9|completed|walk|walk|1|1|wild_pitch|合格|
|wild_pitch|822834/16|6|completed|strikeout|strikeout|1|1|wild_pitch|合格|
|passed_ball|822832/38|4|completed|strikeout|strikeout|1|1|passed_ball|合格|
|passed_ball|823482/33|6|completed|walk|walk|1|1|passed_ball|合格|
|passed_ball|823804/45|5|completed|strikeout|strikeout|1|2|pitcher_change;passed_ball|合格|
|error|823244/71|2|completed|field_error|field_error|1|1|pitcher_change|合格|
|error|823081/7|5|completed|field_error|field_error|1|0||合格|
|error|823081/16|1|completed|field_error|field_error|1|0||合格|
|double_play|823244/56|2|completed|grounded_into_double_play|grounded_into_double_play|1|0||合格|
|double_play|823081/18|6|completed|grounded_into_double_play|grounded_into_double_play|1|0||合格|
|double_play|823163/8|4|completed|grounded_into_double_play|grounded_into_double_play|1|0||合格|
|sac_fly|823081/50|2|completed|sac_fly|sac_fly|1|0||合格|
|sac_fly|823081/63|2|completed|sac_fly|sac_fly|1|0||合格|
|sac_fly|823081/64|3|completed|sac_fly|sac_fly|1|2|pitcher_change;stolen_base|合格|
|sac_bunt|823812/34|3|completed|sac_bunt|sac_bunt|1|0||合格|
|sac_bunt|824541/50|1|completed|sac_bunt|sac_bunt|1|0||合格|
|sac_bunt|823082/55|1|completed|sac_bunt|sac_bunt|1|0||合格|
|hbp|823244/11|1|completed|hit_by_pitch|hit_by_pitch|1|0||合格|
|hbp|823244/19|5|completed|hit_by_pitch|hit_by_pitch|1|0||合格|
|hbp|823163/64|7|completed|hit_by_pitch|hit_by_pitch|1|0||合格|
|ibb|823081/83|4|completed|intent_walk|intent_walk|1|0||合格|
|ibb|823812/37|4|completed|intent_walk|intent_walk|1|0||合格|
|ibb|824218/23|4|completed|intent_walk|intent_walk|1|0||合格|
|truncated|823324/44|5|truncated|truncated_pa|caught_stealing_2b|1|1|caught_stealing|合格|
|truncated|824540/41|4|truncated|truncated_pa|caught_stealing_2b|1|1|caught_stealing|合格|
|truncated|822834/37|3|truncated|truncated_pa|caught_stealing_2b|1|1|caught_stealing|合格|
|terminal_event_missing|823974/4|2|terminal_event_missing|nan|caught_stealing_2b|1|1|caught_stealing|合格|
|terminal_event_missing|823891/23|3|terminal_event_missing|nan|pickoff_1b|1|1|pickoff|合格|
|terminal_event_missing|823159/35|1|terminal_event_missing|nan|pickoff_1b|1|1|pickoff|合格|
|pitcher_change|824702/35|5|completed|strikeout|strikeout|1|2|pitcher_change|合格|
|pitcher_change|824861/29|4|completed|force_out|force_out|1|2|pitcher_change|合格|
|pitcher_change|824458/11|6|completed|grounded_into_double_play|grounded_into_double_play|1|2|pitcher_change|合格|
|batter_change|822918/49|4|completed|field_out|field_out|1|4|unknown_state_change;batter_change;pitcher_change|合格|
|batter_change|824051/44|4|completed|strikeout|strikeout|1|5|wild_pitch;pitcher_change;batter_change;unknown_state_change|合格|
|batter_change|824374/14|6|completed|single|single|1|2|batter_change|合格|
|required_steal|823244/42|5|completed|strikeout|strikeout|1|1|stolen_base|合格|
|required_wild_pitch|823244/73|5|completed|field_out|field_out|1|1|wild_pitch|合格|
|pickoff|823324/48|5|completed|double|double|1|1|pickoff|合格|
|pickoff|823891/23|3|terminal_event_missing|nan|pickoff_1b|1|1|pickoff|合格|

### 指定ケース

- 823244 / PA42：一塁の走者665862が二塁へ。第3球の観測と第4球の観測の間に変化。公式stolen_base_2bと走者移動・アウト・得点が一致し、stolen_baseとして保持しました。PA最終結果はstrikeoutのままです。
- 823244 / PA73：一塁の走者642715が二塁へ。第3球から第4球の観測間の変化が公式wild_pitchと一致しました。PA最終結果はfield_outのままです。

この2件では途中イベントをPAの結果へ上書きしたり、元PAを分割したりしていません。

30試合の照合でrawと公式結果の表現差が10件ありました。truncated_pa/結果不明に対し、公式では盗塁死・牽制死等が記録されているケースです。対応が一致した場合は終了状態を補いましたが、完了PAへは変更していません。pbp_statcast_conflicts.csvの名称にかかわらず、この10件すべてを誤記と断定していません。

## 次工程への判断

- **現在状態S：最初の観測を基準とするSは作成してよい。** ただしPA開始前に未観測イベントがあれば、厳密な打席開始と最初の観測は異なり得ます。
- **過去履歴H・未来結果Y：全シーズンの本作成は補完後。** 完了PA、欠番、PA境界得点、非投球イベントの扱いを確定し、前後の窓を含めて品質判定する必要があります。
- **イベント直後S：公式順序と状態が確定した範囲のみ。** unknown_state_changeは原因が不明な区間であり、盗塁等とみなした分析は不可です。

優先順は、(1) 38番号の欠番と110件の結果不明・329件のtruncatedの照合、(2) PA境界の得点不連続、(3) 終了アウト・終了走者の補完、(4) 原因不明イベントの必要範囲での補完、(5) WE終点推定の検証、です。補完対象を絞るときは分析するH/Yの前後窓も含めて取得します。

## 再実行

```sh
python build_research_pa.py
```

既存キャッシュだけで作り直します。同名の生成物を上書きしますがrawには書き込みません。

```sh
python build_research_pa.py --fetch-samples
```

サンプル対象のうち未保存の試合だけ追加取得します。さらに選んだ試合を取得する場合は、game_pk列を持つCSVを用意して以下を実行できます。

```sh
python build_research_pa.py --fetch-games-file selected_games.csv
python write_build_report.py
```

追加取得後の監査レポートを更新するため、write_build_report.pyも実行します。全レビュー対象を指定すると長時間の取得になるため、必要な試合と履歴窓から順に進めてください。
