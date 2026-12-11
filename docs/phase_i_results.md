# 作業I：既存モデルの正式比較・追加的な予測価値

## 報告1：総合判定

**A：作業I完了。**H2修正版を固定した正式比較、S/H/モデル系列の整理、暫定M、既存指標との基礎比較、36仮説対応、4件の限定補助モデル、監査・資料・引継ぎを完了した。主要2対象の安定した上乗せ改善は確認できない。比較工程が完了したことと研究仮説が支持されたことを区別する。J以降は未開始。

研究定義は変更しない：

> 流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。

Mは正式な流れ指標ではなく候補。因果効果・心理状態を直接測ったものではない。

## 報告2：Gitと安全なH2引継ぎ

開始時からdevelopment_6、作業ツリーは空だった。H2はa4e721fにコミットされ、main/development_6の7170bf2に含まれていた。development_5の未コミット変更を運ぶ操作は不要だった。開始・終了HEADは`7170bf2583be2df0d4b0467360d043c3d6f4d82e`、mainは`7170bf2583be2df0d4b0467360d043c3d6f4d82e`、development_5は`a4e721feeb96d66a8da3f59ab680655570d62bcc`。全ブランチ参照は不変。変更はdevelopment_6の未コミット状態で残す。git add/commit/push/pull/fetch/merge/rebase/reset/stash/clean、PR・リモート操作は一切行っていない。

## 報告3：データ・モデル・比較契約

学習1,705試合（3/25〜8/4）、検証364試合（8/5〜8/31）。最終360試合のYは解析・使用しない。H2正式出力は`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211_r2`。H2の最終コード指紋と現行コードは全件一致した。入力はH2の封印済みtrain/validation専用CSVで、元混在Yへフォールバックしない。H2の予測CSVもgame_pkだけの事前検査を通過してから一般CSVパーサへ渡した。

H2の127グリッドモデルの保存評価を再利用し、主5組のモデル・予測を検証した。新規学習はY2/Y4×S2/S3＋H4の4モデルのみ。対応SはH2の同一学習PA・系列・パラメータの4モデルを再利用し、現行入力からの保存予測一致を確認した。候補・ハイパーパラメータ・主モデルは選び直していない。

PA起点は最初の観測直前。Y2/Y3の第1PAは現在PA、同じチームの完了PA窓で半回をまたぎ、別試合にはまたがらない。窓不足や次攻撃なしを0にしない。先行5完了PAありの共通対象であり、全PAへの一般化ではない。OOFは初期学習期間を除く前方3foldの保存予測で、全学習PAに予測があるとは扱わない。

## 報告4：主要・副次結果

差はS＋H−S。Y3はMAE、その他はLog Loss。

| y_name | s | h | family | n_train | n_validation | s_loss | h_loss | difference | ci_low | ci_high | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Y1 | S0 | H7 | linear | 86816 | 19294 | 0.619907 | 0.619703 | -0.000203 | -0.000416 | 0.000006 | stable_improvement_not_confirmed |
| Y2 | S0 | H4 | hist | 84857 | 18868 | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 | stable_improvement_not_confirmed |
| Y3 | S0 | H7 | hist | 82112 | 18255 | 0.685067 | 0.684936 | -0.000131 | -0.000490 | 0.000245 | stable_improvement_not_confirmed |
| Y4 | S0 | H4 | hist | 86816 | 19294 | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 | stable_improvement_not_confirmed |
| Y5 | S0 | H7 | hist | 81989 | 18253 | 0.587127 | 0.586888 | -0.000239 | -0.000495 | 0.000019 | stable_improvement_not_confirmed |


全指標はi_main_point_metrics.csv、Log Loss/Brier/MAEの対応区間はi_main_comparison.csv、校正はi_calibration.csv。H2保存値と区間を再計算して一致を確認した。主2対象の改善未確認は修正前後から維持される。平均損失差の比率は記録したが、Accuracyの変化や実用効果の閾値へ置き換えない。

## 報告5：Sの感度分析

