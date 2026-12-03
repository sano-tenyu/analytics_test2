# 作業E-2　不足データ補完
更新日 2026-11-27。判定B。全184,288観測PAを保持して補完した。作業Fは適格性・履歴・未来窓の確認できた条件に限定して進める。

## 補完前後
| indicator | before | after |
|---|---|---|
| end_state | 41759.0 | 183828 |
| RE24 | 75111.0 | 183832 |
| WPA | 183650.0 | 183675 |
| role_pending_core | 148700.0 | 0 |
| core_eligible | 38.0 | 148738 |
| six_unknown | 9.0 | 9 |
| multiple_exclusion_reasons | — | 16430 |
| hypothesis_ready | 12.0 | 12 |
| hypothesis_partial | 24.0 | 24 |
| event_confirmed | — | 280556 |
| position_player_PA | — | 779 |

## データと照合
MLB公式play-by-play、試合feed、boxscore、試合当日の登録ポジションを使用。既存公式PBP551試合を再利用し、新規PBP1,878試合と当日登板情報2,429試合を追加した。URLとハッシュはofficial_game_data_manifest.csv。打席キーに加え、打者・投手・回・表裏・結果・得点を照合。合致しない状態は空欄。全試合の取得成功をビルド前に必須としている。照合・判定は自動処理で行い、開幕戦と特殊例を保存CSVで確認した。キャッシュは再利用、失敗は最大4回試行する。

## 終了状態とRE24
RE推定表は作業Eのfold別24状態を固定した。3アウト終了RE=0、残塁は別列。PA番号と公式の打席IDの一致に加え結果・選手・得点を検証。PA終了後に別イベントのある場合は保留する。補完前後の種類別率はre24_coverage_bias.csv。観測不足による0埋めは行わない。

## 野手登板と主分析
当該試合のgameData.players.primaryPositionを当日の投手登板記録と照合。Pは通常投手、TWPは二刀流として別記録、野手・DHは野手登板。未分類は不明。投球データ内の全投手を照合し、打席途中交代で一部不明なら全体の判定を保留。
共通条件を満たすPAは148,738、保留0、除外35,550。必要なH/Y窓は各仮説でさらに条件を追加。除外理由の重複はanalysis_eligibility_2026.csvで管理。

## WE
元の確認済みWPAと6回終了WEは保持。未確認WPAは公式終了状態と次の開始状態・得点の連続性、および同モデルdeltaの対応を全て確認した場合のみ補完。独立したWEモデルの検証とは扱わない。残った174打席、6回終了9試合は同モデルの確定記録が必要。異なるMLBモデル値で埋めない。

## S・H・Y
rebuilt_dataの新版Sに役割判定を反映し、既存D-1/D-2コードを再利用して公式記録全試合から履歴・未来結果を再作成した。元のS・H・Yは保存。新版で継続保持したCの旧注記は元時点の監査情報であり、分析可否の正本はanalysis_eligibility_2026.csvのE-2フラグと理由列。PAのRE24・WPA・LI履歴は固定した作業Eの推定に対応するhistory_metrics_rebuiltに保存。dataset_links.csvが結合方法を定める。イベントはevent_idで結合し、同一PAの複数走者・同一投球上の複数記録を区別。元のイベント起点と公式順序の対応はevent_anchor_mapping.csv。得点起点のglobal orderは公式playEvents indexに直接転用しない。

## 仮説と残件
準備状況 {'partial': 24, 'ready': 12}。仮説が支持されたことを示す判定ではない。非PAの適格性と直後Sの対応には各起点の確認フラグを使う。group_A/Bは2カテゴリの場合のみ件数を記載し、3分類以上はcomparison_countsを参照。仮説12のgroup_Aは確定WE45〜55%、group_Bは範囲外。チーム行は独立試合として数えない。
| unit | needed_information | records |
|---|---|---|
| PA | PA_end_state | 21 |
| PA | RE24 | 17 |
| PA | WPA | 174 |
| game | end_six_WE_same_model | 9 |

## 検証と実行
52項目中失敗0。元データとA〜Eのハッシュはinput_integrityで処理前後照合。全観測のキー・順序、RE24式、WPA視点、先行H参照、分割を保存後CSVで再確認した。再構築したD-1/D-2の固有検証も各フォルダに保存。
コードはfetch_official.py、fetch_players.py、build_supplement.py、rebuild_history_outcome.py、validate_supplement.py、finalize_supplement.py。順序はREADME。大量データはiCloudへ保存し、Gitにはコード・設定例・小規模サマリーとメモを追加する。

## 制約
WEはSavant内部のモデル実装が非公開。途中イベントで複数原因のある変化は区間・公式原因列を併用。投手個人の責任失点は公式runner responsiblePitcherが存在する行に限定し、チーム得点から推定しない。進塁打は打者アウトの打球で既存走者が進んだ公式記録。バント企図は投球記述から確認できる範囲。全仮説の共通対象・同じ窓への限定は研究上の選択を伴う。観察研究から因果効果を自動的に確定しない。
