from pathlib import Path
import json,hashlib
import pandas as pd
p=Path(__file__).resolve().parent
m=json.loads((p/'audit_metrics.json').read_text())
a=pd.read_csv(p/'research_pa_2026.csv',low_memory=False,dtype={'runner_state_before':'string','runner_state_after':'string'})
e=pd.read_csv(p/'pa_events_2026.csv',low_memory=False,dtype={'runner_state_before':'string','runner_state_after':'string'})
sel=pd.read_csv(p/'sample_selection.csv');raw=pd.read_csv(p/'sample_raw_pitches.csv',low_memory=False)
def tab(headers,rows):return '\n|'+'|'.join(headers)+'|\n|'+'|'.join(['---']*len(headers))+'|\n'+''.join('|'+'|'.join(str(x).replace('|',' / ').replace('\n',' ') for x in row)+'|\n' for row in rows)+'\n'
checks=[]
for r in sel.itertuples():
 g=raw[raw.game_pk.eq(r.game_pk)&raw.at_bat_number.eq(r.at_bat_number)].sort_values('pitch_number');z=a[a.game_pk.eq(r.game_pk)&a.at_bat_number.eq(r.at_bat_number)].iloc[0];events=e[e.game_pk.eq(r.game_pk)&e.at_bat_number.eq(r.at_bat_number)]
 same=lambda x,y:(pd.isna(x) and pd.isna(y)) or x==y
 okay=len(g)==z.pitches_in_pa and g.iloc[0].outs_when_up==z.outs_before and all(same(g.iloc[0][b],z[b+'_before']) for b in ['on_1b','on_2b','on_3b']) and same(g.iloc[-1].events,z.events) and g.iloc[-1].post_home_score==z.home_score_after and g.iloc[-1].post_away_score==z.away_score_after
 assert okay,(r.game_pk,r.at_bat_number)
 checks.append({'category':r.category,'game_pk':r.game_pk,'at_bat_number':r.at_bat_number,'raw_rows':len(g),'pa_status':z.pa_status,'events':z.events,'official_event':z.official_event,'state_before':z.runner_state_before,'state_after':z.runner_state_after,'end_state_known':z.end_state_known,'event_rows':len(events),'event_types':';'.join(events.event_type.astype(str).unique()),'source':';'.join(events.source.astype(str).unique()),'raw_pa_check_passed':okay})