| y_name | s | h | family | difference | ci_low | ci_high |
|---|---|---|---|---|---|---|
| Y2 | S0 | H4 | hist | 0.000175 | -0.000055 | 0.000405 |
| Y2 | S0 | H5 | hist | 0.001000 | 0.000461 | 0.001531 |
| Y2 | S2 | H5 | hist | 0.000417 | -0.000012 | 0.000827 |
| Y2 | S3 | H5 | hist | 0.000341 | 0.000008 | 0.000694 |
| Y4 | S0 | H4 | hist | 0.000206 | -0.000149 | 0.000577 |
| Y4 | S0 | H5 | hist | 0.000783 | -0.000114 | 0.001662 |
| Y4 | S2 | H5 | hist | 0.000098 | -0.000608 | 0.000764 |
| Y4 | S3 | H5 | hist | 0.000308 | -0.000210 | 0.000828 |
| Y2 | S2 | H4 | hist | 0.000244 | 0.000088 | 0.000417 |
| Y2 | S3 | H4 | hist | 0.000092 | -0.000063 | 0.000257 |
| Y4 | S2 | H4 | hist | 0.000039 | -0.000293 | 0.000359 |
| Y4 | S3 | H4 | hist | 0.000029 | -0.000133 | 0.000264 |


H5のS0/S2/S3は修正後H2の既存結果。H4のS2/S3は結果を見る前に固定した追加4モデル。S1＋Hは既存結果がなく、今回新たに拡張しない。主モデルの再選択に使わない。IDは希少カテゴリ統合があり、能力を十分に調整したことを意味しない。H4とH5を混ぜず、各Sの対応H0に対する差として解釈する。

## 報告6：Hの種類別比較

H1=最近の結果19＋投手K連続/被安打3/四球3（22変数）、H2=前回攻守半回9、H3=得点経路8＋WPA/RE24/WE変化9（17）、H4=過去イベント6＋同一投手失策＋交代経過（8）、H5=H1〜H4和集合56、H6=全67、H7=Fの5候補。全変数はi_history_feature_sets.csv、共有はi_history_set_overlap.csv。

主要2YはH0〜H7、線形/HGBの保存比較がある。副次3YはH0/H1/H5/H7が中心で、存在しないH2/H3/H4/H6結果をあると仮定しない（i_history_comparison_coverage.csv）。単純なWPA単独、FlowWPAの比較とは異なる。H選択と有用性判定は別で、全補助結果を保存し最良だけを採用しない。

## 報告7：モデル系列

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


Dummy、分類Logistic、得点数Poisson、HGB分類/Poisson回帰の対応範囲をi_model_family_point_metrics.csvに保存した。線形へのH追加が改善しても、強い非線形Sのみを上回るとは限らない。表現能力、Sの非線形関係、過学習、重複、欠損等は考えられる説明であり、どの要因が原因かを今回の比較だけで断定しない。

## 報告8：暫定M

Mは同じPAの2予測の差。分類では確率差、Y3では期待得点数差。表示上のみ分類を100倍してppとする。Yの実測値との差ではない。0付近は絶対値1e-12以下という数値同値判定に限り、流れ発生・実用効果の閾値ではない。Mが非0でも未知試合で予測が改善するとは限らず、各PAのMの推定区間も今回求めていない。

| y_name | n | unit | mean | median | std | mean_abs | negative_pct | numerically_zero_pct | positive_pct | minimum | maximum |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Y1 | 19294 | probability | 0.000076 | -0.000330 | 0.006704 | 0.005185 | 52.425625 | 0 | 47.574375 | -0.028622 | 0.030738 |
| Y2 | 18868 | probability | -0.000045 | 0.000721 | 0.005881 | 0.003595 | 42.558830 | 0 | 57.441170 | -0.076603 | 0.118328 |
| Y3 | 18255 | expected_runs | 0.000316 | -0.000041 | 0.022560 | 0.010873 | 50.627225 | 0 | 49.372775 | -0.391419 | 0.347633 |
| Y4 | 19294 | probability | -0.000138 | -0.000110 | 0.006823 | 0.003865 | 51.373484 | 0 | 48.626516 | -0.043467 | 0.144528 |
| Y5 | 18253 | probability | 0.000155 | -0.000185 | 0.006966 | 0.004088 | 53.958253 | 0 | 46.041747 | -0.060694 | 0.068430 |


