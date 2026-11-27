# 2026年PA品質確定・補完 監査報告

確認日：2026-11-27。対象は保存済みCSVに含まれる2,429試合。全MLB日程との網羅性照合は今回の対象外です。

## 結論

**B：少数の特殊ケースを通常分析から除外すれば、team_pa_index と現在状態Sの作成へ進めます。**

通常分析は183,781件、除外507件（0.2751%）。ただし、系列の母集団は完了PA183,849件です。分析対象だけに絞ってから連番を振ると、途中交代PA68件を飛ばして「直前3/5打席」を誤計数します。未完了439件と欠番由来の非PAイベント38件は完了打席数に加えず、イベント時系列として保持してください。S/H/Yおよびteam_pa_indexは今回は作成していません。

## 入力と確認範囲

研究用PA表、途中イベント表、既存監査報告、既存サンプル47行を実際に読み込みました。元raw716,792行とも照合しました。既存30試合分のPBPキャッシュと追加取得済み521試合分を再利用し、今回の再開時には再取得していません。551試合・42,198観測PAについて公式の結果、終端打者・投手、回・表裏、終了得点を照合し、矛盾は0件でした。残る142,090観測PAはraw内部整合性による判定であり、公式全件照合済みではありません。

元raw・研究用PA・途中イベント表はSHA-256が処理前後で一致。出力に含む元95列も再読込後に一致しました。各補完表にはsource / source_detail / official_pbp_checked / confidenceを保存しています。公式出典のJSONパス・ハッシュはofficial_source_manifest.csvに記録しました。

## 再集計

| 項目 | 結果 |
|---|---|
| 総観測PA | 184288 |
| 完了PA | 183849 |
| truncated | 329 |
| terminal event missing | 110 |
| unknown status | 0 |
| PAキー重複 | 0 |
| events欠損 | 110 |
| multi pitcher | 47 |
| multi batter | 23 |
| 途中イベント表行数 | 5990 |
| 試合数 | 2429 |
| 日付範囲 | 2026-03-25〜2026-09-27 |

前回値と一致しました。開始状態の主要16列はすべて欠損0。走者IDの空欄は無走者として扱い、欠落扱いしていません。

| inning | 観測PA数 |
|---|---|
| 1 | 20810 |
| 2 | 20397 |
| 3 | 20700 |
| 4 | 20613 |
| 5 | 20866 |
| 6 | 20837 |
| 7 | 20823 |
| 8 | 21103 |
| 9 | 15792 |
| 10 | 1693 |
| 11 | 458 |
| 12 | 166 |
| 13 | 30 |

## 分析可否の条件と件数


- 元のraw/PA/eventsは読み取り専用。新しいquality_checked表に追記する。
- 開始状態の必須項目：試合/日付/回/表裏、打者開始ID、投手開始ID、左右、開始アウト、開始前後得点の開始側、攻撃側・ホームWE、runner_state_before。on_*の空欄は無走者なので欠落としない。
- is_completedはraw最終結果が明確な完了PAで、公式記録を確認した場合に未完了や別結果と矛盾しないもの。truncatedやterminal missingを機械的にcompletedへ変換しない。
- raw completedだが公式結果の食い違いが未解決なら結果未確定として除外。
- 既存の公式記録を確認したかをofficial_pbp_checkedで示す。未取得の正常PAはraw整合性に基づく利用候補で、公式全件確認済みとは表示しない。
- 通常analysis_eligible：完了・結果確定・開始状態取得・単一打者/単一投手・未解決の得点/重大欠番/公式対応矛盾なし。
- eligible_pa_outcome_analysis：上記の単一投手条件だけ緩和する。打者途中交代は初期分析では除外。
- eligible_batter_behavior_analysis：同じく単一打者を要求。投手途中交代は保持できるが、球ごとに投手を区別する必要あり。
- eligible_pitcher_behavior_analysis：単一投手を要求。打者途中交代は保持できるが、球ごとに打者を区別する必要あり。
- eligible_history_sequence：完了が確定し番号/時系列の接続が確認できるもの。選手交代は理由に除外しない。raw欠落した実PAは補完用別表に保存し、欠番を詰めて数えない。
- eligible_score_history_analysis：完了し前後得点が取得でき、未解決得点・欠番影響がないもの。打者/投手途中交代を一律除外しない。未完了PAの非投球得点は別補完表から扱う。
- count_as_completed_pa_for_sequence：公式に未完了なら0。完了した交代PAも数える。分析除外PAを消して前後3/5打席を詰めない。
- 欠番は全件確認する。単なる番号挙動/非PAイベントなら隣接PAを除外しない。実PAの欠落が確認できた場合、隣接PA自体は正常な結果分析へ残せるが、履歴系列は補完PAを挿入するまで未接続としてフラグ化する。
- 得点不連続は公式イベント/得点のタイムラインと照合。確定した非投球得点は別表で保持し、rawの値は変更しない。
- analysis_eligibleは当該PA単体の利用可否。将来作る過去/未来の窓全体の利用可否ではない。
- 原因が確認できないケース、公式の打者への成績帰属がPBPだけでは確定しないケースはunknownとして残し、推測しない。
- `needs_manual_review` は打者途中交代の公式成績帰属未確定も含む。PAの完了・接続自体の未解決事項は `needs_manual_review_for_pa_quality` に分ける。成績帰属未確定でも、チームの完了PA数は1として数えられる。打者別分析は除外する。
- 途中交代の理由は、PBPに明記された交代と、同じPAに記録された負傷・退場の文脈を分けて保存する。同じPAに負傷の記載があっても、その選手が負傷したと断定しない。
- `quality_confidence` は照合したPA状態の確度で、打者への公式成績帰属の確度ではない。帰属は別表の `official_credit_confidence=unknown` で保持する。