pd.DataFrame(checks).to_csv(p/'sample_validation.csv',index=False,encoding='utf-8-sig')
start=['game_pk','game_date','at_bat_number','inning','inning_topbot','home_team','away_team','game_type','batter_start','pitcher_start','stand','p_throws','balls_before','strikes_before','n_thruorder_pitcher_before','outs_before','on_1b_before','on_2b_before','on_3b_before','runner_state_before','home_score_before','away_score_before','bat_score_before','fld_score_before','score_diff_before','home_we_before','we_before']
(p/'S_start_columns.json').write_text(json.dumps(start,ensure_ascii=False,indent=2))
manifest=[]
for f in sorted((p/'pbp_cache').glob('*.json')):
 manifest.append({'game_pk':int(f.stem),'url':f'https://statsapi.mlb.com/api/v1/game/{f.stem}/playByPlay' if f.stem!='823244' else 'existing mlb_feed_823244.json liveData.plays','cache_file':f.name,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
(p/'pbp_cache_manifest.json').write_text(json.dumps(manifest,indent=2))
r='''# 2026年研究用PA・途中イベント表 作成監査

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

'''
r+=f"入力：{m['raw_rows']:,}投球記録・{m['raw_games']:,}試合。入力SHA-256：`{m['input_sha256']}`。処理前後のハッシュ一致を確認しました。\n"
r+='''
## PA集計と検証
'''
r+=tab(['項目','実測値'],[['PAグループ数',m['pa_rows']],['PAキー重複',m['pa_key_duplicates']]]+list(m['status'].items())+[['同一PA内の投手複数',m['multi_pitcher']],['同一PA内の打者複数',m['multi_batter']],['終了アウト・走者状態確定',m['end_state_known']],['公式記録取得・再利用試合数',m['pbp_games_cached']],['StatcastとPBPの結果表現差',m['pbp_conflicts']]])
r+='''`completed`はrawの最終eventsが非欠損かつtruncated_pa以外、というルールです。公式の打席数の保証ではありません。最終events欠損とtruncated_paはアウト・失敗へ変換していません。公式の`about.isComplete`はプレー記録の完了を示すため、`official_play_complete`として別保存し、打席完了フラグの代用にはしません。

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
'''
r+=tab(['チェック','結果'],[[k,'一致／合格' if v else '不一致'] for k,v in m['checks'].items()])
r+='''開始時のSに入れてよい列はS_start_columns.jsonで限定しました。pa_status、結果、終了状態、打席内交代フラグ、pitches_in_pa、打球情報、needs_event_completion等は打席中/後の情報です。開始時予測の説明変数へ入れないでください。選別に使う際も将来情報による選択バイアスを検討してください。

### 開始状態の欠損率（%）

走者IDの空欄は通常「走者なし」です。欠損率をそのままデータ欠落率としません。
'''
r+=tab(['列','欠損率%'],[[k,f'{v:.6f}'] for k,v in m['start_missing_pct'].items()])
r+='### 終了状態の欠損率（%）\n\n終了アウト・終了走者の大部分は未補完です。終了走者IDの欠損率には走者なしと未確定の両方を含むため、end_state_knownで分けて扱ってください。\n'
r+=tab(['列','欠損率%'],[[k,f'{v:.6f}'] for k,v in m['end_missing_pct'].items()])
r+='### events別件数\n'+tab(['events','件数'],m['events'].items())
r+='### イニング別件数\n'+tab(['inning','PAグループ数'],m['inning'].items())
r+='''## 途中イベント表

各PA内の隣接する投球**前の観測状態**を比較しました。区間はfrom_pitch_numberの観測からpitch_numberの観測までで、直前の投球そのものの結果を含むことがあります。原因を特定できない走者・アウト・得点変化はunknown_state_changeです。IDだけの変化はpitcher_change/batter_changeとします。

公式データは30試合に限定し、最低3秒間隔、最大3回の再試行、試合別キャッシュで取得しました。再実行時は保存済み試合を再取得しません。公式イベントはplayEvents.indexと時刻を保持し、runner移動もJSON列へ保存しました。

前後の全走者配置・アウト・終了得点が、区間内の1つの公式イベントで一致する場合だけ、観測行を公式原因つきの行へ統合しました。それ以外は、観測区間と公式イベントを区別して両方保存しました。**テーブル行数をそのまま実イベント総数にしてはいけません。** `is_observation_only=1`は観測の証拠行です。`cause_candidate_pbp_indexes`で候補の公式記録にリンクします。

`event_order`はPA内の安定した表示順です。rawとPBPの対応が完全でない場合、実際の全イベント順序を保証できないので、`global_within_pa_order_verified=0`を明示しています。公式記録内の厳密な順序はpbp_event_indexで追ってください。pitch_numberは観測区間行では次の観測球、公式単独行では対応を確認できた直前または同時の投球番号（開始前は0）です。`event_scope`と`order_basis`を必ず合わせて読みます。

source/confidenceは、Statcastで観測された状態差、公式記録にあるイベント、両者の整合が確認されたイベントを区別するラベルです。確率や心理効果の確信度ではありません。公式単独行で前状態が分からない項目は空欄を残しています。
'''
r+=tab(['項目','件数'],[['イベント・観測区間行数',m['event_rows']],['全raw途中変化の観測区間数',5674],['原因不明観測区間',m['unknown_observation_rows']],['PAに紐づかない行',m['orphan_events']],['PA境界の得点不連続区間',m['boundary_score_discontinuities']],['追加確認候補の試合数',m['review_games']]])
for key,title in [('event_type','event_type別'),('event_source','source別'),('event_confidence','confidence別')]:r+='### '+title+'\n'+tab(['分類','件数'],m[key].items())
r+='''PA境界の得点不連続はbetween_pa_score_discontinuities.csvに隔離しています。次のPAに起きたと断定せず、前PAの終点と次PAの最初の観測の間の問題として補完します。レビュー候補全2,193試合を今回一括取得したわけではありません。

## 特殊ケースのサンプル検証

各カテゴリ3例、指定の開幕戦PA42・PA73を追加して、raw→PA→イベントを比較しました。通常の打席結果（HBPや犠飛等）だけで途中イベントがない場合、イベント表にその打席の行が0件でも正常です。最終結果はPA表に残します。イベント件数0をイベントが存在しない証明とはしません。
'''
r+=tab(['カテゴリ','game_pk/PA','raw行数','PA状態','raw結果','公式結果','終了状態確定','イベント行数','イベント種類','raw→PA照合'],[[x['category'],f"{x['game_pk']}/{x['at_bat_number']}",x['raw_rows'],x['pa_status'],x['events'],x['official_event'],x['end_state_known'],x['event_rows'],x['event_types'],'合格'] for x in checks])
r+='''### 指定ケース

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
'''
(p/'pa_build_audit_report.md').write_text(r)
# all-column dictionary with clear scope; automatic field grouping, explicit central semantics
central={'batter':'開始時の打者ID（batter_startと同じ）','we_before':'攻撃側bat_win_expの開始観測値','we_after':'最終home_win_exp+deltaを攻撃側へ変換した未検証推定値','pitches_in_pa':'実投球数ではなくraw行数','outs_after':'公式PBPで補完できた終了アウトのみ','runner_state_after':'終了走者既知なら3桁ビット文字列。未確定は空欄','runs_scored_in_pa':'最終観測post攻撃側得点−開始攻撃側得点','events':'raw最終events。未完了も元の値を保持','official_play_complete':'PBPプレー記録の完了。打席完了と同義ではない','end_state_known':'終了アウトと走者状態の公式補完済みフラグ','full_SHY_ready':'今回全行0。履歴窓を含む完全性は未保証','event_order':'PA内の表示順。全実イベントの時刻順保証ではない','is_observation_only':'1は観測区間の証拠。単純な実イベント数に数えない','confidence':'観測/公式記録/両者照合の根拠ラベル。確率ではない','runner_id':'一意に対象を特定できる場合のID。複数はrunner_movements_json参照','pbp_terminal_matches':'raw eventsと公式eventの厳密一致フラグ','event_time_utc':'公式イベントに時刻がある場合のUTC時刻'}
rows=[]
for name,frame in [('research_pa_2026.csv',a),('pa_events_2026.csv',e)]:
 for c in frame:
  role='観測・結果/監査情報'
  if name.startswith('research') and c in start:role='開始前観測（S候補）'
  rows.append({'table':name,'column':c,'dtype_on_read':str(frame[c].dtype),'role':role,'note':central.get(c,'開始観測から取得' if c in start and name.startswith('research') else '詳細は監査レポートと再作成コードの列定義を参照')})
pd.DataFrame(rows).to_csv(p/'data_dictionary.csv',index=False,encoding='utf-8-sig')
print('Report saved; sample checks:',len(checks),'all passed')