OOFと検証を分けてi_provisional_M_train_oof.csv／i_provisional_M_validation.csvへ保存した。Mの符号・絶対値・分位点、符号別損失差、絶対値順位10区分の診断を保存。上位20PA/Yは記述例で、良い予測結果の選択ではない。Y2の上位例には9回同点・2アウト・得点圏、Y4には5回・走者ありの場面が含まれた。全対象の傾向や因果効果と同一視しない。分布集計はi_large_M_state_patterns.csv。大きなMでも損失差が改善方向とは限らない。OOFのMへ全学習RE/LIを対応付けると時点不整合になるため、既存指標の比較は検証だけに限定した。

## 報告9：既存指標との比較

| y_name | indicator | n_pairs | missing_pairs | pearson | spearman | time |
|---|---|---|---|---|---|---|
| Y1 | WE_start | 19294 | 0 | -0.000130 | -0.005740 | before current PA |
| Y1 | RE_start | 19294 | 0 | 0.012924 | -0.019975 | before current PA |
| Y1 | LI_start | 19294 | 0 | -0.084761 | -0.081851 | before current PA |
| Y1 | WPA_prior | 19279 | 15 | -0.032134 | 0.009925 | previous completed same-team PA; known before anchor |
| Y1 | RE24_prior | 19291 | 3 | -0.028895 | -0.005173 | previous completed same-team PA; known before anchor |
| Y1 | WPA_post | 19277 | 17 | 0.026405 | 0.044329 | after current PA; retrospective ONLY |
| Y1 | RE24_post | 19291 | 3 | 0.021789 | 0.023744 | after current PA; retrospective ONLY |
| Y2 | WE_start | 18868 | 0 | -0.085514 | -0.125582 | before current PA |
| Y2 | RE_start | 18868 | 0 | -0.063170 | -0.046251 | before current PA |
| Y2 | LI_start | 18868 | 0 | 0.045687 | -0.030672 | before current PA |
| Y2 | WPA_prior | 18853 | 15 | -0.026040 | -0.048368 | previous completed same-team PA; known before anchor |
| Y2 | RE24_prior | 18865 | 3 | -0.030630 | -0.025400 | previous completed same-team PA; known before anchor |
| Y2 | WPA_post | 18853 | 15 | -0.032046 | 0.000748 | after current PA; retrospective ONLY |
| Y2 | RE24_post | 18865 | 3 | -0.013756 | 0.004196 | after current PA; retrospective ONLY |
| Y3 | WE_start | 18255 | 0 | -0.026149 | -0.219521 | before current PA |
| Y3 | RE_start | 18255 | 0 | -0.032474 | -0.171177 | before current PA |
| Y3 | LI_start | 18255 | 0 | 0.037894 | 0.025319 | before current PA |
| Y3 | WPA_prior | 18241 | 14 | 0.183966 | 0.043038 | previous completed same-team PA; known before anchor |
| Y3 | RE24_prior | 18252 | 3 | 0.187862 | 0.092201 | previous completed same-team PA; known before anchor |
| Y3 | WPA_post | 18241 | 14 | 0.005275 | -0.006687 | after current PA; retrospective ONLY |
| Y3 | RE24_post | 18252 | 3 | -0.002969 | 0.038667 | after current PA; retrospective ONLY |
| Y4 | WE_start | 19294 | 0 | -0.053195 | -0.166959 | before current PA |
| Y4 | RE_start | 19294 | 0 | -0.103439 | -0.129208 | before current PA |
| Y4 | LI_start | 19294 | 0 | -0.028813 | -0.092917 | before current PA |
| Y4 | WPA_prior | 19279 | 15 | -0.025113 | -0.055596 | previous completed same-team PA; known before anchor |
| Y4 | RE24_prior | 19291 | 3 | -0.044471 | -0.025930 | previous completed same-team PA; known before anchor |
| Y4 | WPA_post | 19277 | 17 | -0.000428 | 0.026666 | after current PA; retrospective ONLY |
| Y4 | RE24_post | 19291 | 3 | 0.003297 | 0.050017 | after current PA; retrospective ONLY |
| Y5 | WE_start | 18253 | 0 | -0.038412 | -0.038036 | before current PA |
| Y5 | RE_start | 18253 | 0 | 0.008068 | 0.021775 | before current PA |
| Y5 | LI_start | 18253 | 0 | 0.107537 | 0.086571 | before current PA |
| Y5 | WPA_prior | 18240 | 13 | -0.032007 | 0.036058 | previous completed same-team PA; known before anchor |
| Y5 | RE24_prior | 18250 | 3 | -0.029082 | 0.046400 | previous completed same-team PA; known before anchor |
| Y5 | WPA_post | 18239 | 14 | -0.006637 | -0.027387 | after current PA; retrospective ONLY |
| Y5 | RE24_post | 18250 | 3 | -0.011344 | -0.006431 | after current PA; retrospective ONLY |


