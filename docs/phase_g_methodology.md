# 作業Gの方法

Nested forward CV only; mean fold LogLoss for binary / MAE for count; candidates within 0.001 binary or 0.005 count of best prefer fewer S features, then linear, then shallow tree. Fixed-metric sensitivity excluded.

S0: inning, inning_topbot, score_diff, outs_before, runner_state

S1: S0 + WE・RE・LI。S2: 左右、ホーム、既知の先行投球数、球場、両軍現在得点。S3: S2 + 開始打者/投手ID。ID・投球数は指示にある現在情報として採用し、連続成功や介入履歴は一切入れない。

学習期間の日付の前40%を初期学習、その後20%ずつ3回で前方評価。同日全試合をまとめ、学習最終日<評価初日。RE・LIは各外側学習集合の中で既存Eの試合foldを除外して内部cross-fitし、外側評価は外側学習全体の表を適用する。内部cross-fitはランダムな既存試合foldであり、各学習行に対する純粋な過去限定推定とは異なるが、外側評価の試合/未来Yは入らない。最終検証へは全学習固定表を使用する。

REは規定回・三アウト終了の残り得点をbase-out別平均。LIは確定完了PAの絶対WPAを回・表裏・点差・base-outで集計し、親（序中終盤・点差・アウト）30件相当に縮約、同じ学習集合の平均絶対WPAで割る。既存Eの固定OOF RE/LIを使うlinear_S1_fixed_metricsも感度比較として残すが、外側fold由来情報の混入余地があるため主選択から除外。

分類: Dummy prior、LogisticRegression C=1、S2でC=.1も比較。計数: Dummy mean、PoissonRegressor alpha=1、S2でalpha10。非線形: HistGradientBoosting80反復、lr .08、leaf7、S2でleaf15、minleaf50、L2=10、maxbins64。計数のlossはPoisson。データ分割を壊す内部ランダムearly stoppingは使用しない。

前処理はPipeline内でfold学習のみ。数値中央値/欠損指示/標準化、カテゴリ欠損文字・OHE(min20/max64)。未知カテゴリは既存希少プールまたは全0。選手能力スコア、目的変数エンコーディングは作らない。

95%区間は試合を復元抽出する300回のクラスターbootstrap、seed20261204。PAを独立再標本化しない。モデルは固定し再学習しないため区間は評価標本変動を表し、選択/学習の全不確実性を含まない。分類LogLoss/Brier、計数MAE/RMSEは低い方が良い。PR-AUCはaverage precision。ECEは等幅10区分。補正モデルは追加していない。

未来3/5PAは同一攻撃チームの窓で半回をまたぐ。窓不足は欠損のままで、終了間際のPAが選択から落ちる。次回攻撃なしも0としない。主分析はE2 core条件に依存し、未確認/対象外へ一般化しない。打順は現在Sに存在せず不使用。IDは最大63通常カテゴリ＋希少プールで、高次元の全選手を個別推定していない。選手変更を伴うPAは開始選手IDによる予測で、最終帰属の能力推定ではない。WEはStatcastの既存推定で学習原資料をこちらで再検証できない。LIは独自の平滑化経験指標。CV前半40%は初期学習にのみ使用しOOF予測なし。期間が短い前方3foldの選択不確実性が残る。条件別の小標本は参考値。
