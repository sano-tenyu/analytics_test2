# プロ野球における試合の流れの可視化と分析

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

## 2026年レギュラーシーズンの研究記録（作業Eまで）

シーズンの取得後、716,792件のStatcast観測を184,288打席にまとめ、現在状態S・過去履歴H・未来結果Yを作成しました。完了打席は183,849件です。次の作業はE-2の不足データ補完です。

| 工程 | コード・記録 | 確認できる結果 |
|---|---|---|
| 取得・初期監査 | [シーズン取得手順](README_statcast_season.md) | [生CSVの監査](research_audits/statcast_audit/Statcast監査レポート.md)・[開幕戦74打席の照合](research_audits/pa_audit/投球・打席集約_検証レポート.md) |
| 研究用打席表 | [打席表を作成](data/research_pa_2026_build/build_research_pa.py) | [打席と途中イベントの集約結果](data/research_pa_2026_build/pa_build_audit_report.md) |
| A　品質確認・補完 | [品質確認コード](data/research_pa_2026_build/quality_checked_20261127/quality_check.py) | [得点不連続41区間・打席番号欠番38件の監査](data/research_pa_2026_build/quality_checked_20261127/pa_quality_audit_report.md) |
| B　打席の時系列 | [打席順を作成](data/research_pa_2026_build/sequence_build_20261127/build_pa_sequence.py) | [完了・未完了打席の扱い](data/research_pa_2026_build/sequence_build_20261127/pa_sequence_audit_report.md) |
| C　現在状態S | [開始状態を作成](data/research_pa_2026_build/state_build_20261127/build_current_state.py) | [開始状態の検証](data/research_pa_2026_build/state_build_20261127/state_build_audit_report.md) |
| D-1　過去履歴H | [履歴を作成](data/research_pa_2026_build/history_build_20261127/build_past_history.py) | [直前の打席・イニング履歴の検証](data/research_pa_2026_build/history_build_20261127/history_build_audit_report.md) |
| D-2　未来結果Y | [未来結果を作成](data/research_pa_2026_build/future_outcome_build_20261127/build_future_outcome.py) | [未来の打席・イニング・勝敗の検証](data/research_pa_2026_build/future_outcome_build_20261127/outcome_build_audit_report.md) |
| E　WE・WPA・RE・RE24・LI | [指標を作成](data/research_pa_2026_build/metric_build_20261127/build_metrics.py) | [監査報告](data/research_pa_2026_build/metric_build_20261127/metric_build_audit_report.md)・[開幕戦の推移図](data/research_pa_2026_build/metric_build_20261127/figures/game_823244.svg) |

### 結果の読み方

作業Eの判定は **B**。開始WE・RE・LIは全184,288観測打席で利用できます。完了打席のうちWPAは183,650件、RE24は75,111件です。終了状態が不明な打席のRE24は空欄です。開幕戦2回表の打席15では、三塁打で2得点し、攻撃側WEが80.1%から90.9%になりました。[サンプル照合表](data/research_pa_2026_build/metric_build_20261127/metric_sample_validation_2026.csv)

仮説12では6回裏終了WEを2,419試合で確認し、45〜55%に309試合が該当しました。9試合は代理値のみです。E-2では終了アウト・走者状態、野手登板の判定、未確定の6回終了WEを優先します。[補完一覧](data/research_pa_2026_build/metric_build_20261127/metric_supplement_required.csv)

既存のS・H・Yと作業Eの打席表は `game_pk` と `at_bat_number` で結合します。途中イベントは一打席に複数あり得ます。[データ辞書](data/research_pa_2026_build/metric_build_20261127/data_dictionary.md)

### VS Codeでの再計算

完成したCSV・図・メモはそのまま開けます。再計算すると各工程のフォルダ内に結果を書き出します。取得用の既存環境とは別に、研究コードを実行したPython 3.12系と依存ライブラリを使う手順です。新しくクローンした場合は、先に `git lfs pull` で大容量CSVを展開してください。

```sh
python3.12 -m venv .venv-research
source .venv-research/bin/activate
python -m pip install -r requirements-research.txt
study=data/research_pa_2026_build
python "$study/metric_build_20261127/build_metrics.py"
```

全工程を再計算する場合は、プロジェクトのルートで上記の環境を有効にし、次の順に実行します。保存済みの公式プレー記録は各 `pbp_cache` にあります。

```sh
study=data/research_pa_2026_build
python "$study/build_research_pa.py"
python "$study/write_build_report.py"
python "$study/quality_checked_20261127/prepare.py"
python "$study/quality_checked_20261127/quality_check.py"
python "$study/quality_checked_20261127/verify_and_report.py"
python "$study/sequence_build_20261127/build_pa_sequence.py"
python "$study/state_build_20261127/build_current_state.py"
python "$study/history_build_20261127/build_past_history.py"
python "$study/future_outcome_build_20261127/build_future_outcome.py"
python "$study/metric_build_20261127/build_metrics.py"
```