定義・単位・視点・S/Hへの所属はi_indicator_definitions.csv。WEは提供済み開始WE、REは学習参照の残り得点期待値、LIは平滑化した平均絶対WPAの相対値。WPA_prior/RE24_priorは前の完了PAなので現在開始時点で既知。WPA_post/RE24_postは現在PA終了後の値で、事後的記述専用。RE24は得点＋終了RE−開始RE。LI増加は有利な方向を意味しない。

相関はPearson/Spearmanと共観測数・欠損数を併記した記述統計で、独立な証拠のp値や因果効果ではない。単位の違う値を直接引き算していない。数値符号一致は先行WPA/RE24、WE変化、同半回RE変化等で整理し、LIの有利不利との一致は評価していない。指標相互の相関も保存した。

同一半回の隣接する観測済み同チームPAで、HRの前後および絶対WPA上位例を記述した。Sも変化し予測窓も重なるため、HRの因果効果・Mの持続期間と解釈しない。時系列例は予測を見る前に日付/IDで選んだ2検証試合。欠落PA・半回間を線で補間しない。

## 報告10：36仮説

| hypothesis_id | hypothesis | F_result | F_Y | H_features | H_aux_Y | individual_prediction_test | definition_difference |
|---|---|---|---|---|---|---|---|
| 1 | 前回攻撃の三者凡退 | inconclusive | Y_half_inning_score_flag | prev_offensive_inning_3up3down | none | False | half-origin contrast not individually repeated |
| 2 | 前回守備の三者凡退 | inconclusive | Y_half_inning_score_flag | prev_defensive_inning_3up3down | none | False | original no-run restriction not individually repeated |
| 3 | 前回守備の奪三振 | inconclusive | Y_half_inning_score_flag | prev_defensive_inning_strikeouts | none | False | numeric count rather than original >=2 vs 0 contrast |
| 4 | 前回守備の球数 | inconclusive | Y_half_inning_score_flag | prev_defensive_inning_pitches | none | False | numeric count rather than train quantile contrast |
| 5 | 得点直後の守備 | inconclusive | Y_half_inning_score_flag | prev_offensive_inning_runs | none | False | related history; original next-defense outcome differs |
| 6 | 初得点・勝ち越し・逆転直後の守備 | inconclusive | Y_next_defensive_inning_runs | h_prior_scored_first;h_prior_take_lead;h_prior_reverse | none | False | past path snapshots differ from scoring-event origins |
| 7 | 得点圏残塁後の守備 | inconclusive | Y_half_inning_score_flag | prev_offensive_inning_risp_lob | none | False | original next-defense outcome differs |
| 8 | ピンチ脱出後の攻撃 | inconclusive | Y_half_inning_score_flag | h_escaped_risp | none | False | group predictor only |
| 9 | 暴投と打撃による進塁 | insufficient_overlap | Y_remaining_half_runs | h_wp_prior_interval | none | False | not a wild-pitch vs hit-advance comparison; no common support in F |
| 10 | チャンスまでの球数 | negative_association | Y_current_half_inning_score_flag | h_first_risp_formation_pitches | Y4 | True | H uses continuous pitches; F uses <=8 vs >=13 at first RISP |
| 11 | 安打と失策出塁 | inconclusive | Y_h1_reached | h_hit_1;h_error_1 | none | False | two predictors do not reproduce the hit/error group contrast |
| 12 | 6回終了WE50% | inconclusive | outcome_K | — | none | False | retrospective winner/loser description at end6, not a predictive H task |
| 13 | 同点の両チーム | inconclusive | Y_additional_game_runs | h_prior_ties | none | False | not the paired tying-team/tied-team comparison |
| 14 | 先制と逆転 | inconclusive | Y_win | h_prior_scored_first;h_prior_reverse | none | False | win outcome not among the five main H outcomes |
| 15 | 3点差から1点差 | inconclusive | Y_took_lead_after_reference | h_prior_max_deficit;h_prior_score_step | none | False | stable-one-run history restriction and lead-acquisition outcome absent |
| 16 | 分散得点と集中得点 | inconclusive | future_runs_after_half | — | none | False | distributed vs concentrated scoring path is not explicitly encoded |
| 17 | 本塁打・連打による同点 | insufficient_overlap | Y_additional_game_runs | h_prior_ties;h_hr_1 | none | False | not the tying method/consecutive-hit combination; F support absent |
| 18 | 先制後の反撃 | inconclusive | Y_half_inning_score_flag | — | none | False | response half and following attack origin not encoded |
| 19 | WE上昇・下降 | inconclusive | Y_h1_reached | h_we_change_3 | none | False | WE snapshots include intervening defensive play; group contrast not repeated |
| 20 | 連続出塁 | negative_association | Y_h1_reached | h_reach_streak | Y1 | True | research reach outcome matches; continuous streak prediction vs standardized association |
| 21 | 連続奪三振 | positive_association | Y_h1_strikeout | h_pitcher_k_streak | F21_K | True | same pitcher and K outcome; prediction loss differs from F adjusted rate contrast |
| 22 | 連続四球・被安打 | inconclusive | Y_current_half_inning_remaining_runs | h_pitcher_walks_3;h_pitcher_hits_3 | none | False | three-PA counts are not consecutive walk/hit streaks |
| 23 | 本塁打直後 | inconclusive | Y_h1_reached | h_hr_1 | none | False | F23 reach outcome is not the separate F26 swing task |
| 24 | 失策後の投手 | inconclusive | Y_h1_hit | h_pitcher_last_error | none | False | current hit outcome has no dedicated single-feature test |
| 25 | 盗塁死後の攻撃 | inconclusive | Y_h1_reached | h_cs_prior_interval | none | False | prior observed interval differs from F recent-CS flag |
| 26 | 本塁打後Swing% | positive_association | Y_first_pitch_swing | h_hr_1 | F26_Swing | True | same-half first-pitch swing auxiliary; prediction loss is not F adjusted rate |
| 27 | 連続凡退後Chase% | positive_association | Y_chase_pct | h_batter_two_outs | F27_Chase | True | F averages PA Chase fractions; H weights out-zone opportunities; F control code is prior non-out |
| 28 | 追い上げ中Swing% | inconclusive | Y_first_pitch_swing | h_runs_3;h_we_change_3 | none | False | no dedicated comeback-condition first-swing prediction test |
| 29 | 失策後の投手制球 | inconclusive | Y_zone_pct | h_pitcher_last_error;h_pitcher_zone_delta | none | False | Zone outcome not individually predicted |
| 30 | 連続被安打後の交代と続投 | insufficient_data | Y_next_3pa_runs_interval | h_pitch_change_prior;h_pitcher_hits_3 | none | False | lagged change/count proxy; not change-vs-stay intervention origin |
| 31 | 失点と投手交代 | insufficient_data | Y_next_3pa_runs_interval | h_pitch_change_prior;h_prior_conceded_step | none | False | not before/after-run change timing; event WE unresolved; full reanalysis reserved for J |
| 32 | 交代と半回開始 | insufficient_data | Y_next_3pa_runs_interval | h_pitch_change_mid_half_prior | none | False | not the original official event-origin comparison; full reanalysis reserved for J |
| 33 | 連続凡退と代打 | inconclusive | Y_h1_reached | — | none | False | official pinch-hit data exist but no direct current-decision H predictor |
| 34 | バント後の攻撃 | inconclusive | Y_current_half_inning_remaining_runs | — | none | False | past h_bunt_1 is not current first-pitch bunt intent; no dedicated model |
| 35 | チャンスでの投手交代 | inconclusive | Y_next_3pa_runs_interval | h_pitch_change_prior | none | False | lagged proxy, not current RISP change decision |
| 36 | 進塁打と犠打 | inconclusive | Y_remaining_half_runs | h_bunt_1 | none | False | does not compare productive-out vs sacrifice-bunt advancement |


