# 初めてのMLB「流れ」分析

対象は現地2026年3月25日（日本時間3月26日）、Yankees対Giants、gamePk **823244**。最終スコアは7–0です。まずはデータ取得と2回表の確認だけを行います。「流れ」の自動判定はまだ行いません。

## 1. VS Codeでフォルダを開く

VS Codeの「ファイル → フォルダーを開く」で `/Users/tenyu/未来想像プロジェクト/analytics_test2` を開き、「ターミナル → 新しいターミナル」を選びます。

## 2. 仮想環境と依存関係

```sh
cd "/Users/tenyu/未来想像プロジェクト/analytics_test2"
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python fetch_game.py --offline
```

Python 3.9以上が必要です。`.venv` が作成済みなら、作成コマンドは初回以降不要です。標準ライブラリのみを使うので、`pip install` は不要です。VS Codeの「Python: Select Interpreter」で `.venv/bin/python` を選べます。

成功すると全試合がStatcast 258行・打席結果74行、2回表がStatcast 21行・打席結果9行と表示されます。今回は2026年の指定1試合を対象にします。

## 3. 試合全体を取得して、2回表を抽出する

Macで仮想環境を有効にした状態で：

```sh
python fetch_game.py
```

MLB公式の試合記録と、Baseball Savantの対象日CSVを取得します。CSVは `game_pk == 823244` で絞り、`at_bat_number` → `pitch_number` の順に並べます。その後 `inning == 2` と `inning_topbot == "Top"` の両方を満たす行を抽出します。元データが新しい順でも、出力は試合の進行順になります。

ネット接続なしで、同梱の取得済みデータからCSVを作り直す場合：

```sh
python fetch_game.py --offline
```

有効化していない場合、Macでは `.venv/bin/python fetch_game.py --offline` でも実行できます。

## 4. ファイル構成

```text
analytics_test2/
├── README.md
├── requirements.txt
├── fetch_game.py
├── .venv/                           実験専用のPython環境
└── data/
    ├── mlb_feed_823244.json          MLB公式の元データ
    ├── statcast_day_raw.csv          Savantから取得した対象日の元CSV
    ├── provenance.json              取得元URLと取得日時
    ├── game_823244_pitches.csv       全試合のStatcast行
    ├── top2_pitches.csv              2回表のStatcast行
    ├── game_823244_plate_appearances.csv  全試合の打席結果
    └── top2_plate_appearances.csv     2回表の打席結果
```

CSVはExcelでも開きやすいUTF-8 BOM付きです。再実行すると同じ名前の出力を上書きします。自分の分析メモは別ファイルへ保存してください。

## 5. まず打席結果を読む

VS Codeのエクスプローラーから `data/top2_plate_appearances.csv` を開きます。表形式で見たい場合はExcelでも開けます。

|順番|打者|公式結果|打席終了時のNYY得点|
|---:|---|---|---:|
|1|Ben Rice|ゴロアウト|0|
|2|Giancarlo Stanton|単打|0|
|3|Jazz Chisholm Jr.|死球|0|
|4|José Caballero|単打|1|
|5|Ryan McMahon|単打|3|
|6|Austin Wells|単打|3|
|7|Trent Grisham|三塁打|5|
|8|Aaron Judge|三振|5|
|9|Cody Bellinger|三振|5|

前の会話にあった「Caballeroの二塁打」は、公式記録では**単打**です。送球中の進塁と安打の種類を区別します。

`runs_during_pa` は、その打席に含まれる間のチーム得点増分です。打点（RBI）とは異なります。`outs_after` は打席終了後のアウト数です。このCSVは打席単位で、盗塁・牽制・投手交代等を独立した行として網羅したものではありません。詳細は元JSONに保存されています。

## 6. 次に投球データを読む

`top2_pitches.csv` で、最初は次の列だけ見てください。

|列|意味|
|---|---|
|at_bat_number / pitch_number|試合内の打席番号／打席内の投球番号|
|events|その行に付与された打席結果等。途中の球では空欄が多い|
|description|各球の判定・結果|
|outs_when_up|投球前のアウト数|
|on_1b / on_2b / on_3b|投球前の走者ID。空欄は走者なし|
|away_score / home_score|投球前の得点|
|post_away_score / post_home_score|その行の後の得点|
|delta_home_win_exp|ホームの勝利期待値の変化。NYYはビジターなので符号を反転して読む|
|delta_run_exp|得点期待値に関する変化量。REそのものではない|
|home_win_exp / bat_win_exp|提供されている勝利期待値。時点や定義は公式列説明も確認する|

勝利期待値の変化が0.05なら5パーセントポイントです。欠損は0に置換せず、そのまま残します。Statcast行は取得元のままなので、自動判定・計測欠損等を含む可能性があります。「行数＝実際に投げた球数」とは先に決めつけません。

今回の確認ポイントは、Stantonの単打からGrishamの三塁打までの6打席を「流れ候補」として見ることです。1アウト後に6打席続けてアウトを取られず5点が入り、その後2三振で終了しています。これは探索の候補であり、流れが存在することの統計的な証明ではありません。

## 困ったとき

- `python` が見つからない：Macでは `python3` を使い、仮想環境を有効にします。
- ファイルが見つからない：ターミナルが `fetch_game.py` のあるフォルダか確認します。
- 通信・証明書エラー：まず `--offline` で同梱データを確認します。再取得時は接続環境やPythonの証明書設定を確認してください。証明書検証は無効にしません。
- 対象試合が0行というエラー：空データを成功扱いしない仕様です。取得元の提供状況を確認してください。

公式参照：
- [MLB公式試合データ](https://statsapi.mlb.com/api/v1.1/game/823244/feed/live)
- [Statcast CSV列説明](https://baseballsavant.mlb.com/csv-docs)


## 研究メモとのつながり

2回表の5得点は観察例です。「流れ」の検証では、打席開始前のイニング・点差・アウト・走者状況などが似ていて、直前の履歴が異なる場面を複数試合から集め、次の打席の結果や初球の行動を比較します。比較に使う履歴は対象打席より前の情報だけで作ります。今回のCSVにはその準備に使う列を残しています。絶対値のREやLIはこのスクリプトでは計算しません。

[未来創造研究メモ・指定タブ](https://docs.google.com/document/d/1y6xWBuK8Ttfdc3l_cH34oi5sRvEne4qyAcx2y6u-CC4/edit?tab=t.gkjqsvimbdss)