## 作業E-2と研究プロジェクトの再実行

研究目的は、現在状況だけでは説明できない過去展開の持続的な影響を調べることです。基本式は `M(t,h) = E[Y(t,h) | S(t), H(t)] - E[Y(t,h) | S(t)]`。Sは現在状態、Hは過去履歴、Yは未来結果、hは追跡する幅です。WE・RE・LI自体は流れMとは区別します。

[研究概要](docs/research_overview.md)、[定義](docs/research_definition.md)、[36仮説](docs/hypotheses_36.md)、[パイプライン](docs/analysis_pipeline.md)、[方法](docs/methodology.md)、[変数辞書](docs/data_dictionary.md)、[設計判断](docs/decisions.md)、[制約](docs/limitations.md)を参照してください。各工程の記録は [docs/progress](docs/progress) にあります。

E-2は `scripts/supplementation` のコードで公式の終了状態・走塁・交代・当日ポジションを補完し、元のA〜Eを参照した新版S/H/Yを作ります。既存コードの配置は上の工程一覧に対応します。更新日と実測の補完件数、検証結果は [E-2の進捗](docs/progress/E2_supplementation.md) に記載します。

### 環境と保存先

研究コードはPython 3.12とrequirements-research.txtのpandas・numpyを使用します。仮想環境を有効にして、設定例を個人用設定へコピーしてください。

```sh
python3.12 -m venv .venv-research
source .venv-research/bin/activate
python -m pip install -r requirements-research.txt
cp config/paths.example.json config/paths.local.json
```

`config/paths.local.json` のdata_rootに、Statcast rawとresearch_pa_2026_buildが置かれたデータフォルダを指定します。標準出力先はその下の `research_pa_2026_build/supplement_build_20261127`。設定にoutputを追加すると変更できます。個人用設定と大量キャッシュはGit対象外です。

### E-2の実行順

```sh
python scripts/run_supplement.py --config config/paths.local.json --stage fetch
python scripts/run_supplement.py --config config/paths.local.json --stage players
python scripts/run_supplement.py --config config/paths.local.json --stage build
python scripts/run_supplement.py --config config/paths.local.json --stage rebuild
python scripts/run_supplement.py --config config/paths.local.json --stage validate
python scripts/run_supplement.py --config config/paths.local.json --stage finalize
```

全工程を同じ順で実行するには `--stage all`。取得はキャッシュを再利用し、最大4回再試行します。取得後の再実行はbuildから開始できます。検証だけを行うにはvalidateを指定します。E-2自身の既存出力は再計算で更新します。元のA〜Eを出力先に指定すると実行を停止します。

`official_game_data_manifest.csv` に取得元、`dataset_links.csv` に結合対象とキー、`supplement_validation_2026.csv` に全件検算、`supplement_build_audit_report.md` に結果を保存します。再構築したS/H/Yは出力内のrebuilt_dataにあります。Fでは `research_pa_2026_final_candidate.csv` と目的別eligible列に、必要な履歴・未来窓・指標の確認条件を追加します。

### 今後の工程とデータ管理

F基礎集計・EDA・仮説探索、G履歴なしモデル、H履歴ありモデル、Iモデル比較、J持続性・介入・行動分析、K数式化、L妥当性検証・可視化を予定しています。学習1,705・検証364・最終評価360試合の区分を維持します。未来窓の有無を説明変数へ入れず、イベントとPA全体の得点価値の二重集計を避けます。延長・サヨナラ・野手登板の扱いは目的別に明示します。観察研究から因果関係を断定しません。

新たな大規模CSVと公式キャッシュはiCloudへ保存し、Gitにはコード・設定例・研究メモ・小規模サマリーを登録します。以前からGit LFS等で管理されているA〜Eのデータはその履歴を維持しています。

### E-2の確定結果

2026-11-27更新。判定B。全2,429試合・184,288観測PAを保持し、RE24は183,832完了PA、WPAは183,675完了PAで利用できます。野手登板判定の保留は0件、共通の主分析対象は148,738PAです。終了状態21完了PA、RE24の17PA、終了WPAの174PA、6回終了WEの9試合は未確定です。仮説の準備状況はready12・partial24。必要な履歴・未来窓とイベント直後のWE確認は仮説別に追加してください。

[補完の詳細](docs/progress/E2_supplementation.md)、[監査報告](reports/audit_summaries/E2/supplement_build_audit_report.md)、[52項目の検算](reports/audit_summaries/E2/supplement_validation_2026.csv)、[主要8表の再計算一致](reports/audit_summaries/E2/reproducibility_check.json)を保存しました。