FのBH補正後5件（10/20/21/26/27）、補正前のみ13/28、条件不足9/17/30/31/32を区別した。Fの調整差はHの予測損失差と別。全36件の元群、効果量、p/q、補助予測区間、未対応をCSVへ保存。特に10は分位比較と連続特徴量、27はPA平均Chaseと機会数重みの相違がある。Fで有意でもHでの追加予測改善を意味しない。

31/32は封印済み公式イベント表の交代件数・状態の有無と、未封印表のヘッダだけを確認した。未封印Y値は解析していない。公式時点・PA/投手ID・前状態を再利用できる可能性はあるが、交代起点WE、開始/途中分類、失点との順序、比較対象・共通支持域はJで事前定義が必要。本格再抽出・成績比較は未実施。

## 報告11：統計的信頼性

検証364試合はG/H/H2/Iで繰り返し使用している。学習に対するholdoutだが、研究全体で完全に未使用の検証ではない。95%区間は固定モデルを試合単位に300回対応復元抽出した評価標本の区間であり、モデル学習・選択の全不確実性を含まない。試合内の窓重複は試合クラスタで扱うが、試合をまたぐ同一選手・チームや時系列依存は全て反映していない。

主比較の区間に0が入れば安定改善未確認とする。0を含むことを厳密な差0の証明にしない。多数のH/S/系列・補助比較は探索的で、補助区間を多重性補正済みとは呼ばない。実用上の最小改善基準は未設定のため、新たな恣意的基準を作らない。Mの値の大きさ、統計的有意性、予測上の有用性を分ける。