| フラグ | 1の件数（除外は0の件数） |
|---|---|
| analysis_eligible | 183781 |
| analysis_eligible=0 | 507 |
| count_as_completed_pa_for_sequence | 183849 |
| eligible_pa_outcome_analysis | 183826 |
| eligible_batter_behavior_analysis | 183826 |
| eligible_pitcher_behavior_analysis | 183802 |
| eligible_history_sequence | 183849 |
| eligible_score_history_analysis | 183849 |

### 除外理由（重複あり）

| 理由 | 件数 |
|---|---|
| truncated | 329 |
| terminal_event_missing | 110 |
| multi_pitcher | 47 |
| multi_batter | 23 |
| unresolved_gap | 0 |
| unresolved_score | 0 |
| missing_start_state | 0 |
| missing_score_state | 0 |
| official_conflict | 0 |
| special_case_unresolved | 0 |
| unknown_status | 0 |

投手・打者双方が途中交代したPAは2件。未完了439件＋途中交代の完了PA68件＝507件です。除外行も品質確認済みPA表から削除していません。

## 特殊ケースの全件照合

| 対象 | 分類 | 判断 |
|---|---|---|
| 欠番38件 | non_pitch_event 38 | 全件0投球、走塁死・牽制死で3アウト。実完了PA欠落0、隣接PAの自動除外なし |
| 得点不連続41区間 | non_pitch_run 25 / baserunning_event 16 | ホーム22・ビジター19。打席内25・打席間16。全件公式走者得点数と直後得点一致 |
| truncated 329件 | inning_end 327 / other 2 | otherは打席未完了のサヨナラ。全件count_as_completed_pa_for_sequence=0 |
| 結果欠損110件 | inning_ended_by_baserunning 110 | 走塁死で3アウト。凡退に置換せず、完了PA数に加えない |
| multi pitcher 47件 | substitution_verified 47 | rawの交代球と公式交代選手を全件照合。チーム完了PAとして1、単一投手分析は除外 |
| multi batter 23件 | substitution_verified 23 | 交代を確認。公式終端打者と成績帰属を区別し、初期打者分析は除外 |

### 得点原因

| 公式イベント | 得点行数 |
|---|---|
| balk | 22 |
| pickoff_error_3b | 5 |
| pickoff_error_1b | 4 |
| pickoff_error_2b | 3 |
| error | 2 |
| stolen_base_home | 2 |
| pickoff_caught_stealing_2b | 1 |
| caught_stealing_3b | 1 |
| forced_balk | 1 |

41得点は全件公式の投球外actionに紐付き、41区間それぞれ+1点でした。rawの前観測postと次観測preの間に発生した得点で、raw行の消失を示すものではありません。supplemental_scoring_events_2026.csvに走者ID・公式イベント順・前後得点・raw観測境界を保存しました。既存PA差分にすでに含まれる打席内得点と重複加算しないよう、得点はイベントIDで統合してください。

### 未完了のまま得点したケース

| game_pk | at_bat_number | event_type | already_in_pa_score_delta |
|---|---|---|---|
| 823484 | 57 | caught_stealing_2b | 1 |
| 824127 | 77 | wild_pitch | 1 |
| 824664 | 85 | error | 1 |
| 823328 | 52 | wild_pitch | 1 |
| 824785 | 18 | caught_stealing_2b | 1 |

noncompleted_pa_scoring_events_2026.csvに保存。この表の得点は完了PAだけを残すと消えるため保持が必要です。すでにPA得点差に含まれる行へ追加加算するための表ではありません。

