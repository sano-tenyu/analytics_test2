# 作業H2：実装修正・影響範囲・再評価報告

## 報告1：総合評価

**H2はA：修正工程完了。**P0の2問題、欠損理由誤分類、H4感度分析、影響確認、必要な再学習・再利用、再発防止テスト、引継ぎを実施した。予測改善は完了条件にしていない。研究としてのHの解釈条件は残り、主要得点予測の安定した上乗せは確認できない。作業Iに利用できる修正版を保存したが、Iは開始していない。

## 報告2：環境・Git

対象：`/Users/tenyu/未来想像プロジェクト/analytics_test2`。開始・終了ブランチはdevelopment_5、開始HEADと現在HEADは`6d03b44ca76ac77a8bdc709b1d5477d542bc6d46`、mainは`6d03b44ca76ac77a8bdc709b1d5477d542bc6d46`。開始時は変更なし。終了時は本報告の全変更を未コミットで残した。開始時からorigin/development_5を追跡していたが、git add/commit/push/fetch/pull/PR等は一切行っていない。mainと他ブランチの参照・内容は変更していない。

## 報告3：修正内容・ファイル

- R1：`baseline_models/safe_input.py`と`Source.read`。混在CSVへの通常解析を廃止し、分割検証済み専用入力を必須化。未知ID、未登録ファイル、分割不一致、改変、test指定で停止。
- R2：`history_models/official.py`、`HistorySource.inputs`。取得kindではなく実ファイル・ハッシュ・JSON構造・PA・イベントID/順序・E2照合で判断。相対パスはE2基準で解決。元manifestは変更していない。
- R3：`missingness.reasons`とreporting。盗塁死・暴投を完全一致で分類し、WPA/RE24/WEは必要窓長別に区別。
- R4：`repair.py`。主比較の中央値補完を維持し、原因区分・H4全8列完全ケースを別枠で評価。
- グリッド、S/Y、固定分割、候補、選択規則、seed、300回試合bootstrapは維持。影響のないモデルは保存物を再利用。

変更ファイル全一覧：

| file |
|---|
| README.md |
| docs/phase_h2_handoff.md |
| docs/phase_h2_results.md |
| docs/phase_h_handoff.md |
| docs/phase_h_results.md |
| docs/progress/H2_repair.md |
| scripts/check_h2_interval_coverage.py |
| scripts/finalize_h2_comparisons.py |
| scripts/h2_preservation.py |
| scripts/prepare_h2_inputs.py |
| scripts/report_phase_h2.py |
| scripts/run_phase_h2.py |
| scripts/verify_phase_h2.py |
| src/baseline_models/data.py |
| src/baseline_models/safe_input.py |
| src/history_models/data.py |
| src/history_models/missingness.py |
| src/history_models/official.py |
| src/history_models/repair.py |
| src/history_models/reporting.py |
| src/history_models/run.py |
| tests/test_phase_g.py |
| tests/test_phase_h2.py |


## 報告4：最終評価Yの保護

修正前は全試合CSVをpandasで解析してからフィルタした。修正後は、明示的準備段階で物理バイト列を読み、CSVの境界を走査してgame_pkだけを判定し、許可行を元のバイト列のまま専用CSVへコピーする。test行のYを文字列や数値として復号・解釈せず、test出力も作らない。通常G/H/H2のSourceはこの封印入力のみを解析する。元CSVへフォールバックしない。

保証：最終360試合のYを分析DataFrame・特徴量生成・指標推定・前処理・学習・選択・校正・性能評価・可視化へ渡していない。合成の非UTF-8 testペイロード、改変された封印ファイル、未知ID、test指定等で再発防止を確認した。分離された学習・検証レコードは順序を保った原文コピーであり、内容ハッシュを保存した。

保証の範囲：入力分離とハッシュ検証では、元CSV内のtest行を含むバイト列がディスクから読み出される。物理I/Oまで未読とは主張しない。Yの値解析・分析利用の遮断であり、OS権限による研究者の任意コードのアクセス禁止ではない。将来Lの専用経路は未実装で、今回testを開くスイッチは追加していない。複数物理行にまたがる想定外CSV等は安全側に停止する。

