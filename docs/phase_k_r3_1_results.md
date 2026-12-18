# K-R3-1 登板データ構築結果

工程判定 **B**。対象2,069試合、834投手、17,579登板。公式先発区分件数{0: 13441, 1: 4138}。公式キャッシュと封印済みJ/K入力の再利用。最終360試合の内容を読み込まず、仮説検定・M算出・モデル学習は実施していない。

## P06変更

セーブ機会で登板する直前の味方の攻撃内容が、その後のセーブの成功・失敗と関連する。

直前攻撃表15,497登板、攻撃イベントリンク307,132、介在守備イベントリンク77,896。公式セーブ/ブローンセーブ結果と前攻撃が観測できる件数1,674。状態{'NO_OFFICIAL_OPPORTUNITY': 13823, 'NO_PREVIOUS_ATTACK': 2081, 'OUTCOME_AND_ATTACK_OBSERVED': 1674, 'UNKNOWN_ENTRY_MAPPING': 1}。公式機会は試合後に確定するため事前の機会代理と分離し、非適格を失敗にしない。P06の集計には攻撃開始/終了点差、得点・安打・出塁・三振・四死球・長打・連続結果・残塁・RISP結果・同点/勝ち越し・攻撃時間・球数・登板までの秒数を含む。WE・WPA・RE・RE24・LIは取得可否とPA境界を保持。登板間履歴17,579件をP07等へ保持。検証可能性の条件はpitcher_hypotheses.csv。

## テーブル構造

| table | rows | columns |
| --- | --- | --- |
| P06_intervening_defense_events | 77896 | 33 |
| P06_previous_attack_events | 307132 | 33 |
| acquisition_log | 2069 | 6 |
| offensive_half_innings | 36798 | 38 |
| official_boxscore_comparison | 52737 | 7 |
| official_record_mismatches | 427 | 7 |
| pitcher_appearance_context | 17578 | 28 |
| pitcher_appearance_events | 703144 | 64 |
| pitcher_appearance_followup | 35156 | 43 |
| pitcher_appearance_history | 17579 | 66 |
| pitcher_appearance_outcomes | 17579 | 32 |
| pitcher_appearance_pa_map | 163215 | 9 |
| pitcher_appearance_pitch_map | 608157 | 8 |
| pitcher_appearance_segments | 43332 | 12 |
| pitcher_appearance_trajectory | 703144 | 10 |
| pitcher_appearances | 17579 | 39 |
| pitcher_bequeathed_runners | 6358 | 13 |
| pitcher_fireman_opportunities | 17579 | 9 |
| pitcher_inherited_runners | 6101 | 13 |
| pitcher_next_appearance | 17579 | 6 |
| pitcher_opportunities | 35156 | 6 |
| pitcher_pre_entry_defense_event_map | 77896 | 5 |
| pitcher_previous_attack | 15497 | 41 |
| pitcher_previous_attack_event_map | 307132 | 5 |
| pitcher_segment_followup | 73244 | 12 |
| pitcher_segment_future_PA_windows | 146488 | 10 |
| reconstruction_issues | 5357 | 5 |
| runner_movements | 211684 | 13 |


## 公式照合と品質

| metric | match | mismatch | unknown |
| --- | --- | --- | --- |
| battersFaced | 17156 | 422 | 1 |
| numberOfPitches | 17578 | 0 | 1 |
| outs | 17576 | 2 | 1 |


公式セーブ1072、ホールド2259、ブローンセーブ602。公式無失点9,821、観測中無得点9,568、三者凡退区間10,688。venue_id欠測4,218/17,579。引き継ぎ走者6,101、残した走者6,358。追跡不能を成功/失敗に置換しない。先発/救援の公式区分、負荷・過去成績を保存した。学習・検証境界を越える次回結果を閉じ、最終評価に接続しない。

## 制約・引継ぎ

| 項目 | 状態 | 理由 |
| --- | --- | --- |
| PBP replay | partial | raw state reanchors and official score checks; mismatches remain separately |
| venue_id | partial | feed gameData venue only; boxscore-only cached games lack venue |
| RE/LI | partial | existing PA boundary estimates only; no interpolation or official LI claim |
| runner tracking | partial | unknown token or unconfirmed stranded state retained |
| save opportunity | partial | official postgame saveOpportunities; entry proxy not full official rule or legal manager choice |
| previous attack | partial | P06 event map and strict pre-entry order, event/pitch metrics have timing coverage limits |
| followup | partial | next complete attack/defense after last observed defensive event; formal removal time and segment-level windows not complete |
| prior history | partial | prior games/datetime only; previous year and full prior ability unavailable |
| external metadata | not_acquired | existing verified official cache reused, no external fetch |
| K-R3-0 | not_found | no local result identified |
| role/availability | partial | official starter/relief, no legal available bullpen choice set |
| PA attribution | partial | mid-PA pitcher and official matchup recorded; official responsibility unknown when mixed |


監査27項目、失敗0。旧保護対象14,541ファイル、変更0。開幕戦を含めた代表候補の公式照合は表を参照。手動照合、完全な走者の残塁確定、登板終了時点/守備区間起点未来窓、選手能力の全候補、全イベントRE/LI、外部メタデータなどは不完全。K-R3-2で品質を再点検し、P06を検証する際は事前起点での機会定義を確定する。

## P06追加監査と利用時点

公式登板全17,579件のうち1件は登板開始イベント対応不能のためP06をUNKNOWN_ENTRY_MAPPINGにした。P06の観測可能1,674件は公式セーブ1,072・ブローンセーブ602で、前攻撃あり。公式機会は試合終了後の確定情報なので、予測時点の選別特徴量には使わない。事前の研究機会代理との比較可能性は次工程で点検する。直前攻撃の各イベントをP06_previous_attack_events.csv.gz、攻撃終了後の守備をP06_intervening_defense_events.csv.gzに保持。全リンクの時点/チーム、半回ID、PA件数を独立検算済み。P06で利用できる件数は効果推定ではない。

RE・RE24・LIは既存学習内crossfit/検証学習参照のPA指標。試合当時に既知の外部定数ではなく、次工程でfold・情報時点を精査するまで説明変数指定を保留した。投球WEとPAのWPAを足し合わせない。RISP打席結果は終端イベント直前の走者状態による記述。攻撃時間は最初の物理球開始から最後の観測イベント終了、経過時間はその終了から登板の最初の割当イベント開始で、正式交代時刻不明時は代理。初期学習履歴・前年度能力・球場が不明の場合は欠測。

追加の記述件数：火消し機会3,484、成功2,096、失敗1,214、結果不明174。走者追跡不能は引継ぎ269、残した走者526。以前の登板情報あり16,745。守備区間後の攻撃/守備の観測数{'attack': 34729, 'defense': 32660}。この火消し成功は引継走者が最終的に生還しなかったことを示し、当該登板終了時に確定できない場合は後続イベント時点のY。

既存・新規合成テスト177件成功・失敗0。代表公式boxscore独立検査9件。全実登板の対応について完全な手動確認は未実施。K-R3-2で不一致・未取得の解決を優先する。