824127 / PA77 は暴投によるサヨナラ、824664 / PA85 は盗塁と捕手悪送球によるサヨナラ。823328 / PA52 は盗塁・暴投得点と三塁走塁死が同じ投球で発生した攻撃終了でした。公式プレーのisComplete=trueは「打者のPA完了」と同義ではありません。

### 交代理由と公式成績帰属

| 対象 | 同じPAに負傷・退場の記載あり | 具体的理由未記載 |
|---|---|---|
| 投手 | 37 | 10 |
| 打者 | 21 | 2 |

全交代の時点・新選手ID・公式記述・交代時カウントは各レビュー表のJSON列に保存しています。負傷・退場との因果は記述以上に推定していません。

打者途中交代23件のofficial_result_batter（公式終端打者）は確認済みですが、official_credited_batter（公式成績の帰属先）は未確定のため空欄です。特に2ストライク後の交代では、終端打者と成績帰属が異なり得るため、この照合だけで断定していません。必要になった段階で公式成績帰属資料を追加照合してください。needs_manual_review=1 はこの23件、needs_manual_review_for_pa_quality=1 は0件です。チーム完了PAとして数えることには未解決点がありません。

## サンプルと全行検証

39サンプル行（通常、未完了、結果欠損、欠番の前後、得点不連続、投手交代、打者交代、盗塁、暴投、サヨナラ等）をraw・PA・公式記録で照合しました。raw/PAの比較不一致0。quality_sample_validation.csvには各球の状態と公式の走者移動を保存しています。

| game_pk | PA | 公式イベント | raw/PA照合 | 投球行数 | PA結果 |
|---|---|---|---|---|---|
| 823244 | 42 | stolen_base_2b | 一致 | 5 | strikeout |
| 823244 | 73 | wild_pitch | 一致 | 5 | field_out |

全184,288観測PAについて、raw先頭行の打者・投手・回・表裏・アウト・各走者ID・前得点、末尾行の打者・投手・結果・後得点、球数を照合し、不一致0。raw投球キー重複0、各PA内のpitch_number連続性違反0。詳細はindependent_validation.csvです。

## 次工程で守る順序と残る制限

1. 完了PA183,849件を母集団としてチーム別時系列とteam_pa_indexを作り、その後に用途別フラグを適用する。途中交代PA68件を先に削除しない。
2. 未完了439件・欠番イベント38件は完了PA番号を進めず、イベント時系列に残す。補完得点41件と未完了PA内の得点を統合し、同じ得点を二重加算しない。
3. Sの基準を「最初のraw観測球の直前」と明示する。PA番号区間の先頭から初球までに牽制などがある場合、保存済み開始状態はそれらより後になる。厳密なPA区間開始状態が必要なら当該公式イベントから別途復元する。
4. 過去3/5PA・次3/5PAの窓は、今回のPA単体のeligibleだけでは保証されない。試合境界・右打切り・未完了途中イベントを窓全体で扱う。
5. 打者交代PAの公式成績帰属と、投手交代PAの個人への結果帰属は、個人分析で必要になった時点で確認する。途中交代理由が明記されないものを負傷等に補わない。

終了アウト・終了走者は公式照合した42,198観測PAについてquality_*の別列に保存しました。未照合142,090行のquality_*は空欄で、既存の終了状態列は上書きしていません。3アウト後のrunner_stateは公式プレー後の無走者表現です。次PAの開始状態を前PAの終了状態に代入していません。

WE終了推定we_afterは既存の未検証値をそのまま残しています。quality_checkedというファイル名を理由にWE/RE終了値まで公式確定と解釈しないでください。開始WEを使うSは準備可能ですが、終了WE/REや変化量を使う研究には定義・検証が別途必要です。

既存の途中イベント表は観測区間行と公式イベント行が混在しています。unknown_state_changeの全原因究明は今回していません。行数をそのまま物理イベント数として数えず、公式イベントのgame_pk / at_bat_number / pbp_event_indexと走者IDで照合してください。

## 出力と再実行

research_pa_2026_quality_checked.csv が元95列を保存した品質フラグ付き全観測PA表、pa_quality_issues_2026.csv が除外・欠番・得点不連続周辺の確認表です。各分類の全件レビュー、補完得点、欠番非PAイベント、サンプル、集計JSON、入力ハッシュ、公式キャッシュを同じフォルダに保存しました。

quality_check.py → verify_and_report.py の順に実行すれば、保存済みキャッシュを再利用して再生成できます。各CSVは一時ファイルへ書いてから置き換えるため、停止後に再実行可能です。対象公式記録が足りない場合だけfetch_target_pbp.pyを使用します（取得済みを再取得せず、待機とリトライあり）。元ファイルは変更しません。新出力は元ファイルと別フォルダです。
