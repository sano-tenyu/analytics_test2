# 作業E-2　不足データ補完と研究プロジェクト整備

## 目的

公式の終了状態・途中イベント・当日登板情報を補完し、作業Fへ使う対象条件を明示する。

## 入力ファイル

iCloudのdataのコピー/research_pa_2026_build内のA〜EとStatcast raw。config/paths.local.jsonでdata_rootを指定する。元のCSVは参照用。

## 使用コード

scripts/run_supplement.pyからscripts/supplementationのfetch_official.py、fetch_players.py、build_supplement.py、rebuild_history_outcome.py、validate_supplement.py、finalize_supplement.pyを順に実行する。

## 実施した処理

保存済みPBP551試合を再利用し、PBP1,878試合と全2,429試合の当日出場・登録情報を取得。投球間隔・リトライ・キャッシュを使用。公式キーに加え打者・投手・回・表裏・結果・得点を照合した。敬遠や自動判定を終了イベントに含めた。元のRE表と試合分割を固定してRE24を再計算し、補完後SからD-1/D-2を再実行した。手作業で値を推測して埋めた行はない。

公式記録を全試合へ広げた際に、Statcast未観測の半回の交代アクションと、最初の投球より前の交代状態に対処した。前者の結果は不明を維持し、後者は確認できたE-2公式リプレイ状態を使用する。元のD-1/D-2コードは参照し、E-2出力内のコピーに限定してこの対応を適用した。

## 出力ファイル

標準保存先はdata_root/research_pa_2026_build/supplement_build_20261127。dataset_links.csvで新版S/H/Y・指標・対象フラグを結合する。大量CSV・公式キャッシュはGitに追加しない。小規模サマリーはreports/audit_summaries/E2。

## 主な結果

更新日 2026-11-27。

| indicator | before | after |
|---|---|---|
| end_state | 41759 | 183828 |
| RE24 | 75111 | 183832 |
| WPA | 183650 | 183675 |
| role_pending_core | 148700 | 0 |
| core_eligible | 38 | 148738 |
| six_unknown | 9 | 9 |
| multiple_exclusion_reasons | — | 16430 |
| hypothesis_ready | 12 | 12 |
| hypothesis_partial | 24 | 24 |
| event_confirmed | — | 280556 |
| position_player_PA | — | 779 |

終了状態の補完前41,759件は完了PAに限定した数。以前の42,198件は未完了439PAを含む。RE24は旧Eの確認済み値を残して追加したため、新しい公式終了状態の確認件数と一致しない。RE24の直前5PA履歴は159,893起点、WPAの直前5PA履歴は159,199起点で完全な窓を作成できた。

## 検証方法

保存後の全件CSVを読み直し、キー・順序・公式照合・アウトと走者・WPA視点・RE24式・先行H・試合分割・旧入力ハッシュを検証した。開幕戦2回表9PA、PA15三塁打、PA42盗塁、PA73暴投とその他の特殊例を照合した。新版H・Yの固有監査も再実行した。

## 検証結果

supplement_validation_2026.csvの52項目で失敗0。全2,429試合・184,288観測PA・183,849完了PAを保持。主要8表を再計算し、すべてSHA-256が一致した。reproducibility_check.jsonへ記録済み。研究用環境はPython3.12.14、pandas2.2.3、numpy2.3.5。

## 判定

B。共通条件を満たす148,738PAから、必要H・Yと指標の品質を満たす仮説別対象を選んでFへ進める。仮説はready12・partial24。readyは仮説が支持された意味ではない。

## 未解決事項

終了状態21完了PA、RE24が17PA、終了WPAが174PA、6回終了WEが9試合で未確定。21件は最終球後の牽制などとの時点分離が必要。仮説12は確定WE45〜55%の309試合を使用できる。交代・バント等の起点では直後WEが未確認のため、共通WE条件を厳密に適用する主分析は保留する行がある。各仮説のpending_countとイベント適格性表を参照する。継続したCの旧注記は元時点の監査情報で、新しい適格性の正本はE-2のanalysis_eligibility_2026.csv。

## 次工程との関係

Fでは仮説ごとの集計単位と比較群を確定する。PA起点でH/Yがそろう対象と、時点を確定したイベント起点を区別し、残った代理WEを確定値に混ぜない。最終評価360試合の性能を見て定義を変更しない。

出力先保護の単体テスト1件（3条件）も成功。[プロジェクト実行記録](../../reports/audit_summaries/E2/project_execution_record.md)を参照。