このMacでは .venv-research を作成済みです。新しいE-2コードは設定ファイル経由でiCloudを読みます。現在の対象確定にはE-2版のanalysis_eligibility_2026.csvを使用してください。

```sh
source .venv-research/bin/activate
python scripts/run_supplement.py --config config/paths.local.json --stage validate
python -m unittest discover -s tests
```

## 作業F　基礎集計・36仮説の探索

2026-12-04更新、development_2で実施。学習1,705試合・129,289観測PA、共通対象103,808PAでEDAを行いました。検証364試合は独立確認へ保持し、最終評価360試合のYを探索へ使用していません。

```sh
source .venv-research/bin/activate
python -m pip install -r requirements-phase-f.txt
python scripts/run_phase_f.py --config config/paths.local.json --resume
python -m unittest discover -s tests -v
```

設定は既存のconfig/paths.local.jsonを使用します。出力先はdata_rootのresearch_pa_2026_build/eda_hypothesis_build_20261204。--resumeは入力ハッシュを照合したPA・相関キャッシュを再利用して再開します。結果CSVは途中ファイルから置換して保存します。

36項目すべてに結果または分析不能理由を記録し、31項目で所定の件数条件を満たす調整・対応比較ができました。正の関連3・負の関連2・結論保留26・比較可能性不足2・データ不足3です。回・表裏・点差・アウト・走者を揃え、試合クラスターの95%区間と主要比較のFDRを計算しました。

本塁打後の初球Swingは+4.40pp、同一打者の先行2PA凡退後Chaseは+1.82pp、同一投手連続奪三振後の次PA三振は+2.12pp。連続出塁とチャンス形成球数では、単純差と状態調整後の方向が異なりました。選手内比較の不足、共通サポートへの対象変更、未観測の交絡が残るため、G/H/Iで追加予測価値を確認します。

[36仮説の結果](docs/phase_f_hypothesis_results.md)、[方法](docs/phase_f_methodology.md)、[履歴候補](docs/phase_f_candidate_factors.md)、[Fの進捗と制約](docs/progress/F_exploratory_analysis.md)、[監査](reports/audit_summaries/F_audit_summary.md)を参照してください。

このMacでは[全体EDA](output/eda_hypothesis_build_20261204/f_eda_report.md)、[全図](output/eda_hypothesis_build_20261204/figures)、[主要比較のフォレスト](output/eda_hypothesis_build_20261204/figures/hypotheses/forest_probability.png)をVS Codeで開けます。大量データと画像の実体はiCloud内です。

判定B。仮説9・17は共通サポート、30は保持件数、31・32は直後WEなどの制約があります。6回終了WE45〜55%の学習対象は217試合です。Fの差は履歴群間の探索的関連で、Mの確定や未知データでの予測改善はG/H/Iへ引き継ぎます。

## 作業G　現在状態Sのみの基準モデル

2026-12-04更新、development_3。学習1705試合・core103808PAで、Sだけから5種類の未来結果を予測。主Yは未来3完了PA得点有無（半回をまたぐ同チーム窓）と現在半回の残り得点有無。未来窓不足は欠損のまま。過去履歴Hと現在PAのWPA/RE24は入力しません。

```sh
source .venv-research/bin/activate
python -m pip install -r requirements-phase-g.txt
python scripts/run_phase_g.py --config config/paths.local.json --resume
python scripts/verify_phase_g.py --config config/paths.local.json
python -m unittest discover -s tests -v
```

初回の新規フォルダ実行は--resumeなしでも可。--stage cvで学習内選択まで。完了済みフォルダの非resume上書きは拒否します。configのdata_root以下のresearch_pa_2026_build/baseline_model_build_20261204へ保存します。モデルはそのmodels、OOF/検証予測も同じフォルダです。

S0は回・表裏・点差・アウト・走者。S1はWE/RE/LI、S2は左右・先行球数・球場・現在得点、S3は選手IDも追加。Dummy、ロジスティック/Poisson、HistGradientBoostingを比較しました。前方3foldの学習内CVで選択し、RE/LIは各学習集合内で再推定。前処理もfold内だけで学習します。

選択モデルは全YでS0、出塁はロジスティック、他は非線形。独立検証364試合で、未来3PA得点のLogLossはDummy0.5401→0.4828、半回残り得点は0.5682→0.5098。未来5PA得点のMAEは0.7334→0.6772。現在PA出塁は改善せず、次回攻撃得点の改善は小さい結果でした。主要YのECEは0.0054/0.0062ですが状態別の偏りは残ります。検証結果に合わせた再選択はしていません。