## 報告12：テスト・監査

i_validation_checks.csvの35検査が成功。最終単体テスト84件、独立検算156件の結果を確認した。H2の主損失・区間一致、対象・順序・Y、同一系列、補助モデル再ロード、M単位、前後時点、封印入力、保存結果・ブランチ保護を検証。全テストと独立検算の最終結果はi_test_summary.json／i_independent_checks.csv、実行ログを参照する。既存成果2241ファイルの内容ハッシュが一致した。最終360試合のYを値として解析・学習・評価していない。バイト列のハッシュ検証と値の解析は区別する。初回独立検算の30失敗はCSVの12桁保存による丸め・順位同値変化だった。17桁保存＋round_trip読込へ修正し、判定許容差を変えずに再検算した。主結果および追加4モデルの損失差は不変で、再学習していない。失敗記録をprecision_diagnosticsに保持した。

## 報告13：成果物・変更

出力：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/phase_i_existing_model_comparison_20261211`、ローカル参照：`output/phase_i_existing_model_comparison_20261211`。既存G/H/H2を上書きしていない。新規コードsrc/model_comparison/、scripts/run_phase_i.py、tests/test_phase_i.py、独立検算スクリプト。新規文書docs/phase_i_results.md、docs/phase_i_handoff.md、docs/progress/I_comparison.md。READMEにはIの項目だけ追記する。既存研究資料の本文・数値は変更しない。全ファイル・識別情報はi_artifact_inventory.csvとi_code_fingerprints.jsonを参照。

## 報告14：J/Kへの引継ぎ

暫定MはH2凍結モデルに基づく候補として、Y・単位・予測起点・モデル・PA・分割をセットで使う。主比較未改善という結論を維持し、Mを確立した流れとして扱わない。既存指標をS/H/Mへ採用するか、統合の重み、発生/終了/継続基準は未決定。Jでは固定Hから個別未来PAへの追加予測、31/32の起点整備、介入・行動との関係を事前に設計する。KではMの不確実性と指標としての妥当性を先に検討する。今回はJ/Kを開始していない。最終360試合はLの仕様確定まで保護する。