入力：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211/input_partitions`。`index.json`に元ファイル・分割ファイルのSHA256、件数、ポリシーを保存。元rawの保存済みSHA256との一致も確認した。

## 報告5：公式PBP可用性

manifest全体は2,429試合（旧PBP551、新規feed1,878）。実際のPBP内容検査は学習・検証2,069試合だけで行い、全件利用可能だった。最終360試合のPBP内容は解析しないため、可用性の実体検査済み件数へ加算しない。

| partition | games | old_available | new_available | reused_old_PBP | unknown |
|---|---|---|---|---|---|
| train | 1705 | 1316 | 1705 | 389 | 0 |
| validation | 364 | 275 | 364 | 89 | 0 |


Y4共通対象の欠損（新規・再利用別の詳細はh2_h4_missing_by_acquisition.csv）：

| partition | feature | n | old_missing | new_missing | missing_meaning |
|---|---|---|---|---|---|
| train | h_error_1 | 86816 | 0 | 0 | 先行PAなし／結果不明 |
| train | h_bunt_1 | 86816 | 0 | 0 | 先行PAなし／結果不明 |
| train | h_cs_prior_interval | 86816 | 20306 | 2 | 先行区間なし／PBP・ID・時点不明 |
| train | h_wp_prior_interval | 86816 | 20306 | 11 | 先行区間なし／PBP・ID・時点不明 |
| train | h_pitch_change_prior | 86816 | 0 | 0 | 先行観測なし |
| train | h_pitch_change_mid_half_prior | 86816 | 0 | 0 | 先行観測なし |
| train | h_pitcher_last_error | 86816 | 7465 | 7465 | 同一投手の先行PAなし／結果不明 |
| train | h_age_pitch_change | 86816 | 55743 | 55743 | 観測された先行交代なし。実際の未発生の保証ではない |
| validation | h_error_1 | 19294 | 0 | 0 | 先行PAなし／結果不明 |
| validation | h_bunt_1 | 19294 | 0 | 0 | 先行PAなし／結果不明 |
| validation | h_cs_prior_interval | 19294 | 4721 | 0 | 先行区間なし／PBP・ID・時点不明 |
| validation | h_wp_prior_interval | 19294 | 4721 | 3 | 先行区間なし／PBP・ID・時点不明 |
| validation | h_pitch_change_prior | 19294 | 0 | 0 | 先行観測なし |
| validation | h_pitch_change_mid_half_prior | 19294 | 0 | 0 | 先行観測なし |
| validation | h_pitcher_last_error | 19294 | 1715 | 1715 | 同一投手の先行PAなし／結果不明 |
| validation | h_age_pitch_change | 19294 | 12246 | 12246 | 観測された先行交代なし。実際の未発生の保証ではない |


学習129,289PA・検証27,640PAでPBP区間と観測投球数・イベント順序も検査し、PBPの投球数不足0、PA欠落0、順序異常0だった（h2_interval_coverage_audit.csv）。不足区間は通常処理でも不明として扱うガードと合成テストを追加した。イベント未発生の0にはPBPとPA照合を要求する。イベントが記録されていてもcanonical ID・順序・確認状態が不十分ならNaNを維持する。新規か再利用かだけで値は変わらない。

## 報告6：特徴量・対象PAの前後照合

| partition | n | changed_PA | changed_games |
|---|---|---|---|
| train | 129289 | 28960 | 421 |
| validation | 27640 | 6772 | 94 |


実際に値が変わったモデル特徴量は2列のみ：

| partition | feature | n | unchanged | changed | changed_games | zero_to_value | value_to_zero | missing_to_zero | missing_to_nonzero | value_to_missing | old_missing | new_missing |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | h_cs_prior_interval | 129289 | 100357 | 28932 | 393 | 0 | 0 | 28608 | 320 | 4 | 32338 | 3414 |
| train | h_wp_prior_interval | 129289 | 100345 | 28944 | 417 | 0 | 0 | 28700 | 216 | 28 | 32338 | 3450 |
| validation | h_cs_prior_interval | 27640 | 20873 | 6767 | 91 | 0 | 0 | 6696 | 69 | 2 | 7494 | 731 |
| validation | h_wp_prior_interval | 27640 | 20876 | 6764 | 93 | 0 | 0 | 6706 | 54 | 4 | 7494 | 738 |


旧コミット5fce9f8の特徴量生成を、修正版の安全な読み込みに接続して独立比較した。S0〜S3、Y1〜Y5、core、共通対象、順序、非修正H、fold別RE/LI・RE24は一致。変更には欠損から0/非0への回復と、旧処理が0等としていたが時点・照合確認が不足する記録をNaNへ戻したものの両方がある。意図しない変化は検出しなかった。

## 報告7：再学習・再利用

| fold | action | models |
|---|---|---|
| -2 | refit | 42 |
| -2 | reuse | 85 |
| 1 | refit | 42 |
| 1 | reuse | 85 |
| 2 | refit | 42 |
| 2 | reuse | 85 |
| 3 | refit | 42 |
| 3 | reuse | 85 |


主グリッドの最終保存127モデル：42を再学習、85を再利用、未実施0。前方CVは各fold同じ42を再学習し、85を再利用した。学習ジョブでは126 CV＋42全学習＝168再学習。H4感度分析に追加12モデル。保存総数139。独立検算で別途4回の代表fold clean refitを行い一致した。暫定中止試行は正式結果・これらの件数に含めず、そこからモデルを再利用していない。

全508行の実験ID、Y、S、H、系列、再学習/再利用理由はh2_experiment_impact.csv。再利用85モデルは元ファイルとバイト一致し、全127モデルで修正後入力からの保存予測再現も確認した。

## 報告8：主要・副次結果

Y3はMAE、その他はLog Loss。差はS＋H−S。

| Y | n_train | n_validation | old_S | old_H | new_S | new_H | delta | CI_low | CI_high |
|---|---|---|---|---|---|---|---|---|---|
| Y1 | 86816 | 19294 | 0.619907 | 0.619703 | 0.619907 | 0.619703 | -0.000203 | -0.000416 | 0.000006 |
| Y2 | 84857 | 18868 | 0.484713 | 0.484909 | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 |
| Y3 | 82112 | 18255 | 0.685067 | 0.684936 | 0.685067 | 0.684936 | -0.000131 | -0.000490 | 0.000245 |
| Y4 | 86816 | 19294 | 0.509761 | 0.510047 | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 |
| Y5 | 81989 | 18253 | 0.587127 | 0.586888 | 0.587127 | 0.586888 | -0.000239 | -0.000495 | 0.000019 |


Brier等を含む全主結果：

| y_name | metric | G_refit | H | delta | ci_low | ci_high | G_ece | H_ece | G_auc | H_auc | G_rmse | H_rmse |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Y1 | log_loss | 0.619907 | 0.619703 | -0.000203 | -0.000416 | 0.000006 | 0.005468 | 0.002122 | 0.503386 | 0.509547 | — | — |
| Y1 | brier | 0.214277 | 0.214190 | -0.000087 | -0.000178 | 0.000003 | 0.005468 | 0.002122 | 0.503386 | 0.509547 | — | — |
| Y2 | log_loss | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 | 0.005322 | 0.004448 | 0.702370 | 0.702186 | — | — |
| Y2 | brier | 0.155492 | 0.155582 | 0.000090 | -0.000003 | 0.000178 | 0.005322 | 0.004448 | 0.702370 | 0.702186 | — | — |
| Y3 | mae | 0.685067 | 0.684936 | -0.000131 | -0.000490 | 0.000245 | — | — | — | — | 0.883572 | 0.883572 |
| Y4 | log_loss | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 | 0.006669 | 0.006212 | 0.704599 | 0.703851 | — | — |
| Y4 | brier | 0.167065 | 0.167145 | 0.000080 | -0.000054 | 0.000223 | 0.006669 | 0.006212 | 0.704599 | 0.703851 | — | — |
| Y5 | log_loss | 0.587127 | 0.586888 | -0.000239 | -0.000495 | 0.000019 | 0.008658 | 0.007343 | 0.536798 | 0.537346 | — | — |
| Y5 | brier | 0.198931 | 0.198834 | -0.000097 | -0.000202 | 0.000005 | 0.008658 | 0.007343 | 0.536798 | 0.537346 | — | — |


主要2対象は両方、Log Loss差の95%区間が0を含む。修正後のHは修正前より僅かに損失が小さいが、Sのみを安定して上回ったとは判断できない。Sのみの保存予測は不変。副次3対象の選択モデルは未影響で、結果も不変だった。

固定した同じHモデルの修正前後差：

| y_name | model_id | comparison | metric | s_loss | h_loss | difference | ci_low | ci_high |
|---|---|---|---|---|---|---|---|---|
| Y1 | common_S0_H7_linear_base | new_H_minus_old_H_fixed_spec | log_loss | 0.619703 | 0.619703 | 0.000000 | 0.000000 | 0.000000 |
| Y1 | common_S0_H7_linear_base | new_H_minus_old_H_fixed_spec | brier | 0.214190 | 0.214190 | 0.000000 | 0.000000 | 0.000000 |
| Y2 | common_S0_H4_hist_base | new_H_minus_old_H_fixed_spec | log_loss | 0.484909 | 0.484888 | -0.000021 | -0.000190 | 0.000144 |
| Y2 | common_S0_H4_hist_base | new_H_minus_old_H_fixed_spec | brier | 0.155597 | 0.155582 | -0.000015 | -0.000078 | 0.000040 |
| Y3 | common_S0_H7_hist_base | new_H_minus_old_H_fixed_spec | mae | 0.684936 | 0.684936 | 0.000000 | 0.000000 | 0.000000 |
| Y4 | common_S0_H4_hist_base | new_H_minus_old_H_fixed_spec | log_loss | 0.510047 | 0.509967 | -0.000081 | -0.000289 | 0.000129 |
| Y4 | common_S0_H4_hist_base | new_H_minus_old_H_fixed_spec | brier | 0.167177 | 0.167145 | -0.000032 | -0.000111 | 0.000045 |
| Y5 | common_S0_H7_hist_base | new_H_minus_old_H_fixed_spec | log_loss | 0.586888 | 0.586888 | 0.000000 | 0.000000 | 0.000000 |
| Y5 | common_S0_H7_hist_base | new_H_minus_old_H_fixed_spec | brier | 0.198834 | 0.198834 | 0.000000 | 0.000000 | 0.000000 |


## 報告9：モデル選択

| Y | old_S | old_H | old_model | new_S | new_H | new_model | reason |
|---|---|---|---|---|---|---|---|
| Y1 | S0 | H7 | linear | S0 | H7 | linear | same fixed CV rule; selected specification unchanged |
| Y2 | S0 | H4 | hist | S0 | H4 | hist | same fixed CV rule; selected specification unchanged |
| Y3 | S0 | H7 | hist | S0 | H7 | hist | same fixed CV rule; selected specification unchanged |
| Y4 | S0 | H4 | hist | S0 | H4 | hist | same fixed CV rule; selected specification unchanged |
| Y5 | S0 | H7 | hist | S0 | H7 | hist | same fixed CV rule; selected specification unchanged |


選択規則はH0を除くH1〜H7から比較用Hを選ぶ既存方式を維持。採用Hは有用性を意味しない。全候補の学習CVを再比較してから検証を開いた。選択仕様は全5Yで不変だったが、候補Hの値・CV損失が不変だったという意味ではない。

## 報告10：H4欠損感度

A：修正後従来方式。B：先行区間の公式記録・照合が確認できる対象。交代未観測という構造的欠損は除かない。C：共通対象に未先行区間・記録不明・先行同一投手なし・観測先行交代なしの4指示列を追加。D：H4全8列完全ケース。B〜Dはそれぞれの同一学習対象でSを再学習した。Cは補助で、主仕様に採用していない。

| y_name | condition | n_train | n_validation | train_games | validation_games | s_loss | h_loss | difference | ci_low | ci_high |
|---|---|---|---|---|---|---|---|---|---|---|
| Y2 | A | 84857 | 18868 | 1705 | 364 | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 |
| Y2 | B | 84844 | 18865 | 1705 | 364 | 0.484775 | 0.484850 | 0.000075 | -0.000166 | 0.000314 |
| Y2 | C | 84857 | 18868 | 1705 | 364 | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 |
| Y2 | D | 24481 | 5546 | 1563 | 339 | 0.485457 | 0.486796 | 0.001340 | 0.000341 | 0.002433 |
| Y4 | A | 86816 | 19294 | 1705 | 364 | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 |
| Y4 | B | 86803 | 19291 | 1705 | 364 | 0.509710 | 0.509872 | 0.000162 | -0.000205 | 0.000522 |
| Y4 | C | 86816 | 19294 | 1705 | 364 | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 |
| Y4 | D | 26331 | 5958 | 1563 | 340 | 0.489829 | 0.491329 | 0.001501 | 0.000224 | 0.002813 |


B/Cも主要損失の上乗せ改善を確認できない。Dは交代後・同一投手履歴あり等へ偏る集団で、両Yとも損失悪化方向の区間になった。Dと全PAを同一視しない。分布はh2_h4_sensitivity_population.csv、PAごとの欠損状態と理由はh2_h4_pa_quality_*.csv。年齢型NaNを0へ置換していない。h_age_pitch_changeの未観測は、実際に交代がなかったことの完全な証明ではない。

## 報告11：監査・テスト

- 最終単体テスト62件：成功62、失敗0、未実施/skip 0。既存34＋追加28。実行前に既存テストが合成fixture・一時出力であることを確認。
- 既存Hの759検査を維持。感度モデル再ロード等を含むH2検査777件成功。
- 旧コード・非修正特徴量・RE/LI・入力・再利用ファイル等の独立検算295件成功。
- 既存方式の保存予測・正解・代表fold再学習の独立検算126件成功。
- F/G/Hの既存成果物1380ファイルの前後ハッシュ一致。rawも元監査ハッシュと一致。
- 報告集約の再実行は保存予測のみを用い、同一CSVハッシュであることを確認。

試行中の停止：初回の相対パス基準誤りで暫定モデル計算を停止した。停止までに検証処理へ入っており、未読の検証だったとは扱わない。最終採用は修正版r2のみ。別途、報告集約の不足importを修正して学習を繰り返さず集約だけ再開し、回帰テストを追加した。出力完成前に開始した検算も前提条件を追加し、完成後に再実行して成功した。これらは最終テスト62件の失敗を隠したものではなく、実装・実行過程の修正記録である。

## 報告12：研究上の考察

同じHを揃えた系列比較：

| y_name | h | family | s_loss | h_loss | difference | ci_low | ci_high |
|---|---|---|---|---|---|---|---|
| Y2 | H4 | linear | 0.493445 | 0.492731 | -0.000713 | -0.001270 | -0.000173 |
| Y2 | H5 | linear | 0.493445 | 0.489426 | -0.004018 | -0.005558 | -0.002579 |
| Y2 | H4 | hist | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 |
| Y2 | H5 | hist | 0.484713 | 0.485713 | 0.001000 | 0.000461 | 0.001531 |
| Y4 | H4 | linear | 0.512004 | 0.511866 | -0.000138 | -0.000535 | 0.000336 |
| Y4 | H5 | linear | 0.512004 | 0.512015 | 0.000012 | -0.001424 | 0.001403 |
| Y4 | H4 | hist | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 |
| Y4 | H5 | hist | 0.509761 | 0.510544 | 0.000783 | -0.000114 | 0.001662 |


線形モデルに履歴を足した改善と、より強い非線形基準への上乗せは別。今回も主要HGBの安定した上乗せは確認できない。バグ修正で情報可用性が改善したこと、予測損失が僅かに変わったこと、追加予測価値の実証は区別する。流れ不存在、心理状態、采配の因果効果は結論しない。

同じ364試合の検証期間はG/H/H2で再利用済みであり、未知の最終評価とは呼ばない。区間は固定モデルの評価標本の不確実性で、モデル選択全体や多数比較を含まない。選手・チーム能力等のS不足、先行5PAありの対象、提供元WE、観測交代と実際の交代の違い等の既存制限は残る。

## 報告13：保存先・版

正式H2出力：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211_r2`。ローカル参照：`output/history_model_repair_20261211_r2`。入力分離：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211/input_partitions`。最初のフォルダは入力分離を保持するが、モデル試行はABORTED.jsonで無効化。旧F/G/H、旧モデル、元データ、split、manifestは上書きしていない。

主要成果：h2_main_before_after.csv、h2_selection_before_after.csv、h2_H_before_after_fixed_spec.csv、h2_experiment_impact.csv、h2_pbp_availability.csv、h2_pbp_before_after.csv、h2_feature_comparison_*.csv、h2_feature_semantics.csv、h2_h4_pa_quality_*.csv、h2_h4_missing*.csv、h2_h4_sensitivity*.csv、h_summary.csv、h_predictions_*.csv、h_model_registry.csv、models/、監査CSV、h2_tests.log、h2_execution_record.json、code_snapshot/。

h_run_spec.jsonはfit時点のハッシュを保持。集約修正後の全コードはh2_final_code_fingerprints.jsonとcode_snapshot/に保存。差はh2_fit_vs_finalization_code.csvで示し、repair.pyの集約・再確認修正をモデル生成コードの不変と混同しない。fit・選択の本体は不変。PBP判定には後から区間投球不足ガードを追加したが、学習・検証156,929PAで不足0を確認し、保存されたfit時のH2値との完全一致も独立検算した。したがってこのガード追加による再学習は行っていない。

## 報告14：Iへの引継ぎ

採用はr2のh_selection_frozen.json、h_handoff_to_i.csv、h_common_comparison_sample.csv、h_predictions_train_oof.csv、h_predictions_validation.csv、models/、h_summary.csvを同一版で利用。修正前と混ぜない。Sは全5YでS0、Y2/Y4はH4＋HGB、Y1はH7＋Logistic、Y3/Y5はH7＋HGB。目的変数、起点、分割、seed、対応評価条件を維持する。

H2は修正工程として完了。作業Iでは既存の研究計画に従い正式比較の設計を固める。FlowWPA、新S、36仮説再分析、履歴探索、新Y、介入・持続性の本格分析、閾値、最終360試合評価は今回実施していない。最終360試合はLの設計確定まで引き続き保護する。