411項目の検証・218項目の独立検算・22テストが成功。65モデルを再読み込みして全検証予測を再現し、主要8表の再実行一致を確認。最終評価360試合のYは使用していません。

[結果](docs/phase_g_results.md)、[方法](docs/phase_g_methodology.md)、[H比較仕様](docs/phase_g_handoff.md)、[進捗・制約](docs/progress/G_baseline_model.md)、[監査](reports/audit_summaries/G_audit_summary.md)。このMacでは[全出力](output/baseline_model_build_20261204)、[主要Yの校正図](output/baseline_model_build_20261204/figures/Y2_calibration.png)をVS Codeで参照できます。

判定B。Hではg_analysis_eligibilityの共通対象ID、g_cv_folds、g_comparison_contract、保存予測を再利用し、同じS/Y/起点/対象/評価で履歴を追加します。Mや履歴の追加予測価値はGでは算出していません。

## 作業H　現在状態と過去履歴の予測比較

2026-12-04、development_4。Gの共通対象と前方3foldを使い、SのみとS＋Hを同じ学習打席・検証打席で比較。主Yは未来3完了PAの得点有無と現在半回の残り得点有無。S0は回、表裏、点差、アウト、走者。H1〜H7は直近打席、前回攻守、得点経路・期待値、介入、統合、拡張、F候補。

研究用仮想環境とGの依存関係を再利用します。

```sh
source .venv-research/bin/activate
python -m pip install -r requirements-phase-g.txt
python scripts/run_phase_h.py --config config/paths.local.json --resume
python scripts/verify_phase_h.py --config config/paths.local.json
python -m unittest discover -s tests -v
```

新規計算では空の作業H専用フォルダを使います。--stage cvで検証Yを使わず凍結まで進められます。出力はiCloudのresearch_pa_2026_build/history_model_build_20261204です。モデル・全PA予測・キャッシュはiCloudに保存しています。

主要YはY2はH4 / Y4はH4を採用した。未来3PA得点は、同じ学習・検証行に揃えたSとS＋HでLog Loss 0.484713→0.484909（差+0.000196）。半回残り得点は0.509761→0.510047（差+0.000286）。主要2Yの対応95%区間はいずれも0を含み、履歴追加による安定した改善は確認できなかった。

全件監査759項目・独立検算126項目が成功。テスト34件（H12件＋既存22件）が成功。 最終評価360試合のYは使用していません。

判定B。作業Iでは凍結したS＋H、同じ対象で再学習したS、比較用の対応予測CSVを使用します。詳細は[結果](docs/phase_h_results.md)、[方法](docs/phase_h_methodology.md)、[Iへの仕様](docs/phase_h_handoff.md)、[検証と制約](docs/progress/H_history_model.md)を参照。このMacでは[全出力](output/history_model_build_20261204)へ移動できます。


## 作業H2：実装修正・影響確認・再評価

最終評価Yの値解析を遮断する専用入力、既存PBPのkind非依存検証、欠損理由修正、H4感度分析を追加した。development_5の未コミット変更。旧F/G/H出力は保持。

