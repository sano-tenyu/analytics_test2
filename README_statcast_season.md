# 2026年MLBレギュラーシーズンのStatcast取得

VS Codeで `analytics_test2` を開き、「ターミナル → 新しいターミナル」で以下を実行します。既存のPython 3.9以上の仮想環境を使います。追加インストールは不要です。

```sh
source .venv/bin/activate
python fetch_season.py --test
```

`--test` は開幕から試合のあった3日間（3月25〜27日）。確認後、以下で本取得を始めます。

```sh
python fetch_season.py --full
```

途中で止めるには Ctrl+C。同じコマンドで再開できます。テストの3日分も本取得で再利用します。取得は1プロセスずつ実行してください。既定の待機は3秒以上で、`--wait 5` のように延ばせます。通信やデータ検証の失敗時は最大3回再試行します。

- `fetch_game.py`：従来の1試合用。変更なし。新スクリプトはここから取得関数と保存先だけを再利用。
- `fetch_season.py`：MLB公式日程で終了済みの試合を特定し、Savantから試合日ごとに取得。各日で `game_type=R` と公式の試合ID集合を照合し、必須列とCSV構造を検証。
- `data/statcast_2026_daily/YYYY-MM-DD.csv`：検証後に確定する日別ファイル。空欄やNaNを残し、元の列をすべて保存。
- `data/statcast_2026_daily/schedule.json`：照合用の公式日程。日付はMLB公式日付（日本時間ではありません）。
- `data/statcast_2026_regular_season_raw_test.csv`：3日テストの結果。
- `data/statcast_2026_regular_season_raw.csv`：全対象日成功時の最終出力。失敗日が残る場合は `_partial.csv` を別名で保存。
- `data/statcast_2026_failed_dates.json`（テストは `statcast_2026_test_failed_dates.json`）：直近の実行の失敗日と理由。

最終CSVは試合日、試合ID、打席番号、投球番号の順に並びます。日別に列構成が異なる場合は列の和集合を保存します。投球キーと内容が同じ行のみ出力時にまとめ、同じキーで内容が異なる場合は日付を失敗扱いにして黙って捨てません。欠損率は空欄または文字列NaNを数え、値は変換しません。

公式日程との照合は試合が含まれるかの確認です。個々の試合ですべての球が配信されたことまでは保証しません。日付の対応や収録範囲が一致しない日は失敗ログで確認してください。打席CSVや履歴変数はこのスクリプトでは作りません。

[MLBの2026年日程](https://www.mlb.com/press-release/press-release-mlb-announces-2026-regular-season-schedule) ・ [Statcast CSV列の公式説明](https://baseballsavant.mlb.com/csv-docs)