- [H2結果・14項目の報告](docs/phase_h2_results.md)
- [Iへの引継ぎ](docs/phase_h2_handoff.md)
- 正式出力：`output/history_model_repair_20261211_r2`（iCloud実体）
- 入力封印：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211/input_partitions`
- 42/127モデル再学習、85再利用、感度分析12モデル追加。62テストと各監査成功。
- 主要Y2/Y4で安定改善は確認されなかった。H2は修正工程としてA、I未開始。

### 実行方法

`.venv-research`と既存requirements-phase-g.txtを使用する。既存出力を上書きしないため、新しい一意な出力名を指定する。

```bash
# 以下の出力名は実行ごとに未使用の名前へ変更する
.venv-research/bin/python scripts/prepare_h2_inputs.py --config config/paths.local.json --output /path/to/new_inputs
.venv-research/bin/python scripts/run_phase_h2.py --config config/paths.local.json --safe-inputs /path/to/new_inputs --previous output/history_model_build_20261204 --output /path/to/history_model_repair_NEW
MLB_SAFE_INPUTS_ROOT=/path/to/new_inputs .venv-research/bin/python scripts/verify_phase_h.py --config config/paths.local.json --output /path/to/history_model_repair_NEW
.venv-research/bin/python scripts/verify_phase_h2.py --config config/paths.local.json --safe-inputs /path/to/new_inputs --output /path/to/history_model_repair_NEW
.venv-research/bin/python -m unittest discover -s tests -v
```

G/Hの通常読み込みも`MLB_SAFE_INPUTS_ROOT`を必須化した。元の全試合CSVをそのまま解析する経路へのフォールバックはない。分離段階とハッシュ検証は元CSVのバイト列を読むが、最終評価Yを値として解析・分析利用しない。test用の入力ファイル・実行スイッチは作成していない。

比較用Hの選択と有用性判定を区別する。H4感度分析B/C/Dを性能を理由に主仕様へ採用しない。旧結果は書き換えず、H2の対象・予測・モデル・評価をセットでIへ渡す。


## 作業I：既存モデルの正式比較

H2正式版r2の凍結モデルを比較し、予測期待値差と損失差を分けて検証した。主2対象の安定した改善は確認できなかった。S2/S3＋H4の追加4モデルは補助比較で、主選択は変更しない。

- [詳細結果](docs/phase_i_results.md)・[引継ぎ](docs/phase_i_handoff.md)
- 出力：`output/phase_i_existing_model_comparison_20261211`（iCloud実体）
- 暫定M：同一PAのS＋H予測−S予測。分類は確率差、Y3は期待得点数差。正式指標・因果効果ではない。
- 既存指標比較は開始前既知と終了後の記述値を区別。最終360試合Yを使用しない。

```bash
# 未使用の出力名を指定する。既存出力は上書きしない。
.venv-research/bin/python scripts/run_phase_i.py --config config/paths.local.json --h2 output/history_model_repair_20261211_r2 --safe-inputs '/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211/input_partitions' --output /path/to/phase_i_existing_model_comparison_NEW
.venv-research/bin/python -m unittest discover -s tests -v
```

同じ検証364試合は再利用済み。暫定Mの値だけで流れの存在や持続を断定しない。全変更はdevelopment_6に未コミットで残す。J以降は未開始。

独立検算は scripts/verify_phase_i.py、最終化は scripts/finalize_phase_i.py を使い、いずれも --config と --output を指定する。テストログは出力先 i_tests.log へ保存する。CSVは17桁保存、数値読込はround_trip。


## 作業J：持続性・投手交代・行動変化

**B：条件付き完了**。主1〜5PA・補助6〜10PA、公式PBP投手交代、打者/投手行動、36仮説対応を分析。[結果](docs/phase_j_results.md)、[事前仕様](docs/phase_j_analysis_plan.md)、[引継ぎ](docs/phase_j_handoff.md)。最終評価360試合のYは未使用。K/L未開始。

```bash
.venv-research/bin/python -B scripts/run_phase_j.py --stage j1
.venv-research/bin/python -B scripts/run_phase_j.py --stage j2
.venv-research/bin/python -B scripts/run_phase_j.py --stage j3
.venv-research/bin/python -B scripts/run_phase_j.py --stage report
.venv-research/bin/python -B -m unittest discover -s tests
```

出力：`output/phase_j_temporal_intervention_behavior_20261216`（iCloud実体へのリンク）。追加の初回分離は`scripts/prepare_phase_j.py --config config/paths.local.json --output 新規入力ディレクトリ`。既存H2入力も必要。通常実行で元データを再取得しない。development_7で全て未コミット。


## 作業K：暫定Mの多面的検証

**B：条件付き完了**。得点・出塁・三振・打者/投手行動のMを個別評価し、意思決定Mは判断機会の分母未復元のため保留。分布・時系列・構造重複対照・既存指標・モデル/学習期間安定性・実測対応・採否を保存。主/補助/感度を区別する。最終360試合Y未使用、正式開始終了閾値・単一統合Mなし、L未実施。

[事前仕様](docs/phase_k_analysis_plan.md)・[14項目の結果](docs/phase_k_results.md)・[引継ぎ](docs/phase_k_handoff.md)

```bash
.venv-research/bin/python -B scripts/run_phase_k.py --stage train
.venv-research/bin/python -B scripts/run_phase_k.py --stage predict
.venv-research/bin/python -B scripts/run_phase_k.py --stage analyze
.venv-research/bin/python -B scripts/run_phase_k.py --stage report
.venv-research/bin/python -B -m unittest discover -s tests
```

新しい出力先で再現する場合は`--stage prepare --output 新規の絶対パス`を先に実行し、後続の各stageにも同じ`--output`を付ける。既存出力をprepareで上書きしない。

入力はJのSHA封印済み学習1705/検証364試合。既存I/Jモデルを再利用し、追加行動モデルの系列はtrain内3前向きfoldで固定。出力は`output/phase_k_m_indicator_validation_20261216`（iCloud実体）。検証は反復利用され、指標採否は暫定。development_8の未コミット変更として保存。


## 作業K-R1：既存結果の総点検・原因分析

**A：診断工程完了**。391保存仕様・対応予測を検算しA0/B373/C18、意思決定保留別1を再現。学習安定性375件は未実施で、不安定と同義ではない。FF符号不一致は同27,587球中7,677球。単一原因は断定せず、事実→原因仮説→不足検証→再設計を15論点・14検証・3案に整理した。

[仕様](docs/phase_k_r1_analysis_plan.md)・[15項目の結果](docs/phase_k_r1_results.md)・[K-R2引継ぎ](docs/phase_k_r1_handoff.md)・[進捗](docs/progress/K_R1_diagnostic_review.md)。出力は`output/phase_k_r1_diagnostic_review_20261216`（iCloud実体）。新規学習・推論・特徴量・M実装なし、最終360試合Y未使用。K-R2/K-R3/Lは未実行。development_9に未コミットで保存。

```sh
# 必ず未使用の絶対出力パスを指定。既存Kも既存K-R1も上書きしない。
.venv-research/bin/python -B scripts/run_phase_k_r1.py --output /path/to/phase_k_r1_diagnostic_review_NEW
.venv-research/bin/python -B scripts/report_phase_k_r1.py --output /path/to/phase_k_r1_diagnostic_review_NEW
.venv-research/bin/python -B -m unittest discover -s tests -p test_phase_k_r1.py
```

既存Kのtrain/predict/analyzeは診断時には実行しない。K-R1テストは純粋集計13件のみで、学習を含む既存全テストの再実行はしない。再実行はK-R1以外の追加変更がないdevelopment_9で行い、README追記の重複はレビューする。


## 作業K-R2：推定方法・安定性の比較

**B：条件付き完了**。既存の基本式とS/H/Yを維持し、24論理仕様でA独立2モデル/B共有基準OOF補正/C正則化・複雑度/D共通等重みを比較。主15を5領域均等に固定。5主領域h1で試合単位12回再学習、既知DGP対照を実施。B非線形・全工程bootstrap、実MLBの交換null、精密な多数回区間は未実施。`venue_id`は検証全欠損で、球場調整の成立と解釈しない。

[計画](docs/phase_k_r2_analysis_plan.md)・[19項目の結果](docs/phase_k_r2_results.md)・[引継ぎ](docs/phase_k_r2_handoff.md)。出力は`output/phase_k_r2_estimation_review_20261218`（iCloud実体）。development_10のみ、未コミット、最終360YとK-R3/K-R4/Lは未使用。

```sh
# 新規の未使用出力へ準備し、全stageに同じ出力を指定する
.venv-research/bin/python -B scripts/prepare_phase_k_r2.py --output /path/to/phase_k_r2_NEW
.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage train --output /path/to/phase_k_r2_NEW
.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage analyze --output /path/to/phase_k_r2_NEW
.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage report --output /path/to/phase_k_r2_NEW
.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage verify --output /path/to/phase_k_r2_NEW
```

学習は専用出力のSHA一致キャッシュから再開でき、reportは二重追記を拒否する。旧Kのtrain/predictを実行しない。主/補助・反復validation・学習標本不確実性を区別し、正式な流れ指標は採用していない。


## 作業K-R3-1

工程B。P06を登板直前の味方攻撃とセーブ結果の関連へ更新。`output/phase_k_r3_1_pitcher_appearance_dataset_20261218_r2`。 [計画](docs/phase_k_r3_1_analysis_plan.md)・[設計](docs/phase_k_r3_1_dataset_design.md)・[結果](docs/phase_k_r3_1_results.md)・[引継ぎ](docs/phase_k_r3_1_handoff.md)。

`.venv-research/bin/python -B scripts/build_phase_k_r3_1.py --output 新規絶対パス` 、`scripts/enrich_phase_k_r3_1.py --output 同じパス`、`scripts/report_phase_k_r3_1.py --output 同じパス` を使用。


## 作業K-R3-2 総合再点検

**C：未完了（主要監査・一部修正済み）**。development_13。実読34表・列名789。球場の公式game_pk補完表、BF別定義表、P06比較仕様を作成した。詳細は[結果](docs/phase_k_r3_2_results.md)・[引継ぎ](docs/phase_k_r3_2_handoff.md)。出力はoutput/phase_k_r3_2_comprehensive_review_20261218。最終360未使用。


追加監査でアウト2件および登板実績なし1件の修正差分を確定。P01〜P12の観測候補数を記録。182テスト・80独立検算成功。


## K-R3-2-R 修正・再構築・再評価

**B：条件付き完了。** 主なデータ修正、28関連表の全再構築、独立指標検算、S/H/Y再構築、既存391系列の影響確認とR2代表24×6の対照再評価を実施。P09/P10・意思決定の適格性、Fの公式イベント再実行、独立最終評価、学習標本再抽出の追加評価が残る。後続の条件付き検証に使用できる。仮説検定や新指標の採用は今回実施しない。

全2,069試合の球場を補完、17,577登板の公式BF・アウト・球数一致、28表再構築。固定PA S/H/Yと元の比較族の再評価を実施。出力 output/phase_k_r3_2_r_reconstruction_20261219。詳細 [結果](docs/phase_k_r3_2_r_results.md)・[引継ぎ](docs/phase_k_r3_2_r_handoff.md)。development_14 未コミット。最終評価360内容未使用。


## K-R3-3 投手関連仮説の検証（2026-12-23）

**B：条件付き完了。** development_15。学習1705・検証364試合、156555 PA・608450実投球。主関連13比較中11推定、P09/P11は共通支持域不足。主関連のBH補正後支持0、対応予測185仕様中P07改善1・P12悪化1・183不明。固定起点154仕様で改善確認0。Mの公式・研究定義は従前通り。最終360試合未使用。

[計画](docs/phase_k_r3_3_analysis_plan.md)・[総合結果](docs/phase_k_r3_3_results.md)・[引継ぎ](docs/phase_k_r3_3_handoff.md)・[進捗](docs/progress/K_R3_3_pitcher_hypothesis_analysis.md)。出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。

実行順は `run_phase_k_r3_3.py` → `phase_k_r3_3_pending_support.py` → `phase_k_r3_3_p10.py` → `phase_k_r3_3_supplement.py` → `phase_k_r3_3_persistence.py` → `phase_k_r3_3_secondary.py` → `phase_k_r3_3_domains.py` → `phase_k_r3_3_horizon_points.py` → `verify_phase_k_r3_3.py` → `finalize_phase_k_r3_3.py`（各scripts/、.venv-research/bin/python -B、リポジトリルートから）。再実行時は環境変数 KR33_OUTPUT に新規出力の絶対パスを設定。旧出力を上書きしない。


## K-R3-6 複合数式設計・予備検証（2026-12-24）

**B：条件付き完了。** development_16。工程変更：K-R3-6→K-R3-7→K-R3-8→K-R3-4→K-R3-5→K-R4→L。WE・WPA・RE・RE24・LIの数学的関係、尺度、重み、統合/分離、OOF残差、モデル・アブレーションを評価。固定2,069試合、最終360未使用。正式採用数式は保留。

[計画](docs/phase_k_r3_6_analysis_plan.md)・[総合結果](docs/phase_k_r3_6_results.md)・[引継ぎ](docs/phase_k_r3_6_handoff.md)・[進捗](docs/progress/K_R3_6_composite_formula_design.md)。出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。

実行はリポジトリルートの既存 .venv-research/bin/python -B で scripts/run_phase_k_r3_6.py --stage prepare --output 新規絶対パス、その後 --stage evaluate、audit_phase_k_r3_6.py、supplement_phase_k_r3_6.py、report_phase_k_r3_6.py（いずれも --output 同じパス）。準備済みprepared.joblibから評価再開可能。


## K-R3-7 時間構造・蓄積・減衰・持続の予備検証（2026-12-24）

**B：条件付き完了。** development_17。初期328試合を参照、後続学習1377試合・検証364試合。主要140比較および主固定起点60比較で改善0件。固定起点、実時間、非対称、分離、状態、反転、代表100学習再抽出。最終360未使用、正式採用・実証半減期未確立。

[計画](docs/phase_k_r3_7_analysis_plan.md)・[結果](docs/phase_k_r3_7_results.md)・[引継ぎ](docs/phase_k_r3_7_handoff.md)・[進捗](docs/progress/K_R3_7_temporal_momentum_design.md)。出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。

実行順：既存 .venv-research/bin/python -B scripts/run_phase_k_r3_7.py --stage prepare --output 新規パス、同じパスで --stage fit。supplement_phase_k_r3_7.py --stage states / supplement / bootstrap / audit、individual_phase_k_r3_7.py、extra_phase_k_r3_7.py、report_phase_k_r3_7.py（同じ --output）。prepare中断から resume_prepare、prepared_temporal.joblibからfit再開可能。


## K-R3-8 新しい流れの数式の本格検証（2026-12-24）

**B：条件付き完了。** development_18。固定2,069試合、早期参照328試合、5主要領域と追加目的変数・意思決定記述。1000回対応クラスタ、100回代表全工程再標本化、合成12過程40反復、固定起点、定義V01〜V18・原因D01〜D20を評価。最終360未使用、正式採用保留。

[計画](docs/phase_k_r3_8_analysis_plan.md)・[結果](docs/phase_k_r3_8_results.md)・[引継ぎ](docs/phase_k_r3_8_handoff.md)・[進捗](docs/progress/K_R3_8_full_formula_validation.md)。出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。

既存 .venv-research/bin/python -B scripts/run_phase_k_r3_8.py --stage prepare / select / evaluate --output 新規パス。以後 persistence / bootstrap / extra / diagnostics / association / ablation / audit / report 各phase_k_r3_8.py（同じ --output）。extraは --stage synthetic / continuous / hypotheses、persistence --states-only で状態再開。全データは専用外部出力。

補足：association_phase_k_r3_8.py で線形・非線形調整感度・候補区間を生成、final_checks_phase_k_r3_8.py で同一未来結果の逐次更新・同一20PA実時間を検証。合成被覆率は個別True/Falseを数値化した synthetic_summary_final.csv を使用。

## 作業K-R3-4　ベクトル空間分析

結果は **B（条件付き完了）**。現在状態と履歴を比べた主要150比較のうち、補正後の改善2件、悪化2件。平均球速の改善は個別ラグモデルとの比較で確認した。現在状態だけを基準とする増分が確認できた主要比較は初球スイングの正負分離モデル。固定起点の1〜5PAでは追加予測価値の改善を確認できなかった。実行結果、図と研究上の制約は[総合結果](docs/phase_k_r3_4_results.md)を参照。

`development_19` で、作業K-R3-8の検証済み成果物が保存済みの環境から実行する。既存実行とは別の、新しい保存先名を使う。

```bash
PY=.venv-research/bin/python
OUT="$PWD/output/phase_k_r3_4_vector_momentum_analysis_new"
"$PY" -B scripts/run_phase_k_r3_4.py --stage prepare --output "$OUT"
"$PY" -B scripts/run_phase_k_r3_4.py --stage evaluate --output "$OUT"
for stage in horizons geometry synthetic stability; do
  "$PY" -B scripts/supplement_phase_k_r3_4.py --stage "$stage" --output "$OUT"
done
for stage in diagnose context routes verify_targets audit; do
  "$PY" -B scripts/diagnose_phase_k_r3_4.py --stage "$stage" --output "$OUT"
done
"$PY" -B -m unittest discover -s tests > "$OUT/tests.log" 2>&1
"$PY" -B -m unittest discover -s tests -p test_phase_k_r3_4.py > "$OUT/vector_tests.log" 2>&1
```

実行済み成果物は `output/phase_k_r3_4_vector_momentum_analysis_20261225/` から参照できる。大容量成果物の実体は既存の研究用データ保存先。図と資料の再生成は、`"$PY" -B scripts/report_phase_k_r3_4.py --output "$OUT"` を実行する。資料の生成先はチェックアウト内の `docs/`。

## 作業K-R3-5　投手登板のベクトル空間分析

投球・PA・登板に観測単位を分け、本人履歴、前任投手、味方攻撃、登板間履歴を比較した。総合判定は **B（条件付き完了）**。[総合結果](docs/phase_k_r3_5_results.md) · [研究全体の再評価資料](docs/phase_k_r3_5_research_review_materials.md)

既存の封印済みデータを保持した `development_20` のクリーンなチェックアウトで以下を実行する。新規実験ごとに未使用の出力先を指定する。実行済み成果物は `output/phase_k_r3_5_pitcher_vector_momentum_analysis_20261225/` にリンク済み。

```bash
PY=.venv-research/bin/python
OUT="$PWD/output/phase_k_r3_5_pitcher_vector_momentum_analysis_new"
"$PY" -B scripts/pitcher_r35_prepare.py --stage seal --output "$OUT"
"$PY" -B scripts/pitcher_r35_prepare.py --stage prepare --output "$OUT"
for stage in main_predictions horizons matched geometry robustness adjustment_check next_half residual_check; do
  "$PY" -B scripts/pitcher_r35_evaluate.py --stage "$stage" --output "$OUT"
done
"$PY" -B scripts/pitcher_r35_verify.py --stage describe --output "$OUT"
"$PY" -B scripts/pitcher_r35_verify.py --stage verify --output "$OUT"
"$PY" -B -m unittest discover -s tests > "$OUT/tests.log" 2>&1
"$PY" -B scripts/pitcher_r35_report.py --output "$OUT"
```

`document_crosswalk.csv` は指定資料を統合した対応表。主要比較と追加検証、打ち切り、適用できる母集団を照合できる。K-R3-5の残存事項を確認したうえで研究全体を再評価する。


## K-N5 Blind-QAの研究者決定（2026-12-31）

単一研究者による限定盲検の方式Bと、初物理球回復の段階別評価③を採用。固定v5の合成実VM試験は承認済みで、実行状態は未実施。実データ搬入・本番QA・学習・独立仮説検証は未承認。 [意思決定台帳](docs/decisions.md) · [研究進捗と監査引継ぎ](docs/progress/K_N5_Blind_QA.md)
